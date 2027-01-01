import sys, wifi, socketpool, time, os, json, microcontroller, storage

import digitalio, board
_whole = True
try: import ampule
except: _whole = False
try:
 import load_settings
 settings =  load_settings.settings()
except: _whole = False



if not "S2" in os.uname().machine:
 try:
  from load_screen import *
  import check_button
  from check_button import *

 except:
  _whole = False
  def pprint(text, line=0,color=0):
   return
  def time_button(): return
else:
 _whole = False
 def pprint(text, line=0,color=0): return
 def time_button(): return

def check_if_button_pressed_on_boot():
 try:
  return time_button()
 except Exception as e:
  print(e)
  return 1

def lock():
 storage.disable_usb_drive()
 storage.remount("/", False)




def _drive():

 if "unlock" in os.listdir():
  lock()
  try: os.remove("unlock")
  except: pass
  storage.enable_usb_drive()
  pprint("Unlocked drive",  line=1, color="red")
  time.sleep(1)
  return True
 if check_if_button_pressed_on_boot():
  pprint("Unlocked drive",  line=1, color="red")
  time.sleep(1)
  return True


 lock()
 return False

def _tidy():
 try: os.remove("code.py")
 except: pass
 try: os.remove("reboot_required")
 except: pass




_STACK_KEY = "CIRCUITPY_PYSTACK_SIZE"
_STACK = 4096








_HEAP_KEY = "CIRCUITPY_HEAP_START_SIZE"
_HEAP = 1572864

def _stack():


 want = ((_STACK_KEY, _STACK), (_HEAP_KEY, _HEAP))
 try:
  if all([int(os.getenv(k) or 0) >= v for k, v in want]): return True
 except Exception: pass
 try:
  try:
   with open("/settings.toml") as f: lines = f.read().split("\n")
  except OSError: lines = []
  lines = [l for l in lines if not l.strip().startswith((_STACK_KEY, _HEAP_KEY))]
  while lines and not lines[-1].strip(): lines.pop()
  for k, v in want: lines.append(k + "=" + str(v))
  with open("/settings.toml", "w") as f: f.write("\n".join(lines) + "\n")
 except Exception as e: print("settings.toml:", e)
 return False















def _system():

 if _usb: return None
 if not _stack() or not _whole: return None
 try:
  check_button._scan()
  check_button._forget()
 except Exception: pass
 try:


  same, read = settings, load_settings.settings
  def again():
   load_settings.settings = read
   return same
  load_settings.settings = again
  with open("/main.py") as f: text = f.read()
  return compile(text, "main.py", "exec")
 except Exception as e:
  _stopped(e)
  return None

def _stopped(e):
 try:
  at = load_settings.error_place(e)
  load_settings.log_error("The system stopped (" + type(e).__name__ + ": " + str(e) + (", at " + at if at else "") + "). It starts again, with USB.")
 except Exception: pass
 try: print("boot.py: the system stopped:", repr(e))
 except Exception: pass

_usb = _drive()
_tidy()
_code = _system()


del lock, _drive, _tidy, _system, _stack






if _code:
 try: exec(_code, globals())


 except SystemExit: pass
 except BaseException as _e: _stopped(_e)
