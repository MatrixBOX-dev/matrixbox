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
# Top folders that are never apps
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
    """The folder of an installed app: /apps/<name>, or /<name> for an app in the top folder.
    For an app that is not installed: where a new install goes (/apps/<name>)."""
    if _is_app(APPS_DIR + "/" + name): return APPS_DIR + "/" + name
    if _is_app("/" + name): return "/" + name
    return APPS_DIR + "/" + name


def is_installed(name):
    return _valid_app_name(name) and (_is_app(APPS_DIR + "/" + name) or _is_app("/" + name))


def installed_apps():
    """Names of the installed apps: those in /apps, then those still in the top folder."""
    names = []
    for base in (APPS_DIR, "/"):
        try: entries = os.listdir(base)
        except OSError: continue
        for name in entries:
            if name in names or not _valid_app_name(name): continue
            if _is_app(base.rstrip("/") + "/" + name): names.append(name)
    return names


def make_dirs(path):
    """Makes every missing folder of an absolute path ("/apps/time/images")."""
    import os      # the guarded os of patches.py (this file is imported before it)
    p = ""
    for part in path.split("/"):
        if not part: continue
        p += "/" + part
        try: os.stat(p)
        except OSError: os.mkdir(p)


def apps_to_move():
    """The apps in the top folder that move_apps_into_folder() would move: not those with the
    bootstrapper marker, and not one that /apps already has a folder of the same name for
    (that one is used; the top copy is left alone)."""
    names = []
    try: top = os.listdir("/")
    except OSError: return names
    for name in top:
        if not _valid_app_name(name) or not _is_app("/" + name): continue
        try:
            if _TOP_FOLDER_MARKER in os.listdir("/" + name): continue
        except OSError: continue
        try:
            os.stat(APPS_DIR + "/" + name)
            print("move apps: /apps/" + name + " is there already, /" + name + " stays")
            continue
        except OSError: pass
        names.append(name)
    return names


def move_apps_into_folder(names=None):
    """Moves the apps in the top folder into /apps (a rename: nothing is copied). Done at every
    start, so a move that was cut off finishes next time. Returns the names moved. Stops at the
    first failure (a drive that is read-only to the board: the rest would fail the same way)."""
    import os      # the guarded os of patches.py (this file is imported before it)
    moved = []
    for name in (apps_to_move() if names is None else names):
        try:
            make_dirs(APPS_DIR)
            os.rename("/" + name, APPS_DIR + "/" + name)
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
                "ble_setup":0}               # Bluetooth setup (draft): 1 = also while WiFi is connected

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
# LED button in the web menu. led_off: the screen was switched off from the menu.
# led_hook: set by an app that switches its own screen on and off (departures);
# called with True to toggle and False to only ask, returns True when the screen is off.
led_off = False
led_hook = None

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

def log_error(text):
    """Keeps the latest errors on the drive (newest last, about 3 KB). The same text
    twice in a row is written once. Does nothing while the drive is read-only."""
    global _last_logged
    text = str(text).replace("\n", " ")[:160]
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
