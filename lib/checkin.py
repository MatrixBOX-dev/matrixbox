



































import gc, json, os, sys, time
import ampule, load_settings

FILE = "/checkin.json"
URL = "https://data.t-skylt.se/checkin"

_email = ""
_motd = ""
_next = time.monotonic() + 15
_fails = 0
_asked = False


def _load():
 global _email, _motd
 try:
  with open(FILE) as f: j = json.loads(f.read())
  _email, _motd = str(j.get("email", "")), str(j.get("motd", ""))
 except Exception: pass


def _save():

 j = {"email": _email}
 if _motd: j["motd"] = _motd
 with open(FILE, "w") as f: f.write(json.dumps(j))


def _set_motd(text):

 global _motd
 text = str(text or "").strip()[:300]
 if text == _motd: return
 _motd = text
 try: _save()
 except Exception: pass


def _departures_email():

 try:
  with open(load_settings.app_dir("departures") + "/settings.txt") as f:
   return str(json.loads(f.read()).get("user", "")).strip()
 except Exception:
  return ""


def _report():
 import wifi, microcontroller, __main__
 s = getattr(__main__, "settings", {})
 b = {"mac": "".join("%02x" % x for x in wifi.radio.mac_address), "up": int(time.monotonic())}
 def put(key, f):
  try:
   v = f()
   if v is not None: b[key] = v
  except Exception: pass
 w, h = int(s.get("width", 0)), int(s.get("height", 0))
 b["model"] = {(64, 32): "XS", (128, 32): "X", (192, 32): "XL", (128, 64): "2X"}.get((w, h)) or "%dx%d" % (w, h)
 put("system", lambda: load_settings.newest_version("/"))
 put("cp", lambda: ".".join(str(x) for x in sys.implementation.version[:3]))
 b["app"] = load_settings.app_running if isinstance(load_settings.app_running, str) else ""
 put("apps", lambda: dict((a, load_settings.newest_version(load_settings.app_dir(a))) for a in load_settings.installed_apps()))
 def disk():
  v = os.statvfs("/")
  b["disk"] = v[1] * v[2]
  return v[1] * v[4]
 put("free", disk)
 put("mem", gc.mem_free)
 put("reset", lambda: str(microcontroller.cpu.reset_reason).split(".")[-1])
 put("rssi", lambda: wifi.radio.ap_info.rssi)
 put("rot", lambda: int(s.get("rotation", 0)))
 put("temp", lambda: round(microcontroller.cpu.temperature, 1))
 put("tz", lambda: sys.modules["screen_schedule"]._cfg["tz"] or None)
 e = _email or _departures_email()
 if e: b["email"] = e
 return b


def _send():


 import __main__
 gc.collect()
 r = None
 try:
  r = __main__.requests.post(URL, data=json.dumps(_report()), headers={"Content-Type": "application/json"}, timeout=8)
  j = r.json() if r.status_code == 200 else {}
  return j if j.get("ok") else None
 finally:

  try:
   if r is not None:
    sock = r.socket
    r.close()
    __main__.requests._connection_manager.close_socket(sock)
  except Exception: pass
  gc.collect()


def tick():

 global _next, _fails, _asked
 mono = time.monotonic()
 if mono < _next: return
 _next = mono + 3600
 try:
  import wifi
  up = sys.modules.get("updater")
  if not wifi.radio.connected or (up and up.busy()):

   _next = mono + (120 if _asked or wifi.radio.connected else 10)
   return
  j = _send()
  if j is None:
   _fails += 1
   if not _asked: _next = mono + 60
  else:
   _fails = 0
   _asked = True
   _next = mono + min(max(int(j["next"]), 3600), 7 * 86400)
   if "motd" in j: _set_motd(j["motd"])
 except Exception as e:
  _fails += 1
  if not _asked: _next = mono + 60
  print("checkin:", e)
 if _fails > 3: _next = mono + 6 * 3600


def _answer(code=200, error=None):
 b = {"ok": error is None, "email": _email}
 if error: b["error"] = error
 return (code, {"Content-Type": "application/json"}, json.dumps(b))


@ampule.route("/system/email")
def _get(request):
 return _answer()


@ampule.route("/system/email", method="POST")
def _set(request):
 global _email, _next
 try: e = str(json.loads(request.body or "{}")["email"]).strip()
 except Exception: return _answer(400, "Send JSON: email")
 if e and (len(e) > 254 or " " in e or "@" not in e[1:-1]):
  return _answer(400, "That does not look like an e-mail address")
 if e != _email:
  was, _email = _email, e
  try: _save()
  except OSError:
   _email = was
   return _answer(500, "Could not save: the drive is read-only (unlocked over USB?)")
  _next = time.monotonic() + 5
 return _answer()


_CARD = """<div class="card"><div class="section-title">MatrixBOX account</div>
<label for="mx-email">Your e-mail address</label>
<input type="text" inputmode="email" id="mx-email" value="@EMAIL@" placeholder="your.name@example.com" autocomplete="email" autocapitalize="off" spellcheck="false" maxlength="254">
<div class="field-help">The address you used in the MatrixBOX shop. It links a subscription, such as Departures Premium,
to this board. It is sent to MatrixBOX over a secure connection. Leave it empty if you have none.</div>
<div class="field-help">Once a day the board tells MatrixBOX that it is running: its model, versions, installed apps,
free space and how it is doing, so we can help when something is wrong. Nothing an app shows is sent.
See the privacy policy on matrixbox.app.</div>
<script>(function(){var f=document.getElementById('mx-email'),was=f.value.trim();
function save(){var v=f.value.trim();if(v===was)return;
fetch('/system/email',{method:'POST',body:JSON.stringify({email:v})}).then(function(r){return r.json()}).then(function(j){
if(j.ok){was=j.email;if(window._toast)_toast(was?'E-mail address saved':'E-mail address removed','success')}
else if(window._toast)_toast(j.error||'Could not save','error')}).catch(function(){if(window._toast)_toast('Could not save','error')})}
f.addEventListener('change',save);f.addEventListener('keydown',function(e){if(e.key==='Enter'){e.preventDefault();f.blur()}})})();</script></div>"""


def _esc(s):
 return s.replace("&", "&amp;").replace('"', "&quot;").replace("<", "&lt;").replace(">", "&gt;")


def card():

 return _CARD.replace("@EMAIL@", _esc(_email))


def _motd_box():
 if not _motd: return ""
 return ('<div class="card motd"><div class="motd-title">SYSTEM INFORMATION:</div>'
'<div class="motd-text">' + _esc(_motd) + '</div></div>')




_MOTD_JS = """<script>(function(){var n=0;clearTimeout(window._motdT);
function again(){if(++n<15)window._motdT=setTimeout(ask,8000)}
function ask(){if(!document.getElementById('motd'))return;
fetch('/system/motd').then(function(r){return r.json()}).then(function(j){var b=document.getElementById('motd');
if(!b)return;if(j.done)b.innerHTML=j.html;else again()}).catch(again)}
window._motdT=setTimeout(ask,5000)})();</script>"""


def motd_card():

 return '<div id="motd">' + _motd_box() + '</div>' + ("" if _asked else _MOTD_JS)


@ampule.route("/system/motd")
def _motd_route(request):
 return (200, {"Content-Type": "application/json"}, json.dumps({"done": _asked, "html": _motd_box()}))


_load()
