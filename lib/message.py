






















import time, displayio
import load_screen, load_settings, mxdraw
from font_mini import font_mini
from font_small import font_small
from font_large import font_large

MAX_TEXT = 200
MAX_S = 600
PAGE_S = 3


_COLOURS = {"orange": (255, 138, 31), "white": (240, 240, 246), "red": (255, 60, 60), "green": (60, 220, 90),
"blue": (70, 150, 255), "yellow": (255, 210, 40), "pink": (255, 90, 170), "light_blue": (120, 200, 255)}

_group = None
_bmp = None
_saved = None
_until = 0.0
_pages = []
_font = None
_page = 0
_next_page = 0.0
_woke = ""


def showing():
 return _group is not None


def _rgb(colour):
 c = str(colour or "orange").strip().lower().replace(" ", "_")
 if c in _COLOURS: return _COLOURS[c]
 if len(c) == 7 and c[0] == "#":
  try: return tuple(int(c[i:i + 2], 16) for i in (1, 3, 5))
  except ValueError: pass
 return _COLOURS["orange"]


def _has(font, text):
 for ch in text:
  if ch != " " and ch not in font: return False
 return True


def _wrap(text, font, w):

 lines, cut = [], False
 for para in text.split("\n"):
  line = ""
  for word in para.split(" "):
   if not word: continue
   both = line + " " + word if line else word
   if mxdraw.text_w(both, font) <= w:
    line = both
    continue
   if line: lines.append(line)
   while mxdraw.text_w(word, font) > w and len(word) > 1:
    n = len(word) - 1
    while n > 1 and mxdraw.text_w(word[:n], font) > w: n -= 1
    lines.append(word[:n])
    word = word[n:]
    cut = True
   line = word
  if line: lines.append(line)
 return lines, cut


def _pitch(font):

 return font["fontheight"] + (1 if font is font_mini else 0)


def _layout(text, w, h):

 for font in (font_large, font_small):
  if not _has(font, text): continue
  lines, cut = _wrap(text, font, w)
  if not cut and len(lines) * _pitch(font) <= h + 2: return font, [lines]
 lines, _ = _wrap(text.lower(), font_mini, w)
 rows = max(1, (h + 1) // 6)
 return font_mini, [lines[i:i + rows] for i in range(0, len(lines), rows)]


def _draw():
 lines, font = _pages[_page], _font
 w, h = _bmp.width, _bmp.height
 _bmp.fill(0)
 p = _pitch(font)

 ink = len(lines) * p - (1 if font is font_mini else (1 if font is font_small else 3))
 y = max(0, (h - ink) // 2)
 for s in lines:

  x = (w - mxdraw.text_w(s, font) - 1) // 2
  mxdraw.text(_bmp, s, x if x > -1 else -1, y, 1, font, values=2)
  y += p
 d = load_screen.display
 if d.root_group is not _group:
  global _saved
  _saved = d.root_group
  d.root_group = _group
 d.refresh()


def _wake():

 global _woke
 import sys
 sch = sys.modules.get("screen_schedule")
 if sch and sch.wake():
  _woke = "schedule"
 elif load_settings.led_off:
  sys.modules["web_interface"]._led_toggle()
  _woke = "led"


def _sleep_again():
 global _woke
 how, _woke = _woke, ""
 if not how: return
 try:
  import sys
  if how == "schedule":
   sch = sys.modules.get("screen_schedule")
   if sch: sch.unwake()
  elif not load_settings.led_off:
   sys.modules["web_interface"]._led_toggle()
 except Exception as e: print("message:", e)


def show(text, seconds=10, colour=None, wake=False):

 global _group, _bmp, _until, _pages, _font, _page, _next_page
 text = " ".join(str(text).replace("\r", "").replace("\t", " ").split(" "))[:MAX_TEXT].strip()
 if not text: return False, 0, 0
 sch = None
 try:
  import sys
  sch = sys.modules.get("screen_schedule")
 except Exception: pass
 if load_settings.led_off or (sch and sch.dark()):
  if not wake: return False, 0, 0
  _wake()
  if load_settings.led_off or (sch and sch.dark()): return False, 0, 0
 d = load_screen.display
 w, h = d.width, d.height
 if _bmp is None or _bmp.width != w or _bmp.height != h:
  clear(False)
  _bmp = displayio.Bitmap(w, h, 2)
 pal = displayio.Palette(2)
 pal[0] = 0
 pal[1] = _rgb(colour)
 g = displayio.Group()
 g.append(displayio.TileGrid(_bmp, pixel_shader=pal))
 _font, _pages = _layout(text, w, h)
 try: seconds = float(seconds)
 except Exception: seconds = 10
 seconds = max(1, min(MAX_S, seconds), PAGE_S * len(_pages) if len(_pages) > 1 else 1)
 now = time.monotonic()
 _until = now + seconds
 _page = 0
 _next_page = now + seconds / len(_pages)
 if _group is not None and d.root_group is _group:
  d.root_group = g
 _group = g
 _draw()
 return True, seconds, len(_pages)


def clear(sleep=True):


 global _group, _saved, _pages, _woke
 if _group is None: return False
 g, back = _group, _saved
 _group = _saved = None
 _pages = []
 try:
  d = load_screen.display

  if d.root_group is g:
   d.root_group = back if back is not None else load_screen.rf_group
   d.refresh()
 except Exception as e: print("message:", e)
 if sleep: _sleep_again()
 else: _woke = ""
 return True


def tick():
 global _saved, _page, _next_page
 if _group is None: return
 now = time.monotonic()
 if now >= _until:
  clear()
  return
 try:
  d = load_screen.display
  if d.root_group is not _group:


   _saved = d.root_group
   d.root_group = _group
   d.refresh()
  if len(_pages) > 1 and now >= _next_page:
   _page = (_page + 1) % len(_pages)
   _next_page = now + max(PAGE_S, (_until - now) / max(1, len(_pages) - _page))
   _draw()
 except Exception as e:
  print("message:", e)
  clear()
