# Display on/off schedule for the whole board (lib/screen_schedule.py, system 1.056), with an app
# for each part of the day since 1.086.
#
# Settings, "Display on/off schedule": the hours the display is on, for each day of the week,
# and which app runs in each of them. Outside those hours the LED panel is switched off, in every
# app and on the start screen. The app keeps running and drawing; the panel is only paused (the
# same switch the disk-write guard in patches.py uses), so the picture is there again the moment
# the panel comes back on.
#
# The rules:
#   - A press on the button, or the LED switch on the web page, during off hours turns the
#     display on until the next scheduled off time. That press does nothing else.
#   - A display switched off by hand comes on again at the next scheduled on time.
#   - After a restart the board follows the schedule again.
#   - While the board does not know the time (no WiFi yet), the display stays on.
#   - The app of a part of the day starts when that part starts. An app chosen by hand meanwhile
#     runs until the next part starts. On the start screen the part's app comes back after a
#     minute, in place of the screensaver. Off hours keep the last app running with the panel off.
#
# The settings are kept in /schedule.json:
#   {"on": 1, "tz": "Europe/Stockholm", "offset": 60, "days": ["07:00-22:00", .. 7, Monday first]}
#   a day: "07:00-22:00" on between those times (an off time not later than the on time runs
#          into the next day: "16:00-02:00"), "" on all day, "off" off all day,
#          or parts with an app each: "07:00-08:30 departures,08:30-12:00 dashboard,14:00-22:00 paint"
#          (no app: the app that runs keeps running; ".home": the app is closed, the start screen shows)
#          (a day stays text, so apps that show the days as text, and older systems, take it too)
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
#                            "dark": the schedule keeps the display off now, "app": the app of the hours now or ""}
#   POST /system/schedule   body: any of on, tz, offset, days -> the same answer
# Apps: dark() says whether the display is off, by the schedule or by hand (the button, the LED
# switch), so that nothing is fetched meanwhile;
# update() and days() change and read the schedule; app() is the app of the hours now (main.py
# starts it in place of the screensaver).
import json, sys, time
import ampule, load_settings

FILE = "/schedule.json"
HOME = ".home"          # a part's "app" that closes the app (no app can have a dot in its name)
HOST = "data.t-skylt.se"
PORT = 89

_cfg = {"on": 0, "tz": "", "offset": 0, "days": [""] * 7}
_spans = [None] * 7     # per day: None on all day, () off all day, [(on minute, off minute, app), ..]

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
_part = True            # the part of the day whose app was started (True: none, or the time is not known)


def dark():
    """True while the display is off: the schedule keeps it off, or it was switched off by hand."""
    return _dark or load_settings.led_off


def _span(text):
    try:
        a, b = text.split("-")
        s, e = int(a[:2]) * 60 + int(a[3:5]), int(b[:2]) * 60 + int(b[3:5])
        if len(a) == 5 and len(b) == 5 and a[2] == ":" and b[2] == ":" and 0 <= s < 1440 and 0 <= e < 1440: return (s, e)
    except Exception: pass
    return None


def _day(text):
    if text == "off": return ()
    if not text: return None
    r = []
    for p in text.split(","):
        p = p.strip()
        sp, a = _span(p[:11]), p[11:].strip()
        if not sp or (a and a != HOME and not load_settings._valid_app_name(a)): return None
        r.append(sp + (a,))
    return r


def _load():
    try:
        with open(FILE) as f: d = json.loads(f.read())
        days = [str(x) for x in d.get("days", [])][:7]
        _cfg.update(on=1 if d.get("on") else 0, tz=str(d.get("tz", ""))[:40], offset=int(d.get("offset", 0)),
                    days=days + [""] * (7 - len(days)))
    except Exception: pass
    _spans[:] = [_day(x) for x in _cfg["days"]]


def now():
    """(weekday, minute of the day) on the board's clock, Monday = 0. None while the time is not known."""
    if not _utc: return None
    u = _utc + int(time.monotonic() - _mono)
    off = _off if _off is not None else _cfg["offset"] * 60
    if _until and u >= _until: off = _then
    loc = u + off
    return (loc // 86400 + 3) % 7, (loc % 86400) // 60


def _part_at(wd, m):
    # The part of the day at that time: (its weekday, on minute, app). None: off.
    sp = _spans[wd]
    if sp is None: return (wd, -1, "")
    for s, e, a in sp:
        if s <= m < e or e <= s <= m: return (wd, s, a)     # (the second runs past midnight)
    for s, e, a in _spans[(wd - 1) % 7] or ():             # yesterday's, when they run into today
        if e <= s and m < e: return ((wd - 1) % 7, s, a)
    return None


def _start(a):
    # Starts a part's app, as the phone app's /system/run does. False: not now, it is tried again.
    if not a or (a != HOME and not load_settings.is_installed(a)): return True
    try:
        import __main__, app_settings
        u, i = sys.modules.get("updater"), sys.modules.get("installer")
        if (u and u.busy()) or (i and i.staged_busy()) or app_settings._pair["code"] or getattr(__main__, "setup_open", 0): return False
        r = app_settings._running()
        if a == HOME:
            __main__.autostart = False
            if r:
                print("Schedule: start screen")
                load_settings.run_next = None
                app_settings._close_running()
            return True
        if r == a: return True
        print("Schedule: app", a)
        if r:
            load_settings.run_next = a
            app_settings._close_running()
        else:
            load_settings.app_running = a
            if getattr(__main__, "autostart", 0): __main__.autostart = a    # (it would start over this one)
    except Exception as e: print("schedule app:", e)
    return True


def app():
    """The app of the part of the day that runs now, or ""."""
    return _part[2] if isinstance(_part, tuple) and _part[2] != HOME else ""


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
    # A display switched off by hand (the button, or the LED switch) is switched on.
    try:
        if load_settings.led_off:
            import load_screen
            load_settings.led_off = False
            load_screen.display.root_group.hidden = False
            load_screen.display.refresh()
            panel()
    except Exception as e: print("schedule led:", e)


def _evaluate():
    global _sched_on, _woken, _dark, _part
    t = now() if _cfg["on"] else None
    k = True if t is None else _part_at(t[0], t[1])
    s = k is not None
    if k != _part and (not isinstance(k, tuple) or _start(k[2])): _part = k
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
    load_settings.wake_app()
    return True


def unwake():
    """Takes back a wake(): the off hours go on (a message that had the display on has ended)."""
    global _woken
    if not _woken: return
    _woken = False
    _evaluate()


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


def _state():
    t = now()
    return {"ok": True, "on": _cfg["on"], "tz": _cfg["tz"], "offset": _cfg["offset"], "days": _cfg["days"],
            "now": [t[0], t[1]] if t else None, "dark": _dark, "app": app()}


def _answer():
    return (200, {"Content-Type": "application/json"}, json.dumps(_state()))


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
                if not isinstance(x, str) or len(x) > 300 or (x not in ("", "off") and _day(x) is None):
                    raise ValueError("a day is 07:00-22:00, 07:00-12:00 app,12:00-22:00 app, off or empty")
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
    _spans[:] = [_day(x) for x in _cfg["days"]]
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
<style>#sch-tabs{margin-right:30px}#sch-tabs button{padding:7px 0}#sch-tabs .sch-same:not(.on){opacity:.45}#sch-sr{padding-bottom:0}
.sch-g{display:grid;grid-template-columns:1fr 1fr 1.5fr 22px;gap:10px 8px;padding:12px 0 4px}.sch-g>select{grid-column:1/4}.sch-add{grid-column:1/3;justify-self:start}#sch-save{grid-column:3;justify-self:end}#sch-save:disabled{opacity:.35;cursor:default}
.sch-p{display:contents}.sch-p input:first-child{grid-column:1}.sch-off .sch-p{display:none}.sch-g select{min-width:0}
.sch-g input{width:100%;min-width:0;background:var(--surface2);border:1.5px solid var(--border);border-radius:var(--r);padding:10px 8px;color:var(--text);font-size:.93rem;font-family:inherit;-webkit-appearance:none;appearance:none;display:block;line-height:1.2;text-align:center}
.sch-g input::-webkit-date-and-time-value{text-align:center;margin:0}
.sch-x{background:none;border:0;color:var(--muted);font-size:1.3rem;cursor:pointer;padding:0}
@media(max-width:420px){.sch-g{grid-template-columns:1fr 1fr 22px}.sch-g>select,.sch-p select{grid-column:1/3}.sch-add{grid-column:1}#sch-save{grid-column:2}}</style>
<div class="toggle-row"><label for="sch-on" class="toggle-label">Follow a schedule</label>
<label class="switch"><input type="checkbox" id="sch-on"><span class="slider"></span></label></div>
<div class="field-help">The hours the display is on, and the app it shows. Outside them it is off; the button or the LED switch turns it on until the next off time.
An app chosen by hand runs until the next hours start.</div>
<div id="sch-days"><div class="seg" id="sch-tabs"></div>
<div class="sch-g" id="sch-sr"><select id="sch-same" aria-label="Same as"></select></div>
<div class="sch-g" id="sch-ed"><select aria-label="Hours"><option value="">On all day</option><option value="h">Hours</option><option value="off">Off all day</option></select></div>
<div class="sch-g"><button type="button" class="btn btn-ghost btn-sm sch-add" id="sch-add">+ Add hours</button><button type="button" class="btn btn-sm" id="sch-save" disabled>Save</button></div></div><div class="field-help" id="sch-now"></div>
<script>(function(){var S=@DATA@,A=S.apps||[],V=S.days.slice(),W=[],c=0,D=['Mon','Tue','Wed','Thu','Fri','Sat','Sun'],L=['Monday','Tuesday','Wednesday','Thursday','Friday','Saturday','Sunday'],
g=function(i){return document.getElementById(i)},o=g('sch-on'),T=g('sch-tabs'),X=g('sch-same'),P=g('sch-ed'),M=P.querySelector('select'),Y=g('sch-save'),N=g('sch-add'),tz='',i,h='';
try{tz=Intl.DateTimeFormat().resolvedOptions().timeZone||''}catch(e){}
for(i=0;i<7;i++){h+='<button type="button" data-d="'+i+'" aria-label="'+L[i]+'">'+D[i]+'</button>';W[i]=-1;for(c=0;c<i;c++)if(W[c]<0&&V[c]===V[i]){W[i]=c;break}}T.innerHTML=h;c=0;
function q(x){return String(x).replace(/[&<"]/g,function(c){return'&#'+c.charCodeAt(0)+';'})}
function F(m){if(window._toast)_toast(m||'Could not save','error')}
function part(a,z,v){var r=document.createElement('div'),s='<option value="">Last used view</option><option value=".home"'+(v==='.home'?' selected':'')+'>Start screen</option>',l=A.indexOf(v)<0&&v&&v!=='.home'?A.concat([v]):A;
l.forEach(function(x){s+='<option value="'+q(x)+'"'+(x===v?' selected':'')+'>'+q(x)+'</option>'});
r.className='sch-p';r.innerHTML='<input type="time" aria-label="On" value="'+a+'"><input type="time" aria-label="Off" value="'+z+'"><select aria-label="App">'+s+'</select><button type="button" class="sch-x" aria-label="Remove">&times;</button>';
P.appendChild(r)}
function set(v){var m=v.indexOf('-')>0;[].forEach.call(P.querySelectorAll('.sch-p'),function(r){P.removeChild(r)});M.value=m?'h':v;P.className='sch-g'+(m?'':' sch-off');
if(m)v.split(',').forEach(function(x){x=x.trim();part(x.slice(0,5),x.slice(6,11),x.slice(11).trim())});U()}
function U(){N.style.visibility=W[c]<0&&M.value==='h'?'':'hidden'}
function draw(){var s='<option value="-1">Own hours</option>',j;[].forEach.call(T.children,function(b,i){b.className=(i===c?'on':'')+(W[i]<0?'':' sch-same')});
for(j=0;j<c;j++)if(W[j]<0)s+='<option value="'+j+'">Same as '+L[j]+'</option>';X.innerHTML=s;X.value=W[c];
g('sch-sr').style.display=c?'':'none';P.style.display=W[c]<0?'':'none';set(V[c])}
function val(){var r=[],k=P.querySelectorAll('.sch-p'),j,f;if(M.value!=='h')return M.value;
for(j=0;j<k.length;j++){f=k[j].querySelectorAll('input,select');if(!f[0].value||!f[1].value)return null;r.push(f[0].value+'-'+f[1].value+(f[2].value?' '+f[2].value:''))}
return r.length?r.join(','):'off'}
function show(j){if(!j.ok)return F(j.error);o.checked=!!j.on;g('sch-days').style.display=j.on?'':'none';
var n=j.now,p=function(x){return(x<10?'0':'')+x};
g('sch-now').textContent=!j.on?'':n?"The board's clock: "+L[n[0]]+' '+p(Math.floor(n[1]/60))+':'+p(n[1]%60)+(j.tz?' ('+j.tz+')':''):'The board has not got the time yet. Until it has, the display stays on.'}
function go(b,k){b.tz=tz;b.offset=-new Date().getTimezoneOffset();
fetch('/system/schedule',{method:'POST',body:JSON.stringify(b)}).then(function(r){return r.json()}).then(function(j){show(j);if(j.ok&&k)k()}).catch(function(){F()})}
function send(){Y.disabled=false}addEventListener('beforeunload',function(e){if(!Y.disabled)e.preventDefault()});
Y.addEventListener('click',function(){for(var i=1;i<7;i++)if(W[i]>=0)V[i]=V[W[i]];go({days:V},function(){Y.disabled=true;if(window._toast)_toast('Schedule saved','success')})});
function keep(){var v=val();if(v!==null){V[c]=v;send()}}
show(S);draw();o.addEventListener('change',function(){go({on:o.checked?1:0})});if(S.on&&!S.tz&&tz)go({});
T.addEventListener('click',function(e){var d=e.target.getAttribute('data-d');if(d!==null){c=+d;draw()}});
X.addEventListener('change',function(){var t=+X.value;W[c]=t;if(t>=0)W.forEach(function(w,i){if(w===c)W[i]=t});draw();send()});
P.addEventListener('change',function(e){if(e.target===M){if(M.value==='h'&&!P.querySelector('.sch-p'))set('07:00-22:00');else P.className='sch-g'+(M.value==='h'?'':' sch-off');U()}keep()});
P.addEventListener('click',function(e){var t=e.target;
if(t.className==='sch-x'){P.removeChild(t.parentNode);if(!P.querySelector('.sch-p')){M.value='off';P.className='sch-g sch-off';U()}keep()}});
N.addEventListener('click',function(){var k=P.querySelectorAll('.sch-p'),v=k.length?k[k.length-1].querySelector('input+input').value||'07:00':'07:00';
part(v,((+v.slice(0,2)+1)%24+100+'').slice(1)+v.slice(2),'');keep()})})();</script></div>"""


def card():
    """The card on the Settings page."""
    d = _state()
    d["apps"] = load_settings.installed_apps()
    return _CARD.replace("@DATA@", json.dumps(d))


_load()
