from __main__ import *
import digitalio, board, sys, time, microcontroller, load_settings
def time_button():
 return 1 - button.value

_btn_state = 0
_btn_time = 0
_release_time = 0
_long_threshold = 0.8
_noise_threshold = 0.04








LEAVE_S = 3
RESTART_S = 8
_pending = 0
_pending_at = 0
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
   s = sys.modules.get("screen_schedule")
   if s and s.wake(): return 0
  except Exception as e: print("schedule:", e)
 if b and _in_app():
  if b == 2:
   load_settings.app_running = False
   _leave_at = time.monotonic() + LEAVE_S
   _leave_n = 0
  elif not load_settings.led_hook:
   _toggle()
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

 global _pending, _pending_at
 if not _in_app(): return
 b = _event(True)
 now = time.monotonic()
 if b and _pending != 2:
  _pending = b
  _pending_at = now
 elif _pending == 1 and now - _pending_at > 1:
  _pending = 0
  _toggle()
 if load_settings.led_off:
  try:
   import load_screen
   if load_screen.display.brightness: sys.modules["screen_schedule"].panel()
  except Exception as e: print("button panel:", e)
 if not b: _end_app()

def _read_button(strict=True):
 global _btn_state, _btn_time, _release_time
 if settings.get("enable_button", 1) == 0:
  return 0
 now = time.monotonic()
 pressed = time_button()

 if _btn_state == 0:
  if pressed:
   _btn_time = now
   _btn_state = 1
  return 0

 if _btn_state == 1:
  if strict and now - _btn_time < _noise_threshold:
   return 0
  if not pressed:
   _btn_state = 0
   return 0
  _btn_state = 2
  return 0

 if _btn_state == 2:
  if now - _btn_time >= _long_threshold:
   _btn_state = 3
   return 2
  if not pressed:

   _release_time = now
   _btn_state = 4
  return 0

 if _btn_state == 3:
  if not pressed:
   _btn_state = 0
  return 0

 if _btn_state == 4:
  if pressed:
   _btn_state = 2
   return 0
  if now - _release_time >= debounce_delay:
   _btn_state = 0
   return 1
  return 0

 return 0



if "S2" in os.uname().machine:
 use_pin = board.IO14
 if "16" in os.listdir(): use_pin = board.IO16
 button = digitalio.DigitalInOut(use_pin)
elif "N16" in os.uname().machine: button = digitalio.DigitalInOut(board.GPIO4)

else: button = digitalio.DigitalInOut(board.RX)
button.direction = digitalio.Direction.INPUT
button.pull = digitalio.Pull.UP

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
