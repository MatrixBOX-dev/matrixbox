from __main__ import *
import digitalio, board, sys, time, microcontroller, supervisor, load_settings




_long_ms = 800
_noise_ms = 40
_bounce_ms = 60
_double_ms = 500

_down_at = None
_up_at = None
_held = False
_short_at = None
_got = []

def _diff(a, b): return ((a - b + 0x10000000) & 0x1fffffff) - 0x10000000

def _double_on():
 return getattr(load_settings, "in_app", False) and getattr(load_settings, "double_hook", None) is not None

def _settle():

 global _down_at, _up_at, _held, _short_at
 if _down_at is None or _up_at is None: return
 ms, up, held = _diff(_up_at, _down_at), _up_at, _held
 _down_at = _up_at = None
 _held = False
 if held or ms < _noise_ms: return
 if ms >= _long_ms:
  _short_at = None
  _got.append(2)
 elif _short_at is not None:
  _short_at = None
  _got.append(3)
 elif _double_on(): _short_at = up
 else: _got.append(1)

def _edge(down, t):

 global _down_at, _up_at, _short_at
 if not down:
  if _down_at is not None and _up_at is None: _up_at = t
  return
 if _down_at is not None:
  if _up_at is None: return
  if _diff(t, _up_at) < _bounce_ms:
   _up_at = None
   return
  _settle()
 if _short_at is not None and _diff(t, _short_at) > _double_ms:
  _short_at = None
  _got.append(1)
 _down_at = t

def _scan():

 global _held, _short_at
 if _keys:
  if _keys.events.overflowed:
   _keys.events.clear()
   _forget()
   _keys.reset()
  while True:
   e = _keys.events.get()
   if not e: break
   _edge(e.pressed, e.timestamp)
 else: _edge(not _pin.value, supervisor.ticks_ms())
 now = supervisor.ticks_ms()
 if _up_at is not None:
  if _diff(now, _up_at) >= _bounce_ms: _settle()
 elif _down_at is not None and not _held and _diff(now, _down_at) >= _long_ms:
  _held = True
  _short_at = None
  _got.append(2)
 if _down_at is None and _short_at is not None and _diff(now, _short_at) > _double_ms:
  _short_at = None
  _got.append(1)

def _forget():
 global _down_at, _up_at, _held, _short_at
 _down_at = _up_at = _short_at = None
 _held = False
 _got.clear()

def time_button():

 _scan()
 return 1 if _down_at is not None and _up_at is None else 0










LEAVE_S = 3
RESTART_S = 8
_pending = 0
_leave_at = None
_leave_n = 0

def _in_app():
 return getattr(load_settings, "in_app", False)

def _toggle():
 try: sys.modules["web_interface"]._led_toggle()
 except Exception as e: print("button led:", e)

def _event(strict):

 global _leave_at, _leave_n
 b = _read_button(strict)
 if b:

  try:
   m = sys.modules.get("message")
   if m and m.clear(): return 0
  except Exception as e: print("message:", e)


  try:
   s = sys.modules.get("screen_schedule")
   if s and s.wake(): return 0
  except Exception as e: print("schedule:", e)
 if b and _in_app():
  if b == 2:
   load_settings.app_running = False
   _leave_at = time.monotonic() + LEAVE_S
   _leave_n = 0
  else:
   if b == 1 or load_settings.led_off: _toggle()
   elif not load_settings.wake_app(): load_settings.double_press()
   return 0
 return b

def _end_app():

 global _leave_n
 if _leave_at is None: return
 _leave_n += 1
 late = time.monotonic() - _leave_at
 if late < 0 or _leave_n < 3: return
 if late > RESTART_S and not time_button():
  try: load_settings.log_error("An app did not close when the button was held: the board restarted")
  except Exception: pass
  microcontroller.reset()
 print("Button: the app is ended by the system")
 raise SystemExit

def app_done():

 global _pending, _leave_at
 _pending = 0
 _leave_at = None

def check_if_button_pressed(strict=True):

 global _pending
 b = _event(strict)
 if _in_app():
  if _pending:
   if not b: b = _pending
   _pending = 0
  if not b: _end_app()
 return b

def poll():

 global _pending
 if not _in_app(): return
 b = _event(True)
 if b: _pending = b
 if load_settings.led_off:
  try:
   import load_screen
   if load_screen.display.brightness: sys.modules["screen_schedule"].panel()
  except Exception as e: print("button panel:", e)
 if not b: _end_app()

def _read_button(strict=True):


 _scan()
 if settings.get("enable_button", 1) == 0:
  _got.clear()
  return 0
 if not _got: return 0
 b = 2 if 2 in _got else _got[-1]
 _got.clear()
 return b

if "S2" in os.uname().machine:
 use_pin = board.IO14
 if "16" in os.listdir(): use_pin = board.IO16
elif "N16" in os.uname().machine: use_pin = board.GPIO4
else: use_pin = board.RX
button = digitalio.DigitalInOut(use_pin)
button.direction = digitalio.Direction.INPUT
button.pull = digitalio.Pull.UP

class _Button:

 @property
 def value(self): return not time_button()

_pin = button
_keys = None
if not button.value: _edge(True, supervisor.ticks_ms())
try: import keypad
except ImportError: keypad = None


if keypad and settings["width"] != 192:
 button.deinit()
 _keys = keypad.Keys((use_pin,), value_when_pressed=False, pull=True)
 button = _Button()
 if _down_at is not None:

  time.sleep(0.05)
  if not len(_keys.events): _forget()

if "S2" in os.uname().machine:  gbutton = digitalio.DigitalInOut(board.IO17)
elif "N16" in os.uname().machine: gbutton = digitalio.DigitalInOut(board.GPIO5)
else: gbutton = digitalio.DigitalInOut(board.TX)
gbutton.direction = digitalio.Direction.INPUT
gbutton.pull = digitalio.Pull.DOWN

last_button_state = False

button_delay = 15000
debounce_delay = 0.2
short_button = 100
long_button = 20000
if settings["width"] == 192 or settings["height"] == 64:
 short_button = 1000
 long_button = 2000
