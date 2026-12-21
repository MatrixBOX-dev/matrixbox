























import os, time, json

STATE = "/power.json"
PAIR_STEP = 4

HOLD = 12
STEPS = (64, 128, 192, 256, 320, 384, 448, 512, 640, 768, 1024, 1536, 2048, 3072, 4096, 6144)
STEP_S = 2.0
MARGIN = 0.4

MODEL = 2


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


def _steps(total):
 return [s for s in STEPS if s < total] + [total]


def step_cost(n, W, H):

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
   time.sleep(0.2)
   n = steps[i]
   rows, rest = n // W, n % W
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

   st = _limited(st["steps"], int(st["step"]), ls.display.width, ls.display.height)
   _write(st)
   if log:
    log("Power check: the LEDs get their power through the controller (the board restarted at {} "
"lit pixels). Bright screens are dimmed from now on.".format(st["failed"]))
 except Exception as e:

  print("power check:", e)
  forget()
  return None
 return st


def _mask(k):
 if k >= 5: return ((1 << (6 - 5)) - 1) << 5
 return (((1 << (5 - k)) - 1) << 11) | (((1 << (6 - k)) - 1) << 5) | ((1 << (5 - k)) - 1)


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
  half = H // 2
  self._sets = []
  for start in (0, PAIR_STEP // 2):
   rows = []
   for y in range(start, half, PAIR_STEP): rows += [y, y + half]
   self._sets.append(rows)
  self._turn = 0
  n = len(self._sets[0])
  self._scale = 1.0 * half / (n // 2) / 31 / 31
  self._samp = bytearray(n * W * 2)
  self._prev = [bytearray(len(self._samp)), bytearray(len(self._samp))]
  self._last = [0.0, 0.0]
  self._zrow = bytes(W * 2)

  self._m31 = np.full(n * W, 31, dtype=np.uint16)
  self._frame = None
  self._mask = None
  self._dim = 0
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

 def load(self):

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
  if self._samp == prev: return self._last[t]
  prev[:] = self._samp
  a = np.frombuffer(self._samp, dtype=np.uint16)
  m31 = self._m31

  p = np.bitwise_or(np.bitwise_or(np.right_shift(a, 11), np.bitwise_and(np.right_shift(a, 6), m31)),
np.bitwise_and(a, m31))
  p = p.reshape((len(rows), W))
  n = np.sum(p, axis=1)
  m = np.sum(p > 0, axis=1)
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
   load /= 2
   k += 1

  if k >= self._dim: self._held = 0
  else:
   self._held += 1
   if self._held < HOLD: k = self._dim
   else:
    k = self._dim - 1
    self._held = 0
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

 def _draw_dimmed(self, k):

  np, r, W, H = self._np, self._r, self._W, self._H
  if self._frame is None: self._frame = bytearray(W * H * 2)
  fr = memoryview(self._frame)
  if k >= 6:
   fr = memoryview(np.zeros(W * H, dtype=np.uint16))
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
