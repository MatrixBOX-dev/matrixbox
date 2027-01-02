#from fetch_data import fetch
#from load_settings import savesettings
from __main__ import *
import __main__
from web_components import checkbox, save_button, password_field, icon, LOGO, LOGO_AGAIN
import storage
from system_css import css
import installer
from js_code import _WIFI_NAV_JS, _THEME_JS, DOWNLOAD_JS_0, DOWNLOAD_JS_0A, DOWNLOAD_JS_1, DOWNLOAD_JS_2, DOWNLOAD_JS_3, DOWNLOAD_JS_4, SHELL_JS
from installer import (stage_install, commit_install, _THIRD_PARTY_APPS_API, _THIRD_PARTY_APPS_RAW, _fmt_size, _back_to_home_screen, _bootstrapper_urls, _cache_fresh, _catalog_from_paths, _draw_progress, _free_space, _get_third_party_apps, _repo_api_base, _space_needed, _store_api_url, APPS_API_URL, apps_base, repo_base, _third_party_app_metadata, _third_party_bootstrapper_urls, _total_space, get_updates, install_app)
try: _BOOT_ID = "".join(["%02x" % x for x in os.urandom(4)])
except Exception: _BOOT_ID = str(time.monotonic_ns())
#from main import connect_to_network
#import __main__
#print(dir(__main__))

# The round MatrixBOX mark (black LED-matrix disc, glowing orange M), drawn compactly: dots are zero-length round strokes.
_FAVICON_SVG = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 80 86.325"><defs><filter id="s2g" x="-30%" y="-60%" width="160%" height="220%"><feGaussianBlur stdDeviation="3" result="b"/><feMerge><feMergeNode in="b"/><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge></filter></defs><rect x="47.6" y="0" width="20" height="16.1" rx="4.025" fill="#141414" stroke="#3a3a3a" stroke-width="1.5"/><g transform="translate(0,6.325)"><rect x="0.75" y="0.75" width="78.5" height="78.5" rx="15" fill="#141414" stroke="#3a3a3a" stroke-width="1.5"/><g transform="translate(5,5)"><circle cx="5" cy="5" r="3.6" fill="#2b2b2b"/><circle cx="5" cy="15" r="3.6" fill="#2b2b2b"/><circle cx="5" cy="25" r="3.6" fill="#2b2b2b"/><circle cx="5" cy="35" r="3.6" fill="#2b2b2b"/><circle cx="5" cy="45" r="3.6" fill="#2b2b2b"/><circle cx="5" cy="55" r="3.6" fill="#2b2b2b"/><circle cx="5" cy="65" r="3.6" fill="#2b2b2b"/><circle cx="15" cy="5" r="3.6" fill="#2b2b2b"/><circle cx="15" cy="65" r="3.6" fill="#2b2b2b"/><circle cx="25" cy="5" r="3.6" fill="#2b2b2b"/><circle cx="25" cy="15" r="3.6" fill="#2b2b2b"/><circle cx="25" cy="35" r="3.6" fill="#2b2b2b"/><circle cx="25" cy="45" r="3.6" fill="#2b2b2b"/><circle cx="25" cy="55" r="3.6" fill="#2b2b2b"/><circle cx="25" cy="65" r="3.6" fill="#2b2b2b"/><circle cx="35" cy="5" r="3.6" fill="#2b2b2b"/><circle cx="35" cy="15" r="3.6" fill="#2b2b2b"/><circle cx="35" cy="25" r="3.6" fill="#2b2b2b"/><circle cx="35" cy="45" r="3.6" fill="#2b2b2b"/><circle cx="35" cy="55" r="3.6" fill="#2b2b2b"/><circle cx="35" cy="65" r="3.6" fill="#2b2b2b"/><circle cx="45" cy="5" r="3.6" fill="#2b2b2b"/><circle cx="45" cy="15" r="3.6" fill="#2b2b2b"/><circle cx="45" cy="35" r="3.6" fill="#2b2b2b"/><circle cx="45" cy="45" r="3.6" fill="#2b2b2b"/><circle cx="45" cy="55" r="3.6" fill="#2b2b2b"/><circle cx="45" cy="65" r="3.6" fill="#2b2b2b"/><circle cx="55" cy="5" r="3.6" fill="#2b2b2b"/><circle cx="55" cy="65" r="3.6" fill="#2b2b2b"/><circle cx="65" cy="5" r="3.6" fill="#2b2b2b"/><circle cx="65" cy="15" r="3.6" fill="#2b2b2b"/><circle cx="65" cy="25" r="3.6" fill="#2b2b2b"/><circle cx="65" cy="35" r="3.6" fill="#2b2b2b"/><circle cx="65" cy="45" r="3.6" fill="#2b2b2b"/><circle cx="65" cy="55" r="3.6" fill="#2b2b2b"/><circle cx="65" cy="65" r="3.6" fill="#2b2b2b"/><g filter="url(#s2g)"><circle cx="15" cy="25" r="4.4" fill="#ff8a1f"/><circle cx="55" cy="55" r="4.4" fill="#ff8a1f"/><circle cx="15" cy="55" r="4.4" fill="#ff8a1f"/><circle cx="15" cy="15" r="4.4" fill="#ff8a1f"/><circle cx="55" cy="45" r="4.4" fill="#ff8a1f"/><circle cx="55" cy="15" r="4.4" fill="#ff8a1f"/><circle cx="45" cy="25" r="4.4" fill="#ff8a1f"/><circle cx="15" cy="45" r="4.4" fill="#ff8a1f"/><circle cx="35" cy="35" r="4.4" fill="#ff8a1f"/><circle cx="25" cy="25" r="4.4" fill="#ff8a1f"/><circle cx="55" cy="35" r="4.4" fill="#ff8a1f"/><circle cx="15" cy="35" r="4.4" fill="#ff8a1f"/><circle cx="55" cy="25" r="4.4" fill="#ff8a1f"/></g></g></g></svg>'
exitbutton = """<html><head><meta charset="UTF-8"><meta name="viewport" content="width=device-width,initial-scale=1.0"><link rel="icon" type="image/svg+xml" href="/system/favicon.svg?v=4"><style>body{background:#e9e9e9;color:#121212;font-family:system-ui,sans-serif;display:flex;flex-direction:column;align-items:center;justify-content:center;min-height:100vh;gap:16px;margin:0}a.xbtn{display:inline-flex;align-items:center;gap:8px;padding:12px 28px;border-radius:10px;background:linear-gradient(135deg,#e03c3c,#ff6060);color:#fff;font-weight:700;font-size:.95rem;text-decoration:none;box-shadow:0 2px 14px rgba(224,60,60,.35)}.lbl{color:#6b6b6b;font-size:.75rem;text-transform:uppercase;letter-spacing:1.5px}</style></head><body><p class="lbl">App Running</p><a class="xbtn" href="/exit">&#x2715; Exit App</a>"""
backbutton = """<a class="back-btn" href="../">&#8592; Back</a>"""
bootloaderbutton = """<button class="btn btn-danger" onclick="if(confirm('Enter bootloader mode?'))fetch('/bootloader',{method:'POST'})">&#x26A1; Bootloader</button>"""
unlock = """<button type="button" class="btn btn-full btn-warning" onclick="fetch('/system/settings?unlock=true', {method: 'POST'})">""" + icon("unlock") + """Unlock disk</button>"""
# -- LED on/off toggle ---------------------------------------------------------
_schedule = sys.modules.get("screen_schedule")     # the display on/off schedule (main.py loads it first)
_checkin = sys.modules.get("checkin")              # the daily check-in and the e-mail address (main.py loads it first)
# The state lives in load_settings so clearscreen(), the file manager and apps can
# respect it. The system does the switching, the same way in every app.
def _led_is_off():
    if _schedule and _schedule.dark(): return True     # off hours of the display schedule
    return load_settings.led_off

def _led_toggle():
    # During the off hours of the display schedule the switch turns the display on until the
    # next off time, like a press on the button (lib/screen_schedule.py).
    if _schedule and _schedule.wake(): return False
    # A message on the display (lib/message.py) goes first: the switch works on the app's picture
    try:
        _m = sys.modules.get("message")
        if _m: _m.clear(False)
    except Exception as e: print("message:", e)
    # An app that has hidden its picture by itself: a press shows it
    if not load_settings.led_off and load_settings.wake_app(): return False
    load_settings.led_off = not load_settings.led_off
    load_screen.display.root_group.hidden = load_settings.led_off
    load_screen.display.refresh()
    # The panel itself too: an app that puts up a new picture (Stocks, News) would light it again
    if _schedule: _schedule.panel()
    if not load_settings.led_off: load_settings.wake_app()
    return load_settings.led_off

def _get_installed_apps():
    return load_settings.installed_apps()

def _app_ver(path):
    return load_settings.newest_version(path)

def _app_ver_data(path):
    version = load_settings.newest_version(path)
    if not version:
        return {}

    try:
        with open(path.rstrip("/") + "/v" + version) as fh:
            return json.loads(fh.read())
    except: pass
    return {}

def _dir_size(path):
    total = 0
    try:
        for f in os.listdir(path):
            fp = path + "/" + f
            try:
                s = os.stat(fp)
                if s[0] & 0x4000:  # directory
                    total += _dir_size(fp)
                else:
                    total += s[6]
            except: pass
    except: pass
    return total


# Icon buttons on the Apps page: the icon alone on a computer (the word shows on hover), the icon
# and the word on a phone, which has no hover (CSS .ibtn in system_css.py).
# (the icons themselves: web_components.ICONS)
def _ibtn_inner(label):
    return icon(label.lower().replace(" ", "_")) + '<span class="ib-t">' + label.replace("Run online", "Online") + '</span>'
def _ibtn_attrs(label):
    return ' title="' + label + '" aria-label="' + label + '" data-tip="' + label + '"'

def _run_button_html(app):
    # (when another app is running it is closed first: only the start page takes "run")
    return '<button class="btn btn-sm ibtn"' + _ibtn_attrs("Run") + ' onclick="run' + app + '()">' + _ibtn_inner("Run") + """</button>
<script>function run"""+app+"""() {
    function go(){fetch("/?run="""+app+"""", { method: "GET" }).then(() => {
        setTimeout(() => { window.location.href = "/"; }, 10);
    });}
    if(window._whenHome)_whenHome(go,go);else go();}</script>"""

_ONLINE_INIT = """# Runs online: the app's files are fetched from the repository and run from RAM (nothing is installed).
from __main__ import *
ampule.routes.clear()
import gc, io
_name = "APPNAME"
_base = BASEURL
_names = FILELIST
_files = {}
for _n in _names:
    _r = requests.get(_base + _name + "/" + _n, timeout=10)
    if _r.status_code != 200:
        _status = _r.status_code
        _r.close()
        raise OSError("download failed: " + _n + " (http " + str(_status) + ")")
    _files[_n] = _r.content
    _r.close()
gc.collect()
_real_open = open
def _open(path, mode="r", *a, **k):
    # reads of the app's own files come from RAM; other files (its settings) go to the folder
    _p = path[2:] if path.startswith("./") else path
    if _p in _files and not ("w" in mode or "a" in mode or "+" in mode or "x" in mode):
        if "b" in mode: return io.BytesIO(_files[_p])
        return io.StringIO(_files[_p].decode("utf-8"))
    return _real_open(path, mode, *a, **k)
_ns = {"__name__": "online_" + _name, "open": _open}
# The app's own __init__.py runs as it does when installed (main.py imports it): it may set the display's
# bit depth before code.py loads, and restore it after. Its "import code" loads code.py from RAM, into _ns.
_ran = []
def _load_code():
    _ran.append(True)
    exec(compile(_files["code.py"].decode("utf-8"), _name + "/code.py", "exec"), _ns)
_ns["_load_code"] = _load_code
_init = _files["__init__.py"].decode("utf-8").replace("\\r", "").replace("import code\\n", "_load_code()\\n", 1) if "__init__.py" in _files else ""
if _init: exec(compile(_init, _name + "/__init__.py", "exec"), _ns)
if not _ran: _load_code()
"""

def _can_run_online(app):
    # An app with helper modules (any .py besides code.py) cannot run from RAM: a sibling module
    # cannot be imported there on this firmware. Such an app is only offered for install.
    names = (installer.get_updates() or {}).get(app, [])
    return not any(f.endswith(".py") and f not in ("code.py", "__init__.py") for f in names)

def _make_online_app(app):
    # "Run online": a folder with a stub __init__.py. The stub fetches the app's files when it starts.
    # An installed app (its own __init__.py, not a stub) is never overwritten.
    if not app or "/" in app or "." in app or app.startswith("lib"): return
    if not _can_run_online(app):
        load_settings.notify(app + " has helper files: install it instead", "error")
        return
    names = list((installer.get_updates() or {}).get(app, []))   # with __init__.py: the stub runs it, see _ONLINE_INIT
    if "code.py" not in names:
        load_settings.notify(app + " is not in the repository", "error")
        return
    stub = _ONLINE_INIT.replace("APPNAME", app).replace("BASEURL", repr(installer.apps_base())).replace("FILELIST", repr(names))
    _dir = load_settings.app_dir(app)
    load_settings.make_dirs(_dir)
    try:
        with open(_dir + "/__init__.py") as f: old = f.read()
    except OSError:
        old = None
    # only a stub (made here before) is rewritten; an installed app's __init__.py is left alone
    if old is not None and (old == stub or not old.startswith("# Runs online:")): return
    with open(_dir + "/__init__.py", "w") as f:
        f.write(stub)

def _online_button_html(app):
    # A play button next to Install: runs the app without installing it (see _make_online_app).
    # Outlined, with a cloud: it is not the same as Run (the app is fetched, not installed).
    return '<button class="btn btn-sm btn-ghost ibtn" style="flex-shrink:0;margin-left:8px"' + _ibtn_attrs("Run online") + ' onclick="runonline' + app + '()">' + _ibtn_inner("Run online") + """</button>
<script>function runonline"""+app+"""() {
    function go(){fetch("/?online="""+app+"""", { method: "POST" }).then(() => {
        fetch("/?run="""+app+"""", { method: "GET" }).then(() => {
            setTimeout(() => { window.location.href = "/"; }, 10);
        });
    });}
    if(window._whenHome)_whenHome(go,go);else go();}</script>"""

def _power_item():
    """Advanced settings: what the power check found (lib/power_guard.py), S3-Zero boards only."""
    try:
        import power_guard
        if not power_guard.applies(): return ""
        st = power_guard.read_state() or {}
    except Exception:
        return ""
    status = st.get("status")
    if status == "full":
        text = "Checked: the LEDs have their own power, the whole screen can light up."
    elif status == "limited":
        text = ("Checked: the LEDs get their power through the controller (older wiring). The board's own bright screens "
                "are dimmed so the board does not restart. Apps are not dimmed.")
    elif getattr(__main__.load_screen, "_power_budget", None):
        text = ("Not checked. Until then the board's own bright screens are dimmed, so the board does not restart if its LEDs get "
                "their power through the controller. Run the power check to find out how bright this board can be.")
    else:
        text = "Not checked. If the board restarts on bright screens, run the power check."
    label = "Check again" if status in ("full", "limited") else "Run power check"
    return ('<label>Power</label><div class="field-help">' + text + ' The check restarts the board and lights more and more '
        'of the screen for up to a minute and a half; a board with older wiring restarts once more on its own. '
        'Check again after the board has got a power cable of its own or another power supply.</div>'
        '<button type="button" class="btn btn-sm" onclick="if(confirm(\'Restart the board and check its power? This takes up to two minutes.\'))'
        '{var z=function(){};fetch(\'/system/power_check\',{method:\'POST\'}).then(function(){fetch(\'/system/reset\',{method:\'POST\'}).then(z,z);_waitRestart()},z)}">'
        + label + '</button>')

def _brightness():
    """(the step now, the top step of this board), lib/brightness.py."""
    try:
        br = sys.modules["brightness"]
        return min(br.step, br.cap), br.cap
    except Exception:
        return 5, 5

def _brightness_slider(ident):
    cur, top = _brightness()
    return ('<span class="range-wrap bright-wrap"><input type="range" id="' + ident + '" autocomplete="off" min="1" max="' + str(top) + '" step="1" value="' + str(cur) + '" '
            'aria-label="Brightness" oninput="this.nextElementSibling.textContent=this.value" '
            'onchange="var v=this.value;document.querySelectorAll(\'.bright-wrap input\').forEach(function(e){e.value=v;e.nextElementSibling.textContent=v});'
            'fetch(\'/system/brightness?v=\'+v,{method:\'POST\'})">'
            '<span class="range-val">' + str(cur) + '</span></span>')

def _brightness_item():
    """Settings: the brightness of the display, in every app."""
    cur, top = _brightness()
    text = "How bright the display is, in every app and on the start screen. Also under the bulb at the top of every page."
    if top < 5:
        text += (" This board's LEDs get their power through the controller, so the bar ends at " + str(top) +
                 " of 5: brighter than that and the board can lose power and restart.")
    return '<label>Brightness</label>' + _brightness_slider("bright_set") + '<div class="field-help">' + text + '</div>'

def textbox(settings):
    """Builds settings fields as (main_html, app_html, adv_html) -- one
    group per card: plain settings, app behavior, and collapsed Advanced."""
    slider_cfg = {
        "width": {"min": 64, "max": 640, "step": 64},
        "height": {"min": 32, "max": 320, "step": 32},
    }
    hidden_keys = {"ai_provider", "ai_key", "ai_model", "repository_file", "dark_mode", "keep_setup_network"}
    # These settings the page explains, so they are not built in the loop below.
    explained = {"ble_setup", "enable_button"}
    # ssid/password/wifi_power/channel live in their own WiFi card
    # (wlan.config_card()) and rotation in the Quick Actions card
    # (_quick_actions_card()) -- none of them belong in this generic form.
    config_card_keys = {"ssid", "password", "wifi_power", "channel"}
    # Panel hardware -- normally auto-detected, grouped in Advanced with a warning.
    hardware_order = ["width", "height", "tiles", "color_correct", "power"]
    other_advanced_order = ["repository_url", "enable_button"]
    advanced_keys = set(hardware_order) | set(other_advanced_order)
    app_group = []
    main_html = ""
    adv_items = {}
    for setting in settings:
        if setting in hidden_keys: continue
        if setting in config_card_keys: continue
        if setting == "rotation": continue
        if setting in explained: continue
        if setting == "brightness": continue      # (_brightness_item(), below)
        print("Setting: ", setting)
        val = settings[setting]
        is_adv = setting in advanced_keys
        chunk = ""
        if setting == "autostart":
            apps = _get_installed_apps()
            disabled = "" if val else "disabled"
            opts = ""
            for a in apps:
                sel = "selected" if str(val) == a else ""
                opts += f'<option value="{a}" {sel}>{a}</option>'
            chunk = f"""<label>{setting}</label>
{checkbox("as_chk", val, "Enable autostart", onchange="var s=document.getElementById('as_sel');var h=document.getElementById('autostart');s.disabled=!this.checked;if(!this.checked){{s.value='';h.value='';}}")}
<input type="hidden" id="autostart" name="autostart" value="{val if val else ''}">
<select id="as_sel" {disabled} onchange="document.getElementById('autostart').value=this.value"><option value="">-- none --</option>{opts}</select>"""
        elif setting == "screensaver":
            apps = _get_installed_apps()
            disabled = "" if val else "disabled"
            opts = ""
            for a in apps:
                sel = "selected" if str(val) == a else ""
                opts += f'<option value="{a}" {sel}>{a}</option>'
            chunk = f"""<label>{setting}</label>
{checkbox("ss_chk", val, "Enable screensaver", onchange="var s=document.getElementById('ss_sel');var h=document.getElementById('screensaver');s.disabled=!this.checked;if(!this.checked){{s.value='';h.value='';}}")}
<input type="hidden" id="screensaver" name="screensaver" value="{val if val else ''}">
<select id="ss_sel" {disabled} onchange="document.getElementById('screensaver').value=this.value"><option value="">-- none --</option>{opts}</select>"""
        elif setting in slider_cfg:
            c = slider_cfg[setting]
            try: cur = int(float(val))
            except: cur = c["min"]
            chunk = f"""<label>{setting}</label>
<div class="range-wrap">
<input type="range" id="{setting}" name="{setting}" min="{c['min']}" max="{c['max']}" step="{c['step']}" value="{cur}" oninput="document.getElementById('v_{setting}').textContent=this.value">
<span class="range-val" id="v_{setting}">{cur}</span>
</div>"""
        elif setting == "color_correct":
            _on = str(val).lower() not in ("false", "0", "", "none")
            chunk = '<label>Color correct</label>' + checkbox("color_correct", _on, "Swap G/B LED pins", onchange="fetch('/system/color_correct?v='+this.checked,{method:'POST'})")
        else:
            chunk = f"""<label for="{setting}">{setting}</label>
<input type="text" id="{setting}" name="{setting}" placeholder="{str(val)}">"""
        if is_adv:
            adv_items[setting] = chunk
        elif setting in ("autostart", "screensaver"):
            # Autostart first, then the screensaver (the settings have no fixed order on the board).
            app_group.insert(0 if setting == "autostart" else len(app_group), chunk)
        else:
            main_html += chunk
    app_html = "".join(app_group)
    main_html = _brightness_item() + main_html
    if "color_correct" not in adv_items:
        _cv = settings.get("color_correct", False)
        _on = str(_cv).lower() not in ("false", "0", "", "none")
        adv_items["color_correct"] = '<label>Color correct</label>' + checkbox("color_correct", _on, "Swap G/B LED pins", onchange="fetch('/system/color_correct?v='+this.checked,{method:'POST'})")
    _pw = _power_item()
    if _pw: adv_items["power"] = _pw
    _eb = settings.get("enable_button", 1)
    _on = str(_eb).lower() not in ("false", "0", "", "none")
    adv_items["enable_button"] = ('<label>Button on the device</label>'
        + checkbox("enable_button", _on, "Use the button", name="enable_button", zero_fallback=True,
                   onchange="document.getElementById('eb_warn').style.display=this.checked?'none':'block'")
        + '<div class="field-help">In an app, a short press on the button switches the display off and on, and holding '
          'it closes the app. In some apps two quick presses show the next view. On the start screen it chooses the app and opens WiFi setup. Turn it off where people can reach the board, for example in a shop or a waiting room, '
          'so nobody switches it off or changes it by accident.</div>'
        + '<div class="field-warn" id="eb_warn"' + ('' if not _on else ' style="display:none"') + '>'
          'With the button off, pressing or holding it does nothing in any app or on the start screen. The display can then '
          'only be controlled from this web page, so keep the address of the board at hand. (Holding it while the board '
          'powers on still unlocks the drive for USB.)</div>')
    # Bluetooth setup (lib/ble_setup.py): always on while the board has no WiFi; this keeps it on afterwards too.
    _bl = str(settings.get("ble_setup", 0)).lower() not in ("false", "0", "", "none")
    main_html += ('<label>Bluetooth setup</label>'
        + checkbox("ble_setup", _bl, "Keep Bluetooth setup on", name="ble_setup", zero_fallback=True)
        + '<div class="field-help">With Bluetooth setup a phone or computer can give the board a WiFi network over Bluetooth, '
          'from matrixbox.app/bt, without joining the board\'s own setup network. It is always on while the board has no WiFi. '
          'Turn this on to keep it available on the start screen after the board is connected, for example to move it to '
          'another network later. It is never on while an app runs.</div>')
    # The board's own setup network: switches at once (lib/wlan.py, /system/wifi/ap_toggle).
    _ks = str(settings.get("keep_setup_network", 1)).lower() not in ("false", "0", "", "none")
    main_html += ('<label>Setup network</label>'
        + checkbox("ap_chk", _ks, "Keep setup network on",
                   onchange="var c=this;fetch('/system/wifi/ap_toggle',{redirect:'manual'}).catch(function(){c.checked=!c.checked})")
        + '<div class="field-help">The board has its own WiFi network for setup: join it and browse to 192.168.4.1. '
          'It is always on while the board has no WiFi. Turn this on to keep it on after the board has joined your WiFi, '
          'so you can still reach the board there if your network changes. Turn it off to keep the WiFi around the board '
          'tidy and the setup network out of sight. This switches at once.</div>')
    hardware_html = "".join(adv_items[k] for k in hardware_order if k in adv_items)
    other_html = "".join(adv_items[k] for k in other_advanced_order if k in adv_items)
    adv_html = hardware_html + other_html
    if adv_html:
        # First thing shown on expanding, not buried after the fields it warns about.
        adv_html = ('<div style="font-size:.75rem;color:var(--muted);margin-bottom:10px">'
            "Panel size and color order are normally auto-detected on first boot "
            "&mdash; only change these if you know what you're doing.</div>") + adv_html
    return main_html, app_html, adv_html



def _ver_changes(data, ver):
    """[(version, [changes])] of every version up to `ver`, newest first."""
    try: hi = float(ver)
    except ValueError: hi = None
    found = []
    for k in data:
        if k[:1] == "v" and isinstance(data[k], list) and data[k]:
            try: f = float(k[1:])
            except ValueError: continue
            if hi is None or f <= hi: found.append((f, k))
    found.sort()
    return [(k[1:], data[k]) for f, k in reversed(found)]

def _ver_detail_html(data, ver, since="", history=True):
    # history=False (the Apps list, since system 1.100): only the versions that are shown open are
    # made here. The earlier ones, folded away, are added by the page, which reads the version
    # file itself (_sdApply). Made on the board, the system's whole history was 48 KB of the
    # list's 74 KB, and building a page that size could take the memory https needs.
    html = ""
    desc = data.get("description", "")
    if desc:
        html += '<div style="font-size:.75rem;color:var(--muted);margin-top:3px">' + desc + '</div>'
    versions = _ver_changes(data, ver)
    # Shown: every version an update waiting brings (newer than `since`), else only the newest.
    # The older ones fold away so a long history stays short.
    shown = 1
    if since:
        try: shown = max(1, len([1 for _v, _c in versions if float(_v) > float(since)]))
        except ValueError: pass
    if not history: versions = versions[:shown]
    # Each version is folded: a click on its number opens what changed in it.
    notes = ['<details class="ver-notes"><summary class="ver-label" title="What changed">v' + _v + '<span class="caret">&#x25BE;</span></summary><ul>' + "".join(["<li>" + c + "</li>" for c in changes]) + "</ul></details>"
             for _v, changes in versions]
    html += "".join(notes[:shown])
    folded = len(notes) - shown
    if folded > 0:
        label = "1 earlier version" if folded == 1 else str(folded) + " earlier versions"
        html += ('<details class="ver-more"><summary><span class="caret">&#x25BE;</span>' + label + '</summary>'
                 + "".join(notes[shown:]) + '</details>')
    return html

def _app_icon_html(vd):
    """Renders an app's icon as emoji, base64 raster image, or inline SVG --
    shared by list_available_apps() (first-party) and _f_third_party() (3rd
    party), which both receive the same {emoji, icon} metadata shape."""
    return ''   # the Apps list shows names only (3 Dec 2026); the code below is kept for when icons return
    emoji = vd.get('emoji', '')
    if emoji:
        return f'<span style="font-size:.95rem;margin-right:5px;flex-shrink:0">{emoji}</span>'
    icon = vd.get('icon', 0)
    if not (isinstance(icon, str) and icon):
        return ''
    if icon[:1] == '<':
        return ('<div style="width:20px;height:20px;flex-shrink:0;margin-right:6px;border-radius:4px;overflow:hidden">'
                + icon.replace('<svg ', '<svg width="100%" height="100%" ', 1) + '</div>')
    mime = 'image/jpeg' if icon[:4] == '/9j/' else 'image/png'
    return ('<img src="data:' + mime + ';base64,' + icon
            + '" width="20" height="20" style="width:20px;height:20px;border-radius:4px;'
              'object-fit:cover;flex-shrink:0;margin-right:6px;vertical-align:middle">')

def _app_row(dir, remote_vers):
    # One row of the Apps page: an installed app (version, Update or Reinstall, delete) or one only in the store.
    r_ver = remote_vers.get(dir, "")
    if load_settings.is_installed(dir):
        _path = load_settings.app_dir(dir)
        sz = _fmt_size(_dir_size(_path))
        l_ver = _app_ver(_path)
        ver_info = 'v' + l_ver if l_ver else sz
        if r_ver and l_ver and r_ver != l_ver:
            ver_info += ' &#x2192; v' + r_ver
            upd_btn = '<button class="btn btn-sm ibtn btn-update"' + _ibtn_attrs("Update") + ' onclick="install'+dir+'(event)">' + _ibtn_inner("Update") + '</button>'
        else:
            upd_btn = '<button class="btn btn-sm btn-warning ibtn"' + _ibtn_attrs("Reinstall") + ' onclick="install'+dir+'(event)">' + _ibtn_inner("Reinstall") + '</button>'
        _vd = getattr(load_settings, 'remote_ver_data', {}).get(dir, {}) or _app_ver_data(_path)
        # an update is waiting: show what the new version brings (every version after the installed one)
        _upd = bool(r_ver and l_ver and r_ver != l_ver)
        _show, _since = (r_ver, l_ver) if _upd else (l_ver or r_ver, "")
        _vdh = _ver_detail_html(_vd, _show, _since, False)
        _vn = f'v{l_ver}' if l_ver else ''
        _vn_span = f'<span style="font-size:.75rem;color:var(--accent);font-weight:600;margin-left:6px">{_vn}</span>' if _vn else ''
        _upd_note = f'<div style="font-size:.7rem;color:var(--accent);margin-top:1px">&#x2192; v{r_ver} available</div>' if (r_ver and l_ver and r_ver != l_ver) else ''
        _icon_html = '<span id="ic-' + dir + '" style="display:contents">' + _app_icon_html(_vd) + '</span>'
        _vrow = f'<div><span class="download-name">{dir}</span>{_vn_span}</div><div style="font-size:.7rem;color:var(--muted);margin-top:1px">{sz}</div>{_upd_note}'
        return f'<div class="download-item" style="flex-direction:column;align-items:stretch"><div style="display:flex;align-items:flex-start;justify-content:space-between"><div style="display:flex;min-width:0;flex:1">{_icon_html}<div style="min-width:0">{_vrow}</div></div><div style="display:flex;gap:6px;flex-shrink:0;margin-left:8px">' + _run_button_html(dir) + upd_btn + """<button class="btn btn-sm" style="background:#000;color:#fff;padding:7px 9px;box-shadow:none" onclick="if(confirm('Delete """+dir+"""?'))del"""+dir+"""(event)">&#x2715;</button>
<script>function install"""+dir+"""(e){_busyWait("/?install="""+dir+"""",e.currentTarget)}
function del"""+dir+"""(e){_busyWait("/?delete="""+dir+"""",e.currentTarget)}</script></div></div>""" + '<div id="dt-' + dir + '" data-ver="' + _show + '" data-from="' + _since + '">' + _vdh + '</div></div>'
    else:
        _vd = getattr(load_settings, 'remote_ver_data', {}).get(dir, {})
        _vdh = _ver_detail_html(_vd, r_ver, "", False)
        _vn_span = f'<span style="font-size:.75rem;color:var(--accent);font-weight:600;margin-left:6px">v{r_ver}</span>' if r_ver else ''
        _icon_html = '<span id="ic-' + dir + '" style="display:contents">' + _app_icon_html(_vd) + '</span>'
        _vrow = f'<div><span class="download-name not-installed">{dir}</span>{_vn_span}</div>'
        return f'<div class="download-item" style="flex-direction:column;align-items:stretch"><div style="display:flex;align-items:flex-start;justify-content:space-between"><div style="display:flex;min-width:0;flex:1">{_icon_html}<div style="min-width:0">{_vrow}</div></div>' + (_online_button_html(dir) if _can_run_online(dir) else "") + '<button class="btn btn-sm btn-success ibtn" style="flex-shrink:0;margin-left:8px"' + _ibtn_attrs("Install") + ' onclick="install' + dir + '(event)">' + _ibtn_inner("Install") + """</button>
<script>function install"""+dir+"""(e){_busyWait("/?install="""+dir+"""",e.currentTarget)}</script></div>""" + '<div id="dt-' + dir + '" data-ver="' + r_ver + '">' + _vdh + '</div></div>'


def list_available_apps(apps):
    print("Apps: ", apps)
    load_settings.latest_available_apps = apps if apps is not None else {}
    if apps is None:
        return """<div style="text-align:center;padding:16px">
<p style="color:#ff7777;margin-bottom:12px">Store loading failed. Check your connection and try again.</p>
<button class="btn btn-sm btn-warning" onclick="_loadStore(true)">Try again</button>
</div>"""
    remote_vers = getattr(load_settings, 'remote_versions', {})
    sys_l = _app_ver("/") or _app_ver("lib")
    sys_r = remote_vers.get("/", "")
    sys_ver = 'v' + sys_l if sys_l else 'system'
    _sys_update = bool(sys_r and sys_l and sys_r != sys_l)
    if _sys_update:
        sys_ver += ' &#x2192; v' + sys_r
        sys_btn = '<button class="btn btn-sm ibtn btn-update"' + _ibtn_attrs("Update") + ' onclick="installsystem(event)">' + _ibtn_inner("Update") + '</button>'
    else:
        sys_btn = '<button class="btn btn-sm btn-warning ibtn"' + _ibtn_attrs("Reinstall") + ' onclick="installsystem(event)">' + _ibtn_inner("Reinstall") + '</button>'
    # What is new, under the row, as for the apps: with an update waiting the changes of every
    # version after the installed one, otherwise those of the installed version. The notes are
    # in the system's version file (v1.xxx in the top folder), fetched by the page like an app's.
    _rvd = getattr(load_settings, 'remote_ver_data', {})
    _sys_show = sys_r if _sys_update else (sys_l or sys_r)
    _sys_since = sys_l if _sys_update else ""
    _sys_vd = _rvd.get("system", {}) or _app_ver_data("/")
    applist = ('<div class="download-item" style="flex-direction:column;align-items:stretch"><div style="display:flex;align-items:flex-start;justify-content:space-between">'
               + '<div><span id="ic-system" style="display:contents"></span><span class="download-name">System</span><div style="font-size:.7rem;color:var(--accent);margin-top:2px">' + sys_ver + '</div>'
               + ('<div style="font-size:.7rem;color:var(--muted);margin-top:2px">' + _MACHINE + '</div>' if _MACHINE else '') + '</div>'
               + '<div style="flex-shrink:0;margin-left:8px">' + sys_btn + '</div>'
               + """<script>function installsystem(e){_busyWait("/?install=system",e.currentTarget)}</script></div>"""
               + '<div id="dt-system" data-ver="' + _sys_show + '" data-from="' + _sys_since + '">' + _ver_detail_html(_sys_vd, _sys_show, _sys_since, False) + '</div></div>')

    pending = []
    if sys_r and "system" not in _rvd: pending.append(["system", sys_r])
    for dir in apps:
        if dir == "/" or dir == "lib": continue
        r_ver = remote_vers.get(dir, "")
        if r_ver and dir not in _rvd: pending.append([dir, r_ver])

    # Under System: the installed apps A-Z, then the apps that are not installed A-Z.
    _here = load_settings.installed_apps()
    def _installed(d):
        return d in _here
    _names = sorted([d for d in apps if d not in ("/", "lib")], key=lambda d: d.lower())
    for dir in [d for d in _names if _installed(d)] + [d for d in _names if not _installed(d)]:
        applist += _app_row(dir, remote_vers)
    if pending:
        # in front of the list, so the last app stays the last element and gets no divider line
        applist = "<div id='sd-pending' hidden data-base='" + repo_base() + "' data-apps-base='" + apps_base() + "' data-apps='" + json.dumps(pending) + "'></div>" + applist
    return applist



def _rssi():
    try:
        ai = wifi.radio.ap_info
        return ai.rssi if ai else -100
    except:
        return -100

def _perf():
    free = gc.mem_free()
    alloc = gc.mem_alloc()
    total = free + alloc
    mem_pct = int(alloc * 100 // total) if total else 0
    return {"loop_ms": ampule.loop_time_ms(), "mem_pct": mem_pct, "mem_free": _fmt_size(free)}

# The board named by the firmware (os.uname().machine), shown in the menu and on the Apps page.
try: _MACHINE = os.uname().machine
except Exception: _MACHINE = ""

def _wifi_summary(rssi):
    # The WiFi button of the navbar. Its icon shows the signal too: the dot and the three arcs light
    # up green from the dot outwards (dot alone: weak), and all of it is red without a connection.
    # /system/rssi keeps it up to date (see _rs in navbar()).
    n = 4 if rssi > -55 else 3 if rssi > -65 else 2 if rssi > -75 else 1 if rssi > -100 else 0
    tip = f'WiFi, {rssi} dBm' if n else 'WiFi, not connected'
    arcs = ''.join('<path' + (' class="on"' if i < n else '') + ' d="' + d + '"/>' for i, d in enumerate(
        ("M8 13.3h0", "M6.3 11.3a2.6 2.6 0 0 1 3.4 0", "M3.9 8.8a6 6 0 0 1 8.2 0", "M1.5 6.2a9.5 9.5 0 0 1 13 0")))
    return ('<summary id="sig"' + ('' if n else ' class="off"') + ' title="' + tip + '" aria-label="WiFi">'
            '<svg class="wsig" width="16" height="16" viewBox="0 0 16 16" fill="none" stroke-width="1.8" stroke-linecap="round" aria-hidden="true">'
            + arcs + '</svg></summary>')

# One matched set of outline icons (same stroke weight/size) for the navbar
# menu, so nothing there mixes emoji glyphs with line icons -- stroke uses
# currentColor so hover/off-state color changes apply to icons for free.
_NAV_ICON_PATHS = {
    "menu": '<path d="M4 6h16M4 12h16M4 18h16"/>',
    "home": '<path d="M3 11l9-8 9 8"/><path d="M5 10v10a1 1 0 0 0 1 1h4v-6h4v6h4a1 1 0 0 0 1-1V10"/>',
    "folder": '<path d="M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/>',
    "settings": '<circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 1 1-2.83 2.83l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 0 1-4 0v-.09A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 1 1-2.83-2.83l.06-.06a1.65 1.65 0 0 0 .33-1.82 1.65 1.65 0 0 0-1.51-1H3a2 2 0 0 1 0-4h.09A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 1 1 2.83-2.83l.06.06a1.65 1.65 0 0 0 1.82.33H9a1.65 1.65 0 0 0 1-1.51V3a2 2 0 0 1 4 0v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 1 1 2.83 2.83l-.06.06a1.65 1.65 0 0 0-.33 1.82V9a1.65 1.65 0 0 0 1.51 1H21a2 2 0 0 1 0 4h-.09a1.65 1.65 0 0 0-1.51 1z"/>',
    "bulb": '<path d="M9 21h6"/><path d="M10 17h4"/><path d="M12 3a6 6 0 0 0-3.2 11.1c.7.5 1.2 1.3 1.2 2.2v.2h4v-.2c0-.9.5-1.7 1.2-2.2A6 6 0 0 0 12 3z"/>',
    "refresh": '<path d="M21 12a9 9 0 1 1-3-6.7"/><path d="M21 3v6h-6"/>',
    "terminal": '<polyline points="4 17 10 11 4 5"/><line x1="12" y1="19" x2="20" y2="19"/>',
    "download": '<path d="M12 3v12"/><path d="M7 10l5 5 5-5"/><path d="M5 21h14"/>',
    "sun": '<circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"/>',
    "moon": '<path d="M20 14.5A8.5 8.5 0 1 1 9.5 4a7 7 0 0 0 10.5 10.5z"/>',
    "x": '<path d="M6 6l12 12M18 6L6 18"/>',
    "sparkle": '<path d="M12 3l1.8 5.2L19 10l-5.2 1.8L12 17l-1.8-5.2L5 10l5.2-1.8z"/><path d="M19 17v4M17 19h4"/>',
}

def _nav_icon(name):
    return f'<svg class="nav-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">{_NAV_ICON_PATHS[name]}</svg>'


def _wifi_nav(rssi=-100):
    # WiFi menu in the navbar, on every page and app. Uses the same
    # /system/wifi/* routes as the settings card (wlan.py), so it writes the
    # shared settings. The picker starts with the stored network only; the
    # rescan button scans on demand (scanning while connected can drop the AP).
    import wlan
    ssid = str(settings.get("ssid", ""))
    return ('<details class="nav-pop">'
            + _wifi_summary(rssi) +
            '<div class="nav-pop-panel">'
            '<div class="nav-pop-row"><label for="nav-ssid">Network</label>'
            '<button type="button" class="wifi-nav-rescan" id="nav-rescan" title="Rescan for networks">&#x21bb;</button></div>'
            '<select id="nav-ssid">' + wlan._current_options(ssid) + '</select>'
            '<input type="text" id="nav-ssid-manual" placeholder="Network name" style="display:none">'
            '<label for="nav-password">Password</label>'
            '<input type="password" id="nav-password" placeholder="Enter password" autocomplete="off">'
            '<button type="button" class="wifi-nav-connect" id="nav-connect">' + icon("wifi") + 'Connect</button>'
            '</div>'
            '<script>' + _WIFI_NAV_JS + '</script>'
            '</details>')

def _model():
    # Which MatrixBOX model the display is set up as: XS, X, XL, 2X (or WxH for anything else).
    try:
        w, h = int(settings.get("width", 0)), int(settings.get("height", 0))
        return {(64, 32): "XS", (128, 32): "X", (192, 32): "XL", (128, 64): "2X"}.get((w, h)) or f"{w}x{h}"
    except Exception:
        return ""

def tab_title():
    # The browser tab says the same on every page of the board: "MatrixBOX XS" and so on.
    m = _model()
    return "MatrixBOX " + m if m else "MatrixBOX"

def _size_box():
    # Which MatrixBOX model the display is set up as; a tap opens the system settings.
    size = _model()
    if not size:
        return ""
    return f'<a class="nav-size" href="/system/settings" title="Display size - open settings">{size}</a>'

def navbar(title=None, app=False, page=False):
    # Shared navbar: logo always top-left (doubles as back/home), only the
    # title and, in an app, the Exit button next to the menu vary.
    ip = str(wifi.radio.ipv4_address) if wifi.radio.ipv4_address else "OFFLINE"
    rssi = _rssi()
    perf = _perf()
    ro_badge = '<span class="ro-badge" title="Filesystem is read-only">READ-ONLY</span>' if storage.getmount("/").readonly else ""
    # The board's LEDs: the bulb in the navbar (red while they are off) opens a panel with the
    # on/off switch and the brightness, apart from the menu, which is about the web pages.
    # The route toggles and answers with the state it ended in (it can wake instead of
    # switching off), so the switch is set from the answer.
    _off = _led_is_off()
    led_nav = ('<details class="nav-pop led-nav"><summary id="ledbtn"' + (' class="led-off"' if _off else '') + ' title="LEDs" aria-label="LEDs">' + _nav_icon("bulb") + '</summary>'
               '<div class="nav-pop-panel"><div class="nav-pop-row"><label for="ledsw">LEDs on</label>'
               '<label class="switch"><input type="checkbox" id="ledsw" autocomplete="off"' + ('' if _off else ' checked') + ' onchange="_led(this)"><span class="slider"></span></label></div>'
               '<label for="bright_nav">Brightness</label>' + _brightness_slider("bright_nav") + '</div></details>')
    try:
        with open("/reboot_required"): _reboot_cls = " reboot-needed"
    except OSError: _reboot_cls = ""
    # /system/reset also answers while an app runs (an app only keeps the /system/ routes).
    # (the page then waits for the board and reloads by itself, see _waitRestart below)
    action_item = f'<button class="nav-menu-item{_reboot_cls}" onclick="if(confirm(\'Restart?\')){{var z=function(){{}};fetch(\'/system/reset\',{{method:\'POST\'}}).then(z,z);_waitRestart()}}">{_nav_icon("refresh")} Restart Device</button>'
    burger_cls = _reboot_cls
    # In an app the way out stays in sight on the sticky navbar, not tucked away in the menu:
    # an "x" button at the right end. On a phone the bar is a little tighter and the WiFi
    # button is only its icon, so everything fits.
    # The x closes what is on screen and goes one step up:
    #   a system page (Settings, File Manager, Terminal, Agent, Apps; page=True) -> "/", which is the
    #     running app's own page, or the start page when no app runs
    #   an app's own page -> stops the app and shows the start page
    #   the start page -> no x
    if page:
        exit_btn = '<a class="nav-x nav-exit" href="/" title="Close" aria-label="Close">' + _nav_icon("x") + '</a>'
    elif app:
        exit_btn = '<a class="nav-x nav-exit" href="/exit" title="Exit app" aria-label="Exit app">' + _nav_icon("x") + '</a>'
    else:
        exit_btn = ""
    _running = load_settings.app_running if isinstance(load_settings.app_running, str) else ""
    _app_name = (_running[:1].upper() + _running[1:]) if _running else ""
    # An app's own page: its name as the heading right under the bar (not in the bar).
    app_heading = ""
    if app and not page:
        _hn = title if title and title not in ("MatrixBox", "Settings") else _app_name
        if _hn: app_heading = '<div class="logo app-title"><h1>' + _hn + '</h1></div>'
    # The centre of the bar is a button: clock and address, or (one tap) loop time and memory.
    # Loop and memory are read from /system/perf only while that view shows (see _navToggle).
    navinfo = ('<button type="button" class="nav-info" id="navinfo" title="Tap: loop time and memory" onclick="_navToggle()">'
               '<span class="ln ni-time">' + ro_badge + '<span id="clk"></span></span>'
               '<span class="ln ni-time">' + ip + '</span>'
               '<span class="ln ni-perf">LOOP <span id="perf-loop">' + str(perf['loop_ms']) + 'ms</span></span>'
               '<span class="ln ni-perf">MEM <span id="perf-mem">' + str(perf['mem_pct']) + '%</span></span>'
               '</button>')
    has_page_title = title and title != "MatrixBox"
    # Always rendered; hidden client-side when already on "/" (script below) --
    # that's the true home page when idle, or an app's own root page when one
    # is running, and either way "Home" there would just reload the same page.
    home_item = f'<a class="nav-menu-item" id="nav-home-item" href="/">{_nav_icon("home")} {_app_name or "Home"}</a>'
    # The Apps page also answers while an app runs (its addresses are system routes, see the
    # end of this file). Its buttons close the app first, see _whenHome below.
    download_item = f'<a class="nav-menu-item" href="/download">{_nav_icon("download")} Apps</a>'
    # Light/dark skin of the web pages, on every page and app: two buttons under "Theme" in the
    # menu. html.dark marks the chosen one, so the markup is the same in both skins; _theme()
    # (below) switches the skin in place. Clicks there leave the menu open, so the change shows.
    theme_item = ('<div class="nav-menu-set" onclick="event.stopPropagation()">'
                  '<div class="nav-menu-lbl">Theme</div><div class="nav-seg">'
                  f'<button class="seg-l" onclick="_theme(0)">{_nav_icon("sun")} Light</button>'
                  f'<button class="seg-d" onclick="_theme(1)">{_nav_icon("moon")} Dark</button></div></div>')
    # Plain link, not SPA nav() -- that only swaps #content, leaving this navbar stale.
    logo = '<a class="nav-brand" href="/" title="MatrixBOX">' + LOGO + '</a>' + _size_box()
    # Which board this is, as the firmware names it: a small line at the top of the menu.
    machine_item = '<div class="nav-menu-info" title="Board">' + _MACHINE + '</div>' if _MACHINE else ""
    left = logo      # no page or app name in the bar: the page itself says what it is
    return f"""<nav class="navbar">
{left}
<div class="nav-spacer"></div>
{navinfo}
{_wifi_nav(rssi)}
{led_nav}
<div class="nav-menu">
<button class="nav-x{burger_cls}" onclick="var m=this.nextElementSibling;var willOpen=!m.classList.contains('open');document.querySelectorAll('.nav-menu-list.open').forEach(function(e){{e.classList.remove('open')}});if(willOpen)m.classList.add('open');event.stopPropagation();" title="Menu">{_nav_icon("menu")}</button>
<div class="nav-menu-list">
{machine_item}
{home_item}
{download_item}
<a class="nav-menu-item" href="/system/settings">{_nav_icon("settings")} Settings</a>
<a class="nav-menu-item" href="/system/fm">{_nav_icon("folder")} File Manager</a>
<a class="nav-menu-item" href="/system/cmd">{_nav_icon("terminal")} Terminal</a>
<a class="nav-menu-item" href="/chat">{_nav_icon("sparkle")} Agent</a>
<hr>
{theme_item}
<hr>
{action_item}
</div>
</div>
{exit_btn}
</nav>
<script>function _ck(){{var d=new Date(),h=d.getHours(),m=d.getMinutes(),t=(h<10?'0':'')+h+':'+(m<10?'0':'')+m;var c=document.getElementById('clk');if(c)c.textContent=t;}}_ck();setInterval(_ck,15000);
function _rs(){{fetch('/system/rssi').then(function(r){{return r.text()}}).then(function(v){{var s=document.getElementById('sig');if(!s)return;var r=parseInt(v),n=r>-55?4:r>-65?3:r>-75?2:r>-100?1:0;s.title=n?'WiFi, '+r+' dBm':'WiFi, not connected';if(n)s.classList.remove('off');else s.classList.add('off');var b=s.querySelectorAll('path');for(var i=0;i<b.length;i++){{if(i<n)b[i].classList.add('on');else b[i].classList.remove('on');}}}}).catch(function(){{}});}}_rs();setInterval(_rs,30000);
function _toast(t,k){{var b=document.getElementById('toasts');if(!b){{b=document.createElement('div');b.id='toasts';document.body.appendChild(b)}}var d=document.createElement('div');d.className='toast'+(k==='error'?' toast-error':'');d.textContent=t;d.onclick=function(){{d.remove()}};b.appendChild(d);setTimeout(function(){{d.remove()}},k==='error'?12000:5000)}}
function _notes(a){{if(!a||!a.length)return;var s=[];try{{s=JSON.parse(sessionStorage.getItem('mbx_notes')||'[]')}}catch(e){{}}a.forEach(function(n){{if(s.indexOf(n[0])<0){{s.push(n[0]);_toast(n[1],n[2])}}}});try{{sessionStorage.setItem('mbx_notes',JSON.stringify(s.slice(-30)))}}catch(e){{}}}}
var _pfT=0;function _pf(){{fetch('/system/perf').then(function(r){{return r.json()}}).then(function(j){{_notes(j.notes);var l=document.getElementById('perf-loop'),m=document.getElementById('perf-mem');if(l)l.textContent=j.loop_ms+'ms';if(m)m.textContent=j.mem_pct+'%';}}).catch(function(){{}});}}
function _navToggle(){{var b=document.getElementById('navinfo'),on=!b.classList.contains('perf');b.classList.toggle('perf',on);clearInterval(_pfT);_pfT=0;if(on){{_pf();_pfT=setInterval(_pf,3000);}}}}
setTimeout(function(){{if(!_pfT)_pf()}},1500);
document.addEventListener('click',function(){{document.querySelectorAll('.nav-menu-list.open').forEach(function(e){{e.classList.remove('open')}})}});
document.addEventListener('click',function(e){{document.querySelectorAll('details.nav-pop[open]').forEach(function(d){{if(!d.contains(e.target))d.open=false}})}},true);
function _led(c){{fetch('/system/led',{{method:'POST'}}).then(function(r){{return r.json()}}).then(function(j){{c.checked=!j.off;document.getElementById('ledbtn').classList.toggle('led-off',j.off)}}).catch(function(){{c.checked=!c.checked}})}}
var _BOOT='{_BOOT_ID}';
function _state(){{var c=window.AbortController?new AbortController():null,t=setTimeout(function(){{if(c)c.abort()}},2500);return fetch('/system/state',c?{{cache:'no-store',signal:c.signal}}:{{cache:'no-store'}}).then(function(r){{clearTimeout(t);if(!r.ok||r.redirected)throw 0;return r.json()}},function(e){{clearTimeout(t);throw e}})}}
function _whenHome(cb,fail,say){{_state().then(function(s){{if(!s.app){{cb('');return}}var n=0;if(say)say(s.app);function w(){{_state().then(function(t){{if(!t.app)cb(s.rerun||'');else if(++n<40)setTimeout(w,500);else fail()}},function(){{if(++n<40)setTimeout(w,500);else fail()}})}}fetch('/exit').then(w,w)}},function(){{cb('')}})}}
function _waitRestart(){{var w=document.createElement('div');w.style.cssText='position:fixed;top:52px;left:0;right:0;background:#ff8a1f;color:#000;text-align:center;font-weight:700;font-size:.86rem;padding:10px;z-index:200';w.textContent='Restarting... this page reloads by itself';document.body.appendChild(w);var n=0;function p(){{_state().then(function(s){{if(s.boot!==_BOOT||++n>=45)location.reload();else setTimeout(p,1500)}},function(){{if(++n>=45)location.reload();else setTimeout(p,1500)}})}}setTimeout(p,3000)}}
if(location.pathname==='/'){{var _h=document.getElementById('nav-home-item');if(_h)_h.remove();}}
document.title='{tab_title()}';</script>
{_THEME_JS}{app_heading}"""


def _dark_enabled():
    # Stored in settings.txt. -1 (not chosen yet) falls back to /dark_mode.txt from before.
    v = int(settings.get("dark_mode", -1))
    if v != -1:
        return bool(v)
    try:
        open("/dark_mode.txt").close()
        return True
    except OSError:
        return False

def _html_cls():
    # The dark skin is always in the CSS, scoped to html.dark; the class is what switches it.
    return ' class="dark"' if _dark_enabled() else ""



@ampule.route("/system/darkmode", method="GET")
def darkmode_toggle(request):
    # ?set=0/1 sets the skin the page already shows (a double click cannot get out of step);
    # without it the skin flips. The page asks in the background and changes the skin itself.
    v = request.params.get("set") if request.params else None
    settings["dark_mode"] = (1 if v == "1" else 0) if v in ("0", "1") else (0 if _dark_enabled() else 1)
    savesettings(settings)
    try:
        import os
        os.remove("/dark_mode.txt")   # the old flag file is no longer used
    except OSError:
        pass
    if v in ("0", "1"):
        return (200, {"Content-Type": "text/plain"}, "ok")
    return (302, {"Location": "/system/settings"}, "")

_css_ver = None

def css_link():
    """The <link> to the system stylesheet (/system/style.css), for a page's <head>.

    The stylesheet is 19 KB. Pasted into every page (as before 1.081) it was built in memory
    and sent with each page; as a file of its own the browser keeps it. The system version in
    the address makes the browser fetch it again after a system update.
    """
    global _css_ver
    if _css_ver is None: _css_ver = _app_ver("/") or _app_ver("lib") or "0"
    return '<link rel="stylesheet" href="/system/style.css?v=' + _css_ver + '">'

@ampule.route("/system/style.css", method="GET")
def _style_css(request):
    return (200, {"Content-Type": "text/css; charset=utf-8", "Cache-Control": "public, max-age=31536000, immutable"}, css())

def header(title="Settings", app=False):
    nav = navbar(title, app)
    return f"""<!DOCTYPE html>
<html lang="en"{_html_cls()}>
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0, viewport-fit=cover, interactive-widget=resizes-content">
    <link rel="icon" type="image/svg+xml" href="/system/favicon.svg?v=4">
    <title>{tab_title()}</title>
    {css_link()}
</head>
<body>{nav}<div class="page">"""

def footer(back=False):
    back_html = backbutton if back else ""
    return f"""{back_html}</div></body></html>"""

def _shell(content, title="MatrixBox", frag="/f/apps", app=False):
    nav = navbar(title, app, page=(title != "MatrixBox"))
    _shell_js = SHELL_JS.replace("{frag}", frag)
    # A board that has no time zone yet takes the one of the phone or computer that opens its
    # page, once (the daily check-in tells it; a display schedule needs it too).
    if _schedule and not _schedule._cfg["tz"]:
        _shell_js += "try{fetch('/system/schedule',{method:'POST',body:JSON.stringify({tz:Intl.DateTimeFormat().resolvedOptions().timeZone||'',offset:-new Date().getTimezoneOffset()})}).catch(function(){})}catch(e){}"
    return f"""<!DOCTYPE html>
<html lang="en"{_html_cls()}><head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0, viewport-fit=cover, interactive-widget=resizes-content">
<link rel="icon" type="image/svg+xml" href="/system/favicon.svg?v=4">
<title>{tab_title()}</title>
{css_link()}
</head>
<body>{nav}<div class="page" id="content">{content}</div>
<script>{_shell_js}</script></body></html>"""

def _preset_buttons():
    def _pbtn(label, s, w, h, svg, rot=None):
        rot_js = f"var _r=document.getElementById('rotation');if(_r){{_r.value={rot};var _rv=document.getElementById('v_rotation');if(_rv)_rv.textContent={rot};}}" if rot is not None else ""
        return f'<button class="btn btn-sm" onclick="var _ew=document.getElementById(\'width\');if(_ew){{_ew.value={w};var _vw=document.getElementById(\'v_width\');if(_vw)_vw.textContent={w};}}var _eh=document.getElementById(\'height\');if(_eh){{_eh.value={h};var _vh=document.getElementById(\'v_height\');if(_vh)_vh.textContent={h};}}{rot_js}fetch(\'/system/preset?s={s}\',{{method:\'POST\'}})" title="{label} {w}x{h}">{svg}<br><span style="font-size:.6rem">{label}</span></button>'
    return ''.join([
        _pbtn('XS','xs',64,32,'<svg width="20" height="16" viewBox="0 0 20 16"><rect x="4" y="4" width="12" height="8" rx="1" fill="black" stroke="currentColor" stroke-width="1.5"/></svg>'),
        _pbtn('X','x',128,32,'<svg width="28" height="16" viewBox="0 0 28 16"><rect x="2" y="4" width="24" height="8" rx="1" fill="black" stroke="currentColor" stroke-width="1.5"/></svg>'),
        _pbtn('XL','xl',192,32,'<svg width="36" height="16" viewBox="0 0 36 16"><rect x="2" y="4" width="32" height="8" rx="1" fill="black" stroke="currentColor" stroke-width="1.5"/></svg>', rot=180),
        _pbtn('2X','2x',128,64,'<svg width="24" height="18" viewBox="0 0 24 18"><rect x="2" y="1" width="20" height="16" rx="1" fill="black" stroke="currentColor" stroke-width="1.5"/></svg>'),
    ])

def _quick_actions_card():
    # Rotate + screen-size presets, shared between the home page's
    # disconnected-state card and /system/settings' own -- previously
    # duplicated with different headings ("Screen Size" vs "Quick
    # Actions") and home missing the rotate button entirely.
    rotate_btn = '<button class="btn btn-sm" title="Rotate 90 degrees" onclick="fetch(\'/system/rotate\',{method:\'POST\'}).then(()=>{{var v=document.getElementById(\'v_rotation\');if(v){{var c=parseInt(v.textContent)||0;c=(c+90)%360;v.textContent=c;var s=document.getElementById(\'rotation\');if(s)s.value=c;}}}});"><svg width="20" height="16" viewBox="0 0 20 16"><path d="M14 4.5A5 5 0 1 0 15 9" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round"/><path d="M15 1.5v3.5h-3.5" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/></svg><br><span style="font-size:.6rem">90&deg;</span></button>'
    # Light/dark: Theme in the navbar menu. The setup network keeps its saved
    # value (settings "keep_setup_network"); its switch is in Device settings.
    return ('<div class="card"><div class="section-title">Quick Actions</div>'
            '<div class="action-row action-row-fill">' + _preset_buttons() + rotate_btn + '</div></div>')

def _apps_content():
    # Same Quick Actions + WiFi cards as /system/settings (not the separate
    # "WiFi Setup" wizard setup_content() used to be) -- one experience
    # for configuring the device regardless of which page you land on.
    if not wifi.radio.connected:
        top_html = _quick_actions_card() + wlan.config_card()
    else:
        # The full card only makes sense while disconnected, but a
        # lingering wlan.STATUS (e.g. a failed post-connect settings
        # save) still needs to surface somewhere -- this is the page the
        # AP setup flow lands back on after connecting, so it's the one
        # place that's guaranteed to be seen even if the user never
        # visits /system/settings afterward.
        top_html = wlan.status_banner()
    installed_apps = ""
    for app in load_settings.installed_apps():
            ver = _app_ver(load_settings.app_dir(app))
            ver_html = f'<div style="font-size:.7rem;color:var(--muted);margin-top:2px">v{ver}</div>' if ver else ''
            installed_apps += f'<div class="app-item"><div><span class="app-name">{app}</span>{ver_html}</div>' + _run_button_html(app) + """</div>"""
    if not installed_apps:
        installed_apps = '<p style="color:var(--muted);text-align:center;padding:16px 0 8px;font-size:.9rem">No apps installed yet</p><div style="text-align:center;padding-bottom:8px"><button class="btn btn-sm btn-success" style="animation:store-pulse 2.5s ease-in-out infinite" onclick="nav(\'/f/download\')">Visit the Store</button></div>'
    # Our message of the day, when there is one (it comes with the daily check-in, lib/checkin.py).
    return top_html + """<div class="logo">
    <h1>""" + LOGO_AGAIN + """</h1>
    <p>Select an app to launch</p>
</div>
""" + (_checkin.motd_card() if _checkin else "") + """<div class="card">
    <div class="section-title">Installed Apps</div>
    """ + installed_apps + """
</div>
<button class="btn btn-full btn-success" onclick="nav('/f/download')"><svg width="16" height="16" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M8 2v8M4.5 6.5 8 10l3.5-3.5M2.5 11v2.5h11V11"/></svg>Download Apps</button>
<div style="margin-top:10px">""" + _storage_card() + """</div>
"""

def select_app():
    return _shell(_apps_content())

@ampule.route('/', method="POST")
def webinterface_post(request):
    global settings
    print("POSTED! ", request.params)
    # The Apps page installs with one request (phase=start): the board does the rest by itself
    # (updater.start) and the page asks GET /system/update how far it is. The two requests of
    # before 1.104, the download and then the write (see installer.py), still work: the phone app
    # and a page that was open during the update send them.
    if "install" in request.params and request.params.get("phase") in ("start", "download", "write"):
        try:
            if request.params["phase"] == "start":
                import updater, wifi
                if not wifi.radio.connected:
                    load_settings.notify("The board has no WiFi: nothing was installed", "error")
                    return (200, {}, "failed")
                return (200, {}, updater.start(request.params["install"], request.params.get("third_party") == "1"))
            if request.params["phase"] == "download":
                # Too little memory for a download (installer.low_memory): the board restarts and
                # installs by itself; the page waits for it ("restart").
                if request.params.get("third_party") != "1" and installer.low_memory():
                    import updater
                    if updater.defer(request.params["install"]): return (200, {}, "restart")
                return (200, {}, "ready" if stage_install(request.params["install"], request.params.get("third_party") == "1") else "failed")
            _done = commit_install(request.params["install"])
            # &restart=1 (the phone app): after a system update the board restarts by itself once
            # this answer is sent (main.py, check_for_button_next_program), so the restart cannot get
            # lost on the way like a separate /system/reset request can.
            if _done == "written" and request.params.get("restart") == "1" and request.params["install"] in ("system", "/"):
                load_settings.restart_pending = True
            return (200, {}, _done)
        except Exception as e:
            # A download or write that stops with an error (a WiFi timeout, a dropped
            # connection, too little memory) instead of a bad answer: write why in the error log,
            # and put the start page back on the display (before, the progress bar stayed).
            print(e)
            _what = "system" if request.params.get("install") in ("system", "/") else str(request.params.get("install"))
            _why = "Install of " + _what + " stopped (" + request.params["phase"] + "): " + type(e).__name__ + " " + str(e)
            try: load_settings.log_error(_why[:200])
            except Exception: pass
            try: load_settings.notify(_why[:200], "error")
            except Exception: pass
            try: installer._staged.pop(installer._key(request.params["install"]), None)
            except Exception: pass
            try: installer._leave_download()
            except Exception: pass
            try: _back_to_home_screen()
            except Exception: pass
            return (200, {}, "failed")
    # Query actions must not be consumed by the settings-body parser.
    if not any(key in request.params for key in ("unlock", "delete", "install", "online")):
        try:
            parsed_data = ampule.parse_qs(request.body)
            request.params = parsed_data
            print(parsed_data)
            print("POSTED body:", request.body)
            _auto = "auto" in parsed_data       # one setting, sent by the page when it changed (no Save button)
            for setting in parsed_data:
                if setting == "auto": continue
                if parsed_data[setting] or setting in ("autostart", "screensaver"):
                    try:
                        val = parsed_data[setting]
                        if setting not in ("autostart", "screensaver") and setting in settings and type(settings[setting]) is int:
                            val = int(val)
                        settings[setting] = val
                    except: pass
            # The start page is only drawn when no app runs: drawn over a running app it wiped
            # the app's picture (an unsaved drawing in Paint was lost).
            _home = not load_settings.app_running
            if _home: clearscreen(True)
            _saved = savesettings(settings)
            if not _saved:
                wlan.STATUS = "Couldn't save settings (read-only filesystem)"
                if not _auto: load_settings.notify(wlan.STATUS, "error")
            if _home: clearscreen(False)
            __main__.autostart = settings.get("autostart", False)
            __main__.screensaver_app = settings.get("screensaver", "")
            try: apply_display_settings()
            except Exception as e: print("apply_display_settings:", e)
            if _home: render_home_screen()
            if _auto: return (200, {}, "ok" if _saved else "failed")
            return (200, {}, """<meta http-equiv="refresh" content="0; url=../" />""")
        except: pass

    try: 
        if "unlock" in request.params:
            try: 
                with open("/unlock","w") as f: f.write("")
            except OSError as e:
                print("Unlock failed:", e)
                return (500, {}, "Couldn't unlock filesystem: couldn't write /unlock")
            # A plain restart. (Until 1.082 this was "import safemode", which since 1.025 also
            # wrote a false "Safe mode: NONE" line to the error log.)
            import microcontroller
            microcontroller.reset()
        if "delete" in request.params:
            dir = request.params["delete"]
            error_color = "white"
            from load_screen import window
            # only an installed app's folder (in /apps, or an older one in the top folder)
            if not load_settings.is_installed(dir): raise ValueError("not an installed app: " + str(dir))
            dir = load_settings.app_dir(dir)
            _fonts = installer.app_fonts(dir)      # read before its version file goes
            try:
                os.chdir(dir)
                files = []
                subdirs = []
                def _collect(path):
                    for name in os.listdir(path if path else "."):
                        fp = name if not path else path + "/" + name
                        if os.stat(fp)[0] & 0x4000:
                            subdirs.append(fp)
                            _collect(fp)
                        else:
                            files.append(fp)
                _collect("")
                total = len(files)
                clearscreen(False)
                window.fill(0)
                # Remove files with no drawing in between: os.remove() briefly
                # halts execution for the flash write, and if that lands next
                # to a display refresh it visibly glitches the panel. Record
                # results here and replay real progress after, once all the
                # flash writes are done.
                failed = []
                for file in files:
                    try:
                        os.remove(file)
                        failed.append(False)
                    except Exception as e:
                        error_color = "red"
                        failed.append(True)
                        print(e)
                for x, file in enumerate(files):
                    _draw_progress(x + 1, total, file, failed[x], label="deleting")
                # Subdirectories are now empty; remove deepest first.
                for subdir in reversed(subdirs):
                    try: os.rmdir(subdir)
                    except: pass
            finally:
                os.chdir("/")
            try: os.rmdir(dir)
            except: pass
            # Shared fonts the app listed that no other app uses any more go too
            if _fonts and error_color != "red":
                try:
                    _gone = installer.remove_unused_fonts(_fonts)
                    if _gone: load_settings.notify("Removed fonts no other app uses: " + ", ".join(_gone))
                except Exception as e:
                    print("remove fonts:", e)
            if error_color == "red":
                _why = "Could not delete all files of " + str(request.params["delete"])
                load_settings.notify(_why, "error")
                load_settings.log_error(_why)
            _back_to_home_screen()
        if "install" in request.params:
            print(request.params["install"])
            install_app(request.params["install"], request.params.get("third_party") == "1")
        if "online" in request.params:
            _make_online_app(request.params["online"])
    except Exception as e: print(e)
    return (200, {}, """<meta http-equiv="refresh" content="0; url=../" />""")

@ampule.route('/bootloader', method='POST')
def bootloader(request):
    import microcontroller
    microcontroller.on_next_reset(microcontroller.RunMode.BOOTLOADER)
    microcontroller.reset()
    return (200, {}, "None")

def _save_or_warn():
    # Quick Actions save at once; a board whose drive is unlocked over USB is
    # read-only to its own code, so say so instead of failing silently.
    if not savesettings(settings):
        load_settings.notify("Couldn't save settings (read-only filesystem)", "error")

@ampule.route("/system/preset", method='POST')
def preset(request):
    presets = {"xs": (64, 32), "x": (128, 32), "xl": (192, 32), "2x": (128, 64)}
    if request.params and "s" in request.params:
        p = request.params["s"]
        if p in presets:
            w, h = presets[p]
            settings["width"] = w
            settings["height"] = h
            settings["tiles"] = 1
            if p == "xl": settings["rotation"] = 180
            _save_or_warn()
            try: apply_display_settings()
            except Exception as e: print("apply_display_settings:", e)
            render_home_screen()
    return (200, {}, "")

@ampule.route("/system/power_check", method='POST')
def power_check(request):
    # Settings, Power, "Run power check": the check runs at the next start (lib/power_guard.py).
    try:
        import power_guard
        power_guard.request()
    except Exception as e:
        return (500, {}, str(e))
    return (200, {}, "")

@ampule.route("/system/brightness", method='POST')
def set_brightness(request):
    # The brightness bar (menu and Settings): 1 to the board's top step, used at once and saved.
    v = None
    try:
        br = sys.modules["brightness"]
        v = max(1, min(br.cap, int(request.params["v"])))
        br.set_step(v)
        if settings.get("brightness") != v:
            settings["brightness"] = v
            _save_or_warn()
    except Exception as e: print("brightness:", e)
    return (200, {}, "" if v is None else str(v))       # the step in use (system 1.101)

@ampule.route("/system/color_correct", method='POST')
def color_correct(request):
    if request.params and "v" in request.params:
        settings["color_correct"] = request.params["v"] == "true"
        _save_or_warn()
        try: apply_display_settings()
        except Exception as e: print("apply_display_settings:", e)
        if not load_settings.app_running: render_home_screen()
    return (200, {}, "")

@ampule.route("/system/rotate", method='POST')
def rotate(request):
    if request.params and "v" in request.params:
        new_r = int(request.params["v"])
    else:
        new_r = (display.rotation + 90) % 360
    turned = (display.rotation // 90) % 2 != (new_r // 90) % 2
    settings["rotation"] = new_r
    display.rotation = new_r
    # Saved like the size presets, so the rotation survives a restart.
    _save_or_warn()
    # A running app lays out for the display it had when it started: between wide and tall it starts again.
    if turned and isinstance(load_settings.app_running, str) and load_settings.app_running:
        try: sys.modules["app_settings"].restart_running()
        except Exception as e: print("rotate restart:", e)
    clearscreen(lines=True)
    try: __main__.render_home_screen()
    except:
        pprint("Rotated: " + str(new_r), line=0)
        pprint("Size: " + str(display.width) + "x" + str(display.height))
    return (200, {}, "")

# The settings page has no Save button: each setting is sent when it changes (a switch or a list
# at once, a slider when let go, a text field when left). A failed save puts the control back and
# says so.
SETTINGS_AUTOSAVE_JS = """<script>(function(){var f=document.getElementById('settingsform');if(!f)return;
function send(n,v,el,old){fetch('/system/settings',{method:'POST',headers:{'Content-Type':'application/x-www-form-urlencoded'},body:encodeURIComponent(n)+'='+encodeURIComponent(v)+'&auto=1'}).then(function(r){return r.text()}).then(function(t){if(t.indexOf('ok')!==0)throw 0}).catch(function(){if(el){if(el.type==='checkbox')el.checked=!el.checked;else if(old!==undefined)el.value=old}if(window._toast)_toast('Could not save the setting','error')})}
f.addEventListener('focusin',function(e){e.target._old=e.target.value});
f.addEventListener('change',function(e){var t=e.target,id=t.id;
if(id==='as_chk'||id==='as_sel'){send('autostart',document.getElementById('autostart').value,t,t._old);return}
if(id==='ss_chk'||id==='ss_sel'){send('screensaver',document.getElementById('screensaver').value,t,t._old);return}
if(!t.name||t.type==='hidden')return;
if(t.type==='checkbox'){send(t.name,t.checked?'1':'0',t);return}
if(t.type==='text'&&!t.value)return;
send(t.name,t.value,t,t._old)});})();</script>"""

def _settings_content():
    global settings
    main_html, app_html, adv_html = textbox(settings)
    # Skip a card with no fields -- otherwise just a title over dead space.
    main_card =f'<div class="card"><div class="section-title">Device Settings</div>{main_html}</div>' if main_html else ""
    app_card = f'<div class="card"><div class="section-title">App Behavior</div><div class="app-behavior">{app_html}</div></div>' if app_html else ""
    # Unlock disk: last in Advanced, with what it does.
    adv_html += ('<label>USB drive</label>' + unlock
        + '<div class="field-help">Restarts the board with its storage unlocked, so it shows up as a USB drive on a computer '
          'connected with a USB cable and its files can be reached from there. It lasts until the board restarts again; '
          'after that the drive is locked and hidden as usual. Only needed to repair or copy files by hand. '
          'Holding the button while the board powers on does the same.</div>')
    adv_card = f'<div class="card"><details><summary>Advanced <span class="caret">&#9660;</span></summary>{adv_html}</details></div>' if adv_html else ""
    return """<div class="logo"><h1>Settings</h1><p>Every change saves itself</p></div>
""" + _quick_actions_card() + wlan.config_card() + f"""
<form id="settingsform" onsubmit="return false">
{main_card}
{_schedule.card() if _schedule else ""}
{app_card}
{_checkin.card() if _checkin else ""}
{adv_card}
</form>
""" + SETTINGS_AUTOSAVE_JS

@ampule.route("/system/settings", method="GET")
def settings_page(request):
    # Rendered from inside a running app too, so the navbar must reflect
    # that: otherwise the shared home shell always shows "Restart Device"
    # here, even when what the user actually wants from this screen is to
    # get back out of the app they were in.
    in_app = bool(load_settings.app_running)
    return (200, {}, _shell(_settings_content(), "Settings", "/system/settings", app=in_app))

@ampule.route("/system/settings", method="POST")
def _system_settings_save(request):
    # Share settings saves and query actions with the home-page handler.
    return webinterface_post(request)

@ampule.route("/save", method='POST')
def _save(request):
    global settings
    savesettings(settings)
    return (200, {}, '{"ok":true}')

def _storage_card():
    # The Storage bar of the Apps page and the start page. Also answered alone (/f/storage): the page puts it in
    # place after a delete, where only the app's row is loaded again.
    free = _free_space()
    total = _total_space()
    free_s = _fmt_size(free)
    used_pct = int((total - free) * 100 // total) if total else 0
    bar = f'<div style="margin-top:8px;height:7px;border-radius:4px;background:var(--surface3);overflow:hidden"><div style="height:100%;width:{used_pct}%;background:var(--accent);border-radius:4px"></div></div><div style="display:flex;justify-content:space-between;font-size:.68rem;color:var(--muted);margin-top:4px"><span>{used_pct}% used</span><span>{free_s} free of {_fmt_size(total)}</span></div>'
    # An S3-Zero flashed with an older image has under 1 MB for files; a current image gives the same
    # board twice as much. A note says so (orange once the room is nearly used up).
    if "S3-Zero" in _MACHINE and 0 < total < 1500000:
        _c = "var(--accent)" if free < 100000 else "var(--muted)"
        bar += ('<div style="font-size:.68rem;color:' + _c + ';margin-top:8px;line-height:1.4">This board can have twice the storage (1.9 MB): '
                'flash it again at <a href="https://matrixbox.app/flash/" target="_blank" rel="noopener" style="color:inherit;font-weight:600">matrixbox.app/flash</a>. '
                'That needs a USB cable and a computer, and it erases the apps and settings on the board.</div>')
    return '<div class="card" id="storage-free" data-free=\'' + str(free) + '\' style="padding:12px"><span style="font-size:.8rem;color:var(--muted)">Storage</span>' + bar + '</div>'

def _download_content(force=False):
    # Render instantly from the in-RAM catalog; otherwise the page loads first and
    # the slow GitHub fetch happens in /f/store while a spinner is shown.
    if _cache_fresh() and not force:
        apps = list_available_apps(installer._cached_apps)
        # cached list is already in the page; start detail loading once the helpers below exist
        store_js = "_sdStart();"
    else:
        apps = '<div style="display:flex;justify-content:center;align-items:center;gap:10px;padding:24px 0;color:var(--muted);font-size:.85rem"><span style="display:inline-block;width:18px;height:18px;border:2px solid var(--surface3);border-top-color:var(--accent);border-radius:50%;animation:spin .6s linear infinite"></span>Loading apps...</div>'
        store_js = "_loadStore(" + ("true" if force else "false") + ");"
    return """<div class="logo"><h1>Apps</h1><p>Install or update apps</p></div>
""" + _storage_card() + """
<div class="card"><div class="section-title" style="display:flex;justify-content:space-between;align-items:center">Available<button class="btn btn-sm" title="Ask GitHub again for new versions" onclick="_loadStore(true)">""" + icon("refresh") + """Update list</button></div><div id="store-list">""" + apps + """</div></div>
<div class="card"><div class="section-title">Download 3rd party apps</div>
<p id="third-party-readme" style="font-size:.85rem;color:var(--muted);line-height:1.6;white-space:pre-line">Loading notice...</p>
<div id="third-party-content" style="margin-top:12px"><div style="display:flex;justify-content:flex-end"><button class="btn btn-sm" onclick="_loadThirdPartyApps(this)">Show</button></div></div></div>
<script>""" + DOWNLOAD_JS_0 + json.dumps(_store_api_url()) + DOWNLOAD_JS_0A + json.dumps(APPS_API_URL) + DOWNLOAD_JS_1 + json.dumps(_THIRD_PARTY_APPS_API) + DOWNLOAD_JS_2 + json.dumps(_THIRD_PARTY_APPS_RAW) + DOWNLOAD_JS_3 + store_js + DOWNLOAD_JS_4 + """</script>"""

@ampule.route('/download')
def download(request):
    force = request.params.get("reload") == "1"
    # (also answered while an app runs: the navbar then offers "Exit")
    return (200, {}, _shell(_download_content(force), "Apps", "/f/download", app=bool(load_settings.app_running)))

@ampule.route("/f/apps")
def _f_apps(request):
    return (200, {}, _apps_content())

@ampule.route("/f/app_row")
def _f_app_row(request):
    # One row of the Apps page, for the page to put in place after an install or delete of that app.
    # Only apps the page was built from (latest_available_apps) are answered.
    app = request.params.get("app", "")
    if app in ("", "/", "lib") or app not in getattr(load_settings, "latest_available_apps", {}):
        return (404, {}, "")
    return (200, {}, _app_row(app, getattr(load_settings, "remote_versions", {})))


@ampule.route("/f/storage")
def _f_storage(request):
    return (200, {}, _storage_card())

@ampule.route("/f/download")
def _f_download(request):
    force = request.params.get("reload") == "1"
    return (200, {}, _download_content(force))

@ampule.route("/f/store")
def _f_store(request):
    # Fallback: the board downloads the file list itself and answers nothing else meanwhile.
    force = request.params.get("reload") == "1"
    return (200, {}, list_available_apps(get_updates(force)))

@ampule.route("/f/store", method="POST")
def _f_store_from_browser(request):
    # The Apps page fetched the repository's file list from GitHub in the browser and hands the
    # paths over (a JSON list), so the board has nothing to download and keeps answering.
    try:
        # {"sha": commit id, "paths": [...], "apps_sha": ..., "apps_paths": [...]}: the main repository's
        # files and the apps repository's files (each from its root), both as read by the browser
        data = json.loads(request.body)
        if not isinstance(data, dict): raise ValueError("not a file list")
        paths, sha = data.get("paths"), data.get("sha")
        apps_paths, apps_sha = data.get("apps_paths"), data.get("apps_sha")
        if not isinstance(paths, list) or not isinstance(apps_paths, list): raise ValueError("not a list of paths")
        # (the branch the apps were read from: "dist", or "main" when dist was not readable)
        apps = _catalog_from_paths(paths, sha, apps_paths, apps_sha, data.get("apps_branch") or "main")
    except Exception as e:
        print("store file list from the browser:", e)
        return (400, {"Content-Type": "text/plain; charset=utf-8"}, "File list not usable")
    return (200, {}, list_available_apps(apps))

@ampule.route("/f/store-detail")
def _f_store_detail(request):
    # Fallback for browsers that cannot reach raw.githubusercontent.com directly
    app = request.params.get("app", "")
    # "system": the system's own version file, which is in the top folder of the repository
    _src = repo_base() if app == "system" else apps_base() + app + "/"
    ver = getattr(load_settings, 'remote_versions', {}).get("/" if app == "system" else app, "")
    if not ver or app in ("/", "lib"):
        return (404, {}, "{}")
    cache = getattr(load_settings, 'remote_ver_data', None)
    if cache is None:
        cache = load_settings.remote_ver_data = {}
    if app not in cache:
        try:
            vr = requests.get(_src + "v" + ver, headers={"User-Agent": "MatrixBox"}, timeout=5)
            try:
                cache[app] = json.loads(vr.text)
            finally:
                vr.close()
        except Exception as e:
            print("store detail error for " + app + ":", e)
            return (503, {}, "{}")
    return (200, {}, json.dumps(cache[app]))

_THIRD_PARTY_FAILED = '<p style="color:#ff7777;margin:8px 0">3rd party apps failed to load.</p><button class="btn btn-sm btn-warning" onclick="_loadThirdPartyApps(this)">Try again</button>'
_APP_NAME_CHARS = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-"

@ampule.route("/f/third-party")
def _f_third_party(request):
    # Fallback: the board downloads the list and each app's details itself (several downloads,
    # nothing else is answered meanwhile).
    try:
        apps = _get_third_party_apps()
    except Exception as e:
        print("third-party app catalog error:", e)
        return (503, {}, _THIRD_PARTY_FAILED)
    items = []
    for app in apps:
        try:
            _, _, _, remote_version, metadata = _third_party_app_metadata(app)
        except Exception as e:
            print("third-party app metadata error for " + app + ":", e)
            remote_version, metadata = "", {}
        items.append((app, remote_version, metadata))
    return (200, {}, _third_party_cards(items))

@ampule.route("/f/third-party", method="POST")
def _f_third_party_from_browser(request):
    # The Apps page fetched the list and the details from GitHub in the browser and hands them
    # over as JSON: [[app, version, {"description": ..., "v<version>": [...]}], ...].
    items = []
    try:
        rows = json.loads(request.body)
        if not isinstance(rows, list): raise ValueError("not a list of apps")
        for row in rows:
            if not isinstance(row, list) or len(row) != 3: continue
            app, remote_version, metadata = row
            if not isinstance(app, str) or not app or not all(c in _APP_NAME_CHARS for c in app): continue
            if not isinstance(remote_version, str) or not all(c in "0123456789." for c in remote_version): remote_version = ""
            if not isinstance(metadata, dict): metadata = {}
            # Only the texts the list shows, as plain text.
            _esc = lambda t: str(t).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
            clean = {}
            if metadata.get("description"): clean["description"] = _esc(metadata["description"])[:300]
            changes = metadata.get("v" + remote_version)
            if remote_version and isinstance(changes, list): clean["v" + remote_version] = [_esc(c)[:200] for c in changes[:20]]
            items.append((app, remote_version, clean))
    except Exception as e:
        print("third-party list from the browser:", e)
        return (400, {}, _THIRD_PARTY_FAILED)
    return (200, {}, _third_party_cards(items))

def _third_party_cards(items):
    """The 3rd party list as HTML. items: (app, version in the repository, its version info)."""
    if not items:
        return '<p style="color:var(--muted);margin:8px 0">No 3rd party apps are available.</p>'
    cards = ""
    for app, remote_version, metadata in items:
        installed = load_settings.is_installed(app)
        _path = load_settings.app_dir(app)
        if installed:
            local_version = _app_ver(_path)
            version = "v" + local_version if local_version else _fmt_size(_dir_size(_path))
            version_html = f'<span style="font-size:.75rem;color:var(--accent);font-weight:600;margin-left:6px">{version}</span>'
            update_available = bool(remote_version and local_version != remote_version)
            update_note = f'<div style="font-size:.7rem;color:var(--accent);margin-top:1px">&#x2192; v{remote_version} available</div>' if update_available else ""
            install_label = "Update" if update_available else "Reinstall"
            install_button = (
                f"<button class=\"btn btn-sm ibtn btn-update\"{_ibtn_attrs(install_label)} onclick=\"installthirdparty('{app}',event)\">{_ibtn_inner(install_label)}</button>"
                if update_available else
                f"<button class=\"btn btn-sm btn-warning ibtn\"{_ibtn_attrs(install_label)} onclick=\"installthirdparty('{app}',event)\">{_ibtn_inner(install_label)}</button>"
            )
            actions = (
                _run_button_html(app) +
                install_button +
                f"<button class=\"btn btn-sm\" style=\"background:#000;color:#fff;padding:7px 9px;box-shadow:none\" onclick=\"if(confirm('Delete {app}?'))_busyWait('/?delete={app}',event.currentTarget)\">&#x2715;</button>"
            )
            size_html = f'<div style="font-size:.7rem;color:var(--muted);margin-top:1px">{_fmt_size(_dir_size(_path))}</div>'
        else:
            version_html = f'<span style="font-size:.75rem;color:var(--accent);font-weight:600;margin-left:6px">v{remote_version}</span>' if remote_version else ""
            update_note = ""
            actions = f"<button class=\"btn btn-sm btn-success ibtn\"{_ibtn_attrs('Install')} onclick=\"installthirdparty('{app}',event)\">{_ibtn_inner('Install')}</button>"
            size_html = ""
        icon_html = _app_icon_html(metadata)
        details = _ver_detail_html(metadata, remote_version)
        name_html = f'<div><span class="download-name{"" if installed else " not-installed"}">{app}</span>{version_html}</div>'
        cards += (
            '<div class="download-item" style="flex-direction:column;align-items:stretch">'
            '<div style="display:flex;align-items:flex-start;justify-content:space-between">'
            f'<div style="display:flex;min-width:0;flex:1">{icon_html}<div style="min-width:0">{name_html}{size_html}{update_note}</div></div>'
            f'<div style="display:flex;gap:6px;flex-shrink:0;margin-left:8px">{actions}</div></div>'
            + details + '</div>'
        )
    return cards

@ampule.route("/f/third-party-readme")
def _f_third_party_readme(request):
    url = _THIRD_PARTY_APPS_RAW + "README.md"
    try:
        response = requests.get(url, headers={"User-Agent": "MatrixBox"}, timeout=10)
        try:
            if response.status_code != 200:
                raise RuntimeError("third-party README request returned HTTP " + str(response.status_code))
            readme = response.text
        finally:
            response.close()
    except Exception as e:
        print("third-party README error:", e)
        return (503, {"Content-Type": "text/plain; charset=utf-8"}, "Notice could not be loaded.")
    return (200, {"Content-Type": "text/plain; charset=utf-8"}, readme)

try: _SYSTEM_VERSION = load_settings.newest_version("/") or ""     # read once: it changes only with a restart
except Exception: _SYSTEM_VERSION = ""

# Under /system/, so it stays reachable from every navbar, app or not --
# polled every 30s.
@ampule.route("/system/state")
def _system_state(request):
    # For the pages: which app runs ("" on the start page), which app to start again after an
    # install ("" for the screensaver), whether a restart is about to happen, and a mark that
    # changes with every start of the board (so a page can tell that the restart is over).
    a = load_settings.app_running
    a = a if isinstance(a, str) else ""
    rerun = "" if a == str(settings.get("screensaver", "")) else a
    # Also for the phone app: the model (XS, X, 2X, XL), the address, the name on the WiFi
    # (host + ".local", see wlan.start_mdns), the board's own id (never the same on two boards)
    # and whether the LEDs are switched off.
    try:
        import wlan, wifi
        host, ip, bid = wlan.host_name(), str(wifi.radio.ipv4_address or ""), wlan.board_id()
    except Exception:
        host = ip = bid = ""
    # How many phones are paired (the phone app's list of boards on the WiFi says "set up by
    # another phone"), and whether an update the board carries out by itself runs (lib/updater.py).
    # (home automation that is paired counts as a service, not as a phone, since 1.101)
    try: phones = len([p for p in sys.modules["app_settings"]._phones() if p.get("kind", "phone") == "phone"])
    except Exception: phones = None
    try: updating = sys.modules["updater"].busy()
    except Exception: updating = False
    # For home automation (system 1.101): the system's version, the brightness step and the board's
    # top step, the WiFi signal, and whether a message shows (lib/message.py).
    bright, bright_max = _brightness()
    try: rssi = wifi.radio.ap_info.rssi
    except Exception: rssi = None
    try: msg = sys.modules["message"].showing()
    except Exception: msg = False
    return (200, {"Content-Type": "application/json"}, json.dumps({
        "version": _SYSTEM_VERSION, "brightness": bright, "brightness_max": bright_max, "rssi": rssi, "message": msg,
        "app": a, "rerun": rerun, "boot": _BOOT_ID,
        "restart": bool(getattr(load_settings, "restart_pending", False)),
        "reboot_required": _reboot_required(),     # new system files wait for a restart
        "model": _model(), "ip": ip, "host": host, "id": bid,
        "led_off": _led_is_off(), "phones": phones, "updating": updating}))   # asks the running app when it switches its own LEDs

# The Apps page and what it loads are system routes: they answer while an app runs too. (An app
# clears every other route. Installing, deleting and "Run" still need the start page: the page's
# buttons close the app first, see _whenHome in navbar().)
def _from_top_folder(fn):
    # While an app runs, the working folder is the app's own. The Apps page looks for the
    # installed apps by bare folder name, so it is built from the top folder.
    def run(request, *a):
        try: cwd = os.getcwd()
        except Exception: cwd = "/"
        if cwd == "/": return fn(request, *a)
        os.chdir("/")
        try: return fn(request, *a)
        finally:
            try: os.chdir(cwd)
            except Exception as e: print("back to the app's folder:", e)
    return run

_APPS_PAGE_ROUTES = ("/download", "/f/download", "/f/store", "/f/store-detail", "/f/third-party", "/f/third-party-readme")
for _p in _APPS_PAGE_ROUTES:
    ampule.promote_to_system_route(_p)
for _r in ampule.system_routes:
    for _p in _APPS_PAGE_ROUTES:
        if _r[0].match(_p):
            _r[1]["func"] = _from_top_folder(_r[1]["func"])
            break

@ampule.route("/system/rssi")
def _system_rssi(request):
    try:
        ai = wifi.radio.ap_info
        rssi = ai.rssi if ai else -100
    except:
        rssi = -100
    return (200, {"Content-Type": "text/plain"}, str(rssi))

# Polled every few seconds so a slow app's loop time shows up live.
@ampule.route("/system/perf")
def _system_perf(request):
    # The navbar polls this every few seconds, so it also carries the pop-up messages.
    p = _perf()
    p["notes"] = load_settings.pending_notices()
    return (200, {}, json.dumps(p))


####################################################
# DEBUG FUNKTIONER
####################################################

import cmd
import ai_chat
import filemanager
import wlan


@ampule.route('/system/favicon.svg')
def _favicon(request):
    return (200, {'Content-Type': 'image/svg+xml', 'Cache-Control': 'max-age=86400'}, _FAVICON_SVG)

@ampule.route("/settingsx")
def showsettings(request):
    return (200, {}, str(settings))

def _reboot_required():
    try:
        os.stat("/reboot_required")
        return True
    except OSError:
        return False

@ampule.route('/reset', method='POST')
def reset(request):
    try: os.remove("/reboot_required")
    except OSError: pass
    microcontroller.reset()

@ampule.route('/system/reset', method='POST')
def _system_reset(request):
    # Same restart, reachable while an app runs (Restart Device in the menu).
    return reset(request)

@ampule.route('/system/led', method='POST')
def led_toggle(request):
    # The switch of the web pages: each call switches over. With ?on=1 or ?on=0 (system 1.101, for
    # home automation) the display is switched on or off, and nothing happens when it already is.
    want = request.params.get("on") if request.params else None
    if want in ("0", "1") and _led_is_off() == (want == "0"):
        return (200, {"Content-Type": "application/json"}, json.dumps({"off": want == "0"}))
    off = _led_toggle()
    return (200, {"Content-Type": "application/json"}, json.dumps({"off": off}))


####################################################
# REPL
####################################################
import binascii

@ampule.route('/repl', method='POST')
def _repl(request):
    try:
        code = binascii.a2b_base64(request.body).decode()
        _repl_buf = []
        def _repl_print(*args, **kwargs):
            end = kwargs.get("end", "\n")
            sep = kwargs.get("sep", " ")
            _repl_buf.append(sep.join(str(a) for a in args) + end)
        ns = {"print": _repl_print}
        ns.update(globals())
        ns["print"] = _repl_print
        exec(code, ns)
        out = binascii.b2a_base64("".join(_repl_buf).encode()).decode().strip()
        return (200, {}, '{"ok":true,"output":"' + out + '"}')
    except Exception as e:
        out = binascii.b2a_base64(str(e).encode()).decode().strip()
        return (200, {}, '{"ok":false,"output":"' + out + '"}')


