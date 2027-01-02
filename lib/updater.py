



















import json, os, time
import ampule, load_settings

_FILE = "/update_plan.json"
_plan = None
_list_used = False
_not_before = 0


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
 except OSError as e:
  print("update plan:", e)


_plan = _read()
if _plan and _plan.get("now"):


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

 if "system" in items: items = ["system"] + [i for i in items if i != "system"]
 lst = body.get("list")
 if isinstance(lst, dict):
  try:
   import installer
   installer._catalog_from_paths(lst.get("paths"), lst.get("sha"), lst.get("apps_paths"),
lst.get("apps_sha"), lst.get("apps_branch") or "main")
   _list_used = True
  except Exception as e:
   print("update list:", e)
 rerun = str(body.get("rerun", "") or "")
 _plan = {"items": items, "now": "", "done": [], "failed": [], "total": len(items), "rerun": rerun, "error": ""}
 _save(_plan)

 load_settings.run_next = None
 if app_settings._running(): app_settings._close_running()
 return _json({"ok": True, "total": len(items)})


def start(item, third_party=False):




 global _plan, _not_before
 if busy(): return "busy"
 item = "system" if item == "/" else str(item)

 _plan = {"items": [item], "now": "", "done": [], "failed": [], "total": 1, "rerun": "", "error": "",
"page": 1, "third": 1 if third_party else 0}
 _not_before = time.monotonic() + 0.5
 return "started"


def defer(item):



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


 if not busy() or load_settings.app_running: return
 import wifi
 if not wifi.radio.connected: return
 if time.monotonic() < _not_before: return
 import gc, installer
 p = _plan
 if not p.get("mem") and installer.low_memory():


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
 third = bool(p.get("third"))
 said = load_settings._notice_n
 try:
  if not third:
   if not _catalogue(): raise RuntimeError("the list of apps could not be read")
   if item != "system" and item not in (installer._cached_apps or {}):
    raise RuntimeError(item + " is not in the list of apps")
  ok = installer.stage_install(item, third) and installer.commit_install(item) == "written"
  if not ok:
   p["error"] = "Install of " + item + " stopped. The board's display said why."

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
   p["failed"].extend(p["items"])
   p["items"] = []
  elif not p.get("page") or p.get("mem"):
   _save(p)
   load_settings.restart_pending = True
   return
 if p["items"]: _save(p)
 else: _finish()
