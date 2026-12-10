from __main__ import wifi, pool
import varinit, createhtml, microcontroller, json, ipaddress
from varinit import *
import random, gc

mac = [hex(i) for i in wifi.radio.mac_address]
id = "".join(mac)
#ap_name = "t-skylt" + id[-2:]; varinit.ap_name = ap_name
ap_name = "matrixbox-" + "".join(mac).replace("0x","")[:3] # mac-id för hotspot


def pwd_gen(): return id.replace("0x","")[:8]
def cls(__screen, _refresh=False):
    __screen.fill(0)
    if _refresh: refresh()
def reset():
    displayio.release_displays()
    microcontroller.reset()
def strlen(_string): 
    if isinstance(_string, str): _string = _string.lower()
    font = fonts[varinit.currentfont]
    total = 0
    for c in _string:
        # Mirror renderstring()'s per-character fallback so a glyph missing from
        # the active font measures (and later draws) as "_" instead of raising
        # a KeyError that aborts the whole row/frame in list_mode().
        if c == LOGO_CHAR and LOGO_CHAR not in font: c = "%"
        if c not in font: c = "_"
        total += font[c][0]
    return total

LOGO_CHAR = "Ⓜ"
LOGO_CHAR = "🇹"
LIST_ICON_W = (11, 11, 7)   # width of a vehicle icon glyph: large, small, mini font (see dicts.LIST_ICONS)

def temperature_check():
    if round(microcontroller.cpu.temperature) > varinit.temperature_threshold: 
        print("Temp-warning: ", round(microcontroller.cpu.temperature))
        if not varinit.temperature_timer: varinit.temperature_timer = time.monotonic()
        elif time.monotonic() > varinit.temperature_timer + 60*2: 
            print("Temperature fail! Restarting...")
            import safemode
    else: varinit.temperature_timer = False

def ad_message():
    varinit.ad_timer = time.monotonic()
    data = fetch_data(host="data.t-skylt.se", port=89, args="/settings?ad")
    ad = json.loads(data)
    return str(ad[1]) if ad[0] else False

# (The button is read in code.py, check_button(), through check_if_button_pressed(), which
# respects the system setting "Button on the device". An older copy here read the pin directly.)

def check_timer():
    try:
        for day in varinit.settings["timer"]:
            if varinit.settings["timer"][day] and day[:3] == varinit.today:
                if compare_time(varinit.settings["timer"][day][0]) == compare_time(varinit.settings["timer"][day][1]): return True
                if compare_time(varinit.settings["timer"][day][0]) < compare_time(varinit._currenttime) < compare_time(varinit.settings["timer"][day][1].replace("00:00","24:00")):
                    print(varinit.settings["timer"][day][0], "<", varinit._currenttime, "<", varinit.settings["timer"][day][1])
                    return True
                else: return False
    except Exception as e:
        print(e)
        return True
    return True

def compare_time(time1):
    return time.struct_time(["","","",time1.split(":")[0],time1.split(":")[1],"","","",""])


def version_delay(slowdown=False):
    try:
        if slowdown:
            if slowdown == 1:
                if varinit.cpver == 9 and varinit.if_long > 128: microcontroller.cpu.frequency = 80000000
            elif slowdown == 2:
                if varinit.cpver == 9 and varinit.if_long > 128: microcontroller.cpu.frequency = 160000000
            return
    except: pass
    # The value from the settings page (saved with Save); 17 until somebody chooses another.
    try:
        _p = float(varinit.settings.get("tx_power", 17))
        wifi.radio.tx_power = _p if 7 <= _p <= 20 else 17.0
    except Exception as e:
        print("tx_power:", e)
        wifi.radio.tx_power = 17.0
    
    varinit.button_delay = 20000 #varinit.debounce_delay = 0.5  
    _full_speed()
    return 100

def _full_speed():
    # 160 MHz on every board. (240 MHz made the scroll view a little faster, but some panels
    # showed stray red pixels in the list.) The XL keeps its own speeds: 160, and 80 MHz in the
    # list and while fetching. The chip only knows 80, 160 and 240: the old 180 MHz was 160 too.
    try:
        if microcontroller.cpu.frequency != 160000000: microcontroller.cpu.frequency = 160000000
    except: pass

def reset_scroll(_delay=0):
    varinit.deviations_timer = time.monotonic()
    varinit.shared["scroll_timer"] = 0
    time.sleep(_delay)
    if varinit.first_start: return
    varinit.shared["loop_counter"] = 0

def line_len():
    # Characters of the line ID to show: "Line ID length", or 0 when "Show line ID" is off.
    # 0 hides the line ID in every view (scroll view and all list modes).
    if not int(varinit.settings.get("show_line_id", 1)): return 0
    return int(varinit.settings["line_length"])

def _D():
    return dicts.language[varinit.settings["language"]]["display"]

def _plain_width(text, font, lower=False):
    total = 0
    for ch in text:
        if lower: ch = ch.lower()
        if ch not in font: ch = "_"
        total += font[ch][0]
    return total

def status_text(msg):
    # One look for every status text on the display: no icon, no trailing symbols, three dots.
    m = str(msg).strip()
    if m.startswith("^"): m = m[1:].strip()
    while m and m[-1] in ":. ": m = m[:-1]
    return m + "..."

def prompt_text(msg):
    # Something for the person to do on the web page: "Select station >".
    m = str(msg).strip()
    while m and m[-1] in ":. ": m = m[:-1]
    return m + " >"

def _prompt(msg):
    return [["1", prompt_text(msg), "", "", ""]]

def _status(msg):
    # A status text in place of the departures (third field empty: no "***" after it).
    return [["1", status_text(msg), "", "", ""]]

def _fault_texts():
    return (status_text(_D().get("no_connection", "No connection")), status_text(_D().get("data_error", "Data error")), "-", "*")

def gui_notify(text, kind="info"):
    # Pop-up on the web page (system 0.996+); silently skipped on an older system.
    try:
        import load_settings
        load_settings.notify(text, kind)
    except Exception as e: print("notify:", e)

def hide_scroll_layers():
    # The scrolling destination names sit above everything else: hide them before a message.
    try:
        for _dtg in varinit.dest_tgs: _dtg.hidden = True
        varinit.overlay_tg.hidden = True
    except: pass
    ticker_hide()

def _blit_text(bmp, text, font, x, y, color=1):
    # Plain text into a bitmap, without renderstring()'s side effects (night count, font
    # switching). Returns the x after the last glyph. Multi-colour glyphs are skipped.
    lower = font is fonts[2] if len(fonts) > 2 else False
    fh = font["fontheight"]
    bw, bh = bmp.width, bmp.height
    for ch in text:
        if lower: ch = ch.lower()
        if ch not in font: ch = "_"
        g = font[ch]
        if not isinstance(g[1], int): continue
        gw = g[0]
        for wx in range(gw):
            px = x + wx
            if px < 0 or px >= bw: continue
            shift = gw - wx
            for h in range(fh):
                py = y + h
                if 0 <= py < bh and (g[h + 1] >> shift) & 1: bmp[px, py] = color
        x += gw
    return x

def _text_width(text, font):
    lower = font is fonts[2] if len(fonts) > 2 else False
    total = 0
    for ch in text:
        if lower: ch = ch.lower()
        if ch not in font: ch = "_"
        g = font[ch]
        if isinstance(g[1], int): total += g[0]
    return total

def show_station_name(seconds=3):
    # "Periodically show station name" in the list view: the name alone on the screen,
    # centred, in the text colour, for a few seconds. The list is drawn again right after.
    # From the list's own fetch the name stays up while the departures load, and the list
    # replaces it at once when it is ready (no black moment); see list_mode.
    name = str(varinit.settings["stations"]["1"]["mystation"]).strip()
    if not name: return
    xs = varinit.display.width <= 64
    font = fonts[2] if (xs and len(fonts) > 2) else fonts[1]
    width = varinit.display.width
    while name and _text_width(name, font) > width: name = name[:-1]
    hide_scroll_layers()
    cls(topbottom)
    x = (width - _text_width(name, font)) // 2
    y = (varinit.display.height - font["fontheight"]) // 2 - varinit.tg3.y
    _blit_text(topbottom, name, font, x, max(0, y), 1)
    refresh()
    if varinit.list_fetching:
        varinit.station_name_until = time.monotonic() + seconds
        return
    time.sleep(seconds)
    cls(topbottom)

def _list_rows():
    # (rows that fit on the screen, row height, font index) of the list as list_mode() draws it.
    s = varinit.settings
    mini = bool(s["mini"])
    if (varinit.rotated and varinit.display.width < 64) or (varinit.display.width <= 64 and not varinit.rotated) or side_by_side(): mini = True
    if s["long"] == -1 and not varinit.rotated: mini = True
    large = not mini and int(s.get("large_list", 0))
    step = 6 if mini else (13 if large else 8)
    rows = varinit.display.height // step
    # The large font is 12 pixels high in rows of 13: the last row does without the empty line
    # under it, so 64 pixels hold five rows (and list_mode draws five), not four.
    if large: rows = (varinit.display.height + 1) // step
    return max(1, rows), step, (2 if mini else (0 if large else 1))

def _wrap_text(text, width):
    # Words of a text over as many rows as needed for a width in pixels (current font).
    if _D()["no_more_departures"] in str(text): return [str(text)]   # the night count looks for the whole phrase
    lines, cur = [], ""
    for word in str(text).split():
        trial = (cur + " " + word) if cur else word
        if cur and strlen(trial) > width:
            lines.append(cur); cur = word
        else: cur = trial
    if cur: lines.append(cur)
    return lines or [""]

# ── Traffic disruption messages on the last row of the list ───────────────────────────────
# The last row is taken from the departures while there are messages. Each message runs once
# from the right edge to the left, then the next one starts. code.py moves it (ticker_tick).
TICKER_REFETCH = 600      # seconds between fetches of the message list
TICKER_STEP = 0.03        # seconds per pixel

def scroll_factor():
    # "Scroll speed": Normal 1, Slow 2 (twice as long per pixel). Also slows the moving
    # destination names and the traffic messages in the list. (Max is for the scroll view only:
    # see _period_ms(); everything else moves as at Normal.)
    try: return 2 if int(varinit.settings.get("scroll", 0)) == 1 else 1
    except: return 1
_ticker = {"msgs": [], "idx": 0, "fetched": -100000, "w": 0, "x": 0, "loaded": False, "step_at": 0, "gap_at": 0,
           "ad": None,          # an ad waiting for its pass on the message row
           "ad_on": False}      # the ad is the text on the row now

# ── Updates without a visible stop ────────────────────────────────────────────────────────
# Fetching and redrawing the list takes a moment in which nothing can move. So the update
# waits for a moment when nothing is moving: the gap between two messages, or all scrolling
# names standing still. It never waits longer than FETCH_HOLD seconds past its time for a
# message (NAME_HOLD for names: with several of them a common standstill can take long), and
# a message that ends within FETCH_EARLY seconds before the update brings it forward.
# While the board waits for the server's answer the moving parts keep moving (fetch_data).
FETCH_HOLD = 25
NAME_HOLD = 10
FETCH_EARLY = 6
GAP_MAX = 3               # the longest time the message row stays empty while it waits for an update
_smooth = {"idle": False, "fails": 0, "off": False, "dest_at": 0,
           "fn": None,      # the scroll view's frames, while it fetches (_scroll_idle)
           "poll": 0.01}    # seconds per wait for the server's answer

def ticker_moving():
    try: return bool(_ticker["loaded"] and not varinit.ticker_tg.hidden and not _ticker["gap_at"])
    except: return False

def _ticker_in_gap():
    try: return bool(_ticker["loaded"] and not varinit.ticker_tg.hidden and _ticker["gap_at"])
    except: return False

def _dest_moving(now):
    # A name that scrolls, or starts to within half a second.
    try:
        if not int(varinit.settings.get("dest_scroll", 1)): return False
        for _rs in varinit.dest_scroll_state.values():
            if _rs["overflow"] > 0 and now > _rs.get("pause_end", 0) - 0.5: return True
    except: pass
    return False

def list_update_due():
    """True when the list should be fetched and redrawn now (called every turn of the main loop)."""
    now = time.monotonic()
    due = varinit.shared["scroll_timer"] + varinit.updatedelay
    if _ticker_in_gap(): return now > due - FETCH_EARLY
    if now <= due: return False
    if ticker_moving(): return now > due + FETCH_HOLD
    if _dest_moving(now): return now > due + NAME_HOLD
    return True

def dest_scroll_tick():
    # One pixel per step, at most 25 steps a second. A name moves left until its end
    # is visible, waits, moves back to its start, waits, and so on.
    try:
        if not int(varinit.settings.get("dest_scroll", 1)): return
        _nt = time.monotonic()
        if _nt < _smooth["dest_at"]: return
        _scrolled = False
        for _rx, _rs in varinit.dest_scroll_state.items():
            _ov = _rs["overflow"]
            if _ov <= 0: continue
            if _nt < _rs.get("pause_end", 0): continue
            _dir = _rs.get("dir", 1)
            _pos = _rs["pos"] + _dir
            _rs["pos"] = _pos
            if "bmp" in _rs: _copy_window(topbottom, _rs["bmp"], _rs["start_x"], _rs["y"], _pos, _rs["w"])
            else: varinit.dest_tgs[_rx].x = _rs["start_x"] - _pos
            if _pos >= _ov or _pos <= 0:
                _rs["dir"] = -_dir
                _rs["pause_end"] = _nt + 1.5
            _scrolled = True
        if _scrolled:
            _smooth["dest_at"] = _nt + 0.04 * scroll_factor()
            refresh()
    except: pass

# ── Scrolling names with several stations side by side ───────────────────────────────────
# A column has no layer of its own to slide a name behind, so the visible part of the name
# is copied from a bitmap that holds the whole name into the list, one pixel further each step.
try: import bitmaptools
except: bitmaptools = None
CELL_W = 200
_cell_bmps = {}

def _copy_window(dst, src, x, y, x1, w):
    # Copies w columns of src, from column x1 on, to (x, y) in dst. False if the board cannot.
    try:
        x2 = min(x1 + w, src.width)
        if bitmaptools: bitmaptools.blit(dst, src, x, y, x1=x1, y1=0, x2=x2, y2=src.height)
        else: dst.blit(x, y, src, x1=x1, y1=0, x2=x2, y2=src.height)
        return True
    except Exception as e:
        print("copy window:", e)
        return False

def _cell_bmp(key, height):
    b = _cell_bmps.get(key)
    if b is None or b.height != height:
        b = displayio.Bitmap(CELL_W, height, 10)
        _cell_bmps[key] = b
    return b

def _fetch_idle():
    # Called while the board waits for the server: the moving parts of the list go on.
    if _smooth["fn"]: return _smooth["fn"]()
    ticker_tick(_hold=False)
    dest_scroll_tick()

def _msgs_on():
    # Traffic messages: switched on, and an operator that sends them.
    try: return bool(int(varinit.settings.get("show_msgs", 0)) and varinit.settings["stations"]["1"]["operator"] in ("sl", "vt"))
    except: return False

def ticker_wanted():
    # The message row: for traffic messages, and for an ad (also with the messages switched off).
    try:
        if getattr(varinit, "ticker_tg", None) is None or varinit.shared["nightcount"] >= 2: return False
        return bool(_ticker["ad"] or _ticker["ad_on"] or _msgs_on())
    except Exception as e:
        print("ticker:", e)
        return False

def ticker_hide():
    try: varinit.ticker_tg.hidden = True
    except: pass

def ticker_reset():
    # Station, operator or the setting changed: forget the messages and fetch again.
    _ticker["msgs"] = []; _ticker["idx"] = 0; _ticker["fetched"] = -100000; _ticker["loaded"] = False; _ticker["ad_on"] = False
    ticker_hide()

def ticker_color():
    try:
        c = varinit.settings.get("msgs_color", "white")
        varinit.ticker_palette[1] = {"white": varinit.palette[8], "gray": varinit.palette[2], "amber": varinit.palette[9]}.get(c, varinit.palette[1])
    except: pass

def _ticker_fetch():
    if not _msgs_on(): return
    now = time.monotonic()
    if now < _ticker["fetched"] + TICKER_REFETCH: return
    _ticker["fetched"] = now
    try:
        stn = varinit.settings["stations"]["1"]
        data = json.loads(fetch_data(*data_server(), args="/get_deviations?country=" + stn["country"] + "&operator=" + stn["operator"] + "&station=" + str(stn["siteid"])))
        msgs = [" ".join(str(m).split()) for m in data if str(m).strip()] if isinstance(data, list) else []
        if msgs != _ticker["msgs"]:
            _ticker["msgs"] = msgs; _ticker["idx"] = 0; _ticker["loaded"] = False
    except Exception as e:
        print("ticker fetch:", e)      # keep showing the messages we already have

def _ticker_load():
    # The next text of the message row: an ad that waits, else the next traffic message.
    if _ticker["ad"]:
        text = _ticker["ad"]; _ticker["ad"] = None; _ticker["ad_on"] = True
    else:
        _ticker["ad_on"] = False
        msgs = _ticker["msgs"] if _msgs_on() else []
        if not msgs: return False
        text = msgs[_ticker["idx"] % len(msgs)]
        _ticker["idx"] = (_ticker["idx"] + 1) % len(msgs)
    bmp = varinit.ticker_bmp
    _fi = _list_rows()[2]
    if _fi >= len(fonts): _fi = 1
    _ticker["font"] = _fi
    font = fonts[_fi]
    while text and _text_width(text, font) > bmp.width: text = text[:-1]
    bmp.fill(0)
    _ticker["w"] = _blit_text(bmp, text, font, 0, 0, 1)
    _ticker["x"] = varinit.display.width
    _ticker["gap_at"] = 0
    varinit.ticker_tg.x = _ticker["x"]
    _ticker["loaded"] = True
    return True

def ticker_rows(trainlist):
    """Called for each list that is about to be drawn. True when the last row belongs to the
    messages (the list then gets one row less); also shows or hides the moving text."""
    if not ticker_wanted() or not isinstance(trainlist, list) or not trainlist or not isinstance(trainlist[0], list):
        ticker_hide()
        return False
    _ticker_fetch()
    if not (_ticker["ad"] or _ticker["ad_on"] or (_ticker["msgs"] and _msgs_on())):
        ticker_hide()
        return False
    rows, step, _fi = _list_rows()
    if not _ticker["loaded"] or _ticker.get("font") != _fi: _ticker_load()
    ticker_color()
    # last row of the list; with the large font the rows may not fill the height, so: the bottom
    # (unless the last row already ends at the bottom edge, as the five rows of a 64 pixel board do)
    if step == 13: varinit.ticker_tg.y = (rows - 1) * step if rows * step > varinit.display.height else varinit.display.height - step
    else: varinit.ticker_tg.y = (1 if step == 6 else 0) + (rows - 1) * step
    varinit.ticker_tg.hidden = False
    return True

def ticker_tick(_hold=True):
    # One pixel to the left per step; after the last pixel has left the screen the next message
    # starts. If the list is updated within a few seconds, the row first stays empty until that
    # is done (_hold; see list_update_due).
    try:
        tg = varinit.ticker_tg
        if tg.hidden or not _ticker["loaded"]: return
        now = time.monotonic()
        if now < _ticker["step_at"]: return
        _ticker["step_at"] = now + TICKER_STEP * scroll_factor()
        if _ticker["x"] < -_ticker["w"]:
            if not _hold: return          # an update is running: the next message starts after it
            if not _ticker["gap_at"]: _ticker["gap_at"] = now
            _soon = now > varinit.shared["scroll_timer"] + varinit.updatedelay - FETCH_EARLY
            if _soon and now < _ticker["gap_at"] + GAP_MAX: return
            _ticker["gap_at"] = 0
            if not _ticker_load():
                # (an ad has passed and there are no messages: the list gets its last row back)
                _ticker["loaded"] = False; tg.hidden = True
                varinit.shared["scroll_timer"] = now - varinit.updatedelay
                return
        else:
            _ticker["x"] -= 1
            tg.x = _ticker["x"]
        refresh()
    except Exception as e: print("ticker tick:", e)

def _msg_font():
    # The font of a message on the screen: mini on the XS, rotated and the mini setting, else small.
    mini = varinit.settings["long"] == -1 or varinit.rotated or varinit.display.width <= 64
    return mini, (fonts[2] if (mini and len(fonts) > 2) else fonts[1])

def _msg_lines(text, mini, font, width):
    # The words of a text over as many rows as it needs for the width.
    def _w(t):
        if mini: t = t.lower()
        return sum(font[c][0] if c in font else font["_"][0] for c in t)
    # "No departures" drives the night count in renderstring(), which looks for the whole
    # phrase in one row: never split it.
    if _D()["no_more_departures"] in str(text): return [str(text)]
    lines, cur = [], ""
    for word in str(text).split():
        trial = (cur + " " + word) if cur else word
        if cur and _w(trial) > width:
            lines.append(cur); cur = word
        else: cur = trial
    if cur: lines.append(cur)
    return lines or [""]

def draw_centered(texts, colors=None, top_min=0, _refresh=True):
    # Texts in the middle of the screen: each one wrapped over as many rows as it needs, every
    # row centred across, the whole block centred up and down (never above top_min, the first
    # free pixel row, for example under the clock row). colors: one per text (True: text colour).
    mini, font = _msg_font()
    W, H = varinit.display.width, varinit.display.height
    step = 6 if mini else 8
    rows = []
    for i, t in enumerate(texts):
        c = colors[i] if colors and i < len(colors) else True
        for l in _msg_lines(t, mini, font, W): rows.append((l, c))
    rows = rows[:max(1, (H - top_min) // step)]
    fh = font["fontheight"]
    y0 = max(top_min, (H - ((len(rows) - 1) * step + fh)) // 2 + 1)
    if y0 + (len(rows) - 1) * step + fh > H: y0 = max(0, H - (len(rows) - 1) * step - fh)
    for i, (l, c) in enumerate(rows):
        _w = sum(font[ch][0] if ch in font else font["_"][0] for ch in (l.lower() if mini else l))
        # The bitmap of these texts lies at tg3.y in the list (0 in the other views, where
        # renderstring puts it at 0 for a message).
        _base = varinit.tg3.y if int(varinit.settings.get("listmode", 0)) else 0
        renderstring(l, 100 + i, smallfont=True, sys_msg=c, mini=mini, start_x=max(0, (W - _w) // 2),
                     target_offs=y0 + i * step - _base)
    if _refresh: refresh()

def screen_message(line1, line2=None, color1="white", color2=True, _delay=0):
    """A message on an otherwise empty screen, in the middle: line1 (grey unless color1=True
    for the text colour), optionally line2 below it. The app's next redraw replaces it."""
    hide_scroll_layers()
    cls(top); cls(bottom); cls(topbottom)
    if line2 is None: draw_centered([str(line1)], [color1])
    else: draw_centered([str(line1), str(line2)], [color1, color2])
    if _delay: time.sleep(_delay)

def wifi_error_text(e):
    s = str(e).lower()
    if "no network with" in s: return "Network not found"
    if "authentication" in s: return "Wrong password"
    return "Connect failed"

def show_status(text):
    # A status text or a message from the data server, in the middle of the screen: wrapped
    # over the rows of the screen when it is longer than one row.
    draw_centered([str(text)])

def sysprint(_string, line, color=True, cls=False, shading=False, _refresh=True, ontop=False, _delay=0):
    _invertcolor = 2 if shading else 0
    renderstring(_string + " ", line, smallfont=True, sys_msg=color, shading=shading, shade=False, invertcolor=_invertcolor, _cls=cls, ontop=ontop)
    refresh() if _refresh else None
    time.sleep(_delay)

def switch(_screen=True, _cls=False, force=False, wifi_screen=False, animate=False):
    # (animate: the old 32-step slide between the screens; no longer used anywhere, the screen
    # changes in one step)
    def bounce(direction):
        if not animate:
            # In one step, without the slide (the status page when the app starts)
            varinit.tg1.y += 32 * direction
            varinit.tg2.y += 32 * direction
            varinit.tg3.y += 32 * direction
            refresh()
            return
        for x in range(32):
            varinit.tg1.y -= -direction
            varinit.tg2.y -= -direction
            varinit.tg3.y -= -direction
            refresh()
    if _cls: cls(_cls)
    if _screen: 
        direction = -1 if force and not varinit.tg3.y == 0 or not varinit.tg3.y == 0 else 1
        if direction == -1: 
            cls(topbottom)
            if not force: list_splash(_settings=varinit.shared["startup"])
            if wifi_screen: update_screen()
        else: 
            renderstring(_top_colour() + varinit.text[4]+ varinit.settings["stations"]["1"]["mystation"][:16], 1, 0,large=True, _cls=top)
        bounce(direction)
    cls(bottom, _refresh=True)
    reset_scroll()
    # web settings routes all funnel through here (usually via _screen=False),
    # so this is also the one place a plugin skin needs to hear about changes
    if varinit.active_skin_ns:
        try: varinit.active_skin_ns["refresh_settings"]()
        except Exception as e: print("Skin refresh_settings error:", e)

def merged_list():
    # "Multiple stations" as one list: the departures of all chosen stations sorted by time and
    # shown as if they came from one station, in every view and skin. On the XS it is the only way.
    if not int(varinit.settings.get("multiple", 0)): return False
    if varinit.display.width <= 64 or varinit.rotated: return True     # too narrow for columns
    return bool(int(varinit.settings.get("merged_list", 0)))

def side_by_side():
    # "Multiple stations" with one column per station: list view, smallest font.
    return bool(int(varinit.settings.get("multiple", 0))) and not merged_list()

def merge_stations():
    # The stations that go into the merged list: three on the XS and on an XL set to 3 stations.
    if (varinit.display.width <= 64 and not varinit.rotated) or int(varinit.settings.get("long", 0)) == 1: return ("1", "2", "3")
    return ("1", "2")

def skins_allowed():
    # The downloadable skins are drawn for boards at least 128 pixels wide: not for the XS (64x32).
    return varinit.if_long > 64

def get_skin():
    # Rotated 90 or 270 degrees: always the list. The chosen display style is kept and comes
    # back at 0 and 180 degrees.
    if varinit.rotated: return "list"
    _skin = varinit.settings.get("skin", "list" if int(varinit.settings.get("listmode", 0)) else "scroll")
    if _skin == "cyrillic": _skin = "list"       # was a "skin" that only added letters; they are built in now
    if _skin not in ("scroll", "list") and not skins_allowed(): return "list"
    return _skin

def set_skin(skin_id):
    """Activate a display skin: built-in scroll/list, or a downloadable plugin."""
    varinit.scroll2_on = False       # station 2 of the scroll view goes off the screen; the scroll view turns it on again
    if skin_id != "list":
        # The list's own layers (moving destination names, line ID and minutes over them, the
        # message row) lie above the other views: take them and the list picture away.
        hide_scroll_layers()
        varinit.dest_scroll_state = {}
        cls(topbottom)
    if skin_id == "scroll":
        # Put back what the scroll view draws with: the list leaves its own font (small or
        # mini) and row positions behind, and then the large top line came out in the small
        # font on the bottom half until the next fetch. Show the last departures right away.
        varinit.currentfont = 0
        varinit.font = varinit.fonts[0]
        varinit.tg1.y, varinit.tg2.y, varinit.tg3.y = 0, 16, 32
        varinit.tg2.x = varinit.if_long
        varinit.use_cached_data = True
    if varinit.active_skin_ns and skin_id != varinit.active_skin_id and "on_exit" in varinit.active_skin_ns:
        try: varinit.active_skin_ns["on_exit"]()
        except Exception as e: print("Skin on_exit error:", e)
    if skin_id not in ("scroll", "list") and not skins_allowed():
        print("Skins are not available on this board size:", skin_id)
        skin_id = "list"
    varinit.settings["skin"] = skin_id
    varinit.settings["listmode"] = 0 if skin_id == "scroll" else 1
    if skin_id == "list":
        # From another view: take the scroll view's rows 3-4 (2X, two stations) off the screen.
        # The first list then shows every station at once (list_fresh), from the departures
        # the other view fetched when they are recent.
        try:
            if varinit.tg1b is not None: varinit.tg1b.hidden = True; varinit.tg2b.hidden = True
        except Exception: pass
        cls(topbottom)
        varinit.list_fresh = True
    if skin_id in ("scroll", "list"):
        varinit.active_skin_id = None
        varinit.active_skin_ns = None
        return
    import skinloader
    def _say(text):
        # The settings page darkens the screen while a skin is switched (on_off_counter 0), and
        # drawing a text checks that state: without this the message is drawn on a dark screen.
        varinit.on_off_counter = 1
        screen_message(text)
    try:
        if not skinloader.is_downloaded(skin_id):
            _say("Downloading skin...")
        elif skin_id not in varinit.skin_update_checked and skinloader.check_for_update(skin_id):
            _say("Updating skin...")
            skinloader.update(skin_id)
        varinit.skin_update_checked.add(skin_id)
        ns = skinloader.load(skin_id)
        varinit.active_skin_ns = ns
        varinit.active_skin_id = skin_id
        varinit.shared["scroll_timer"] = ns["on_enter"]()
    except Exception as e:
        print("Skin load error:", e)
        varinit.active_skin_id = None
        varinit.active_skin_ns = None
        varinit.settings["skin"] = "list"
        varinit.settings["listmode"] = 1

def load_text():
    
    #http = "" if int(varinit.settings["long"]) == -1 else "http://"
    http = "IP: "
    _logo = ""   # the old logo tile is no longer drawn in front of the app or station name
    return [_logo+dicts.language[settings["language"]]["display"]["sign"],#+" v" + settings["version"] + "     ",
            "WIFI: " + settings["ssid"] + "      ",
            dicts.language[settings["language"]]["display"]["your_settings"],
            http,
            _logo,
            "",
            status_text(_D()["no_more_departures"]) + " "*200,
            dicts.language[settings["language"]]["display"]["check_connection"] + ": http://",
            "",
            dicts.language[settings["language"]]["display"]["_north_south"],
            dicts.language[settings["language"]]["display"]["_north"],
            dicts.language[settings["language"]]["display"]["_south"]]

def colors():
    varinit.group.hidden = False
    factor = int(varinit.settings["brightness"])+1
    # One text tone, orange. (The "Text tone" choice is gone from the settings page; boards that
    # saved yellow or white get orange. Destination, line ID and minutes have colours of their own.)
    _color = (factor*50,factor*20,0)
    varinit.palette[1] = _color
    # Amber: the colour of the old "Text tone" yellow, a choice in every colour setting
    _amber = (factor*40,factor*20,0)
    varinit.palette[9] = _amber
    ticker_color()
    # destination names that scroll are drawn in a layer of their own, with this one colour
    try: varinit.dest_palette[1] = {"white": (100,100,100), "gray": (32,32,32), "amber": _amber}.get(varinit.settings.get("dest_color"), _color)
    except: pass
    try:
        varinit.overlay_palette[1] = _color
        varinit.overlay_palette[2] = varinit.palette[2]
        varinit.overlay_palette[9] = _amber
    except: pass

def get_deviations():
    country = varinit.settings["stations"]["1"]["country"]
    operator = varinit.settings["stations"]["1"]["operator"]
    siteid = varinit.settings["stations"]["1"]["siteid"]
    if not len(varinit.deviations_list):
        data = fetch_data(*data_server(), args="/get_deviations?country=" + country + "&operator=" + operator + "&station=" + siteid)
        data = json.loads(data)
        varinit.deviations_list = data
    print(*varinit.deviations_list, sep='\n')
    return varinit.deviations_list.pop(0)

def convert_date(dt):
    if_gmt = 60 * (60*2) if "GMT" in dt else 0
    print("■ RFC1123: ", dt)
    try: varinit.today = dt.split(",")[0].replace(" ", "")
    except: pass
    for x in dicts.weekday:
        try: dt = dt.split(x)[1][2:]
        except: continue
    _date = dt.split()[0][:2]
    __month = dt.split(_date + " ")[1][:3]
    _month = dicts.month[__month]
    _year = dt.split(__month + " ")[1][:4]
    _hour = dt.split(_year + " ")[1][:2]
    _minute = dt.split(_hour + ":")[1][:2]
    _second = dt.split(_minute + ":")[1][:2]
    
    if not varinit.first_start: varinit._currenttime = (_hour + ":" + _minute)
    # Reference for tick_clock(): the clock keeps running while nothing is fetched.
    try: varinit.clock_ref = (time.monotonic(), int(_hour) * 60 + int(_minute), dicts.weekday.index(varinit.today))
    except: varinit.clock_ref = None
    _newtime = time.mktime(time.struct_time((int(_year), int(_month), int(_date), int(_hour), int(_minute), int(_second), 0, 0, -1)))
    return _newtime + if_gmt

def manual_dns():
    try:
        print("Attempting manual DNS settings:")
        with open("no_dhcp") as f: no_dhcp = json.loads(f.read())
        for lines in no_dhcp: print(lines, no_dhcp[lines])
        print("---------------------------------------")
        wifi.radio.stop_dhcp()
        new_ip = no_dhcp["ip"]
        new_netmask = no_dhcp["netmask"]
        new_gateway = no_dhcp["gateway"]
        new_dns = no_dhcp["dns"] if len(no_dhcp["dns"]) > 5 else "8.8.8.8"
        wifi.radio.set_ipv4_address(ipv4=ipaddress.IPv4Address(new_ip), netmask=ipaddress.IPv4Address(new_netmask), gateway=ipaddress.IPv4Address(new_gateway), ipv4_dns=ipaddress.IPv4Address(new_dns)) # 
        print("Setting new IP: ", new_ip)
    except: pass

def wifiattempt(errmsg=True, _timeout=None, skipversion=False):
    _timeout = 5
    if "no_dhcp" in os.listdir(): manual_dns()
    #if varinit.settings["ssid"] == "my_ssid": return
    if wifi.radio.connected == True: return
    # The navbar's WiFi menu saves ssid/password to the shared settings (__main__.settings),
    # so take the current values from there instead of this app's own copy.
    import __main__
    varinit.settings["ssid"] = __main__.settings.get("ssid", varinit.settings["ssid"])
    varinit.settings["password"] = __main__.settings.get("password", varinit.settings["password"])
    try:
        wifi.radio.enabled = True
        wifi.radio.connect(ssid=varinit.settings["ssid"], password=varinit.settings["password"].replace("%23","#"), timeout=_timeout)
        print("Connected to ", varinit.settings["ssid"])
        if not varinit.first_start: screen_message(_D()["connecting"], varinit.settings["ssid"])
    except Exception as e: 
        print("WIFI fail for " + varinit.settings["ssid"] + ": ", e)
        varinit.network_delay = 20 if "authentication" in str(e).lower() else 5
        if errmsg:
            if not varinit.first_start: screen_message(wifi_error_text(e), _delay=1)

def check_version():
    try: 
        try: 
            ver_txt = json.loads(fetch_data(host="t-skylt.se", port=80, args="/update/ver.txt",filetype="text"))
            varinit.new_ver = ver_txt["ver"]
            print(varinit.new_ver)
        except: print("Failed to download ver.txt")
        
        if float(varinit.new_ver) > float(varinit.settings["version"]): varinit.new_version_available = 1
        else: print("No new version available")
        #try: varinit.dicts.country_and_operators = ver_txt["country_and_operators"]
        #except: print("Failed to append Operators/Countries")
        try: varinit.ad_delay = ver_txt["ad_delay"]
        except: print("Failed to set advertisement-delay, using default: ", varinit.ad_delay)
        try: varinit.temperature_threshold = ver_txt["temperature_threshold"]
        except: print("Failed to set temperature_threshold, using default: ", varinit.temperature_threshold)
        try: varinit.socket_timeout = ver_txt["socket_timeout"]
        except: print("Failed to set socket_timeout, using default: ", varinit.socket_timeout)
    except:
        varinit.new_version_available = 0
        print("Failed to verify latest version")

def start_ap():
    try:
        #wifi.radio.start_ap(ssid=varinit.ap_name, password=str(pwd_gen()), authmode=(wifi.AuthMode.PSK, wifi.AuthMode.WPA2))
        ap_name = "matrixbox-" + "".join([hex(i) for i in wifi.radio.mac_address]).replace("0x","")[:3] # mac-id för hotspot
        ap_name = str(ap_name)
        wifi.radio.start_ap(ssid=ap_name)
        #wifi.radio.start_dhcp_ap() # Removed DHCP, maybe causing bug http://None ?
        print("Started AP: ", varinit.ap_name)#,pwd_gen())
    except Exception as e: print("Failed to start AP: ", e)

def scan():
    netlist = []
    for networks in wifi.radio.start_scanning_networks(start_channel=1, stop_channel=14):
        if not networks.ssid == varinit.settings["ssid"]: netlist.append(networks.ssid)
        print(networks.ssid)
    wifi.radio.stop_scanning_networks()
    return(netlist)

def disp_init():
    varinit.tg1, varinit.tg2 = displayio.TileGrid(top, pixel_shader=palette), displayio.TileGrid(bottom, pixel_shader=palette)
    varinit.tg3 = displayio.TileGrid(topbottom, pixel_shader=palette)
    varinit.group = displayio.Group()
    tg1group, tg2group = displayio.Group(), displayio.Group()
    tg1group.append(varinit.tg1); tg2group.append(varinit.tg2)
    varinit.group.append(tg1group); varinit.group.append(tg2group)
    tg3group = displayio.Group()
    tg3group.append(varinit.tg3)
    varinit.group.append(tg3group)
    varinit.tg1.x = 0; varinit.tg1.y = 0
    varinit.tg2.x = varinit.if_long; varinit.tg2.y = 16
    varinit.tg3.y = 32
    varinit.palette[2] = (32,32,32)    # vit
    varinit.palette[8] = (100,100,100) # bright white (same as the system's)
    varinit.palette[3] = 0x000765      # morkbla
    varinit.palette[4] = (100,0,0)     # rod
    varinit.palette[5] = (20,20,20)    # grå
    varinit.palette[6] = (20,20,20)    # grå
    varinit.palette[7] = (0,20,0)    # grå
    varinit.display.root_group = varinit.group
    varinit.text = load_text()
    # Destination text smooth-scroll TileGrids (one bitmap per row, transparent background)
    _max_rows = max(8, varinit.if_tall // 6)
    _dest_bmp_w = max(400, varinit.if_long * 3)
    _dest_palette = displayio.Palette(2)
    _dest_palette[0] = 0x000000
    _dest_palette.make_transparent(0)
    _dest_palette[1] = 0xFF6600  # will be updated by colors()
    varinit.dest_palette = _dest_palette
    varinit.dest_bmps = [displayio.Bitmap(_dest_bmp_w, 13, 2) for _ in range(_max_rows)]
    varinit.dest_tgs = [displayio.TileGrid(varinit.dest_bmps[i], pixel_shader=_dest_palette, x=0, y=0) for i in range(_max_rows)]
    _dest_tg_group = displayio.Group()
    for _dtg in varinit.dest_tgs:
        _dtg.hidden = True
        _dest_tg_group.append(_dtg)
    varinit.group.append(_dest_tg_group)
    # Overlay TileGrid: line ID + minutes text drawn on top of dest TileGrids (transparent bg)
    # Index 10 is a solid black: it covers the scrolling destination where the line id and
    # the minutes are, so the name slides in behind them instead of through them.
    varinit.overlay_palette = displayio.Palette(11)
    for _i in range(10): varinit.overlay_palette[_i] = varinit.palette[_i]
    varinit.overlay_palette[10] = 0x000000
    varinit.overlay_palette.make_transparent(0)
    varinit.overlay_bmp = displayio.Bitmap(topbottom.width, topbottom.height, 11)
    varinit.overlay_tg = displayio.TileGrid(varinit.overlay_bmp, pixel_shader=varinit.overlay_palette, x=0, y=0)
    varinit.overlay_tg.hidden = True
    _overlay_group = displayio.Group()
    _overlay_group.append(varinit.overlay_tg)
    varinit.group.append(_overlay_group)
    varinit.dest_scroll_state = {}  # row_x -> {"overflow": int, "pos": int, "pause_end": float, "start_x": int}
    # Traffic disruption messages: one row high, above the list, black behind the text.
    varinit.ticker_tg = None
    if True:      # (also on a rotated display: the row follows the screen's own width and height)
        try:
            varinit.ticker_palette = displayio.Palette(2)
            varinit.ticker_palette[0] = 0x000000
            varinit.ticker_palette[1] = varinit.palette[1]
            varinit.ticker_bmp = displayio.Bitmap(1600, 13, 2)   # high enough for the large list font
            varinit.ticker_tg = displayio.TileGrid(varinit.ticker_bmp, pixel_shader=varinit.ticker_palette, x=varinit.display.width, y=0)
            varinit.ticker_tg.hidden = True
            _ticker_group = displayio.Group()
            _ticker_group.append(varinit.ticker_tg)
            varinit.group.append(_ticker_group)
            _ticker["loaded"] = False
        except Exception as e:
            print("ticker init:", e)
            varinit.ticker_tg = None
    #if varinit.if_long > 128: varinit.palette[2] = (50,30,0)      # svart


def refresh(times = 2):
    _layers_visibility()
    if "S2" in os.uname().machine:  # Träskylt:
        display.refresh(minimum_frames_per_second=0)
        return

    if cpver == 9 and microcontroller.cpu.frequency >= 160000000:
        if varinit.if_long > 128: return display.refresh(minimum_frames_per_second=0)
        if varinit.tg2.x > 64:
            time.sleep(0.001) ########## REMOVED for smoother scroll
        display.refresh(minimum_frames_per_second=0)
        delay = 0.002
        if int(varinit.settings["scroll"]) != 1: return
        if varinit.tg2.x > 64:
            time.sleep(0.001) ########## REMOVED for smoother scroll
        for i in range(3):
            if varinit.cpver == 9: time.sleep(delay)
            display.refresh(minimum_frames_per_second=0)
    else:
        for i in range(times): display.refresh(minimum_frames_per_second=0)

def lights(switch):    
    varinit.group.hidden = True
    if switch: colors()

def nightcheck(force=False, _switch=False, turnon=False):
    if not check_timer(): 
        varinit.group.hidden = 1
        return


    if _switch: varinit.on_off_counter = 1 - varinit.on_off_counter
    if turnon: 
        varinit.group.hidden = 1 - varinit.group.hidden
        varinit.shared["nightcount"] = 0
        return
    
    if force: return lights(True)
    elif varinit.on_off_counter == 0 or int(varinit.settings["sleep"]) == 1 and varinit.shared["nightcount"] > 1:
        if not varinit.group.hidden: return lights(False)
    else: lights(True)
    
def data_server():
    # Host/port of the departures data server (get_departures, search_stop, get_deviations).
    # Configurable for self-hosting; defaults to the official T-Skylt server.
    return varinit.settings.get("data_host") or "data.t-skylt.se", int(varinit.settings.get("data_port") or 90)

# --- Danish real-time (Rejseplanen) with the user's own API key -------------
# Ported from the server's denmark.py so the board calls the API directly and
# skips the shared server key (and its rate limit). Output has the same shape
# as data.t-skylt.se, so the rest of the departure code is unchanged.
_DK_API = "https://www.rejseplanen.dk/api/"

_DK_TYPE_MAP = {
    "m": "metro", "metro": "metro",
    "regional": "train", "re": "train", "express": "train", "lyn": "train",
    "reg": "train", "ic": "train", "s-tog": "train", "tog": "train",
    "exb": "bus", "nb": "bus", "tb": "bus", "hv-bus": "bus",
    "f": "ship", "let": "tram",
}

def _dk_map_type(t):
    if t in _DK_TYPE_MAP: return _DK_TYPE_MAP[t]
    if "bus" in t: return "bus"
    if "ic" in t: return "train"
    if "letbane" in t: return "tram"
    return t

def _dk_get_json(path):
    from __main__ import requests
    r = requests.get(_DK_API + path, timeout=10)
    try: body = r.text
    finally:
        try: r.close()
        except Exception: pass
    return json.loads(body)

def dk_load_departures(stop_id, api_key):
    x = _dk_get_json("departureBoard?accessId=" + api_key + "&line=True&format=json&id=" + str(stop_id))
    results = []
    for dep in x.get("Departure", []):
        try:
            pas = dep["ProductAtStop"]
            kind = _dk_map_type(pas["catOutL"].lower())
            try: line = pas["line"]
            except Exception: line = pas["operatorInfo"]["name"]
            time_str = dep.get("rtTime") or dep["time"]
            results.append({
                "destination": dep["direction"].replace("via ", ""),
                "direction_code": "0",
                "expected": (dep["date"] + "T" + time_str + ":00")[:19],
                "line": {"id": line.replace("-", "."), "transport_mode": kind.upper()},
                "deviations": [],
                "id": line,
            })
        except Exception as e:
            print("dk skip:", e)
    print("DK departures:", len(results))
    return {"departures": results}

def dk_search_stop(name, api_key):
    # Returns {stop name: stop id}, same shape as the server's /search_stop.
    q = str(name).strip().replace(" ", "%20")
    x = _dk_get_json("location.name?format=json&accessId=" + api_key + "&input=" + q)
    print("DK search:", q, "| response keys:", list(x.keys()) if isinstance(x, dict) else type(x))
    if isinstance(x, dict) and "errorCode" in x:
        print("DK API error:", x.get("errorCode"), x.get("errorText"))
    out = {}
    for item in x.get("stopLocationOrCoordLocation", []):
        st = item.get("StopLocation")
        if st and st.get("name") and st.get("extId"):
            out[st["name"]] = st["extId"]
    print("DK stops found:", len(out))
    return out

def _fetch_raw(host, port, request, idle=None):
    # Sends the request and returns everything the server answers (1024 empty bytes first, as
    # before). idle: called again and again while there is nothing to read yet.
    # The pieces are kept apart and put together once at the end: a buffer grown piece by piece
    # makes a new, bigger block each time, and on the board each block of some kilobytes can set
    # off the memory's clean-up (about 0.2 s).
    pieces = []
    try:
        with pool.socket() as s:
            s.settimeout(varinit.socket_timeout)
            s.connect((host, port))
            if idle: idle()
            s.sendall(request)
            buff = bytearray(512)
            if idle:
                s.settimeout(_smooth["poll"])
                _end = time.monotonic() + varinit.socket_timeout
                while True:
                    try: data = s.recv_into(buff)
                    except OSError as e:
                        _no = e.args[0] if e.args else None
                        if _no in (11, 116) and time.monotonic() < _end:     # nothing to read yet
                            idle()
                            continue
                        raise
                    if not data: break
                    pieces.append(bytes(buff[:data]))
                    idle()
            else:
                data = s.recv_into(buff)
                while data:
                    pieces.append(bytes(buff[:data]))
                    data = s.recv_into(buff)
    except Exception as e:
        print("Socket error: ", e)
    except: print("Socket error")
    cache = bytearray(1024 + sum(len(p) for p in pieces))      # MAX FILESIZE
    pos = 1024
    for p in pieces:
        cache[pos:pos + len(p)] = p
        pos += len(p)
    return cache

def fetch_data(host, port=80, args="", headers = "", filetype="text"):
    if varinit.if_long > 128 and not int(varinit.settings["listmode"]): version_delay(slowdown=1)
    
    data = ""
    cache = ""
    try: _from = binascii.hexlify(varinit.settings["stations"]["1"]["mystation"]).decode("utf-8")
    except: _from = binascii.hexlify(bytearray(varinit.settings["stations"]["1"]["mystation"])).decode("utf-8")
    headers = "User-Agent: " + str(id) + "\r\n"
    headers += "Accept: application/json\r\n" + "Content-Type: application/json\r\n" + "Host: " + host + "\r\n" + "Version: " + str(varinit.settings["version"]) + "\r\n"
    headers += "Uptime: " + str(round((time.monotonic() - varinit.starttime)/60)) + "\r\n"
    headers += "OS-Version: " + str(varinit.cpver) + "\r\n"
    headers += "Country: " + str(varinit.settings["stations"]["1"]["country"]) + "\r\n"
    headers += "Operator: " + str(varinit.settings["stations"]["1"]["operator"]) + "\r\n"
    headers += "Siteid: " + str(varinit.settings["stations"]["1"]["siteid"]) + "\r\n"
    headers += "From: " + str(_from) + "\r\n"
    headers += "Version: " + "d" + str(varinit.version) + "\r\n"
    headers += "User: " + str(varinit.settings["user"]) + "\r\n"
    headers += "Temperature: " + str(round(microcontroller.cpu.temperature))
    _bg_tick()
    print("-Fetching------------------------------------------------ ")
    print("■ HOST: ", host)
    print("■ ARGS: ", args)
    print("■ PORT: ", port)
    print("■ FILETYPE: ", filetype)
    request = b"GET " + args + " HTTP/1.0\r\n" + headers + "\r\n\r\n"
    # While the list is shown, the answer is read in short waits with the moving text stepped in
    # between (_fetch_idle). If that way of reading fails, the same request is made once more the
    # plain way; after three such cases in a row it stays switched off until the next start.
    _idle = (_smooth["fn"] or _fetch_idle) if (_smooth["idle"] and not _smooth["off"]) else None
    cache = _fetch_raw(host, port, request, _idle)
    if _idle:
        if b"\r\n\r\n" in cache: _smooth["fails"] = 0
        else:
            print("Stepped read failed, plain read")
            cache = _fetch_raw(host, port, request, None)
            if b"\r\n\r\n" in cache:
                _smooth["fails"] += 1
                if _smooth["fails"] >= 3: _smooth["off"] = True; print("Stepped read switched off")
    try:
        if filetype == "binary":
            separator = b'\r\n\r\n'
            index = cache.find(separator)
            if index != -1: cache = cache[index+len(separator):]
            return cache
        # (the headers and the body found in the bytes and decoded each on its own: on the board,
        # splitting the decoded text of the whole answer takes about 0.2 s)
        _hdr = cache.find(b"\r\n\r\n")
        x = cache[:_hdr].decode("utf-8") if _hdr >= 0 else cache.decode("utf-8")
        _bg_tick()
        if _hdr < 0: raise ValueError("no end of the headers")
        data = cache[_hdr + 4:].decode("utf-8")
        if _smooth["fn"]: _smooth["body"] = (cache, _hdr + 4, data)      # (see _loads_stepwise)
        _bg_tick()
    except: print("Reading error")
    
    try:
        date = x.split("Date:",1)[1]
        date = date.split("\r\n")[0]
        varinit.currenttime = convert_date(date)
        varinit.server_time = (time.monotonic(), varinit.currenttime)
    except: pass
    print("--------------------------------------------------------- ")
    if varinit.if_long > 128 and not int(varinit.settings["listmode"]): version_delay(slowdown=2)
    #print("DATA ", data)
    return data

def sort_by_minutes(lst):
    def get_minutes(sub_lst): return int(sub_lst[3].split()[0])
    lst.sort(key=get_minutes)
    return lst

def sort_by_hours(lst):
    def __sort(lst):
        return sorted(lst, key=lambda x: x[3])

    if "23:" in str(lst):
        lst = json.dumps(lst)
        lst = json.loads(lst.replace("00:", "24:"))
        lst = __sort(lst)
        lst = json.dumps(lst)
        lst = json.loads(lst.replace("24:", "00:"))
        return lst
    return __sort(lst)


def _converttime(ts, age = 0): return time.mktime(time.struct_time((int(ts[:4]),int(ts[5:7]),int(ts[8:10]),int(ts[11:13]),int(ts[14:16]),int(ts[17:19]) + int(age),0,-1,-1)))

def _server_msg_row(data):
    # A message from the data server shown in place of the departures.
    # "Loading..." is retried fast (data is on its way); any other message
    # (e.g. "Use VBB/BVG" when a live source is down) can stay for a long time,
    # so list mode goes back to its normal refresh interval for it.
    varinit.server_msg = not str(data["msg"]).startswith("Loading")
    return [["1", data["msg"], "","",""]]

def traffic_parser(data, traffic_type, num="1"):
    ## Vänder "DIRECTION" på BUSES och TRAINS ##############
    stn = varinit.settings["stations"][num]
    direction = int(stn["direction"])
    night_buses_only = 0    # the "night buses only" option was removed from the settings page
    if traffic_type in ("TRAIN", "BUS", "TRAM") and direction:
        direction = 3 - direction
    ########################################################
    print(" >>", traffic_type)
    dataout = []
    _maxdest = int(varinit.settings["maxdest"])
    if int(varinit.settings["listmode"]): _maxdest = varinit.if_tall // 8
    #show_lines = varinit.settings["show_lines"]
    #has_line_filter = isinstance(show_lines, list) and len(show_lines) > 0
    clocktime = varinit.settings["clocktime"]
    rt_indicator = varinit.settings["rt_indicator"]
    offset = int(stn["offset"])
    # Merged list (always on the XS): one list, so one "Hide within" for every station: station 1's.
    if merged_list():
        try: offset = int(varinit.settings["stations"]["1"]["offset"])
        except Exception: pass
    try: 
        if not data["departures"] and "msg" in data:
            return _server_msg_row(data)
    except: pass
    for all in data["departures"]:
        _bg_tick()                      # (the scroll view's frames go on meanwhile)
        if len(dataout) > _maxdest: break
        line = all["line"]
        if traffic_type != line["transport_mode"]: continue
        if traffic_type == "BUS" and stn["operator"] == "sl" and night_buses_only:
            if str(line["id"])[-2:-1] != "9":
                continue
        if len(str(varinit.settings["show_lines"])) > 4:
            print(str(varinit.settings["show_lines"]))
            if not all["line"]["id"].lower() in varinit.settings["show_lines"]: continue
        difference = _converttime(all["expected"]) - varinit.currenttime
        if difference < 0: continue
        minsleft = str(round(difference/60))
        if int(minsleft) > offset:      # (all digits: 123 minutes is not 12)
            if line["transport_mode"] == "ZET":
                if int(line["id"]) < 18:
                    line["transport_mode"] = "TRAM"
                else: line["transport_mode"] = "BUS"

            if not int(all["direction_code"]) or not int(direction) or int(direction) == int(all["direction_code"]):
                _minsleft = str(all["expected"].split("T")[1][:5]) if clocktime else minsleft
                if line["id"] == "0": line["id"] = ""
                try: 
                    delay = all["deviations"][0] if rt_indicator else ""
                except: delay = ""
                # A delay arrives as "+2" or, from some operators, as a number of minutes: skins get the text form.
                _late = all.get("delay") or ""
                if isinstance(_late, int): _late = ("+" if _late >= 0 else "") + str(_late)
                dep = ["0", str(line["id"]), all["destination"], _minsleft, str(all["direction_code"]), all.get("color", ""), str(_late), delay,
                       # for skins: the platform (operators that send one) and the departure as clock time
                       str(all.get("platform") or ""), str(all["expected"].split("T")[1][:5]),
                       # the transport mode, for the vehicle icon in the list
                       str(line["transport_mode"])]
                _strip_dest = varinit.settings.get("strip_dest", [])
                if isinstance(_strip_dest, list):
                    for _sd in sorted(_strip_dest, key=lambda p: -len(str(p))):
                        if _sd: dep[2] = dep[2].replace(_sd, "").strip()
                if traffic_type != "METRO":
                    if line["transport_mode"] == traffic_type:
                        dep[2] = dep[2].split('(')[0]
                        dataout.append(dep)
                elif line["transport_mode"] == traffic_type:
                    if stn["operator"] != "sl":
                        dataout.append(dep)
                    else:
                        line_id = int(line["id"])
                        if (int(stn["green"]) and line_id in (17, 18, 19)) or \
                           (int(stn["red"]) and line_id in (13, 14)) or \
                           (int(stn["blue"]) and line_id in (10, 11)):
                            dataout.append(dep)
    return dataout

def _loads_stepwise(raw):
    # json.loads() of the server's answer, one departure at a time, with the scroll view's frames
    # in between (all 35 departures in one go stop the board for about 0.2 s). Anything not
    # shaped as expected is read the usual way.
    try:
        _body = _smooth.pop("body", None)
        if _body is not None and _body[2] is raw: b, off = _body[0], _body[1]    # the answer's own bytes
        else: b, off = (raw.encode() if isinstance(raw, str) else bytes(raw)), 0
        i = b.find(b'"departures"', off)
        a = b.find(b'[', i) if i >= 0 else -1
        if a < 0: return json.loads(raw)
        items = []; pos = a + 1; n = len(b)
        while True:
            while pos < n and b[pos] in (32, 9, 10, 13, 44): pos += 1     # spaces, line ends, commas
            if pos >= n: return json.loads(raw)
            if b[pos] == 93: break                                        # ]
            if b[pos] != 123: return json.loads(raw)                      # {
            end = _obj_end(b, pos)
            if end < 0: return json.loads(raw)
            _bg_tick()
            items.append(json.loads(b[pos:end + 1].decode()))
            pos = end + 1
            _bg_tick()
        data = json.loads((b[off:a] + b"[]" + b[pos + 1:]).decode())
        data["departures"] = items
        return data
    except Exception as e:
        print("stepwise json:", e)
        return json.loads(raw)

def _obj_end(b, i):
    # Index of the } that closes the { at i; braces inside strings (and escaped quotes) do not count.
    depth = 0
    while True:
        q = b.find(b'"', i); o = b.find(b'{', i); c = b.find(b'}', i)
        if c < 0: return -1
        k = c
        if 0 <= o < k: k = o
        if 0 <= q < k: k = q
        if k == q:
            e = q + 1
            while True:
                e = b.find(b'"', e)
                if e < 0: return -1
                j = e - 1; nb = 0
                while b[j] == 92: nb += 1; j -= 1                   # backslashes before the quote
                if nb % 2 == 0: break
                e += 1
            i = e + 1
        elif k == o: depth += 1; i = o + 1
        else:
            depth -= 1
            if depth == 0: return c
            i = c + 1

FETCH_FAILS_BEFORE_FAULT = 3      # calls to the server that have to fail in a row...
FETCH_STALE_SECONDS = 300         # ...and how old the loaded departures have to be, before a fault text shows

def _held_departures(num):
    # A call to the server failed. The departures loaded last stay on the screen, counted down
    # against the board's own clock, until several calls in a row have failed and that data is
    # over five minutes old. Returns that data, or None when the fault text is due.
    fails = varinit.fetch_fails.get(num, 0) + 1
    varinit.fetch_fails[num] = fails
    at = varinit.cached_departure_at.get(num)
    if at is None or num not in varinit.cached_departure_data: return None
    if fails >= FETCH_FAILS_BEFORE_FAULT and time.monotonic() - at > FETCH_STALE_SECONDS: return None
    st = varinit.server_time
    if st:
        try: varinit.currenttime = st[1] + int(time.monotonic() - st[0])
        except Exception as e: print("held clock:", e)
    print("■ Fetch failed (" + str(fails) + "), keeping loaded departures for station", num)
    return varinit.cached_departure_data[num]

def get_departure(num = "1", dataout = [["1", "Data error...","","",""]], _single=False):
    varinit.server_msg = False
    # Merged list: whoever asks for "the" departures (list, scroll view, any skin) gets all stations as one.
    if num == "1" and not _single and merged_list(): return merge_departures(merge_stations())
    if varinit.settings["stations"][num]["siteid"] == "00" or not varinit.settings["stations"][num]["operator"]: return _prompt(dicts.language[varinit.settings["language"]]["settings"]["select_operator"])
    if varinit.settings["stations"][num]["siteid"] == "0": return _prompt(_D().get("search_station", "Search station"))
    if varinit.settings["stations"][num]["siteid"] == "000": return _prompt(_D()["select_station"])
    if time.monotonic() > varinit.show_station_timer + varinit.show_station_interval and not varinit.shared["nightcount"]:
        if "demo" in os.listdir() or int(settings["show_my_station"]):
            _out = varinit.text[4]+ settings["stations"][num]["mystation"]
            if "demo" in os.listdir(): _out = "%-Skylt.se"
            if not varinit.settings["listmode"]:
                # The scroll view shows it once the new departures are drawn (scroll_name_show).
                if get_skin() == "scroll": varinit.scroll_name_due = True
                else: renderstring(_top_colour() + _out, 1, 0, _cls=top, _refresh=True)   # at once, not column by column
            elif "demo" not in os.listdir(): show_station_name()
        varinit.show_station_timer = time.monotonic()
    if varinit.use_cached_data and num in varinit.cached_departure_data:
        data = varinit.cached_departure_data[num]
        varinit.use_cached_data = False
        print("■ Using cached data for station", num)
    else:
      _held = False
      try: 
        _bg_tick()
        temperature_check()
        _bg_tick()
        _stn = varinit.settings["stations"][num]
        _dk_key = str(varinit.settings.get("dk_api_key", "")).strip()
        if _dk_key and _stn["country"].lower() == "dk" and _stn["operator"].lower() == "dk_rt":
            # Own Rejseplanen key: call the API directly, bypassing the shared server key
            data = dk_load_departures(str(_stn["siteid"]), _dk_key)
        else:
            _data = fetch_data(*data_server(), args='/get_departures?country=' + _stn["country"] + '&operator=' + _stn["operator"] + "&station=" + str(_stn["siteid"]))
            if _data:
                _bg_tick()
                data = _loads_stepwise(_data) if _smooth["fn"] else json.loads(_data)
                _bg_tick()
            else:
                data = _held_departures(num)
                if data is None:
                    varinit.active_message = True
                    return _status(_D().get("no_connection", "No connection"))
                _held = True
      except Exception as e: 
        print(e)
        errno = type(e).__name__
        print("Avkodningsfel: ", errno)
        _debug = False
        try: _debug = bool(varinit.settings["debug"])
        except: pass
        data = None if _debug else _held_departures(num)
        if data is None:
            cls(topbottom)
            varinit.active_message = True
            if _debug: return [["1", str(errno) + " " + str(e),"","",""]]
            return _status(_D().get("data_error", "Data error"))
        _held = True
      except: 
        print("Avkodningsfel.")
        data = _held_departures(num)
        if data is None:
            cls(topbottom)
            varinit.active_message = True
            return _status(_D().get("data_error", "Data error"))
        _held = True
      if not _held:
        varinit.cached_departure_data[num] = data
        varinit.cached_departure_at[num] = time.monotonic()
        varinit.fetch_fails[num] = 0
    try:
        dataout = []
        print("■", varinit.settings["stations"][num]["mystation"], varinit.settings["stations"][num]["siteid"])
        # Every traffic type switched off gives an empty list: say what to do instead of "No departures".
        if not [t for t in varinit.traffic_dict if int(varinit.settings["stations"][num][t])]:
            return _prompt(_D().get("select_traffic", "Select traffic type"))
        for t_types in varinit.traffic_dict:
            if varinit.settings["stations"][num][t_types]: dataout.extend(traffic_parser(data, t_types, num))
        if not varinit.settings["clocktime"]: dataout = sort_by_minutes(dataout)[slice(varinit.settings["maxdest"])]
        else: dataout = sort_by_hours(dataout)[slice(varinit.settings["maxdest"])]
        print(*dataout, sep='\n')
    except Exception as e: 
        print(e)
        cls(topbottom)
        try:
            if not data["departures"] and "msg" in data: return _server_msg_row(data)
        except: pass
        # (the scroll view moves "***" instead of "No data available...")
        if get_skin() == "scroll" and varinit.display.width > 64: return [["1", "***", "", "", ""]]
        return _status(dicts.language[varinit.settings["language"]]["settings"]["no_data"])
    return dataout

def merge_departures(nums):
    # Fetch each configured stop's departures and merge them into one list,
    # sorted by departure time ("Merged list": always on the XS, a choice on the wider boards).
    combined = []
    fallback_msg = None
    for num in nums:
        stn = varinit.settings["stations"].get(num)
        if not stn: continue
        if stn["siteid"] in ("00", "0", "000", "") or not stn["operator"]: continue
        rows = get_departure(num=num, _single=True)
        if rows and rows[0][0] == "1":
            fallback_msg = rows
            continue
        combined.extend(rows)
    if not combined:
        if fallback_msg: return fallback_msg
        return _status(_D()["no_more_departures"])
    if not varinit.settings["clocktime"]: combined = sort_by_minutes(combined)
    else: combined = sort_by_hours(combined)
    return combined[slice(varinit.settings["maxdest"])]

def abbreviate_dest(text, max_px):
    # Only shorten when the destination would otherwise be truncated; leaves short names untouched.
    if strlen(text) <= max_px: return text
    for pair in varinit.settings.get("dest_abbrev", []):
        if not isinstance(pair, list) or len(pair) != 2: continue
        long, short = pair
        if long and long in text:
            text = text.replace(long, short)
            if strlen(text) <= max_px: return text
    return text

# Scroll view: the line ID, the destination and the minutes each get their own palette colour.
# A private-use character switches the colour for the glyphs after it; it takes no space.
# Palette: 1 orange (the text tone), 2 gray, 8 white, 9 amber.
_SEG_CODE = {"white": 8, "gray": 2, "orange": 1, "amber": 9}
# Colour markers inside a text: U+E101.. (U+E000.. are the vehicle icons, dicts.LIST_ICONS).
_SEG_CHARS = {chr(0xE100 + _i): _i for _i in (1, 2, 8, 9)}

def _seg_char(idx):
    return chr(0xE100 + idx)

def _msg_colour():
    # The traffic messages of the scroll view take the "Message color" setting, as in the list.
    return _seg_char(_SEG_CODE.get(varinit.settings.get("msgs_color", "white"), 8))

def _top_colour():
    # The static station name at the top of the scroll view takes the destination colour too,
    # the same as the scrolling destination names (orange when the setting is not set).
    return _seg_char(_SEG_CODE.get(varinit.settings.get("dest_color"), 1))

def _seg_colour(setting, old_key, old_default):
    # The same choice as the list view: the colour setting, or the old on/off switch when it is not set.
    _v = varinit.settings.get(setting)
    if _v in _SEG_CODE: return _SEG_CODE[_v]
    return 2 if int(varinit.settings.get(old_key, old_default)) else 1

_top_defer = None     # a list while the scroll view prepares a row: the top row's texts go there (_compose)

def reformat_data(trainlist, colored=False):
    def top_screen_filter(tlist):
        try: tlist[1] = tlist[1][:line_len()]
        except: pass
        if not varinit.settings["clocktime"]: tlist[3] += varinit.settings["mins"]
        if len(tlist) > 7 and tlist[7]: tlist[3] = tlist[7] + tlist[3]      # timetable-only dot before the time
        spacing = BLANK * 9
        if varinit.if_long == 128:
            spacing = BLANK * 3
            if tlist[2] in station_names_dict:
                tlist[2] = station_names_dict[tlist[2]]
            else: 
                _w = strlen(tlist[2])         # (measured again only when a replacement changed it)
                for items in dicts.replace_list_destinations:
                    if _w > 75:
                        _bg_tick()
                        _r = tlist[2].replace(items[0], items[1])
                        if _r != tlist[2]: tlist[2] = _r; _w = strlen(_r)

        # Keep the top row non-scrolling text from colliding with minutes-left text.
        # Measure widths with the top-row (large) font so fitting is stable.
        def _strlen_top(s):
            f = fonts[0]
            total = 0
            for c in s:
                if c in f:
                    total += f[c][0]
                else:
                    total += f["_"][0]
            return total

        max_left_w = max(0, varinit.if_long - _strlen_top(tlist[3]))

        # First consume extra gap before touching destination text.
        while len(spacing) > 1 and _strlen_top(tlist[1] + spacing + tlist[2]) > max_left_w:
            spacing = spacing[:-1]
            _bg_tick()

        max_dest_w = max_left_w - _strlen_top(tlist[1] + spacing)
        if max_dest_w < 0:
            max_dest_w = 0

        if _strlen_top(tlist[2]) > max_dest_w:
            if max_dest_w <= 0:
                tlist[2] = ""
            else:
                trimmed = tlist[2]
                while trimmed and _strlen_top(trimmed + ".") > max_dest_w:
                    trimmed = trimmed[:-1]
                    _bg_tick()
                tlist[2] = trimmed + ("." if trimmed and trimmed != tlist[2] else "")

        offs = varinit.if_long - (strlen(tlist[3]) + strlen(tlist[1] + spacing + tlist[2]))
        if int(trainlist[0][0]): return trainlist

        offs = max(0, varinit.if_long - strlen(tlist[3]))
        # The first departure on the top row takes the line, destination and minutes colours, as the scrolling row does.
        _mc = _seg_char(2 if varinit.rotated else _seg_colour("mins_color", "listcolor_time", 0))
        _lc = _seg_char(_seg_colour("line_color", "listcolor", 1))
        _dc = _seg_char(_SEG_CODE.get(varinit.settings.get("dest_color"), 1))
        if _top_defer is not None:
            _top_defer.append(offs*BLANK + _mc + tlist[3]); _top_defer.append(_lc + tlist[1] + spacing + _dc + tlist[2])
        else:
            renderstring(offs*BLANK + _mc + tlist[3], 1)
            renderstring(_lc + tlist[1] + spacing + _dc + tlist[2], 1)

        return trainlist[1:]
    spacing = "" if varinit.if_long == 128 else BLANK * 2
    long_buffer = BLANK * 120 if varinit.if_long > 128 else ""
    if not len(trainlist):
        if _top_defer is not None:
            _top_defer.append(None)       # (an empty top row; the scroll view clears the bottom row itself)
            return varinit.text[6]
        cls(top)
        cls(bottom)
        return varinit.text[6]
    if trainlist[0][0] == "1":
        if not trainlist[0][2]: return trainlist[0][1]      # status text: nothing after it
        return trainlist[0][1] + "  " + trainlist[0][2] + "  " + trainlist[0][3]
    elif int(varinit.settings["listmode"]): return trainlist
    else:
        # colored (scroll view): line ID, destination and minutes in their own colours, as in the list
        _lc, _dc, _mc = ("", "", "")
        if colored:
            _lc = _seg_char(_seg_colour("line_color", "listcolor", 1))
            _dc = _seg_char(_SEG_CODE.get(varinit.settings.get("dest_color"), 1))
            _mc = _seg_char(2 if varinit.rotated else _seg_colour("mins_color", "listcolor_time", 0))
        _parts = []
        for a in top_screen_filter(trainlist[0]):
            _bg_tick()
            _parts.append("  ".join([_lc + a[1][:line_len()] + (spacing * 2), _dc + a[2] + (6 * spacing), _mc + (a[7] if len(a) > 7 else "") + a[3] + (varinit.settings["mins"] if not varinit.settings["clocktime"] else "") + (spacing * 10)]))
        return long_buffer + "         ".join(_parts)

def renderstring(_string, *args, **kwargs):
    # Draws the text at once and returns its width in pixels.
    res = [0]
    for _ in _render_iter(res, _string, *args, **kwargs): pass
    return res[0]

# ── Glyphs ────────────────────────────────────────────────────────────────────────────────
# Setting a bitmap's pixels one by one from Python takes about 2 ms per column on the board
# (1.2 s for a row of departures). Each glyph is therefore drawn once, in the colours it is
# used in, into a small bitmap of its own, and copied from there (bitmaptools.blit, about
# 0.2 ms). Only into the display's own bitmaps, which take every colour of the palette.
_GLYPHS = {}
GLYPHS_MAX = 600

def _fast_target(bmp):
    if bitmaptools is None: return False
    for b in (top, bottom, topbottom, varinit.top2, varinit.bottom2, getattr(varinit, "overlay_bmp", None)):
        if b is bmp: return True
    for b in _scroll_name["bmp"].values():
        if b is bmp: return True
    for b in _sf["spare"].values():
        if b is bmp: return True
    return False

def _glyph(font, character, _map, inv):
    # The glyph as renderstring() draws it, pixel for pixel (None for a glyph without columns,
    # False when it has to be drawn pixel by pixel).
    long1 = varinit.settings["long"] == 1
    fno = -1
    for i in range(len(fonts)):
        if fonts[i] is font: fno = i
    if fno < 0: return False                 # not one of the app's fonts: drawn pixel by pixel
    key = (fno, character, _map, inv, long1)
    if key in _GLYPHS: return _GLYPHS[key]
    if len(_GLYPHS) >= GLYPHS_MAX: _GLYPHS.clear()
    fg = font[character]
    gw, fh = fg[0], font["fontheight"]
    g = None
    if gw > 0:
        g = displayio.Bitmap(gw, fh, 10)
        color = 0
        for width in range(gw):
            for height in range(fh):
                if isinstance(fg[1], int):
                    try: color = (fg[height+1] >> (gw - width)) & 1
                    except: pass
                    if inv: color = 1 - color
                    if _map: color = _map[1] if int(color) else _map[0]
                    c = color
                else:
                    c = int(fg[height+1][width])
                    if long1 and c == 5: c = 1
                try: g[width, height] = c
                except: pass
    _GLYPHS[key] = g
    return g

def _glyph_blit(bmp, g, x, y, clip_x):
    x1, x2 = 0, g.width
    if clip_x is not None and clip_x - x < x2: x2 = clip_x - x
    if x + x2 > bmp.width: x2 = bmp.width - x
    if x < 0: x1 = -x
    if x2 <= x1 or y >= bmp.height: return
    bitmaptools.blit(bmp, g, x + x1, y, x1=x1, y1=0, x2=x2, y2=g.height)

def _render_iter(res, _string, screen_partition = 0, min = 0, slow = 0, invertcolor = 0, shading=False, smallfont=False, sys_msg=False, shade=False, large=False, _cls=False, _refresh=False, ontop=False, block=False, logo=False, mini=False, start_x=0, clip_x=None, target_bmp=None, target_offs=None):
    # renderstring(), one character per step: yields after each character, so the scroll view
    # can draw its next text a little at a time between two frames. res[0]: the width in pixels.
    if varinit.settings["long"] == -1: 
        mini = True
    # Rotated or 64 pixels wide: the mini font, except for the rows of a list drawn in the Small
    # font on a rotated screen (list_mode sets varinit.list_small_rot while it draws them).
    _keep = varinit.rotated and getattr(varinit, "list_small_rot", False)
    if varinit.rotated and not _keep:
        mini = True
    if varinit.display.width <= 64 and not _keep:
        mini = True
    
    if sys_msg: font_before = varinit.currentfont
    cls(_cls) if _cls else None
    #print("LEN: ", len(_string), _string, type(_string))
    if dicts.language[varinit.settings["language"]]["display"]["no_more_departures"] in _string: varinit.shared["nightcount"] += 1 
    elif str(_string).strip() in _fault_texts(): pass   # a fetch fault says nothing about departures: leave the night count alone
    else:
        if varinit.shared["nightcount"] > 1: varinit.on_off_counter = 1
        varinit.shared["nightcount"] = 0
    nightcheck()
    _color = False
    offs = 2
    pixwidth = start_x
    
    if not ontop and not varinit.settings["listmode"] and sys_msg:
        varinit.currentfont = 1
        varinit.tg3.y = 0
        
    if ontop: 
        screen_partition = 1
        if varinit.settings["listmode"]: offs = 0
    elif smallfont: varinit.currentfont = 1
    elif large: varinit.currentfont = 0
    
    
    if varinit.currentfont or screen_partition > 2: screen_location = [topbottom, topbottom, topbottom, topbottom]
    elif varinit.scroll_target: screen_location = [varinit.scroll_target[1], varinit.scroll_target[0], varinit.scroll_target[0], varinit.scroll_target[1]]
    else: screen_location = [bottom, top, top, bottom]
    
    if screen_partition > 2: 
        _row_step = 6 if mini else (13 if varinit.currentfont == 0 else 8)
        offs = int(str(screen_partition)[1:]) * _row_step
        screen_partition = 0
    
    
    if sys_msg == "red": _color = (0,4)
    elif sys_msg == "blue": _color = (0,3)
    elif sys_msg == "green": _color = (0,7)
    elif sys_msg == "white": _color = (0,2)
    elif sys_msg == "brightwhite": _color = (0,8)
    elif sys_msg == "yellow": _color = (0,1)
    elif sys_msg == "amber": _color = (0,9)
    
    font = fonts[varinit.currentfont]
    if smallfont == True: font = fonts[1]
    shade = False
    shading_width = 15
    _write_bmp = target_bmp if target_bmp is not None else screen_location[screen_partition]
    _write_offs = target_offs if target_offs is not None else offs
    _fast = not slow and _fast_target(_write_bmp)
    
    if not sys_msg and int(varinit.settings["listcolor"]): shade = True
    if not sys_msg and wifi.radio.connected == False: 
        shade = True
        shading_width = 8
    
    
    _seg_pal = None
    for character in _string:
        if character in _SEG_CHARS:
            _seg_pal = _SEG_CHARS[character]
            continue
        if mini:
            character = character.lower()
            varinit.currentfont = 2
            font = fonts[varinit.currentfont]

        # LOGO_CHAR is only defined in fonts updated to carry the logo glyph;
        # older font files (or a font not yet updated) still hold it under
        # "%", so fall back per-character against whichever font renders it.
        if character == LOGO_CHAR and LOGO_CHAR not in font: character = "%"
        if not character in font: character = "_"
        _map = _color if _seg_pal is None else (0, _seg_pal)
        _g = _glyph(font, character, _map, invertcolor == 2) if _fast else False
        if _g is not False:
            if _g is not None: _glyph_blit(_write_bmp, _g, pixwidth, _write_offs, clip_x)
        else:
          for width in range(font[character][0]):
              for height in range(font["fontheight"]):
                  invertedwidth = font[character][0] - width
                  if isinstance(font[character][1],int):
                      try: color = (font[character][height+1] >> invertedwidth) & 1
                      except: color = color
                    
                      #if logo and color == 1: color = 5
                      #if invertcolor and int(varinit.settings["listmode"]) and pixwidth > 98: color = 1 - color
                      if invertcolor == 2: color = 1 - color
                      if _map:
                          if not int(color): color = _map[0]
                          else: color = _map[1]
                      if clip_x is None or width + pixwidth < clip_x:
                          try: _write_bmp[width+pixwidth,(height)+_write_offs] = color
                          except: pass
                  else: 
                      __color = int(font[character][height+1][width])
                      if varinit.settings["long"] == 1:
                          if __color == 5: __color = 1
                    
                      if clip_x is None or width + pixwidth < clip_x:
                          try: _write_bmp[width+pixwidth,(height)+_write_offs] = __color
                          except: pass
              if slow: varinit.display.refresh(minimum_frames_per_second=0)
        if isinstance(font[character][1],int):
            pixwidth += font[character][0]
        else: pixwidth += len(font[character][1])
        yield
    if _refresh: refresh()
    if sys_msg: varinit.currentfont = font_before
    res[0] = pixwidth

# ── Station name in the scroll view ("Periodically show station name") ────────────────────
# The name covers the top row of the station (row 1 and, on a 2X with two stations, row 3) for
# SCROLL_NAME_SECS, centred, while the departures below keep moving. It is drawn once into a
# layer of its own just above that row, so showing it and taking it away again costs nothing.
SCROLL_NAME_SECS = 3
_scroll_name = {"until": 0, "tg": {}, "bmp": {}, "text": {}}

def _name_layer(num):
    tg = _scroll_name["tg"].get(num)
    if tg is None:
        if num == "1": _g = varinit.group[0]                  # the group of row 1
        else: _g = getattr(varinit, "scroll2_group", None)    # the group of rows 3 and 4
        if _g is None: return None
        bmp = displayio.Bitmap(min(top.width, varinit.if_long), 16, 10)   # (the row's bitmap is wider than the screen)
        tg = displayio.TileGrid(bmp, pixel_shader=palette, x=0, y=0 if num == "1" else 32)
        tg.hidden = True
        _g.append(tg)
        _scroll_name["tg"][num] = tg; _scroll_name["bmp"][num] = bmp
    return tg

def _scroll_name_iter(num):
    # Draws the station's name into its layer, if it is not there yet (a generator: one character
    # per step). Returns at once when there is nothing to draw.
    if "demo" in os.listdir(): name = "%-Skylt.se" if num == "1" else ""
    else: name = str(varinit.settings["stations"][num]["mystation"]).strip()
    tg = _name_layer(num)
    if tg is None or not name: return
    key = _top_colour() + name
    if _scroll_name["text"].get(num) == key: return
    bmp = _scroll_name["bmp"][num]
    font = fonts[0]
    w = bmp.width
    while name and _text_width(name, font) > w - 4: name = name[:-1]
    bmp.fill(0)
    _scroll_name["text"][num] = None
    for _ in _render_iter([0], _top_colour() + name, 1, 0, large=True, target_bmp=bmp,
                          start_x=max(0, (w - _text_width(name, font)) // 2)): yield
    _scroll_name["text"][num] = key

def _scroll_name_draw(num):
    if "n" + num in _sf["jobs"]:
        while "n" + num in _sf["jobs"]: _job_step("n" + num)
    else:
        for _ in _scroll_name_iter(num): pass
    tg = _scroll_name["tg"].get(num)
    if tg is not None and _scroll_name["text"].get(num): tg.hidden = False

def scroll_name_show():
    varinit.scroll_name_due = False
    _scroll_name["until"] = time.monotonic() + SCROLL_NAME_SECS
    _scroll_name_draw("1")
    if scroll_two() and varinit.scroll2_on: _scroll_name_draw("2")

def scroll_name_hide():
    _scroll_name["until"] = 0
    for tg in _scroll_name["tg"].values(): tg.hidden = True

def _scroll_name_tick():
    if time.monotonic() >= _scroll_name["until"]: scroll_name_hide()

def scroll_two():
    # Two stations in the scroll view: 2X only (128x64, not rotated), with "Multiple stations" on
    # and "Merged list" off. Rows 1-2 are station 1, rows 3-4 station 2; traffic messages take the last row.
    return bool(side_by_side() and varinit.display.width == 128
                and varinit.display.height == 64 and not varinit.rotated)

def _scroll2_layers():
    if varinit.tg2b is not None: return
    varinit.top2 = displayio.Bitmap(top.width, 16, 10)
    varinit.bottom2 = displayio.Bitmap(bottom.width, 16, 10)
    varinit.tg1b = displayio.TileGrid(varinit.top2, pixel_shader=palette, x=0, y=32)
    varinit.tg2b = displayio.TileGrid(varinit.bottom2, pixel_shader=palette, x=varinit.if_long, y=48)
    varinit.tg1b.hidden = True; varinit.tg2b.hidden = True
    _g = displayio.Group()
    _g.append(varinit.tg1b); _g.append(varinit.tg2b)
    varinit.scroll2_group = _g
    # above the (empty) list layer, below everything drawn on top
    _above = []
    while len(varinit.group) > 3: _above.insert(0, varinit.group.pop())
    varinit.group.append(_g)
    for _layer in _above: varinit.group.append(_layer)

def scroll_second(message=None):
    # A traffic message for the last row (2X with two stations). It follows the departures
    # that are moving there now.
    if message is not None: _sf["msg4"] = str(message)

# ── Scroll view: a steady frame clock ─────────────────────────────────────────────────────
# Every SCROLL_FRAME seconds (twice that at "Low" scroll speed) the moving rows go one pixel to
# the left and the screen is refreshed once. Everything else is done in the time between two
# frames, never instead of one:
# - The next text of a row is fetched SCROLL_PREP seconds before the row is empty, while the
#   rows keep moving (fetch_data and traffic_parser call _scroll_idle while they work).
# - When the row is empty it starts over, and its new text is drawn into it a few characters
#   per frame, well ahead of the part that is coming onto the screen.
# - Station 2 (rows 3 and 4 of a 2X) is fetched at most every updatedelay seconds, as station 1.
# A row never changes its text in the middle of a pass.
SCROLL_FRAME = 0.04
SCROLL_PREP = 10
GC_EVERY = 20             # seconds: the memory's clean-up runs when row 1 starts over (every pass, as a rule)
_sf = {"next": None, "jobs": {}, "pending": {}, "prepped": {}, "busy": False, "gc_at": 0, "spare": {},
       "prep_due": None, "prep_left": 0, "hold": False, "intro_until": None, "refresh8": 22 * 8,
       "s2_at": None, "s2_data": None, "msg4": None, "show4": None}

# The frame clock counts in the board's milliseconds (a small number: reading it leaves nothing
# for the memory's clean-up, as time.monotonic_ns() does). It wraps after 2**29 ms.
try: from supervisor import ticks_ms as _ticks
except ImportError: _ticks = lambda: (time.monotonic_ns() // 1000000) & 0x1FFFFFFF
def _tdiff(a, b): return ((a - b + 0x10000000) & 0x1FFFFFFF) - 0x10000000
def _tadd(a, ms): return (a + ms) & 0x1FFFFFFF

MAX_SLACK_MS = 6          # "Max": time per frame beyond the refresh, for drawing the next texts
MAX_MIN_MS = 16

def _period_ms():
    # "Max" (3): a frame as short as the board's refresh allows (its time measured in _scroll_step).
    if _speed() == 3: return max(MAX_MIN_MS, (_sf["refresh8"] >> 3) + MAX_SLACK_MS)
    return int(SCROLL_FRAME * 1000) * scroll_factor()

def _speed():
    # The saved "Scroll speed": 0 Normal, 1 Slow, 3 Max. (2 was "Fast" in v1.011: now Max.)
    try: v = int(varinit.settings.get("scroll", 0))
    except: return 0
    return 3 if v == 2 else v

def _px_secs():
    # Seconds per pixel of movement in the scroll view.
    return _period_ms() / 1000

def _row_tg(r): return varinit.tg2 if r == "1" else varinit.tg2b
def _row_sum(r): return varinit.scrollsum if r == "1" else varinit.scrollsum2
def _set_sum(r, w):
    if r == "1": varinit.scrollsum = w
    else: varinit.scrollsum2 = w

def _layers_visibility():
    # Station 2 of the scroll view (2X) is only on screen while the scroll view itself is.
    if varinit.tg2b is not None:
        _h = not (varinit.scroll2_on and varinit.tg3.y == 32)
        if varinit.tg2b.hidden != _h: varinit.tg1b.hidden = _h; varinit.tg2b.hidden = _h
        if _h and "2" in _scroll_name["tg"]: _scroll_name["tg"]["2"].hidden = True
    if _scroll_name["until"] and varinit.tg3.y != 32: scroll_name_hide()

# Drawing in the background: "1" and "2" are the moving texts of rows 2 and 4 (drawn from the left
# while they come onto the screen), "1t" and "2t" the next top rows, in a spare bitmap each.
JOB_KEYS = ("1", "2", "1t", "2t", "n1", "n2")     # (n1, n2: the station names, see _scroll_name_iter)

def _job_start(r, text, bmp):
    bmp.fill(0)
    res = [0]
    _sf["jobs"][r] = (_render_iter(res, text, large=True, target_bmp=bmp), res)
    _set_sum(r, 100000)                  # its end is known once it is drawn
    until = _tadd(_ticks(), 3)
    while r in _sf["jobs"] and _tdiff(until, _ticks()) > 0: _job_step(r)

def _job_step(key):
    gen, res = _sf["jobs"][key]
    try:
        next(gen); next(gen)             # two characters
    except StopIteration:
        del _sf["jobs"][key]
        if res is not None: _set_sum(key, res[0])

def _jobs_work(until):
    # The drawings take turns, two characters each, until the given tick.
    jobs = _sf["jobs"]
    while jobs:
        for key in JOB_KEYS:
            if key in jobs:
                if _tdiff(until, _ticks()) <= 0: return
                gen, res = jobs[key]
                try:
                    next(gen); next(gen)
                except StopIteration:
                    del jobs[key]
                    if res is not None: _set_sum(key, res[0])

def _spare(r):
    b = _sf["spare"].get(r)
    if b is None:
        b = displayio.Bitmap(top.width, 16, 10)
        _sf["spare"][r] = b
    return b

def _top_bmp(r): return top if r == "1" else varinit.top2

def _ops_iter(ops, bmp):
    # The top row's texts, one after the other into bmp, as reformat_data() draws them.
    bmp.fill(0)
    for op in ops:
        if op is None: bmp.fill(0); continue
        for _ in _render_iter([0], op, 1, target_bmp=bmp): yield

def _compose(r, kind, data):
    # The moving text of the row's next pass. Its top row (when it changes) is drawn into a spare
    # bitmap in the background and copied into place when the row starts over.
    global _top_defer
    ops = None
    if kind in ("msg", "dev"):
        # (the departure above a message stays.) "dev": a traffic message, in the message colour
        text = reformat_data([["1", str(data), "***", "", ""]], colored=(r == "2" and kind == "msg"))
        if kind == "dev": text = _msg_colour() + text
    elif r == "2" and not data:
        text = varinit.text[6]; ops = []
    else:
        _top_defer = []
        try: text = reformat_data(data, colored=True)
        finally: ops = _top_defer; _top_defer = None
        if r == "1" and not ops: ops = None            # a status text: row 1 stays as it is
    if ops is not None: _sf["jobs"][r + "t"] = (_ops_iter(ops, _spare(r)), None)
    return text, ops is not None

def _frame_due(now, period):
    # The tick of the frame to show now: the planned one, or now if the plan is far off.
    nxt = _sf["next"]
    if nxt is None or not -period <= _tdiff(now, nxt) <= 3 * period: return now
    return nxt

def scroll_timed():
    # 32 pixel boards (X, XL): nothing is fetched in the background. The line moves one pixel per
    # frame; when the constant wait (updatedelay) plus a random 0-10 s since the last update is up,
    # scroll_mode() blanks the scrolling line, fetches the new departures and starts the line over.
    period = _period_ms()
    nxt = _frame_due(_ticks(), period)
    rest = _tdiff(nxt, _ticks())
    if rest > 12: time.sleep((rest - 10) / 1000)
    while _tdiff(nxt, _ticks()) > 0: pass
    _sf["next"] = _tadd(nxt, period)
    _scroll_step()
    if varinit.tg2.x < -varinit.scrollsum: scroll_mode()
    elif time.monotonic() > varinit.shared["scroll_timer"] + varinit.updatedelay and varinit.shared["loop_counter"] >= 0: scroll_mode()

def scroll_frame():
    # One turn of the main loop in the scroll view (code.py): waits for the next frame, drawing
    # meanwhile, then moves the rows one pixel.
    if varinit.display.height <= 32: return scroll_timed()     # X and XL: see scroll_timed()
    period = _period_ms()
    nxt = _frame_due(_ticks(), period)
    if _sf["jobs"]:
        _jobs_work(_tadd(nxt, -3))
        # At "Max" there may be no time left before the frame: the texts still get a little, so
        # that they stay ahead of the part coming onto the screen.
        if _sf["jobs"] and _speed() == 3: _jobs_work(_tadd(_ticks(), 2))
    rest = _tdiff(nxt, _ticks())
    # time.sleep() on the board wakes up in steps of about 10 ms: the last of the wait is
    # counted out on the millisecond clock.
    if rest > 12: time.sleep((rest - 10) / 1000)
    while _tdiff(nxt, _ticks()) > 0: pass
    _sf["next"] = _tadd(nxt, period)
    _scroll_step()
    _scroll_rows(True)
    # The next text of a row, when due (see _row_logic): fetched here, at the top of the frame,
    # so that what runs during the fetch (_scroll_idle) does not go deep into the Python stack.
    r = _sf.get("prep_due")
    if r:
        _sf["prep_due"] = None
        _prep_guarded(r, _sf.get("prep_left", 0))

def _scroll_idle():
    # Called again and again while the board waits for the server or reads its answer: moves
    # the rows and goes on drawing their texts, nothing else. A row that runs empty meanwhile
    # starts over once the fetch is done. (Anything going wrong here must not break the fetch.)
    try:
        now = _ticks()
        period = _period_ms()
        nxt = _frame_due(now, period)
        rest = _tdiff(nxt, now)
        if rest > 0:
            if _sf["jobs"] and rest > 3: _jobs_work(_tadd(now, min(2, rest - 3)))
            return
        _sf["next"] = _tadd(nxt, period)
        _scroll_step()
    except Exception as e: print("Scroll, frame during a fetch:", e)

def _bg_tick():
    f = _smooth.get("fn")
    if f: f()

def _scroll_step():
    _px = 0 if _sf["hold"] else 1
    varinit.tg2.x -= _px
    if varinit.scroll2_on and varinit.tg2b is not None: varinit.tg2b.x -= _px
    if _scroll_name["until"]: _scroll_name_tick()
    _layers_visibility()
    t = _ticks()
    display.refresh(minimum_frames_per_second=0)
    # (an average of the refresh's time, times 8, for "Max")
    _sf["refresh8"] += _tdiff(_ticks(), t) - (_sf["refresh8"] >> 3)

def _scroll_rows(prep):
    lc = varinit.shared["loop_counter"]
    if lc <= 0:
        varinit.scroll2_on = bool(_sf.get("intro2"))       # (rows 3-4: station 2's start-up page)
        if _sf["busy"]: return
        _intro = intro_active()
        if _intro:
            # the stations' names stay until their time is up (or the line has moved through);
            # the first departures are fetched while they are still on the screen
            if _sf["intro_until"] is not None: _done = time.monotonic() >= _sf["intro_until"]
            else: _done = varinit.tg2.x < -varinit.scrollsum
            if not _done: return
        if lc == 0 and prep and (_intro or time.monotonic() > varinit.shared["scroll_timer"] + varinit.updatedelay
                                 or varinit.tg2.x < -varinit.scrollsum):
            # The first departures (after the start-up pages, or after a change of the settings):
            # fetched while the text on row 2 goes on, then row 2 starts over with them.
            varinit.shared["loop_counter"] = 1
            for k in ("1", "1t"): _sf["jobs"].pop(k, None)
            _sf["pending"].pop("1", None); _sf["prepped"]["1"] = True
            varinit.shared["scroll_timer"] = 0
            _prep_guarded("1", 0)
            if _intro: intro_end()
            _row_end("1")
        elif varinit.tg2.x < -varinit.scrollsum and not (_sf.get("intro2") and varinit.tg2b.x >= -varinit.scrollsum2):
            scroll_mode()                                           # the next start-up page
        return
    _row_logic("1", prep)
    if not scroll_two():
        varinit.scroll2_on = False
        return
    if varinit.scroll2_on: _row_logic("2", prep)
    elif prep and not _sf["busy"]:
        # Rows 3 and 4 start: station 2's departures are fetched while rows 1 and 2 go on.
        _scroll2_layers()
        _sf["s2_at"] = None; _sf["show4"] = None
        _sf["jobs"].pop("2", None); _sf["pending"].pop("2", None)
        _prep_guarded("2", 0)
        varinit.scroll2_on = True
        _row_end("2")

def _row_logic(r, prep):
    if r in _sf["jobs"]: return
    left = _row_tg(r).x + _row_sum(r)      # pixels until the row is empty
    if left < 0:
        _row_end(r)
        return
    if prep and not _sf["busy"] and not _sf["prepped"].get(r) and r not in _sf["pending"] \
            and not _sf.get("prep_due") and left * _px_secs() <= SCROLL_PREP:
        _sf["prepped"][r] = True
        _sf["prep_due"] = r; _sf["prep_left"] = left         # (scroll_frame fetches it)

def _prep_guarded(r, left):
    _sf["busy"] = True
    _smooth["fn"] = _scroll_idle; _smooth["idle"] = True; _smooth["poll"] = 0.003
    try:
        c = _prep(r, left)
        if c:
            text, has_top = _compose(r, c[0], c[1])
            _sf["pending"][r] = (c[0], text, has_top, c[2], c[3])
        if int(varinit.settings.get("show_my_station", 0)) and ("n" + r) not in _sf["jobs"]:
            _sf["jobs"]["n" + r] = (_scroll_name_iter(r), None)
    except Exception as e: print("Scroll, next text:", e)
    finally:
        _sf["busy"] = False
        _smooth["fn"] = None; _smooth["idle"] = False; _smooth["poll"] = 0.01

def _rows_copy(data):
    # (reformat_data() changes the rows it is given)
    try: return [list(x) for x in data]
    except Exception: return data

MSG_EVERY = 3        # scroll view: a traffic message every third pass (two passes of departures between)

def _prep(r, left):
    # What the row shows on its next pass: (kind, data, status text, after a message), or None
    # for the same text once more.
    now = time.monotonic()
    if r == "2":
        if _sf["msg4"] is not None:
            m = _sf["msg4"]; _sf["msg4"] = None
            return ("dev", m, False, False)
        if _sf["s2_at"] is None or now - _sf["s2_at"] >= varinit.updatedelay:
            # get_departure() marks a status text (instead of departures) in active_message
            before = varinit.active_message; varinit.active_message = False
            try: data = get_departure(num="2")
            finally: status = varinit.active_message; varinit.active_message = before
            _sf["s2_at"] = None if status else time.monotonic()
            _sf["s2_data"] = _rows_copy(data)
        elif _sf["show4"] in ("msg", "dev"): data, status = _rows_copy(_sf["s2_data"]), False
        else: return None                               # the same departures once more
        return ("dep", data, status, False)
    after_msg = varinit.active_message
    # Traffic messages: every MSG_EVERY-th pass of row 1 (counted here: one call per pass).
    _sf["passes"] = _sf.get("passes", 0) + 1
    _dev = not after_msg and _sf["passes"] >= MSG_EVERY and int(varinit.settings["show_msgs"]) \
        and varinit.shared["nightcount"] < 2 and varinit.settings["stations"]["1"]["operator"] in ["sl","vt"]
    # New departures when the loaded ones are due for an update before the middle of the next
    # pass (a row does not change in the middle of a pass, so waiting would mean a whole pass more).
    _pass = (varinit.if_long + varinit.scrollsum) * _px_secs()
    if not _dev and not after_msg and now + (left * _px_secs()) + _pass / 2 <= varinit.shared["scroll_timer"] + varinit.updatedelay:
        return None                                     # not due: the same departures once more
    if not after_msg:
        if now > varinit.ad_timer + varinit.ad_delay * 60 and varinit.shared["nightcount"] < 2:
            # an ad goes where the traffic messages go, in their colour
            try:
                ad = ad_message()
                if ad:
                    if scroll_two(): _sf["msg4"] = str(ad)
                    else: return ("dev", ad, False, False)
            except Exception as e: print("Scroll, ad:", e)
        elif _dev:
            _sf["passes"] = 0
            if scroll_two():
                # two stations: the message goes on the last row, station 1 keeps its departures
                try: _sf["msg4"] = str(get_deviations())
                except Exception as e: print("Scroll, message:", e)
                varinit.deviations_timer = now
            else:
                try: m = get_deviations()
                except: m = " "
                varinit.deviations_timer = now
                return ("dev", m, False, False)
    before = varinit.active_message; varinit.active_message = False
    try: data = get_departure(num="1")
    finally: status = varinit.active_message; varinit.active_message = before
    return ("dep", data, status, after_msg)

def _row_end(r):
    # The row is empty: it starts over at the right edge, with its new text if there is one.
    _row_tg(r).x = varinit.if_long
    _sf["prepped"][r] = False
    c = _sf["pending"].pop(r, None)
    if r == "1":
        nightcheck()
        varinit.tg1.y, varinit.tg2.y, varinit.tg3.y = 0, 16, 32
        cls(topbottom)
    if c is None: return
    kind, text, has_top, status, after_msg = c
    if has_top:
        while r + "t" in _sf["jobs"]: _job_step(r + "t")          # (drawn long before, as a rule)
        _copy_window(_top_bmp(r), _spare(r), 0, 0, 0, top.width)
    if r == "2":
        _sf["show4"] = kind
        _job_start("2", text, varinit.bottom2)
        return
    if after_msg or varinit.active_message:
        varinit.active_message = False
        varinit.deviations_timer = time.monotonic()
    varinit.active_message = True if kind in ("msg", "dev") else status
    _job_start("1", text, bottom)
    varinit.shared["scroll_timer"] = time.monotonic() + random.randint(0, 10)
    if varinit.scroll_name_due: scroll_name_show()
    # The memory's clean-up stops everything for about 0.2 s. On its own it comes about once a pass
    # (each fetch leaves a lot behind), at any moment; this way it comes while row 2 has just
    # started over and is still empty (with two stations, only row 4 stands still).
    if time.monotonic() - _sf["gc_at"] >= GC_EVERY:
        _sf["gc_at"] = time.monotonic()
        gc.collect()

def _intro_stations():
    # The stations the scroll view shows (station 1, and those set of 2 and 3 when they are shown).
    if merged_list(): nums = merge_stations()
    elif scroll_two(): nums = ("1", "2")
    else: nums = ("1",)
    out = []
    for n in nums:
        st = varinit.settings["stations"].get(n)
        if not st: continue
        if n != "1" and (str(st.get("siteid", "")) in ("", "0", "00", "000") or not str(st.get("mystation", "")).strip()): continue
        out.append(n)
    return out

INTRO_SECS = 3
INTRO_DOT = "  *  "         # (the large font's star, in the text colour, between names on one line)

def _intro_fit(text, w):
    _f = fonts[0]
    while text and _text_width(text, _f) > w: text = text[:-1]
    return text

def _intro_line(bmp, text, tg, y):
    # One station name, centred, standing still.
    _w = varinit.display.width
    text = _intro_fit(text, _w - 2)
    x = max(0, (_w - _text_width(text, fonts[0])) // 2)
    renderstring(_top_colour() + text, 1, 0, large=True, _cls=bmp, target_bmp=bmp, start_x=x)
    tg.x = 0; tg.y = y

def intro_names():
    # Start-up of the scroll view: the chosen stations' names, centred, for INTRO_SECS seconds.
    # Several stations: one per line (a 2X has room for three, an X or XL for two). Three on an
    # X or XL: on one line in the middle, with dots between, moving once through when they don't fit.
    names = [str(varinit.settings["stations"][n]["mystation"]).strip() for n in _intro_stations()]
    names = [n for n in names if n] or [""]
    _h = varinit.display.height; _w = varinit.display.width
    cls(top); cls(bottom)
    varinit.scrollsum = 0
    _sf["hold"] = True; _sf["intro_until"] = time.monotonic() + INTRO_SECS
    if _h >= 64:
        names = names[:3]
        y0 = (_h - 16 * len(names)) // 2
        rows = [(top, varinit.tg1)]
        if len(names) > 1:
            # (the 2nd and 3rd names go on the layers of rows 3 and 4: the lower half of the
            # screen's own layer lies above row 2's)
            _scroll2_layers()
            for k in ("2", "2t"): _sf["jobs"].pop(k, None)
            _sf["pending"].pop("2", None); _sf["prepped"]["2"] = False
            cls(varinit.top2); cls(varinit.bottom2)
            rows += [(varinit.top2, varinit.tg1b), (varinit.bottom2, varinit.tg2b)]
            _sf["intro2"] = True; varinit.scroll2_on = True
        for i, n in enumerate(names): _intro_line(rows[i][0], n, rows[i][1], y0 + 16 * i)
    elif len(names) == 2:
        _intro_line(top, names[0], varinit.tg1, 0)
        _intro_line(bottom, names[1], varinit.tg2, 16)
    else:
        line = INTRO_DOT.join(names)
        if _text_width(line, fonts[0]) <= _w - 2: _intro_line(top, line, varinit.tg1, 8)
        else:
            # too long to stand still: moves through once, on the middle of the screen
            _sf["hold"] = False; _sf["intro_until"] = None; _sf["intro_pass"] = True
            varinit.tg2.y = 8
            varinit.scrollsum = renderstring(_top_colour() + line, large=True, _cls=bottom)
            varinit.tg2.x = varinit.if_long

def intro_active():
    return _sf.get("intro_until") is not None or bool(_sf.get("intro_pass"))

def intro_end():
    # Back to the scroll view's own layout (before its first departures come in).
    _sf["hold"] = False; _sf["intro_until"] = None; _sf["intro_pass"] = False
    varinit.tg1.x = 0; varinit.tg1.y = 0; varinit.tg2.y = 16
    if varinit.tg1b is not None: varinit.tg1b.y = 32; varinit.tg2b.y = 48; varinit.tg2b.x = varinit.if_long
    if _sf.get("intro2"):
        _sf["intro2"] = False; varinit.scroll2_on = False
        cls(varinit.top2); cls(varinit.bottom2)

def scroll_mode():
    # The start-up pages, and the first departures after a change of the settings (at once). In
    # between, rows 1 and 2 start over through the frame clock (_row_end).
    for k in ("1", "1t"): _sf["jobs"].pop(k, None)
    _sf["pending"].pop("1", None); _sf["prepped"]["1"] = False
    _full_speed()
    if varinit.if_long > 128: version_delay(slowdown=2)
    nightcheck()
    varinit.tg1.y, varinit.tg2.y, varinit.tg3.y = 0, 16, 32
    cls(topbottom)
    if intro_active(): intro_end()
    lc = varinit.shared["loop_counter"]
    _intro = False
    if lc == -7: reset()
    elif lc == -5:
        varinit.font = varinit.fonts[0]
        wifiattempt()
        #check_version()
        varinit.first_start = False
        if varinit.settings["long"] == -1:
            varinit.settings["listmode"] = 1
        # (the WiFi name and the IP address are on the board's home page; not shown here)
        if "textfil.txt" in os.listdir(): varinit.scrollsum = -varinit.if_long - 1   # (on to the text at once)
        else: _intro = True
    elif lc == -4 and "textfil.txt" in os.listdir():
        try:
            varinit.scrollsum = renderstring(varinit.textfil.pop(0), _cls=bottom)
        except: 
            renderstring("Loading text...", 1, 0, large=True, _cls=top)
            varinit.scrollsum = renderstring("***", _cls=bottom)
            with open("textfil.txt") as f:
                varinit.textfil = f.read().splitlines()
            print(varinit.textfil)
            renderstring("", 1, 0, large=True, _cls=top)
        varinit.shared["loop_counter"] = -5
        print("TEXT")
    elif lc in (-4, -3): _intro = True
    if _intro:
        intro_names()
        varinit.shared["loop_counter"] = -1          # (-> 0: the first departures come next)
    if not intro_active(): varinit.tg2.x = varinit.if_long
    varinit.shared["loop_counter"]+=1
    if varinit.shared["loop_counter"] > 0:
        if varinit.active_message == True:
            reset_scroll()
            varinit.active_message = False
        elif time.monotonic() > varinit.shared["scroll_timer"] + updatedelay:
            cls(bottom, _refresh=True)
            if time.monotonic() > varinit.ad_timer + varinit.ad_delay * 60 and varinit.shared["nightcount"] < 2:
                try: 
                    ad = ad_message() 
                    if ad and scroll_two():
                        scroll_second(message=ad)
                        varinit.scrollsum = renderstring(reformat_data(get_departure(), colored=True), large=True)
                    elif ad:
                        varinit.scrollsum = renderstring(_msg_colour() + reformat_data([["1", ad,"***","",""]]), large=True, _cls=bottom)
                        varinit.active_message = True
                    else: varinit.scrollsum = renderstring(reformat_data(get_departure(), colored=True), large=True)
                except: varinit.scrollsum = renderstring(reformat_data(get_departure(), colored=True), large=True)
            
            elif time.monotonic() > varinit.deviations_timer + (varinit.deviations_delay * 60) \
                and int(varinit.settings["show_msgs"]) and varinit.shared["nightcount"] < 2 \
                and varinit.settings["stations"]["1"]["operator"] in ["sl","vt"] and scroll_two():
                # two stations: the message goes on the last row, station 1 keeps its departures
                try: scroll_second(message=get_deviations())
                except Exception as e: print("Scroll, message:", e)
                varinit.deviations_timer = time.monotonic()
                varinit.scrollsum = renderstring(reformat_data(get_departure(), colored=True), large=True)
            elif time.monotonic() > varinit.deviations_timer + (varinit.deviations_delay * 60) \
                and int(varinit.settings["show_msgs"]) and varinit.shared["nightcount"] < 2 \
                and varinit.settings["stations"]["1"]["operator"] in ["sl","vt"]:
                try: varinit.scrollsum = renderstring(_msg_colour() + reformat_data([["1", get_deviations(),"***","",""]]), large=True, _cls=bottom)
                except: varinit.scrollsum = renderstring(reformat_data([["1", " ","***","",""]]), large=True, _cls=bottom)
                varinit.deviations_timer = time.monotonic()
                varinit.active_message = True
            else: varinit.scrollsum = renderstring(reformat_data(get_departure(), colored=True), large=True)
            rnd = random.randint(0, 10)
            varinit.shared["scroll_timer"] = time.monotonic() + rnd
            print("RND: ", rnd)
            if varinit.scroll_name_due: scroll_name_show()

CLOCK_ROW_MARK = "__clock__"
MSG_ROW_MARK = "__msg__"

def clock_parts():
    # (left text, right text) of the clock row.
    t = time.localtime(varinit.currenttime)
    def _z(n):
        s = str(n)
        return "0" + s if len(s) == 1 else s
    # The time only: the "show date" option was removed, a saved value is ignored.
    return _z(t[3]) + ":" + _z(t[4]), ""

def apply_clock_row(trainlist, is_clock_station=True):
    # Reserves the same row position (top or bottom) in every station's list,
    # so the clock can use the full display width in half mode without a
    # neighboring station ever having a real departure sharing that row.
    # The clock is always the top row. The last row goes to the traffic messages when there
    # are any (ticker_rows), so the departures get what is left in between.
    _tick = ticker_rows(trainlist)
    _clock = int(varinit.settings.get("show_clock_row", 0))
    if not _clock and not _tick: return trainlist
    # wrap a message string into a row so it still leaves room for the clock row
    if isinstance(trainlist, str):
        trainlist = [["", "", trainlist.strip()[:120], "", MSG_ROW_MARK]]
    if not isinstance(trainlist, list) or not trainlist: return trainlist
    if not isinstance(trainlist[0], list): return trainlist
    n = max(1, int(varinit.settings.get("maxdest", 1)))
    # The clock and the messages each take one row; the departures get the rows that are left,
    # but never fewer than one.
    n = max(1, min(n, _list_rows()[0] - (1 if _tick else 0) - (1 if _clock else 0)))
    if not _clock: return trainlist[:n]
    kept = trainlist[:n]
    _left, _right = clock_parts() if is_clock_station else ("", "")
    kept.insert(0, ["0", "", _left, _right, CLOCK_ROW_MARK])
    return kept

def _mask_overlay(x0, x1, y0, y1):
    # Makes the empty pixels of an overlay area solid black (see disp_init).
    _bmp = varinit.overlay_bmp
    x0 = max(0, x0); x1 = min(x1, _bmp.width); y1 = min(y1, _bmp.height)
    for _yy in range(y0, y1):
        for _xx in range(x0, x1):
            if not _bmp[_xx, _yy]: _bmp[_xx, _yy] = 10

def _recent(num, secs=90):
    # Use the departures fetched for this station a moment ago (by the scroll view, say)
    # instead of waiting for the server: get_departure() takes them once.
    try:
        if num in varinit.cached_departure_data and time.monotonic() - varinit.cached_departure_at.get(num, -1e9) < secs:
            varinit.use_cached_data = True
            return True
    except Exception: pass
    return False

def list_mode(mini=False, half=False):
    # The rows of a rotated list may use the Small font (see renderstring); nothing else may.
    try: return _list_mode(mini, half)
    finally: varinit.list_small_rot = False

def _list_mode(mini=False, half=False):
    mini = varinit.settings["mini"]

    #### debug
    #mini = True
    if varinit.rotated:
        # Rotated: one column; the chosen list font (Large is too wide: Small), and the mini font
        # when the screen is narrower than 64 pixels.
        half = False
        if varinit.display.width < 64: mini = True
    elif varinit.display.width <= 64:
        mini = True
        half = False
    elif side_by_side():
        half = True
        mini = True
    if varinit.settings["long"] == -1 and not varinit.rotated: 
        mini = True
        half = True
     


    if varinit.if_long > 128: version_delay(slowdown=1)
    large_list = not mini and not half and not varinit.rotated and int(varinit.settings.get("large_list", 0))
    # "Show line ID" (with a line ID length above 0) shows it in every list mode, rotated too.
    _show_line = line_len() > 0
    xs_line_id = varinit.display.width <= 64 and _show_line
    multi_station_line_id = half and varinit.display.width > 64 and _show_line
    # Vehicle icons: in the list in every font (the XS and stations side by side too), not
    # rotated too; they take a column of LIST_ICON_W pixels after the line ID.
    _icon_w = LIST_ICON_W[2 if mini else (0 if large_list else 1)] if (int(varinit.settings.get("list_icons", 0))
                                                   ) else 0
    if _icon_w and large_list: _icon_w += 1      # large font: one more free column between icon and name
    # Small font list without icons: two free columns between line ID and name (one before the icon).
    _small_gap = 2 if not (mini or large_list or half or _icon_w) else 1
    varinit.currentfont = 1
    if mini: varinit.currentfont = 2
    elif large_list: varinit.currentfont = 0
    varinit.list_small_rot = bool(varinit.rotated and not mini)
    extrarow = 1 if mini else 0
    varinit.tg1.y, varinit.tg2.y, varinit.tg3.y = extrarow + 0-32, extrarow + 16-32, extrarow + 0

    _dest_scroll = int(varinit.settings.get("dest_scroll", 1))
    # "Line ID align" (left as standard) and "Time align" (right as standard).
    _line_left = varinit.settings.get("line_align", "left") != "right"
    _time_left = varinit.settings.get("time_align", "right") == "left"
    def _time_text(row, plain):
        # The time as the row shows it: minutes padded to two digits (not with Time align
        # Left, where every time starts in the same column), the minutes text after it and
        # the red dot for a timetable-only departure before it.
        t = row[3]
        _clk = varinit.settings["clocktime"]
        if not _clk and not plain and not _time_left:
            _ref = strlen("00")
            if strlen(t) < _ref: t = (_ref - strlen(t)) * BLANK + t
        _suffix = varinit.settings["mins"] if (t and not _clk and not plain) else ""
        t += _suffix
        if len(row) > 7 and row[7] and not plain:
            _pad = len(t) - len(t.lstrip(BLANK))
            t = t[:_pad] + row[7] + t[_pad:]
        if half: t = t.replace(" " + _suffix, "")
        return t
    _now = time.monotonic()
    # The old picture stays (and keeps moving) while the new data is fetched; it is cleared
    # right before the new one is drawn.
    _old_scroll = {}
    def _clear():
        cls(topbottom)
        # Hide dest TileGrids and overlay; will be shown per-row if dest_scroll active
        _os = {}
        try:
            _os = varinit.dest_scroll_state   # a row that shows the same name again keeps its place
            for _dtg in varinit.dest_tgs: _dtg.hidden = True
            varinit.overlay_tg.hidden = True
            varinit.overlay_bmp.fill(0)
            varinit.dest_scroll_state = {}
        except: pass
        return _os

    if varinit.shared["startup"] or varinit.shared["loop_counter"] == -7:
        _old_scroll = _clear()
        ticker_hide()

    if varinit.shared["startup"]:
        list_splash()
        varinit.shared["startup"] = False
        return time.monotonic() - varinit.updatedelay + 2
    if varinit.shared["loop_counter"] == -7: reset()
    if time.monotonic() > varinit.ad_timer + varinit.ad_delay * 60 and varinit.shared["nightcount"] < 2:
        # An ad goes along the message row at the bottom, like a traffic message (ticker_rows).
        try:
            ad = ad_message()
            if ad: _ticker["ad"] = " ".join(str(ad).split())
        except Exception as e: print("ad:", e)
    
    # trainlist = reformat_data(get_departure())
    ### DEBUG
    
    _r = 1
    try:
        if side_by_side():
            if varinit.settings["long"] == 0: _r = 2
            if varinit.settings["long"] == 1: _r = 3
        else: _r = 1
    except: pass

    # Each station gets an equal share of the physical display, so a device
    # with spare panels (e.g. the XL's three panels showing only 2 stations)
    # spreads its stations across the full width.
    # COL_MARGIN keeps a small gap at the column's edges; the rest
    # of the column is filled by the natural gap between the destination
    # and the time, so a wider column just reads as more breathing room.
    col_w = varinit.if_long // _r
    COL_MARGIN = 2

    merge_list_mode = merged_list()
    _fresh = getattr(varinit, "list_fresh", False)
    varinit.list_fresh = False
    _smooth["idle"] = True         # the moving text goes on while the board waits for the server
    varinit.list_fetching = True   # a station name shown now stays until the new list replaces it
    try:
        if ticker_wanted(): _ticker_fetch()
        if merge_list_mode:
            print("Fetching merged stops")
            _data = reformat_data(merge_departures(merge_stations()))
            i = 0
        elif half:
            # Round-robin: fetch one station per call instead of all at once, cycling 1..N, N+1=1...
            if not hasattr(varinit, "fetch_cycle"): varinit.fetch_cycle = 0
            if _fresh:
                # The first list after a change of view: every column now, not one per update
                # (the others showed old departures, or none, for half a minute).
                for _n in range(2, _r + 1):
                    _recent(str(_n))
                    varinit.traindata[_n] = apply_clock_row(reformat_data(get_departure(num=str(_n))), is_clock_station=False)
                varinit.fetch_cycle = 0
            i = varinit.fetch_cycle % _r
            print("Fetching: ", i+1)
            if _fresh: _recent(str(i + 1))
            _data = reformat_data(get_departure(num = str(i+1)))
            varinit.fetch_cycle = (varinit.fetch_cycle + 1) % _r
        else:
            print("Fetching: ", 1)
            if _fresh: _recent("1")
            _data = reformat_data(get_departure(num = "1"))
            i = 0
    finally:
        _smooth["idle"] = False
        varinit.list_fetching = False
    # A station name on the screen keeps its full time, then the new list takes its place.
    _wait = varinit.station_name_until - time.monotonic()
    if _wait > 0: time.sleep(min(_wait, 5))
    varinit.station_name_until = 0
    # From here on nothing moves until the new picture is complete.
    _old_scroll = _clear() or _old_scroll
    varinit.traindata[i+1] = apply_clock_row(_data, is_clock_station=(i == 0))
        
    
    
    
    try:
        for record in varinit.traindata:
            print(record)
            trainlist = varinit.traindata[record]
            if isinstance(trainlist, list):
                trainlist = [row[:] for row in trainlist if isinstance(row, list)]
            if int(record) > _r: continue
            if not half and "str" in str(type(trainlist)): 
                show_status(trainlist.strip())
                if dicts.language[settings["language"]]["display"]["no_more_departures"] in trainlist: return time.monotonic()
                if varinit.server_msg: return time.monotonic()   # a lasting server message: normal interval, not every 2 s
                return time.monotonic() - varinit.updatedelay + 2
            elif "str" in str(type(trainlist)): 
                print(trainlist)
                #sysprint("".join(trainlist[:30]), 100)
                trainlist = [["","",trainlist.strip()[:120],"",MSG_ROW_MARK]]
                    #continue
                #if dicts.language[settings["language"]]["display"]["no_more_departures"] in trainlist: 
                #    return time.monotonic()
                #if not half: return time.monotonic() - varinit.updatedelay + 2
        
            # The line ID column is as wide as the widest line ID on the screen: rows further down
            # the list that do not fit on the display must not widen it.
            _lr = _list_rows()
            _vis = trainlist[:_lr[0] + (1 if varinit.display.height > _lr[0] * _lr[1] else 0)] if isinstance(trainlist, list) else trainlist
            if (large_list or multi_station_line_id) and isinstance(trainlist, list):
                _max_lw = 0
                for _a in _vis:
                    if isinstance(_a, list) and len(_a) > 1:
                        _w = strlen(_a[1][:line_len()])
                        if _w > _max_lw: _max_lw = _w
                if large_list: line_col = (_max_lw + 2) if (_max_lw and line_len()) else 0
                else: line_col = _max_lw + 1 if _max_lw else 0       # mini: line ID, one free column, then icon/name
            else:
                line_col = 0

            _xs_max_lw = 0
            if xs_line_id and isinstance(trainlist, list):
                for _a in _vis:
                    if isinstance(_a, list) and len(_a) > 1:
                        _w = strlen(_a[1][:line_len()])
                        if _w > _xs_max_lw: _xs_max_lw = _w

            # Width actually used by line-ids on screen (capped at line_length, but usually
            # shorter), rather than assuming every row uses the full configured length.
            _norm_max_lw = 0
            if isinstance(trainlist, list):
                for _a in _vis:
                    if isinstance(_a, list) and len(_a) > 1:
                        _w = strlen(_a[1][:line_len()])
                        if _w > _norm_max_lw: _norm_max_lw = _w

            # Column of this station: the first one starts at the left edge and the last one ends
            # at the right edge of the display, with COL_MARGIN on each side of a gap in between.
            multiple_offset = (int(record) - 1) * col_w if half else 0
            _col_l = multiple_offset + (COL_MARGIN if (half and int(record) > 1) else 0)
            _col_r = (multiple_offset + col_w - (COL_MARGIN if int(record) < _r else 0)) if half else varinit.if_long

            # A text in place of departures (status, prompt) wraps over the rows of its column.
            if isinstance(trainlist, list) and (half or len(trainlist) > 1 or varinit.display.width <= 64):
                _wr = []
                for _a in trainlist:
                    if isinstance(_a, list) and len(_a) > 4 and _a[4] == MSG_ROW_MARK:
                        _aw = (_col_r - _col_l - 1) if half else ((varinit.display.width if varinit.display.width <= 64 else varinit.if_long) - 1)
                        for _l in _wrap_text(_a[2], _aw): _wr.append(["", "", _l, "", MSG_ROW_MARK])
                    else: _wr.append(_a)
                trainlist = _wr

            # Time align Left: the widest time on the screen sets the column all times start in.
            _time_w = 0
            if _time_left and isinstance(trainlist, list):
                for _a in trainlist[:_lr[0] + 1]:
                    if isinstance(_a, list) and len(_a) > 3 and not (len(_a) > 4 and _a[4] in (CLOCK_ROW_MARK, MSG_ROW_MARK)):
                        _w = strlen(_time_text(_a, False))
                        if _w > _time_w: _time_w = _w

            # Only a text (no departures) under the clock row: the clock stays on top and the
            # text goes in the middle of the screen, as without the clock (not side by side).
            _centre_msgs = []
            _kinds = [(_a[4] if (isinstance(_a, list) and len(_a) > 4) else None) for _a in trainlist] if isinstance(trainlist, list) else []
            if not half and _kinds and MSG_ROW_MARK in _kinds and not [_k for _k in _kinds if _k not in (CLOCK_ROW_MARK, MSG_ROW_MARK)]:
                _centre_msgs = [" ".join(_a[2] for _a in trainlist if _a[4] == MSG_ROW_MARK)]
                trainlist = [_a for _a in trainlist if _a[4] == CLOCK_ROW_MARK]

            for x, all in enumerate(trainlist):

                is_clock_row = len(all) > 4 and all[4] == CLOCK_ROW_MARK
                is_msg_row = len(all) > 4 and all[4] == MSG_ROW_MARK
                _iw = 0 if (is_clock_row or is_msg_row) else _icon_w
                if is_clock_row and int(record) != 1: continue
                all[2] = all[2].split('(')[0].split(" via")[0]#.lower()
                _strip_dest = varinit.settings.get("strip_dest", [])
                if isinstance(_strip_dest, list):
                    for _sd in sorted(_strip_dest, key=lambda p: -len(str(p))):
                        if _sd: all[2] = all[2].replace(_sd, "").strip()
                # (No built-in shortening of names here: a long name scrolls, and the settings page
                # has "Abbreviations" for the person's own short forms.)

                all[3] = _time_text(all, is_clock_row or is_msg_row)
                # Time align Left: every time starts in the same column, as far left as the
                # widest time on the screen needs (empty columns after the shorter ones).
                if _time_w and not (is_clock_row or is_msg_row):
                    while strlen(all[3]) < _time_w: all[3] += BLANK

                _full_dest_w = 0
                _max_px = 0
                _line_col_w = 0
                _cell_scroll = False
                if varinit.rotated or varinit.display.width <= 64:
                    _w = varinit.if_long if varinit.rotated else varinit.display.width
                    _max_px = _w - strlen(all[3])
                    if xs_line_id and not (is_clock_row or is_msg_row):
                        _max_px -= _xs_max_lw + (1 if mini else 2)
                    _max_px -= _iw
                    all[2] = abbreviate_dest(all[2], _max_px)
                    if (_dest_scroll and not (is_clock_row or is_msg_row)
                            and strlen(all[2]) > max(0, _max_px)):
                        _full_dest_w = strlen(all[2])     # too long: the row scrolls it (below)
                    else:
                        while len(all[2]) > 0 and strlen(all[2]) > _max_px:
                            all[2] = all[2][:-1]
                elif large_list:
                    _max_px = varinit.if_long - strlen(all[3]) - (0 if (is_clock_row or is_msg_row) else line_col) - _iw
                    _font = fonts[varinit.currentfont]
                    _lw = lambda _s: sum(_font.get(c, _font['_'])[0] for c in _s)
                    if _dest_scroll and not (is_clock_row or is_msg_row) and _lw(all[2]) > max(0, _max_px):
                        _full_dest_w = _lw(all[2])        # too long: the row scrolls it (below)
                    else:
                        all[2] = abbreviate_dest(all[2], _max_px)
                        while len(all[2]) > 0 and _lw(all[2]) > max(0, _max_px):
                            all[2] = all[2][:-1]
                elif not half:
                    _line_col_w = 0 if (is_clock_row or is_msg_row or not line_len()) else _norm_max_lw + _small_gap
                    _max_px = varinit.if_long - strlen(all[3]) - _line_col_w - 1 - _iw
                    _full_dest_w = strlen(all[2])
                    if not (_dest_scroll and _full_dest_w > max(0, _max_px)):
                        all[2] = abbreviate_dest(all[2], _max_px)
                        while len(all[2]) > 0 and strlen(all[2]) > max(0, _max_px):
                            all[2] = all[2][:-1]
                if half:
                    if is_clock_row:
                        # only column 1 ever renders this row (others `continue` above), so it
                        # can use the full display width rather than a single column's share
                        _max_px = varinit.if_long - strlen(all[3]) - 1
                        while len(all[2]) > 0 and strlen(all[2]) > max(0, _max_px):
                            all[2] = all[2][:-1]
                    else:
                        # The name ends at least two dark columns before the time of its own column.
                        _lead = line_col if (multi_station_line_id and not is_msg_row) else 0
                        _max_px = (_col_r - strlen(all[3])) - (_col_l + _lead) - (1 if all[3] else 0) - _iw
                        # A time with one digit starts with an empty place: the name may use it,
                        # so it always ends two dark columns before the first lit pixel of the time.
                        _m = all[3]
                        if _m: _max_px += strlen(_m[:len(_m) - len(_m.lstrip(" " + BLANK))])
                        if _dest_scroll and not is_msg_row and _max_px >= 10 and strlen(all[2]) > _max_px:
                            _cell_scroll = True           # too long: it scrolls inside its column (below)
                            while len(all[2]) > 0 and strlen(all[2]) > CELL_W: all[2] = all[2][:-1]
                        else:
                            while len(all[2]) > 0 and strlen(all[2]) > max(0, _max_px):
                                all[2] = all[2][:-1]
                mins = all[2]

                if mini: all[2] = mins
                all[1] = all[1][:line_len()]
                
                line = all[1]
                dest = all[2]
                
                if varinit.rotated:
                    offs = varinit.if_long - strlen(all[3])
                elif varinit.display.width <= 64:
                    offs = varinit.display.width - strlen(all[3])
                else: offs = varinit.if_long - strlen(all[3])
                if half: offs = _col_r - multiple_offset - strlen(all[3])

                inv = 0

                mins_start_x = multiple_offset + offs
        
                # Line id and minutes: white, grey or orange (the text colour). Boards that only
                # have the old on/off switches get grey for "on" and orange for "off".
                _cmap = {"white": "brightwhite", "gray": "white", "orange": "yellow", "amber": "amber"}
                min_color = _cmap.get(varinit.settings.get("mins_color"), "white" if varinit.settings.get("listcolor_time", 0) else "yellow")
                lin_color = _cmap.get(varinit.settings.get("line_color"), "white" if varinit.settings["listcolor"] else "yellow")
                # White, grey, orange or amber. Not set yet: orange, the standard.
                icon_color = _cmap.get(varinit.settings.get("icon_color"), "yellow")
                # Destination name: white, grey or orange (the text colour); not for status texts.
                dest_color = False if is_msg_row else {"white": "brightwhite", "gray": "white", "amber": "amber"}.get(varinit.settings.get("dest_color"), False)
                clock_color = {"gray": "white", "orange": "yellow", "yellow": "yellow", "amber": "amber"}.get(varinit.settings.get("clock_row_color", "white"), "brightwhite")
                # _line_w: width of the line ID column (the widest line ID on the screen); the
                # line IDs are right-aligned in it.
                if varinit.rotated or varinit.display.width <= 64:
                    added_space_w = 0
                    _line_w = 0
                    line = ""
                    if xs_line_id:
                        line = all[1][:line_len()]
                        added_space_w = _xs_max_lw + (1 if mini else 2)
                        _line_w = _xs_max_lw
                elif mini:
                    added_space_w = _norm_max_lw + 1
                    _line_w = _norm_max_lw
                    if half:
                        added_space_w = (_col_l - multiple_offset) + (line_col if multi_station_line_id else 0)
                        _line_w = (line_col - 1) if (multi_station_line_id and line_col) else 0
                elif large_list:
                    added_space_w = line_col
                    _line_w = (line_col - 2) if line_col else 0
                else:
                    added_space_w = _norm_max_lw + _small_gap
                    _line_w = _norm_max_lw
                if not line_len():
                    added_space_w = (_col_l - multiple_offset) if half else 0
                    _line_w = 0
                    line = ""
                # Line ID align: Left (standard) starts every line ID at the left edge of its
                # column, Right lines them up on their last character.
                _line_x = _col_l + (0 if _line_left else max(0, _line_w - strlen(line)))

                if is_clock_row:
                    _clock_align = varinit.settings.get("clock_row_align", "center")
                    _clock_avail = varinit.display.width if varinit.display.width <= 64 else varinit.if_long
                    _clock_pad = max(0, _clock_avail - strlen(dest))
                    if _clock_align == "center": _clock_pad = _clock_pad // 2
                    elif _clock_align == "left": _clock_pad = 0
                    added_space_w = _clock_pad
                    line = ""
                elif is_msg_row:
                    added_space_w = (_col_l - multiple_offset) if half else 0
                    line = ""

                # Order on the row: line ID (right-aligned), vehicle icon, destination, time.
                _icon = ""
                _icon_x = multiple_offset + added_space_w
                if _iw:
                    _icon = dicts.LIST_ICONS.get(all[10], "") if len(all) > 10 else ""
                    added_space_w += _iw

                _use_tg = (_dest_scroll and not half
                           and x < len(varinit.dest_tgs)
                           and _full_dest_w > max(0, _max_px))
                if _use_tg:
                    # TileGrid smooth scroll: dest in dest_bmp, line+mins in overlay_bmp.
                    # The name moves between _tg_x and _clip_r, back and forth (code.py).
                    _row_step = 6 if mini else (13 if large_list else 8)
                    _xs = varinit.display.width <= 64
                    _tg_x = multiple_offset + added_space_w     # where the names of the other rows start
                    # The name is visible up to two dark columns (large font: three) before the first lit pixel
                    # of this row's minutes (the minutes text can start with spaces, and every
                    # glyph starts with one empty column).
                    _m = all[3]
                    _mins_lit = mins_start_x + strlen(_m[:len(_m) - len(_m.lstrip(" " + BLANK))]) + 1
                    _clip_r = max(_tg_x + 1, _mins_lit - (3 if large_list else 2))
                    varinit.dest_bmps[x].fill(0)
                    _dest_px = renderstring(dest, 100+x, 0, 0, inv, mini=mini,
                                 target_bmp=varinit.dest_bmps[x], target_offs=0)
                    _overflow = _dest_px - (_clip_r - _tg_x)
                    _st = _old_scroll.get(x)
                    if not (_st and _st.get("text") == dest and _st["overflow"] == _overflow and _st["start_x"] == _tg_x):
                        _st = {"overflow": _overflow, "pos": 0, "dir": 1, "text": dest,
                               "pause_end": time.monotonic() + 2.0, "start_x": _tg_x}
                    varinit.dest_scroll_state[x] = _st
                    varinit.dest_tgs[x].x = _tg_x - _st["pos"]
                    varinit.dest_tgs[x].y = extrarow + x * _row_step
                    varinit.dest_tgs[x].hidden = False
                    renderstring(all[3], 100+x, 0, 0, inv, mini=mini,
                                 sys_msg=min_color, target_bmp=varinit.overlay_bmp, start_x=mins_start_x)
                    if _show_line:
                        renderstring(line, 100+x, 0, 0, inv, mini=mini,
                                     sys_msg=lin_color, target_bmp=varinit.overlay_bmp, start_x=_line_x)
                    if _icon:
                        renderstring(_icon, 100+x, 0, 0, inv, mini=mini,
                                     sys_msg=icon_color, target_bmp=varinit.overlay_bmp, start_x=_icon_x)
                    _mask_overlay(_clip_r, varinit.display.width if _xs else varinit.if_long, x * _row_step, (x + 1) * _row_step)
                    # One column past the start: every glyph begins with an empty column, so a
                    # name at rest starts there. Without it a moving name shows one pixel further
                    # left than the rows that stand still.
                    _mask_overlay(multiple_offset, _tg_x + 1, x * _row_step, (x + 1) * _row_step)
                    varinit.overlay_tg.y = extrarow
                    varinit.overlay_tg.hidden = False
                else:
                    renderstring(all[3], 100+x, 0, 0, inv, mini=mini, sys_msg=min_color, start_x=mins_start_x)
                    _drawn = False
                    if _cell_scroll:
                        # The whole name goes into a bitmap of its own; the part that fits is
                        # copied into the list, and moved on by dest_scroll_tick.
                        _row_step = 6 if mini else 8
                        _key = int(record) * 100 + x
                        _cb = _cell_bmp(_key, _row_step)
                        _cb.fill(0)
                        _dest_px = renderstring(dest, 100+x, 0, 0, inv, mini=mini, sys_msg=dest_color, target_bmp=_cb, target_offs=0)
                        _tg_x = multiple_offset + added_space_w
                        _overflow = _dest_px - _max_px
                        _st = _old_scroll.get(_key)
                        if not (_st and _st.get("text") == dest and _st["overflow"] == _overflow and _st["start_x"] == _tg_x):
                            _st = {"overflow": _overflow, "pos": 0, "dir": 1, "text": dest,
                                   "pause_end": time.monotonic() + 2.0, "start_x": _tg_x}
                        _st["bmp"] = _cb; _st["w"] = _max_px; _st["y"] = x * _row_step
                        if _overflow > 0 and _copy_window(topbottom, _cb, _tg_x, x * _row_step, _st["pos"], _max_px):
                            varinit.dest_scroll_state[_key] = _st
                            _drawn = True
                        else:
                            while len(dest) > 0 and strlen(dest) > max(0, _max_px): dest = dest[:-1]
                    if not _drawn:
                        renderstring(dest, 100+x, 0, 0, inv, mini=mini, sys_msg=(clock_color if is_clock_row else dest_color), start_x=multiple_offset + added_space_w)
                    if _show_line:
                        renderstring(line, 100+x, 0, 0, inv, mini=mini, sys_msg=lin_color, start_x=_line_x)
                    if _icon:
                        renderstring(_icon, 100+x, 0, 0, inv, mini=mini, sys_msg=icon_color, start_x=_icon_x)
                if x > varinit.if_tall // 8 - 1: continue
            if _centre_msgs:
                draw_centered(_centre_msgs, top_min=_lr[1] + 2, _refresh=False)

    except Exception as e: print("ERROR ", e)
    refresh()

    return time.monotonic()

def list_splash(_settings=False):
    direction = varinit.text[9]
    lastrow = 103 if int(varinit.settings["long"]) == -1 else 102
    extra_space = " " if int(varinit.settings["long"]) == -1 else ""
    if varinit.settings["direction"] == 1: direction = varinit.text[10]
    if varinit.settings["direction"] == 2: direction = varinit.text[11]
    varinit.text[5] = extra_space + direction
    if varinit.shared["startup"] == 1 or _settings:
        sysprint(extra_space + _D()["settings"].strip(), lastrow, color="white", _refresh=False)
        sysprint(extra_space + "IP: " + str(wifi.radio.ipv4_address), lastrow+1, color="white", _refresh=False)
    else:
        if int(varinit.settings["stations"]["1"]["offset"]):
            sysprint(str(dicts.language[settings["language"]]["display"]["hiding"]) + str(varinit.settings["stations"]["1"]["offset"]) + varinit.settings["mins"], 102, color="white", _refresh=False)
    sysprint(str(varinit.settings["stations"]["1"]["mystation"]), 100, _refresh=False)
    sysprint(varinit.text[5], 101, color="white", _refresh=True)

def update_screen():
    
    lastrow = 103 if int(varinit.settings["long"]) == -1 else 102
        
    if wifi.radio.connected == True: return
    # Same four lines as the system's own WiFi setup screen (lib/wlan.py): steps in grey,
    # the network name in the text colour, the address as "IP: ...".
    macid = "matrixbox-" + "".join([hex(i) for i in wifi.radio.mac_address]).replace("0x","")[:3] # mac-id för hotspot
    _mini = varinit.settings["long"] == -1 or varinit.rotated or varinit.display.width <= 64
    _step1 = _D().get("wifi_step1", "1. Connect to WiFi")
    # as wide as "1. ": the name and the address start right below the first letter of the step
    indent = BLANK * _plain_width(_step1[:_step1.find(" ") + 1], fonts[2] if (_mini and len(fonts) > 2) else fonts[1], _mini)
    hide_scroll_layers()
    cls(top); cls(bottom)
    sysprint(_D().get("wifi_step1", "1. Connect to WiFi"), 100, color="white", cls=topbottom, _refresh=False)
    sysprint(indent + str(macid), 101, _refresh=False)
    sysprint(_D().get("wifi_step2", "2. Browse to"), lastrow, color="white", _refresh=False)
    sysprint(indent + "IP: " + str(wifi.radio.ipv4_address_ap), lastrow+1, _refresh=True)

# ---- Low fetch state ------------------------------------------------------------
# While nobody can see the data the main loop fetches nothing:
#   "off"   screen switched off (button or LED in the web menu): no fetching at all
#   "timer" the weekly timer says off: no fetching, the clock runs on from the last server time
#   "sleep" hidden after "no more departures" (sleep setting): one check every LOW_FETCH_INTERVAL,
#           because only a fetch can tell that departures are back
# When the screen comes back on, the next loop turn fetches straight away.
LOW_FETCH_INTERVAL = 300
varinit.clock_ref = None      # (monotonic, minutes into the day, weekday index) at the last server time
varinit.low_state = ""        # current reason, "" = normal
varinit.low_next = 0          # next check fetch in the "sleep" state
varinit.timer_checked = 0
varinit.timer_dark = False

def tick_clock():
    # Advance _currenttime/today from the last server time (they only change on a fetch otherwise).
    ref = varinit.clock_ref
    if not ref or varinit.first_start: return
    days, mins = divmod(ref[1] + int((time.monotonic() - ref[0]) // 60), 1440)
    varinit._currenttime = "%02d:%02d" % (mins // 60, mins % 60)
    if days: varinit.today = dicts.weekday[(ref[2] + days) % 7]

def dark_reason():
    if not int(varinit.on_off_counter): return "off"
    now = time.monotonic()
    if now >= varinit.timer_checked + 5:      # the timer only needs a look every few seconds
        varinit.timer_checked = now
        tick_clock()
        varinit.timer_dark = not check_timer()
    if varinit.timer_dark: return "timer"
    try:
        if int(varinit.settings["sleep"]) == 1 and varinit.shared["nightcount"] > 1: return "sleep"
    except: pass
    return ""

def low_fetch():
    # Called every turn of the main loop. True: skip fetching and drawing this turn.
    now = time.monotonic()
    reason = dark_reason()
    if reason != varinit.low_state:
        print("Low fetch state:", reason or "ended")
        if reason and not varinit.low_state: varinit.low_next = now + LOW_FETCH_INTERVAL
        if not reason and varinit.low_state != "sleep":   # leaving "sleep" happens inside a fetch already
            varinit.shared["scroll_timer"] = 0   # fetch right away
        varinit.low_state = reason
        nightcheck(); refresh()   # the timer switching on or off shows at once, not at the next redraw
    if not reason: return False
    if reason == "sleep" and now >= varinit.low_next:
        varinit.low_next = now + LOW_FETCH_INTERVAL
        varinit.shared["scroll_timer"] = now - varinit.updatedelay - 1
        return False              # one normal update: are there departures again?
    return True

def led_hook(toggle=True):
    # The LED item in the web menu (web_interface) ends up here while this app runs.
    # It flips the same switch as a short press on the button, so the next redraw
    # (nightcheck) keeps the screen off instead of lighting it again.
    if toggle:
        varinit.on_off_counter = 1 - int(varinit.on_off_counter)
        nightcheck()
        refresh()
    return not int(varinit.on_off_counter)

try:
    import load_settings as _ls
    _ls.led_hook = led_hook
    _ls.led_off = False
except Exception as e: print("led_hook:", e)

def savesettings(_settings=varinit.settings, saved=None):
    # "Saving..." alone on the screen, in grey, for 2 seconds, then back to the app. The
    # display is dark for the write itself (see the disk-write note in the system). A failed save is reported on the web page, not on the display.
    _was_hidden = varinit.group.hidden
    if not _was_hidden:
        screen_message(saved or _D()["saving"], _delay=2)
    varinit.group.hidden = True; refresh()
    try:
        with open("settings.txt", "w") as f:
            f.write(json.dumps(_settings))
        print("Saved!")
    except Exception as e:
        print("Save failed:", e)
        gui_notify("Settings could not be saved: the drive is read-only (unlocked over USB?)", "error")
    varinit.group.hidden = _was_hidden; refresh()  # a switched-off screen stays off
    reset_scroll(_delay=0.5)

try: 
    import font_mini
    dicts.font_mini = font_mini.font_mini
    varinit.fonts.append(font_mini.font_mini)
    #print(len(varinit.fonts))
except:
    print("Not imported: font_mini")
    print("Attempting download...")
