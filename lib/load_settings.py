import json, os, sys
from __main__ import *




FONTS_DIR = "/fonts"
if FONTS_DIR not in sys.path: sys.path.append(FONTS_DIR)




APPS_DIR = "/apps"

_NOT_APPS = ("lib", "apps", "fonts", "skins", "LICENSE")


_TOP_FOLDER_MARKER = ".installed"


def _is_app(path):
 try: return "__init__.py" in os.listdir(path)
 except OSError: return False


def _valid_app_name(name):
 return isinstance(name, str) and name != "" and "/" not in name and "." not in name and name not in _NOT_APPS


def app_dir(name):




 if _is_app("/" + name): return "/" + name
 return APPS_DIR + "/" + name


def is_installed(name):
 return _valid_app_name(name) and (_is_app(APPS_DIR + "/" + name) or _is_app("/" + name))


def installed_apps():

 names = []
 for base in (APPS_DIR, "/"):
  try: entries = os.listdir(base)
  except OSError: continue
  for name in entries:
   if name in names or not _valid_app_name(name): continue
   if _is_app(base.rstrip("/") + "/" + name): names.append(name)
 return sorted(names, key=lambda n: n.lower())


def make_dirs(path):

 import os
 p = ""
 for part in path.split("/"):
  if not part: continue
  p += "/" + part
  try: os.stat(p)
  except OSError: os.mkdir(p)


def _is_dir(path):
 try: return bool(os.stat(path)[0] & 0x4000)
 except OSError: return False


def _version_number(version):
 try:
  return float(version)
 except ValueError:
  return -1.0


def _version_files(path):
 try:
  entries = os.listdir(path)
 except OSError:
  return []

 return [name[1:] for name in entries if name[0:1] == "v" and name[1:2].isdigit()]


def newest_version(path):





 best = ""
 for version in _version_files(path):
  if not best or _version_number(version) > _version_number(best):
   best = version

 return best


def remove_old_system_versions():





 import os

 keep = newest_version("/")
 removed = []
 for folder, prefix in (("/", "/v"), ("/lib", "/lib/v")):
  for version in _version_files(folder):
   if folder == "/" and version == keep:
    continue

   try:
    os.remove(prefix + version)
    removed.append(prefix + version)
   except OSError as error:
    print("old version file " + prefix + version + ": " + str(error))

 return removed


def apps_to_move():



 names = []
 try: top = os.listdir("/")
 except OSError: return names
 for name in top:
  if not _valid_app_name(name) or not _is_dir("/" + name): continue
  if not (_is_app("/" + name) or _is_app(APPS_DIR + "/" + name)): continue
  try:
   if _TOP_FOLDER_MARKER in os.listdir("/" + name): continue
  except OSError: continue
  names.append(name)
 return names


def _merge_into(src, dst):


 import os
 make_dirs(dst)
 for name in os.listdir(src):
  s, d = src + "/" + name, dst + "/" + name
  if _is_dir(s):
   _merge_into(s, d)
  else:
   try: os.remove(d)
   except OSError: pass
   os.rename(s, d)
 os.rmdir(src)


def move_apps_into_folder(names=None):





 import os
 moved = []
 for name in (apps_to_move() if names is None else names):
  try:
   make_dirs(APPS_DIR)
   if _is_dir(APPS_DIR + "/" + name): _merge_into("/" + name, APPS_DIR + "/" + name)
   else: os.rename("/" + name, APPS_DIR + "/" + name)
   moved.append(name)
  except OSError as e:
   print("move apps: " + name + ": " + str(e))
   break
 return moved

def settings():
 settings = {"ssid":"T-Skylt WIFI",
"password":"dunderskurre",
"autostart":False,
"screensaver":0,
"rotation":0,
"width":64,
"height":32,
"tiles":1,
"repository_url":"https://raw.githubusercontent.com/MatrixBOX-dev/matrixbox/refs/heads/main/",
"repository_file":"repository.txt",
"wifi_power":19,
"ai_provider":"",
"ai_key":"",
"ai_model":"",
"color_correct":False,
"enable_button":1,
"dark_mode":-1,
"keep_setup_network":1,
"ble_setup":0,
"brightness":5}

 try:
  defaults = set(settings)
  with open("settings.txt") as f: settings.update(json.loads(f.read()))
  for key in list(settings):
   if key not in defaults:
    del settings[key]

 except Exception as e:
  print("No previous settings!")
  print(e)

 try: settings["repository_url"] = settings["repository_url"].replace("https://raw.githubusercontent.com/matrixbox", "https://raw.githubusercontent.com/MatrixBOX-dev")
 except: pass

 return settings




app_running = False





led_off = False
wake_hook = None

def wake_app():
 try: return bool(wake_hook and wake_hook())
 except Exception as e: print("wake_hook:", e)
 return False




double_hook = None

def double_press():
 try: double_hook()
 except Exception as e: print("double_hook:", e)



in_app = False



import time as _time
_boot_tag = str(_time.monotonic_ns() & 0xffff)
_notice_n = 0
notices = []

def notify(text, kind="info"):

 global _notice_n
 _notice_n += 1
 now = _time.monotonic()
 notices[:] = [n for n in notices if n[3] > now][-4:]
 notices.append([_boot_tag + "-" + str(_notice_n), str(text)[:200], kind, now + 20])

def pending_notices():
 now = _time.monotonic()
 return [[n[0], n[1], n[2]] for n in notices if n[3] > now]

ERROR_LOG = "/errors.txt"
_last_logged = ""

def error_place(e, frames=3):


 try:
  import traceback
  places = []
  for line in "".join(traceback.format_exception(e)).split("\n"):
   line = line.strip()
   if not line.startswith("File \""): continue
   path = line[6:line.find("\"", 6)]
   num = line[line.find("line ") + 5:].split(",")[0].strip()
   places.append(path.split("/")[-1] + ":" + num)
  return " > ".join(places[-frames:])
 except Exception:
  return ""

def log_error(text):


 global _last_logged
 text = str(text).replace("\n", " ")[:240]
 if text == _last_logged: return
 _last_logged = text
 try:
  try:
   with open(ERROR_LOG) as f: old = f.read()
  except OSError: old = ""
  lines = old.split("\n")[-40:] if old else []
  lines.append("[up " + str(int(_time.monotonic())) + " s] " + text)
  body = "\n".join(l for l in lines if l)
  while len(body) > 3000 and "\n" in body: body = body.split("\n", 1)[1]
  with open(ERROR_LOG, "w") as f: f.write(body + "\n")
 except Exception as e:
  print("log_error:", e)
latest_available_apps = []
