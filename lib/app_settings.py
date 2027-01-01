# The installed apps and their settings as data (JSON), for the MatrixBOX phone app.
#
# An app describes its settings in settings.json in its folder (see app-design.md in
# MatrixBOX-dev/matrixbox-apps):
#   {"file": "settings.txt", "sections": [{"title": .., "settings": [{"key", "type", "label", ..}]}]}
# The values stay where the app keeps them: "file", a JSON object, in the app's folder.
#
# System routes (they answer while an app runs too):
#   GET  /system/apps                     the system's version, the running app, free space, and
#                                         per installed app its version, description and whether
#                                         it has settings.json
#   GET  /system/app-settings?app=<name>  {"ok", "app", "running", "schema", "values", "data", "hidden",
#                                          "options"}
#   POST /system/app-settings?app=<name>  body {"key": .., "value": ..}
#                                         -> {"ok": true, "value": ..} or {"ok": false, "error": ..}
#   POST /system/run                      body {"app": <name>} starts an app (the running one is
#                                         closed first), {"stop": true} closes the running app
#   GET  /system/board-settings           the system settings the phone app shows: {"ok", "values",
#                                         "apps"} (never the WiFi password or other keys)
#   POST /system/board-settings           body {"key": .., "value": ..}, as /system/app-settings
#
# Files from and to a running app (system 1.044), for apps that take files, such as Images:
#   POST /system/app-upload?app=<name>&<the app's own params>
#        headers X-Offset (bytes sent before this piece, 0 for the first) and X-Size (this piece's
#        bytes); body = the piece, base64. A piece that does not start where the file ends, or
#        arrives cut off, is refused ({"ok": false, "size": <bytes the board has>}): send again from
#        there. The last call adds done=1 (its body may be empty): the app is handed the file.
#        -> {"ok": true, "size": ..} per piece; after done=1 what the app answers
#   POST /system/app-action?app=<name>&action=<what>  body {..}: the app does it (such as delete)
#   GET  /system/app-file?app=<name>&<the app's own params>  a file the app gives (such as a picture)
# The app must run (409 otherwise: start it with /system/run first) and its hook may have
#   "upload": fn(params, path) -> None, error text or dict   (path: the received file; the app moves
#                                                             it, what is left is removed)
#   "action": fn(action, body) -> None, error text or dict
#   "file":   fn(params) -> path of the file to send, or None
# params: the request's parameters (decoded) without "app"; a dict answered is sent with "ok": true.
#
# Pairing (system 1.034): the routes above that read or change settings, and /system/run, answer
# only a paired phone: one that sends its token as the header X-Pair-Token. A phone is paired with
# a 6-digit code the board shows on its display (so whoever pairs can see the board):
#   POST /system/pair/start   body {"name": ..}   shows a code for 2 minutes (closes a running app
#                                                 for that time and starts it again afterwards)
#   POST /system/pair/finish  body {"code": .., "name": ..} -> {"ok": true, "token": ..}
#   GET  /system/pair/check   {"ok": true, "paired": true/false} for the token sent
#   GET  /system/pair/list    the paired phones (names), POST /system/pair/forget {"id": ..}
# "Unpair all" on the start screen (step to it with the button, hold to choose) forgets every phone.
# Home automation (Home Assistant) pairs the same way. It says "kind": "service" when it hands in
# the code (system 1.096): the list of paired senders then tells it from the phones, and the board
# does not count it as a phone (/system/state "phones"), so it does not look set up by another phone.
#
# A message on the display (system 1.096), over whatever it shows, from a paired sender:
#   POST /system/message      body {"text": .., "seconds": 10, "colour": "orange", "wake": false} or {"clear": true}
#                             -> {"ok": true, "shown": true/false, "seconds": .., "pages": ..}
#                             (lib/message.py; "shown" is false while the display is switched off)
# The board's own web pages are not affected: they stay open on the local network as before.
#
# While an app runs it owns its values: it keeps them in memory and saves them itself, so a
# write to its file would be lost. A running app that has settings.json therefore sets
#   app_settings.hook = {"get": fn() -> dict, "set": fn(key, value) -> None or error text}
# (main.py clears it when the app ends). A running app without a hook: its settings can only
# be changed on its own page. An app that does not run: the values are read from and written
# to its file here.
#
# A "custom" setting is one the phone app draws a screen of its own for (its "screen" names
# which). Its value is sent as it is kept, and it can only be changed while the app runs: the
# app's hook checks it. A custom setting may name a JSON file in the app's folder as "data"
# (lists the screen needs, such as countries); it comes along in "data" under the setting's key.
# A setting with "live": true is changed only while the app runs too (the app does more than
# store it). The hook's values may hold "_hidden": the keys that do not apply on this board, and
# "_options": {key: [[value, label], ..]} for a choice or multi whose options only the running
# app knows (such a setting is "live" too).
import json, os
import ampule, load_settings

hook = None

_MAX_TEXT = 200        # a text's longest, unless the setting says "max" (at most _MAX_LONG)
_MAX_LONG = 4000


def _json(obj, code=200):
    return (code, {"Content-Type": "application/json"}, json.dumps(obj))


def _fail(why, code=400):
    return _json({"ok": False, "error": why}, code)


def _running():
    a = load_settings.app_running
    return a if isinstance(a, str) else ""


def _version_file(path):
    # The newest version file of a folder ("v1.028"): (version, its JSON or {})
    best = load_settings.newest_version(path)
    if not best:
        return "", {}
    try:
        with open(path.rstrip("/") + "/v" + best) as fh:
            return best, json.loads(fh.read())
    except Exception:
        return best, {}


def _exists(path):
    try:
        os.stat(path)
        return True
    except OSError:
        return False


def _schema(name):
    with open(load_settings.app_dir(name) + "/settings.json") as f:
        s = json.loads(f.read())
    if not isinstance(s, dict) or not isinstance(s.get("sections"), list):
        raise ValueError("settings.json has no sections")
    return s


def _settings_of(schema):
    out = {}
    for sec in schema["sections"]:
        for st in sec.get("settings", ()):
            if isinstance(st, dict) and st.get("key"): out[st["key"]] = st
    return out


def _app_file(name, f):
    if not isinstance(f, str) or not f or f.startswith("/") or ".." in f:
        raise ValueError("settings.json names no usable file")
    return load_settings.app_dir(name) + "/" + f


def _values_file(name, schema):
    return _app_file(name, schema.get("file", ""))


def _read_values(name, schema):
    try:
        with open(_values_file(name, schema)) as f:
            v = json.loads(f.read())
        return v if isinstance(v, dict) else {}
    except OSError:
        return {}      # not made yet: the app writes it at its first start


def _hex_colour(v):
    return isinstance(v, str) and len(v) == 7 and v[0] == "#" and all(c in "0123456789abcdefABCDEF" for c in v[1:])


def _check(st, v, current, opts=None):
    # The value to store for setting st, or raises ValueError with the reason. opts: the
    # setting's options as the running app gives them (for options only it knows).
    t = st.get("type")
    opts = st.get("options") or opts
    allowed = [o[0] if isinstance(o, list) else o for o in opts] if opts else None
    longest = min(int(st.get("max", _MAX_TEXT)), _MAX_LONG)
    if t == "switch":
        if v not in (True, False, 0, 1): raise ValueError("on or off")
        like = current if current is not None else st.get("default", 0)
        return bool(v) if isinstance(like, bool) else int(bool(v))
    if t in ("range", "number"):
        if isinstance(v, bool) or not isinstance(v, (int, float)): raise ValueError("a number")
        if isinstance(v, float) and not isinstance(st.get("step", 1), float):
            if v != int(v): raise ValueError("a whole number")
            v = int(v)
        lo, hi = st.get("min"), st.get("max")
        if (lo is not None and v < lo) or (hi is not None and v > hi):
            raise ValueError("between %s and %s" % (lo, hi))
        return v
    if t == "colour" and not allowed:
        if not _hex_colour(v): raise ValueError("a colour as #rrggbb")
        return v.lower()
    if t in ("choice", "colour"):
        if allowed is None: raise ValueError("chosen while the app runs")
        if v not in allowed: raise ValueError("one of " + ", ".join(str(a) for a in allowed))
        return v
    if t == "multi":
        if allowed is None: raise ValueError("chosen while the app runs")
        if not isinstance(v, list) or any(x not in allowed for x in v) or len(set(v)) != len(v):
            raise ValueError("a list of: " + ", ".join(str(a) for a in allowed))
        return v
    if t in ("text", "password"):
        if not isinstance(v, str) or len(v) > longest: raise ValueError("a text up to %d letters" % longest)
        return v
    if t == "list":
        if not isinstance(v, list) or not all(isinstance(x, str) and len(x) <= longest for x in v):
            raise ValueError("a list of texts")
        if "max_items" in st and len(v) > int(st["max_items"]): raise ValueError("at most %d items" % int(st["max_items"]))
        return v
    if t == "custom": return v      # the app's hook checks it
    raise ValueError("changed on the app's own page")    # a type this system does not know


def _app_name(request):
    name = ampule.url_decoder(request.params.get("app", ""))
    return name if load_settings.is_installed(name) else ""


@ampule.route("/system/apps")
def _apps(request):
    # Each app with the bytes its folder takes; free and total: the board's drive, in bytes.
    from web_interface import _dir_size
    apps = []
    for name in load_settings.installed_apps():
        path = load_settings.app_dir(name)
        ver, data = _version_file(path)
        apps.append({"name": name, "version": ver,
                     "description": str(data.get("description", "")) if isinstance(data, dict) else "",
                     "settings": _exists(path + "/settings.json"), "size": _dir_size(path)})
    sys_ver, _ = _version_file("/")
    try:
        s = os.statvfs("/")
        free, total = s[0] * s[3], s[0] * s[2]
    except Exception:
        free = total = None
    return _json({"ok": True, "system": sys_ver, "running": _running(), "free": free, "total": total, "apps": apps})


@ampule.route("/system/screen")
def _screen(request):
    # What the display shows, for the phone's preview: the panel's pixels as they are, 2 bytes
    # each (RGB565, low byte first), row by row; the size and the display's rotation in the
    # headers (the phone turns the picture back). Copying takes ~6 ms; sending 16 KB (2X) is
    # what costs the running app a moment, so the phone asks only now and then.
    if not paired(request): return _not_paired()
    import load_screen
    m = load_screen.matrix
    try: rot = int(load_screen.display.rotation)
    except Exception: rot = 0
    return (200, {"Content-Type": "application/octet-stream", "Cache-Control": "no-store",
                  "X-Width": m.width, "X-Height": m.height, "X-Rotation": rot}, bytes(m))


class _Request:
    # What an app's own /exit handler is given when the phone app closes the app.
    params, headers, body = {}, {}, ""


def _close_running():
    # The running app closes as if its own page's x was pressed: its /exit handler (apps keep their
    # own way of ending: a flag of their own, or load_settings.app_running). No handler: the system's.
    for matcher, route in ampule.routes:
        if route["method"] == "GET" and matcher.match("/exit"):
            try:
                route["func"](_Request())
                return
            except Exception as e:
                print("app_settings exit:", e)
    load_settings.app_running = False


def restart_running():
    # Closes the running app and starts it again (as /system/run does for another app), for a change it
    # only picks up when it starts: a rotation between wide and tall, or a new colour order.
    running = _running()
    if running:
        load_settings.run_next = running
        _close_running()
    return running


@ampule.route("/system/run", method="POST")
def _run(request):
    if not paired(request): return _not_paired()
    try:
        body = json.loads(request.body or "{}")
    except Exception:
        return _fail("Send {\"app\": ..} or {\"stop\": true}")
    running = _running()
    if body.get("stop"):
        load_settings.run_next = None
        if running: _close_running()
        return _json({"ok": True, "running": running, "next": ""})
    name = str(body.get("app", ""))
    if not load_settings.is_installed(name): return _fail("No such app", 404)
    if running == name: return _json({"ok": True, "running": running, "next": ""})
    if running:
        load_settings.run_next = name       # main.py starts it when the running app has ended
        _close_running()
    else:
        load_settings.app_running = name    # as the start page's Run does
    return _json({"ok": True, "running": running, "next": name})


@ampule.route("/system/app-settings")
def _get(request):
    if not paired(request): return _not_paired()
    name = _app_name(request)
    if not name: return _fail("No such app", 404)
    try:
        schema = _schema(name)
    except OSError:
        return _fail("This app has no settings.json", 404)
    except Exception as e:
        return _fail("settings.json: " + str(e), 500)
    running = _running() == name
    try:
        src = hook["get"]() if (running and hook) else _read_values(name, schema)
    except Exception as e:
        return _fail("Could not read the settings: " + str(e), 500)
    values, data = {}, {}
    for key, st in _settings_of(schema).items():
        if st.get("type") == "password": continue    # never send a password back
        values[key] = src.get(key, st.get("default"))
        if st.get("type") == "custom" and st.get("data"):
            try:
                with open(_app_file(name, st["data"])) as f:
                    data[key] = json.loads(f.read())
            except Exception as e:
                print("app_settings data:", e)
    hidden = src.get("_hidden") if (running and hook) else None
    hidden = [k for k in hidden if isinstance(k, str)] if isinstance(hidden, list) else []
    options = src.get("_options") if (running and hook) else None
    return _json({"ok": True, "app": name, "running": running, "schema": schema, "values": values,
                  "data": data, "hidden": hidden, "options": options if isinstance(options, dict) else {}})


@ampule.route("/system/app-settings", method="POST")
def _set(request):
    if not paired(request): return _not_paired()
    name = _app_name(request)
    if not name: return _fail("No such app", 404)
    try:
        body = json.loads(request.body or "{}")
        key, v = body["key"], body["value"]
    except Exception:
        return _fail("Send {\"key\": .., \"value\": ..}")
    try:
        schema = _schema(name)
    except Exception:
        return _fail("This app has no usable settings.json", 404)
    st = _settings_of(schema).get(key)
    if not st: return _fail("No setting " + str(key), 404)
    running = _running() == name
    if running and not hook:
        return _fail("Change this on the app's own page while it runs", 409)
    if (st.get("type") == "custom" or st.get("live")) and not running:
        return _fail("Start the app on the board to change this", 409)
    try:
        src = hook["get"]() if running else _read_values(name, schema)
        dyn = src.get("_options") if running else None
        v = _check(st, v, src.get(key), dyn.get(key) if isinstance(dyn, dict) else None)
    except ValueError as e:
        return _fail(str(key) + " must be " + str(e))
    if running:
        try:
            why = hook["set"](key, v)
        except Exception as e:
            why = str(e)
        if why: return _fail(why)
        return _json({"ok": True, "value": hook["get"]().get(key, v)})
    values = _read_values(name, schema)
    if values.get(key) == v and key in values:
        return _json({"ok": True, "value": v})     # nothing changed: nothing is written
    values[key] = v
    try:
        with open(_values_file(name, schema), "w") as f:
            f.write(json.dumps(values))
    except Exception as e:
        return _fail("Could not save (is the drive unlocked over USB?): " + str(e), 500)
    return _json({"ok": True, "value": v})


# ---- Files from and to a running app (system 1.044) ----
def _app_hook(request, what):
    # (name, the hook's function) or (None, an answer to send)
    name = _app_name(request)
    if not name: return None, _fail("No such app", 404)
    if _running() != name or not hook:
        return None, _fail("Start the app on the board first", 409)
    fn = hook.get(what)
    if not fn: return None, _fail("This app takes no " + ("files" if what == "upload" else what + "s"), 404)
    return name, fn


def _params(request):
    return {k: ampule.url_decoder(v) for k, v in request.params.items() if k != "app"}


def _reply(r):
    if r is None: return _json({"ok": True})
    if isinstance(r, str): return _fail(r)
    out = {"ok": True}
    out.update(r)
    return _json(out)


def _size(path):
    try:
        return os.stat(path)[6]
    except OSError:
        return 0


@ampule.route("/system/app-upload", method="POST")
def _upload(request):
    if not paired(request): return _not_paired()
    name, fn = _app_hook(request, "upload")
    if not name: return fn
    import binascii
    path = load_settings.app_dir(name) + "/.upload.part"
    try:
        offset = int(request.headers.get("x-offset", "0"))
        size = int(request.headers.get("x-size", "0"))
        data = binascii.a2b_base64(request.body) if request.body else b""
    except Exception:
        return _json({"ok": False, "error": "Piece cut off: send it again", "size": _size(path)}, 409)
    have = _size(path) if offset else 0
    if offset != have or len(data) != size:
        # A piece that does not fit where the file ends, or that came cut off (weak WiFi): the phone
        # sends again from the size the board has.
        return _json({"ok": False, "error": "Piece cut off: send it again", "size": have}, 409)
    if data or not offset:
        try:
            with open(path, "ab" if offset else "wb") as f:
                f.write(data)
        except Exception as e:
            return _fail("Could not save (is the board full?): " + str(e), 500)
    if not request.params.get("done"):
        return _json({"ok": True, "size": offset + len(data)})
    params = _params(request)
    params.pop("done", None)
    try:
        r = fn(params, path)
    except Exception as e:
        r = str(e)
    try:
        os.remove(path)     # the app moved what it keeps
    except OSError:
        pass
    return _reply(r)


@ampule.route("/system/app-action", method="POST")
def _action(request):
    if not paired(request): return _not_paired()
    name, fn = _app_hook(request, "action")
    if not name: return fn
    try:
        body = json.loads(request.body or "{}")
    except Exception:
        return _fail("Send a JSON object")
    try:
        r = fn(ampule.url_decoder(request.params.get("action", "")), body if isinstance(body, dict) else {})
    except Exception as e:
        r = str(e)
    return _reply(r)


@ampule.route("/system/app-file")
def _file(request):
    if not paired(request): return _not_paired()
    name, fn = _app_hook(request, "file")
    if not name: return fn
    try:
        path = fn(_params(request))
        if not path: return _fail("No such file", 404)
        with open(path, "rb") as f:
            data = f.read()
    except OSError:
        return _fail("No such file", 404)
    except Exception as e:
        return _fail(str(e), 500)
    ctype = {"gif": "image/gif", "png": "image/png", "jpg": "image/jpeg", "json": "application/json",
             "txt": "text/plain"}.get(path.rsplit(".", 1)[-1].lower(), "application/octet-stream")
    return (200, {"Content-Type": ctype, "Cache-Control": "no-store"}, data)


# ---- A message on the display (system 1.096, lib/message.py) ----
@ampule.route("/system/message", method="POST")
def _message(request):
    if not paired(request): return _not_paired()
    body = _body(request)
    import sys
    m = sys.modules.get("message")
    if body.get("clear"):
        return _json({"ok": True, "shown": False, "cleared": bool(m and m.clear())})
    text = body.get("text")
    if not isinstance(text, str) or not text.strip(): return _fail("Send {\"text\": ..} or {\"clear\": true}")
    try:
        if m is None:
            import message as m, patches
            patches.message = m          # its clock is looked at after every ampule.listen()
        shown, seconds, pages = m.show(text, body.get("seconds", 10), body.get("colour") or body.get("color"),
                                       bool(body.get("wake")))
    except Exception as e:
        return _fail("Could not show the message: " + str(e), 500)
    return _json({"ok": True, "shown": shown, "seconds": seconds, "pages": pages})


# ---- System settings, for the phone app's own System settings screen ----
# rotation 0/90/180/270, autostart and screensaver an installed app or "", the rest switches (0/1).
# color_correct swaps the green and blue LED pins. A running app starts again after a new colour order
# or a rotation between wide and tall (it lays out for the display it had when it started).
_BOARD_KEYS = ("rotation", "autostart", "screensaver", "ble_setup", "keep_setup_network", "enable_button", "color_correct",
               "panel", "wifi_power", "ai_key", "ai_model")
# panel (1.048): the size presets of the settings page (width x height, one tile; the XL turned 180),
# "custom" for any other size, which only the page sets. wifi_power: 7-20 as on the page.
# ai_key is never sent: the phone gets ai_key_set (whether there is one) and may send a new one.
_PRESETS = {"xs": (64, 32), "x": (128, 32), "xl": (192, 32), "2x": (128, 64)}
_SWITCHES = ("ble_setup", "keep_setup_network", "enable_button", "color_correct")


def _board_values():
    import __main__
    st = __main__.settings
    v = {}
    for k in _BOARD_KEYS[:7]:
        x = st.get(k, 1 if k in ("keep_setup_network", "enable_button") else (0 if k != "autostart" and k != "screensaver" else ""))
        if x is None: x = 0
        if k in _SWITCHES: x = 0 if str(x).lower() in ("false", "0", "", "none") else 1
        elif k == "rotation":
            try: x = int(x)
            except Exception: x = 0
        else: x = x if isinstance(x, str) else ""
        v[k] = x
    v["ssid"] = st.get("ssid", "")
    v["panel"] = "custom"
    for name, wh in _PRESETS.items():
        try:
            if (int(st.get("width", 0)), int(st.get("height", 0))) == wh and int(st.get("tiles", 1)) == 1: v["panel"] = name
        except Exception: pass
    try: v["wifi_power"] = int(float(st.get("wifi_power", 19)))
    except Exception: v["wifi_power"] = 19
    v["ai_key"] = ""
    v["ai_key_set"] = bool(st.get("ai_key"))
    v["ai_model"] = str(st.get("ai_model", "") or "")
    return v


@ampule.route("/system/board-settings")
def _board_get(request):
    if not paired(request): return _not_paired()
    try:
        return _json({"ok": True, "values": _board_values(), "apps": load_settings.installed_apps()})
    except Exception as e:
        return _fail(str(e), 500)


@ampule.route("/system/board-settings", method="POST")
def _board_set(request):
    if not paired(request): return _not_paired()
    import __main__, sys
    try:
        body = json.loads(request.body or "{}")
        key, v = body.get("key"), body.get("value")
    except Exception:
        return _fail("Send {\"key\": .., \"value\": ..}")
    if key not in _BOARD_KEYS: return _fail("Unknown setting")
    st = __main__.settings
    before = st.get(key)
    if key == "rotation":
        try: v = int(v)
        except Exception: v = -1
        if v not in (0, 90, 180, 270): return _fail("Rotation is 0, 90, 180 or 270")
    elif key in ("autostart", "screensaver"):
        v = "" if not v else str(v)
        if v and not load_settings.is_installed(v): return _fail("No such app")
    elif key == "panel":
        if v not in _PRESETS: return _fail("Choose xs, x, xl or 2x")
    elif key == "wifi_power":
        try: v = int(v)
        except Exception: v = 0
        if not 7 <= v <= 20: return _fail("WiFi power is 7 to 20")
    elif key == "ai_key":
        v = str(v or "").strip()
        if not v: return _json({"ok": True, "value": ""})       # empty: the stored key stays, as on the page
        if len(v) > 1024: return _fail("The key is too long")
        try:
            import ai_agent
            if ai_agent.is_github_token(v): return _fail(ai_agent.GITHUB_MSG)
        except ImportError: pass
    elif key == "ai_model":
        v = str(v or "").strip()
        if not v or len(v) > 200: return _fail("Write the model's name, such as claude-sonnet-5-5")
    else:
        if v not in (0, 1, True, False): return _fail("On or off")
        v = 1 if v else 0
    if key == "panel":
        w, h = _PRESETS[v]
        st["width"], st["height"], st["tiles"] = w, h, 1
        if v == "xl": st["rotation"] = 180
    else:
        st[key] = bool(v) if key == "color_correct" else (float(v) if key == "wifi_power" else v)
    if not __main__.savesettings(st): return _fail("The board could not save (its drive is read-only)", 500)
    home = not _running()
    if key == "ai_key": v = ""                                  # never sent back
    if key == "wifi_power":
        import wifi
        try: wifi.radio.tx_power = float(v)
        except Exception as e: print("wifi power:", e)
    elif key == "panel":
        # As the page's size buttons: the display is set up anew; an app lays out for the size it
        # started with, so a running one starts again.
        if home:
            import load_screen
            try: load_screen.apply_display_settings()
            except Exception as e: print("panel:", e)
        else: restart_running()
    elif key == "rotation":
        import load_screen
        load_screen.display.rotation = v
        # Apps lay out for the display's width when they start: between wide and tall it starts again.
        try: turned = (int(before or 0) // 90) % 2 != (v // 90) % 2
        except Exception: turned = True
        if not home and turned: restart_running()
    elif key == "color_correct":
        if home:
            import load_screen
            try: load_screen.apply_display_settings()
            except Exception as e: print("color_correct:", e)
        else: restart_running()   # the display is built anew when the app ends (main.py)
    elif key == "screensaver":     # (autostart is read when the board starts)
        __main__.screensaver_app = v
    elif key == "keep_setup_network":
        w = sys.modules.get("wlan")
        import wifi
        if w and wifi.radio.connected:
            try:
                if v and not wifi.radio.ap_active: w.start_hotspot()
                elif not v and wifi.radio.ap_active: wifi.radio.stop_ap()
            except Exception as e: print("setup network:", e)
    if home:
        try: __main__.render_home_screen()
        except Exception as e: print("home screen:", e)
    return _json({"ok": True, "value": v})


# ---- Pairing (see the top of this file) ----
_PHONES = "/phones.json"     # {"phones": [{"id", "name", "token"}]}
_MAX_PHONES = 10
_pair = {"code": "", "until": 0, "tries": 0, "resume": "", "shown": False}


def _phones():
    try:
        with open(_PHONES) as f: return json.load(f).get("phones", [])
    except Exception:
        return []


def _save_phones(phones):
    with open(_PHONES, "w") as f: f.write(json.dumps({"phones": phones}))
    load_settings.installed_apps_list = []     # the start screen's list shows "Unpair all" only with phones


def has_phones():
    return bool(_phones())


def forget_all():
    try: os.remove(_PHONES)
    except OSError: pass
    load_settings.installed_apps_list = []


def paired(request):
    t = request.headers.get("x-pair-token", "")
    return bool(t) and any(p.get("token") == t for p in _phones())


def _not_paired():
    return _json({"ok": False, "pair": True, "error": "Pair this phone with the board first"}, 401)


def _hex(n):
    return "".join("%02x" % b for b in os.urandom(n))


def _body(request):
    try: return json.loads(request.body or "{}")
    except Exception: return {}


def _pair_end():
    # The code is gone: the start screen again, and the app that ran before starts again.
    import time, __main__
    resume = _pair["resume"]
    _pair.update(code="", until=0, tries=0, resume="", shown=False)
    try: __main__.render_home_screen()
    except Exception as e: print("home screen:", e)
    if resume and not _running(): load_settings.app_running = resume


def poll():
    # Called by main.py's loop on the start screen: shows the code once the start screen is
    # there, and ends it after 2 minutes.
    import time
    if not _pair["code"]: return
    if time.monotonic() > _pair["until"]:
        _pair_end()
        return
    if not _pair["shown"] and not _running():
        import load_screen, sys
        try:
            s = sys.modules.get("screen_schedule")      # off hours of the display schedule: the code must be seen
            if s: s.wake()
        except Exception as e: print("schedule:", e)
        load_screen.clearscreen(lines=True)
        load_screen.pcenter([("Pairing code", "brightwhite"), (_pair["code"], "orange")])
        _pair["shown"] = True


@ampule.route("/system/pair/start", method="POST")
def _pair_start(request):
    import time
    code = "%06d" % (int.from_bytes(os.urandom(4), "big") % 1000000)
    running = _running()
    _pair.update(code=code, until=time.monotonic() + 120, tries=0, shown=False,
                 resume=_pair["resume"] or running)
    if running:
        load_settings.run_next = None
        _close_running()          # the code shows on the start screen; the app starts again afterwards
    return _json({"ok": True, "seconds": 120})


def add_phone(name, kind="phone"):
    # A newly paired phone (by its code, or over Bluetooth right after setup: lib/ble_setup.py),
    # or a service such as Home Assistant. Raises OSError when the drive is read-only.
    phone = {"id": _hex(4), "name": str(name or "Phone")[:40], "token": _hex(16)}
    if kind == "service": phone["kind"] = "service"
    _save_phones((_phones() + [phone])[-_MAX_PHONES:])
    return phone


@ampule.route("/system/pair/finish", method="POST")
def _pair_finish(request):
    import time
    body = _body(request)
    if not _pair["code"] or time.monotonic() > _pair["until"]:
        return _fail("The code has run out. Ask for a new one.", 410)
    if str(body.get("code", "")).strip() != _pair["code"]:
        _pair["tries"] += 1
        if _pair["tries"] >= 5:
            _pair_end()
            return _fail("Wrong code five times. Ask for a new one.", 403)
        return _fail("Wrong code", 403)
    try:
        phone = add_phone(body.get("name"), body.get("kind"))
    except OSError:
        return _fail("The board could not save (its drive is read-only)", 500)
    _pair_end()
    return _json({"ok": True, "token": phone["token"], "id": phone["id"]})


@ampule.route("/system/pair/check")
def _pair_check(request):
    return _json({"ok": True, "paired": paired(request)})


@ampule.route("/system/pair/list")
def _pair_list(request):
    if not paired(request): return _not_paired()
    me = request.headers.get("x-pair-token", "")
    return _json({"ok": True, "phones": [{"id": p["id"], "name": p["name"], "me": p["token"] == me,
                                          "kind": p.get("kind", "phone")} for p in _phones()]})


@ampule.route("/system/pair/forget", method="POST")
def _pair_forget(request):
    if not paired(request): return _not_paired()
    gone = str(_body(request).get("id", ""))
    phones = [p for p in _phones() if p["id"] != gone]
    try:
        if phones: _save_phones(phones)
        else: forget_all()
    except OSError:
        return _fail("The board could not save (its drive is read-only)", 500)
    return _json({"ok": True})
