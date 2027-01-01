from __main__ import *
import builtins
import microcontroller
import os
import sys
import time
import __main__
import ampule
import load_screen
import load_settings




















SETTLE_S = 0.1













HOLD_S = 0.5







WRITE_HZ = 160000000

_real_os = os
_real_open = open

schedule = None
checkin = None
brightness = None
message = None

_depth = 0
_was_hidden = False
_led_at_entry = False
_running = False
_restore_at = None
_burst = False
_speed = None


def _slow():
 global _speed
 try:
  _hz = microcontroller.cpu.frequency
  if _hz > WRITE_HZ:
   microcontroller.cpu.frequency = WRITE_HZ
   _speed = _hz
 except Exception as e:
  print("diskguard: speed", e)


def _fast():
 global _speed
 if _speed is None:
  return
 _hz, _speed = _speed, None
 try:

  if microcontroller.cpu.frequency == WRITE_HZ:
   microcontroller.cpu.frequency = _hz
 except Exception as e:
  print("diskguard: speed", e)


def _root():
 return load_screen.display.root_group


def _panel(on):




 try:
  if on and schedule and schedule.dark(): return
  load_screen.display.brightness = 1.0 if on else 0.0
 except Exception as e:
  print("diskguard: panel", on, e)


def _enter():
 global _depth, _was_hidden, _led_at_entry, _restore_at
 if _depth == 0:
  _slow()
  _panel(False)
  try:
   if _restore_at is None:
    _was_hidden = _root().hidden
    _led_at_entry = load_settings.led_off
   _restore_at = None
   _root().hidden = True
   load_screen.display.refresh()
  except Exception as e:
   print("diskguard: blank failed:", e)
 _depth += 1


def _restore():
 global _restore_at, _burst
 _restore_at = None
 _burst = False
 try:
  hidden = _was_hidden
  if load_settings.led_off != _led_at_entry:
   hidden = load_settings.led_off
  _root().hidden = hidden
  load_screen.display.refresh()
 except Exception as e:
  print("diskguard: restore failed:", e)
 _panel(True)


def _leave():
 global _depth, _restore_at
 if _depth <= 0:
  return
 _depth -= 1
 if _depth == 0:
  _fast()
  if _running:
   _restore_at = time.monotonic() + HOLD_S
  else:
   time.sleep(SETTLE_S)
   _restore()


class _Quiet:

 def __enter__(self):
  _enter()
  return self

 def __exit__(self, *exc):
  _leave()
  return False


class _GuardedFile:



 def __init__(self, f):
  self._f = f
  self._held = True

 def _release(self):
  if self._held:
   self._held = False
   _leave()

 def close(self):
  try:
   self._f.close()
  finally:
   self._release()

 def __getattr__(self, name):
  return getattr(self._f, name)

 def __enter__(self):
  return self

 def __exit__(self, *exc):
  self.close()
  return False

 def __del__(self):


  self._release()


def _open_hook(file, mode="r", *args, **kwargs):
 if "w" in mode or "a" in mode or "x" in mode or "+" in mode:
  _enter()
  try:
   f = _real_open(file, mode, *args, **kwargs)
  except Exception:
   _leave()
   raise
  return _GuardedFile(f)
 return _real_open(file, mode, *args, **kwargs)


class _GuardedOs:



 def __getattr__(self, name):
  return getattr(_real_os, name)

 def remove(self, path):
  with _Quiet():
   return _real_os.remove(path)

 def rmdir(self, path):
  with _Quiet():
   return _real_os.rmdir(path)

 def mkdir(self, path, *args, **kwargs):
  with _Quiet():
   return _real_os.mkdir(path, *args, **kwargs)

 def rename(self, old, new):
  with _Quiet():
   return _real_os.rename(old, new)


def defer(hidden):


 global _was_hidden
 if _depth == 0 and _restore_at is None:
  return False
 _was_hidden = hidden
 return True


def holding():

 return _depth > 0 or _restore_at is not None


def tick():



 if _restore_at is not None and _depth == 0 and time.monotonic() >= _restore_at:
  _restore()


def burst():


 global _burst
 _burst = True


def release():


 if _restore_at is None or _depth != 0:
  return
 wait = _restore_at - time.monotonic()
 if wait > 0:
  time.sleep(min(wait, HOLD_S))
 _restore()


_real_listen = ampule.listen


def _listen(*args, **kwargs):
 global _running
 _running = True
 try:
  _answer = _real_listen(*args, **kwargs)
 finally:
  if _burst: tick()
  else: release()
  if schedule: schedule.tick()
  if checkin: checkin.tick()
  if brightness: brightness.tick()
  if message: message.tick()


 _button = getattr(sys.modules.get("check_button"), "poll", None)
 if _button: _button()
 return _answer


print("Patching disk writes")
ampule.listen = _listen
builtins.open = _open_hook
_guarded_os = _GuardedOs()
sys.modules["os"] = _guarded_os
__main__.os = _guarded_os


for _m in list(sys.modules.values()):
 try:
  if getattr(_m, "os", None) is _real_os:
   _m.os = _guarded_os
 except Exception:
  pass
