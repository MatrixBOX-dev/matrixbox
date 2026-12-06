import json
from __main__ import *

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
