































import sys, supervisor

CHECK_MS = 2000
STALL_MS = 80
FULL_MS = 500
PER_TICK = 32
_MASK = 0x1FFFFFFF

step = 5
cap = 5
limit = None

_f = 1.0
_seen = []
_used = []
_pass = None
_next = 0
_last = 0
_lastfull = 0
_all = True
_redo = False
_app = None
_ls = None
_lsc = None
_off = False


def factor():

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


 global limit
 if x > 1.0: x = 1.0
 if limit is None or x < limit or x > limit * 1.2 or (x >= 1.0 and limit < 1.0):
  limit = x
  _update()


def _look_all(now):


 global _all, _redo, _pass, _lastfull, _next, _seen
 _sync()
 redo = _redo
 for rec in _seen: _look(rec, 0, len(rec[1]), redo)
 _all = _redo = False
 _pass = None
 _lastfull = now
 _next = (now + CHECK_MS) & _MASK
 if _f >= 1.0: _seen = []


def look():


 global _off
 if _off or _ls is None: return
 if _f >= 1.0 and not _seen and not _redo: return
 try: _look_all(supervisor.ticks_ms())
 except Exception as e:
  print("brightness:", e)
  _off = True


def own_colours(fn):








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

 lv, dm, sh = [], [], []
 for shift, bits in ((16, 5), (8, 6), (0, 5)):
  h = 8 - (D if D < bits else bits)
  l = ((c >> shift) & 0xFF) >> h
  d = int(l * s + 0.5)
  if l and d < 1: d = 1
  lv.append(l); dm.append(d); sh.append(h)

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
  else: out |= (c >> shift & 0xFF) << shift
 return out


def _depth():
 try: return int(_lsc._bit_depth)
 except Exception: return 4


def _look(rec, start, n, redo):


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
   elif cur != b and _was(b, cur): own[i] = b
   else: own[i] = cur
  elif not redo: continue
  new = _dim(own[i], s, D) if s < 1.0 else own[i]
  shown[i] = new
  if new != cur: pal[i] = new
 return end


def _was(c, cur):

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
   if ((now - _next) & _MASK) >= 0x10000000: return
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
