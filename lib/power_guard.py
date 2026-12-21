


















import os, time, json

STATE = "/power.json"
SAMPLE = 4
_WR, _WG, _WB, _WHITE = 1.0 / 31, 0.6 / 63, 0.3 / 31, 1.9
STEPS = (64, 128, 192, 256, 320, 384, 448, 512, 640, 768, 1024, 1536, 2048, 3072, 4096, 6144)
STEP_S = 2.0
MARGIN = 0.8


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


def _limited(steps, failed):
 held = steps[failed - 1] if failed > 0 else steps[0] // 2
 return {"status": "limited", "held": held, "failed": steps[failed], "budget": int(held * MARGIN)}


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

   st = _limited(st["steps"], int(st["step"]))
   _write(st)
   if log:
    log("Power check: the LEDs get their power through the controller. Bright screens are "
"dimmed to at most {} lit pixels (the board restarted at {}).".format(st["budget"], st["failed"]))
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
  self._rows = list(range(0, H, SAMPLE))
  self._samp = bytearray(len(self._rows) * W * 2)
  self._prev = bytearray(len(self._samp))
  self._zero = bytes(W * H * 2)

  self._frame = None
  self._dim = 0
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
  mv = memoryview(self._samp)
  mv[:] = memoryview(self._zero)[:len(self._samp)]
  j = 0
  for y in self._rows:
   r.fill_row(y, mv[j:j + 2 * W])
   j += 2 * W
  if self._samp == self._prev: return self.last_load
  self._prev[:] = self._samp
  a = np.frombuffer(self._samp, dtype=np.uint16)[::2]
  red = np.sum(np.right_shift(a, 11))
  green = np.sum(np.bitwise_and(np.right_shift(a, 5), 63))
  blue = np.sum(np.bitwise_and(a, 31))
  return (red * _WR + green * _WG + blue * _WB) / _WHITE * SAMPLE * 2

 def refresh(self, *args, **kwargs):
  load = self.load()
  self.last_load = load
  if load <= self.budget:
   if self._dim:

    global _empty
    import displayio
    if _empty is None: _empty = displayio.Group()
    g = self._r.root_group
    self._r.root_group = _empty
    self._r.root_group = g
    self._dim = 0
   return self._r.refresh(*args, **kwargs)
  k = 0
  while load > self.budget and k < 5:
   load /= 2
   k += 1
  self._draw_dimmed(k)
  self._dim = k
  self.dimmed += 1
  return True

 def _draw_dimmed(self, k):
  np, r, W, H = self._np, self._r, self._W, self._H
  if self._frame is None: self._frame = bytearray(W * H * 2)
  fr = memoryview(self._frame)
  fr[:] = self._zero
  for y in range(H):
   r.fill_row(y, fr[y * 2 * W:(y + 1) * 2 * W])
  a = np.frombuffer(self._frame, dtype=np.uint16)
  a = np.bitwise_and(np.right_shift(a, k), _mask(k))
  memoryview(self._m)[:] = memoryview(a)
  self._m.refresh()
