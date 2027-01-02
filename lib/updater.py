# Updates the board carries out by itself (system 1.048), for the MatrixBOX phone app: the phone
# hands over the whole list once and may then be closed, put away or lose WiFi. The board goes on
# alone: the system first (then it restarts), then each app, then it starts again the app that ran.
#
#   POST /system/update   body {"items": ["system", "news", ..], "rerun": "<app>",
#                               "list": {"sha", "paths", "apps_sha", "apps_paths", "apps_branch"}}
#                         (paired phones only; "list" optional: the file list as /f/store takes it,
#                         so the board need not read it itself) -> {"ok": true, "total": n}
#                         The running app closes; the work starts from the start screen.
#   GET   /system/update  what was asked and how far it is:
#                         {"ok", "busy", "items" (still to do), "now" (being installed), "done",
#                          "failed", "total", "rerun", "error", "mem" (it restarts first, for memory)}
#
# The Apps page installs this way too (since system 1.104, start() below): one request, then it
# only asks how far the board is.
#
# The plan is kept in /update_plan.json, so it goes on after the system's restart, and after a power
# cut too. Each item leaves the plan before it is installed: an install that ends in a crash or a
# restart is not tried over and over (it shows as "failed" when the board comes back).
# A failed system update ends the plan: the apps that were to follow may need the new system.
import json, os, time
import ampule, load_settings

_FILE = "/update_plan.json"
_plan = None           # the plan in memory (None: nothing asked since the last start)
_list_used = False     # the phone's file list was made into the catalogue (once per start)
_not_before = 0        # an install from the Apps page begins after this time (see start)


def _read():
    try:
        with open(_FILE) as f:
            p = json.load(f)
        return p if isinstance(p, dict) else None
    except Exception:
        return None


def _save(p):
    try:
        with open(_FILE, "w") as f: f.write(json.dumps(p))
    except OSError as e:          # a drive the computer has unlocked: the plan lives in memory only
        print("update plan:", e)


_plan = _read()
if _plan and _plan.get("now"):
    # The board went down during this install (a restart after the system's write is not one: "now"
    # is cleared before it). Say so instead of trying it again.
    _plan.setdefault("failed", []).append(_plan["now"])
    _plan["error"] = "Install of " + str(_plan["now"]) + " stopped: the board restarted during it"
    _plan["now"] = ""
    _save(_plan)


def busy():
    return bool(_plan and (_plan.get("items") or _plan.get("now")))


def _json(obj, code=200):
    return (code, {"Content-Type": "application/json"}, json.dumps(obj))


def _status():
    p = _plan or {}
    return {"ok": True, "busy": busy(), "items": p.get("items", []), "now": p.get("now", ""),
            "done": p.get("done", []), "failed": p.get("failed", []), "total": p.get("total", 0),
            "rerun": p.get("rerun", ""), "error": p.get("error", ""), "mem": bool(p.get("mem"))}


@ampule.route("/system/update")
def _get(request):
    return _json(_status())


@ampule.route("/system/update", method="POST")
def _post(request):
    global _plan, _list_used
    import app_settings
    if not app_settings.paired(request): return app_settings._not_paired()
    if busy(): return _json({"ok": False, "error": "An update is already running", "busy": True}, 409)
    try:
        body = json.loads(request.body or "{}")
        items = [str(i) for i in body.get("items", []) if i]
    except Exception:
        return _json({"ok": False, "error": "Send {\"items\": [..]}"}, 400)
    if not items: return _json({"ok": False, "error": "Nothing to update"}, 400)
    # The system goes first: its restart comes before any app is written.
    if "system" in items: items = ["system"] + [i for i in items if i != "system"]
    lst = body.get("list")
    if isinstance(lst, dict):
        try:
            import installer
            installer._catalog_from_paths(lst.get("paths"), lst.get("sha"), lst.get("apps_paths"),
                                          lst.get("apps_sha"), lst.get("apps_branch") or "main")
            _list_used = True
        except Exception as e:
            print("update list:", e)           # the board reads the list itself instead
    rerun = str(body.get("rerun", "") or "")
    _plan = {"items": items, "now": "", "done": [], "failed": [], "total": len(items), "rerun": rerun, "error": ""}
    _save(_plan)
    # The running app closes as if its x was pressed; the start screen then takes over (tick).
    load_settings.run_next = None
    if app_settings._running(): app_settings._close_running()
    return _json({"ok": True, "total": len(items)})


def start(item, third_party=False):
    """An install asked for on the Apps page: the board does all of it by itself, as a plan of one
    item, so the page may be closed and the phone may sleep. (Until 1.103 the page had to send a
    second request after the download; from a phone that slept by then it never came, and the
    display stayed at the last file.) "started", or "busy" when an update is already running."""
    global _plan, _not_before
    if busy(): return "busy"
    item = "system" if item == "/" else str(item)
    # "page": after a system update the page asks about the restart, the board does not just do it
    _plan = {"items": [item], "now": "", "done": [], "failed": [], "total": 1, "rerun": "", "error": "",
             "page": 1, "third": 1 if third_party else 0}
    _not_before = time.monotonic() + 0.5      # the answer to the page goes out first
    return "started"


def defer(item):
    """An install asked for while the board's memory is too full for a download (see
    installer.low_memory): the board restarts and installs it by itself, as a plan of one item.
    False when that cannot be done (a plan is running, or the plan cannot be saved)."""
    global _plan
    if busy(): return False
    _plan = {"items": [str(item)], "now": "", "done": [], "failed": [], "total": 1, "rerun": "", "error": "", "mem": 1}
    _save(_plan)
    if _read() is None:
        _plan = None
        return False
    load_settings.restart_pending = True
    return True


def _catalogue():
    # The file list: the phone's (taken in _post), else the board reads it (data.t-skylt.se first).
    # The installer takes each app's files from load_settings.latest_available_apps (as the Apps page
    # sets it), so it is set here too.
    import installer
    apps = installer._cached_apps if _list_used and installer._cache_fresh() else installer.get_updates()
    if not apps: return False
    load_settings.latest_available_apps = apps
    return True


def _finish():
    global _plan
    p = _plan
    _save(p)
    rerun = p.get("rerun", "")
    if rerun and load_settings.is_installed(rerun) and not load_settings.app_running:
        load_settings.app_running = rerun


def tick():
    # Called by main.py's loop on the start screen. One item per call, so the web server answers
    # (GET /system/update, /system/state) between items.
    if not busy() or load_settings.app_running: return
    import wifi
    if not wifi.radio.connected: return
    if time.monotonic() < _not_before: return
    import gc, installer
    p = _plan
    if not p.get("mem") and installer.low_memory():
        # Too little memory for a download: only a restart frees it. Once per plan (right after
        # a start the memory is free; if not, the install says why).
        p["mem"] = 1
        _save(p)
        if _read() is not None:
            load_settings.restart_pending = True
            return
    item = p["items"].pop(0)
    p["now"] = item
    _save(p)
    gc.collect()
    ok = False
    third = bool(p.get("third"))      # a 3rd party app has its own file list (installer.py)
    said = load_settings._notice_n
    try:
        if not third:
            if not _catalogue(): raise RuntimeError("the list of apps could not be read")
            if item != "system" and item not in (installer._cached_apps or {}):
                raise RuntimeError(item + " is not in the list of apps")
        ok = installer.stage_install(item, third) and installer.commit_install(item) == "written"
        if not ok:
            p["error"] = "Install of " + item + " stopped. The board's display said why."
            # the installer's own message says more
            if load_settings._notice_n != said and load_settings.notices: p["error"] = load_settings.notices[-1][1]
    except Exception as e:
        p["error"] = "Install of " + item + " stopped: " + type(e).__name__ + " " + str(e)
        try: installer._staged.pop(installer._key(item), None)
        except Exception: pass
        try: installer._leave_download()
        except Exception: pass
        try: installer._back_to_home_screen()
        except Exception: pass
    if p["error"] and not ok:
        try: load_settings.log_error(p["error"][:200])
        except Exception: pass
    p["now"] = ""
    (p["done"] if ok else p["failed"]).append(item)
    if item == "system":
        if not ok:
            p["failed"].extend(p["items"])         # the apps may need the new system
            p["items"] = []
        elif not p.get("page") or p.get("mem"):
            _save(p)
            load_settings.restart_pending = True   # main.py restarts; the plan goes on afterwards
            return
    if p["items"]: _save(p)
    else: _finish()
