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


async def main():
    effects = [rainbow_cycle, breathe, comet]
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