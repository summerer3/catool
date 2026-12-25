"""Raspberry Pi Pico (RP2040), MicroPython. GP9: normally open vibration switch."""
from machine import Pin
from time import ticks_ms, ticks_diff, sleep_ms
from random import getrandbits

lights = [Pin(i, Pin.OUT, value=0) for i in range(2, 9)]
sensor = Pin(9, Pin.IN, Pin.PULL_UP)
PLAY = 120000
LOCK = 7200000
hit = False


def shake(pin):
    global hit
    hit = True


def show(index):
    for lamp in lights:
        lamp.off()
    if index is not None:
        lights[index].on()


def run():
    global hit
    for i in range(7):
        show(i)
        sleep_ms(400)
    mode = 0
    position = 3
    direction = 1
    start = last_hit = last_step = ticks_ms()
    show(position)
    while True:
        now = ticks_ms()
        event = hit
        hit = False
        if mode is None:
            if ticks_diff(now, start) >= LOCK:
                return
            if event:
                mode = 0
                start = last_hit = last_step = now
                position = 3
                show(position)
        elif ticks_diff(now, start) >= PLAY:
            mode = None
            start = now
            show(None)
        elif event and ticks_diff(now, last_hit) >= 2500:
            last_hit = last_step = now
            mode = (mode + 1) % 3
            position = 3
            show(position)
        elif mode != 2 and ticks_diff(now, last_step) >= (480 if mode == 0 else 185):
            if getrandbits(2) == 0:
                direction = -direction
            if not 0 <= position + direction < 7:
                direction = -direction
            position += direction
            show(position)
            last_step = now
        sleep_ms(20)


sensor.irq(trigger=Pin.IRQ_FALLING, handler=shake)
try:
    run()
finally:
    show(None)
    sensor.irq(handler=None)
