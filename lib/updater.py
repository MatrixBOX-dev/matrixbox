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
#                          "failed", "total", "rerun", "error"}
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
            "rerun": p.get("rerun", ""), "error": p.get("error", "")}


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
    try:
        if not _catalogue(): raise RuntimeError("the list of apps could not be read")
        if item != "system" and item not in (installer._cached_apps or {}):
            raise RuntimeError(item + " is not in the list of apps")
        ok = installer.stage_install(item) and installer.commit_install(item) == "written"
        if not ok: p["error"] = "Install of " + item + " stopped. The board's display said why."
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
        else:
            _save(p)
            load_settings.restart_pending = True   # main.py restarts; the plan goes on afterwards
            return
    if p["items"]: _save(p)
    else: _finish()
