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
            if time.monotonic() > varinit.reset_timer + varinit.network_delay:
                varinit.reset_timer = time.monotonic()
                wifiattempt(errmsg=False, _timeout=10, skipversion=True)
                update_screen()
            ampule.listen(socket)
    if varinit.settings["listmode"] and not varinit.tg3.y == 0: functions.switch(force=False, _cls=bottom)
    varinit.first_start = False
    if stop_wifi: wifi.radio.stop_ap()
    x = 1
    _dest_step_at = 0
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
            if time.monotonic() > varinit.shared["scroll_timer"] + updatedelay: varinit.shared["scroll_timer"] = list_mode()
        elif _skin == "scroll":
            if varinit.display.width > 64:
                varinit.tg2.x -= 1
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
        if _skin == "list" and int(varinit.settings.get("dest_scroll", 1)):
            try:
                # One pixel per step, at most 25 steps a second. A name moves left until its end
                # is visible, waits, moves back to its start, waits, and so on.
                _nt = time.monotonic()
                _scrolled = False
                if _nt >= _dest_step_at:
                    for _rx, _rs in varinit.dest_scroll_state.items():
                        _ov = _rs["overflow"]
                        if _ov <= 0: continue
                        if _nt < _rs.get("pause_end", 0): continue
                        _dir = _rs.get("dir", 1)
                        _pos = _rs["pos"] + _dir
                        _rs["pos"] = _pos
                        varinit.dest_tgs[_rx].x = _rs["start_x"] - _pos
                        if _pos >= _ov or _pos <= 0:
                            _rs["dir"] = -_dir
                            _rs["pause_end"] = _nt + 1.5
                        _scrolled = True
                    if _scrolled:
                        _dest_step_at = _nt + 0.04
                        refresh()
            except: pass
        
