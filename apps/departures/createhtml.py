from  varinit import *
from functions import *
import web
#from code import exit

_HOST_CHARS = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789.-"

def timer():
    html = web.timer(varinit.settings["language"], varinit.settings["timer"])
    return html

def mkhtml(checknet=0, version_message=False, reset_message=0):
    num = varinit.screen_selector
    varinit.reset_timer = time.monotonic()
    checknet = 1 if not functions.wifi.radio.connected else checknet
    varinit.checknet = checknet
    if version_message:
        varinit.version_msg = version_message

    if checknet and not varinit.saving_state:
        functions.screen_message(functions.prompt_text(dicts.language[varinit.settings["language"]]["display"]["select_network"]), color1=True)

    if reset_message:
        functions.screen_message(dicts.language[varinit.settings["language"]]["display"]["reboot"], color1="brightwhite")
        varinit.shared["loop_counter"] = -7

    varinit.netlist = functions.scan() if checknet > 0 else []

    if varinit.newstation:
        s = varinit.datadict[varinit.newstation]
        varinit.settings["stations"][num]["siteid"] = varinit.newstation
        varinit.settings["stations"][num]["mystation"] = s[0:15]

    h = web.html()
    varinit.html_cache = h
    return h

# -------------------------------------------------------------------------------------------------
# -------------------------------------------------------------------------------------------------
# -------------------------------------------------------------------------------------------------
# -------------------------------------------------------------------------------------------------

@ampule.route("/favicon.ico")
def favicon(request):
    return (404, {}, "")

@ampule.route("/", method="POST")
def huvudsidan(request):
    import ipaddress
    functions.reset_scroll()
    print("Posted")
    pairs = request.body.split('&')
    parsed_data = {}
    for pair in pairs:
        key, value = pair.split('=')
        parsed_data[key] = value
    request.params = parsed_data
    print(parsed_data)
    
    functions.nightcheck(force = True)
    settings_output_one = ""
    settings_output_two = ""
    data = ""
    varinit.results = ""
    
    if not request.params: varinit.saving_state = False
    else:
        settings_output_one = dicts.language[varinit.settings["language"]]["display"]["saving"]
        num = varinit.screen_selector
        try: varinit.settings["stations"][num]["buses_option"] = "1" if "option2" in request.params["buses_option"] else "0"
        except: varinit.settings["stations"][num]["buses_option"] = varinit.settings["stations"][num]["buses_option"]
        
        varinit.shared["startup"] = 2
        
        try:
            if request.params["sstring"] == "":
                varinit.settings["stations"][num]["mystation"] = varinit.settings["stations"][num]["mystation"].split('(')[0]
                varinit.shared["loop_counter"] = -3
            else:
                
                varinit.shared["startup"] = 0
                settings_output_one = dicts.language[varinit.settings["language"]]["display"]["searching"]
                settings_output_two = str(request.params["sstring"].replace("+"," "))
                for a in varinit.html_decode:
                    settings_output_two = settings_output_two.replace(a, varinit.html_decode[a])
                settings_output_two = settings_output_two[:20]
                datalist = []
                #datastr = ""
                datastr = """<option value=""" + "\"" + "0" +  "\"" + """>""" + varinit.dicts.language[varinit.settings["language"]]["display"]["select_station"] + """</option>"""

                data  = functions.fetch_data(*functions.data_server(), args="/search_stop?country=" + varinit.settings["stations"][num]["country"] + "&operator=" + varinit.settings["stations"][num]["operator"] + "&station=" + request.params["sstring"])
                data = json.loads(data)                  
                try:
                    for stations in data:
                        datalist.append((stations, data[stations]))
                    datalist = sorted(datalist, key=lambda x: x[0])
                    for a in datalist:
                        name = str(a[0])
                        siteid = str(a[1])
                        varinit.datadict[siteid] = name
                        datastr += """<option value=""" + "\"" + siteid +  "\"" + """>""" + name + """</option>"""
                    try: 
                        varinit.settings["siteid"] = "000"
                        print(varinit.settings)
                    except Exception as e:
                        print(e)
                    #returndata = str(datalist)
                    
                except:
                    print("Error")
                    return (200, {}, mkhtml(0))
                
                varinit.currentfont = 1
                functions.sysprint(settings_output_one,10, cls=topbottom)
                functions.sysprint(settings_output_two,11)
                functions.refresh()
                time.sleep(0.1)  
            varinit.results = datastr
        except: pass
    
    print("Generating HTML:")
    __html = mkhtml(0)
    varinit.html_cache = __html
    functions.reset_scroll()
    varinit.saving_state = False
    return (200, {}, __html)

 



# -------------------------------------------------------------------------------------------------
# -------------------------------------------------------------------------------------------------
# -------------------------------------------------------------------------------------------------
# -------------------------------------------------------------------------------------------------
# -------------------------------------------------------------------------------------------------
# -------------------------------------------------------------------------------------------------
# --------------------------------- DEBUG FUNKTIONER ---- -----------------------------------------
# -------------------------------------------------------------------------------------------------
# -------------------------------------------------------------------------------------------------
# -------------------------------------------------------------------------------------------------
# -------------------------------------------------------------------------------------------------
# -------------------------------------------------------------------------------------------------
# -------------------------------------------------------------------------------------------------
# -------------------------------------------------------------------------------------------------
# -------------------------------------------------------------------------------------------------
  
   

@ampule.route("/", method="GET")
def huvudsidan(request):
    print(request.params)
    num = varinit.screen_selector



    # early exit for bot/prefetch requests
    try: 
        if "Dalvik" in request.headers["user-agent"]: return (204, {}, "")
    except: pass
    try: 
        if "prefetch" in request.headers["purpose"]: return (204, {}, "")
    except: pass

    html_decode = dicts.html_decode

    if "set_timer" in request.params:
        #print(request.params["set_timer"])
        _split = request.params["start"].split("to%3D")
        start = _split[0].replace("%3A", ":")
        end = _split[1].replace("%3A", ":")
        #if functions.check_correct_time(start, end): varinit.settings["timer"][request.params["set_timer"]] = [start, end]
        # A day cannot run past midnight: the off time is later than the on time, 00:00 as
        # off time is midnight, and the same time twice means on all day. (The page checks too.)
        if end != "00:00" and end < start and len(start) == 5 and len(end) == 5:
            return (200, {}, "invalid")
        varinit.settings["timer"][request.params["set_timer"]] = [start, end]
        
        return (200, {}, "")
    
    elif "cleartimer" in request.params: 
        for i in varinit.settings["timer"]:
            varinit.settings["timer"][i] = ["00:00", "00:00"]

        #varinit.settings["timer"] = dicts.settingstxt["timer"]
        print("Timer reset!")
        return (200, {}, mkhtml())
    
    elif "timer" in request.params: 
        varinit.currentfont = 1
        return (200, {}, timer())
    elif "width" in request.params:
        
        if request.params["width"] == "xs": varinit.settings["long"] = -1
        elif request.params["width"] == "x": varinit.settings["long"] = 0
        elif request.params["width"] == "xl":
            varinit.settings["long"] = 1
            # Station 3 defaults to an inactive sentinel (siteid "00"), so
            # switching a fresh setup to 3 columns would otherwise show an
            # unconfigured, empty third station. Seed it from station 1
            # (already configured on any device in real use) instead.
            station_3 = varinit.settings["stations"]["3"]
            if station_3["siteid"] in ("00", "0", "000", "") or not station_3["operator"]:
                varinit.settings["stations"]["3"] = dict(varinit.settings["stations"]["1"])
        else: return (200, {}, mkhtml())

        functions.switch(_screen=False)
        return (200, {}, mkhtml())

    elif "checknet" in request.params: 
        varinit.currentfont = 1
        return (200, {}, mkhtml(1))
    elif "operator" in request.params:
        varinit.results = ""
        stn = varinit.settings["stations"][num]
        stn["siteid"] = "0"
        stn["operator"] = request.params["operator"].lower()
        if "country" in request.params:
            varinit.deviations_list = []
            functions.ticker_reset()
            stn["country"] = request.params["country"].lower()
        return (200, {}, "")
    elif "country" in request.params:
        varinit.results = ""
        varinit.settings["stations"][num]["siteid"] = "0"
        varinit.settings["stations"][num]["operator"] = ""
        
        if request.params["country"].lower() == "no":
            varinit.settings["stations"][num]["operator"] = "no"
            varinit.settings["stations"][num]["siteid"] = "0"
        if request.params["country"].lower() == "dk":
            varinit.settings["stations"][num]["operator"] = "dk"
            varinit.settings["stations"][num]["siteid"] = "0"
        
        varinit.settings["stations"][num]["country"] = request.params["country"].lower()
        return (200, {}, "")
    elif "newstation" in request.params: 
        try: 
            station_decoded = str(request.params["newstation"])
            for a in varinit.html_decode:
                station_decoded = station_decoded.replace(a, varinit.html_decode[a])
            if station_decoded in varinit.datadict:
                name = str(varinit.datadict[station_decoded])
            else:
                # The page searched straight from the browser, so the board never saw the
                # result list: the page sends the station's name along with its id.
                from ampule import url_decoder
                name = url_decoder(request.params["name"])
            varinit.settings["stations"][num]["mystation"] = name.split(",")[0].split("(")[0]
        except: pass
        print("New: ------ ", request.params["newstation"])
        functions.screen_message(varinit.settings["stations"][num]["mystation"], color1=True)
        try: varinit.settings["stations"][num]["siteid"] = request.params["newstation"]
        except: pass
        functions.reset_scroll(_delay=1)
        return (200, {}, "")
    
    elif "ssid" in request.params:
        varinit.settings["ssid"] = request.params["ssid"]
        for a in html_decode:
            varinit.settings["ssid"] = varinit.settings["ssid"].replace(a, html_decode[a])
        return (200, {}, "")
    elif "data_server" in request.params:
        # "host" or "host:port"; "default" restores data.t-skylt.se:90, empty is ignored
        value = request.params["data_server"]
        for a in html_decode: value = value.replace(a, html_decode[a])
        value = value.strip().replace("http://", "").rstrip("/")
        if value.lower() == "default":
            varinit.settings["data_host"], varinit.settings["data_port"] = "", 90
        elif value:
            host, port = (value.split(":", 1) + [""])[:2]
            try: port = int(port) if port else 90
            except ValueError: port = 0
            # strict host/port: the value is echoed back into the settings page HTML
            if 0 < len(host) <= 253 and not host.strip(_HOST_CHARS) and 0 < port < 65536:
                varinit.settings["data_host"], varinit.settings["data_port"] = host, port
            else: print("Invalid data server:", value)
        return (200, {}, "")
    elif "user" in request.params:
        varinit.settings["user"] = request.params["user"]
        for a in html_decode:
            varinit.settings["user"] = varinit.settings["user"].replace(a, html_decode[a])
        return (200, {}, "")
    elif "password" in request.params:
        varinit.settings["password"] = request.params["password"]
        for a in html_decode:
            varinit.settings["password"] = varinit.settings["password"].replace(a, html_decode[a])
        #functions.sysprint(str(dicts.language[varinit.settings["language"]]["display"]["connecting"]),10,cls=topbottom)
        #functions.sysprint(str(varinit.settings["ssid"]),11, _refresh=True, _delay=1)
        return (200, {}, "")
    elif "connect_wifi" in request.params:
        functions.screen_message(dicts.language[varinit.settings["language"]]["display"]["connecting"], varinit.settings["ssid"], _delay=1)
        functions.wifiattempt()
        if functions.wifi.radio.connected == True: functions.savesettings()
        x = json.dumps(functions.wifi.radio.connected)
        return (200, {}, x)
    elif "save" in request.params:
        functions.savesettings()
        x = json.dumps(functions.wifi.radio.connected)
        return (200, {}, x)
    elif "show_msgs" in request.params:
        varinit.settings["show_msgs"] = 1 - varinit.settings["show_msgs"]
        functions.ticker_reset()
        functions.switch(_screen=False)
        return (200, {}, "")
    elif "sleep" in request.params:
        varinit.settings["sleep"] = 1 - varinit.settings["sleep"]
        functions.switch(_screen=False)
        return (200, {}, "")
    elif "button_mode" in request.params:
        # 0 = Turn off, 1 = Switch mode (dropdown on the page); "switch" flips it (older pages)
        v = request.params["button_mode"]
        if v in ("0", "1"): varinit.settings["button_mode"] = int(v)
        else: varinit.settings["button_mode"] = 1 - int(varinit.settings.get("button_mode", 0))
        return (200, {}, "")
    elif "show_station" in request.params:
        varinit.settings["show_my_station"] = 1 - varinit.settings["show_my_station"]
        functions.switch(_screen=False)
        return (200, {}, "")
    elif "buses_option" in request.params:
        varinit.settings["stations"][num]["buses_option"] = request.params["buses_option"]
        varinit.use_cached_data = True
        functions.switch(_screen=False)
        return (200, {}, "")
    elif "type" in request.params:
        varinit.settings["stations"][num][request.params["type"].upper()] = 1 - int(varinit.settings["stations"][num][request.params["type"].upper()])
        varinit.use_cached_data = True
        functions.switch(_screen=False)
        return (200, {}, "")
    elif "line" in request.params:
        varinit.settings["stations"][num][request.params["line"]] = 1 - int(varinit.settings["stations"][num][request.params["line"]])
        varinit.use_cached_data = True
        functions.switch(_screen=False)
        return (200, {}, "")
    elif "maxdest" in request.params:
        varinit.settings["maxdest"] = int(request.params["maxdest"])
        functions.switch(_screen=False)
        return (200, {}, "")
    elif "direction" in request.params:
        varinit.settings["stations"][num]["direction"] = int(request.params["direction"])
        functions.switch(_screen=False)
        return (200, {}, "")
    elif "multiple" in request.params:
        varinit.settings["multiple"] = 1 - varinit.settings["multiple"]
        functions.switch(_screen=False)
        return (200, {}, "")
    elif "merged_list" in request.params:
        varinit.settings["merged_list"] = 1 - int(varinit.settings.get("merged_list", 0))
        functions.switch(_screen=False)
        return (200, {}, "")
    elif "screen" in request.params:
        varinit.screen_selector = request.params["screen"]
        functions.switch(_screen=False)
        return (200, {}, "")
    elif "offset" in request.params:
        varinit.settings["stations"][num]["offset"] = int(request.params["offset"])
        if functions.merged_list():
            # one list: the same "Hide within" for every station
            for _n in varinit.settings["stations"]: varinit.settings["stations"][_n]["offset"] = int(request.params["offset"])
        functions.switch(_screen=False)
        return (200, {}, "")
    elif "brightness" in request.params:
        varinit.settings["brightness"] = int(request.params["brightness"])
        functions.colors()
        if int(varinit.settings["listmode"]): functions.switch(_screen=False)
        return (200, {}, "")
    elif "scroll" in request.params:
        varinit.settings["scroll"] = int(request.params["scroll"])
        return (200, {}, "")
    elif "startTime" in request.params:
        print(request.params)
        print(varinit.settings["timer"])
        varinit.settings["timer"][request.params["weekday"]] = {"start":request.params["startTime"], "end":request.params["endTime"]}
        print(varinit.settings["timer"])
        return (200, {}, mkhtml())
    elif "color" in request.params: 
        varinit.settings["color"] = int(request.params["color"])
        functions.colors()
        if int(varinit.settings["listmode"]): functions.switch(_screen=False)
        return (200, {}, "")
    elif "listmode" in request.params: 
        if varinit.display.width > 64 and varinit.display.height <= 32:
            varinit.settings["listmode"] = 1 - int(varinit.settings["listmode"])
        functions.switch(_screen = True)
        return (200, {}, "")
    elif "skin" in request.params:
        varinit.on_off_counter = 0
        functions.nightcheck()
        functions.refresh()

        functions.set_skin(request.params["skin"])
        functions.switch(_screen=False)

        varinit.on_off_counter = 1
        functions.nightcheck()
        functions.refresh()
        # The page shows a bar while a skin downloads and needs to know how it ended.
        _sk = request.params["skin"]
        if _sk not in ("scroll", "list") and varinit.active_skin_id != _sk: return (200, {}, "failed")
        return (200, {}, "")
    elif "skin_delete" in request.params:
        varinit.on_off_counter = 0
        functions.nightcheck()
        functions.refresh()

        import skinloader
        skinloader.delete(request.params["skin_delete"])
        varinit.on_off_counter = 1
        functions.nightcheck()
        functions.refresh()
        # The page shows a bar while the skin is deleted, then swaps in the new list.
        return (200, {}, web.skin_list_html())
    elif "dlr_scroll_delay" in request.params:
        try:
            v = int(request.params["dlr_scroll_delay"])
            if 1 <= v <= 300: varinit.settings["dlr_scroll_delay"] = v
        except: pass
        functions.switch(_screen=False)
        return (200, {}, "")
    elif "custom_scroll_show" in request.params:
        varinit.settings["custom_scroll_show"] = 1 - int(varinit.settings.get("custom_scroll_show", 0))
        functions.switch(_screen=False)
        return (200, {}, "")
    elif "custom_scroll_text" in request.params:
        text = str(request.params["custom_scroll_text"])
        for a in html_decode:
            text = text.replace(a, html_decode[a])
        varinit.settings["custom_scroll_text"] = text
        functions.switch(_screen=False)
        return (200, {}, "")
    elif "dk_api_key" in request.params:
        key = str(request.params["dk_api_key"])
        for a in html_decode: key = key.replace(a, html_decode[a])
        varinit.settings["dk_api_key"] = key.strip()[:64]
        functions.switch(_screen=False)
        return (200, {}, "")
    elif "dsa_api_provider" in request.params:
        try:
            v = int(request.params["dsa_api_provider"])
            if v in (1, 2, 3, 4): varinit.settings["dsa_api_provider"] = v
        except: pass
        functions.switch(_screen=False)
        return (200, {}, "")
    elif "dsa_layout" in request.params:
        try:
            v = int(request.params["dsa_layout"])
            if v in (1, 2): varinit.settings["dsa_layout"] = v
        except: pass
        functions.switch(_screen=False)
        return (200, {}, "")
    elif "dsa_summer_time" in request.params:
        varinit.settings["dsa_summer_time"] = 1 - int(varinit.settings.get("dsa_summer_time", 0))
        functions.switch(_screen=False)
        return (200, {}, "")
    elif "vbz_color" in request.params:
        varinit.settings["vbz_color"] = 1 - int(varinit.settings.get("vbz_color", 1))
        functions.switch(_screen=False)
        return (200, {}, "")
    elif "ubahn_countdown_style" in request.params:
        varinit.settings["ubahn_countdown_style"] = 1 - int(varinit.settings.get("ubahn_countdown_style", 0))
        functions.switch(_screen=False)
        return (200, {}, "")
    elif "dest_color" in request.params:
        v = request.params["dest_color"]
        if v not in ("white", "gray", "orange", "amber"): v = "orange"
        varinit.settings["dest_color"] = v
        functions.colors()
        functions.switch(_screen=False)
        return (200, {}, "")
    elif "icon_color" in request.params:
        v = request.params["icon_color"]
        if v not in ("white", "gray", "orange", "amber"): v = "gray"
        varinit.settings["icon_color"] = v
        functions.switch(_screen=False)
        return (200, {}, "")
    elif "list_icons" in request.params:
        varinit.settings["list_icons"] = 1 - int(varinit.settings.get("list_icons", 0))
        functions.switch(_screen=False)
        return (200, {}, "")
    elif "clocktime" in request.params: 
        varinit.settings["clocktime"] = 1 - varinit.settings["clocktime"]
        functions.switch(_screen = False)
        return (200, {}, "")
    elif "mins_color" in request.params or "line_color" in request.params:
        # White / Gray / Orange. The old on/off values follow along (on = not orange),
        # because other parts of the app still read them.
        k = "mins_color" if "mins_color" in request.params else "line_color"
        v = request.params[k]
        if v not in ("white", "gray", "orange", "amber"): v = "gray"
        varinit.settings[k] = v
        varinit.settings["listcolor_time" if k == "mins_color" else "listcolor"] = 0 if v == "orange" else 1
        functions.switch(_screen=False)
        return (200, {}, "")
    elif "listcolor_time" in request.params:
        varinit.settings["listcolor_time"] = 1 - int(varinit.settings.get("listcolor_time", 0))
        functions.switch(_screen=False)
        return (200, {}, "")
    elif "listcolor" in request.params: 
        varinit.settings["listcolor"] = 1 - int(varinit.settings["listcolor"])
        functions.colors()
        functions.switch(_screen=False)
        return (200, {}, "")
    elif "font_size" in request.params:
        fs = request.params.get("font_size", "small")
        varinit.settings["mini"] = 1 if fs == "mini" else 0
        varinit.settings["large_list"] = 1 if fs == "large" else 0
        functions.colors()
        functions.switch(_screen=False)
        return (200, {}, "")
    elif "show_line_id" in request.params:
        varinit.settings["show_line_id"] = 1 - int(varinit.settings.get("show_line_id", 1))
        functions.switch(_screen=False)
        return (200, {}, "")
    elif "show_clock_row" in request.params:
        varinit.settings["show_clock_row"] = 1 - int(varinit.settings.get("show_clock_row", 0))
        functions.switch(_screen=False)
        return (200, {}, "")
    elif "msgs_color" in request.params:
        v = request.params["msgs_color"]
        varinit.settings["msgs_color"] = v if v in ("white", "gray", "orange", "amber") else "white"
        functions.ticker_color()
        functions.switch(_screen=False)
        return (200, {}, "")
    elif "line_align" in request.params:
        v = request.params["line_align"]
        varinit.settings["line_align"] = v if v in ("left", "right") else "left"
        functions.switch(_screen=False)
        return (200, {}, "")
    elif "time_align" in request.params:
        v = request.params["time_align"]
        varinit.settings["time_align"] = v if v in ("left", "right") else "right"
        functions.switch(_screen=False)
        return (200, {}, "")
    elif "clock_row_align" in request.params:
        v = request.params["clock_row_align"]
        varinit.settings["clock_row_align"] = v if v in ("left", "center", "right") else "center"
        functions.switch(_screen=False)
        return (200, {}, "")
    elif "clock_row_color" in request.params:
        v = request.params["clock_row_color"]
        varinit.settings["clock_row_color"] = v if v in ("white", "gray", "orange", "amber") else "white"
        functions.switch(_screen=False)
        return (200, {}, "")
    elif "dest_scroll" in request.params:
        # The page sends the switch's own state (1/0), so a page that shows an old state
        # cannot flip it the wrong way; "switch" still flips, for older pages.
        _v = request.params["dest_scroll"]
        varinit.settings["dest_scroll"] = int(_v) if _v in ("0", "1") else 1 - int(varinit.settings.get("dest_scroll", 1))
        functions.switch(_screen=False)
        return (200, {}, "")
    elif "invert" in request.params: 
        varinit.settings["invert"] = 1 - int(varinit.settings["invert"])
        functions.colors()
        functions.switch(_screen=False)
        return (200, {}, "")
    elif "strip_dest" in request.params:
        try:
            strip_dest = []
            parts = request.params["strip_dest"]
            for a in html_decode: parts = parts.replace(a, html_decode[a])
            for part in parts.split(","):
                part = part.strip()
                if part: strip_dest.append(part)
            # Longest first: "Brandenburg an der Havel" has to go before "Brandenburg" does.
            strip_dest.sort(key=lambda p: -len(p))
            varinit.settings["strip_dest"] = strip_dest
            functions.switch(_screen=False)
        except Exception as e:
            print(e)
        return (200, {}, "")
    elif "dest_abbrev" in request.params:
        try:
            dest_abbrev = []
            parts = request.params["dest_abbrev"]
            for a in html_decode: parts = parts.replace(a, html_decode[a])
            for part in parts.split(","):
                part = part.strip()
                if "=" in part:
                    long, short = part.split("=", 1)
                    long = long.strip()
                    if long: dest_abbrev.append([long, short.strip()])
            varinit.settings["dest_abbrev"] = dest_abbrev
            functions.switch(_screen=False)
        except Exception as e:
            print(e)
        return (200, {}, "")
    elif "show_lines" in request.params:
        try:
            show_lines = []
            lines = request.params["show_lines"].replace("%20", "")
            for line in lines.split(","):
                # the filter compares in lower case, so "U2" has to be stored as "u2"
                line = line.replace("+", "").strip().lower()
                if line: show_lines.append(line)
            varinit.settings["show_lines"] = show_lines
            functions.switch(_screen=False)
        except Exception as e: 
            print(e)
        return (200, {}, "")
    elif "line_length" in request.params:
        if int(request.params["line_length"]) > -1 and int(request.params["line_length"]) < 9:
            varinit.settings["line_length"] = int(request.params["line_length"])
            functions.switch(_screen=False)
        return (200, {}, "")
    elif "mins" in request.params:
        varinit.settings["mins"] = str(request.params["mins"])
        for a in html_decode:
            varinit.settings["mins"] = varinit.settings["mins"].replace(a, html_decode[a])
        # At most 5 characters (" min", " Min."): a longer text pushes the names off the row.
        varinit.settings["mins"] = varinit.settings["mins"][:5]
        functions.switch(_screen=False)
        return (200, {}, "")
    elif "power" in request.params:
        if int(request.params["power"]) > 6 and int(request.params["power"]) < 21:
            varinit.settings["tx_power"] = int(request.params["power"])
            wifi.radio.tx_power = varinit.settings["tx_power"]
        return (200, {}, "")
    elif "rotate" in request.params:
        current = varinit.display.rotation
        new_r = (current + 90) % 360
        varinit.display.rotation = new_r
        varinit.settings["rotation"] = new_r
        varinit.if_long = varinit.display.width
        varinit.if_tall = varinit.display.height
        varinit.rotated = new_r in (90, 270)
        if varinit.rotated:
            # 90 and 270 degrees: only the list. A skin leaves the screen; the chosen display
            # style stays in the settings for 0 and 180 degrees.
            varinit.settings["listmode"] = 1
            if varinit.active_skin_ns:
                try: varinit.active_skin_ns["on_exit"]()
                except Exception as e: print("Skin on_exit error:", e)
            varinit.active_skin_id = None
            varinit.active_skin_ns = None
            varinit.scroll2_on = False
        else:
            # Back at 0 or 180 degrees: the chosen display style again.
            functions.set_skin(functions.get_skin())
        functions.colors()
        functions.switch(force=True)
        return (200, {}, "")
    elif "rt_indicator" in request.params: 
        varinit.settings["rt_indicator"] = 1 - int(varinit.settings["rt_indicator"])
        if int(varinit.settings["listmode"]): functions.switch(_screen=False)
        return (200, {}, "")
    
    if functions.wifi.radio.connected == True: functions.reset_scroll()
    print("mkhtml 0")
    #return (200, {}, mkhtml(0))
    if varinit.html_cache and functions.wifi.radio.connected == False:
        print("Using cached HTML")
        return (200, {}, varinit.html_cache)
    else: 
        print("Generating new HTML")
        varinit.html_cache = mkhtml(0)
        return (200, {}, varinit.html_cache)
        

@ampule.route("/checknet")
def checknet_route(request):
    varinit.checknet = 1
    netlist = functions.scan()
    varinit.netlist = netlist
    opts = "<option value='" + str(varinit.settings["ssid"]) + "' selected>" + str(varinit.settings["ssid"]) + "</option>"
    for n in netlist:
        ns = str(n)
        opts += "<option value='" + ns + "'>" + ns + "</option>"
    return (200, {}, opts)

@ampule.route("/search")
def search_station(request):
    num = varinit.screen_selector
    sstring = request.params.get("sstring", "") if hasattr(request.params, 'get') else ""
    if not sstring:
        try: sstring = request.params["sstring"]
        except: return (200, {}, "")
    # a skin owning its own (non data.t-skylt.se) station directory can provide its
    # own search_station(query) hook instead; it builds its own <option> HTML and
    # populates varinit.datadict itself, same contract as the fallback below.
    if varinit.active_skin_ns and "search_station" in varinit.active_skin_ns:
        try:
            datastr = varinit.active_skin_ns["search_station"](sstring)
            varinit.results = datastr
            return (200, {}, datastr)
        except Exception as e:
            print("Skin search error:", e)
            return (200, {}, "")
    datastr = '<option value="0">' + varinit.dicts.language[varinit.settings["language"]]["display"]["select_station"] + '</option>'
    try:
        _stn = varinit.settings["stations"][num]
        _dk_key = str(varinit.settings.get("dk_api_key", "")).strip()
        if _dk_key and _stn["country"].lower() == "dk" and _stn["operator"].lower() == "dk_rt":
            data = functions.dk_search_stop(sstring, _dk_key)
        else:
            data = functions.fetch_data(*functions.data_server(), args="/search_stop?country=" + _stn["country"] + "&operator=" + _stn["operator"] + "&station=" + sstring)
            data = json.loads(data)
        datalist = []
        for stations in data:
            datalist.append((stations, data[stations]))
        datalist = sorted(datalist, key=lambda x: x[0])
        for a in datalist:
            name = str(a[0])
            siteid = str(a[1])
            varinit.datadict[siteid] = name
            datastr += '<option value="' + siteid + '">' + name + '</option>'
    except Exception as e:
        print("Search error:", e)
    varinit.results = datastr
    return (200, {}, datastr)

@ampule.route("/setdns")
def _dns(request):
    print("================== DNS ==================")
    print(request.params)
    try:
        if request.params["clear"] == "true":
            import os
            os.remove("no_dhcp")
            print("Flushed manual DHCP settings")
    except Exception as e:
        print("FLUSHING IP: Read only!! + ", e)
    
    functions.reset()
    return (200, {}, mkhtml())
    
@ampule.route("/dns")
def enable_dns(request):
    varinit.dns = True
    return (200, {}, mkhtml())



@ampule.route("/setdns", method="POST")
def _dns_save(request):
    print("================== DNS / POST ==================")
    import ipaddress
    pairs = request.body.split('&')
    parsed_data = {}
    for pair in pairs:
        key, value = pair.split('=')
        parsed_data[key] = value
    request.params = parsed_data
    print(request.params)
    
    functions.cls(topbottom)
    functions.refresh()
    try:
        with open("no_dhcp", "w") as f:
            f.write(json.dumps(request.params))
    except Exception as e:
        print("SETTINGS IP: Read only + ", e)
    functions.wifiattempt()
    return (200, {}, mkhtml())
 
 




@ampule.route('/settings')
def _settings(request):
    return (200, {}, str(varinit.settings))

@ampule.route('/generate_204')
def _android(request):
    print(varinit.settings)
    return (204, {}, "")

@ampule.route("/exit", method="GET")
def webinterface(request):
    varinit.exit = True
    #functions.reset()
    #print(varinit.exit)
#   varinit.exit = True
#    return (200, {}, """<meta http-equiv="refresh" content="0; url=../" />""")
    return (302, {"Location": "/"}, "")
