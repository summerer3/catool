"""XIAO ESP32C3 / MicroPython. Signals use GPIO numbers, not the D labels."""
import random

KIT = 0
STOP = (0, 0)


class Control:
    def __init__(self, kit):
        if kit not in range(1, 8):
            raise ValueError("Missing kit ID")
        self.kit = kit
        self.time = self.start = self.change = self.down = 0
        self.raw = self.keys = 0
        self.lock = True
        self.fault = False
        self.used = False
        self.on = kit == 7
        self.mode = 0
        self.segment = self.speed = 0
        self.last_seen = -1000000
        self.ready = False
        self.escape = -10000
        self.retries = 0
        self.pulse = -10000
        self.from_rest = 0
        self.last = STOP

    def reset_run(self, active):
        self.on = active
        self.start = self.time
        self.mode = 0
        self.segment = self.speed = 0
        self.escape = -10000
        self.retries = 0
        self.last_seen = -1000000

    def tick(self, dt, keys=0, sense=False, fault=False):
        if fault or not 0 <= dt <= 250:
            self.fault = True
        self.time += max(0, dt)
        if self.fault:
            self.on = False
            self.last = STOP
            return STOP
        if self.raw != keys:
            self.raw = keys
            self.change = self.time
        changed = self.keys != keys and self.time-self.change >= 30
        if changed:
            self.keys = keys
        if self.lock:
            if not keys and not self.keys and self.time-self.change >= 350:
                self.lock = False
            return STOP
        target = self.command(changed, sense)
        if self.last == STOP:
            self.from_rest = self.time
        if target == STOP:
            self.last = STOP
        else:
            ramp = 160 if self.kit == 3 else 450
            gain = min(ramp, self.time-self.from_rest+dt)
            self.last = tuple((1 if val >= 0 else -1)*max(1, abs(val)*gain//ramp)
                              if val else 0 for val in target)
        return self.last

    def command(self, changed, sense):
        k, now = self.kit, self.time
        if k == 3:
            if self.raw == 3 or (self.keys and self.raw != self.keys):
                self.lock = True
            if changed and self.keys:
                self.pulse = now
            elif changed:
                self.lock = True
            if self.lock or not self.keys or self.keys != self.raw or now-self.pulse >= 900:
                return STOP
            return (54 if self.keys == 1 else -42, 0)
        if k == 6:
            if self.raw == 3:
                self.lock = True
            if not self.raw or self.raw == 3:
                self.reset_run(False)
                return STOP
            if changed:
                self.reset_run(True)
                self.mode = self.keys
            if self.raw != self.keys:
                return STOP
        elif k in (1, 4):
            if changed and self.keys:
                self.down, self.used = now, False
            if self.keys and not self.used and now-self.down >= 1200:
                self.reset_run(not self.on and not (k == 4 and sense))
                self.used = True
            if changed and not self.keys and self.on and not self.used:
                self.mode = (self.mode+1) % 3
            if self.keys or self.raw:
                return STOP
        elif k in (2, 5):
            if changed and self.keys:
                self.reset_run(not self.on)
            if self.keys or self.raw:
                return STOP
        age = now-self.start
        if not self.on or age >= (120000, 4800000, 0, 120000, 120000, 1200000, 600000)[k-1]:
            self.on = False
            return STOP
        if k == 1:
            return ((46, 65, 83)[self.mode], 0)
        if k == 4:
            return self.roll(sense)
        if k == 2 and age % 2400000 >= 600000:
            return STOP
        if k == 7 or (k == 6 and self.mode == 2):
            if now < 30000:
                return STOP
            if not sense:
                self.ready = True
            if self.ready and sense:
                self.last_seen, self.ready = now, False
            if now-self.last_seen >= (300000 if k == 7 else 30000):
                return STOP
        if now >= self.segment:
            if self.speed:
                self.speed = 0
                self.segment = now+450+random.getrandbits(9)
            else:
                level = 52+random.getrandbits(5)
                self.speed = level if k == 5 or random.getrandbits(1) else -level
                self.segment = now+1100+random.getrandbits(11)
        return (self.speed, 0)

    def roll(self, blocked):
        elapsed = self.time-self.escape
        if elapsed >= 2200:
            if not blocked:
                self.retries = 0
                speed = (43, 65, 0)[self.mode]
                return (speed, speed)
            if self.retries >= 2:
                self.fault = True
                self.on = False
                return STOP
            self.retries += 1
            self.escape = self.time
            elapsed = 0
        if 230 <= elapsed < 820:
            return (-41, -41)
        if 1160 <= elapsed < 1820:
            return (42, -42) if self.retries == 1 else (-42, 42)
        return STOP


def run():
    from machine import Pin, PWM
    from time import sleep_ms, ticks_ms, ticks_diff

    ctrl = Control(KIT)
    keys = Pin(3, Pin.IN, Pin.PULL_UP) if KIT != 7 else None
    other = Pin(6, Pin.IN, Pin.PULL_UP) if KIT in (3, 6) else None
    sensor = Pin(20, Pin.IN, Pin.PULL_DOWN) if KIT in (4, 6, 7) else None
    alert = Pin(10, Pin.IN, Pin.PULL_UP)
    led = Pin(21, Pin.OUT, value=0) if KIT in (1, 4) else None
    pins = (4, 5, 6, 7) if KIT == 4 else (4, 5)
    pwm = []
    try:
        for n in pins:
            pwm.append(PWM(Pin(n, Pin.OUT, value=0), freq=18000, duty_u16=0))
        then = ticks_ms()
        reported = False
        while True:
            now = ticks_ms()
            dt, then = ticks_diff(now, then), now
            press = 1 if keys is not None and not keys.value() else 0
            if other is not None and not other.value():
                press += 2
            sense = sensor is not None and sensor.value() == (0 if KIT == 4 else 1)
            output = ctrl.tick(dt, press, sense, not alert.value())
            for j in range(len(pwm)//2):
                v = output[j]
                pwm[2*j+(v >= 0)].duty_u16(0)
                pwm[2*j+(v < 0)].duty_u16(abs(v)*65535//100)
            if led is not None:
                led.value(int(ctrl.time % 400 < 200) if ctrl.fault else int(ctrl.on))
            if ctrl.fault and not reported:
                print("STOP: driver fault, timing fault or blocked. Disconnect and inspect.")
                reported = True
            sleep_ms(10)
    finally:
        for channel in pwm:
            channel.duty_u16(0)
            channel.deinit()
        for n in pins:
            Pin(n, Pin.OUT, value=0)


if __name__ == '__main__':
    run()
