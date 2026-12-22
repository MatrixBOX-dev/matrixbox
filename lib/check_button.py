from __main__ import *
import digitalio, board, sys
def time_button():
 return 1 - button.value

_btn_state = 0
_btn_time = 0
_release_time = 0
_long_threshold = 0.8
_noise_threshold = 0.04

def check_if_button_pressed(strict=True):





 b = _read_button(strict)
 if b:
  try:
   s = sys.modules.get("screen_schedule")
   if s and s.wake(): return 0
  except Exception as e: print("schedule:", e)
 if b == 1 and getattr(load_settings, "in_app", False) and not load_settings.led_hook:
  try:
   sys.modules["web_interface"]._led_toggle()
   return 0
  except Exception as e: print("button led:", e)
 return b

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
