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
                "enable_button":1}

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
latest_available_apps = []
