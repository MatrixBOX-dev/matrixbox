from __main__ import *
import displayio, board, framebufferio, microcontroller, load_settings, os, sys, time
from rgbmatrix import RGBMatrix
from microcontroller import watchdog
from font_mini import font_mini
from font_small import font_small
from font_large import font_large


try: import mxdraw as _md
except Exception: _md = None


_cc = str(settings.get("color_correct","")).lower() not in ("","false","0")
_sw = lambda p: [p[0],p[2],p[1],p[3],p[5],p[4]] if _cc else p
_bit_depth = 4









_limited = None

def _power_limited():
 global _limited
 if _limited is None:
  _limited = False
  try:
   import power_guard
   if power_guard.applies():
    st = power_guard.read_state() or {}

    _limited = st.get("status") in ("limited", "testing")
  except Exception as e: print("power state:", e)
 return _limited

def _depth(want):
 if int(settings["width"]) * int(settings["height"]) >= 128 * 64: return 5 if _power_limited() else 4
 return want








def _build_matrix(bit_depth):
 try: RGBMatrix.deinit(matrix)
 except: print("First instance")



 machine = os.uname().machine
 if machine == "Waveshare ESP32-S3-Zero with ESP32S3":
  addr_pins_placeholder = [board.IO7, board.IO8, board.IO9, board.IO10]
  rgb_pins_placeholder = [board.IO1,board.IO3,board.IO2, board.IO4,board.IO6,board.IO5]
  if settings["height"] == 64 or settings["height"] == 128:
   addr_pins_placeholder.append(board.IO17)
   rgb_pins_placeholder = [board.IO1,board.IO2,board.IO3, board.IO4,board.IO5,board.IO6]
  return RGBMatrix(width=settings["width"], height=settings["height"], bit_depth=bit_depth,
rgb_pins=_sw(rgb_pins_placeholder),
addr_pins = addr_pins_placeholder,
clock_pin=board.IO11, latch_pin=board.IO12, output_enable_pin=board.IO13, tile=settings["tiles"],
serpentine=False, doublebuffer=True)
 elif "N8R8" in machine or "N16R8" in machine:
  addr_pins_placeholder = [board.GPIO3, board.GPIO8, board.GPIO18, board.GPIO17]
  if settings["height"] == 64: addr_pins_placeholder.append(board.GPIO21)
  return RGBMatrix(width=settings["width"], height=settings["height"], bit_depth=bit_depth,
rgb_pins=_sw([board.GPIO1,board.GPIO2,board.GPIO42, board.GPIO41,board.GPIO40,board.GPIO39]),
addr_pins = addr_pins_placeholder,
clock_pin=board.GPIO12, latch_pin=board.GPIO13, output_enable_pin=board.GPIO14, tile=settings["tiles"],
serpentine=False, doublebuffer=True)
 elif "S2" in machine:
  xpin = (board.IO9)
  if "21" in os.listdir(): xpin = (board.IO21)
  a1pin = (board.IO7)
  a2pin = (board.IO8)
  a3pin = xpin
  a4pin = (board.IO10)
  if "806599e1c20" in os.listdir():
   a1pin = (board.IO37)
   a2pin = (board.IO38)
   a3pin = (board.IO39)
   a4pin = (board.IO40)
  _rgb_pins = [board.IO1,board.IO2,board.IO3,board.IO4,board.IO5,board.IO6] if not "reverse" in os.listdir() else [board.IO1,board.IO3,board.IO2, board.IO4,board.IO6,board.IO5]
  return RGBMatrix(
width=settings["width"], height=settings["height"], bit_depth=bit_depth,
rgb_pins=_rgb_pins,
addr_pins=[a1pin, a2pin, a3pin, a4pin],
clock_pin=board.IO11, latch_pin=board.IO12, output_enable_pin=board.IO13, tile=1,
serpentine=False, doublebuffer=True)

def _geometry():








 color_correct = str(settings.get("color_correct","")).lower() not in ("","false","0")
 return (int(settings["width"]), int(settings["height"]), int(settings["tiles"]), color_correct, _bit_depth)

_last_geometry = None



_power_budget = None

def _guard(d):
 if not _power_budget: return d
 try:
  import power_guard
  return power_guard.Guarded(d, matrix, _power_budget)
 except Exception as e:
  print("power guard:", e)
  return d

def set_power_budget(budget):

 global _power_budget, display
 _power_budget = budget
 display = _guard(getattr(display, "_r", display))
 _sync_dependent_modules()

def _sync_dependent_modules():







 live = {"matrix": matrix, "display": display, "window": window,
"palette": palette, "rf_group": rf_group, "tile_groupgroup": tile_groupgroup}
 for mod in sys.modules.values():
  d = getattr(mod, "__dict__", None)
  if not d: continue
  for name, value in live.items():
   if name in d: d[name] = value

def init_display(bit_depth=None, _fallback=False):












 global matrix, display, window, palette, rf_group, tile_groupgroup, line_window, _overlays, _cc, _last_geometry, _bit_depth
 if bit_depth is not None: _bit_depth = bit_depth
 if not _fallback: _bit_depth = _depth(_bit_depth)
 _cc = str(settings.get("color_correct","")).lower() not in ("","false","0")
 if _last_geometry is not None and _geometry() == _last_geometry:
  return
 try:
  displayio.release_displays()

  matrix = _build_matrix(_bit_depth)

  try: microcontroller.cpu.frequency = 160000000
  except: pass
  print("--------------------------------------------------------- ")
  print(" CHIP:           ", os.uname().machine)
  print(" FREQUENCY:      ", microcontroller.cpu.frequency)
  print("--------------------------------------------------------- ")

  display = framebufferio.FramebufferDisplay(matrix, auto_refresh=False, rotation=settings["rotation"])
  rf_group = displayio.Group()
  display.root_group = rf_group
  display.refresh()
  display.root_group.hidden = True
  rows = int((settings["height"]*1/32))
  print(rows)
  _max_dim = max(settings["width"], settings["height"] * rows)
  window = displayio.Bitmap(_max_dim, _max_dim, 16)
  line_window = []
  _overlays = []
  palette = displayio.Palette(20, dither=False)

  tile_group = displayio.TileGrid(window, pixel_shader=palette)
  rf_group = displayio.Group()
  tile_groupgroup = displayio.Group()
  tile_groupgroup.append(tile_group)
  rf_group.append(tile_groupgroup)
  display.root_group = rf_group

  palette[0] = (0)
  palette[1] = (50,50,00)
  palette[2] = (100,100,100)
  palette[3] = (0, 59, 122)
  palette[4] = (100,0,0)
  palette[5] = (20,20,20)
  palette[6] = (20,20,40)
  palette[7] = (0, 100, 10)
  palette[8] = (0, 0, 100)
  palette[9] = (0, 30, 3)
  palette[11] = (50,30,0)
  palette[12] = (0,0,100)





  display.refresh()

  _last_geometry = _geometry()
  display = _guard(display)
  _sync_dependent_modules()

  try:
   _sch = sys.modules.get("screen_schedule")
   if _sch: _sch.rebuilt()
  except Exception as e: print("schedule:", e)
 except Exception as e:



  print("init_display failed:", e)


  if _bit_depth > 4:
   try: load_settings.log_error("Display at bit depth {} failed ({}), running at 4".format(_bit_depth, e))
   except Exception: pass
   _bit_depth = 4
   _last_geometry = None
   return init_display(4, _fallback=True)
  print("falling back to full reset")
  microcontroller.reset()

init_display()


currentfont = font_mini
currentcolor = "white"
_overlays = []

def display_width():
 return display.width

def display_height():
 return display.height

def strlen(_string, font_size=font_mini):
 if font_size==font_mini: _string = _string.lower()
 return sum(font_size[c][0] for c in _string if c in font_size)

def _current_window():
 return window

_color_map = {"black":0,"yellow":1,"brightwhite":2,"bright_white":2,"bright-white":2,"blue":3,"red":4,"white":5,"light_blue":6,"green":7,"grey":8,"black2":9,"pink":10,"orange":11}

def pprint(string, line=False, color="white", font=font_mini, _refresh=True, clear=True, top_offset=0, window=None, _clearscreen=True, hr=None, slow=False, block=False, shadow_color=0, overlay=False):
 if window is None: window = _current_window()
 _is_mini = (font == font_mini)
 global line_window
 _c = color if isinstance(color, int) else _color_map.get(color, 5)
 fh = font["fontheight"]
 max_lines = int(5 * (display.height * 1 / 32))
 offs = 1 + top_offset


 if _clearscreen and hr is not None:
  pad_char = hr.lower() if _is_mini else hr
  if pad_char in font:
   cw = font[pad_char][0]
   remaining = settings["width"] - strlen(string, font)
   if remaining > 0 and cw > 0:
    string = string + hr * (remaining // cw)

 if overlay:

  lin = line if ("int" in str(type(line)) and line) else 0
  if "int" in str(type(line)) and line == -1: lin = max_lines - 1
  _overlays.append((string, lin, _c, font, _is_mini, fh, offs, block, shadow_color))
  _draw_line(window, string, lin, _c, font, _is_mini, fh, offs, False, block, shadow_color)
  if slow or _refresh: refresh()
  return

 if "int" in str(type(line)):
  lin = line if line else 0
  if line == -1: lin = max_lines - 1
  while len(line_window) <= lin:
   line_window.append("")
  line_window[lin] = string
  _draw_line(window, string, lin, _c, font, _is_mini, fh, offs, clear, block, shadow_color)
  if _clearscreen and hr is None:
   _clear_row_remainder(window, strlen(string, font), lin, fh, offs)
 else:
  line_window.append(string)
  if len(line_window) > max_lines: line_window.pop(0)
  for lin, stringline in enumerate(line_window):
   _draw_line(window, stringline, lin, _c, font, _is_mini, fh, offs, clear, block, shadow_color)
   if _clearscreen:
    _clear_row_remainder(window, strlen(stringline, font), lin, fh, offs)

 cleared_lines = set()
 for ov in _overlays:
  if ov[1] not in cleared_lines:
   _clear_row_remainder(window, 0, ov[1], ov[5], ov[6])
   cleared_lines.add(ov[1])
 for ov in _overlays:
  _draw_line(window, ov[0], ov[1], ov[2], ov[3], ov[4], ov[5], ov[6], False, ov[7], ov[8])

 if slow or _refresh: refresh()

def _draw_line(win, string, lin, _c, font, _is_mini, fh, offs, clear, block, shadow_color, x0=0):
 px = x0
 y_base = (6 * lin) + offs
 max_x = win.width
 chars = []
 for ch in str(string):
  if _is_mini: ch = ch.lower()
  if ch not in font: ch = "_"
  glyph = font[ch]
  gw = glyph[0]
  if px + gw > max_x:
   break
  chars.append((ch, glyph, gw, px))
  px += gw
 if _md is not None:

  _v = 1 << getattr(win, "bits_per_value", 4)
  _t = 1 if shadow_color == 0 else 0
  if block:
   for ch, glyph, gw, px_off in chars:
    g = _md.glyph(font, ch, shadow_color, _t, _v, fh)
    if g is not None: _md.blit(win, g, px_off + 1, y_base + 1, _t)
  _solid = clear and not block
  _t = 1 if _c == 0 else 0
  for ch, glyph, gw, px_off in chars:
   if isinstance(glyph[1], int):
    if _solid: g = _md.glyph(font, ch, _c, 0, _v, fh)
    else: g = _md.glyph(font, ch, _c, _t, _v, fh)
    if g is not None: _md.blit(win, g, px_off, y_base, None if _solid else _t)
   else:
    for w in range(gw):
     for h in range(fh):
      win[w + px_off, h + offs] = int(glyph[h + 1][w])
  return

 if block:
  for ch, glyph, gw, px_off in chars:
   is_bitmap = isinstance(glyph[1], int)
   if is_bitmap:
    for w in range(gw):
     inv_w = gw - w
     for h in range(fh):
      bit = (glyph[h + 1] >> inv_w) & 1
      if bit:
       sx = w + px_off + 1
       sy = y_base + h + 1
       if 0 <= sx < win.width and 0 <= sy < win.height:
        win[sx, sy] = shadow_color

 for ch, glyph, gw, px_off in chars:
  is_bitmap = isinstance(glyph[1], int)
  if is_bitmap:
   for w in range(gw):
    inv_w = gw - w
    for h in range(fh):
     y = y_base + h
     bit = (glyph[h + 1] >> inv_w) & 1
     if bit:
      win[w + px_off, y] = _c
     elif clear and not block:
      win[w + px_off, y] = 0
  else:
   for w in range(gw):
    for h in range(fh):
     win[w + px_off, h + offs] = int(glyph[h + 1][w])

def _clear_row_remainder(win, text_px_width, lin, fh, offs):
 y_base = (6 * lin) + offs
 x_start = text_px_width
 x_end = min(win.width, settings["width"])
 if _md is not None:
  _md.rect(win, x_start, y_base, x_end, y_base + fh, 0)
  return
 for x in range(x_start, x_end):
  for h in range(fh):
   win[x, y_base + h] = 0

"""def clearscreen():
    global line_window
    window.fill(0)
    line_window = []
    refresh()"""

def scroll_line(new_text, line_num=-1, color="yellow"):

 global line_window
 _font = font_mini
 fh = _font["fontheight"]
 max_lines = int(5 * (display.height // 32))
 lin = max_lines - 1 if line_num == -1 else line_num
 y_base = (6 * lin) + 1
 w = display.width
 _c = color if isinstance(color, int) else _color_map.get(color, 5)
 new_lower = new_text.lower()
 if _md is not None and w > 0:

  src = displayio.Bitmap(w, fh, 16)
  _md.text(src, "".join([ch if ch in _font else "_" for ch in new_lower]), 0, 0, _c, _font, cut=True, height=fh)
  for frame in range(8):
   for x in range(frame, w, 8):
    _md.blit(window, src, x, y_base, x1=x, x2=x + 1)
   display.refresh()
   time.sleep(0.02)
  while len(line_window) <= lin:
   line_window.append("")
  line_window[lin] = new_text
  return
 cols = []
 for ch in new_lower:
  if ch not in _font: ch = "_"
  g = _font[ch]
  gw = g[0]
  for wx in range(gw):
   inv_w = gw - wx
   col = []
   for h in range(fh):
    col.append(_c if (g[h + 1] >> inv_w) & 1 else 0)
   cols.append(col)
 for frame in range(8):
  for x in range(frame, w, 8):
   for hi in range(fh):
    window[x, y_base + hi] = cols[x][hi] if x < len(cols) else 0
  display.refresh()
  time.sleep(0.02)
 while len(line_window) <= lin:
  line_window.append("")
 line_window[lin] = new_text


def roll_line(new_text, old_text="", line_num=-1, color="yellow", step=1):


 _font = font_mini
 fh = _font["fontheight"]
 max_lines = int(5 * (display.height // 32))
 lin = max_lines - 1 if line_num == -1 else line_num
 y_base = (6 * lin) + 1
 w = display.width
 _c = color if isinstance(color, int) else _color_map.get(color, 5)
 if _md is not None:

  _o = "".join([ch if ch in _font else "_" for ch in old_text.lower()])
  _n = "".join([ch if ch in _font else "_" for ch in new_text.lower()])
  n = min(w, max(_md.text_w(_o, _font), _md.text_w(_n, _font)))
  strip = None
  if n > 0:
   strip = displayio.Bitmap(n, 2 * fh + 1, 16)
   _md.text(strip, _o, 0, 0, _c, _font, cut=True, height=fh)
   _md.text(strip, _n, 0, fh + 1, _c, _font, cut=True, height=fh)
  f = 0
  while f < fh + 1:
   f = min(fh + 1, f + step)
   if strip is not None: _md.blit(window, strip, 0, y_base, y1=f, y2=f + fh)
   display.refresh()
  return
 def _cols(text):
  out = []
  for ch in text.lower():
   if ch not in _font: ch = "_"
   g = _font[ch]
   gw = g[0]
   for wx in range(gw):
    if len(out) >= w: return out
    sh = gw - wx
    out.append([_c if (g[h + 1] >> sh) & 1 else 0 for h in range(fh)])
  return out
 old, new = _cols(old_text), _cols(new_text)
 n = max(len(old), len(new))
 blank = [0] * fh

 strip = [(old[x] if x < len(old) else blank) + [0] + (new[x] if x < len(new) else blank) for x in range(n)]
 del old, new
 f = 0
 while f < fh + 1:
  f = min(fh + 1, f + step)
  for x in range(n):
   s = strip[x]
   for h in range(fh):
    window[x, y_base + h] = s[f + h]
  display.refresh()

def position_dots(index, count, line_num=-1, color="brightwhite", others="orange", _refresh=False):


 max_lines = int(5 * (display.height // 32))
 lin = max_lines - 1 if line_num == -1 else line_num
 y = (6 * lin) + 7
 w = display.width
 if y >= display.height: return
 _on = color if isinstance(color, int) else _color_map.get(color, 5)
 _off = others if isinstance(others, int) else _color_map.get(others, 5)
 if _md is not None: _md.rect(window, 0, y, w, y + 1, 0)
 else:
  for x in range(w): window[x, y] = 0
 if count < 2: return
 count = min(count, (w - 2) // 2)
 for i in range(count):
  window[1 + i * 2, y] = _on if i == index else _off
 if _refresh: display.refresh()

def refresh(): display.refresh()

def pcenter(rows, _refresh=True):



 win = _current_window()
 _w = display.width
 out = []
 for text, color in rows:
  text = str(text).strip()
  while text:
   n = len(text)
   while n > 1 and strlen(text[:n]) > _w: n -= 1
   if n < len(text) and " " in text[1:n + 1]: n = text.rindex(" ", 1, n + 1)
   out.append((text[:n].strip(), color)); text = text[n:].strip()
 top = max(0, (display.height - (6 * len(out) - 1)) // 2)
 for i, (t, c) in enumerate(out):
  _c = c if isinstance(c, int) else _color_map.get(c, 5)
  _draw_line(win, t, i, _c, font_mini, True, font_mini["fontheight"], top, False, False, 0,
x0=max(0, (_w - strlen(t)) // 2))
 if _refresh: refresh()

def clearscreen(on_or_off=False, lines=False):
 global line_window, _overlays
 hidden = on_or_off or load_settings.led_off



 _guard = sys.modules.get("patches")
 try: held = _guard is not None and _guard.defer(hidden)
 except Exception: held = False
 if not held: display.root_group.hidden = hidden
 if lines:
  window.fill(0)
  line_window = []
  _overlays = []
 refresh()

def pset(x,y,c):
 window[x,y] = c

def apply_display_settings():
 try: wifi.radio.tx_power = float(settings["wifi_power"])
 except: pass

 if _geometry() != _last_geometry:




  init_display()
 else:
  new_r = int(settings["rotation"])
  if display.rotation != new_r:
   display.rotation = new_r
