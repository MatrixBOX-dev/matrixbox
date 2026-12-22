# Display on/off schedule for the whole board (lib/screen_schedule.py, system 1.056).
#
# Settings, "Display on/off schedule": the hours the display is on, for each day of the week.
# Outside those hours the LED panel is switched off, in every app and on the start screen. The
# app keeps running and drawing; the panel is only paused (the same switch the disk-write guard
# in patches.py uses), so the picture is there again the moment the panel comes back on.
#
# The rules:
#   - A press on the button, or the LED switch on the web page, during off hours turns the
#     display on until the next scheduled off time. That press does nothing else.
#   - A display switched off by hand comes on again at the next scheduled on time.
#   - After a restart the board follows the schedule again.
#   - While the board does not know the time (no WiFi yet), the display stays on.
#
# The settings are kept in /schedule.json:
#   {"on": 1, "tz": "Europe/Stockholm", "offset": 60, "days": ["07:00-22:00", .. 7, Monday first]}
#   a day: "07:00-22:00" on between those times (an off time not later than the on time runs
#          into the next day: "16:00-02:00"), "" on all day, "off" off all day
#   tz and offset (minutes east of UTC) come from the browser or phone that saved the schedule
#   (or from the app that handed its hours over, see update()).
#
# The time: data.t-skylt.se:89 /time?tz=<tz>. The answer's Date line gives the time, and its
# body the time zone's difference to UTC and when that changes next (summer time):
#   {"offset": 3600, "until": 1806195600, "then": 7200}
# A server that does not know /time still sends the Date line; then "offset" from the file is used.
#
# Routes (they answer while an app runs too):
#   GET  /system/schedule   {"ok", "on", "tz", "offset", "days", "now": [weekday, minute] or null,
#                            "dark": the schedule keeps the display off now}
#   POST /system/schedule   body: any of on, tz, offset, days -> the same answer
# Apps: dark() says whether the display is off, by the schedule or by hand (the button, the LED
# switch), so that nothing is fetched meanwhile;
# update() and days() change and read the schedule.
import json, sys, time
import ampule, load_settings

FILE = "/schedule.json"
HOST = "data.t-skylt.se"
PORT = 89

_cfg = {"on": 0, "tz": "", "offset": 0, "days": [""] * 7}
_spans = [None] * 7     # per day: None on all day, () off all day, (on minute, off minute)

_utc = 0                # the time (seconds since 1970, UTC) when time.monotonic() was _mono
_mono = 0.0
_off = None             # the time zone's seconds east of UTC as the server gave them (None: use the file's)
_until = 0              # from this time (UTC) on the difference is _then (0: not known)
_then = 0
_next_sync = 0.0
_fails = 0

_next = 0.0             # next look at the clock (time.monotonic())
_sched_on = True        # what the schedule says now (True too when it is off or the time is not known)
_woken = False          # switched on by hand during off hours: on until the next off time
_dark = False           # the schedule keeps the panel off


def dark():
    """True while the display is off: the schedule keeps it off, or it was switched off by hand."""
    return _dark or load_settings.led_off


def _span(text):
    if text == "off": return ()
    try:
        a, b = text.split("-")
        s, e = int(a[:2]) * 60 + int(a[3:5]), int(b[:2]) * 60 + int(b[3:5])
        if len(a) == 5 and len(b) == 5 and a[2] == ":" and b[2] == ":" and 0 <= s < 1440 and 0 <= e < 1440: return (s, e)
    except Exception: pass
    return None


def _load():
    try:
        with open(FILE) as f: d = json.loads(f.read())
        days = [str(x) for x in d.get("days", [])][:7]
        _cfg.update(on=1 if d.get("on") else 0, tz=str(d.get("tz", ""))[:40], offset=int(d.get("offset", 0)),
                    days=days + [""] * (7 - len(days)))
    except Exception: pass
    _spans[:] = [_span(x) for x in _cfg["days"]]


def now():
    """(weekday, minute of the day) on the board's clock, Monday = 0. None while the time is not known."""
    if not _utc: return None
    u = _utc + int(time.monotonic() - _mono)
    off = _off if _off is not None else _cfg["offset"] * 60
    if _until and u >= _until: off = _then
    loc = u + off
    return (loc // 86400 + 3) % 7, (loc % 86400) // 60


def _on_at(wd, m):
    sp = _spans[wd]
    if sp is None: return True
    if sp:
        if sp[0] < sp[1]:
            if sp[0] <= m < sp[1]: return True
        elif m >= sp[0]: return True            # runs past midnight
    y = _spans[(wd - 1) % 7]                    # yesterday's hours, when they run into today
    return bool(y) and y[1] <= y[0] and m < y[1]


def panel():
    # Off: the panel is paused (brightness 0), whatever the app draws. On: it shows the picture again.
    # (Called by the LED switch in web_interface.py and by main.py when an app has ended, too.)
    try:
        import load_screen
        if dark(): load_screen.display.brightness = 0.0
        else:
            p = sys.modules.get("patches")
            if p and p.holding(): return        # held off for a disk write: comes on when that ends
            load_screen.display.brightness = 1.0
    except Exception as e: print("schedule panel:", e)


def rebuilt():
    """load_screen calls this after it has built the display anew (a new panel starts switched on)."""
    if dark(): panel()


def _manual_on():
    # A display switched off by hand (the LED switch, or the button in an app that has its own
    # switch) is switched on.
    try:
        hook = load_settings.led_hook
        if hook:
            if hook(False): hook(True)
        elif load_settings.led_off:
            import load_screen
            load_settings.led_off = False
            load_screen.display.root_group.hidden = False
            load_screen.display.refresh()
            panel()
    except Exception as e: print("schedule led:", e)


def _evaluate():
    global _sched_on, _woken, _dark
    t = now() if _cfg["on"] else None
    s = True if t is None else _on_at(t[0], t[1])
    if s != _sched_on:
        _sched_on = s
        _woken = False                          # a scheduled off time ends "on until the next off time"
        if s: _manual_on()                      # a scheduled on time ends "off by hand"
    d = not s and not _woken
    if d != _dark:
        _dark = d
        print("Schedule: display", "off" if d else "on")
        panel()
    elif d: panel()                             # (a panel built anew meanwhile stays off)


def wake():
    """The button or the LED switch during off hours: the display is on until the next scheduled
    off time. True when it was off because of the schedule (the press then does nothing else)."""
    global _woken, _dark
    if not _dark: return False
    _woken = True
    _dark = False
    print("Schedule: display on by hand")
    panel()
    _manual_on()
    return True


def _days(y, m, d):
    # days since 1970-01-01
    if m <= 2: y -= 1
    era = y // 400
    yoe = y - era * 400
    doy = (153 * (m - 3 if m > 2 else m + 9) + 2) // 5 + d - 1
    return era * 146097 + yoe * 365 + yoe // 4 - yoe // 100 + doy - 719468


def _http_date(s):
    # "Tue, 22 Dec 2026 00:47:54 +0100" (or GMT) -> seconds since 1970, UTC
    p = s.strip().split()
    if p[0][-1:] == ",": p = p[1:]
    mo = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec").index(p[1][:3]) + 1
    t = p[3].split(":")
    off = 0
    z = p[4] if len(p) > 4 else ""
    if z[:1] in ("+", "-") and len(z) >= 5:
        off = (int(z[1:3]) * 3600 + int(z[3:5]) * 60) * (-1 if z[0] == "-" else 1)
    return _days(int(p[2]), mo, int(p[0])) * 86400 + int(t[0]) * 3600 + int(t[1]) * 60 + int(t[2]) - off


def _sync(mono):
    # Asks the server for the time. Rarely: twice a day, and after a failure in 1, 5, then 30 minutes.
    global _utc, _mono, _off, _until, _then, _next_sync, _fails
    try:
        import wifi, __main__
        if not wifi.radio.connected: raise OSError("no WiFi")
        buf = bytearray(600)
        n = 0
        with __main__.pool.socket() as s:
            s.settimeout(4)
            s.connect((HOST, PORT))
            s.sendall(("GET /time?tz=" + _cfg["tz"] + " HTTP/1.0\r\nHost: " + HOST + "\r\n\r\n").encode())
            mv = memoryview(buf)
            while n < len(buf):
                try: k = s.recv_into(mv[n:], len(buf) - n)
                except OSError:
                    if n: break
                    raise
                if not k: break
                n += k
                i = bytes(buf[:n]).find(b"\r\n\r\n")
                if i >= 0 and n > i + 4 and buf[n - 1] == 10: break   # the answer ends with a new line
        raw = bytes(buf[:n]).decode("utf-8")
        head, body = raw, ""
        if "\r\n\r\n" in raw: head, body = raw.split("\r\n\r\n", 1)
        utc = _http_date(head.split("Date:", 1)[1].split("\r\n")[0])
        _utc, _mono = utc, time.monotonic()
        try:
            j = json.loads(body)
            _off, _until, _then = int(j["offset"]), int(j.get("until", 0)), int(j.get("then", 0))
        except Exception:
            _off, _until = None, 0              # a server without /time: the file's offset
        _fails = 0
        _next_sync = mono + 12 * 3600
        return True
    except Exception as e:
        print("schedule time:", e)
        _fails += 1
        _next_sync = mono + (60 if _fails == 1 else 300 if _fails == 2 else 1800)
        return False


def tick():
    """Called after every ampule.listen() (patches.py): looks at the clock every other second."""
    global _next
    mono = time.monotonic()
    if mono < _next: return
    _next = mono + 2
    try:
        if _cfg["on"] and mono >= _next_sync: _sync(mono)
        _evaluate()
    except Exception as e: print("schedule:", e)     # never into the app's loop


def _answer():
    t = now()
    return (200, {"Content-Type": "application/json"},
            json.dumps({"ok": True, "on": _cfg["on"], "tz": _cfg["tz"], "offset": _cfg["offset"], "days": _cfg["days"],
                        "now": [t[0], t[1]] if t else None, "dark": _dark}))


@ampule.route("/system/schedule")
def _get(request):
    return _answer()


def update(b):
    """Changes the schedule: b holds any of on, tz, offset, days (see the top of this file).
    Returns None, or what is wrong as a text. Apps use it too (Departures hands over the hours
    it kept itself before 1.045)."""
    global _off, _until
    try:
        new = dict(_cfg)
        if "on" in b: new["on"] = 1 if b["on"] else 0
        if "days" in b:
            days = b["days"]
            if not isinstance(days, list) or len(days) != 7: raise ValueError("days: seven entries, Monday first")
            for x in days:
                if x not in ("", "off") and _span(x) is None: raise ValueError("a day is 07:00-22:00, off or empty")
            new["days"] = list(days)
        if "tz" in b:
            tz = str(b["tz"])[:40]
            for c in tz:
                if not (c.isalpha() or c.isdigit() or c in "/_+-"): raise ValueError("tz: a name such as Europe/Stockholm")
            new["tz"] = tz
        if "offset" in b:
            new["offset"] = int(b["offset"])
            if not -840 <= new["offset"] <= 840: raise ValueError("offset: minutes east of UTC")
    except Exception as e:
        return str(e) or "not accepted"
    if new == _cfg: return None
    try:
        with open(FILE, "w") as f: f.write(json.dumps(new))
    except Exception:
        return "The board could not save (its drive is read-only)"
    zone = (new["tz"], new["offset"]) != (_cfg["tz"], _cfg["offset"])
    _cfg.update(new)
    _spans[:] = [_span(x) for x in _cfg["days"]]
    if zone: _off, _until = None, 0             # another time zone: the server is asked again
    if _cfg["on"] and (zone or not _utc): _sync(time.monotonic())
    _evaluate()
    return None


def days():
    """The seven days as they are kept, Monday first."""
    return list(_cfg["days"])


@ampule.route("/system/schedule", method="POST")
def _set(request):
    try: b = json.loads(request.body or "{}")
    except Exception: b = None
    why = update(b) if isinstance(b, dict) else "Send JSON: any of on, tz, offset, days"
    if why:
        return (500 if "read-only" in why else 400, {"Content-Type": "application/json"}, json.dumps({"ok": False, "error": why}))
    return _answer()


_CARD = """<div class="card"><div class="section-title">Display on/off schedule</div>
<style>.sch-row{display:flex;align-items:center;gap:6px;margin:6px 0}.sch-row span{flex:0 0 2.6em;font-size:.85rem}
.sch-row select{flex:1 1 0;min-width:0;width:auto;padding:8px 26px 8px 8px;font-size:.85rem}
.sch-row input{flex:0 0 auto;background:var(--surface2);border:1.5px solid var(--border);border-radius:var(--r);padding:7px 4px;color:var(--text);font-size:.85rem}</style>
<div class="toggle-row"><label for="sch-on" class="toggle-label">Follow a schedule</label>
<label class="switch"><input type="checkbox" id="sch-on"><span class="slider"></span></label></div>
<div class="field-help">The hours the display is on, for each day. Outside them the display is off in every app.
A press on the button, or the LED switch at the top of this page, turns it on until the next off time.
An off time earlier than the on time runs past midnight into the next day.</div>
<div id="sch-days"></div><div class="field-help" id="sch-now"></div>
<script>(function(){var S=@DATA@,D=['Mon','Tue','Wed','Thu','Fri','Sat','Sun'],L=['Monday','Tuesday','Wednesday','Thursday','Friday','Saturday','Sunday'],
g=function(i){return document.getElementById(i)},o=g('sch-on'),h='',tz='',i;
try{tz=Intl.DateTimeFormat().resolvedOptions().timeZone||''}catch(e){}
for(i=0;i<7;i++)h+='<div class="sch-row"><span>'+D[i]+'</span><select id="sm'+i+'" aria-label="'+L[i]+'"><option value="">On all day</option><option value="h">Hours</option><option value="off">Off all day</option></select><input type="time" id="sa'+i+'" aria-label="On"><input type="time" id="sz'+i+'" aria-label="Off"></div>';
g('sch-days').innerHTML=h;
function vis(i){var s=g('sm'+i).value==='h'?'':'none';g('sa'+i).style.display=s;g('sz'+i).style.display=s}
function show(j){if(!j.ok){if(window._toast)_toast(j.error||'Could not save','error');return}
o.checked=!!j.on;g('sch-days').style.display=j.on?'':'none';
for(var i=0;i<7;i++){var v=j.days[i],m=v.indexOf('-')>0;g('sm'+i).value=m?'h':v;if(m){g('sa'+i).value=v.slice(0,5);g('sz'+i).value=v.slice(6)}vis(i)}
var n=j.now,p=function(x){return(x<10?'0':'')+x};
g('sch-now').textContent=!j.on?'':n?"The board's clock: "+L[n[0]]+' '+p(Math.floor(n[1]/60))+':'+p(n[1]%60)+(j.tz?' ('+j.tz+')':''):'The board has not got the time yet. Until it has, the display stays on.'}
function send(){var d=[];for(var i=0;i<7;i++){var m=g('sm'+i).value;if(m==='h'){var a=g('sa'+i).value,z=g('sz'+i).value;if(!a||!z)return;m=a+'-'+z}d.push(m)}
fetch('/system/schedule',{method:'POST',body:JSON.stringify({on:o.checked?1:0,days:d,tz:tz,offset:-new Date().getTimezoneOffset()})}).then(function(r){return r.json()}).then(show).catch(function(){if(window._toast)_toast('Could not save','error')})}
show(S);o.addEventListener('change',send);if(S.on&&!S.tz&&tz)send();
for(i=0;i<7;i++)(function(i){g('sm'+i).addEventListener('change',function(){if(this.value==='h'&&!g('sa'+i).value){g('sa'+i).value='07:00';g('sz'+i).value='22:00'}vis(i);send()});
g('sa'+i).addEventListener('change',send);g('sz'+i).addEventListener('change',send)})(i)})();</script></div>"""


def card():
    """The card on the Settings page."""
    return _CARD.replace("@DATA@", _answer()[2])


_load()
