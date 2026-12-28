# Power check and power guard for S3-Zero boards (lib/power_guard.py).
#
# On some S3-Zero boards the LED panels take their power from the USB cable through the
# controller board, not from a cable of their own. Those boards lose power and restart
# when too much of the screen is lit.
#
# The power check runs only when asked for (Settings, Advanced, Power, "Run power check":
# /power.json says "requested" and the board restarts). The board lights white pixels
# scattered over the screen, a few more at a time. Before each step it notes in /power.json
# how many it is about to light and how many it held. If the board loses power, the next
# start finds the note: the number it held is the most the board can light. The result
# stays in /power.json ("full" or "limited" + "budget"); without the file nothing is
# checked, and nothing is dimmed except on a 2X.
#
# A 2X with an S3-Zero that has no result is dimmed all the same, to the budget of a
# board on an ordinary supply (UNCHECKED_HELD). Such a board, flashed again, lost its
# result with the rest of the drive, and its setup screen (a large light QR code, WiFi at
# high power) took more than the board had: it restarted again and again and never got as
# far as Settings, where the check is asked for. A check that says "full" ends the dimming.
#
# The guard: on a "limited" board, every display.refresh() of the system's own screens (the
# start page, the setup screen, an install) first measures the next frame (rows rendered
# without showing them). A frame over the budget is drawn dimmed and only then shown. A lit
# pixel is never dimmed to black: it keeps at least the lowest level the panel can show.
#
# While an app runs nothing is measured (since system 1.077): its frames go straight to the
# panel. Measuring each frame took 6 ms and more on a 128x32 board, and every animation
# stuttered (Departures' scroll view, Text, News).
#
# What keeps an app under the budget instead (since 1.078) is the board's brightness
# setting (lib/brightness.py): its top step on such a board is top_step() below, and every
# colour of every palette is multiplied by the step. Measured on two boards with Stocks'
# list, the brightest screen any app has: an X with a budget of 289 held step 3 and lost
# power at 4; a 2X with a budget of 96 lost power at 2.
#
# An app can also have its own picture measured, with display.measure(), at a moment when a
# pause does not show (Departures: when it fetches data). Its colours are then as bright as
# that picture allows, not held to the top step. display.hold(), which apps called from
# 1.067 to 1.076, is still there and changes nothing while an app runs. (Both calls exist
# only on a board with a budget: apps look them up with getattr.)
#
# The load of a frame is counted in white pixels: each colour of a pixel counts by the
# level the panel shows (the top bits of the colour, as many as the display's bit depth),
# and a pixel with all three colours full is 1.
import os, sys, time, json

STATE = "/power.json"
PAIR_STEP = 4               # every 4th row is measured, starting 2 rows later every other
                            # frame; in the lower half the row below (see Guarded.__init__)
HOLD = 12                   # frames a dimming level is kept before it may go down a step
STEP_MIN = 8                # the check adds this many pixels at a time, and more (1/16 of
STEP_PART = 16              # what is lit) once many are lit
STEP_S = 0.5                # seconds each step stays lit
MARGIN = 0.25               # budget = a quarter of what the board held in the check. The check
                            # runs before WiFi is on, with nothing else going on. Measured on a
                            # 2X that held 393: white pixels added while it answered small
                            # requests cut the power at 236 to 332, and Departures' list at 116
                            # (fetching over WiFi) cut it within a minute, three times; dimmed
                            # to about 80 it ran. (A supply that weak wants a better one; the
                            # same board held about 420 on a PC's USB port.)
UNCHECKED_HELD = 384        # a 2X that was never checked is taken for one that held this
                            # many (a 2X held 370 to 420 on a PC's USB port and a good wall
                            # adapter; with 144, the least one held, the screen was too dim)
STRIDE = 5063               # the check's pixels: every 5063rd position, so they are scattered
MODEL = 3                   # 3: white pixels (2: costs per row pair, 1: lit pixels)
SCALES = (1, 0.75, 0.5, 0.375, 0.25, 0.1875, 0.125, 0.09, 0.0625, 0.03)   # dimming levels
CAP_PART = 10               # the top brightness step of a board with a budget: the budget
                            # against a tenth of the screen in white, in fifths (top_step())
BLANK_OVER = 1.6            # a frame whose pixels at the lowest level are still this many
                            # times the budget is not shown at all


def applies():
    """Only S3-Zero boards can have the panels on the controller's power (N16R8 boards never)."""
    return "S3-Zero" in os.uname().machine


def read_state():
    try:
        with open(STATE) as f: return json.loads(f.read())
    except Exception: return None


def _write(d):
    with open(STATE, "w") as f: f.write(json.dumps(d))


def forget():
    """Removes the result: no check and no dimming."""
    try: os.remove(STATE)
    except OSError: pass


def request():
    """Settings, "Run power check": the check runs at the next start."""
    _write({"status": "requested"})


def _limited(held, failed):
    return {"status": "limited", "model": MODEL, "held": held, "failed": failed,
            "budget": max(1, int(held * MARGIN))}


def budget(st, W, H):
    """The budget of a "limited" result, in white pixels: a part of what the board held
    (results of earlier versions say how many white pixels the board held too)."""
    return max(1, int(int(st.get("held", 64)) * MARGIN))


def start_budget(st, W, H):
    """The budget a board starts with, in white pixels (None: no limit). st: what startup() gave."""
    status = (st or {}).get("status")
    if status == "limited": return budget(st, W, H)
    if status != "full" and applies() and W * H >= 128 * 64:    # a 2X without a result
        return max(1, int(UNCHECKED_HELD * MARGIN))
    return None


def top_step(budget, W, H):
    """The highest brightness step (1-5, lib/brightness.py) a board with this budget can power."""
    if not budget: return 5
    return max(1, min(5, int(5 * budget * CAP_PART / (W * H))))


def _run(ls):
    import displayio
    d = ls.display
    W, H = d.width, d.height
    total = W * H
    bmp = displayio.Bitmap(W, H, 2)
    pal = displayio.Palette(2)
    pal[0] = 0
    pal[1] = 0xFFFFFF
    grp = displayio.Group()
    grp.append(displayio.TileGrid(bmp, pixel_shader=pal))
    old = d.root_group
    try:
        d.root_group = grp
        n = 0
        while n < total:
            m = min(total, n + max(STEP_MIN, n // STEP_PART))
            _write({"status": "testing", "n": m, "held": n})
            time.sleep(0.2)                 # the note is on the drive before more LEDs go on
            for i in range(n, m):
                p = (i * STRIDE) % total
                bmp[p % W, p // W] = 1
            d.refresh()
            time.sleep(STEP_S)
            n = m
        bmp.fill(0)
        d.refresh()
    finally:
        d.root_group = old
        d.refresh()
    st = {"status": "full", "held": total}
    _write(st)
    return st


def startup(ls, log=None):
    """Called once at start, right after the display is up. Returns the state, or None."""
    if not applies(): return None
    st = read_state()
    if st is None: return None
    try:
        if st.get("status") == "requested":
            try:
                ls.clearscreen(lines=True)
                ls.pcenter([("Power check", "brightwhite"), ("one moment", "white")])
                time.sleep(1.5)
                ls.clearscreen(lines=True)
            except Exception: pass
            st = _run(ls)
        elif st.get("status") == "testing":
            # The board lost power during this step of the check.
            if "steps" in st:               # a check of an earlier version
                steps, i = st["steps"], int(st["step"])
                st = _limited(steps[i - 1] if i > 0 else steps[0] // 2, steps[i])
            else:
                st = _limited(int(st["held"]), int(st["n"]))
            _write(st)
            if log:
                log("Power check: the LEDs get their power through the controller (the board restarted at {} "
                    "lit pixels). Bright screens are dimmed from now on.".format(st["failed"]))
    except Exception as e:
        # Something else went wrong (for example a read-only drive): no result; Settings can run it again.
        print("power check:", e)
        forget()
        return None
    return st


def _dimmer(bits, depth, scale):
    """One colour's dimming for bitmapfilter.lookup(): the level times scale, but a level the
    panel shows never goes under the lowest level it shows."""
    top = (1 << bits) - 1
    low = 1 << (bits - depth) if bits > depth else 1
    def f(x):
        v = int(x * top + 0.5)
        d = int(v * scale)
        if v >= low and d < low: d = low
        return (d + 0.01) / top if d else 0.0
    return f


_empty = None


class Guarded:
    """Stands in for the FramebufferDisplay: same attributes, but refresh() keeps the load
    of every frame under the budget."""

    def __init__(self, real, matrix, budget):
        import ulab.numpy as np
        self._np = np
        self._r = real
        self._m = matrix
        self.budget = budget
        W, H = matrix.width, matrix.height
        self._W, self._H = W, H
        self._jump = W * H >= 128 * 64               # 2X only: see refresh()
        half = H // 2
        try: depth = int(sys.modules["load_screen"]._bit_depth)
        except Exception: depth = 4
        self._depth = depth
        D = min(depth, 5)                           # levels counted (5 at most: red and blue have 5 bits)
        self._sr, self._sg, self._sb = 16 - D, 11 - D, 5 - D
        # The rows measured, two sets taking turns: even rows in the upper half, odd rows in
        # the lower half. (Even rows only counted Departures' list a quarter too high: its
        # letters have more lit pixels on even rows.)
        self._sets = []
        for start in (0, PAIR_STEP // 2):
            rows = []
            for y in range(start, half, PAIR_STEP): rows += [y, y + half + 1]
            self._sets.append(rows)
        self._turn = 0
        n = len(self._sets[0])
        self._scale = 1.0 * H / n / (3 * ((1 << D) - 1))  # levels of the rows measured -> white pixels, all rows
        self._samp = bytearray(n * W * 2)
        self._prev = [bytearray(len(self._samp)), bytearray(len(self._samp))]  # last rows, per set
        self._last = [None, None]                   # (load, load at the lowest level) per set
        self._zrow = bytes(W * 2)                   # fill_row leaves pixels no layer covers
                                                    # (transparent ones) as they were: clear first
        self._mD = np.full(n * W, (1 << D) - 1, dtype=np.uint16)   # (an array: with a number it is slow)
        self._frame = None                          # made the first time a frame is too bright
        self._luts = {}
        self._dim = 0               # dimming level now (index in SCALES; len(SCALES): not shown)
        self._hold = False          # hold mode: frames are not measured, the palettes are dimmed
        self._ls = sys.modules.get("load_settings")
        self._held = 0              # frames at this level
        self.last_load = 0
        self.dimmed = 0             # frames drawn dimmed so far

    def __getattr__(self, name): return getattr(self._r, name)

    def _get_root(self): return self._r.root_group
    def _set_root(self, v): self._r.root_group = v
    root_group = property(_get_root, _set_root)

    def _get_rot(self): return self._r.rotation
    def _set_rot(self, v): self._r.rotation = v
    rotation = property(_get_rot, _set_rot)

    def _get_auto(self): return False
    def _set_auto(self, v): self._r.auto_refresh = False   # every frame must pass refresh() below
    auto_refresh = property(_get_auto, _set_auto)

    def _get_bri(self): return self._r.brightness
    def _set_bri(self, v): self._r.brightness = v
    brightness = property(_get_bri, _set_bri)

    def _measure(self, t):
        """(load, load with every lit colour at the lowest level) of row set t, for the whole frame."""
        np, r, W = self._np, self._r, self._W
        rows = self._sets[t]
        mv = memoryview(self._samp)
        z = self._zrow
        j = 0
        for y in rows:
            row = mv[j:j + 2 * W]
            row[:] = z
            r.fill_row(y, row)
            j += 2 * W
        prev = self._prev[t]
        if self._last[t] is not None and self._samp == prev: return self._last[t]   # same rows as last time
        prev[:] = self._samp
        a = np.frombuffer(self._samp, dtype=np.uint16)
        mD = self._mD
        cr = np.right_shift(a, self._sr)
        cg = np.bitwise_and(np.right_shift(a, self._sg), mD)
        cb = np.bitwise_and(np.right_shift(a, self._sb), mD)
        s = self._scale
        v = ((np.sum(cr) + np.sum(cg) + np.sum(cb)) * s,
             (np.sum(cr > 0) + np.sum(cg > 0) + np.sum(cb > 0)) * s)
        self._last[t] = v
        return v

    def load(self):
        """(load, load at the lowest level) of the frame refresh() would show, in white pixels."""
        t = self._turn = 1 - self._turn
        was = self._last[t]
        a = self._measure(t)
        b = self._last[1 - t]
        # The other rows too when these got brighter (a new screen), or were never measured.
        if b is None or was is None or a[0] > was[0] * 1.1: b = self._measure(1 - t)
        return ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)

    def _both(self):
        a = self._measure(0)
        b = self._measure(1)
        return (a[0] + b[0]) / 2

    def _app(self):
        ls = self._ls
        return ls is not None and bool(ls.app_running)

    def _enter_app(self):
        """An app has started: from here its frames go straight to the panel and nothing is
        measured (its colours are dimmed by the brightness setting, lib/brightness.py)."""
        if self._dim:
            # The buffer still holds dimmed pixels where nothing changes: draw it all again.
            global _empty
            import displayio
            if _empty is None: _empty = displayio.Group()
            g = self._r.root_group
            self._r.root_group = _empty
            self._r.root_group = g
            self._dim = 0
        self._held = 0
        self._hold = True

    def hold(self, on):
        """Kept for apps that call it (1.067 to 1.076). While an app runs it is always on."""
        on = bool(on)
        if not on and self._app(): return
        self._hold = on

    def measure(self):
        """An app asks for its picture to be measured (at a moment when a pause does not show:
        about 0.15 s on a 2X). The brightness setting then lets its colours be as bright as
        this picture allows (lib/brightness.py, set_limit()). The picture is what the display
        would draw now, shown or not: an app that measures after drawing and before
        refresh() gets its new picture dimmed before it is seen."""
        if not self._app(): return
        if not self._hold: self._enter_app()
        try:
            br = sys.modules.get("brightness")
            if br is None: return
            full = br.own_colours(self._both)   # the picture in the app's own colours
            self.last_load = full
            br.set_limit(1.0 if full <= self.budget else self.budget / full)
            br.look()                           # a new limit: the colours at once
        except Exception as e:
            print("power guard: measure", e)

    def refresh(self, *args, **kwargs):
        if self._app():
            if not self._hold: self._enter_app()
            return self._r.refresh(*args, **kwargs)
        if self._hold:
            if self._ls is None: return self._r.refresh(*args, **kwargs)
            self.hold(False)                    # the app has ended
        load, low = self.load()
        self.last_load = load
        k = 0
        while k < len(SCALES) - 1 and load * SCALES[k] > self.budget: k += 1
        if k and low > self.budget * BLANK_OVER: k = len(SCALES)    # too bright even at the lowest level
        # Up at once; down one step only after HOLD frames (no flicker, both row sets seen).
        # On a 2X, a frame that needs far less dimming (another page: the start page after the setup
        # screen) goes at once to one step darker than it needs. A page that is seldom
        # drawn again stayed at the level of the page before it.
        if k >= self._dim: self._held = 0
        else:
            self._held += 1
            if self._held >= HOLD:
                k = self._dim - 1
                self._held = 0
            elif self._jump and k + 1 < self._dim: k += 1
            else: k = self._dim
        if k == 0:
            if self._dim:
                # The buffer still holds dimmed pixels where nothing changed: draw it all again.
                global _empty
                import displayio
                if _empty is None: _empty = displayio.Group()
                g = self._r.root_group
                self._r.root_group = _empty
                self._r.root_group = g
                self._dim = 0
            return self._r.refresh(*args, **kwargs)
        self._draw_dimmed(k)
        self._dim = k
        self.dimmed += 1
        return True

    def _lut(self, k):
        f = self._luts.get(k)
        if f is None:
            D, s = self._depth, SCALES[k]
            f = self._luts[k] = (_dimmer(5, D, s), _dimmer(6, D, s), _dimmer(5, D, s))
        return f

    def _draw_dimmed(self, k):
        # The whole frame, dimmed, into the panel's buffer, which shows only at matrix.refresh().
        r, W, H = self._r, self._W, self._H
        np = self._np
        if self._frame is None:
            import displayio
            buf = bytearray(W * H * 2)      # fill_row() takes a bytearray only, bitmapfilter a Bitmap only
            bmp = displayio.Bitmap(W, H, 65535)
            self._frame = (buf, np.frombuffer(buf, dtype=np.uint16), bmp, np.frombuffer(bmp, dtype=np.uint16))
        buf, a, bmp, b = self._frame
        if k < len(SCALES):
            import bitmapfilter, bitmaptools
            fr = memoryview(buf)
            z = self._zrow
            for y in range(H):
                row = fr[y * 2 * W:(y + 1) * 2 * W]
                row[:] = z
                r.fill_row(y, row)
            a.byteswap(inplace=True)        # bitmapfilter reads the two bytes of a pixel the other way round
            bitmaptools.arrayblit(bmp, a)
            bitmapfilter.lookup(bmp, self._lut(k))
            b.byteswap(inplace=True)
        else:
            bmp.fill(0)
        memoryview(self._m)[:] = memoryview(bmp)
        self._m.refresh()
