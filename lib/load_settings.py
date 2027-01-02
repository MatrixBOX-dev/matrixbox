import json, os, sys
from __main__ import *

# Shared fonts live in /fonts (since system 1.020). Searched after /lib, so the system fonts
# (lib/font_mini.py, font_small.py, font_large.py) always come from /lib: an older system's
# installer does not download the fonts folder, and the board must start without it.
FONTS_DIR = "/fonts"
if FONTS_DIR not in sys.path: sys.path.append(FONTS_DIR)

# Installed apps live in /apps/<name> (since system 1.020). Before that they were folders in
# the top folder, and an app that is still there (a 3rd party app, or a board whose drive was
# read-only when the apps were moved) is found there too.
APPS_DIR = "/apps"
# Top folders that are never apps (so "apps" and "fonts" cannot be app names)
_NOT_APPS = ("lib", "apps", "fonts", "skins", "LICENSE")
# A folder with this file was installed by a bootstrapper (3rd party apps). Such an app may
# name its own folder in its code ("/departuresplus"), so it stays in the top folder.
_TOP_FOLDER_MARKER = ".installed"


def _is_app(path):
    try: return "__init__.py" in os.listdir(path)
    except OSError: return False


def _valid_app_name(name):
    return isinstance(name, str) and name != "" and "/" not in name and "." not in name and name not in _NOT_APPS


def app_dir(name):
    """The folder of an installed app: /apps/<name>. An app in the top folder (/<name>) is used
    when it is there: a 3rd party app, or a copy put there by hand, which is the newer one (it
    is merged into /apps at the next start, see move_apps_into_folder).
    For an app that is not installed: where a new install goes (/apps/<name>)."""
    if _is_app("/" + name): return "/" + name
    return APPS_DIR + "/" + name


def is_installed(name):
    return _valid_app_name(name) and (_is_app(APPS_DIR + "/" + name) or _is_app("/" + name))


def installed_apps():
    """Names of the installed apps, A-Z: those in /apps and those still in the top folder."""
    names = []
    for base in (APPS_DIR, "/"):
        try: entries = os.listdir(base)
        except OSError: continue
        for name in entries:
            if name in names or not _valid_app_name(name): continue
            if _is_app(base.rstrip("/") + "/" + name): names.append(name)
    return sorted(names, key=lambda n: n.lower())     # (a folder lists them in no useful order)


def make_dirs(path):
    """Makes every missing folder of an absolute path ("/apps/time/images")."""
    import os      # the guarded os of patches.py (this file is imported before it)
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
    """The newest version ("1.038") among the version files of a folder, or "".

    Compared as numbers: a folder can hold an old one next to the new one, in any
    listing order.
    """
    best = ""
    for version in _version_files(path):
        if not best or _version_number(version) > _version_number(best):
            best = version

    return best


def remove_old_system_versions():
    """Removes every system version file but the newest. Returns the names removed.

    An older system's installer could leave its own behind (and very old ones kept it
    in /lib), and that one was then taken as the running system.
    """
    import os  # the guarded os of patches.py (this file is imported before it)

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
    """The folders in the top folder that move_apps_into_folder() takes into /apps: an app
    (it has __init__.py), or a folder with the name of an app that is in /apps (files copied
    there by hand, as an update of that app). Not those with the bootstrapper marker."""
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
    """Moves every file of the folder src into the folder dst, over a file of the same name
    there, and removes src. Files that only dst has (its settings) stay."""
    import os      # the guarded os of patches.py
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
    """Moves the apps in the top folder into /apps. An app that /apps does not have is renamed
    (nothing is copied). One that /apps has too was put in the top folder by hand, so it is the
    newer one: its files go over those in /apps. Done at every start, so a move that was cut
    off finishes next time. Returns the names moved. Stops at the first failure (a drive that
    is read-only to the board: the rest would fail the same way)."""
    import os      # the guarded os of patches.py (this file is imported before it)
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
     settings = {"ssid":"T-Skylt WIFI",                                                      # Default settings:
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
                "dark_mode":-1,              # -1: not chosen yet (uses /dark_mode.txt from before)
                "keep_setup_network":1,      # the device's own network stays on after WiFi connect
                "ble_setup":0,               # Bluetooth setup (draft): 1 = also while WiFi is connected
                "brightness":5}              # 1-5, every colour on the display (lib/brightness.py)

     try: #iteration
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
# led_off: the display was switched off by hand: a short press on the button in an app, or the LED
# button in the web navbar. The system does the switching in every app (web_interface._led_toggle).
# wake_hook: set by an app that can hide its own picture (Departures, when there are no more
# departures). A press then shows it again: called without arguments, returns True when the app
# was asleep and has woken up.
led_off = False
wake_hook = None

def wake_app():
    try: return bool(wake_hook and wake_hook())
    except Exception as e: print("wake_hook:", e)
    return False

# double_hook: set by an app that does something on a double press of the button (check_button.py).
# It is called without arguments, in the middle of a look at the web page or the button: it should
# only note that it was called, and the app's main loop does the work.
double_hook = None

def double_press():
    try: double_hook()
    except Exception as e: print("double_hook:", e)

# True while an app runs (main.py, initialize_app): a short press on the button then switches the
# display off and on (check_button.py). On the start screen it steps through the list.
in_app = False

# Messages for the person at the web page. The navbar polls /system/perf and shows
# each one once as a pop-up, in every app that uses the shared navbar.
import time as _time
_boot_tag = str(_time.monotonic_ns() & 0xffff)   # ids from before a restart are not mistaken for new ones
_notice_n = 0
notices = []   # [id, text, kind, expires]

def notify(text, kind="info"):
    """kind: "info" or "error"."""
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
    """Where error e happened, innermost last: "code.py:12 > functions.py:340", or "".
    The app's own folder is left out of the paths, so the log line stays short."""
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
    """Keeps the latest errors on the drive (newest last, about 3 KB). The same text
    twice in a row is written once. Does nothing while the drive is read-only."""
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
