#!python3
"""
Playing with these pl9823 f8 pixels to make sure they work
"""

import asyncio
import machine
import neopixel

import time

PIN_PIX = 25
NUM_LEDS = 10

np = neopixel.NeoPixel(machine.Pin(PIN_PIX), NUM_LEDS, bpp=3, timing=1)

# works, ok, does seem to lose some, if I spin it around and around and go back to the beginning agian, but... probably fine for our use
enc = machine.Encoder(0, machine.Pin(13, machine.Pin.IN), machine.Pin(15, machine.Pin.IN), phases=4)

np.fill((40, 30, 40))
np.write()
time.sleep_ms(500)

g_brightness = 1

class FilterIIR:
    def __init__(self, alpha=0.95, start=0):
        self.a = alpha
        self.v = start

    def feed(self, v):
        y1 = self.v
        y = self.a * v + (1-self.a) * y1
        self.v = y
        return y

# Gemini spew, but works ok for some hacks
def wheel(pos):
    """Generate rainbow colors across 0-255 positions."""
    if pos < 85:
        return (pos * 3, 255 - pos * 3, 0)
    elif pos < 170:
        pos -= 85
        return (255 - pos * 3, 0, pos * 3)
    else:
        pos -= 170
        return (0, pos * 3, 255 - pos * 3)

async def rainbow_cycle(delay_ms=20):
    """Smoothly cycles a full rainbow across the strip."""
    j = 0
    while True:
        for i in range(NUM_LEDS):
            idx = (i * 256 // NUM_LEDS) + j
            np[i] = wheel(idx & 255)
        np.write()
        j = (j + 1) & 255
        await asyncio.sleep_ms(delay_ms)

async def breathe(color=(0, 150, 255), delay_ms=15):
    """Fades a single color in and out smoothly."""
    r, g, b = color
    while True:
        # Fade in, then out
        for step in list(range(0, 101, 2)) + list(range(100, -1, -2)):
            scale = step / 100
            np.fill((int(r * scale), int(g * scale), int(b * scale)))
            np.write()
            await asyncio.sleep_ms(delay_ms)

async def comet(color=(255, 50, 0), delay_ms=40):
    """Moves a bright pixel with a fading tail across the strip."""
    pos = 0
    while True:
        # Fade all existing pixels by half to create a tail
        for i in range(NUM_LEDS):
            r, g, b = np[i]
            np[i] = (r // 2, g // 2, b // 2)
        
        np[pos] = color
        np.write()
        pos = (pos + 1) % NUM_LEDS
        await asyncio.sleep_ms(delay_ms)


async def task_adc_main():
    """
    Read these dual pots, and consider doing something interesting with them.
    Ok, so, native, knob gives us ~49k ohm left, ~450ohm right, log fucking taper.
    ring gives us: 93k left, ~190right, log fucking taper

    Knob with 1k below, 100k above, 6db atten seems to give us about as good as we're getting
    ring with 200k above 6db atten is ~ish yuck as well. so be it.
    """
    a_ring = machine.ADC(39, atten=machine.ADC.ATTN_6DB)  # NOTE - bad choices if you want wifi, but probably ok on this project
    a_knob = machine.ADC(36, atten=machine.ADC.ATTN_6DB)
    iirk = FilterIIR(alpha=0.9)
    iirr = FilterIIR()
    i2k = FilterIIR(alpha=0.9)
    print(f"knob: {a_knob} and ring: {a_ring}")
    i = 0
    while True:
        vk = iirk.feed(a_knob.read_u16())
        vr = iirr.feed(a_ring.read_u16())
        v2k = i2k.feed(vk)
        i += 1
        if i == 10:
            print(f"knob: {vk} v2k: {v2k} / ring: {vr}")
            i = 0
        await asyncio.sleep_ms(10)

async def task_servo():
    servo = machine.PWM(machine.Pin(13), 333, duty=512)
    MIN = 100
    MAX = 900
    step = 35
    pos = MIN
    while True:
        await asyncio.sleep_ms(250)
        pos += step
        if pos >= MAX:
            step *= -1
            pos = MAX
        if pos <= MIN:
            step *= -1
            pos = MIN
        pos += step
        servo.duty(pos)

async def main():
    effects = [rainbow_cycle, breathe, comet]
    tadc = asyncio.create_task(task_adc_main())
    #tserv = asyncio.create_task(task_servo())
    while True:
        for t in effects:
            tt = asyncio.create_task(t())
            await asyncio.sleep(5)
            tt.cancel()

try:
    asyncio.run(main())
except KeyboardInterrupt:
    np.fill((0, 0, 0))
    np.write()