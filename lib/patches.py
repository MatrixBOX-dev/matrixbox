from __main__ import *
import builtins
import os
import sys
import time
import __main__
import load_screen



















SETTLE_S = 0.1

_real_os = os
_real_open = open

_depth = 0
_was_hidden = False


def _root():
 return load_screen.display.root_group


def _enter():
 global _depth, _was_hidden
 if _depth == 0:
  try:
   _was_hidden = _root().hidden
   _root().hidden = True
   load_screen.display.refresh()
  except Exception as e:
   print("diskguard: blank failed:", e)
 _depth += 1


def _leave():
 global _depth
 if _depth <= 0:
  return
 _depth -= 1
 if _depth == 0:
  time.sleep(SETTLE_S)
  try:
   _root().hidden = _was_hidden
   load_screen.display.refresh()
  except Exception as e:
   print("diskguard: restore failed:", e)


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


print("Patching disk writes")
builtins.open = _open_hook
_guarded_os = _GuardedOs()
sys.modules["os"] = _guarded_os
__main__.os = _guarded_os
