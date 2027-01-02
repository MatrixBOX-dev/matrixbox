# An update started by a system before 1.038 can run out of room and leave files in lib cut off.
# finish_update.py (in the top folder, so it arrives whole) fetches what is not whole.
try: import finish_update
except Exception as e:
    finish_update = None
    print("finish_update:", e)

try:
    import sys, wifi, socketpool, time, os, json, microcontroller, ampule, gc
    import load_settings
    import digitalio, board
    import adafruit_connection_manager, adafruit_requests
    settings =  load_settings.settings()
    import load_screen
    from load_screen import *
    from check_button import *
    import patches
    import storage
    import mxdraw
except Exception as _cut:
    # A file the board needs to start is cut off: finish the update without the display
    if finish_update: finish_update.run("the system does not load (" + str(_cut) + ")")
    raise
# lib loads, but the last update looks half done: finish it, with text on the display
try:
    if finish_update and finish_update.needed(): finish_update.run()
except Exception as e: print("finish_update:", e)

# Power check (lib/power_guard.py): when asked for in Settings, an S3-Zero board finds out whether
# its LEDs have their own power. If not, bright frames are dimmed from now on. A 2X with an
# S3-Zero is dimmed until a check has found that its LEDs have their own power.
try:
    import power_guard
    _power = power_guard.startup(load_screen, load_settings.log_error)
    _budget = power_guard.start_budget(_power, load_screen.matrix.width, load_screen.matrix.height)
    if _budget:
        load_screen.set_power_budget(_budget)
        display = load_screen.display   # (this file's copy; web_interface takes it from here)
    _top_step = power_guard.top_step(_budget, load_screen.matrix.width, load_screen.matrix.height)
except Exception as e:
    print("power_guard:", e)
    _top_step = 5

# The brightness setting (lib/brightness.py): every colour on the display times the step.
# Its top step is lower on a board with a power budget. Looked at after every ampule.listen().
try:
    import brightness
    brightness.setup(load_screen, load_settings, settings.get("brightness", 5), _top_step)
    patches.brightness = brightness
except Exception as e:
    print("brightness:", e)

# Apps live in /apps (since system 1.020). Apps still in the top folder (from an older system)
# are moved there; one blackout for the whole move rather than one per app.
# (Until 1.019 this did the opposite: it emptied /apps into the top folder.)
try:
    _to_move = load_settings.apps_to_move()
    if _to_move:
        with patches._Quiet():
            print("Moved into /apps:", load_settings.move_apps_into_folder(_to_move))
except Exception as e:
    print("move apps:", e)

# A system update from an older system could leave the old version file next to the new one
try:
    _old_versions = load_settings.remove_old_system_versions()
    if _old_versions:
        print("Removed old version files:", _old_versions)
except Exception as error:
    print("old version files:", error)

# Logo: rows 1-2 of the panel (y 1..12). "Matrix" is bright white, "BOX" orange
# (red while the filesystem is read-only). Words are placed by their ink, so the
# blank rows in the glyph cells don't push the logo out of its band.
# _LOGO_STYLE 0: "Matrix" in font_small, "BOX" in font_large, left-aligned.
# _LOGO_STYLE 1: "BOX" in the same font as "Matrix", left-aligned as well.
_LOGO_STYLE = 0
_LOGO_GAP = 0                       # pixels between "Matrix" and "BOX" in style 0
_LOGO_BAND_TOP = 1
_LOGO_BAND_H = 12
_LOGO_DROP = (-9, -5, -2, 0, 1, 0)  # BOX letter y-offsets while falling; the 1 px overshoot settles
_LOGO_STAGGER = 4                   # frames between one BOX letter starting its drop and the next
_LOGO_SLIDE = 8                     # frames for "Matrix" to slide in from the left
_LOGO_FRAME_MS = 36                 # one frame of the intro, drawing included (22 frames: 0.8 s)
_LOGO_MATRIX_COLOR = 2              # brightwhite
_LOGO_BOX_COLOR = 11                # orange (palette index, matches the website)
_LOGO_RO_COLOR = 4                  # red
_LOGO_UP = 1                       # pixels the logo sits above the centre of its band (leaves the row below clearer)

def _logo_ink(font, text):
    """(top, bottom) pixel rows that have ink in text, relative to the glyph origin."""
    top, bottom = font["fontheight"], -1
    for ch in text:
        if ch not in font:
            continue
        g = font[ch]
        for h in range(font["fontheight"]):
            bits = g[h + 1]
            if isinstance(bits, int) and bits:
                if h < top: top = h
                if h > bottom: bottom = h
    return top, bottom

def _logo_box_font():
    return load_screen.font_small if _LOGO_STYLE == 1 else load_screen.font_large

def _logo_layout():
    """Origins for 'Matrix' and 'BOX' (BOX right after Matrix), their ink
    bottom-aligned and the pair centred vertically in the band. Both styles
    start at x=0."""
    fs, fb = load_screen.font_large, _logo_box_font()
    mat_w = load_screen.strlen("Matrix", fs)
    mat_top, mat_bot = _logo_ink(fs, "Matrix")
    box_top, box_bot = _logo_ink(fb, "BOX")
    ink_h = box_bot - box_top + 1
    box_y = _LOGO_BAND_TOP + (_LOGO_BAND_H - ink_h) // 2 - box_top - _LOGO_UP
    mat_y = box_y + box_bot - mat_bot
    if _LOGO_STYLE == 1:
        x0 = 0          # left-aligned on every board
        return (x0, mat_y), (x0 + mat_w, box_y)
    return (0, mat_y), (mat_w + _LOGO_GAP, box_y)

def _logo_box_color():
    return _LOGO_BOX_COLOR          # always orange; an unlocked drive shows as a red dot (_logo_dot)

def _logo_dot():
    # Unlocked drive (the computer can write, the board cannot): one red pixel after "BOX" on
    # the bottom row of the letters, like a full stop. The same dot as "timetable only" in Departures.
    try:
        if not storage.getmount("/").readonly: return
    except Exception:
        return
    fb = _logo_box_font()
    (mx, my), (bx, by) = _logo_layout()
    px = bx + load_screen.strlen("BOX", fb) + 1
    py = by + _logo_ink(fb, "BOX")[1]
    win = load_screen.window
    if 0 <= px < win.width and 0 <= py < win.height: win[px, py] = _LOGO_RO_COLOR

def _logo_text(text, x, y, font, color):
    mxdraw.text(load_screen.window, text, x, y, color, font)

def _logo_clear():
    # Starts at row 0: the drop frames draw letters up into row 0, and nothing else would clear it.
    win = load_screen.window
    mxdraw.rect(win, 0, 0, win.width, _LOGO_BAND_TOP + _LOGO_BAND_H, 0)

def logo_static():
    """The logo as it sits on rows 1-2 once the intro is over."""
    _logo_clear()
    (mx, my), (bx, by) = _logo_layout()
    _logo_text("Matrix", mx, my, load_screen.font_large, _LOGO_MATRIX_COLOR)
    _logo_text("BOX", bx, by, _logo_box_font(), _logo_box_color())
    _logo_dot()

show_logo = logo_static  # web_interface redraws the logo through this name

def logo_intro():
    """Startup intro: 'Matrix' slides in from the left first, then the letters of
    BOX drop into place one after another. A button press skips to the final logo."""
    load_screen.window.fill(0)  # also clears the boot text
    fs, fl = load_screen.font_large, _logo_box_font()
    (mx, my), (bx, by) = _logo_layout()
    color = _logo_box_color()
    mat_w = load_screen.strlen("Matrix", fs)
    letters = []
    x = bx
    for ch in "BOX":
        letters.append((ch, x))
        x += fl[ch][0]
    drop_start = _LOGO_SLIDE  # BOX starts dropping once "Matrix" has landed
    total = drop_start + (len(letters) - 1) * _LOGO_STAGGER + len(_LOGO_DROP)
    logo_static()               # makes the letter bitmaps now (not shown), so every frame is quick
    due = time.monotonic_ns()
    for f in range(total):
        _logo_clear()
        if f < _LOGO_SLIDE:
            k = f + 1
            sx = mx + (-mat_w - mx) * (_LOGO_SLIDE - k) // _LOGO_SLIDE
        else:
            sx = mx
        _logo_text("Matrix", sx, my, fs, _LOGO_MATRIX_COLOR)
        for i, (ch, lx) in enumerate(letters):
            step = f - drop_start - i * _LOGO_STAGGER
            if step < 0:
                continue
            dy = _LOGO_DROP[step] if step < len(_LOGO_DROP) else 0
            _logo_text(ch, lx, by + dy, fl, color)
        load_screen.display.refresh()
        if check_if_button_pressed():
            break
        due += _LOGO_FRAME_MS * 1000000
        wait = due - time.monotonic_ns()
        if wait > 0: time.sleep(wait / 1000000000)
    logo_static()
    # Always push the final state to the panel: a skipped intro would otherwise
    # stay on its last mid-drop frame until the home screen next refreshes.
    load_screen.display.refresh()

# The simulator is restarted often while developing, so it skips straight to the final logo
# unless MATRIXBOX_LOGO_INTRO is set
if sys.implementation.name == "circuitpython" or os.getenv("MATRIXBOX_LOGO_INTRO"):
    logo_intro()
else:
    load_screen.window.fill(0)
    logo_static()
    load_screen.display.refresh()

wifi.radio.tx_power = 9.0
pool = socketpool.SocketPool(wifi.radio)
socket = pool.socket()
socket.setblocking(False)
socket.setsockopt(pool.SOL_SOCKET, pool.SO_REUSEADDR, 1)
socket.bind(('', 80))
socket.listen(5)
socket_timeout = 5
# The board's name: its setup network, its Bluetooth name and its name on the WiFi
# ("matrixbox-c194.local"). The last 4 characters of the chip's own address, the part that differs
# from board to board. (Until system 1.063 it was the first 3, which belong to the chip's maker:
# boards of one batch often had the same name.) 4 is the most that fits: the setup screen's QR
# code holds 32 characters and joining this network takes exactly 32 (wlan._draw_join_code).
macid = "matrixbox-" + "".join(["%02x" % i for i in wifi.radio.mac_address])[-4:]
ssl_context = adafruit_connection_manager.get_radio_ssl_context(wifi.radio)
requests = adafruit_requests.Session(pool, ssl_context)
screensaver = time.monotonic()

# WiFi setup works like an app. The start page (logo, address or "No WiFi", "Select app:")
# is always the main page; "WiFi setup" is an entry in its app list. Opening it shows the
# setup instructions (the board's own network, and Bluetooth), holding the button leaves it.
# It opens by itself at power-on without WiFi, and closes when WiFi connects.
SETUP_ENTRY = "WiFi setup"
setup_open = False
# "Restart" is an entry in the same list: holding the button on it restarts the board
# (after an update, say, without pulling the USB cable).
RESTART_ENTRY = "Restart"
# "Unpair all" is in the list only while phones are paired (lib/app_settings.py): holding the
# button on it forgets every paired phone, for when they are lost.
UNPAIR_ENTRY = "Unpair all"

def restart_board():
    clearscreen(lines=True)
    logo_static()
    # A button that is still down when the board starts unlocks the drive (boot.py), and the
    # board could then not save settings or install updates. So the restart waits for the release.
    if time_button(): pprint("Release button", line=-1, color="orange", clear=True, _refresh=True)
    _up = time.monotonic()
    while time.monotonic() - _up < 0.5:           # released, and still released half a second later
        if time_button(): _up = time.monotonic()
        time.sleep(0.02)
    pprint("Restarting...", line=-1, color="orange", clear=True, _refresh=True)
    time.sleep(0.5)
    microcontroller.reset()                        # (boot.py clears the web page's "restart needed" mark)

def unpair_all():
    try: sys.modules["app_settings"].forget_all()
    except Exception as e: print("unpair:", e)
    clearscreen(lines=True)
    pcenter([("Phones", "brightwhite"), ("unpaired", "orange")])
    time.sleep(2)
    render_home_screen()

def open_setup():
    global setup_open
    setup_open = True
    wlan.setup_opened()     # someone is about to join: the WiFi retries wait (setup opened by itself at start does not)
    if not wifi.radio.ap_active: wlan.start_hotspot()      # draws the screen too
    else: render_home_screen()

def close_setup():
    global setup_open
    setup_open = False
    if wifi.radio.connected and not settings.get("keep_setup_network", 1):
        try: wifi.radio.stop_ap()
        except Exception as e: print(e)
    render_home_screen()

def _menu(setup_first=False):
    # The entries of the start page: the installed apps A-Z, "Restart" and "WiFi setup". The list is made
    # on first use (and again after an app was installed or removed, which empties it).
    # setup_first turns it so that "WiFi setup" is the entry shown.
    m = getattr(load_settings, "installed_apps_list", None)     # not there before first use
    if m is None: m = []
    if SETUP_ENTRY not in m:
        m = [a for a in installed_apps() if a != "No apps found"] + [RESTART_ENTRY, SETUP_ENTRY]
        try:
            if sys.modules["app_settings"].has_phones(): m.append(UNPAIR_ENTRY)
        except Exception: pass
        load_settings.installed_apps_list = m
        setup_first = setup_first or not wifi.radio.connected
    if setup_first:
        i = m.index(SETUP_ENTRY)
        m[:] = m[i:] + m[:i]
    return m

@ampule.route("/exit", method="GET")
def webinterface(request):
    load_settings.app_running = False
    #return (200, {}, """<meta http-equiv="refresh" content="0; url=../" />""")
    return (302, {"Location": "/"}, "")

@ampule.route("/", method="GET")
def webinterface(request):
    if load_settings.app_running: 
        return (200, {}, str(exitbutton) + f"""<br> running app {load_settings.app_running}""")
    if request.params:
        if "run" in request.params: load_settings.app_running = request.params["run"]
    return (200, {}, select_app())

def initialize_app():
    global autostart, setup_open
    setup_open = False
    ampule_routes_backup = ampule.routes.copy()
    palette_backup = [load_screen.palette[i] for i in range(12)]  # restored on exit

    try:
        clearscreen(lines=True)
        pcenter([(f"{load_settings.app_running}...", "brightwhite")])
        os.chdir(_app_dir(load_settings.app_running))
        try: sys.modules["installer"].drop_staged()   # a download that still waits for its write
        except Exception: pass
        # Bluetooth setup is only answered from the home screen
        try: sys.modules["ble_setup"].stop()
        except Exception: pass
        time.sleep(0.5)

        # apps start with a clean route table except for system routes
        # (settings, filemanager, terminal etc.)
        ampule.routes.clear()

        load_settings.in_app = True      # a short press now switches the display (check_button.py)
        import __init__
    except Exception as e:
        # The display only says that it failed; the reason goes to the web page and the log.
        print(f"{e}")
        clearscreen(lines=True)
        pcenter([(f"{load_settings.app_running}...", "brightwhite"), ("Start failed", "white")])
        _why = f"{load_settings.app_running} could not start: {type(e).__name__}: {e}"
        load_settings.notify(_why, "error")
        # The log also says where (file and line), so an error seen once can be found later.
        _at = load_settings.error_place(e)
        load_settings.log_error(_why + (" (at " + _at + ")" if _at else ""))
        time.sleep(2)
        settings["autostart"] = 0
    except BaseException:
        # Apps leave with sys.exit(), and whatever else ends an app brings back the home screen too
        pass
    finally:
        load_settings.in_app = False
        try: sys.modules["check_button"].app_done()
        except Exception as e: print("button:", e)
        # Apps that change the matrix's color bit depth (e.g. flights needs
        # 6) are expected to restore it themselves, but this is the safety
        # net for every app regardless -- a no-op if it's already 4 (and
        # nothing else needs rebuilding either).
        init_display(bit_depth=4)
        # The app's letter bitmaps (lib/mxdraw.py) go with it
        try: sys.modules["mxdraw"].clear()
        except Exception: pass

        # Bare `palette`/`display`/`rf_group` below were only ever a
        # one-time copy from `from load_screen import *` at this file's own
        # import -- if the app that just ran rebuilt the matrix (bit depth,
        # or even just the safety-net call above), those names are stale,
        # orphaned objects that are no longer what's actually on screen.
        # Fetching them from load_screen directly guarantees these lines
        # operate on the real, current display (same bug/fix as
        # flights/code.py's window/display/palette references).
        for i, backup in enumerate(palette_backup):
            load_screen.palette[i] = backup
        try: microcontroller.cpu.frequency = 160000000
        except: pass
        autostart = False
        # The app is gone: so is its wake_hook, and the home screen shows again.
        load_settings.wake_hook = None
        load_settings.double_hook = None
        load_settings.led_off = False
        # ...and so is its way of taking settings changes from the phone app
        try: sys.modules["app_settings"].hook = None
        except Exception: pass
        ampule.routes = ampule_routes_backup.copy()
        try:
            for codefile in os.listdir():
                try: del sys.modules[codefile.rsplit(".", 1)[0]]
                except: pass
        except: pass
        gc.collect()  # reclaim the exited app's bitmaps so the next launch is clean
        load_screen.display.root_group = load_screen.rf_group
        os.chdir("/")
        if not wifi.radio.connected: _menu(setup_first=True)   # no WiFi: "WiFi setup" is at hand
        render_home_screen()
        # A display that was switched off in the app is on again on the start screen
        try: screen_schedule.panel()
        except Exception as e: print("panel:", e)

    # The phone app can ask for another app while one runs (lib/app_settings.py, /system/run):
    # it starts as soon as this one has ended.
    nxt = getattr(load_settings, "run_next", None)
    load_settings.run_next = None
    return nxt if nxt and nxt in installed_apps() else False

def savesettings(settings):
    print("Saving...")
    clearscreen(True)
    saved = True
    try:
        # Full path: while an app runs the working folder is the app's own, and a bare
        # name would write the system settings over the app's settings.txt.
        with open("/settings.txt","w") as f:
            f.write(json.dumps(settings))
    except Exception as e:
        # USB-connected boards are often read-only to their own code (see boot.py)
        print("Read only!", e)
        saved = False
    clearscreen(False)
    return saved

def _app_dir(app):
    # (getattr: a system update that was cut off can leave this file newer than
    # lib/load_settings.py; the board then still starts, so the update can be run again)
    f = getattr(load_settings, "app_dir", None)
    return f(app) if f else app

def installed_apps():
    f = getattr(load_settings, "installed_apps", None)
    if f:
        installed_apps = f()
    else:
        installed_apps = []
        for app in os.listdir("/"):
            if "." in app or app == "LICENSE": continue
            try:
                if "__init__.py" in os.listdir("/" + app): installed_apps.append(app)
            except OSError: pass
    return installed_apps if len(installed_apps) else ["No apps found"]

def _menu_position(m):
    # Where the entry shown (m[0]) is in the list as it was made: the apps, "Restart", "WiFi setup",
    # then "Unpair all" if it is there. The list is turned as the button steps through it, so "WiFi setup" tells how far.
    try: return (len(m) - 1 - (UNPAIR_ENTRY in m) - m.index(SETUP_ENTRY)) % len(m)
    except Exception: return 0

def show_first_app():
    m = _menu()
    # (getattr: after a system update that was cut off, lib/load_screen.py can be older than this file)
    _dots = getattr(load_screen, "position_dots", None)
    pprint(m[0], line=-1, color="orange", clear=True, _refresh=not _dots)
    if _dots: _dots(_menu_position(m), len(m), _refresh=True)

def render_home_screen():
    # Single place that draws the persistent LED screen -- other functions
    # call this instead of drawing their own version. Rows 1-2 are the logo,
    # rows 3-5 the home screen (row 5 is the app name, see show_first_app).
    clearscreen(lines=True)
    if setup_open and wifi.radio.ap_active:
        # "WiFi setup" is open: the instructions take the whole display
        load_screen.window.fill(0)
        wlan.show_setup_on_led()
        wlan.show_status_on_led()
        return
    logo_static()  # clearscreen(lines=True) above also wiped the logo -- redraw it
    if wifi.radio.connected:
        # Always the address the network gave the board: that is the one to open from now on,
        # also while a phone is still joined to the board's own network (192.168.4.1).
        _ip = wifi.radio.ipv4_address
        _wifi_address = f"IP: {_ip}" if _ip else "OFFLINE"
    else:
        _wifi_address = "No WiFi"
    pprint(_wifi_address, line=2)
    # A failed save (wlan.STATUS) is shown on the web page, not here.
    pprint("Select app:", line=3)
    show_first_app()
def next_program_in_list(run=False):
    m = _menu()
    if run:
        if m[0] == SETUP_ENTRY: open_setup()
        elif m[0] == RESTART_ENTRY: restart_board()
        elif m[0] == UNPAIR_ENTRY: unpair_all()
        else: load_settings.app_running = m[0]
        return
    print(m)
    old = m[0]
    m.append(m.pop(0))
    # the dot of the new entry lights first, then its name rolls in
    if not hasattr(load_screen, "roll_line"):       # (an older lib/load_screen.py, see show_first_app)
        scroll_line(m[0], color="orange")
        return
    load_screen.position_dots(_menu_position(m), len(m))
    load_screen.roll_line(m[0], old, color="orange")

def check_for_button_next_program():
    global screensaver
    # A system update was installed (lib/web_interface.py, install_app): the page has its
    # answer by now, so restart to run the new files.
    if getattr(load_settings, "restart_pending", False): restart_board()
    if _updater: _updater.tick()      # updates the phone app handed over (lib/updater.py)
    b = check_if_button_pressed()
    if setup_open:
        # "WiFi setup" is open: a hold leaves it, a short press does nothing
        if b == 2: close_setup()
        screensaver = time.monotonic()
    elif b == 1: next_program_in_list()
    elif b == 2: next_program_in_list(run=True)
    if load_settings.app_running: 
        load_settings.app_running = initialize_app()
        screensaver = time.monotonic()

autostart = settings["autostart"]
screensaver_app = settings.get("screensaver", "starcloud")
wifi.radio.tx_power = float(settings["wifi_power"])

# The display on/off schedule (lib/screen_schedule.py): its clock is looked at after every
# ampule.listen(), through patches.py.
screen_schedule = None
try:
    import screen_schedule
    patches.schedule = screen_schedule
except Exception as e: print("screen_schedule:", e)
# The daily check-in with MatrixBOX (lib/checkin.py), looked at the same way.
try:
    import checkin
    patches.checkin = checkin
except Exception as e: print("checkin:", e)

try:
    from web_interface import *
    import wlan
except Exception as _cut:
    # A file that was cut off in a way finish_update.needed() does not see: fetch what is not whole
    try:
        if finish_update: finish_update.run("the web pages do not load (" + str(_cut) + ")")
    except Exception as e: print("finish_update:", e)
    raise
_pair_poll = None
try:
    import app_settings       # apps and their settings as data, for the phone app (lib/app_settings.py)
    _pair_poll = getattr(app_settings, "poll", None)
except Exception as e: print("app_settings:", e)
_updater = None
try:
    import updater as _updater  # updates the board carries out by itself, for the phone app
    # Updates left halfway (the system's restart, a power cut) go on before any app starts.
    if _updater.busy(): autostart = False
except Exception as e: print("updater:", e)
try: import ble_setup          # Bluetooth setup (draft), see lib/ble_setup.py
except Exception as e:
    print("ble_setup:", e)
    ble_setup = None
wlan.connect_to_network()
# No WiFi at the start, in a start from boot.py (system 1.090: no USB). This run ends here, and
# boot.py with it; CircuitPython then starts this file again, with USB, as every start was up to
# 1.089. "WiFi over USB cable" on matrixbox.app/setup gives a board its network through the
# serial console, and a board without WiFi is the one that needs it. From 1.090 to 1.094 that
# page could not reach any board: a normal start had no USB, and a start with the button held
# cannot save the network.
# (_code is boot.py's own name: it is there only in a start from boot.py, so this happens once.)
if not wifi.radio.connected and globals().get("_code"): raise SystemExit
# A board that starts without WiFi and without an app of its own opens "WiFi setup" by itself.
if not wifi.radio.connected and not autostart: setup_open = True

while 1:
    print("Entered main loop")
    while not wifi.radio.connected and not wifi.radio.ap_active:
        check_network_again_timer = time.monotonic()
        wlan.start_hotspot()
    
    while wifi.radio.ap_active and not wifi.radio.connected: 
        ampule.listen(socket)
        wlan.setup_tick(setup_open)
        if ble_setup: ble_setup.poll()
        if autostart:
            print(ampule.listen(socket))
            load_settings.app_running = autostart
        check_for_button_next_program()
        if time.monotonic() > check_network_again_timer + 10 and not (ble_setup and ble_setup.connected()) and not wlan.retries_paused(setup_open):
            print("Attempting... " + str(wifi.radio.tx_power))
            wifi.radio.tx_power += 1
            if wifi.radio.tx_power == 21: wifi.radio.tx_power = 18
            check_network_again_timer = wlan.connect_to_network(timeout=3, silent=True)
            if setup_open: wlan.show_status_on_led()  # the bottom row of the setup instructions
        if wifi.radio.connected and not settings.get("keep_setup_network", 1): wifi.radio.stop_ap()
        
    while wifi.radio.connected or wifi.radio.ap_active:
        if wifi.radio.connected: setup_open = False        # WiFi is there: back to the start page
        settings["wifi_power"] = wifi.radio.tx_power
        if settings.get("keep_setup_network", 1) and not wifi.radio.ap_active: wlan.start_hotspot()
        render_home_screen()
        while wifi.radio.connected:# or wifi.radio.ap_active:
            if autostart:
                print(ampule.listen(socket))
                load_settings.app_running = autostart
            elif not load_settings.app_running: ampule.listen(socket)
            check_for_button_next_program()
            if ble_setup: ble_setup.poll()
            if _pair_poll: _pair_poll()      # a pairing code on the display (lib/app_settings.py)
            wlan.home_tick()                 # the board's name, shown in turn with the address
            wlan.setup_tick(setup_open)
            wlan.close_setup_network(setup_open)   # after setup on a new network (wlan.connect_to_network)

            _inst = sys.modules.get("installer")
            if load_settings.led_off or (_updater and _updater.busy()) or (screen_schedule and screen_schedule.dark()) or (_inst and _inst.staged_busy()):
                # Screen off, updating, or an install between its download and its write (the
                # screensaver took the write request and nothing was installed): no screensaver
                screensaver = time.monotonic()
            # A schedule's app for the hours now comes back in place of the screensaver
            _saver = (screen_schedule and screen_schedule.app()) or screensaver_app
            if _saver and time.monotonic() > screensaver + 60:
                try: load_settings.app_running = _saver
                except Exception as e: pprint(e)
                screensaver = time.monotonic()
        # WiFi was lost. Back to the top, to the loop that answers the setup network and
        # Bluetooth and tries the network again. (Staying here redrew the screen without
        # pause, which showed as flashing, and nothing was answered.)
        if not wifi.radio.connected:
            _menu(setup_first=True)                # "WiFi setup" is the entry at hand
            render_home_screen()
            check_network_again_timer = time.monotonic()
            break
