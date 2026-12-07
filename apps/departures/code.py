import os
from __main__ import *
stop_wifi = True
from functions import *
from check_button import *
varinit.last_button_state = last_button_state
varinit.button = button
varinit.gbutton = gbutton
varinit.debounce_delay = debounce_delay

def check_button():
    b = check_if_button_pressed()
    if b == 1:
        if int(varinit.settings.get("button_mode", 0)):
            varinit.deviations_timer = time.monotonic()
            if varinit.display.width > 64 and varinit.display.height <= 32:
                varinit.settings["listmode"] = 1 - int(varinit.settings["listmode"])
            functions.switch(_screen=True)
        else:
            nightcheck(_switch=True, turnon=varinit.group.hidden); refresh()
    elif b == 2:
        varinit.exit = True
delay = version_delay()
#microcontroller.cpu.frequency = 240000000
from functions import refresh
# Scrolling long destination names is the standard. Boards that saved the old default (off)
# are switched over once; after that the switch on the settings page decides.
if not varinit.settings.get("dest_scroll_std"):
    varinit.settings["dest_scroll"] = 1
    varinit.settings["dest_scroll_std"] = 1
disp_init()
if varinit.display.width <= 64 or varinit.display.height > 32:
    varinit.settings["listmode"] = 1
# (a 2X with the scroll view chosen: the list flag made the scroll view fail after a restart)
if varinit.display.width > 64 and get_skin() == "scroll": varinit.settings["listmode"] = 0
scroll_mode()
#################################
try:
    if wifi.radio.connected == True:
        with open("/settings.txt") as f:
            data = json.loads(f.read())
            for line in data:
                if line == "ssid": varinit.settings["ssid"] = data["ssid"]
                if line == "password": varinit.settings["password"] = data["password"]
except Exception as e:
    print("Error loading underlying WIFI settings:", e)
#################################
while not varinit.exit:
    while wifi.radio.connected == False and not varinit.exit:           # CHECK CONNECTION ###################
        try: wifi.radio.stop_ap()
        except: pass
        
        start_ap()
        stop_wifi = False
        if varinit.tg3.y == 32: functions.switch(force=True, wifi_screen=True)
        varinit.reset_timer = time.monotonic()
        while wifi.radio.connected == False and not varinit.exit:
            # (no attempt while the button is down: it blocks for seconds and the hold would be missed)
            if time.monotonic() > varinit.reset_timer + varinit.network_delay and not time_button():
                varinit.reset_timer = time.monotonic()
                wifiattempt(errmsg=False, _timeout=10, skipversion=True)
                update_screen()
            ampule.listen(socket)
            # No WiFi: holding the button leaves the app for the board's start page, where
            # "WiFi setup" is. (A short press does nothing here.)
            if check_if_button_pressed() == 2: varinit.exit = True
    # The status page (station, direction, address) stands still for a moment before the
    # departures; it no longer slides up into place.
    if varinit.settings["listmode"] and not varinit.tg3.y == 0: functions.switch(force=False, _cls=bottom, animate=False)
    varinit.first_start = False
    if stop_wifi and not __import__("__main__").settings.get("keep_setup_network", 1): wifi.radio.stop_ap()
    x = 1
    while wifi.radio.connected == True and not varinit.exit:            # MAINLOOP ###########################
        x = 1 - x
        if x: 
            ampule.listen(socket)
            check_button()
        if low_fetch():              # screen dark: nothing to fetch or draw; web page and button stay live
            time.sleep(0.02)
            continue
        _skin = get_skin()
        if _skin not in ("scroll", "list") and varinit.active_skin_id != _skin:
            set_skin(_skin)          # (down)loads a plugin skin and calls its on_enter()
            _skin = get_skin()       # re-read: set_skin() falls back to "list" on failure
        if _skin == "list":
            # (waits for a moment when no text is moving; see list_update_due)
            if functions.list_update_due(): varinit.shared["scroll_timer"] = list_mode()
        elif _skin == "scroll":
            if varinit.display.width > 64:
                varinit.tg2.x -= 1
                functions.scroll_second_tick()      # 2X with two stations: rows 3 and 4
                refresh(int(delay + varinit.settings["scroll"]) + 1 * (delay*2))
                if varinit.tg2.x < -varinit.scrollsum: scroll_mode()
                elif time.monotonic() > varinit.shared["scroll_timer"] + updatedelay and shared["loop_counter"] >= 0: scroll_mode()
        elif varinit.active_skin_ns:
            _ns = varinit.active_skin_ns
            if not _ns["animate_tick"]():
                if time.monotonic() > varinit.shared["scroll_timer"] + updatedelay: varinit.shared["scroll_timer"] = _ns["render"]()
        # Traffic disruption messages on the last row (XS)
        if _skin == "list": ticker_tick()
        else: ticker_hide()
        # Dest TileGrid smooth scroll (runs every main-loop iteration in listmode)
        if _skin == "list": functions.dest_scroll_tick()
        
