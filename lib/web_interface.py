#from fetch_data import fetch
#from load_settings import savesettings
from __main__ import *
import __main__
from web_components import checkbox, save_button, password_field
import storage
try: _BOOT_ID = "".join(["%02x" % x for x in os.urandom(4)])
except Exception: _BOOT_ID = str(time.monotonic_ns())
#from main import connect_to_network
#import __main__
#print(dir(__main__))

# The round MatrixBOX mark (black LED-matrix disc, glowing orange M), drawn compactly: dots are zero-length round strokes.
_FAVICON_SVG = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 8 8"><defs><clipPath id="c"><circle cx="4" cy="4" r="4"/></clipPath><filter id="g" x="-60%" y="-60%" width="220%" height="220%"><feGaussianBlur stdDeviation=".125" result="a"/><feGaussianBlur in="SourceGraphic" stdDeviation=".34" result="b"/><feGaussianBlur in="SourceGraphic" stdDeviation=".75" result="d"/><feMerge><feMergeNode in="d"/><feMergeNode in="b"/><feMergeNode in="a"/><feMergeNode in="SourceGraphic"/></feMerge></filter><filter id="h" x="-20%" y="-20%" width="140%" height="140%"><feGaussianBlur stdDeviation=".13"/></filter></defs><g clip-path="url(#c)" fill="none" stroke-linecap="round"><rect width="8" height="8" fill="#000"/><path stroke="#2b2118" stroke-width=".72" d="M3 1h0M4 1h0M5 1h0M3 2h0M4 2h0M5 2h0M1 3h0M4 3h0M7 3h0M1 4h0M3 4h0M5 4h0M7 4h0M1 5h0M3 5h0M4 5h0M5 5h0M7 5h0M3 6h0M4 6h0M5 6h0M3 7h0M4 7h0M5 7h0"/><path stroke="#ff8a1f" stroke-width=".88" filter="url(#g)" d="M2 2h0M6 2h0M2 3h0M3 3h0M5 3h0M6 3h0M2 4h0M4 4h0M6 4h0M2 5h0M6 5h0M2 6h0M6 6h0"/><path stroke="#ffd9a0" stroke-width=".46" filter="url(#h)" d="M2 2h0M6 2h0M2 3h0M3 3h0M5 3h0M6 3h0M2 4h0M4 4h0M6 4h0M2 5h0M6 5h0M2 6h0M6 6h0"/></g></svg>'
exitbutton = """<html><head><meta charset="UTF-8"><meta name="viewport" content="width=device-width,initial-scale=1.0"><link rel="icon" type="image/svg+xml" href="/system/favicon.svg?v=3"><style>body{background:#e9e9e9;color:#121212;font-family:system-ui,sans-serif;display:flex;flex-direction:column;align-items:center;justify-content:center;min-height:100vh;gap:16px;margin:0}a.xbtn{display:inline-flex;align-items:center;gap:8px;padding:12px 28px;border-radius:10px;background:linear-gradient(135deg,#e03c3c,#ff6060);color:#fff;font-weight:700;font-size:.95rem;text-decoration:none;box-shadow:0 2px 14px rgba(224,60,60,.35)}.lbl{color:#6b6b6b;font-size:.75rem;text-transform:uppercase;letter-spacing:1.5px}</style></head><body><p class="lbl">App Running</p><a class="xbtn" href="/exit">&#x2715; Exit App</a>"""
backbutton = """<a class="back-btn" href="../">&#8592; Back</a>"""
bootloaderbutton = """<button class="btn btn-danger" onclick="if(confirm('Enter bootloader mode?'))fetch('/bootloader',{method:'POST'})">&#x26A1; Bootloader</button>"""
unlock = """<button type="button" class="btn btn-full btn-warning" onclick="fetch('/system/settings?unlock=true', {method: 'POST'})">Unlock disk</button>"""
# -- LED on/off toggle ---------------------------------------------------------
# The state lives in load_settings so clearscreen(), the file manager and apps can
# respect it. An app that switches its own screen (departures redraws and would
# light it again) registers load_settings.led_hook and does the switching itself.
def _led_is_off():
    hook = load_settings.led_hook
    if hook:
        try: return bool(hook(False))
        except Exception as e: print("led_hook:", e)
    return load_settings.led_off

def _led_toggle():
    hook = load_settings.led_hook
    if hook:
        try: return bool(hook(True))
        except Exception as e: print("led_hook:", e)
    load_settings.led_off = not load_settings.led_off
    load_screen.display.root_group.hidden = load_settings.led_off
    load_screen.display.refresh()
    return load_settings.led_off

def _get_installed_apps():
    apps = []
    for app in os.listdir("/"):
        if app == "LICENSE": continue
        if not "." in app:
            try:
                if not "__init__.py" in os.listdir("/" + app): continue
            except: continue
            apps.append(app)
    return apps

def _app_ver(path):
    try:
        best = ""
        for f in os.listdir(path):
            if f[0] == "v" and f[1:2].isdigit():
                ver = f[1:]
                if not best or ver > best: best = ver
        return best
    except: pass
    return ""

def _app_ver_data(path):
    try:
        for f in os.listdir(path):
            if f[0] == "v" and f[1:2].isdigit():
                with open((path if path.endswith("/") else path + "/") + f) as fh:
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

def _fmt_size(b):
    if b < 1024: return str(b) + " B"
    elif b < 1024*1024: return str(b // 1024) + " KB"
    else: return "{:.1f} MB".format(b / (1024*1024))

def _free_space():
    s = os.statvfs("/")
    return s[0] * s[3]  # block size * free blocks

def _space_needed(downloads):
    # Bytes of free storage an install needs for these (name, data, mode) files, counted from the
    # current folder. A file is written over the one it replaces, so only what it grows by counts
    # (in whole storage blocks). Text gets a little extra for letters that take two bytes.
    bs = os.statvfs("/")[0] or 512
    need = 0
    for fname, data, mode in downloads:
        try: old = os.stat(str(fname))[6]
        except OSError: old = 0
        new = len(data) + (len(data) // 50 if mode == "w" else 0)
        need += max(0, (new + bs - 1) // bs - (old + bs - 1) // bs) * bs
    return need + 4 * bs      # the new version marker and the folder entries

def _total_space():
    s = os.statvfs("/")
    return s[0] * s[2]  # block size * total blocks

def _run_button_html(app):
    # (when another app is running it is closed first: only the start page takes "run")
    return """<button class="btn btn-sm" onclick="run"""+app+"""()">Run</button>
<script>function run"""+app+"""() {
    function go(){fetch("/?run="""+app+"""", { method: "GET" }).then(() => {
        setTimeout(() => { window.location.href = "/"; }, 10);
    });}
    if(window._whenHome)_whenHome(go,go);else go();}</script>"""

def textbox(settings):
    """Builds settings fields as (main_html, app_html, adv_html) -- one
    group per card: plain settings, app behavior, and collapsed Advanced."""
    slider_cfg = {
        "width": {"min": 64, "max": 640, "step": 64},
        "height": {"min": 32, "max": 320, "step": 32},
    }
    hidden_keys = {"ai_provider", "ai_key", "ai_model", "repository_file", "dark_mode", "keep_setup_network"}
    # ssid/password/wifi_power/channel live in their own WiFi card
    # (wlan.config_card()) and rotation in the Quick Actions card
    # (_quick_actions_card()) -- none of them belong in this generic form.
    config_card_keys = {"ssid", "password", "wifi_power", "channel"}
    # Panel hardware -- normally auto-detected, grouped in Advanced with a warning.
    hardware_order = ["width", "height", "tiles", "color_correct"]
    other_advanced_order = ["repository_url", "enable_button"]
    advanced_keys = set(hardware_order) | set(other_advanced_order)
    app_group = []
    main_html = ""
    adv_items = {}
    for setting in settings:
        if setting in hidden_keys: continue
        if setting in config_card_keys: continue
        if setting == "rotation": continue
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
        elif setting == "enable_button":
            _on = str(val).lower() not in ("false", "0", "", "none")
            chunk = '<label>Enable button</label>' + checkbox("enable_button", _on, "Enable button", name="enable_button", zero_fallback=True)
        else:
            chunk = f"""<label for="{setting}">{setting}</label>
<input type="text" id="{setting}" name="{setting}" placeholder="{str(val)}">"""
        if is_adv:
            adv_items[setting] = chunk
        elif setting in ("autostart", "screensaver"):
            app_group.append(chunk)
        else:
            main_html += chunk
    app_html = "".join(app_group)
    if "color_correct" not in adv_items:
        _cv = settings.get("color_correct", False)
        _on = str(_cv).lower() not in ("false", "0", "", "none")
        adv_items["color_correct"] = '<label>Color correct</label>' + checkbox("color_correct", _on, "Swap G/B LED pins", onchange="fetch('/system/color_correct?v='+this.checked,{method:'POST'})")
    if "enable_button" not in adv_items:
        _eb = settings.get("enable_button", 1)
        _on = str(_eb).lower() not in ("false", "0", "", "none")
        adv_items["enable_button"] = '<label>Enable button</label>' + checkbox("enable_button", _on, "Enable button", name="enable_button", zero_fallback=True)
    hardware_html = "".join(adv_items[k] for k in hardware_order if k in adv_items)
    other_html = "".join(adv_items[k] for k in other_advanced_order if k in adv_items)
    adv_html = hardware_html + other_html
    if adv_html:
        # First thing shown on expanding, not buried after the fields it warns about.
        adv_html = ('<div style="font-size:.75rem;color:var(--muted);margin-bottom:10px">'
            "Panel size and color order are normally auto-detected on first boot "
            "&mdash; only change these if you know what you're doing.</div>") + adv_html
    return main_html, app_html, adv_html

def _draw_progress(current, total, filename, error=False, label="installing"):
    from load_screen import window, pset, font_mini
    w = display.width
    h = display.height

    # Draw filename on line 1 first (line=1 does NOT auto-refresh)
    name = filename.split("/")[-1]
    pprint(name, 1, color="orange", _refresh=False)
    # Draw progress bar (no refresh yet)
    bar_h = 4
    # The bar ends one dark row above the last text row ("Failed" is printed there): the same
    # distance on every display height. (On a 64-high display the text used to touch the bar.)
    _last_row_y = 6 * (int(5 * (h * 1 / 32)) - 1) + 1
    bar_y = min(h - bar_h - 9, _last_row_y - 2 - bar_h)
    bar_x = 1
    bar_w = w - 2
    for px in range(bar_x, bar_x + bar_w):
        pset(px, bar_y, 2)                 # frame in white
        pset(px, bar_y + bar_h, 2)
    for py in range(bar_y, bar_y + bar_h + 1):
        pset(bar_x, py, 2)
        pset(bar_x + bar_w - 1, py, 2)
    fill_w = int((bar_w - 2) * current / max(total, 1))
    for px in range(bar_x + 1, bar_x + 1 + fill_w):
        for py in range(bar_y + 1, bar_y + bar_h):
            pset(px, py, 7)
    # Draw label on line 0 LAST (line=0 auto-refreshes, showing complete frame)
    pprint(label + " " + str(current) + "/" + str(total), 0, color="brightwhite", _clearscreen=False)

def _bootstrapper_urls(app):
    """Returns (raw_url, file_list) if app/__init__.py has a # Bootstraps comment."""
    try:
        raw = api = None
        # Try local file first (reinstall), fall back to main repo (first install)
        content = None
        try:
            with open("/" + app + "/__init__.py") as f:
                content = f.read()
        except:
            r = requests.get(settings["repository_url"] + "apps/" + app + "/__init__.py", timeout=5)
            if r.status_code == 200:
                content = r.text
            r.close()
        if not content or not content.lstrip().startswith("# Bootstraps"):
            return None, None
        for line in content.split("\n"):
            line = line.strip()
            if line.startswith("_RAW"): raw = line.split('"')[1]
            elif line.startswith("_API"): api = line.split('"')[1]
        if not (raw and api): return None, None
        r = requests.get(api, headers={"User-Agent": "MatrixBOX"}, timeout=10)
        files = [i["path"] for i in json.loads(r.text)["tree"] if i["type"] == "blob"]
        r.close()
        return raw, files
    except: return None, None

def install_app(app, third_party=False, _retried=False):
    if app == "system": app = "/"
    _ext_prefix = ""
    if third_party:
        _ext_raw, _ext_files, _ext_prefix = _third_party_bootstrapper_urls(app)
    else:
        _ext_raw, _ext_files = _bootstrapper_urls(app) if app != "/" else (None, None)
    print("Install: ", app)
    applist = load_settings.latest_available_apps
    _files = _ext_files if _ext_files is not None else applist.get(app, [])
    no_of_files = len(_files)
    print("Applist: ", applist, " Files: ", no_of_files)
    os.chdir("/")
    if app != "/":
        try: os.mkdir(app)
        except: pass
        try: os.chdir(app)
        except: pass
    error_color = "green"
    _ok = False   # True only when every file was downloaded and written
    _stale = False   # True when the file list turned out to be older than the repository
    from load_screen import window
    try:
        try: microcontroller.cpu.frequency = 240000000
        except: pass
        clearscreen(False)
        # Pass 1: download all files, verify each returns 200
        downloads = []
        window.fill(0)
        for x, file in enumerate(_files):
            if "/" in file:
                parts = file.split("/")[:-1]
                path = ""
                for part in parts:
                    path = path + "/" + part if path else part
                    try: os.mkdir(path)
                    except: pass
            print("File: ", file)
            _draw_progress(x, no_of_files, file)
            _url = (_ext_raw + _ext_prefix + file) if _ext_raw else (settings["repository_url"] + ("apps/" + app + "/" if app != "/" else "") + file)
            resp = requests.get(_url)
            print(resp.status_code)
            if resp.status_code != 200:
                _draw_progress(x + 1, no_of_files, file, True)
                try: resp.close()
                except: pass
                # A file that is gone (404) usually means the file list in memory is from before
                # a release (the version file is renamed on every release). Fetch the list again
                # and, if it changed, start over once with the new one.
                if resp.status_code == 404 and not _retried and _ext_files is None:
                    downloads = None
                    gc.collect()
                    pprint("Updating file list", color="white", line=-1, _refresh=True)
                    _fresh = get_updates(force=True)
                    if _fresh and _fresh.get(app, []) != _files:
                        load_settings.latest_available_apps = _fresh
                        _stale = True
                        return
                pprint("Failed", color="white", line=-1, _refresh=True)
                _why = "Install of " + ("system" if app == "/" else str(app)) + " failed: " + file + " (http " + str(resp.status_code) + ")"
                load_settings.notify(_why, "error")
                load_settings.log_error(_why)
                time.sleep(2)   # readable before the start page comes back
                return
            if file.rsplit(".", 1)[-1] in ("mpy", "gif", "bmp", "png", "jpg", "bin", "raw"):
                downloads.append((file, bytearray(resp.content), "wb"))
            else:
                downloads.append((file, resp.text, "w"))
            _draw_progress(x + 1, no_of_files, file)
        # Pass 2: all downloads OK, write to disk
        window.fill(0)
        display.refresh()
        # Not enough storage: stop before the first write. A write that runs out of room leaves
        # a cut-off file behind, and the app (or the system) would not start with it.
        try: _need, _free = _space_needed(downloads), _free_space()
        except Exception as e:
            print("space check:", e); _need, _free = 0, 1
        if _need > _free:
            downloads = None
            gc.collect()
            pprint("Storage full", color="white", line=-1, _refresh=True)
            _why = ("Install of " + ("system" if app == "/" else str(app)) + " stopped: not enough storage (" + _fmt_size(_need) + " needed, "
                    + _fmt_size(_free) + " free). Nothing was changed. Delete an app or a downloaded skin and try again.")
            load_settings.notify(_why, "error")
            load_settings.log_error(_why)
            time.sleep(2)
            return
        for fname, data, mode in downloads:
            try:
                with open(str(fname), mode) as f: f.write(data)
            except Exception as e:
                error_color = "red"
                _why = "Install: could not write " + str(fname) + " (" + str(e) + ")"
                load_settings.notify(_why, "error")
                load_settings.log_error(_why)
        downloads = None
        _ok = error_color != "red"
        #gc.collect()
    finally:
        try: microcontroller.cpu.frequency = 180000000
        except: pass
        os.chdir("/")
        if _stale:
            return install_app(app, third_party, _retried=True)
        if not _ok:
            # Failed: nothing below applies. The old version marker stays, so the Apps page
            # still offers the update, and no restart is asked for.
            _back_to_home_screen()
            return
        # Readme and licence files that older versions downloaded: give the storage back
        for _junk in _REPO_ONLY_FILES:
            try: os.remove(("/" if app == "/" else "/" + app + "/") + _junk)
            except OSError: pass
        # Update cached version: local now matches remote
        try:
            r_vers = getattr(load_settings, 'remote_versions', {})
            if app == "/":
                r_ver = r_vers.get("/", "")
                if r_ver:
                    for _vdir in ("lib", "/"):
                        try:
                            for f in os.listdir(_vdir):
                                if f[0] == "v" and f[1:2].isdigit() and f[1:] != r_ver:
                                    try: os.remove((_vdir if _vdir == "/" else _vdir + "/") + f)
                                    except: pass
                        except: pass
            else:
                r_ver = r_vers.get(app, "")
                if r_ver:
                    for f in os.listdir(app):
                        if f[0] == "v" and f[1:2].isdigit() and f[1:] != r_ver:
                            try: os.remove(app + "/" + f)
                            except: pass
        except: pass
        if _ext_raw:
            try:
                with open("/" + app + "/.installed", "w") as f: f.write("")
            except: pass
        if app == "/":
            try:
                with open("reboot_required", "w") as f: f.write("")
            except OSError: pass
            # The new system files are only used after a restart: the main loop restarts the
            # board as soon as this request is answered (main.py, restart_pending).
            load_settings.restart_pending = True
        _back_to_home_screen()
        


def _back_to_home_screen():
    # After an install or a delete: the normal start page again (logo, IP, "Select app:"
    # and the first app), with the app list read afresh so a new app is in it.
    load_settings.installed_apps_list = []
    try: __main__.render_home_screen()
    except Exception as e:
        print("home screen:", e)
        window.fill(0)
        __main__.show_logo()

def _repo_api_base():
    """Derive GitHub API repo path from repository_url.
    e.g. 'https://raw.githubusercontent.com/matrixbox/matrixbox/refs/heads/main/'
    -> owner='matrixbox', repo='matrixbox'
    """
    url = settings["repository_url"]
    parts = url.replace("https://", "").split("/")
    return parts[1], parts[2]

_cached_apps = None
# The list of what GitHub offers is kept for ten minutes. (Until system 1.008 it was kept until
# the board restarted: a board that had opened the Apps page once never saw a newer version.)
_cached_at = 0
_CACHE_SECS = 600

def _cache_fresh():
    return _cached_apps is not None and time.monotonic() - _cached_at < _CACHE_SECS
_THIRD_PARTY_APPS_API = "https://api.github.com/repos/MatrixBOX-dev/3rd_party_apps/git/trees/main?recursive=1"
_THIRD_PARTY_APPS_RAW = "https://raw.githubusercontent.com/MatrixBOX-dev/3rd_party_apps/refs/heads/main/"

def _store_api_url():
    """Address of the repository's file list at GitHub ("" when repository_url is not a GitHub one)."""
    try:
        owner, repo = _repo_api_base()
        if "raw.githubusercontent.com" not in settings["repository_url"] or not owner or not repo: return ""
        return f"https://api.github.com/repos/{owner}/{repo}/git/trees/main?recursive=1"
    except Exception as e:
        print("store api url:", e)
        return ""

_REPO_ONLY_FILES = ("README.md", "LICENSE.md", "LICENSE", ".gitignore")

def _catalog_from_paths(paths):
    """Builds the catalogue ({app: [files]}, "/" = the system) from the repository's file paths
    and keeps it in RAM. The paths come from the board's own download (get_updates) or from the
    browser, which fetches them from GitHub itself so the board does not stop answering."""
    global _cached_apps, _cached_at
    apps = {}
    root_files = []
    for path in paths:
        if not isinstance(path, str) or not path or path[0] == "/" or "\\" in path or ".." in path.split("/"): continue
        parts = path.split("/")
        # Readme and licence files stay in the repository: a board has no use for them.
        if parts[-1] in _REPO_ONLY_FILES: continue
        if len(parts) == 1:
            root_files.append(parts[0])
            continue
        if parts[0] == "apps" and len(parts) > 2:
            dirname = parts[1]
            filename = "/".join(parts[2:])
        elif parts[0] == "lib":
            dirname = parts[0]
            filename = "/".join(parts[1:])
        else:
            continue
        if dirname not in apps: apps[dirname] = []
        apps[dirname].append(filename)
    # System = root files + lib folder
    system_files = root_files[:]
    if "lib" in apps:
        for f in apps["lib"]:
            system_files.append("lib/" + f)
    apps["/"] = system_files
    # Keep only dirs with __init__.py, "lib", or root "/"
    apps = {k: v for k, v in apps.items() if k in ("/", "lib") or "__init__.py" in v}
    # Extract remote versions from version files
    _remote_vers = {}
    for k, files in apps.items():
        for f in files:
            fn = f.split("/")[-1]
            if fn[0:1] == "v" and fn[1:2].isdigit():
                _remote_vers[k] = fn[1:]
                break
    if not system_files and len(apps) < 2:
        raise ValueError("the file list is empty")
    load_settings.remote_versions = _remote_vers
    # App metadata (description, icon, changelog) is loaded lazily per app by the page
    load_settings.remote_ver_data = {}
    _cached_apps = apps
    _cached_at = time.monotonic()
    return apps

def get_updates(force=False):
    global _cached_apps
    if _cache_fresh() and not force:
        return _cached_apps
    print(settings)
    try:
        owner, repo = _repo_api_base()
        url = f"https://api.github.com/repos/{owner}/{repo}/git/trees/main?recursive=1"
        resp = requests.get(url, headers={"User-Agent": "MatrixBox"}, timeout=10)
        try:
            if resp.status_code != 200:
                raise RuntimeError("catalog request returned HTTP " + str(resp.status_code))
            tree = json.loads(resp.text)["tree"]
        finally:
            resp.close()
        if not isinstance(tree, list):
            raise ValueError("catalog response does not contain a file tree")
        apps = _catalog_from_paths([item["path"] for item in tree if item["type"] == "blob"])
    except Exception as e:
        print("get_updates error:", e)
        apps = None
    return apps

def _get_third_party_apps():
    resp = requests.get(_THIRD_PARTY_APPS_API, headers={"User-Agent": "MatrixBox"}, timeout=10)
    try:
        if resp.status_code != 200:
            raise RuntimeError("third-party catalog request returned HTTP " + str(resp.status_code))
        tree = json.loads(resp.text)["tree"]
    finally:
        resp.close()
    if not isinstance(tree, list):
        raise ValueError("third-party catalog response does not contain a file tree")
    apps = set()
    for item in tree:
        path = item.get("path", "")
        parts = path.split("/")
        if (item.get("type") == "blob" and len(parts) == 2 and
                parts[1] == "__init__.py" and
                all(c in "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-" for c in parts[0])):
            apps.add(parts[0])
    return sorted(apps)

def _third_party_bootstrapper_urls(app):
    if not app or not all(c in "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-" for c in app):
        raise ValueError("invalid third-party app name")
    response = requests.get(_THIRD_PARTY_APPS_RAW + app + "/__init__.py",
                            headers={"User-Agent": "MatrixBox"}, timeout=10)
    try:
        if response.status_code != 200:
            raise RuntimeError("third-party app source returned HTTP " + str(response.status_code))
        content = response.text
    finally:
        response.close()
    raw = api = prefix = None
    for line in content.split("\n"):
        line = line.strip()
        if line.startswith("_RAW"):
            raw = line.split('"')[1]
        elif line.startswith("_API"):
            api = line.split('"')[1]
        elif line.startswith("_PREFIX"):
            prefix = line.split('"')[1]
    if not (raw and api and prefix):
        raise ValueError("third-party app is missing its _RAW, _API, or _PREFIX source")
    if prefix.startswith("/") or not prefix.endswith("/") or ".." in prefix.split("/"):
        raise ValueError("third-party app has an invalid _PREFIX")
    response = requests.get(api, headers={"User-Agent": "MatrixBOX"}, timeout=10)
    try:
        if response.status_code != 200:
            raise RuntimeError("third-party app file list returned HTTP " + str(response.status_code))
        tree = json.loads(response.text)["tree"]
    finally:
        response.close()
    if not isinstance(tree, list):
        raise ValueError("third-party app response does not contain a file tree")
    files = []
    for item in tree:
        path = item.get("path", "")
        if item.get("type") != "blob" or not path.startswith(prefix):
            continue
        relative_path = path[len(prefix):]
        if relative_path and not relative_path.startswith("/") and ".." not in relative_path.split("/"):
            files.append(relative_path)
    if not files:
        raise ValueError("third-party app has no downloadable files")
    return raw, files, prefix

def _third_party_app_metadata(app):
    raw, files, prefix = _third_party_bootstrapper_urls(app)
    version_files = [name for name in files
                     if name.startswith("v") and name[1:2].isdigit()]
    if not version_files:
        return raw, files, prefix, "", {}
    version_file = max(version_files)
    response = requests.get(raw + prefix + version_file,
                            headers={"User-Agent": "MatrixBox"}, timeout=10)
    try:
        if response.status_code != 200:
            raise RuntimeError("third-party app version info returned HTTP " + str(response.status_code))
        metadata = json.loads(response.text)
    finally:
        response.close()
    if not isinstance(metadata, dict):
        raise ValueError("third-party app version info is not an object")
    return raw, files, prefix, version_file[1:], metadata

def _ver_changes(data, ver, since=""):
    """[(version, [changes])] to show for version `ver`. With `since` (the installed version, when
    an update is waiting): every version after `since` up to `ver`, newest first."""
    out = []
    if since:
        try:
            lo, hi = float(since), float(ver)
            found = []
            for k in data:
                if k[:1] == "v" and isinstance(data[k], list) and data[k]:
                    try: f = float(k[1:])
                    except ValueError: continue
                    if lo < f <= hi: found.append((f, k))
            found.sort()
            out = [(k[1:], data[k]) for f, k in reversed(found)]
        except Exception as e:
            print("version notes:", e)
            out = []
    if not out and data.get("v" + ver): out = [(ver, data["v" + ver])]
    return out

def _ver_detail_html(data, ver, since=""):
    html = ""
    desc = data.get("description", "")
    if desc:
        html += '<div style="font-size:.75rem;color:var(--muted);margin-top:3px">' + desc + '</div>'
    for _v, changes in _ver_changes(data, ver, since):
        lines = "v" + _v + ":<br>" + "<br>".join(["-" + c for c in changes])
        html += '<div style="font-size:.71rem;color:#888;margin-top:4px;line-height:1.6">' + lines + '</div>'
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

def list_available_apps(apps):
    print("Apps: ", apps)
    load_settings.latest_available_apps = apps if apps is not None else {}
    if apps is None:
        return """<div style="text-align:center;padding:16px">
<p style="color:#ff7777;margin-bottom:12px">Store loading failed. Check your connection and try again.</p>
<button class="btn btn-sm btn-warning" onclick="_loadStore(true)">Try again</button>
</div>"""
    remote_vers = getattr(load_settings, 'remote_versions', {})
    sys_l = _app_ver("lib") or _app_ver("/")
    sys_r = remote_vers.get("/", "")
    sys_ver = 'v' + sys_l if sys_l else 'system'
    _sys_update = bool(sys_r and sys_l and sys_r != sys_l)
    if _sys_update:
        sys_ver += ' &#x2192; v' + sys_r
        sys_btn = '<button class="btn btn-sm" style="background:var(--accent);color:#000" onclick="installsystem(event)">Update</button>'
    else:
        sys_btn = '<button class="btn btn-sm btn-warning" onclick="installsystem(event)">Reinstall</button>'
    # What is new, under the row, as for the apps: with an update waiting the changes of every
    # version after the installed one, otherwise those of the installed version. The notes are
    # in the system's version file (v1.xxx in the top folder), fetched by the page like an app's.
    _rvd = getattr(load_settings, 'remote_ver_data', {})
    _sys_show = sys_r if _sys_update else (sys_l or sys_r)
    _sys_since = sys_l if _sys_update else ""
    _sys_vd = _rvd.get("system", {}) or _app_ver_data("/")
    applist = ('<div class="download-item" style="flex-direction:column;align-items:stretch"><div style="display:flex;align-items:flex-start;justify-content:space-between">'
               + '<div><span id="ic-system" style="display:contents"></span><span class="download-name">System</span><div style="font-size:.7rem;color:var(--accent);margin-top:2px">' + sys_ver + '</div></div>'
               + '<div style="flex-shrink:0;margin-left:8px">' + sys_btn + '</div>'
               + """<script>function installsystem(e){_busyWait("/?install=system",e.currentTarget)}</script></div>"""
               + '<div id="dt-system" data-ver="' + _sys_show + '" data-from="' + _sys_since + '">' + _ver_detail_html(_sys_vd, _sys_show, _sys_since) + '</div></div>')

    pending = []
    if sys_r and "system" not in _rvd: pending.append(["system", sys_r])
    for dir in apps:
        if dir == "/" or dir == "lib": continue
        r_ver = remote_vers.get(dir, "")
        if r_ver and dir not in _rvd: pending.append([dir, r_ver])

    for dir in apps:
        if dir == "/" or dir == "lib": continue
        r_ver = remote_vers.get(dir, "")
        if dir in os.listdir() and "__init__.py" in os.listdir(dir):
            sz = _fmt_size(_dir_size(dir))
            l_ver = _app_ver(dir)
            ver_info = 'v' + l_ver if l_ver else sz
            if r_ver and l_ver and r_ver != l_ver:
                ver_info += ' &#x2192; v' + r_ver
                upd_btn = '<button class="btn btn-sm" style="background:var(--accent);color:#000" onclick="install'+dir+'(event)">Update</button>'
            else:
                upd_btn = '<button class="btn btn-sm btn-warning" onclick="install'+dir+'(event)">Reinstall</button>'
            _vd = getattr(load_settings, 'remote_ver_data', {}).get(dir, {}) or _app_ver_data(dir)
            # an update is waiting: show what the new version brings (every version after the installed one)
            _upd = bool(r_ver and l_ver and r_ver != l_ver)
            _show, _since = (r_ver, l_ver) if _upd else (l_ver or r_ver, "")
            _vdh = _ver_detail_html(_vd, _show, _since)
            _vn = f'v{l_ver}' if l_ver else ''
            _vn_span = f'<span style="font-size:.75rem;color:var(--accent);font-weight:600;margin-left:6px">{_vn}</span>' if _vn else ''
            _upd_note = f'<div style="font-size:.7rem;color:var(--accent);margin-top:1px">&#x2192; v{r_ver} available</div>' if (r_ver and l_ver and r_ver != l_ver) else ''
            _icon_html = '<span id="ic-' + dir + '" style="display:contents">' + _app_icon_html(_vd) + '</span>'
            _vrow = f'<div><span class="download-name">{dir}</span>{_vn_span}</div><div style="font-size:.7rem;color:var(--muted);margin-top:1px">{sz}</div>{_upd_note}'
            applist += f'<div class="download-item" style="flex-direction:column;align-items:stretch"><div style="display:flex;align-items:flex-start;justify-content:space-between"><div style="display:flex;min-width:0;flex:1">{_icon_html}<div style="min-width:0">{_vrow}</div></div><div style="display:flex;gap:6px;flex-shrink:0;margin-left:8px">' + _run_button_html(dir) + upd_btn + """<button class="btn btn-sm" style="background:#000;color:#fff;padding:7px 9px;box-shadow:none" onclick="if(confirm('Delete """+dir+"""?'))del"""+dir+"""(event)">&#x2715;</button>
<script>function install"""+dir+"""(e){_busyWait("/?install="""+dir+"""",e.currentTarget)}
function del"""+dir+"""(e){_busyWait("/?delete="""+dir+"""",e.currentTarget)}</script></div></div>""" + '<div id="dt-' + dir + '" data-ver="' + _show + '" data-from="' + _since + '">' + _vdh + '</div></div>'
        else:
            _vd = getattr(load_settings, 'remote_ver_data', {}).get(dir, {})
            _vdh = _ver_detail_html(_vd, r_ver)
            _vn_span = f'<span style="font-size:.75rem;color:var(--accent);font-weight:600;margin-left:6px">v{r_ver}</span>' if r_ver else ''
            _icon_html = '<span id="ic-' + dir + '" style="display:contents">' + _app_icon_html(_vd) + '</span>'
            _vrow = f'<div><span class="download-name not-installed">{dir}</span>{_vn_span}</div>'
            applist += f'<div class="download-item" style="flex-direction:column;align-items:stretch"><div style="display:flex;align-items:flex-start;justify-content:space-between"><div style="display:flex;min-width:0;flex:1">{_icon_html}<div style="min-width:0">{_vrow}</div></div>' + """<button class="btn btn-sm btn-success" style="flex-shrink:0;margin-left:8px" onclick="install"""+dir+"""(event)">Install</button>
<script>function install"""+dir+"""(e){_busyWait("/?install="""+dir+"""",e.currentTarget)}</script></div>""" + '<div id="dt-' + dir + '" data-ver="' + r_ver + '">' + _vdh + '</div></div>'
    if pending:
        # in front of the list, so the last app stays the last element and gets no divider line
        applist = "<div id='sd-pending' hidden data-base='" + settings["repository_url"] + "' data-apps='" + json.dumps(pending) + "'></div>" + applist
    return applist


NAV_CSS = """
#toasts{position:fixed;left:0;right:0;bottom:18px;z-index:300;display:flex;flex-direction:column;align-items:center;gap:8px;pointer-events:none;padding:0 14px}
.toast{pointer-events:auto;max-width:440px;width:100%;background:#000;color:#fff;border-left:5px solid #ff8a1f;border-radius:10px;padding:12px 14px;font-size:.86rem;font-weight:600;line-height:1.35;box-shadow:0 6px 24px rgba(0,0,0,.35);cursor:pointer}
.toast-error{border-left-color:#e03c3c}
.navbar{--text:#fff;--muted:#a8a8a8;--border:rgba(255,255,255,.2);--surface:#0c0c0c;--surface2:#161616;--surface3:#2a2a2a;--shadow:0 4px 24px rgba(0,0,0,.5);position:sticky;top:0;z-index:100;background:#000;padding:0 16px;display:flex;align-items:center;height:52px;gap:6px;backdrop-filter:blur(16px);-webkit-backdrop-filter:blur(16px)}
.nav-brand{font-weight:800;font-size:.9rem;color:#fff;margin-right:6px;text-decoration:none;letter-spacing:-.2px;flex-shrink:0}
.nav-size{background:#fff;color:#000;font-size:.62rem;font-weight:800;letter-spacing:.6px;line-height:1;padding:5px 7px;border-radius:6px;text-decoration:none;margin-right:8px;flex-shrink:0}
.nav-size:hover{opacity:.85}
.nav-sep{color:var(--muted);opacity:.5;margin-right:6px;font-size:.85rem;flex-shrink:0}
.nav-title{font-weight:600;font-size:.9rem;color:var(--muted);min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.nav-link{color:var(--muted);text-decoration:none;font-size:.76rem;padding:5px 9px;border-radius:7px;transition:color .15s,background .15s;font-weight:500}
.nav-link:hover{color:var(--text);background:var(--surface2)}
.nav-spacer{flex:1}
.nav-info{color:var(--muted);font-size:.68rem;letter-spacing:.2px;text-align:right;line-height:1.4;flex-shrink:0}
.nav-info span{display:block}
.nav-perf{color:var(--muted);font-size:.68rem;letter-spacing:.2px;line-height:1.4;min-height:32px;display:flex;flex-direction:column;justify-content:center;flex-shrink:0}
.nav-perf-row{display:flex;gap:6px}
.nav-perf-label{opacity:.6;min-width:30px}
.sig{display:flex;flex-direction:column-reverse;align-items:center;justify-content:center;gap:3px;margin:0 14px;height:32px;flex-shrink:0}
.sig i{display:block;width:5px;height:5px;background:rgba(255,255,255,.25);border-radius:1px}
.sig i.on{background:#00c853}
.nav-x{color:var(--muted);font-size:1rem;font-weight:700;text-decoration:none;width:32px;height:32px;display:flex;align-items:center;justify-content:center;border-radius:8px;border:1px solid var(--border);background:none;cursor:pointer;transition:color .15s,border-color .15s,background .15s;margin-left:4px;flex-shrink:0}
.nav-x:hover{color:#ff6060;border-color:rgba(255,96,96,.4);background:rgba(255,96,96,.08)}
.nav-theme:hover{color:#fff;border-color:rgba(255,255,255,.5);background:rgba(255,255,255,.08)}
html:not(.dark) .nav-theme .ti-sun,html.dark .nav-theme .ti-moon{display:none}
.nav-menu{position:relative;flex-shrink:0}
.nav-menu-list{display:none;position:absolute;top:46px;right:0;background:var(--surface2);border:1px solid var(--border);border-radius:var(--r);box-shadow:var(--shadow);min-width:170px;padding:6px;flex-direction:column;gap:2px;z-index:101}
.nav-menu-list.open{display:flex}
.nav-menu-item{color:var(--text);text-decoration:none;font-size:.8rem;padding:8px 10px;border-radius:7px;display:flex;align-items:center;gap:8px;background:none;border:none;width:100%;text-align:left;cursor:pointer;font-family:inherit}
.nav-menu-item:hover{background:var(--surface3)}
.nav-menu-item.led-off{color:#ff4040}
.ro-badge{display:inline-block;color:#ff4b4b;font-size:.62rem;font-weight:800;letter-spacing:.8px;padding:2px 6px;border:1px solid rgba(255,75,75,.5);border-radius:5px;background:rgba(255,75,75,.1);margin-right:6px;vertical-align:middle;flex-shrink:0}
.nav-menu-item.reboot-needed{animation:reboot-blink 1s ease-in-out infinite}
.nav-icon{width:18px;height:18px;flex-shrink:0;display:block}
.nav-menu-info{display:none;padding:6px 10px 10px;margin-bottom:4px;border-bottom:1px solid var(--border);color:var(--muted);font-size:.68rem;letter-spacing:.2px;line-height:1.6}
.nav-menu-info>span{display:block}
@media (max-width:480px){
.nav-info,.nav-perf{display:none}
.nav-menu-info{display:block}
}
.wifi-nav{position:relative;flex-shrink:0}
.wifi-nav>summary{height:30px;display:flex;align-items:center;padding:0 8px;border:1px solid var(--border);border-radius:8px;color:var(--muted);font-size:.65rem;letter-spacing:.3px;white-space:nowrap;list-style:none;cursor:pointer}
.wifi-nav>summary::-webkit-details-marker{display:none}
.wifi-nav[open]>summary{color:var(--text);border-color:var(--accent)}
.wifi-nav-panel{--text:#121212;--muted:#6b6b6b;--border:#d8d8d8;--surface:#fff;--surface2:#f6f6f6;--surface3:#ececec;--shadow:0 4px 24px rgba(0,0,0,.25);color:var(--text);position:absolute;right:0;top:calc(100% + 8px);width:min(300px,calc(100vw - 28px));padding:12px;background:var(--surface);border:1px solid var(--border);border-radius:var(--r-lg);box-shadow:var(--shadow);z-index:110;display:flex;flex-direction:column;gap:8px}
.wifi-nav-row{display:flex;align-items:center;justify-content:space-between}
.wifi-nav-panel label{font-size:.68rem;color:var(--muted)}
.wifi-nav-panel select,.wifi-nav-panel input{width:100%;height:34px;padding:0 8px;font-size:.8rem;color:var(--text);background:var(--surface2);border:1px solid var(--border);border-radius:8px;font-family:inherit}
.wifi-nav-rescan{background:none;border:1px solid var(--border);border-radius:6px;color:var(--muted);cursor:pointer;width:28px;height:24px;font-size:.85rem}
.wifi-nav-rescan:hover{color:var(--text)}
.wifi-nav-rescan:disabled{opacity:.4}
.wifi-nav-connect{height:34px;border-radius:8px;border:none;background:#000;color:#fff;font-weight:600;cursor:pointer;font-family:inherit}
.wifi-nav-connect:disabled{opacity:.5}
@keyframes reboot-blink{0%,100%{color:#ff6060;border-color:rgba(255,96,96,.7);background:rgba(255,96,96,.15)}50%{color:var(--muted);border-color:var(--border);background:transparent}}
.nav-x.reboot-needed{animation:reboot-blink 1s ease-in-out infinite}
"""


def css():
    return """
:root{--bg:#e9e9e9;--surface:#fff;--surface2:#f6f6f6;--surface3:#ececec;--accent:#ff8a1f;--accent2:#ff8a1f;--text:#121212;--muted:#6b6b6b;--border:#d8d8d8;--r:10px;--r-lg:12px;--shadow:0 2px 10px rgba(0,0,0,.06)}
*{box-sizing:border-box;margin:0;padding:0}
body{background:var(--bg);color:var(--text);font-family:'Segoe UI',system-ui,-apple-system,sans-serif;min-height:100vh;padding-bottom:40px}
""" + NAV_CSS + """
.page{max-width:480px;margin:0 auto;padding:16px 14px}
.logo{text-align:center;padding:26px 0 18px}
.logo h1{font-size:1.8rem;font-weight:800;color:var(--text);letter-spacing:-.5px}
.logo p{color:var(--muted);font-size:.82rem;margin-top:6px}
.card{background:var(--surface);border:1px solid var(--border);border-radius:var(--r-lg);padding:16px;margin-bottom:10px;box-shadow:var(--shadow)}
.section-title{font-size:.65rem;color:var(--muted);text-transform:uppercase;letter-spacing:1.4px;font-weight:700;margin-bottom:12px;padding-bottom:8px;border-bottom:1px solid var(--border)}
.app-item,.download-item{display:flex;align-items:center;justify-content:space-between;padding:10px 0;border-bottom:1px solid var(--border)}
.app-item:last-child,.download-item:last-child{border-bottom:none}
.app-name{font-size:.92rem;font-weight:500;text-transform:capitalize;color:var(--text)}
.download-name{font-size:.92rem;font-weight:500;color:var(--text)}
.download-name.not-installed{font-weight:300}
label{display:block;font-size:.67rem;color:var(--muted);text-transform:uppercase;letter-spacing:.9px;margin:13px 0 5px;font-weight:600}
input[type="text"],input[type="password"],select{width:100%;background:var(--surface2);border:1.5px solid var(--border);border-radius:var(--r);padding:10px 12px;color:var(--text);font-size:.93rem;outline:none;transition:border-color .15s,box-shadow .15s;-webkit-appearance:none}
input[type="text"]:focus,input[type="password"]:focus,select:focus{border-color:var(--accent);box-shadow:0 0 0 3px rgba(255,138,31,.2)}
.pw-wrap{position:relative}
.pw-wrap input[type="password"],.pw-wrap input[type="text"],.pw-wrap select{padding-right:38px}
.pw-toggle{position:absolute;right:4px;top:50%;transform:translateY(-50%);background:none;border:none;cursor:pointer;font-size:1rem;line-height:1;padding:6px;color:var(--muted)}
.pw-toggle svg{width:18px;height:18px;display:block}
.pw-toggle .pw-off{display:none}
.pw-toggle.shown .pw-off{display:inline}
.pw-toggle:hover{color:var(--text)}
.pw-toggle.spinning{animation:spin-centered .6s linear infinite}
@keyframes spin-centered{to{transform:translateY(-50%) rotate(360deg)}}
select option{background:var(--surface2)}
.range-wrap{display:flex;align-items:center;gap:10px;margin-top:5px}
.range-wrap input[type="range"]{flex:1;-webkit-appearance:none;appearance:none;height:5px;border-radius:3px;background:var(--surface3);outline:none}
.range-wrap input[type="range"]::-webkit-slider-thumb{-webkit-appearance:none;width:18px;height:18px;border-radius:50%;background:#000;cursor:pointer;border:2px solid #fff;box-shadow:0 1px 4px rgba(0,0,0,.3)}
.range-val{min-width:34px;text-align:center;font-size:.85rem;font-weight:700;color:var(--text);background:var(--surface2);padding:3px 7px;border-radius:7px}
.toggle-row{display:flex;align-items:center;justify-content:space-between;gap:12px;padding:10px 0;border-bottom:1px solid var(--border)}
.toggle-row:last-child{border-bottom:none}
.toggle-row label{margin:0}
.app-behavior .toggle-row{border-bottom:none;padding:4px 0 8px}
.toggle-row .toggle-label{font-size:.85rem;color:var(--text);text-transform:none;letter-spacing:0;font-weight:500;flex:1}
.switch{position:relative;display:inline-block;width:42px;height:24px;flex-shrink:0}
.switch input{opacity:0;width:0;height:0;position:absolute}
.switch .slider{position:absolute;cursor:pointer;inset:0;background:#cfcfcf;border-radius:24px;transition:.2s;border:1px solid transparent}
.switch .slider:before{content:"";position:absolute;height:18px;width:18px;left:2px;top:2px;background:#fff;border-radius:50%;transition:.2s}
.switch input:checked+.slider{background:#000}
.switch input:checked+.slider:before{transform:translateX(18px);background:#fff;box-shadow:0 1px 4px rgba(0,0,0,.4)}
details>summary{display:flex;align-items:center;gap:6px;cursor:pointer;color:var(--muted);font-size:.7rem;line-height:1.2;text-transform:uppercase;letter-spacing:1.2px;font-weight:700;list-style:none;padding:4px 0}
details>summary::-webkit-details-marker{display:none}
details>summary .caret{display:inline-block;font-size:.6rem;transition:transform .15s}
details[open]>summary{margin-bottom:8px;color:var(--text)}
details[open]>summary .caret{transform:rotate(180deg)}
.swatch-row{display:flex;align-items:center;gap:8px;margin-top:6px;flex-wrap:wrap}
.color-swatch{width:26px;height:26px;border-radius:7px;border:2px solid var(--border);cursor:pointer;transition:transform .1s,border-color .1s}
.color-swatch:hover,.color-swatch.active{transform:scale(1.15);border-color:#000}
input[type="color"]{width:36px;height:36px;border:2px solid var(--border);border-radius:8px;background:var(--surface2);cursor:pointer;padding:2px;-webkit-appearance:none}
input[type="color"]::-webkit-color-swatch-wrapper{padding:0;border-radius:5px}
input[type="color"]::-webkit-color-swatch{border:none;border-radius:5px}
.btn{display:inline-flex;align-items:center;justify-content:center;gap:6px;padding:9px 18px;border:none;border-radius:var(--r);font-size:.86rem;font-weight:600;cursor:pointer;transition:opacity .15s,transform .1s,box-shadow .15s;color:#fff;background:#000;text-decoration:none;box-shadow:none}
.btn:hover{opacity:.88;transform:translateY(-1px)}
.btn:active{transform:translateY(0);opacity:1;box-shadow:none}
.btn-sm{padding:6px 12px;font-size:.8rem}
.btn-full{width:100%;padding:12px;font-size:.93rem;margin-top:10px}
.btn-danger{background:linear-gradient(135deg,#e03c3c,#ff6060);color:#fff;box-shadow:0 2px 12px rgba(224,60,60,.3)}
.btn-success{background:#000;color:#fff;box-shadow:none}
.btn-warning{background:#000;color:#fff;box-shadow:none}
.btn-ghost{background:var(--surface2);border:1px solid var(--border);color:var(--text);box-shadow:none}
.btn-ghost:hover{border-color:var(--accent);background:var(--surface3)}
.seg{display:flex;background:var(--surface2);border-radius:var(--r);padding:3px;gap:2px;border:1px solid var(--border)}
.seg button{flex:1;padding:6px 10px;border:none;border-radius:8px;font-size:.8rem;font-weight:600;cursor:pointer;background:none;color:var(--muted);transition:all .15s}
.seg button.on{background:#000;color:#fff}
.action-row{display:flex;gap:8px;flex-wrap:wrap}.action-row-fill{flex-wrap:nowrap}.action-row-fill .btn{flex:1;min-width:0;padding-left:4px;padding-right:4px;justify-content:center;text-align:center}
.settings-actions{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,3fr);gap:8px}
.settings-actions .btn{min-width:0;padding-left:4px;padding-right:4px}
.settings-actions .btn-warning{font-size:.8rem}
.back-btn{display:inline-flex;align-items:center;gap:6px;color:var(--muted);text-decoration:none;font-size:.83rem;padding:8px 13px;border-radius:var(--r);background:var(--surface);border:1px solid var(--border);margin-top:14px;transition:color .15s,border-color .15s}
.back-btn:hover{color:var(--text);border-color:var(--accent)}
.error-msg{color:#ff7070;font-size:.82rem;margin-top:10px;text-align:center}
.page a:not(.btn):not(.back-btn){color:var(--accent);font-weight:600}
@keyframes spin{to{transform:rotate(360deg)}}
.busy-bar{display:inline-block;width:56px;height:6px;border-radius:3px;vertical-align:middle;background:linear-gradient(90deg,rgba(255,255,255,.25) 0 40%,#fff 40% 60%,rgba(255,255,255,.25) 60%);background-size:250% 100%;animation:busy-slide 1s ease-in-out infinite}
@keyframes busy-slide{from{background-position:100% 0}to{background-position:0 0}}
@keyframes store-pulse{0%,100%{box-shadow:0 0 0 0 rgba(255,138,31,0)}60%{box-shadow:0 0 0 5px rgba(255,138,31,.3)}}
.busy-warn{position:fixed;top:52px;left:0;right:0;background:var(--accent);color:#000;text-align:center;font-weight:700;font-size:.86rem;padding:10px;z-index:200;letter-spacing:.3px}
""" + _dark_css()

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

def _sig_bars(rssi):
    n = 5 if rssi > -45 else 4 if rssi > -55 else 3 if rssi > -65 else 2 if rssi > -75 else 1 if rssi > -85 else 0
    bars = ''.join(f'<i class="{"on" if i < n else ""}"></i>' for i in range(5))
    return f'<span class="sig" id="sig" title="{rssi} dBm">{bars}</span>'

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
    "x": '<path d="M18 6 6 18M6 6l12 12"/>',
    "terminal": '<polyline points="4 17 10 11 4 5"/><line x1="12" y1="19" x2="20" y2="19"/>',
    "download": '<path d="M12 3v12"/><path d="M7 10l5 5 5-5"/><path d="M5 21h14"/>',
    "sun": '<circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"/>',
    "moon": '<path d="M20 14.5A8.5 8.5 0 1 1 9.5 4a7 7 0 0 0 10.5 10.5z"/>',
    "sparkle": '<path d="M12 3l1.8 5.2L19 10l-5.2 1.8L12 17l-1.8-5.2L5 10l5.2-1.8z"/><path d="M19 17v4M17 19h4"/>',
}

def _nav_icon(name):
    return f'<svg class="nav-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">{_NAV_ICON_PATHS[name]}</svg>'

_WIFI_NAV_JS = """
(function(){
  var ss=document.getElementById('nav-ssid'); if(!ss) return;
  var man=document.getElementById('nav-ssid-manual'), pw=document.getElementById('nav-password');
  var rs=document.getElementById('nav-rescan'), cn=document.getElementById('nav-connect');
  function sendSSID(v,ch){fetch('/system/wifi/ssid?v='+encodeURIComponent(v)+'&channel='+(ch||''),{method:'POST'});}
  function applySel(){
    if(ss.value==='__manual__'){man.style.display='block';return;}
    man.style.display='none';
    sendSSID(ss.value, ss.options[ss.selectedIndex].getAttribute('data-ch'));
  }
  ss.addEventListener('change',applySel);
  man.addEventListener('blur',function(){if(man.value)sendSSID(man.value,'');});
  pw.addEventListener('blur',function(){if(pw.value)fetch('/system/wifi/password?v='+encodeURIComponent(pw.value),{method:'POST'});});
  rs.addEventListener('click',function(){
    var cur=ss.value==='__manual__'?man.value:ss.value;
    rs.disabled=true;
    fetch('/system/wifi/scan?current='+encodeURIComponent(cur)).then(function(r){return r.text();})
      .then(function(h){ss.innerHTML=h;applySel();}).finally(function(){rs.disabled=false;});
  });
  cn.addEventListener('click',function(){
    cn.disabled=true;
    fetch('/system/wifi/connect').then(function(){location.reload();}).catch(function(){cn.disabled=false;});
  });
})();
"""

def _wifi_nav():
    # WiFi menu in the navbar, on every page and app. Uses the same
    # /system/wifi/* routes as the settings card (wlan.py), so it writes the
    # shared settings. The picker starts with the stored network only; the
    # rescan button scans on demand (scanning while connected can drop the AP).
    import wlan
    ssid = str(settings.get("ssid", ""))
    return ('<details class="wifi-nav">'
            '<summary title="WiFi">&#9881; WiFi</summary>'
            '<div class="wifi-nav-panel">'
            '<div class="wifi-nav-row"><label for="nav-ssid">Network</label>'
            '<button type="button" class="wifi-nav-rescan" id="nav-rescan" title="Rescan for networks">&#x21bb;</button></div>'
            '<select id="nav-ssid">' + wlan._current_options(ssid) + '</select>'
            '<input type="text" id="nav-ssid-manual" placeholder="Network name" style="display:none">'
            '<label for="nav-password">Password</label>'
            '<input type="password" id="nav-password" placeholder="Enter password" autocomplete="off">'
            '<button type="button" class="wifi-nav-connect" id="nav-connect">Connect</button>'
            '</div>'
            '<script>' + _WIFI_NAV_JS + '</script>'
            '</details>')

def _size_box():
    # Which MatrixBOX model the display is set up as; a tap opens the system settings.
    try:
        w, h = int(settings.get("width", 0)), int(settings.get("height", 0))
        size = {(64, 32): "XS", (128, 32): "X", (192, 32): "XL", (128, 64): "2X"}.get((w, h)) or f"{w}x{h}"
    except Exception:
        return ""
    return f'<a class="nav-size" href="/system/settings" title="Display size - open settings">{size}</a>'

def navbar(title=None, app=False):
    # Shared navbar: logo always top-left (doubles as back/home), only the
    # title and the menu's last item (Restart Device vs Exit App) vary.
    ip = str(wifi.radio.ipv4_address) if wifi.radio.ipv4_address else "OFFLINE"
    rssi = _rssi()
    perf = _perf()
    ro_badge = '<span class="ro-badge" title="Filesystem is read-only">READ-ONLY</span>' if storage.getmount("/").readonly else ""
    led_item = f'<button class="nav-menu-item{" led-off" if _led_is_off() else ""}" id="ledbtn" onclick="fetch(\'/system/led\',{{method:\'POST\'}}).then(function(r){{return r.json()}}).then(function(j){{var b=document.getElementById(\'ledbtn\');if(j.off){{b.classList.add(\'led-off\')}}else{{b.classList.remove(\'led-off\')}}}})">{_nav_icon("bulb")} LED</button>'
    try:
        with open("/reboot_required"): _reboot_cls = " reboot-needed"
    except OSError: _reboot_cls = ""
    # /system/reset also answers while an app runs (an app only keeps the /system/ routes).
    # (the page then waits for the board and reloads by itself, see _waitRestart below)
    action_item = f'<button class="nav-menu-item{_reboot_cls}" onclick="if(confirm(\'Restart?\')){{var z=function(){{}};fetch(\'/system/reset\',{{method:\'POST\'}}).then(z,z);_waitRestart()}}">{_nav_icon("refresh")} Restart Device</button>'
    burger_cls = _reboot_cls
    if app:
        action_item = f'<a class="nav-menu-item" href="/exit">{_nav_icon("x")} Exit App</a>' + action_item
    has_page_title = title and title != "MatrixBox"
    # Always rendered; hidden client-side when already on "/" (script below) --
    # that's the true home page when idle, or an app's own root page when one
    # is running, and either way "Home" there would just reload the same page.
    home_item = f'<a class="nav-menu-item" id="nav-home-item" href="/">{_nav_icon("home")} Home</a>'
    # The Apps page also answers while an app runs (its addresses are system routes, see the
    # end of this file). Its buttons close the app first, see _whenHome below.
    download_item = f'<a class="nav-menu-item" href="/download">{_nav_icon("download")} Apps</a>'
    # Light/dark skin of the web pages, on every page and app. The icon shows the skin a
    # click switches to. (The route answers with a redirect to the settings page, which
    # the board should not have to build here: "manual" leaves it unfollowed.)
    # Both icons are in the button; html.dark decides which one shows. _theme() (below) flips the skin in place.
    _to = "light" if _dark_enabled() else "dark"
    theme_btn = (f'<button class="nav-x nav-theme" id="themebtn" title="Switch to the {_to} skin" aria-label="Switch to the {_to} skin" onclick="_theme()">'
                 f'<span class="ti ti-sun">{_nav_icon("sun")}</span><span class="ti ti-moon">{_nav_icon("moon")}</span></button>')
    # Plain link, not SPA nav() -- that only swaps #content, leaving this navbar stale.
    logo = '<a class="nav-brand" href="/">Matrix<span style="color:#ff8a1f;font-weight:900">BOX</span></a>' + _size_box()
    left = f'{logo}<span class="nav-sep">/</span><span class="nav-title">{title}</span>' if has_page_title else logo
    return f"""<nav class="navbar">
{left}
<div class="nav-spacer"></div>
<div class="nav-info">{ro_badge}<span id="clk"></span><span>{ip}</span></div>
{_sig_bars(rssi)}
{_wifi_nav()}
<div class="nav-perf" id="perf" title="Main loop time / free memory">
<div class="nav-perf-row"><span class="nav-perf-label">LOOP</span><span id="perf-loop">{perf['loop_ms']}ms</span></div>
<div class="nav-perf-row"><span class="nav-perf-label">MEM</span><span id="perf-mem">{perf['mem_pct']}% ({perf['mem_free']} free)</span></div>
</div>
{theme_btn}
<div class="nav-menu">
<button class="nav-x{burger_cls}" onclick="var m=this.nextElementSibling;var willOpen=!m.classList.contains('open');document.querySelectorAll('.nav-menu-list.open').forEach(function(e){{e.classList.remove('open')}});if(willOpen)m.classList.add('open');event.stopPropagation();" title="Menu">{_nav_icon("menu")}</button>
<div class="nav-menu-list">
<div class="nav-menu-info"><span id="clk2"></span><span id="ip2">{ip}</span><span>LOOP <span id="perf-loop2">{perf['loop_ms']}ms</span></span><span>MEM <span id="perf-mem2">{perf['mem_pct']}%</span></span></div>
{home_item}
<a class="nav-menu-item" href="/system/settings">{_nav_icon("settings")} Settings</a>
{led_item}
<a class="nav-menu-item" href="/system/fm">{_nav_icon("folder")} File Manager</a>
<a class="nav-menu-item" href="/system/cmd">{_nav_icon("terminal")} Terminal</a>
<a class="nav-menu-item" href="/chat">{_nav_icon("sparkle")} Agent</a>
{download_item}
{action_item}
</div>
</div>
</nav>
<script>function _ck(){{var d=new Date(),h=d.getHours(),m=d.getMinutes(),t=(h<10?'0':'')+h+':'+(m<10?'0':'')+m;var c=document.getElementById('clk');if(c)c.textContent=t;var c2=document.getElementById('clk2');if(c2)c2.textContent=t;}}_ck();setInterval(_ck,15000);
function _rs(){{fetch('/system/rssi').then(function(r){{return r.text()}}).then(function(v){{var s=document.getElementById('sig');if(!s)return;var r=parseInt(v),n=r>-45?5:r>-55?4:r>-65?3:r>-75?2:r>-85?1:0;s.title=r+' dBm';var b=s.querySelectorAll('i');for(var i=0;i<b.length;i++){{if(i<n)b[i].classList.add('on');else b[i].classList.remove('on');}}}}).catch(function(){{}});}}_rs();setInterval(_rs,30000);
function _toast(t,k){{var b=document.getElementById('toasts');if(!b){{b=document.createElement('div');b.id='toasts';document.body.appendChild(b)}}var d=document.createElement('div');d.className='toast'+(k==='error'?' toast-error':'');d.textContent=t;d.onclick=function(){{d.remove()}};b.appendChild(d);setTimeout(function(){{d.remove()}},k==='error'?12000:5000)}}
function _notes(a){{if(!a||!a.length)return;var s=[];try{{s=JSON.parse(sessionStorage.getItem('mbx_notes')||'[]')}}catch(e){{}}a.forEach(function(n){{if(s.indexOf(n[0])<0){{s.push(n[0]);_toast(n[1],n[2])}}}});try{{sessionStorage.setItem('mbx_notes',JSON.stringify(s.slice(-30)))}}catch(e){{}}}}
function _pf(){{fetch('/system/perf').then(function(r){{return r.json()}}).then(function(j){{_notes(j.notes);var l=document.getElementById('perf-loop'),m=document.getElementById('perf-mem'),l2=document.getElementById('perf-loop2'),m2=document.getElementById('perf-mem2');if(l)l.textContent=j.loop_ms+'ms';if(m)m.textContent=j.mem_pct+'% ('+j.mem_free+' free)';if(l2)l2.textContent=j.loop_ms+'ms';if(m2)m2.textContent=j.mem_pct+'%';}}).catch(function(){{}});}}_pf();setInterval(_pf,3000);
document.addEventListener('click',function(){{document.querySelectorAll('.nav-menu-list.open').forEach(function(e){{e.classList.remove('open')}})}});
var _BOOT='{_BOOT_ID}';
function _state(){{var c=window.AbortController?new AbortController():null,t=setTimeout(function(){{if(c)c.abort()}},2500);return fetch('/system/state',c?{{cache:'no-store',signal:c.signal}}:{{cache:'no-store'}}).then(function(r){{clearTimeout(t);if(!r.ok||r.redirected)throw 0;return r.json()}},function(e){{clearTimeout(t);throw e}})}}
function _whenHome(cb,fail,say){{_state().then(function(s){{if(!s.app){{cb('');return}}var n=0;if(say)say(s.app);function w(){{_state().then(function(t){{if(!t.app)cb(s.rerun||'');else if(++n<40)setTimeout(w,500);else fail()}},function(){{if(++n<40)setTimeout(w,500);else fail()}})}}fetch('/exit').then(w,w)}},function(){{cb('')}})}}
function _waitRestart(){{var w=document.createElement('div');w.style.cssText='position:fixed;top:52px;left:0;right:0;background:#ff8a1f;color:#000;text-align:center;font-weight:700;font-size:.86rem;padding:10px;z-index:200';w.textContent='Restarting... this page reloads by itself';document.body.appendChild(w);var n=0;function p(){{_state().then(function(s){{if(s.boot!==_BOOT||++n>=45)location.reload();else setTimeout(p,1500)}},function(){{if(++n>=45)location.reload();else setTimeout(p,1500)}})}}setTimeout(p,3000)}}
if(location.pathname==='/'){{var _h=document.getElementById('nav-home-item');if(_h)_h.remove();}}</script>
{_THEME_JS}"""

_THEME_JS = """<script>function _apToggle(b){var on=b.getAttribute('data-on')!=='1';b.setAttribute('data-on',on?'1':'0');b.textContent='Setup network: '+(on?'On':'Off');fetch('/system/wifi/ap_toggle',{redirect:'manual'}).catch(function(){location.reload()})}function _theme(){var h=document.documentElement,on=!h.classList.contains('dark'),b=document.getElementById('themebtn');h.classList.toggle('dark',on);var t='Switch to the '+(on?'light':'dark')+' skin';if(b){b.title=t;b.setAttribute('aria-label',t)}document.querySelectorAll('[data-dark]').forEach(function(e){e.textContent='Dark mode: '+(on?'On':'Off')});fetch('/system/darkmode',{redirect:'manual'}).catch(function(){location.reload()})}</script>"""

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

def _dark_css():
    return """
html.dark{--bg:#0f0f14;--surface:#18181f;--surface2:#22222b;--surface3:#2c2c2c;--text:#f5f5f5;--muted:#a8a8b3;--border:#333}
html.dark .wifi-nav-panel{--text:#f5f5f5;--muted:#a8a8b3;--surface:#18181f;--surface2:#22222b;--surface3:#2c2c2c;--border:#333}
html.dark body, html.dark .page { background:#0f0f14 !important; color:#f5f5f5 !important; }
html.dark .card { background:#18181f !important; color:#f5f5f5 !important; border-color:#333 !important; }
html.dark .section-title, html.dark h1, html.dark h2, html.dark h3, html.dark label, html.dark p, html.dark span:not([style]), html.dark td, html.dark th, html.dark summary { color:#f5f5f5 !important; }
html.dark input, html.dark select, html.dark textarea { background:#22222b !important; color:#ffffff !important; border-color:#555 !important; }
html.dark .switch .slider{background:#3a3a44}
html.dark .switch input:checked+.slider{background:#000;border-color:#9a9aa5}
html.dark .btn:not(.btn-ghost):not(.btn-danger):not(.btn-outline-secondary){background:#ff8a1f !important;color:#000 !important;box-shadow:none}
html.dark .btn:not(.btn-ghost):not(.btn-danger):not(.btn-outline-secondary) span,html.dark .btn:not(.btn-ghost):not(.btn-danger):not(.btn-outline-secondary) svg{color:#000 !important}
"""

def _darkmode_card():
    label = "On" if _dark_enabled() else "Off"
    return ('<div class="card"><div class="section-title">Display Theme</div>'
            '<button type="button" class="btn btn-full" '
            'onclick="fetch(\'/system/darkmode\').then(function(){location.reload()})">'
            'Dark mode: ' + label + '</button></div>')

@ampule.route("/system/darkmode", method="GET")
def darkmode_toggle(request):
    settings["dark_mode"] = 0 if _dark_enabled() else 1
    savesettings(settings)
    try:
        import os
        os.remove("/dark_mode.txt")   # the old flag file is no longer used
    except OSError:
        pass
    return (302, {"Location": "/system/settings"}, "")

def header(title="Settings", app=False):
    nav = navbar(title, app)
    return f"""<!DOCTYPE html>
<html lang="en"{_html_cls()}>
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <link rel="icon" type="image/svg+xml" href="/system/favicon.svg?v=3">
    <title>{title}</title>
    <style>{css()}</style>
</head>
<body>{nav}<div class="page">"""

def footer(back=False):
    back_html = backbutton if back else ""
    return f"""{back_html}</div></body></html>"""

def _shell(content, title="MatrixBox", frag="/f/apps", app=False):
    nav = navbar(title, app)
    return f"""<!DOCTYPE html>
<html lang="en"{_html_cls()}><head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<link rel="icon" type="image/svg+xml" href="/system/favicon.svg?v=3">
<title>{title}</title>
<style>{css()}</style>
</head>
<body>{nav}<div class="page" id="content">{content}</div>
<script>
function _run(c){{var sc=c.querySelectorAll('script');for(var i=0;i<sc.length;i++){{var n=document.createElement('script');n.textContent=sc[i].textContent;document.head.appendChild(n)}}}}
function nav(u){{var c=document.getElementById('content');c.innerHTML='<div style="display:flex;justify-content:center;padding:60px 0"><span style="display:inline-block;width:28px;height:28px;border:3px solid var(--surface3);border-top-color:var(--accent);border-radius:50%;animation:spin .6s linear infinite"></span></div>';fetch(u).then(function(r){{return r.text()}}).then(function(h){{c.innerHTML=h;_run(c);var p=u.replace('/f/apps','/').replace('/f/','/');history.pushState({{f:u}},'',p);window.scrollTo(0,0)}})}}
window.addEventListener('popstate',function(e){{var u=e.state&&e.state.f||'{frag}';fetch(u).then(function(r){{return r.text()}}).then(function(h){{var c=document.getElementById('content');c.innerHTML=h;_run(c)}})}});
history.replaceState({{f:'{frag}'}},'');
function sav(e){{e.preventDefault();var b=new URLSearchParams(new FormData(e.target)).toString();fetch('/system/settings',{{method:'POST',body:b,headers:{{'Content-Type':'application/x-www-form-urlencoded'}}}}).then(function(){{nav('/f/apps')}})}}
</script></body></html>"""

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

def _dark_button():
    label = "On" if _dark_enabled() else "Off"
    return ('<button type="button" class="btn btn-sm" '
            'onclick="_theme()" data-dark="1">'
            'Dark mode: ' + label + '</button>')

def _quick_actions_card():
    # Rotate + screen-size presets, shared between the home page's
    # disconnected-state card and /system/settings' own -- previously
    # duplicated with different headings ("Screen Size" vs "Quick
    # Actions") and home missing the rotate button entirely.
    rotate_btn = '<button class="btn btn-sm" onclick="fetch(\'/system/rotate\',{method:\'POST\'}).then(()=>{{var v=document.getElementById(\'v_rotation\');if(v){{var c=parseInt(v.textContent)||0;c=(c+90)%360;v.textContent=c;var s=document.getElementById(\'rotation\');if(s)s.value=c;}}}});">90&deg;</button>'
    return ('<div class="card"><div class="section-title">Quick Actions</div>'
            '<div class="action-row action-row-fill">' + _preset_buttons() + '</div>'
            '<div class="action-row action-row-fill" style="margin-top:8px">' + rotate_btn + _dark_button() + wlan.ap_button() + '</div></div>')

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
    for app in os.listdir("/"):
        if app == "LICENSE": continue
        if not "." in app:
            try:
                if not "__init__.py" in os.listdir("/" + app): continue
            except: continue
            ver = _app_ver(app)
            ver_html = f'<div style="font-size:.7rem;color:var(--muted);margin-top:2px">v{ver}</div>' if ver else ''
            installed_apps += f'<div class="app-item"><div><span class="app-name">{app}</span>{ver_html}</div>' + _run_button_html(app) + """</div>"""
    if not installed_apps:
        installed_apps = '<p style="color:var(--muted);text-align:center;padding:16px 0 8px;font-size:.9rem">No apps installed yet</p><div style="text-align:center;padding-bottom:8px"><button class="btn btn-sm btn-success" style="animation:store-pulse 2.5s ease-in-out infinite" onclick="nav(\'/f/download\')">&#x2B07; Visit the Store</button></div>'
    return top_html + """<div class="logo">
    <h1><span>Matrix</span><span style="color:#ff8a1f;font-weight:900">BOX</span></h1>
    <p>Select an app to launch</p>
</div>
<div class="card">
    <div class="section-title">Installed Apps</div>
    """ + installed_apps + """
</div>
<button class="btn btn-full btn-success" onclick="nav('/f/download')">&#x2B07; Download Apps</button>
"""

def select_app():
    return _shell(_apps_content())

@ampule.route('/', method="POST")
def webinterface_post(request):
    global settings
    print("POSTED! ", request.params)
    # Query actions must not be consumed by the settings-body parser.
    if not any(key in request.params for key in ("unlock", "delete", "install")):
        try:
            parsed_data = ampule.parse_qs(request.body)
            request.params = parsed_data
            print(parsed_data)
            print("POSTED body:", request.body)
            for setting in parsed_data:
                if parsed_data[setting] or setting in ("autostart", "screensaver"):
                    try:
                        val = parsed_data[setting]
                        if setting not in ("autostart", "screensaver") and setting in settings and type(settings[setting]) is int:
                            val = int(val)
                        settings[setting] = val
                    except: pass
            clearscreen(True)
            if not savesettings(settings):
                wlan.STATUS = "Couldn't save settings (read-only filesystem)"
                load_settings.notify(wlan.STATUS, "error")
            clearscreen(False)
            __main__.autostart = settings.get("autostart", False)
            __main__.screensaver_app = settings.get("screensaver", "")
            try: apply_display_settings()
            except Exception as e: print("apply_display_settings:", e)
            render_home_screen()
            return (200, {}, """<meta http-equiv="refresh" content="0; url=../" />""")
        except: pass

    try: 
        if "unlock" in request.params:
            try: 
                with open("/unlock","w") as f: f.write("")
            except OSError as e:
                print("Unlock failed:", e)
                return (500, {}, "Couldn't unlock filesystem: couldn't write /unlock")
            import safemode
        if "delete" in request.params:
            dir = request.params["delete"]
            error_color = "white"
            from load_screen import window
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
            if error_color == "red":
                _why = "Could not delete all files of " + str(request.params["delete"])
                load_settings.notify(_why, "error")
                load_settings.log_error(_why)
            _back_to_home_screen()
        if "install" in request.params:
            print(request.params["install"])
            install_app(request.params["install"], request.params.get("third_party") == "1")
    except Exception as e: print(e)
    return (200, {}, """<meta http-equiv="refresh" content="0; url=../" />""")

@ampule.route('/bootloader', method='POST')
def bootloader(request):
    import microcontroller
    microcontroller.on_next_reset(microcontroller.RunMode.BOOTLOADER)
    microcontroller.reset()
    return (200, {}, "None")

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
            savesettings(settings)
            try: apply_display_settings()
            except Exception as e: print("apply_display_settings:", e)
            render_home_screen()
    return (200, {}, "")

@ampule.route("/system/color_correct", method='POST')
def color_correct(request):
    if request.params and "v" in request.params:
        settings["color_correct"] = request.params["v"] == "true"
        savesettings(settings)
        try: apply_display_settings()
        except Exception as e: print("apply_display_settings:", e)
        render_home_screen()
    return (200, {}, "")

@ampule.route("/system/rotate", method='POST')
def rotate(request):
    if request.params and "v" in request.params:
        new_r = int(request.params["v"])
    else:
        new_r = (display.rotation + 90) % 360
    settings["rotation"] = new_r
    display.rotation = new_r
    clearscreen(lines=True)
    try: __main__.render_home_screen()
    except:
        pprint("Rotated: " + str(new_r), line=0)
        pprint("Size: " + str(display.width) + "x" + str(display.height))
    return (200, {}, "")

def _settings_content():
    global settings
    main_html, app_html, adv_html = textbox(settings)
    # Skip a card with no fields -- otherwise just a title over dead space.
    main_card =f'<div class="card"><div class="section-title">Device Settings</div>{main_html}</div>' if main_html else ""
    app_card = f'<div class="card"><div class="section-title">App Behavior</div><div class="app-behavior">{app_html}</div></div>' if app_html else ""
    adv_card = f'<div class="card"><details><summary>Advanced <span class="caret">&#9660;</span></summary>{adv_html}</details></div>' if adv_html else ""
    return """<div class="logo"><h1>Settings</h1><p>Configure your device</p></div>
""" + _quick_actions_card() + wlan.config_card() + f"""
<form id="settingsform" onsubmit="sav(event)">
{main_card}
{app_card}
{adv_card}
</form>
""" + '<div class="settings-actions">' + unlock + save_button(form_id="settingsform") + '</div>'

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

def _download_content(force=False):
    free = _free_space()
    total = _total_space()
    free_s = _fmt_size(free)
    used_pct = int((total - free) * 100 // total) if total else 0
    bar = f'<div style="margin-top:8px;height:7px;border-radius:4px;background:var(--surface3);overflow:hidden"><div style="height:100%;width:{used_pct}%;background:var(--accent);border-radius:4px"></div></div><div style="display:flex;justify-content:space-between;font-size:.68rem;color:var(--muted);margin-top:4px"><span>{used_pct}% used</span><span>{free_s} free</span></div>'
    # Render instantly from the in-RAM catalog; otherwise the page loads first and
    # the slow GitHub fetch happens in /f/store while a spinner is shown.
    if _cache_fresh() and not force:
        apps = list_available_apps(_cached_apps)
        # cached list is already in the page; start detail loading once the helpers below exist
        store_js = "_sdStart();"
    else:
        apps = '<div style="display:flex;justify-content:center;align-items:center;gap:10px;padding:24px 0;color:var(--muted);font-size:.85rem"><span style="display:inline-block;width:18px;height:18px;border:2px solid var(--surface3);border-top-color:var(--accent);border-radius:50%;animation:spin .6s linear infinite"></span>Loading apps...</div>'
        store_js = "_loadStore(" + ("true" if force else "false") + ");"
    return """<div class="logo"><h1>Apps</h1><p>Install or update apps</p></div>
<div class="card" style="padding:12px"><span style="font-size:.8rem;color:var(--muted)">Storage</span>""" + bar + """</div>
<div class="card"><div class="section-title" style="display:flex;justify-content:space-between;align-items:center">Available<button class="btn btn-sm" title="Ask GitHub again for new versions" onclick="_loadStore(true)">Check for updates</button></div><div id="store-list">""" + apps + """</div></div>
<div class="card"><div class="section-title">Download 3rd party apps</div>
<p id="third-party-readme" style="font-size:.85rem;color:var(--muted);line-height:1.6;white-space:pre-line">Loading notice...</p>
<div id="third-party-content" style="margin-top:12px"><div style="display:flex;justify-content:flex-end"><button class="btn btn-sm" onclick="_loadThirdPartyApps(this)">Load 3rd party apps</button></div></div></div>
<script>
function _busyWait(url,btn){
    var old=btn.innerHTML;btn.disabled=true;btn.innerHTML='<span class="busy-bar"></span>';
    var w=document.createElement('div');w.className='busy-warn';w.textContent='\\u26A0 Writing to disk \\u2014 do not turn off!';document.body.appendChild(w);
    var warn=w.textContent;
    function fail(){w.remove();btn.innerHTML=old;btn.disabled=false}
    function done(){w.remove();nav('/f/download')}
    // A running app is closed first (installing needs the start page), and started again afterwards.
    // After a system update the board restarts by itself: the page waits for it and reloads.
    function act(was){
        w.textContent=warn;
        fetch(url,{method:"POST"}).then(function(){
            if(url.indexOf('install=system')>=0){
                _state().then(function(s){if(s.restart){w.remove();_waitRestart()}else done()},function(){w.remove();_waitRestart()});
            }else if(was&&url.indexOf('delete='+was)<0)fetch('/?run='+encodeURIComponent(was)).then(done,done);
            else done();
        }).catch(fail);
    }
    if(window._whenHome)_whenHome(act,fail,function(a){w.textContent='Closing '+a+'...'});else act('');}
function installthirdparty(app,e){_busyWait("/?install="+encodeURIComponent(app)+"&third_party=1",e.currentTarget)}
function _sdIcon(v){
    var e=v.emoji||'',i=v.icon,n;
    if(e){n=document.createElement('span');n.style.cssText='font-size:.95rem;margin-right:5px;flex-shrink:0';n.textContent=e;return n;}
    if(typeof i!=='string'||!i)return null;
    if(i.charAt(0)==='<'){n=document.createElement('div');n.style.cssText='width:20px;height:20px;flex-shrink:0;margin-right:6px;border-radius:4px;overflow:hidden';n.innerHTML=i.replace('<svg ','<svg width="100%" height="100%" ');return n;}
    n=document.createElement('img');n.src='data:'+(i.indexOf('/9j/')===0?'image/jpeg':'image/png')+';base64,'+i;n.width=20;n.height=20;
    n.style.cssText='width:20px;height:20px;border-radius:4px;object-fit:cover;flex-shrink:0;margin-right:6px;vertical-align:middle';return n;
}
function _sdApply(a,v){
    var ic=document.getElementById('ic-'+a),dt=document.getElementById('dt-'+a);
    if(!ic||!dt||!v||typeof v!=='object')return;
    var n=_sdIcon(v),p,c,k;
    ic.textContent='';
    dt.textContent='';
    if(v.description){p=document.createElement('div');p.style.cssText='font-size:.75rem;color:var(--muted);margin-top:3px';p.textContent=v.description;dt.appendChild(p);}
    // data-from (the installed version, when an update waits): every version after it, newest first
    var ver=dt.getAttribute('data-ver'),fr=dt.getAttribute('data-from'),list=[],lo,hi,f,j;
    if(fr){
        lo=parseFloat(fr);hi=parseFloat(ver);
        for(k in v){if(k.charAt(0)==='v'&&Array.isArray(v[k])&&v[k].length){f=parseFloat(k.slice(1));if(f>lo&&f<=hi)list.push([f,k.slice(1),v[k]]);}}
        list.sort(function(a,b){return b[0]-a[0]});
    }
    if(!list.length&&v['v'+ver]&&v['v'+ver].length)list=[[0,ver,v['v'+ver]]];
    for(j=0;j<list.length;j++){
        c=list[j][2];
        p=document.createElement('div');p.style.cssText='font-size:.71rem;color:#888;margin-top:4px;line-height:1.6';
        p.appendChild(document.createTextNode('v'+list[j][1]+':'));
        for(k=0;k<c.length;k++){p.appendChild(document.createElement('br'));p.appendChild(document.createTextNode('-'+c[k]));}
        dt.appendChild(p);
    }
}
function _sdStart(){
    var m=document.getElementById('sd-pending');
    if(!m)return;
    var apps=JSON.parse(m.getAttribute('data-apps'));
    m.removeAttribute('id');
    _sdRun(m.getAttribute('data-base'),apps);
}
function _sdRun(base,apps){
    var miss=[];
    function get(u){return fetch(u).then(function(r){
        if(r.status===404)return null;
        if(!r.ok)throw new Error(r.status);
        return r.text().then(function(t){try{return JSON.parse(t)}catch(e){return null}});
    });}
    function slow(i){
        if(i>=miss.length)return;
        if(!document.getElementById('dt-'+miss[i]))return;
        get('/f/store-detail?app='+encodeURIComponent(miss[i])).then(function(d){_sdApply(miss[i],d)}).catch(function(){}).then(function(){slow(i+1)});
    }
    Promise.all(apps.map(function(x){
        return get(base+(x[0]==='system'?'':'apps/'+x[0]+'/')+'v'+x[1]).then(function(d){_sdApply(x[0],d)}).catch(function(){miss.push(x[0])});
    })).then(function(){slow(0)});
}
// GitHub is asked by the browser, not by the board: while the board downloads, it answers nothing
// else (up to a minute on a weak WiFi signal). The board only downloads when the browser cannot.
var _GH_STORE=""" + json.dumps(_store_api_url()) + """,_GH_TP_API=""" + json.dumps(_THIRD_PARTY_APPS_API) + """,_GH_TP_RAW=""" + json.dumps(_THIRD_PARTY_APPS_RAW) + """;
function _gh(u,asText){
    var c=window.AbortController?new AbortController():null,t=setTimeout(function(){if(c)c.abort()},8000);
    return fetch(u,c?{signal:c.signal}:{}).then(function(r){
        if(!r.ok)throw new Error('HTTP '+r.status);
        return asText?r.text():r.json();
    }).then(function(d){clearTimeout(t);return d},function(e){clearTimeout(t);throw e});
}
function _storeFromGitHub(){
    if(!_GH_STORE)return Promise.reject(new Error('no GitHub address'));
    return _gh(_GH_STORE).then(function(d){
        var p=[],i,x;
        if(!d||!d.tree||!d.tree.length)throw new Error('no file list');
        for(i=0;i<d.tree.length;i++){x=d.tree[i];if(x.type==='blob'&&(x.path.indexOf('/')<0||/^(apps|lib)\\//.test(x.path)))p.push(x.path);}
        if(!p.length)throw new Error('no files');
        return fetch('/f/store',{method:'POST',body:JSON.stringify(p)});
    }).then(function(r){if(!r.ok)throw new Error('board refused the list');return r;});
}
function _loadStore(force){
    var box=document.getElementById('store-list');
    if(!box)return;
    box.innerHTML='<div style="display:flex;justify-content:center;align-items:center;gap:10px;padding:24px 0;color:var(--muted);font-size:.85rem"><span style="display:inline-block;width:18px;height:18px;border:2px solid var(--surface3);border-top-color:var(--accent);border-radius:50%;animation:spin .6s linear infinite"></span>Loading apps...</div>';
    _storeFromGitHub().catch(function(){return fetch('/f/store'+(force?'?reload=1':''));})
    .then(function(r){return r.text().then(function(h){if(!r.ok)throw new Error(h);return h;})})
    .then(function(h){if(!document.body.contains(box))return;box.innerHTML=h;_run(box);_sdStart();})
    .catch(function(){if(!document.body.contains(box))return;box.innerHTML='<div style="text-align:center;padding:16px"><p style="color:#ff7777;margin-bottom:12px">Store loading failed. Check your connection and try again.</p><button class="btn btn-sm btn-warning" onclick="_loadStore(true)">Try again</button></div>';});
}
function _thirdPartyFromGitHub(){
    var ok=/^[A-Za-z0-9_-]+$/;
    return _gh(_GH_TP_API).then(function(d){
        var names=[],i,p;
        if(!d||!d.tree)throw new Error('no file list');
        for(i=0;i<d.tree.length;i++){p=d.tree[i].path.split('/');if(d.tree[i].type==='blob'&&p.length===2&&p[1]==='__init__.py'&&ok.test(p[0])&&names.indexOf(p[0])<0)names.push(p[0]);}
        names.sort();
        return Promise.all(names.map(function(a){
            return _gh(_GH_TP_RAW+a+'/__init__.py',true).then(function(src){
                var m={},re=/^[ \\t]*(_RAW|_API|_PREFIX)[^"\\n]*"([^"]*)"/gm,q;
                while((q=re.exec(src)))m[q[1]]=q[2];
                if(!m._RAW||!m._API||!m._PREFIX)throw new Error('no source');
                return _gh(m._API).then(function(t){
                    var vf='',j,rel;
                    for(j=0;j<t.tree.length;j++){
                        if(t.tree[j].type!=='blob'||t.tree[j].path.indexOf(m._PREFIX)!==0)continue;
                        rel=t.tree[j].path.slice(m._PREFIX.length);
                        if(/^v[0-9]/.test(rel)&&rel>vf)vf=rel;
                    }
                    if(!vf)return [a,'',{}];
                    return _gh(m._RAW+m._PREFIX+vf).then(function(v){
                        var o={};
                        if(v&&v.description)o.description=v.description;
                        if(v&&v[vf])o[vf]=v[vf];
                        return [a,vf.slice(1),o];
                    });
                });
            }).catch(function(){return [a,'',{}];});
        }));
    }).then(function(rows){return fetch('/f/third-party',{method:'POST',body:JSON.stringify(rows)});})
    .then(function(r){if(!r.ok)throw new Error('board refused the list');return r;});
}
function _loadThirdPartyApps(btn){
    var box=document.getElementById('third-party-content');
    btn.disabled=true;btn.textContent='Loading...';
    _thirdPartyFromGitHub().catch(function(){return fetch('/f/third-party');})
    .then(function(r){return r.text().then(function(h){if(!r.ok)throw new Error(h);return h;})})
    .then(function(h){box.innerHTML=h;_run(box);})
    .catch(function(){box.innerHTML='<p style="color:#ff7777;margin:8px 0">3rd party apps failed to load.</p><button class="btn btn-sm btn-warning" onclick="_loadThirdPartyApps(this)">Try again</button>';});
}
function _loadThirdPartyReadme(){
    var notice=document.getElementById('third-party-readme');
    if(!notice)return;
    notice.textContent='Loading notice...';
    _gh(_GH_TP_RAW+'README.md',true).catch(function(){
        return fetch('/f/third-party-readme').then(function(r){
            return r.text().then(function(text){if(!r.ok)throw new Error(text);return text;});
        });
    }).then(function(text){notice.textContent=text;})
    .catch(function(){
        notice.innerHTML='Notice could not be loaded. <button class="btn btn-sm btn-warning" onclick="_loadThirdPartyReadme()">Try again</button>';
    });
}
""" + store_js + """_loadThirdPartyReadme();
</script>"""

@ampule.route('/download')
def download(request):
    force = request.params.get("reload") == "1"
    # (also answered while an app runs: the menu then offers "Exit App")
    return (200, {}, _shell(_download_content(force), "Apps", "/f/download", app=bool(load_settings.app_running)))

@ampule.route("/f/apps")
def _f_apps(request):
    return (200, {}, _apps_content())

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
        paths = json.loads(request.body)
        if not isinstance(paths, list): raise ValueError("not a list of paths")
        apps = _catalog_from_paths(paths)
    except Exception as e:
        print("store file list from the browser:", e)
        return (400, {"Content-Type": "text/plain; charset=utf-8"}, "File list not usable")
    return (200, {}, list_available_apps(apps))

@ampule.route("/f/store-detail")
def _f_store_detail(request):
    # Fallback for browsers that cannot reach raw.githubusercontent.com directly
    app = request.params.get("app", "")
    # "system": the system's own version file, which is in the top folder of the repository
    _path = "" if app == "system" else "apps/" + app + "/"
    ver = getattr(load_settings, 'remote_versions', {}).get("/" if app == "system" else app, "")
    if not ver or app in ("/", "lib"):
        return (404, {}, "{}")
    cache = getattr(load_settings, 'remote_ver_data', None)
    if cache is None:
        cache = load_settings.remote_ver_data = {}
    if app not in cache:
        try:
            vr = requests.get(settings["repository_url"] + _path + "v" + ver, headers={"User-Agent": "MatrixBox"}, timeout=5)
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
        installed = False
        try:
            installed = "__init__.py" in os.listdir("/" + app)
        except OSError:
            pass
        if installed:
            local_version = _app_ver("/" + app)
            version = "v" + local_version if local_version else _fmt_size(_dir_size("/" + app))
            version_html = f'<span style="font-size:.75rem;color:var(--accent);font-weight:600;margin-left:6px">{version}</span>'
            update_available = bool(remote_version and local_version != remote_version)
            update_note = f'<div style="font-size:.7rem;color:var(--accent);margin-top:1px">&#x2192; v{remote_version} available</div>' if update_available else ""
            install_label = "Update" if update_available else "Reinstall"
            install_button = (
                f"<button class=\"btn btn-sm\" style=\"background:var(--accent);color:#000\" onclick=\"installthirdparty('{app}',event)\">{install_label}</button>"
                if update_available else
                f"<button class=\"btn btn-sm btn-warning\" onclick=\"installthirdparty('{app}',event)\">{install_label}</button>"
            )
            actions = (
                _run_button_html(app) +
                install_button +
                f"<button class=\"btn btn-sm\" style=\"background:#000;color:#fff;padding:7px 9px;box-shadow:none\" onclick=\"if(confirm('Delete {app}?'))_busyWait('/?delete={app}',event.currentTarget)\">&#x2715;</button>"
            )
            size_html = f'<div style="font-size:.7rem;color:var(--muted);margin-top:1px">{_fmt_size(_dir_size("/" + app))}</div>'
        else:
            version_html = f'<span style="font-size:.75rem;color:var(--accent);font-weight:600;margin-left:6px">v{remote_version}</span>' if remote_version else ""
            update_note = ""
            actions = f"<button class=\"btn btn-sm btn-success\" onclick=\"installthirdparty('{app}',event)\">Install</button>"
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
    return (200, {"Content-Type": "application/json"}, json.dumps({
        "app": a, "rerun": rerun, "boot": _BOOT_ID,
        "restart": bool(getattr(load_settings, "restart_pending", False))}))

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
    off = _led_toggle()
    return (200, {}, json.dumps({"off": off}))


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


