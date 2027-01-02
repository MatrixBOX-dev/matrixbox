


import __main__
from __main__ import *


def _fmt_size(b):
 if b < 1024: return str(b) + " B"
 elif b < 1024*1024: return str(b // 1024) + " KB"
 else: return "{:.1f} MB".format(b / (1024*1024))


def _free_space():
 s = os.statvfs("/")
 return s[0] * s[3]


PIECE = 2048


def _get_pieces(resp):




 pieces = []
 for piece in resp.iter_content(chunk_size=PIECE):
  pieces.append(piece)


 want = resp.headers.get("content-length")
 if want and _size(pieces) != int(want):
  raise OSError("download cut off: " + str(_size(pieces)) + " of " + str(want) + " bytes")
 return pieces


def _size(pieces):
 n = 0
 for p in pieces: n += len(p)
 return n


def _text(pieces):

 return b"".join(pieces).decode("utf-8")


def _space_needed(downloads):



 bs = os.statvfs("/")[0] or 512
 need = 0
 for fname, data in downloads:
  try: old = os.stat(str(fname))[6]
  except OSError: old = 0
  new = _size(data)
  need += max(0, (new + bs - 1) // bs - (old + bs - 1) // bs) * bs
 return need + 4 * bs


def _total_space():
 s = os.statvfs("/")
 return s[0] * s[2]


def _draw_progress(current, total, filename, error=False, label="installing"):
 from load_screen import window, pset, font_mini
 w = display.width
 h = display.height


 name = filename.split("/")[-1]
 pprint(name, 1, color="orange", _refresh=False)

 bar_h = 4


 _last_row_y = 6 * (int(5 * (h * 1 / 32)) - 1) + 1
 bar_y = min(h - bar_h - 9, _last_row_y - 2 - bar_h)
 bar_x = 1
 bar_w = w - 2
 for px in range(bar_x, bar_x + bar_w):
  pset(px, bar_y, 2)
  pset(px, bar_y + bar_h, 2)
 for py in range(bar_y, bar_y + bar_h + 1):
  pset(bar_x, py, 2)
  pset(bar_x + bar_w - 1, py, 2)
 fill_w = int((bar_w - 2) * current / max(total, 1))
 for px in range(bar_x + 1, bar_x + 1 + fill_w):
  for py in range(bar_y + 1, bar_y + bar_h):
   pset(px, py, 7)

 pprint(label + " " + str(current) + "/" + str(total), 0, color="brightwhite", _clearscreen=False)


 try:
  import patches
  patches.tick()
 except Exception as e:
  print("progress:", e)


def _bootstrapper_urls(app):

 try:
  raw = api = None

  content = None
  try:
   with open(load_settings.app_dir(app) + "/__init__.py") as f:
    content = f.read()
  except:
   r = requests.get(apps_base() + app + "/__init__.py", timeout=5)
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







_staged = {}


def _key(app):
 return "/" if app == "system" else app


def _install_dir(app, third_party=False):


 if load_settings.is_installed(app): return load_settings.app_dir(app)
 return "/" + app if third_party else load_settings.APPS_DIR + "/" + app


def _leave_download():

 try: microcontroller.cpu.frequency = 160000000
 except: pass
 os.chdir("/")


BATCH = 120000
MEM_MIN = 65536
TLS_MEM = 262144
LEFT_FILE = "/update_left.json"


def low_memory():










 try:
  import espidf
  gc.collect()
  if espidf.heap_caps_get_free_size() < MEM_MIN: return True
 except Exception as e:
  print("memory check:", e)
 try:
  r = requests.head(repo_base() + "repository.txt", timeout=10)
  try: r.close()
  except Exception: pass
 except MemoryError:
  return True
 except Exception as e:
  print("memory check:", e)
  return _tls_short(e)
 return False


def _tls_short(e):





 try:
  import espidf
  return isinstance(e, OSError) and bool(e.errno) and e.errno <= -4096 and espidf.heap_caps_get_free_size() < TLS_MEM
 except Exception as x:
  print("memory check:", x)
  return False


def _stop_install(app, app_path, short, why):


 pprint(short, color="white", line=-1, _refresh=True)
 load_settings.notify(why, "error")
 load_settings.log_error(why)
 time.sleep(2)
 _drop_empty_folder(app, app_path)
 _leave_download()
 _back_to_home_screen()
 return None


def _blocks(size, bs):
 return (size + bs - 1) // bs


def _download(app, third_party=False, _retried=False, _slim=True):






 try: microcontroller.cpu.frequency = 240000000
 except: pass
 try:
  st = _check(app, third_party, _retried, _slim)
 except MemoryError:
  gc.collect()
  if app == "system": app = "/"
  return _stop_install(app, None, "Restart first", "Install of " + ("system" if app == "/" else str(app))
+ " stopped: the board's memory is too full for a download. Nothing was changed. Restart the board and try again.")
 _leave_download()
 return st


def _check(app, third_party=False, _retried=False, _slim=True):













 if app == "system": app = "/"
 _name = "system" if app == "/" else str(app)
 os.chdir("/")
 clearscreen(False)
 _ext_prefix = ""
 if third_party:
  _ext_raw, _ext_files, _ext_prefix = _third_party_bootstrapper_urls(app)
 else:
  _ext_raw, _ext_files = _bootstrapper_urls(app) if app != "/" else (None, None)
 print("Install: ", app)
 applist = load_settings.latest_available_apps
 _files = _ext_files if _ext_files is not None else applist.get(app, [])
 no_of_files = len(_files)
 print("Files: ", no_of_files)
 app_path = "/"
 _made = None
 if app != "/":
  app_path = _install_dir(app, third_party)
  try: os.stat(app_path)
  except OSError: _made = app_path
 from load_screen import window
 dist = _system_dist() if app == "/" and _slim else None
 gc.collect()
 window.fill(0)
 items = []
 have = {}
 for x, file in enumerate(_files):
  _url = (_ext_raw + _ext_prefix + file) if _ext_raw else ((apps_base() + app + "/" + file) if app != "/" else (repo_base() + file))
  _in_dist = bool(dist and file in dist[1])
  if _in_dist: _url = dist[0] + file
  _is_ver = _is_version_file(file)
  if _in_dist and not _is_ver:
   items.append((file, _url, dist[1][file]))
   continue
  _draw_progress(x, no_of_files, file, label="checking")
  resp = requests.get(_url) if _is_ver else requests.head(_url)
  print(file, resp.status_code)
  if resp.status_code != 200:
   _status = resp.status_code
   try: resp.close()
   except: pass
   if _in_dist:


    return _check(app, third_party, _retried, _slim=False)



   if _status == 404 and not _retried and _ext_files is None:
    pprint("Updating file list", color="white", line=-1, _refresh=True)
    _fresh = get_updates(force=True)
    if _fresh and _fresh.get(app, []) != _files:
     load_settings.latest_available_apps = _fresh
     return _check(app, third_party, _retried=True)
   _draw_progress(x + 1, no_of_files, file, True, label="checking")
   return _stop_install(app, None, "Failed", "Install of " + _name + " failed: " + file + " (http " + str(_status) + ")")
  if _is_ver:

   data = [_latest_notes_only(file, _text(_get_pieces(resp))).encode("utf-8")]
   have[file] = data
   items.append((file, _url, _size(data)))
   data = None
  else:
   try: _len = int(resp.headers.get("content-length"))
   except (TypeError, ValueError): _len = -1
   try: resp.close()
   except: pass
   items.append((file, _url, _len))
 fonts = []
 if app != "/":

  needs, fonts = _requirements([(f, have[f]) for f in have])
  have_sys = _system_version()
  if needs and have_sys and _ver_num(needs) > _ver_num(have_sys):
   return _stop_install(app, None, "Update system", str(app) + " needs system v" + needs + " (this board has v" + have_sys
+ "). Update the system first, then install " + str(app) + ".")
  for x, name in enumerate(fonts):
   fname = "font_" + name + ".py"
   _draw_progress(x, len(fonts), fname, label="fonts")
   resp = requests.head(fonts_base() + fname)
   _status = resp.status_code
   try: _len = int(resp.headers.get("content-length"))
   except (TypeError, ValueError): _len = -1
   try: resp.close()
   except: pass
   if _status != 200:
    _draw_progress(x + 1, len(fonts), fname, True, label="fonts")
    return _stop_install(app, None, "Failed", "Install of " + str(app) + " failed: font " + fname + " (http " + str(_status) + ")")
   items.append((load_settings.FONTS_DIR + "/" + fname, fonts_base() + fname, _len))



 try:
  bs = os.statvfs("/")[0] or 512
  _need = 4 * bs
  for name, _url, size in items:
   path = name if name[0:1] == "/" else (app_path if app_path != "/" else "") + "/" + name
   try: old = os.stat(path)[6]
   except OSError: old = 0
   _need += max(0, _blocks(max(size, 0), bs) - _blocks(old, bs)) * bs
  _free = _free_space()
 except Exception as e:
  print("space check:", e); _need, _free = 0, 1
 if _need > _free:
  return _stop_install(app, None, "Storage full", "Install of " + _name + " stopped: not enough storage (" + _fmt_size(_need) + " needed, "
+ _fmt_size(_free) + " free). Nothing was changed. Delete an app or a downloaded skin and try again.")
 gc.collect()
 return {"app": app, "items": items, "have": have, "ext_raw": _ext_raw, "dir": app_path, "fonts": fonts, "made": _made,
"base": dist[0] if dist else (repo_base() if app == "/" else "")}


def _ver_num(v):
 try: return float(v)
 except (TypeError, ValueError): return 0.0


def _system_version():

 return load_settings.newest_version("/")


_FONT_NAME_CHARS = "abcdefghijklmnopqrstuvwxyz0123456789_"


def _latest_notes_only(fname, text):



 try: data = json.loads(text)
 except Exception: return text
 if not isinstance(data, dict) or fname not in data: return text
 out = {}
 for k in data:
  if k == fname or not (k[0:1] == "v" and k[1:2].isdigit()): out[k] = data[k]
 return json.dumps(out)


def _requirements(downloads):



 for fname, data in downloads:
  fname = str(fname)
  if "/" in fname or fname[0:1] != "v" or not fname[1:2].isdigit(): continue
  try: info = json.loads(data if isinstance(data, str) else _text(data))
  except Exception: return "", []
  if not isinstance(info, dict): return "", []
  needs = info.get("system", "")
  fonts = []
  for name in info.get("fonts", []) or []:
   if isinstance(name, str) and name and all(c in _FONT_NAME_CHARS for c in name) and name not in fonts:
    fonts.append(name)
  return (needs if isinstance(needs, str) else ""), fonts
 return "", []


def app_fonts(app_path):

 version = load_settings.newest_version(app_path)
 if not version:
  return []

 try:
  with open(app_path + "/v" + version) as version_file:
   return _requirements([("v" + version, version_file.read())])[1]
 except Exception as e:
  print("app fonts:", e)
 return []


def _names_in_file(path, needles, found):



 try:
  longest = max(len(n) for n in needles)
  keep = ""
  with open(path) as f:
   while True:
    piece = f.read(2048)
    if not piece: return
    text = keep + piece
    for n in needles:
     if n not in found and n in text: found.add(n)
    if len(found) == len(needles): return
    keep = text[-(longest - 1):] if longest > 1 else ""
 except Exception as e:
  print("font scan " + path + ":", e)


def _scan_code(path, needles, found, depth=0):

 try: names = os.listdir(path)
 except OSError: return
 for f in names:
  if len(found) == len(needles): return
  p = path + "/" + f
  if f[-3:] == ".py": _names_in_file(p, needles, found)
  elif "." not in f and depth < 2: _scan_code(p, needles, found, depth + 1)


def fonts_in_use(names):



 used = set()
 needles = ["font_" + n for n in names]
 found = set()
 for app in load_settings.installed_apps():
  path = load_settings.app_dir(app)
  for n in app_fonts(path):
   if n in names: used.add(n)
  _scan_code(path, needles, found)
  if len(found) == len(needles): break
 for n in names:
  if "font_" + n in found: used.add(n)
 return used


def remove_unused_fonts(fonts):



 removed = []
 here = []
 for name in fonts:
  try:
   os.stat(load_settings.FONTS_DIR + "/font_" + name + ".py")
   here.append(name)
  except OSError: pass
 if not here: return removed
 used = fonts_in_use(here)
 for name in here:
  if name in used: continue
  try:
   os.remove(load_settings.FONTS_DIR + "/font_" + name + ".py")
   removed.append(name)
  except OSError as e:
   print("remove font " + name + ":", e)
 return removed


def _same_file(path, pieces):


 try:
  if os.stat(path)[6] != _size(pieces): return False
  data = b"".join(pieces)
  pos = 0
  with open(path, "rb") as f:
   while True:
    piece = f.read(1024)
    if not piece: break
    if data[pos:pos + len(piece)] != piece: return False
    pos += len(piece)
  return pos == len(data)
 except Exception:
  return False


def _drop_empty_folder(app, app_path):


 if app == "/" or not app_path or app_path == "/": return
 try: os.chdir("/")
 except Exception: pass
 try: os.rmdir(app_path)
 except OSError: pass


def _is_version_file(fname):
 n = str(fname)
 return "/" not in n and n[0:1] == "v" and n[1:2].isdigit()


def _write_order(downloads):





 def _rank(d):
  n = str(d[0])
  if _is_version_file(n): return 3
  if n in ("main.py", "boot.py"): return 2
  return 0 if "/" in n else 1
 return sorted(downloads, key=_rank)


def _batches(items):

 out, group, total = [], [], 0
 for it in items:
  size = max(it[2], 0)
  if group and total + size > BATCH:
   out.append(group); group, total = [], 0
  group.append(it); total += size
 if group: out.append(group)
 return out


def _save_left(st, left):




 raw = "https://raw.githubusercontent.com/"
 base = st.get("base") or ""
 if not base.startswith(raw): return
 try:
  with open(LEFT_FILE, "w") as f:
   f.write(json.dumps({"base": base[len(raw):], "files": {it[0]: it[2] for it in st["items"]}, "left": left}))
 except Exception as e:
  print("update list:", e)


def _write(st):








 app = st["app"]
 _name = "system" if app == "/" else str(app)
 _ext_raw = st["ext_raw"]
 app_path = st.get("dir") or "/"
 have = st.get("have") or {}
 ok = True
 written = 0
 from load_screen import window
 try:
  import patches
 except Exception: patches = None
 try:
  os.chdir("/")
  if app != "/":
   try: load_settings.make_dirs(app_path)
   except Exception as e: print("install folder:", e)
   try: os.chdir(app_path)
   except: pass
  window.fill(0)
  items = _write_order(st["items"])
  total = len(items)
  if any(it[0].startswith(load_settings.FONTS_DIR + "/") for it in items):
   try: load_settings.make_dirs(load_settings.FONTS_DIR)
   except Exception as e: print("fonts folder:", e)
  for it in items:
   if "/" in it[0] and it[0][0] != "/":
    path = ""
    for part in it[0].split("/")[:-1]:
     path = path + "/" + part if path else part


     try: os.stat(path)
     except OSError:
      try: os.mkdir(path)
      except: pass
  left = [it[0] for it in items]
  if app == "/": _save_left(st, left)
  done = 0
  for group in _batches(items):
   gc.collect()
   if patches: patches.release()

   try: microcontroller.cpu.frequency = 240000000
   except: pass
   data = []
   for name, url, size in group:
    _draw_progress(done + len(data), total, name)
    if name in have:
     data.append((name, have.pop(name)))
     continue
    resp = requests.get(url)
    if resp.status_code != 200:
     _status = resp.status_code
     try: resp.close()
     except: pass
     raise OSError(name + " (http " + str(_status) + ")")
    pieces = _get_pieces(resp)
    if size >= 0 and _size(pieces) != size:
     raise OSError(name + ": " + str(_size(pieces)) + " of " + str(size) + " bytes")
    data.append((name, pieces))
    pieces = None
   try: microcontroller.cpu.frequency = 160000000
   except: pass
   for name, pieces in data:


    if not ok and _is_version_file(name): continue
    if name.startswith(load_settings.FONTS_DIR + "/") and _same_file(name, pieces): continue
    try:
     with open(name, "wb") as f:
      for piece in pieces: f.write(piece)
     written += 1
    except Exception as e:
     ok = False
     _why = "Install: could not write " + name + " (" + str(e) + ")"
     load_settings.notify(_why, "error")
     load_settings.log_error(_why)
   done += len(group)
   left = left[len(group):]
   if app == "/" and ok and left: _save_left(st, left)
   data = None
  gc.collect()
  if patches: patches.release()
  _draw_progress(total, total, items[-1][0] if items else "")


  if ok and app != "/":
   for name in st.get("fonts", []):
    try: os.remove(app_path + "/font_" + name + ".py")
    except OSError: pass
 except Exception as e:



  ok = False
  _why = "Install of " + _name + " stopped: " + type(e).__name__ + " " + str(e) + ". "
  if not written: _why += "Nothing was changed."
  elif app == "/": _why += "Restart the board: it fetches the files that are left when it starts."
  else: _why += "Install it again."
  pprint("Failed", color="white", line=-1, _refresh=True)
  load_settings.notify(_why[:200], "error")
  load_settings.log_error(_why)
  time.sleep(2)
  if app == "/" and not written:
   try: os.remove(LEFT_FILE)
   except OSError: pass
 finally:
  _leave_download()
 if not ok:


  if not written and st.get("made"): _drop_empty_folder(app, st["made"])
  _back_to_home_screen()
  return False
 if app == "/":
  try: os.remove(LEFT_FILE)
  except OSError: pass
 _finish(app, _ext_raw, app_path)
 return True


def _finish(app, _ext_raw, app_path=None):
 if app != "/" and not app_path: app_path = load_settings.app_dir(app)

 for _junk in _REPO_ONLY_FILES:
  try: os.remove(("/" if app == "/" else app_path + "/") + _junk)
  except OSError: pass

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
    for f in os.listdir(app_path):
     if f[0] == "v" and f[1:2].isdigit() and f[1:] != r_ver:
      try: os.remove(app_path + "/" + f)
      except: pass
 except: pass
 if _ext_raw:
  try:
   with open(app_path + "/.installed", "w") as f: f.write("")
  except: pass
 if app == "/":


  try:
   with open("reboot_required", "w") as f: f.write("")
  except OSError: pass
 _back_to_home_screen()


def install_app(app, third_party=False, _retried=False):

 st = _download(app, third_party, _retried)
 if st is not None:
  _write(st)


def stage_install(app, third_party=False):

 st = _download(app, third_party)
 _staged.pop(_key(app), None)
 if st is None:
  return False
 st["at"] = time.monotonic()
 _staged[_key(app)] = st
 return True


STAGED_S = 180


def staged_busy():



 if not _staged: return False
 now = time.monotonic()
 for k in list(_staged):
  if now - _staged[k].get("at", now) > STAGED_S:
   _staged.pop(k, None)
   gc.collect()
 return bool(_staged)


def drop_staged():

 if _staged:
  _staged.clear()
  gc.collect()


def commit_install(app):


 st = _staged.pop(_key(app), None)
 if st is None:
  return "nothing"
 return "written" if _write(st) else "failed"


def _back_to_home_screen():


 load_settings.installed_apps_list = []
 try: __main__.render_home_screen()
 except Exception as e:
  print("home screen:", e)
  window.fill(0)
  __main__.show_logo()


def _repo_api_base():




 url = settings["repository_url"]
 parts = url.replace("https://", "").split("/")
 return parts[1], parts[2]


_cached_apps = None




_cached_at = 0








_snapshot = None


def _valid_sha(sha):
 return isinstance(sha, str) and len(sha) == 40 and all(c in "0123456789abcdef" for c in sha)


def repo_base():



 url = settings["repository_url"]
 if not _valid_sha(_snapshot):
  return url
 parts = url.replace("https://", "", 1).split("/")
 if url.startswith("https://") and len(parts) >= 4 and parts[0] == "raw.githubusercontent.com" \
and parts[3:] in (["refs", "heads", "main", ""], ["main", ""]):
  return "https://raw.githubusercontent.com/" + parts[1] + "/" + parts[2] + "/" + _snapshot + "/"
 return url




_APPS_REPO = "MatrixBOX-dev/matrixbox-apps"
_FONTS_REPO = "MatrixBOX-dev/matrixbox-fonts"




APPS_BRANCH = "dist"
APPS_API_URL = "https://api.github.com/repos/" + _APPS_REPO + "/git/trees/" + APPS_BRANCH + "?recursive=1"



_apps_snapshot = None
_apps_branch = APPS_BRANCH


def apps_base():

 sha = _apps_snapshot if _valid_sha(_apps_snapshot) else _apps_branch
 return "https://raw.githubusercontent.com/" + _APPS_REPO + "/" + sha + "/"


def fonts_base():

 return "https://raw.githubusercontent.com/" + _FONTS_REPO + "/main/"







SYSTEM_DIST = "dist"


def _system_dist():


 try:
  if not _valid_sha(_snapshot): return None
  owner, repo = _repo_api_base()
  if repo_base() != "https://raw.githubusercontent.com/" + owner + "/" + repo + "/" + _snapshot + "/": return None
  sha = _latest_sha(owner, repo, SYSTEM_DIST)
  if not sha: return None
  base = "https://raw.githubusercontent.com/" + owner + "/" + repo + "/" + sha + "/"
  r = requests.get(base + "dist.json", timeout=10)
  try: d = json.loads(r.text) if r.status_code == 200 else None
  finally: r.close()
  if not isinstance(d, dict) or d.get("source") != _snapshot: return None
  files = d.get("files")
  return (base, files) if isinstance(files, dict) and files else None
 except Exception as e:
  print("slim system:", e)
  return None


def _latest_sha(owner, repo, branch="main"):

 try:
  r = requests.get(f"https://api.github.com/repos/{owner}/{repo}/commits/{branch}",
headers={"User-Agent": "MatrixBox", "Accept": "application/vnd.github.sha"}, timeout=10)
  try:
   sha = r.text.strip() if r.status_code == 200 else ""
  finally:
   r.close()
  return sha if _valid_sha(sha) else None
 except Exception as e:
  print("latest commit:", e)
  return None


_CACHE_SECS = 600


def _cache_fresh():
 return _cached_apps is not None and time.monotonic() - _cached_at < _CACHE_SECS


_THIRD_PARTY_APPS_API = "https://api.github.com/repos/MatrixBOX-dev/3rd_party_apps/git/trees/main?recursive=1"


_THIRD_PARTY_APPS_RAW = "https://raw.githubusercontent.com/MatrixBOX-dev/3rd_party_apps/refs/heads/main/"


def _store_api_url():

 try:
  owner, repo = _repo_api_base()
  if "raw.githubusercontent.com" not in settings["repository_url"] or not owner or not repo: return ""
  return f"https://api.github.com/repos/{owner}/{repo}/git/trees/main?recursive=1"
 except Exception as e:
  print("store api url:", e)
  return ""


_REPO_ONLY_FILES = ("README.md", "LICENSE.md", "LICENSE", ".gitignore")


def _catalog_from_paths(paths, sha=None, apps_paths=None, apps_sha=None, apps_branch=APPS_BRANCH):





 global _cached_apps, _cached_at, _snapshot, _apps_snapshot, _apps_branch
 apps = {}
 root_files = []
 paths = [p for p in paths if isinstance(p, str) and p.split("/")[0] not in ("apps", "fonts")]
 paths = paths + ["apps/" + p for p in (apps_paths or []) if isinstance(p, str)]
 for path in paths:
  if not isinstance(path, str) or not path or path[0] == "/" or "\\" in path or ".." in path.split("/"): continue
  parts = path.split("/")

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
  elif parts[0] == "fonts":


   continue
  else:
   continue
  if dirname not in apps: apps[dirname] = []
  apps[dirname].append(filename)

 system_files = root_files[:]
 if "lib" in apps:
  for f in apps["lib"]:
   system_files.append("lib/" + f)
 apps["/"] = system_files

 apps = {k: v for k, v in apps.items() if k in ("/", "lib") or "__init__.py" in v}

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

 load_settings.remote_ver_data = {}
 _cached_apps = apps
 _snapshot = sha if _valid_sha(sha) else None
 _apps_snapshot = apps_sha if _valid_sha(apps_sha) else None
 _apps_branch = apps_branch if apps_branch in (APPS_BRANCH, "main") else APPS_BRANCH
 _cached_at = time.monotonic()
 return apps


def _tree_paths(repo, sha, branch="main"):

 url = f"https://api.github.com/repos/{repo}/git/trees/{sha or branch}?recursive=1"
 resp = requests.get(url, headers={"User-Agent": "MatrixBox"}, timeout=10)
 try:
  if resp.status_code != 200:
   raise RuntimeError("catalog request returned HTTP " + str(resp.status_code))
  tree = json.loads(resp.text)["tree"]
 finally:
  resp.close()
 if not isinstance(tree, list):
  raise ValueError("catalog response does not contain a file tree")
 return [item["path"] for item in tree if item["type"] == "blob"]





SERVER_LIST = "https://data.t-skylt.se/appstore/latest"

def _from_server():
 resp = requests.get(SERVER_LIST, headers={"User-Agent": "MatrixBox"}, timeout=10)
 try:
  if resp.status_code != 200: raise RuntimeError("HTTP " + str(resp.status_code))
  d = json.loads(resp.text)
 finally:
  resp.close()
 return _catalog_from_paths(d["system"]["paths"], d["system"]["sha"], d["apps"]["paths"], d["apps"]["sha"], d["apps"]["branch"])

def get_updates(force=False):
 global _cached_apps
 if _cache_fresh() and not force:
  return _cached_apps
 print(settings)
 try:
  owner, repo = _repo_api_base()
  if not force and (owner + "/" + repo).lower() == "matrixbox-dev/matrixbox":
   try: return _from_server()
   except Exception as e: print("app list from data.t-skylt.se:", e)
  sha = _latest_sha(owner, repo)
  paths = _tree_paths(owner + "/" + repo, sha)
  _owner, _repo = _APPS_REPO.split("/")
  try:
   _branch = APPS_BRANCH
   apps_sha = _latest_sha(_owner, _repo, _branch)
   apps_paths = _tree_paths(_APPS_REPO, apps_sha, _branch)
  except Exception as e:
   print("apps from", APPS_BRANCH, "not readable, from main:", e)
   _branch = "main"
   apps_sha = _latest_sha(_owner, _repo)
   apps_paths = _tree_paths(_APPS_REPO, apps_sha)
  apps = _catalog_from_paths(paths, sha, apps_paths, apps_sha, _branch)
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
