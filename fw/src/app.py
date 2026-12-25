#!python3
"""
react to switches, dials and knobs, pseudo randomly light things up or rotate servo
No wifi, no remote, just... do stuff.
"""

import asyncio
import random

import machine
import neopixel
import ucollections
import time

#class OttaBaniBoard:
#    pass

#class BoardTTGO_DisplayS3(OttaBaniBoard):
class OttaBaniBoard:
    """what I used mostly for testing"""
    PIN_PIX = 25
    NUM_LEDS = 10
    BTNS = [35]
    ENC_A = 13
    ENC_B = 15
    ADC_KNOB = 39
    ADC_RING = 36
    PIN_SERVO = 26

class BoardESP32_MOS_X4(OttaBaniBoard):
    """The board getting used as the 'final' 'product'"""
    PIN_PIX = 26 #(this is relay 3 wasn't a great choice, could move to g13 pretty easily if this becomes an issue)
    # relays are 16, 17, 26,27
    NUM_LEDS = 8
    ADC_KNOB = 35
    ADC_RING = 33
    PIN_SERVO = 14
    PIN_SERVO_POWER = 27
    ENC_A = 4
    ENC_B = 17
    ENC_BTN = 18
    BTNS = [23,21,19, ENC_BTN]


class FilterIIR:
    def __init__(self, alpha=0.95, start=0):
        self.a = alpha
        self.v = start

    def feed(self, v):
        y1 = self.v
        y = self.a * y1 + (1-self.a) * v
        self.v = y
        return y


class NamedEvent(asyncio.Event):
    def __init__(self, name):
        super().__init__()
        self.name = name

    def __repr__(self):
        return f"<NamedEvent '{self.name}' set={self.is_set()}>"

# gemini dreaming
def hsv_to_rgb(h, s, v):
    # h in [0.0, 1.0), s and v in [0.0, 1.0]; returns (r, g, b) in 0..255
    i = int(h * 6.0) % 6
    f = (h * 6.0) - i
    p = v * (1.0 - s)
    q = v * (1.0 - f * s)
    t = v * (1.0 - (1.0 - f) * s)
    if i == 0:
        r, g, b = v, t, p
    elif i == 1:
        r, g, b = q, v, p
    elif i == 2:
        r, g, b = p, v, t
    elif i == 3:
        r, g, b = p, q, v
    elif i == 4:
        r, g, b = t, p, v
    else:
        r, g, b = v, p, q
    return int(r * 255), int(g * 255), int(b * 255)

class PixelLedOps:
    """async helpers for pixel leds"""
    def __init__(self, np):
        self.np = np
        self.last_h = 0
        #self.hsv_pix = [(0,0,0)] * self.np.

    def blank(self):
        #self.hsv_pix 
        self.np.fill((0,0,0))
        self.np.write()


    def random_new_hsv(self, s_min = 0.7, s_max=1.0, v_min =0.15, v_max=0.5):
        h = random.random()
        while abs(h - self.last_h) < 0.2:
            h = random.random()
        s = random.uniform(s_min, s_max)
        v = random.uniform(v_min, v_max)
        self.last_h = h
        return h, s, v

    async def brighten(self, v_step=0.1):
        """
        for every led, get the hsv, bump v up..
        (we should probably keep track of all our pixels in hsv internally, and just write the buffers out on updates?)
        """
        pass

        

    async def do_random_bleep_bloop(self):
        """
        Pick a smallish chunk of the leds, say 15-35% of them,
        give each a random colour,
        hold for ~150-400ms, then repeat, 1-4 times...
        maybe flash a couple?
        """
        # FIXME - this need to _override_ the generic task...
        # or... something...
        self.blank()
        for _ in range(random.randint(1,3)):
            select_size = int(random.uniform(0.15, 0.4) * self.np.n)
            selected = []
            while len(selected) < select_size:
                choice = random.randint(0, self.np.n - 1)
                if choice not in selected:
                    selected.append(choice)
            for pix in selected:
                # Pick a random colour (This can get more work I would say...)
                print("assigning colour to pix: ", pix)
                h, s, v = self.random_new_hsv()
                self.np[pix] = ((hsv_to_rgb(h,s,v)))
            self.np.write()
            if random.random() > 0.6:
                stash = bytearray(self.np.buf)
                self.blank()
                await asyncio.sleep_ms(random.randint(150,300))
                self.np.buf[:] = stash
                self.np.write()

            await asyncio.sleep_ms(random.randint(250,500))
        self.blank()

    # Gemini spew, but works ok for some hacks
    @classmethod
    def wheel(klass, pos):
        """Generate rainbow colors across 0-255 positions."""
        if pos < 85:
            return (pos * 3, 255 - pos * 3, 0)
        elif pos < 170:
            pos -= 85
            return (255 - pos * 3, 0, pos * 3)
        else:
            pos -= 170
            return (0, pos * 3, 255 - pos * 3)

    async def rainbow_cycle(self, delay_ms=20):
        """Smoothly cycles a full rainbow across the strip."""
        j = 0
        while True:
            for i in range(self.np.n):
                idx = (i * 256 // self.np.n) + j
                self.np[i] = PixelLedOps.wheel(idx & 255)
            self.np.write()
            j = (j + 1) & 255
            await asyncio.sleep_ms(delay_ms)

    async def breathe(self, color=(0, 150, 255), delay_ms=15):
        """Fades a single color in and out smoothly."""
        r, g, b = color
        while True:
            # Fade in, then out
            for step in list(range(0, 101, 2)) + list(range(100, -1, -2)):
                scale = step / 100
                self.np.fill((int(r * scale), int(g * scale), int(b * scale)))
                self.np.write()
                await asyncio.sleep_ms(delay_ms)

    async def comet(self, color=(255, 50, 0), delay_ms=40):
        """Moves a bright pixel with a fading tail across the strip."""
        pos = 0
        while True:
            # Fade all existing pixels by half to create a tail
            for i in range(self.np.n):
                r, g, b = self.np[i]
                self.np[i] = (r // 2, g // 2, b // 2)
            
            self.np[pos] = color
            self.np.write()
            pos = (pos + 1) % self.np.n
            await asyncio.sleep_ms(delay_ms)


class ServoBoss:
    """Taken mostly frrom the helloween skele arms."""
    def __init__(self, pin_number, power_pin_number=None):
        self.servo = machine.PWM(machine.Pin(pin_number), 333, duty=512)
        self.power = None
        self.t_power_off = None
        if power_pin_number:
            self.power = machine.Pin(power_pin_number, machine.Pin.OUT)
        self.MIN = 100
        self.MAX = 900
        self._cache = 0.5
        self._update()

    async def power_off_now(self):
        """not sure I need this, but... might... to make async wait properly"""
        if self.power:
            self.power.off()

    async def power_off_later(self, t_ms=50):
        await asyncio.sleep_ms(t_ms)
        return await self.power_off_now()

    def _update(self):
        """Convert logically calculated positions into actual PWM values"""
        # Just make sure we're in limits.
        if self.t_power_off:
            self.t_power_off.cancel()
            self.t_power_off = None
        if self.power:
            self.power.on()
        work = max(min(self._cache, 1), 0)
        work_pwm = (self.MAX - self.MIN) * work + self.MIN
        print(f"set pwm to {work_pwm}")
        self.servo.duty(int(work_pwm))
        self.t_power_off = asyncio.create_task(self.power_off_later())

    def move_to(self, a):
        """Logical move, params in range 0..1"""
        self._cache = a
        print(f"move_to explicit, a: {a}")
        self._update()

    async def task_servo_back_forth_forever(self):
        pos = 0
        step = 0.005
        while True:
            print(f"sb: logically: {pos:05}")
            await asyncio.sleep_ms(100)
            pos += step
            if pos >= 1:
                step *= -1
                pos = 1
            if pos <= 0:
                step *= -1
                pos = 0
            pos += step
            self.move_to(pos)

    async def move_to_timed(self, a, t=1):
        """Move to logical a over t seconds"""
        # FIXME - do we wrap this ourselves to stop people calling it twice? or just... make callers do the right thing
        tstep = 0.02
        tstep_ms = int(tstep * 1000)
        steps = t / tstep
        delta = (a - self._cache) / steps
        print(f"determied timed delta: {delta}")
        for x in range(steps):
            self.move_to(self._cache + delta)
            await asyncio.sleep_ms(tstep_ms)
        # make sure we end up in the right place?
        self.move_to(a)

    async def move_to_fixed_speed(self, a, speed=None):
        """Speed is in... logical % per ... ? lets say percent per second... that's easy to make understandable"""
        # fast would then be, say 200% / sec?
        delta_needed = (a - self._cache)
        # we have a ... somewhat fixed asyncio sleep time, 20ms is enough, so... for the speed, and the delta, how many steps can we run?
        tstep_ms = 20
        seconds_allowed = abs(delta_needed) * (speed / 100)
        print(f"delta: {delta_needed}, seconds_allowed: {seconds_allowed}")
        steps = int(seconds_allowed * 1000 / tstep_ms) + 1 # ? jus plus 1? why not...  wel, that will actually overshoot....
        # FIXME - this can become zero, think about what that should do instead?
        step_d = delta_needed / steps
        for x in range(steps):
            self.move_to(self._cache + step_d)
            await asyncio.sleep_ms(tstep_ms)

    async def move_random_timed_fixed(self, t=1):
        # FIXME - this works, but what we wanted was to move at the same speed, regardless of how far it's going...
        dest = random.random()
        print(f"attempting a move from {self._cache} to {dest} over {t}")
        await self.move_to_timed(dest, t)

    async def move_random_speed_fixed(self, s=50):
        dest = random.random()
        print(f"attempting a move from {self._cache} to {dest} at speed {s}")
        await self.move_to_fixed_speed(dest, s)

    async def move_random_speed_fixed_twice(self, s=50):
        await self.move_random_speed_fixed(s)
        await self.move_random_speed_fixed(s)


async def wait_any(events):
    """Gemini dreams"""
    done = asyncio.Event()
    winner = None

    async def runner(ev):
        nonlocal winner
        await ev.wait()
        if not done.is_set():
            winner = ev
            done.set()

    tasks = [asyncio.create_task(runner(ev)) for ev in events]
    await done.wait()

    for t in tasks:
        t.cancel()
        try:
            await t
        except asyncio.CancelledError:
            pass

    return winner


class OttaBaniApp:
    def __init__(self, board: OttaBaniBoard):
        self.b = board
        self._np = neopixel.NeoPixel(machine.Pin(self.b.PIN_PIX), self.b.NUM_LEDS, bpp=3, timing=1)
        self.pixops = PixelLedOps(self._np)
        self.pixops.blank()
        self.servob = ServoBoss(self.b.PIN_SERVO, self.b.PIN_SERVO_POWER)
        #self.servob = ServoBoss(self.b.PIN_SERVO)
        #dumb_servo_power = machine.Pin(self.b.PIN_SERVO_POWER, machine.Pin.OUT)
        #dumb_servo_power.on()
        self.enc = machine.Encoder(0, machine.Pin(self.b.ENC_A, machine.Pin.IN), machine.Pin(self.b.ENC_B, machine.Pin.IN), phases=4)
        self.a_ring = machine.ADC(self.b.ADC_RING, atten=machine.ADC.ATTN_2_5DB)
        self.a_knob = machine.ADC(self.b.ADC_KNOB, atten=machine.ADC.ATTN_2_5DB)

        self.ev_btns = NamedEvent("buttons")
        self.ev_enc = NamedEvent("encoder")
        self.ev_idle = NamedEvent("idle")
        self.ev_knob_up = NamedEvent("knob_up")
        self.ev_knob_down = NamedEvent("knob_down")

        #self.g_brightness = 1

    async def astart(self):
        results = await asyncio.gather(
            self.task_adc_main(),
            self.task_buttons(),
            #self.task_demo_leds(),
            self.task_encoder(),
            #tservo = asyncio.create_task(self.servob.task_servo_back_forth_forever())
            self.task_action_handler(),
            self.task_knob_handler(),
            #self.task_idle(),
        )

    def start(self):
        asyncio.run(self.astart())

    async def task_idle(self):
        while True:
            await asyncio.sleep(25)
            # In this block we should fire off our random idle things?
            # Like, check if nothing else is running, and fire an ev of our own?
            if random.random() > 0.97:
                # TODO - slide this down the longer it's been since we last triggered it....
                self.ev_idle.set()

    async def task_action_handler(self):
        while True:
            ev = await wait_any([self.ev_btns, self.ev_enc, self.ev_idle])
            print("Got an event from ", ev)

            # At the momemt, we don't really have any _extra_ behaviours, just push a button, get a random action...
            # So, do the action, then throw away any events that were set in the meantime and wait for a new one.
            # That's.. probably not enough, ie, I'd like to probably always have the leds availabel to respodn to buttons/knobs
            # ~immediately, but we'll still do more actions over time?
            res = await asyncio.gather(
                self.pixops.do_random_bleep_bloop(),
                self.servob.move_random_speed_fixed_twice(),
            )
            print("action finished with:", res)
            # clear all events?
            self.ev_idle.clear()
            self.ev_btns.clear()
            self.ev_enc.clear()

    async def task_knob_handler(self):
        while True:
            ev = await wait_any([self.ev_knob_up, self.ev_knob_down])
            print("Got knob event: ", ev)
            if ev == self.ev_knob_up:
                print("ev up kob")
                #FIXME
                #self.pixops.brighten()
            else:
                print("ev dowwwwn knob")
                #self.pixops.dim()
            self.ev_knob_up.clear()
            self.ev_knob_down.clear()

    async def task_adc_main(self):
        """
        Read these dual pots, and consider doing something interesting with them.
        Ok, so, native, knob gives us ~49k ohm left, ~450ohm right, log fucking taper.
        ring gives us: 93k left, ~190right, log fucking taper

        Knob with 1k below, 100k above, 6db atten seems to give us about as good as we're getting
        ring with 200k above 6db atten is ~ish yuck as well. so be it.
        """
        iirk = FilterIIR(alpha=0.9)
        iirr = FilterIIR()
        print(f"knob: {self.a_knob}; ring: {self.a_ring}")
        i = 0

        # This is shit, but let's not read too much into it right now...
        k_samps = ucollections.deque([], 10, 1)
        r_samps = ucollections.deque([], 10, 1)
        last_k = 0
        last_r = 0

        seq_k_up = 0
        seq_k_down = 0
        seq_threshold = 5
        while True:
            vkraw = self.a_knob.read_u16()
            vrraw = self.a_ring.read_u16()
            vk = iirk.feed(vkraw)
            vr = iirr.feed(vrraw)
            #print("raw vr: ", vr)
            if len(k_samps) == 10:
                k_samps.popleft()
                r_samps.popleft()
            k_samps.append(vk)
            r_samps.append(vr)
            vk_maxd = max(k_samps) - min(k_samps)
            vr_maxd = max(r_samps) - min(r_samps)
            # FIXME: this old pot is _garbage_ and will make like 1000 counts sitting idle sometimes. we can't use it like a normal pot
            #if vk_maxd > 300:
            #    print("knob detect, do something", vk_maxd)
            #if vr_maxd > 300:
            #    print("ring detect, do something", vr_maxd)
            delta_k = vk - last_k
            delta_r = vr - last_r
            if delta_k < -300:
                print("K turned UP") # wired in for the wrong slope, but whatever, that's just logical
                seq_k_up += 1
                seq_k_down = 0
            if delta_k > 300:
                print("K turned down")
                seq_k_down += 1
                seq_k_up = 0
            # Ring is not connected properly, just ignore it for now.
            #if delta_r < -300:
            #    print("R turned UP")
            #if delta_r > 300:
            #    print("R turned down")
            # grossos, needs a new class to make things pretty.
            if seq_k_up >= seq_threshold:
                self.ev_knob_up.set()
                seq_k_up = 0
            if seq_k_down >= seq_threshold:
                self.ev_knob_down.set()
                seq_k_down = 0
            last_k = vk
            last_r = vr
            await asyncio.sleep_ms(10)


    async def task_encoder(self):
        now = self.enc.value()
        ts_last = time.ticks_ms()
        while True:
            await asyncio.sleep_ms(30)
            ok_now = self.enc.value()
            if ok_now != now:
                self.ev_enc.set()
            now = ok_now
            if time.ticks_ms() - ts_last > 5000:
                print(f"Encoder value: {now:04}")
                ts_last = time.ticks_ms()


    async def task_buttons(self):
        btns = [machine.Pin(bpin, machine.Pin.IN, machine.Pin.PULL_UP) for bpin in self.b.BTNS]

        # If any button changes, flag to "do magic"
        # TODO - debounce this more? we're going to get multiple hits on this aren't we?
        bstates = [b.value() for b in btns]
        while True:
            t = [b.value() for b in btns]
            if t != bstates:
                print(f"one of thebuttons was pressed: {t}")
                # So... we want this task to keep polling, so just... post an event and have that dest swallow things, so we don't flood?
                bstates = t
                self.ev_btns.set()
            await asyncio.sleep_ms(10)


    async def task_demo_leds(self):
        effects = [self.pixops.rainbow_cycle, self.pixops.breathe, self.pixops.comet]
        while True:
            for t in effects:
                tt = asyncio.create_task(t())
                await asyncio.sleep(5)
                tt.cancel()

try:
    #app = OttaBaniApp(OttaBaniBoard)
    app = OttaBaniApp(BoardESP32_MOS_X4)
    app.start()
except KeyboardInterrupt:
    if app:
        print("Attempting to blank on exit")
        app.pixops.blank()