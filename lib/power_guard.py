















































import os, sys, time, json

STATE = "/power.json"
PAIR_STEP = 4

HOLD = 12
HOLD_MEASURES = 3
STEP_MIN = 8
STEP_PART = 16
STEP_S = 0.5
MARGIN = 0.25






UNCHECKED_HELD = 384


STRIDE = 5063
MODEL = 3
SCALES = (1, 0.75, 0.5, 0.375, 0.25, 0.1875, 0.125, 0.09, 0.0625, 0.03)
BLANK_OVER = 1.6



def applies():

 return "S3-Zero" in os.uname().machine


def read_state():
 try:
  with open(STATE) as f: return json.loads(f.read())
 except Exception: return None


def _write(d):
 with open(STATE, "w") as f: f.write(json.dumps(d))


def forget():

 try: os.remove(STATE)
 except OSError: pass


def request():

 _write({"status": "requested"})


def _limited(held, failed):
 return {"status": "limited", "model": MODEL, "held": held, "failed": failed,
"budget": max(1, int(held * MARGIN))}


def budget(st, W, H):


 return max(1, int(int(st.get("held", 64)) * MARGIN))


def start_budget(st, W, H):

 status = (st or {}).get("status")
 if status == "limited": return budget(st, W, H)
 if status != "full" and applies() and W * H >= 128 * 64:
  return max(1, int(UNCHECKED_HELD * MARGIN))
 return None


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
   time.sleep(0.2)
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

   if "steps" in st:
    steps, i = st["steps"], int(st["step"])
    st = _limited(steps[i - 1] if i > 0 else steps[0] // 2, steps[i])
   else:
    st = _limited(int(st["held"]), int(st["n"]))
   _write(st)
   if log:
    log("Power check: the LEDs get their power through the controller (the board restarted at {} "
"lit pixels). Bright screens are dimmed from now on.".format(st["failed"]))
 except Exception as e:

  print("power check:", e)
  forget()
  return None
 return st


def _dimmer(bits, depth, scale):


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



 def __init__(self, real, matrix, budget):
  import ulab.numpy as np
  self._np = np
  self._r = real
  self._m = matrix
  self.budget = budget
  W, H = matrix.width, matrix.height
  self._W, self._H = W, H
  self._jump = W * H >= 128 * 64
  half = H // 2
  try: depth = int(sys.modules["load_screen"]._bit_depth)
  except Exception: depth = 4
  self._depth = depth
  D = min(depth, 5)
  self._sr, self._sg, self._sb = 16 - D, 11 - D, 5 - D



  self._sets = []
  for start in (0, PAIR_STEP // 2):
   rows = []
   for y in range(start, half, PAIR_STEP): rows += [y, y + half + 1]
   self._sets.append(rows)
  self._turn = 0
  n = len(self._sets[0])
  self._scale = 1.0 * H / n / (3 * ((1 << D) - 1))
  self._samp = bytearray(n * W * 2)
  self._prev = [bytearray(len(self._samp)), bytearray(len(self._samp))]
  self._last = [None, None]
  self._zrow = bytes(W * 2)

  self._mD = np.full(n * W, (1 << D) - 1, dtype=np.uint16)
  self._frame = None
  self._luts = {}
  self._dim = 0
  self._hold = False
  self._pk = 0
  self._down = 0
  self._pals = []
  self._ls = sys.modules.get("load_settings")
  self._held = 0
  self.last_load = 0
  self.dimmed = 0

 def __getattr__(self, name): return getattr(self._r, name)

 def _get_root(self): return self._r.root_group
 def _set_root(self, v): self._r.root_group = v
 root_group = property(_get_root, _set_root)

 def _get_rot(self): return self._r.rotation
 def _set_rot(self, v): self._r.rotation = v
 rotation = property(_get_rot, _set_rot)

 def _get_auto(self): return False
 def _set_auto(self, v): self._r.auto_refresh = False
 auto_refresh = property(_get_auto, _set_auto)

 def _get_bri(self): return self._r.brightness
 def _set_bri(self, v): self._r.brightness = v
 brightness = property(_get_bri, _set_bri)

 def _measure(self, t):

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
  if self._last[t] is not None and self._samp == prev: return self._last[t]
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

  t = self._turn = 1 - self._turn
  was = self._last[t]
  a = self._measure(t)
  b = self._last[1 - t]

  if b is None or was is None or a[0] > was[0] * 1.1: b = self._measure(1 - t)
  return ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)



 def _tree_palettes(self):
  import displayio
  found = []
  def walk(g):
   for it in g:
    if isinstance(it, displayio.Group): walk(it)
    else:
     p = getattr(it, "pixel_shader", None)
     if isinstance(p, displayio.Palette) and not any(p is q for q in found): found.append(p)
  root = self._r.root_group
  if root is not None: walk(root)
  return found

 def _dim_colour(self, c, s):


  D = self._depth
  out = 0
  for shift, bits in ((16, 5), (8, 6), (0, 5)):
   v = (c >> shift) & 0xFF
   sh = 8 - min(D, bits)
   lvl = v >> sh
   if lvl:
    d = int(lvl * s)
    if d < 1: d = 1
    v = d << sh
   out |= v << shift
  return out

 def _restore_palettes(self):
  for pal, rec in self._pals:
   try:
    for i, (orig, dimmed) in rec.items():
     if pal[i] == dimmed: pal[i] = orig
   except Exception as e: print("power guard: palette", e)
  self._pals = []

 def _dim_palettes(self, k):

  self._restore_palettes()
  if not k: return
  s = SCALES[k]
  for pal in self._tree_palettes():
   rec = {}
   for i in range(len(pal)):
    orig = pal[i]
    new = self._dim_colour(orig, s)
    if new != orig:
     pal[i] = new
     rec[i] = (orig, new)
   if rec: self._pals.append((pal, rec))

 def _both(self):
  a = self._measure(0)
  b = self._measure(1)
  return (a[0] + b[0]) / 2

 def _app(self):
  ls = self._ls
  return ls is not None and bool(ls.app_running)

 def _enter_app(self):


  if self._dim:

   global _empty
   import displayio
   if _empty is None: _empty = displayio.Group()
   g = self._r.root_group
   self._r.root_group = _empty
   self._r.root_group = g
   self._dim = 0
  self._held = 0
  self._hold = True
  self._pk = 0
  self._down = 0

 def hold(self, on):

  on = bool(on)
  if not on and self._app(): return
  if on == self._hold: return
  self._hold = on
  self._down = 0
  if on:
   self._pk = 0
   self.measure()
  else:
   self._restore_palettes()
   self._pk = 0

 def measure(self):



  if not self._hold:
   if not self._app(): return
   self._enter_app()
  try:
   self._dim_palettes(0)
   full = self._both()
   self.last_load = full
   k = at = 0
   if full > self.budget:
    part = self._last[0][0] or 1
    last = len(SCALES) - 1
    while k < last:
     k += 1
     if full * SCALES[k] > self.budget and k < last: continue
     self._dim_palettes(k)
     at = k

     if full * self._measure(0)[0] / part <= self.budget: break
   if k < self._pk:
    self._down += 1
    if self._down < HOLD_MEASURES: k = self._pk
    else:
     k = self._pk - 1
     self._down = 0
   else: self._down = 0
   if k != at: self._dim_palettes(k)
   if k: self.dimmed += 1
   self._pk = k
  except Exception as e:
   print("power guard: measure", e)

 def refresh(self, *args, **kwargs):
  if self._app():
   if not self._hold: self._enter_app()
   return self._r.refresh(*args, **kwargs)
  if self._hold:
   if self._ls is None: return self._r.refresh(*args, **kwargs)
   self.hold(False)
  load, low = self.load()
  self.last_load = load
  k = 0
  while k < len(SCALES) - 1 and load * SCALES[k] > self.budget: k += 1
  if k and low > self.budget * BLANK_OVER: k = len(SCALES)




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

  r, W, H = self._r, self._W, self._H
  np = self._np
  if self._frame is None:
   import displayio
   buf = bytearray(W * H * 2)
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
   a.byteswap(inplace=True)
   bitmaptools.arrayblit(bmp, a)
   bitmapfilter.lookup(bmp, self._lut(k))
   b.byteswap(inplace=True)
  else:
   bmp.fill(0)
  memoryview(self._m)[:] = memoryview(bmp)
  self._m.refresh()
