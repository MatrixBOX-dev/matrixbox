



import displayio
try: import bitmaptools
except ImportError: bitmaptools = None

_GL = {}
limit = 600
made = 0
_n = 0

def clear(keep=600):


 global limit, _n
 limit = keep
 _n = 0
 _GL.clear()

def _make(key, d, font, ch, c, bg, values, height):
 global _n, made
 if _n >= limit:
  _GL.clear(); d.clear(); _GL[key] = d; _n = 0
 g = None
 fg = font.get(ch)
 if fg and isinstance(fg, (list, tuple)) and len(fg) > 1 and isinstance(fg[1], int) and fg[0] > 0:
  gw = fg[0]
  fh = height or font["fontheight"]
  g = displayio.Bitmap(gw, fh, values)
  if bg: g.fill(bg)
  for y in range(min(fh, len(fg) - 1)):
   row = fg[y + 1]
   if not row: continue
   for x in range(gw):
    if (row >> (gw - x)) & 1: g[x, y] = c
 d[ch] = g
 _n += 1; made += 1
 return g

def glyph(font, ch, c, bg=0, values=16, height=None):


 key = (id(font), c, bg, values, height)
 d = _GL.get(key)
 if d is None: d = _GL[key] = {}
 g = d.get(ch)
 if g is None and ch not in d: g = _make(key, d, font, ch, c, bg, values, height)
 return g

def blit(dst, src, x, y, skip=None, x1=0, y1=0, x2=None, y2=None):


 if x2 is None or x2 > src.width: x2 = src.width
 if y2 is None or y2 > src.height: y2 = src.height
 if x < 0: x1 -= x; x = 0
 if y < 0: y1 -= y; y = 0
 if x + x2 - x1 > dst.width: x2 = x1 + dst.width - x
 if y + y2 - y1 > dst.height: y2 = y1 + dst.height - y
 if x2 <= x1 or y2 <= y1 or x1 < 0 or y1 < 0: return
 if bitmaptools:
  if skip is None: bitmaptools.blit(dst, src, x, y, x1=x1, y1=y1, x2=x2, y2=y2)
  else: bitmaptools.blit(dst, src, x, y, x1=x1, y1=y1, x2=x2, y2=y2, skip_source_index=skip)
 else:
  for yy in range(y1, y2):
   for xx in range(x1, x2):
    v = src[xx, yy]
    if v != skip: dst[x + xx - x1, y + yy - y1] = v

def rect(bmp, x0, y0, x1, y1, c):

 if x0 < 0: x0 = 0
 if y0 < 0: y0 = 0
 if x1 > bmp.width: x1 = bmp.width
 if y1 > bmp.height: y1 = bmp.height
 if x1 <= x0 or y1 <= y0: return
 if bitmaptools: bitmaptools.fill_region(bmp, x0, y0, x1, y1, c)
 else:
  for yy in range(y0, y1):
   for xx in range(x0, x1): bmp[xx, yy] = c

def text_w(s, font):

 w = 0
 for ch in s:
  fg = font.get(ch)
  if fg and isinstance(fg, (list, tuple)) and len(fg) > 1 and isinstance(fg[1], int): w += fg[0]
 return w

def text(bmp, s, x, y, c, font, x_max=None, bg=None, cut=False, values=None, height=None):




 lim = bmp.width if x_max is None or x_max > bmp.width else x_max
 if values is None: values = 1 << getattr(bmp, "bits_per_value", 4)
 if bg is None:
  t = 1 if c == 0 else 0
  skip = t
 else:
  t = bg
  skip = None
 key = (id(font), c, t, values, height)
 d = _GL.get(key)
 if d is None: d = _GL[key] = {}
 fast = bitmaptools is not None and y >= 0
 bh = bmp.height
 for ch in s:
  g = d.get(ch)
  if g is None:
   if ch in d: continue
   g = _make(key, d, font, ch, c, t, values, height)
   if g is None: continue
  w = g.width
  if x + w > lim:
   if cut and x < lim: blit(bmp, g, x, y, skip, x2=lim - x)
   break
  if fast and x >= 0 and y + g.height <= bh:
   bitmaptools.blit(bmp, g, x, y, skip_source_index=skip)
  elif x + w > 0: blit(bmp, g, x, y, skip)
  x += w
 return x

def pixels(bmp, data, x, y, w, h=1, start=0):


 if bitmaptools and hasattr(bitmaptools, "arrayblit"):
  bitmaptools.arrayblit(bmp, memoryview(data)[start:start + w * h], x, y, x + w, y + h)
 else:
  for yy in range(h):
   for xx in range(w): bmp[x + xx, y + yy] = data[start + yy * w + xx]
