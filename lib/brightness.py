# Brightness of everything on the display (lib/brightness.py, since system 1.078).
#
# One setting for the whole board, 1 to 5 (5: every colour as the app made it). It is in
# the menu of every web page and in Settings. On a board whose LEDs get their power through
# the controller the top step is lower (cap, from power_guard.top_step()): the power check
# found how much light the board can power, and the bar ends there.
#
# How a colour gets dimmer: the colours of every palette on the display are multiplied by
# the step. Nothing is done per frame (measuring every frame made animations stutter, see
# lib/power_guard.py). The colours are looked at
#   - at once when a loop was late anyway (a web request, a fetch: the pause hides it),
#   - and every 2 seconds, a few colours per loop, for a colour an app sets by itself.
# A colour an app has just set therefore shows as the app made it for up to 2 seconds.
# Pictures drawn without a palette (full-colour bitmaps) are not dimmed.
#
# A colour keeps its tone (since 1.079). Each of its red, green and blue is rounded to the
# nearest level the panel shows; one that is lit stays lit, and one that was stronger than
# another stays stronger. So orange (red 3, green 1 at 16 levels) is red 2, green 1 at its
# dimmest, not red 1, green 1, which is yellow. (1.078 only kept each lit one at the lowest
# level, and the start screen's orange was yellow at step 3 of a board with a low top step.)
#
# An app may read a colour here and put it back later (Stocks, News and Dashboard save the
# start screen's colours and restore them when they close). What it read was the dimmed
# colour. A colour that comes back like that is known again and not dimmed a second time
# (in 1.078 the start screen got darker every time such an app closed).
#
# An app that has its picture measured (display.measure(), Departures) is not held to the
# board's top step: the power guard tells here how bright that picture can be (limit), and
# the setting takes its share of that. The picture is measured in the app's own colours
# (own_colours(), since 1.082), and the new limit shows at once (look()).
#
# tick() is called after every ampule.listen() (lib/patches.py).
import sys, supervisor

CHECK_MS = 2000         # between two looks at the colours
STALL_MS = 80           # a loop this late hides a look at all the colours at once
FULL_MS = 500           # at most one such look in this time
PER_TICK = 32           # colours looked at per loop otherwise
_MASK = 0x1FFFFFFF      # supervisor.ticks_ms() starts again at 2**29

step = 5                # the setting
cap = 5                 # the highest step this board can power
limit = None            # how bright the running app's picture can be (0-1), when it is measured

_f = 1.0                # what every colour is multiplied by now
_seen = []              # [palette, the app's colours, the colours as shown, the first colours]
_used = []              # the last (factor, bit depth) pairs colours were dimmed with
_pass = None            # the look in progress: [index in _seen, index in the palette]
_next = 0
_last = 0
_lastfull = 0
_all = True             # look at everything at the next tick
_redo = False           # ... and make every colour anew (the factor changed)
_app = None
_ls = None
_lsc = None
_off = False            # an error stopped it


def factor():
    """What every colour is multiplied by: the setting's share of what the board can show."""
    top = min(step, cap)
    return (top / cap) * (limit if limit is not None else cap / 5)


def _update():
    global _f, _all, _redo
    f = factor()
    if f > 1.0: f = 1.0
    if abs(f - _f) > 0.001:
        _f = f
        _all = _redo = True


def setup(load_screen, load_settings, setting, top):
    global _lsc, _ls, step, cap
    _lsc, _ls = load_screen, load_settings
    cap = max(1, min(5, int(top)))
    try: step = max(1, min(5, int(setting)))
    except Exception: step = 5
    _update()


def set_step(n):
    global step
    step = max(1, min(cap, int(n)))
    _update()


def set_limit(x):
    """The power guard measured the app's picture: x of full brightness fits the board (1: all of it).
    Darker at once; brighter only when it is clearly more (no flicker between two levels)."""
    global limit
    if x > 1.0: x = 1.0
    if limit is None or x < limit or x > limit * 1.2 or (x >= 1.0 and limit < 1.0):
        limit = x
        _update()


def _look_all(now):
    """Every colour on the display, now: one the app has set is dimmed, and all of them are made
    anew when the factor changed."""
    global _all, _redo, _pass, _lastfull, _next, _seen
    _sync()
    redo = _redo
    for rec in _seen: _look(rec, 0, len(rec[1]), redo)
    _all = _redo = False
    _pass = None
    _lastfull = now
    _next = (now + CHECK_MS) & _MASK
    if _f >= 1.0: _seen = []        # every colour is the app's own again: nothing to watch


def look():
    """Looks at every colour now, without waiting for tick() (the power guard, after it has set
    a new limit: the picture is darker before it is shown)."""
    global _off
    if _off or _ls is None: return
    if _f >= 1.0 and not _seen and not _redo: return
    try: _look_all(supervisor.ticks_ms())
    except Exception as e:
        print("brightness:", e)
        _off = True


def own_colours(fn):
    """fn() with every colour on the display as the app made it; returns what fn returns.

    For the power guard: it measures the picture off the panel (nothing is shown in between),
    and what counts is the picture in the app's own colours. Measured in the dimmed colours
    and divided by the factor (1.078 to 1.081) the answer was wrong twice: a colour the app
    had just set again was not dimmed yet, and a colour at the panel's lowest level does not
    get darker. Each measuring then found the picture too bright and lowered the limit again.
    """
    look()
    back = []
    try:
        for pal, own, shown, first in _seen:
            for i in range(len(own)):
                o, c = own[i], shown[i]
                if o is not None and c != o and pal[i] == c:
                    pal[i] = o
                    back.append((pal, i, c))
        return fn()
    finally:
        for pal, i, c in back: pal[i] = c


def _dim(c, s, D):
    """Colour c (0xRRGGBB) at s of its brightness, in the levels a panel of bit depth D shows."""
    lv, dm, sh = [], [], []
    for shift, bits in ((16, 5), (8, 6), (0, 5)):
        h = 8 - (D if D < bits else bits)
        l = ((c >> shift) & 0xFF) >> h
        d = int(l * s + 0.5)
        if l and d < 1: d = 1
        lv.append(l); dm.append(d); sh.append(h)
    # one that was stronger than another stays stronger (weakest first)
    order = sorted((0, 1, 2), key=lambda k: lv[k])
    for n in (1, 2):
        k, j = order[n], order[n - 1]
        if lv[k] > lv[j] and dm[k] <= dm[j]: dm[k] = dm[j] + 1
        elif lv[k] == lv[j]: dm[k] = dm[j]
    out = 0
    for k, shift in ((0, 16), (1, 8), (2, 0)):
        d, top = dm[k], 0xFF >> sh[k]
        if d > top: d = top
        if lv[k]: out |= (d << sh[k]) << shift
        else: out |= (c >> shift & 0xFF) << shift     # under the panel's lowest level: as it was
    return out


def _depth():
    try: return int(_lsc._bit_depth)
    except Exception: return 4


def _look(rec, start, n, redo):
    """Colours start to start + n of one palette: a colour the app has set since the last look
    is taken as its own and dimmed. Returns where the next look goes on."""
    pal, own, shown, first = rec
    end = start + n
    if end > len(own): end = len(own)
    s, D = _f, _depth()
    if s < 1.0 and (s, D) not in _used:
        _used.append((s, D))
        if len(_used) > 6: _used.pop(0)
    for i in range(start, end):
        cur = pal[i]
        if cur != shown[i]:
            b = first[i]
            if b is None: own[i] = first[i] = cur
            elif cur != b and _was(b, cur): own[i] = b      # put back by an app that had read it here
            else: own[i] = cur
        elif not redo: continue
        new = _dim(own[i], s, D) if s < 1.0 else own[i]
        shown[i] = new
        if new != cur: pal[i] = new
    return end


def _was(c, cur):
    """Is cur what colour c was shown as, at one of the last dimmings?"""
    for s, D in _used:
        if _dim(c, s, D) == cur: return True
    return False


def _restore(rec):
    pal, own, shown = rec[0], rec[1], rec[2]
    try:
        for i in range(len(own)):
            if own[i] is not None and shown[i] != own[i] and pal[i] == shown[i]: pal[i] = own[i]
    except Exception as e: print("brightness: restore", e)


def _sync():
    """_seen = the palettes on the display now. One that has left the display gets the app's
    colours back (it may come back later, and must not be dimmed twice)."""
    global _seen
    import displayio
    found = []
    def walk(g):
        for it in g:
            if isinstance(it, displayio.Group): walk(it)
            else:
                p = getattr(it, "pixel_shader", None)
                if isinstance(p, displayio.Palette) and not any(p is q for q in found): found.append(p)
    root = _lsc.display.root_group
    if root is not None: walk(root)
    new = []
    for p in found:
        for rec in _seen:
            if rec[0] is p:
                if len(rec[1]) != len(p): rec = None
                break
        else: rec = None
        if rec is None:
            n = len(p)
            rec = [p, [None] * n, [-1] * n, [None] * n]
        new.append(rec)
    for rec in _seen:
        if not any(rec is r for r in new): _restore(rec)
    _seen = new


def tick():
    global _last, _pass, _next, _all, _app, limit, _off
    if _off or _ls is None: return
    a = _ls.app_running
    if a != _app:
        _app = a
        if limit is not None:
            limit = None
            _update()
        _all = True
    if _f >= 1.0 and not _seen and not _redo: return
    try:
        now = supervisor.ticks_ms()
        late = ((now - _last) & _MASK) > STALL_MS
        _last = now
        if _all or (late and ((now - _lastfull) & _MASK) > FULL_MS):
            _look_all(now)
            return
        if _pass is None:
            if ((now - _next) & _MASK) >= 0x10000000: return     # not yet
            _sync()
            _pass = [0, 0]
            return
        i, at = _pass
        if i >= len(_seen):
            _pass = None
            _next = (now + CHECK_MS) & _MASK
            return
        rec = _seen[i]
        at = _look(rec, at, PER_TICK, False)
        if at >= len(rec[1]): _pass[0], _pass[1] = i + 1, 0
        else: _pass[1] = at
    except Exception as e:
        print("brightness:", e)
        _off = True
