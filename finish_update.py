



















import os, microcontroller

_LEFT = "update_left.json"

_ROOT = "/"
_HOST = "raw.githubusercontent.com"
_URL = "https://" + _HOST + "/MatrixBOX-dev/matrixbox/refs/heads/main/"
_BRANCH = "dist"

_DEAD = ("README.md", "LICENSE.md", "lib/downloader.py", "lib/fetch_data.py")


def _versions():
 return [n for n in os.listdir(_ROOT) if n[0:1] == "v" and n[1:2].isdigit()]


def _size(path):
 try: return os.stat(_ROOT + path)[6]
 except OSError: return -1


def _free():
 s = os.statvfs(_ROOT)
 return s[0] * s[3]


def _remove(path):
 try:
  os.remove(_ROOT + path)
  print("finish_update: removed", path)
 except OSError: pass


def _left():


 try:
  import json
  with open(_ROOT + _LEFT) as f: d = json.load(f)
  base, files, left = d["base"], d["files"], d["left"]
  if not (isinstance(base, str) and base and isinstance(files, dict) and isinstance(left, list)): return None
  return base, files, [p for p in left if p in files]
 except Exception:
  return None


def needed():






 try:
  if _size(_LEFT) >= 0: return True
  if len(_versions()) < 2: return False
  if _free() < 16384: return True
  for folder in ("", "lib/"):
   for n in os.listdir(_ROOT + folder):
    if n[-3:] == ".py" and _size(folder + n) % 512 == 0: return True
 except Exception as e:
  print("finish_update:", e)
 return False


def _say(first, second=""):



 print("finish_update:", first, second)
 try:
  import sys
  screen = sys.modules.get("load_screen")
  if screen is None or "patches" not in sys.modules: return
  screen.pprint(first, line=0, color="brightwhite")
  screen.pprint(second, line=1, color="white")
 except Exception as e:
  print("finish_update: display:", e)


def _stop(why):
 why = "Update not finished: " + why
 _close()
 print("finish_update:", why)
 try:
  import load_settings
  load_settings.log_error(why)
 except Exception: pass
 _say("Update", "not finished")
 return False


_sock = None


def _close():
 global _sock
 try:
  if _sock is not None: _sock.close()
 except Exception: pass
 _sock = None


def _get(pool, ctx, path):


 global _sock
 try:
  if _sock is None:
   _sock = ctx.wrap_socket(pool.socket(pool.AF_INET, pool.SOCK_STREAM), server_hostname=_HOST)
   _sock.settimeout(20)
   _sock.connect((_HOST, 443))
  _sock.send(("GET /" + path + " HTTP/1.1\r\nHost: " + _HOST + "\r\nUser-Agent: MatrixBOX\r\n\r\n").encode())
  buf = bytearray(4096)
  head = b""
  while b"\r\n\r\n" not in head:
   n = _sock.recv_into(buf)
   if not n: raise OSError("no answer for " + path)
   head += bytes(buf[:n])
  i = head.find(b"\r\n\r\n")
  lines = head[:i].decode().split("\r\n")
  status, length = lines[0].split(" ")[1], -1
  for line in lines[1:]:
   if line[:15].lower() == "content-length:": length = int(line[15:])
  if length < 0: raise OSError("no length for " + path)
  parts = [head[i + 4:]]
  got = len(parts[0])
  while got < length:
   n = _sock.recv_into(buf)
   if not n: raise OSError(path + " was cut off")
   parts.append(bytes(buf[:n]))
   got += n
  if status != "200": raise OSError("http " + status + " for " + path)
  return b"".join(parts)
 except Exception:
  _close()
  raise


def _fetch(pool, ctx, base, path, size):




 have = max(_size(path), 0)
 staged = _free() >= size + 4096
 if not staged and _free() + have < size + 1024:
  raise OSError("no room for " + path)



 try: microcontroller.cpu.frequency = 240000000
 except: pass
 try: data = _get(pool, ctx, base + path)
 finally:
  try: microcontroller.cpu.frequency = 160000000
  except: pass
 if size >= 0 and len(data) != size: raise OSError(path + ": " + str(len(data)) + " of " + str(size) + " bytes")
 target = path + ".new" if staged else path
 try:
  with open(_ROOT + target, "wb") as f: f.write(data)
 except Exception:
  if staged: _remove(target)
  raise
 data = None
 if staged:
  try: os.remove(_ROOT + path)
  except OSError: pass
  os.rename(_ROOT + target, _ROOT + path)


def run(reason="the last update was cut off"):


 import json
 print("finish_update:", reason)
 try:
  with open(_ROOT + "settings.txt") as f: settings = json.load(f)
 except Exception: settings = {}
 url = settings.get("repository_url") or _URL
 start = "https://" + _HOST + "/"
 if url[:len(start)] != start: return _stop("the system comes from another address")
 base = "/".join(url[len(start):].split("/")[:2]) + "/" + _BRANCH + "/"
 left = _left()
 if left is None and _size(_LEFT) >= 0: _remove(_LEFT)
 _say("Finishing", "update")


 for path in _DEAD: _remove(path)
 for folder in ("", "lib/"):
  for n in os.listdir(_ROOT + folder):
   if n[-4:] == ".new": _remove(folder + n)
   elif n[-4:] == ".mpy" and _size(folder + n[:-4] + ".py") >= 0: _remove(folder + n)

 try:
  import wifi, socketpool, ssl
  if not wifi.radio.connected:
   wifi.radio.connect(settings.get("ssid") or "T-Skylt WIFI", settings.get("password") or "dunderskurre", timeout=20)
  pool, ctx = socketpool.SocketPool(wifi.radio), ssl.create_default_context()
 except Exception as e:
  return _stop("no WiFi (" + str(e) + ")")
 if left:



  base, sizes, names = left
  files = {p: (-1 if p[0:1] == "v" and p[1:2].isdigit() and "/" not in p else sizes[p]) for p in names}
  todo = sorted((("/" not in p and p[0:1] == "v" and p[1:2].isdigit()), p) for p in names)
  if not todo:
   _remove(_LEFT)
   print("finish_update: nothing was left")
   return False
 else:
  try:
   files = json.loads(_get(pool, ctx, base + "dist.json").decode())["files"]
  except Exception as e:
   return _stop("the list of files could not be read (" + str(e) + ")")

  files = {p: files[p] for p in files
if ("/" not in p or p[:4] == "lib/") and p not in ("README.md", "LICENSE.md")}
  if not [p for p in files if p[0:1] == "v" and p[1:2].isdigit()]:
   return _stop("the list of files has no version file")
  todo = sorted((files[p] - max(_size(p), 0), p) for p in files if _size(p) != files[p])
  if not todo:
   print("finish_update: every file is whole")
   return False
 for i, (grows, path) in enumerate(todo):
  _say("Finishing", "update " + str(i + 1) + "/" + str(len(todo)))
  print("finish_update:", path, files[path])
  for attempt in (1, 2, 3):
   try:
    _fetch(pool, ctx, base, path, files[path])
    break
   except Exception as e:
    print("finish_update:", e)
    if attempt == 3: return _stop(str(e))
 for p in files:
  if files[p] >= 0 and _size(p) != files[p]: return _stop(p + " has the wrong size")

 if left:
  _remove(_LEFT)
  new = [p for p in left[1] if "/" not in p and p[0:1] == "v" and p[1:2].isdigit()]
  for n in _versions():
   if new and n not in new: _remove(n)
 else:
  for n in _versions():
   if n not in files: _remove(n)
 _close()
 _say("Update done", "Restarting")
 microcontroller.reset()
