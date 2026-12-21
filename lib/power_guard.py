# Power check and power guard for S3-Zero boards (lib/power_guard.py).
#
# On some S3-Zero boards the LED panels take their power from the USB cable through the
# controller board, not from a cable of their own. Those boards lose power and restart
# when too much of the screen is lit (measured on a 2X: about 4 full rows of white).
#
# The power check runs only when asked for (Settings, Advanced, Power, "Run power check":
# /power.json says "requested" and the board restarts). The board lights more and more of
# the screen in steps. Before each step it notes the step in /power.json. If the board
# loses power, the next start finds the note: the step before it was the most the board
# can light. The result stays in /power.json ("full" or "limited" + "budget"); without
# the file nothing is checked and nothing is dimmed.
#
# The guard: on a "limited" board, every display.refresh() first measures the next frame
# (rendered row by row without showing it). A frame over the budget is drawn dimmed (each
# colour halved as often as needed) and only then shown.
#
# What cuts the power, measured on an old 2X: the panel lights two rows at a time (row y
# and row y + half the height). For each such pair, brightness x number of lit pixels;
# summed over the pairs, about 4 full white rows in one half is the limit, and rows 0 and
# 32 lit together at full white already cut it (halving the brightness halves the load,
# so dimming works). A pixel counts by its brightest colour (never less than its real load,
# for any colour). Costs are in "white pixel x white pixel" units: one full white row of a
# 128 wide board in one half costs 128 * 128.
import os, time, json

STATE = "/power.json"
PAIR_STEP = 4               # every 4th row pair is measured, starting 2 pairs later every
                            # other frame (so two frames together see every 2nd pair)
HOLD = 12                   # frames a dimming level is kept before it may go down a step
STEPS = (64, 128, 192, 256, 320, 384, 448, 512, 640, 768, 1024, 1536, 2048, 3072, 4096, 6144)
STEP_S = 2.0                # seconds each step stays lit (an overload of 2x took ~0.5 s to cut the power)
MARGIN = 0.4                # budget = 40 % of the cost of the last step the board held (an old 2X
                            # held 4 rows for seconds but not Text at 70 % for minutes)
MODEL = 2                   # 2: costs per row pair (1: lit pixels, the first try)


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


def _steps(total):
    return [s for s in STEPS if s < total] + [total]


def step_cost(n, W, H):
    """Cost of a check step: n white pixels lit from the bottom row up."""
    rows, rest = n // W, n % W
    lit = [0] * H
    for i in range(rows): lit[H - 1 - i] = W
    if rest: lit[H - 1 - rows] = rest
    half = H // 2
    return sum((lit[y] + lit[y + half]) ** 2 for y in range(half))


def _limited(steps, failed, W, H):
    held = steps[failed - 1] if failed > 0 else steps[0] // 2
    return {"status": "limited", "model": MODEL, "held": held, "failed": steps[failed],
            "budget": int(step_cost(held, W, H) * MARGIN)}


def budget(st, W, H):
    """The budget of a "limited" result (a result of the first version is converted)."""
    if st.get("model") == MODEL: return st["budget"]
    return int(step_cost(int(st.get("held", 64)), W, H) * MARGIN)


def _run(ls, start):
    import displayio, bitmaptools
    d = ls.display
    W, H = d.width, d.height
    steps = _steps(W * H)
    bmp = displayio.Bitmap(W, H, 2)
    pal = displayio.Palette(2)
    pal[0] = 0
    pal[1] = 0xFFFFFF
    grp = displayio.Group()
    grp.append(displayio.TileGrid(bmp, pixel_shader=pal))
    old = d.root_group
    try:
        for i in range(start, len(steps)):
            _write({"status": "testing", "step": i, "steps": steps})
            time.sleep(0.2)                 # the note is on the drive before any LED goes on
            n = steps[i]
            rows, rest = n // W, n % W      # lit from the bottom up
            bmp.fill(0)
            if rows: bitmaptools.fill_region(bmp, 0, H - rows, W, H, 1)
            if rest: bitmaptools.fill_region(bmp, 0, H - rows - 1, rest, H - rows, 1)
            d.root_group = grp
            d.refresh()
            time.sleep(STEP_S)
        bmp.fill(0)
        d.refresh()
    finally:
        d.root_group = old
        d.refresh()
    st = {"status": "full", "held": steps[-1]}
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
            st = _run(ls, 0)
        elif st.get("status") == "testing":
            # The board lost power during this step of the check.
            st = _limited(st["steps"], int(st["step"]), ls.display.width, ls.display.height)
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


def _mask(k):
    if k >= 5: return ((1 << (6 - 5)) - 1) << 5
    return (((1 << (5 - k)) - 1) << 11) | (((1 << (6 - k)) - 1) << 5) | ((1 << (5 - k)) - 1)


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
        half = H // 2
        self._sets = []                             # the rows measured, two sets taking turns
        for start in (0, PAIR_STEP // 2):
            rows = []
            for y in range(start, half, PAIR_STEP): rows += [y, y + half]
            self._sets.append(rows)
        self._turn = 0
        n = len(self._sets[0])
        self._scale = 1.0 * half / (n // 2) / 31 / 31     # cost of the pairs measured -> all pairs
        self._samp = bytearray(n * W * 2)
        self._prev = [bytearray(len(self._samp)), bytearray(len(self._samp))]  # last rows, per set
        self._last = [0.0, 0.0]
        self._zrow = bytes(W * 2)                   # fill_row leaves pixels no layer covers
                                                    # (transparent ones) as they were: clear first
        self._m31 = np.full(n * W, 31, dtype=np.uint16)   # (and with an array: with a number it is slow)
        self._frame = None                          # made the first time a frame is too bright
        self._mask = None
        self._dim = 0               # dimming level now (colours halved this often)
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

    def load(self):
        """Cost of the frame refresh() would show (see the top of this file)."""
        np, r, W = self._np, self._r, self._W
        t = self._turn = 1 - self._turn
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
        if self._samp == prev: return self._last[t]     # same rows as last time
        prev[:] = self._samp
        a = np.frombuffer(self._samp, dtype=np.uint16)
        m31 = self._m31
        # brightest colour of each pixel, at least: red | green (top 5 bits) | blue
        p = np.bitwise_or(np.bitwise_or(np.right_shift(a, 11), np.bitwise_and(np.right_shift(a, 6), m31)),
                          np.bitwise_and(a, m31))
        p = p.reshape((len(rows), W))
        n = np.sum(p, axis=1)               # brightness of each row
        m = np.sum(p > 0, axis=1)           # lit pixels of each row
        c = 0.0
        for i in range(0, len(rows), 2):
            c += (n[i] + n[i + 1]) * (m[i] + m[i + 1])
        c *= self._scale * 31
        self._last[t] = c
        return c

    def refresh(self, *args, **kwargs):
        load = self.load()
        self.last_load = load
        k = 0
        while load > self.budget and k < 6:
            load /= 2                       # half the brightness: half the cost
            k += 1
        # Up at once; down one step only after HOLD frames (no flicker, both row sets seen).
        if k >= self._dim: self._held = 0
        else:
            self._held += 1
            if self._held < HOLD: k = self._dim
            else:
                k = self._dim - 1
                self._held = 0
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

    def _draw_dimmed(self, k):
        # The whole frame, dimmed, into the panel's buffer, which shows only at matrix.refresh().
        np, r, W, H = self._np, self._r, self._W, self._H
        if self._frame is None: self._frame = bytearray(W * H * 2)
        fr = memoryview(self._frame)
        if k >= 6:
            fr = memoryview(np.zeros(W * H, dtype=np.uint16))     # too bright even at 1/32: blank
        else:
            z = self._zrow
            for y in range(H):
                row = fr[y * 2 * W:(y + 1) * 2 * W]
                row[:] = z
                r.fill_row(y, row)
            if self._mask is None or self._mask[0] != k:
                self._mask = None
                self._mask = (k, np.full(W * H, _mask(k), dtype=np.uint16))
            a = np.frombuffer(self._frame, dtype=np.uint16)
            fr = memoryview(np.bitwise_and(np.right_shift(a, k), self._mask[1]))
        memoryview(self._m)[:] = fr
        self._m.refresh()
