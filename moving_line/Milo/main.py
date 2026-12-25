"""MicroPython RP2040. DRV8833 AIN1/2 = GP14/15, button = GP16 to GND."""
from machine import PWM, Pin
from time import ticks_ms, ticks_diff, sleep_ms

reverse = Pin(15, Pin.OUT, value=0)
motor = PWM(Pin(14), freq=20000, duty_u16=0)
key = Pin(16, Pin.IN, Pin.PULL_UP)
speeds = (45, 65, 85)


def run():
    mode = -1
    started = changed = pressed = ticks_ms()
    sample = stable = 1
    consumed = True
    while True:
        now = ticks_ms()
        reading = key.value()
        if reading != sample:
            sample = reading
            changed = now
        if mode >= 0 and ticks_diff(now, started) >= 120000:
            mode = -1
            consumed = True
        if stable != sample and ticks_diff(now, changed) >= 30:
            stable = sample
            if not stable:
                pressed = now
                consumed = False
            elif not consumed and mode >= 0:
                mode = (mode + 1) % len(speeds)
        if not stable and not consumed and ticks_diff(now, pressed) >= 1200:
            mode = 0 if mode < 0 else -1
            started = now
            consumed = True
        # Pause immediately on contact; require release after a long start.
        duty = speeds[mode] if mode >= 0 and stable and sample else 0
        motor.duty_u16(65535 * duty // 100)
        sleep_ms(10)


try:
    run()
finally:
    motor.duty_u16(0)
    motor.deinit()
    Pin(14, Pin.OUT, value=0)
