from __main__ import *
import sys, time, gc
import load_screen
from check_button import check_if_button_pressed
from load_screen import *
try: import bitmaptools
except: bitmaptools = None
from font_compact import font_compact      # draft fonts, kept in the app's folder for now
from font_icons8 import font_icons8, ICONS8
from font_icons14 import font_icons14, ICONS14
try: from supervisor import ticks_ms
except: ticks_ms = lambda: int(time.monotonic() * 1000) & 0x1FFFFFFF

def ticks_diff(a, b):
    return ((a - b + 0x10000000) & 0x1FFFFFFF) - 0x10000000

# Glance (draft): clock, weather, forecast and calendar on one board, page by page.
# Made for the XS (64x32). The button: a quick press = next page, a long press (0.8 s) = leave the app.

microcontroller.cpu.frequency = 160000000
DISP_W = settings["width"]
DISP_H = settings["height"]
CFG_FILE = "glancesettings.txt"
PAGES = ("clock", "weather", "forecast", "calendar")

# -- COLOUR SCHEMES (main, second, accent, dim, good, bad) ---------------------
SCHEMES = {
    "airport": ("Airport",        0xf4f4f4, 0xffe14a, 0x4fd8ff, 0x3a3a3a, 0x3cff6e, 0xff3b3b),
    "green":   ("Terminal Green", 0x3cff6e, 0x1fbf4a, 0xb6ff9e, 0x0d3a17, 0xb6ff9e, 0xffdd33),
    "nordic":  ("Nordic Night",   0xd6ecff, 0x5aa0ff, 0x4fd8ff, 0x162a44, 0x7dffd0, 0xff7a9a),
    "pastel":  ("Cozy Pastel",    0xffe6cc, 0x9fe8c8, 0xc9a8ff, 0x363044, 0x9fe8c8, 0xff9a9a),
    "minimal": ("Minimal",        0xf4f4f4, 0x8a8a8a, 0xff3b3b, 0x2c2c2c, 0xf4f4f4, 0xff3b3b),
    "brand":   ("MatrixBOX",      0xf4f4f4, 0xff7a1a, 0xff7a1a, 0x3a1e08, 0x3cff6e, 0xff3b3b),
    "night":   ("Night Red",      0xff2a10, 0xb01a08, 0xff6a40, 0x2a0600, 0xff2a10, 0xff6a40),
}
SCHEME_ORDER = ("brand", "airport", "green", "nordic", "pastel", "minimal", "night")
C_BG, C_MAIN, C_SEC, C_ACC, C_DIM, C_GOOD, C_BAD, C_GHOST = 0, 1, 2, 3, 4, 5, 6, 7
T = 15                # "no pixel" in letter bitmaps
LAYER_C = {"#": C_MAIN, "y": C_ACC, "b": C_SEC, "d": C_GHOST}

# -- SETTINGS ------------------------------------------------------------------
try:
    with open(CFG_FILE) as f: cfg = json.loads(f.read())
except: cfg = {}
cfg.setdefault("scheme", "brand")
cfg.setdefault("brightness", 4)       # 1-10 (the page has a slider)
if cfg.get("bscale") != 10: cfg["brightness"] = min(10, cfg["brightness"] * 2); cfg["bscale"] = 10   # v0.1 used 1-5
cfg.setdefault("lang", "sv")
cfg.setdefault("clock", "seg")          # seg, big, tall
cfg.pop("ghost", None)
cfg.pop("font", None)                  # text is always Compact (Mini for the small print)
cfg.setdefault("secs", 8)               # seconds per page; 0 = only the button changes page
cfg.setdefault("pages", [1, 1, 1, 1])
cfg.setdefault("city", "Stockholm")
cfg.setdefault("lat", 59.33)
cfg.setdefault("lon", 18.07)
cfg.setdefault("tz", 60)                # minutes east of UTC, only if the time server is out
cfg.setdefault("events", "09:30 Standup\n16:00 Tandläkare\n18:30 Middag")
if cfg["scheme"] not in SCHEMES: cfg["scheme"] = "brand"

def save_cfg():
    try:
        with open(CFG_FILE, "w") as f: f.write(json.dumps(cfg))
    except Exception as e: print("save:", e)

def _scale(rgb24, k=1.0):
    b = min(10, max(1, int(cfg["brightness"]))) / 10 * k
    out = [int(((rgb24 >> s) & 255) * b) for s in (16, 8, 0)]
    m = max(out)
    if 0 < m < 16: out = [v * 16 // m for v in out]      # never darker than the panel's lowest step
    return tuple(out)

def setup_palette():
    s = SCHEMES[cfg["scheme"]]
    palette[C_BG] = (0, 0, 0)
    for i, c in ((C_MAIN, s[1]), (C_SEC, s[2]), (C_ACC, s[3]), (C_DIM, s[4]), (C_GOOD, s[5]), (C_BAD, s[6])):
        palette[i] = _scale(c)
    palette[C_GHOST] = _scale(s[4], 0.45)
    palette[T] = (0, 0, 0)

# -- TEXTS ---------------------------------------------------------------------
TXT = {
    "sv": {"days": ("sön", "mån", "tis", "ons", "tor", "fre", "lör"),
           "months": ("jan", "feb", "mar", "apr", "maj", "jun", "jul", "aug", "sep", "okt", "nov", "dec"),
           "feels": "känns", "in": "om", "now": "nu", "none": "inga fler idag", "tomorrow": "imorgon",
           "wx": {"clear": "Klart", "partly": "Halvklart", "cloud": "Mulet", "fog": "Dimma", "drizzle": "Duggregn",
                  "rain": "Regn", "heavy": "Skyfall", "sleet": "Snöblandat", "snow": "Snö", "thunder": "Åska"}},
    "en": {"days": ("sun", "mon", "tue", "wed", "thu", "fri", "sat"),
           "months": ("jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"),
           "feels": "feels", "in": "in", "now": "now", "none": "nothing more today", "tomorrow": "tomorrow",
           "wx": {"clear": "Clear", "partly": "Partly cloudy", "cloud": "Cloudy", "fog": "Fog", "drizzle": "Drizzle",
                  "rain": "Rain", "heavy": "Heavy rain", "sleet": "Sleet", "snow": "Snow", "thunder": "Thunder"}},
}
def tx(): return TXT.get(cfg["lang"], TXT["sv"])

# -- LETTERS -------------------------------------------------------------------
_GL = {}
_FONTS = {}

def font(name):
    """The draft fonts are loaded only when a page needs them."""
    if name in _FONTS: return _FONTS[name]
    if name == "seg": from font_seg24 import font_seg24 as f
    elif name == "big": from font_big20 import font_big20 as f
    elif name == "tall": from font_tall import font_tall as f
    elif name == "compact": f = font_compact
    elif name == "small": f = font_small
    elif name == "mini": f = font_mini
    elif name == "large": f = font_large
    _FONTS[name] = f
    return f

def tfont(): return font("compact")

def _ch(f, ch):
    if ch in f and isinstance(f[ch][1], int): return ch
    lo = ch.lower()
    if lo in f and isinstance(f[lo][1], int): return lo
    up = ch.upper()
    if up in f and isinstance(f[up][1], int): return up
    return None

def glyph(f, ch, c):
    key = (id(f), ch, c)
    g = _GL.get(key)
    if g is not None or key in _GL: return g
    if len(_GL) > 600: _GL.clear()
    g = None
    k = _ch(f, ch)
    if k is not None:
        fg = f[k]
        gw, fh = fg[0], f["fontheight"]
        if gw > 0:
            g = displayio.Bitmap(gw, fh, 16)
            g.fill(T)
            for x in range(gw):
                sh = gw - x
                for y in range(min(fh, len(fg) - 1)):
                    if (fg[y + 1] >> sh) & 1: g[x, y] = c
    _GL[key] = g
    return g

def text_w(s, f):
    w = 0
    for ch in s:
        k = _ch(f, ch)
        if k is not None: w += f[k][0]
    return w

def _blit(dst, g, x, y):
    x1, y1, x2, y2 = 0, 0, g.width, g.height
    if x < 0: x1 = -x
    if y < 0: y1 = -y
    if x + x2 > dst.width: x2 = dst.width - x
    if y + y2 > dst.height: y2 = dst.height - y
    if x2 <= x1 or y2 <= y1: return
    if bitmaptools:
        bitmaptools.blit(dst, g, x + x1, y + y1, x1=x1, y1=y1, x2=x2, y2=y2, skip_source_index=T)
    else:
        for yy in range(y1, y2):
            for xx in range(x1, x2):
                v = g[xx, yy]
                if v != T: dst[x + xx, y + yy] = v

def text(bmp, s, x, y, c, f):
    for ch in s:
        g = glyph(f, ch, c)
        if g is None: continue
        _blit(bmp, g, x, y)
        x += g.width
    return x

def text_r(bmp, s, xr, y, c, f): return text(bmp, s, xr - text_w(s, f), y, c, f)
def text_c(bmp, s, xc, y, c, f): return text(bmp, s, xc - text_w(s, f) // 2, y, c, f)

def icon(bmp, small, name, x, y):
    f, names = (font_icons8, ICONS8) if small else (font_icons14, ICONS14)
    w = 0
    for ch, layer in names.get(name, ()):
        g = glyph(f, ch, LAYER_C.get(layer, C_MAIN))
        if g is not None:
            _blit(bmp, g, x, y); w = g.width
    return x + w

def ring(bmp, x, y, c):          # a 3x3 degree sign for the Large font (it has none)
    for dx, dy in ((1, 0), (0, 1), (2, 1), (1, 2)):
        if 0 <= x + dx < bmp.width and 0 <= y + dy < bmp.height: bmp[x + dx, y + dy] = c

# -- CLOCK (Date header of the T-skylt time server, as in the Time app) -------
_MON = {"Jan": 1, "Feb": 2, "Mar": 3, "Apr": 4, "May": 5, "Jun": 6, "Jul": 7, "Aug": 8, "Sep": 9, "Oct": 10, "Nov": 11, "Dec": 12}
clock = {"utc": 0, "mono": 0.0, "off": cfg["tz"] * 60, "src": ""}

def _days(y, m, d):
    if m <= 2: y -= 1
    era = y // 400
    yoe = y - era * 400
    doy = (153 * (m + (-3 if m > 2 else 9)) + 2) // 5 + d - 1
    doe = yoe * 365 + yoe // 4 - yoe // 100 + doy
    return era * 146097 + doe - 719468

def _civil(z):
    """(year, month, day) of a day number from 1970-01-01."""
    z += 719468
    era = z // 146097
    doe = z - era * 146097
    yoe = (doe - doe // 1460 + doe // 36524 - doe // 146096) // 365
    y = yoe + era * 400
    doy = doe - (365 * yoe + yoe // 4 - yoe // 100)
    mp = (5 * doy + 2) // 153
    d = doy - (153 * mp + 2) // 5 + 1
    m = mp + 3 if mp < 10 else mp - 9
    return (y + 1 if m <= 2 else y), m, d

def _tz_secs(z):
    z = z.strip()
    if not z or z in ("GMT", "UTC", "UT", "Z"): return 0
    sign = -1 if z[0] == "-" else 1
    z = z[1:].replace(":", "") if z[0] in "+-" else z
    if len(z) >= 4 and z[:4].isdigit(): return sign * (int(z[:2]) * 3600 + int(z[2:4]) * 60)
    return 0

def parse_http_date(s):
    try:
        p = s.strip().split()
        if p[0][-1:] == ",": p = p[1:]
        d, mo, y = int(p[0]), _MON[p[1][:3]], int(p[2])
        t = p[3].split(":")
        off = _tz_secs(p[4]) if len(p) > 4 else 0
        return _days(y, mo, d) * 86400 + int(t[0]) * 3600 + int(t[1]) * 60 + int(t[2]) - off, off
    except: return 0, 0

def sync_time():
    try:
        with pool.socket() as s:
            s.settimeout(5)
            s.connect(("data.t-skylt.se", 89))
            s.sendall(b"GET / HTTP/1.0\r\nHost: data.t-skylt.se\r\n\r\n")
            buf = bytearray(512)
            n = s.recv_into(buf)
            raw = bytes(buf[:n]).decode("utf-8")
        utc, off = parse_http_date(raw.split("Date:", 1)[1].split("\r\n")[0])
        if utc:
            clock["utc"], clock["mono"], clock["off"], clock["src"] = utc, time.monotonic(), off, "t-skylt"
            return True
    except Exception as e: print("Time server:", e)
    return False

def local_now():
    """Local seconds since 1970 (0 if the time is not known yet)."""
    if not clock["utc"]: return 0
    return clock["utc"] + int(time.monotonic() - clock["mono"]) + clock["off"]

def split_time(loc):
    days = loc // 86400
    s = loc - days * 86400
    y, m, d = _civil(days)
    return {"y": y, "m": m, "d": d, "wd": (days + 4) % 7, "h": s // 3600, "min": (s // 60) % 60, "s": s % 60, "days": days}

def hm(h, m): return ("0" if h < 10 else "") + str(h) + ":" + ("0" if m < 10 else "") + str(m)
def date_str(t): return tx()["days"][t["wd"]] + " " + str(t["d"]) + " " + tx()["months"][t["m"] - 1]

# -- WEATHER (Open-Meteo, as in the Weather app) -------------------------------
weather = {"ok": False, "last": -9999.0, "err": ""}
WX_MIN = 15 * 60

def wmo(code, day=1):
    if code == 0: return "clear", ("sun" if day else "clear_night")
    if code <= 2: return "partly", ("partly" if day else "partly_night")
    if code == 3: return "cloud", "cloud"
    if code in (45, 48): return "fog", "fog"
    if 51 <= code <= 57: return "drizzle", "rain"
    if code in (65, 82): return "heavy", "heavy_rain"
    if 61 <= code <= 64 or 80 <= code <= 81: return "rain", "rain"
    if code in (66, 67): return "sleet", "sleet"
    if 71 <= code <= 77 or code in (85, 86): return "snow", "snow"
    if code >= 95: return "thunder", "thunder"
    return "cloud", "cloud"
ICON8_OF = {"sun": "sun", "clear_night": "moon", "partly": "partly", "partly_night": "partly", "cloud": "cloud", "fog": "fog",
            "rain": "rain", "heavy_rain": "rain", "sleet": "sleet", "snow": "snow", "thunder": "thunder"}

def fetch_weather():
    weather["last"] = time.monotonic()
    try:
        url = ("https://api.open-meteo.com/v1/forecast?latitude=" + str(cfg["lat"]) + "&longitude=" + str(cfg["lon"]) +
               "&current=temperature_2m,apparent_temperature,weather_code,is_day"
               "&daily=weather_code,temperature_2m_max,temperature_2m_min&timezone=auto&forecast_days=5")
        r = requests.get(url, timeout=10)
        if not clock["utc"]:
            utc, off = parse_http_date(r.headers.get("date", ""))
            if utc: clock["utc"], clock["mono"], clock["src"] = utc, time.monotonic(), "weather"
        j = r.json()
        r.close()
        cur, dl = j["current"], j["daily"]
        if clock["src"] != "t-skylt": clock["off"] = j.get("utc_offset_seconds", clock["off"])
        weather.update({"ok": True, "err": "", "temp": cur["temperature_2m"], "feels": cur["apparent_temperature"],
                        "code": cur["weather_code"], "day": cur.get("is_day", 1),
                        "days": [(dl["time"][i], dl["temperature_2m_max"][i], dl["temperature_2m_min"][i], dl["weather_code"][i])
                                 for i in range(len(dl["time"]))]})
        j = None
    except Exception as e:
        weather["err"] = str(e)
        print("Weather:", e)
    gc.collect()

def deg(v): return str(int(v + 0.5) if v >= 0 else -int(-v + 0.5))

# -- CALENDAR ------------------------------------------------------------------
# One event per line:  "16:00 Dentist" (every day), "mon 09:30 Standup" / "mån 09:30 Standup"
# (every week), "2026-12-24 15:00 Kalle Anka" (that day).
_WD = {}
for _l in TXT.values():
    for _i, _d in enumerate(_l["days"]): _WD[_d] = _i

def events_on(t):
    out = []
    for line in cfg["events"].split("\n"):
        p = line.strip().split(" ", 1)
        if len(p) < 2: continue
        first, rest = p[0].lower(), p[1].strip()
        if first in _WD:
            if _WD[first] != t["wd"]: continue
            p = rest.split(" ", 1)
            if len(p) < 2: continue
            first, rest = p[0], p[1].strip()
        elif len(first) == 10 and first[4] == "-":
            try:
                if (int(first[:4]), int(first[5:7]), int(first[8:10])) != (t["y"], t["m"], t["d"]): continue
            except: continue
            p = rest.split(" ", 1)
            if len(p) < 2: continue
            first, rest = p[0], p[1].strip()
        q = first.replace(".", ":").split(":")
        try: h, m = int(q[0]), int(q[1])
        except: continue
        out.append((h * 60 + m, rest))
    out.sort()
    return out

# -- PAGES ---------------------------------------------------------------------
bmp = displayio.Bitmap(DISP_W, DISP_H, 16)
screen = displayio.Group()
screen.append(displayio.TileGrid(bmp, pixel_shader=palette))
scroll = {"tg": None, "w": 0, "x": 0, "full": None, "win": None}
state = {"page": 0, "since": 0.0, "drawn": "", "msg": ""}

def drop_scroll():
    if scroll["tg"] is not None:
        for i in range(len(screen)):
            if screen[i] is scroll["tg"]:
                screen.pop(i); break
    scroll["tg"] = scroll["full"] = scroll["win"] = None

def scroll_title(s, x0, y, c, f):
    """Text wider than the space from x0 to the right edge scrolls there: the whole text is drawn
    once (two copies end to end) and a window onto it moves one pixel per step."""
    drop_scroll()
    w = text_w(s, f)
    gap = 24
    full = displayio.Bitmap(w + gap + DISP_W, f["fontheight"], 16)
    text(full, s, 0, 0, c, f); text(full, s, w + gap, 0, c, f)
    win = displayio.Bitmap(DISP_W - x0, f["fontheight"], 16)
    tg = displayio.TileGrid(win, pixel_shader=palette, x=x0, y=y)
    screen.append(tg)
    scroll.update({"tg": tg, "w": w + gap, "x": 0, "full": full, "win": win})
    scroll_show()

def scroll_show():
    full, win, off = scroll["full"], scroll["win"], scroll["x"]
    if bitmaptools:
        bitmaptools.blit(win, full, 0, 0, x1=off, y1=0, x2=off + win.width, y2=win.height)
    else:
        for yy in range(win.height):
            for xx in range(win.width): win[xx, yy] = full[off + xx, yy]

_BL = {}
def _blank(f, ch):
    """(blank columns on the left, on the right) of a letter."""
    k = (id(f), ch)
    if k not in _BL:
        g = f[ch]; w = g[0]
        ink = [x for x in range(w) if any((r >> (w - x)) & 1 for r in g[1:])]
        _BL[k] = (ink[0], w - 1 - ink[-1]) if ink else (0, 0)
    return _BL[k]

def draw_clock(t):
    st = cfg["clock"]
    s = hm(t["h"], t["min"])
    blink = t["s"] % 2 == 0
    if st == "tall":
        f = font("tall")
        text_c(bmp, s, DISP_W // 2, 2, C_MAIN, f)
        text_c(bmp, date_str(t), DISP_W // 2, 13, C_SEC, f)
    else:
        f = font(st)
        y = 0 if st == "seg" else 1
        # 1 px of space on each side of the colon, measured from the letters' own blank columns
        pos, x = [], 0
        for i in range(len(s)):
            ch = s[i]
            if ch == ":" and i: x += 1 - (_blank(f, ":")[0] + _blank(f, s[i - 1])[1])
            if i and s[i - 1] == ":": x += 1 - (_blank(f, ":")[1] + _blank(f, ch)[0])
            pos.append(x)
            x += f[ch][0]
        x0 = (DISP_W - x) // 2
        for i in range(len(s)):
            ch = s[i]
            g = glyph(f, ch, C_MAIN)
            if g is not None and (ch != ":" or blink): _blit(bmp, g, x0 + pos[i], y)
    y = 25                                    # bottom line in Compact: weather and date
    f = tfont()
    if weather["ok"]:
        x = icon(bmp, True, ICON8_OF[wmo(weather["code"], weather["day"])[1]], 0, y)
        text(bmp, deg(weather["temp"]) + "°", x + 1, y, C_SEC, f)
    if st != "tall": text_r(bmp, date_str(t), DISP_W, y, C_ACC, f)

def draw_weather(t):
    f = tfont()
    if not weather["ok"]:
        text(bmp, "...", 2, 2, C_MAIN, f); return
    kind, ic = wmo(weather["code"], weather["day"])
    icon(bmp, False, ic, 0, 0)
    x = text(bmp, deg(weather["temp"]), 17, 0, C_MAIN, font("large"))
    ring(bmp, x + 1, 1, C_MAIN)
    d0 = weather["days"][0]
    hi, lo = deg(d0[1]) + "°", deg(d0[2]) + "°"
    lab = text_w("max " + hi, f) <= DISP_W - x - 6 and text_w("min " + lo, f) <= DISP_W - x - 6
    text_r(bmp, ("max " if lab else "") + hi, DISP_W, 0, C_GOOD, f)      # today's highest and lowest
    text_r(bmp, ("min " if lab else "") + lo, DISP_W, 8, C_SEC, f)
    # bottom: one line in Tall (two Tall lines need 22 px, there are 16), taking turns every 3 s
    if (t["s"] // 3) % 2 == 0: text(bmp, tx()["wx"][kind], 1, 18, C_ACC, font("tall"))
    else: text(bmp, tx()["feels"] + " " + deg(weather["feels"]), 1, 18, C_SEC, font("tall"))

def draw_forecast(t):
    if not weather["ok"]: return
    mini, f = font("mini"), font("compact")
    n = 4
    cw = DISP_W // n
    for i, (day, mx, mn, code) in enumerate(weather["days"][1:1 + n]):
        cx = i * cw + cw // 2
        try: wd = (_days(int(day[:4]), int(day[5:7]), int(day[8:10])) + 4) % 7
        except: wd = 0
        text_c(bmp, tx()["days"][wd], cx, 0, C_ACC, f)
        icon(bmp, True, ICON8_OF[wmo(code, 1)[1]], cx - 4, 8)
        s = deg(mx) + "°"
        if text_w(s, f) > cw: s = deg(mx)           # "-10°" does not fit a 16 px column
        text_c(bmp, s, cx, 16, C_MAIN, f)
        text_c(bmp, deg(mn) + "°", cx, 26, C_SEC, mini)

def draw_calendar(t, first):
    # Compact lines: the date, then one event per line ("16:00 Tandläkare"); the next event is
    # brighter and its title scrolls if it is too long, the ones after it are cut at the edge
    f = tfont()
    x = icon(bmp, True, "calendar", 0, 0)
    text(bmp, date_str(t), x + 2, 0, C_ACC, f)
    nowm = t["h"] * 60 + t["min"]
    left = [e for e in events_on(t) if e[0] > nowm - 30]          # an event that began < 30 min ago still shows
    if first: drop_scroll()
    y = 8
    if not left:
        text(bmp, tx()["none"], 0, y, C_SEC, f)
        y += 8
        ev = events_on(split_time((t["days"] + 1) * 86400))
        if ev: text(bmp, tx()["tomorrow"], 0, y, C_ACC, f); y += 8
        left, first_c = ev, C_SEC
    else: first_c = C_MAIN
    for i, (m, title) in enumerate(left):
        if y + 7 > DISP_H: break
        x = text(bmp, hm(m // 60, m % 60), 0, y, C_GOOD if i == 0 and first_c == C_MAIN else C_SEC, f) + 3
        if i == 0 and first_c == C_MAIN and text_w(title, f) > DISP_W - x:
            if first: scroll_title(title, x, y, C_MAIN, f)
        else:
            text(bmp, title, x, y, first_c if i == 0 else C_SEC, f)
        y += 8

def redraw(first=False):
    loc = local_now()
    bmp.fill(C_BG)
    if not loc:
        text(bmp, "Glance", 0, 0, C_MAIN, tfont())
        text(bmp, state["msg"] or "...", 0, 10, C_SEC, font("mini"))
        return
    t = split_time(loc)
    p = PAGES[state["page"]]
    if p != "calendar" and first: drop_scroll()
    if p == "clock": draw_clock(t)
    elif p == "weather": draw_weather(t)
    elif p == "forecast": draw_forecast(t)
    else: draw_calendar(t, first)

def next_page():
    for k in range(1, 5):
        p = (state["page"] + k) % 4
        if cfg["pages"][p]:
            state["page"] = p; break
    state["since"] = time.monotonic()
    redraw(True)
    display.refresh()

# -- WEB -----------------------------------------------------------------------
with open("glance.html") as f: html_body = f.read()

@ampule.route("/", method="GET")
def page(request):
    return (200, {}, header("Glance", app=True) + html_body + footer())

@ampule.route("/exit", method="GET")
def exit_app(request):
    load_settings.app_running = False
    return (302, {"Location": "/"}, "")

@ampule.route("/settings", method="GET")
def get_settings(request):
    out = dict(cfg)
    out["schemes"] = [[k, SCHEMES[k][0]] + ["#%06x" % c for c in SCHEMES[k][1:]] for k in SCHEME_ORDER]
    out["page_now"] = state["page"]
    out["weather_err"] = weather["err"]
    out["clock_src"] = clock["src"]
    return (200, {}, json.dumps(out))

def _int(v, lo, hi, d):
    try: return min(hi, max(lo, int(v)))
    except: return d

@ampule.route("/", method="POST")
def post(request):
    q = request.params
    pal = refetch = False
    if "scheme" in q and q["scheme"] in SCHEMES: cfg["scheme"] = q["scheme"]; pal = True
    if "brightness" in q: cfg["brightness"] = _int(q["brightness"], 1, 10, 4); pal = True
    if "lang" in q and q["lang"] in TXT: cfg["lang"] = q["lang"]
    if "clock" in q and q["clock"] in ("seg", "big", "tall"): cfg["clock"] = q["clock"]
    if "secs" in q: cfg["secs"] = _int(q["secs"], 0, 120, 8)
    if "pages" in q:
        pg = [1 if c == "1" else 0 for c in q["pages"][:4]]
        if len(pg) == 4 and sum(pg): cfg["pages"] = pg
    if "show" in q:
        state["page"] = _int(q["show"], 0, 3, 0); state["since"] = time.monotonic()
    if "lat" in q and "lon" in q:
        try:
            cfg["lat"], cfg["lon"] = round(float(q["lat"]), 4), round(float(q["lon"]), 4)
            cfg["city"] = ampule.url_decoder(q.get("city", "")).strip()[:40] or "?"
            refetch = True
        except: return (200, {}, json.dumps({"error": "bad place"}))
    if pal: setup_palette()
    _GL.clear()
    if refetch: fetch_weather()
    save_cfg()
    redraw(True); display.refresh()
    return (200, {}, json.dumps({"ok": True, "city": cfg["city"]}))

@ampule.route("/events", method="POST")
def post_events(request):
    cfg["events"] = (request.body or "")[:1500]
    save_cfg()
    redraw(True); display.refresh()
    return (200, {}, json.dumps({"ok": True}))

# -- MAIN LOOP -----------------------------------------------------------------
setup_palette()
display.root_group = screen
state["msg"] = "time..."
redraw(); display.refresh()
if sync_time(): state["synced"] = time.monotonic()
state["msg"] = "weather..."
redraw(); display.refresh()
fetch_weather()
if not cfg["pages"][state["page"]]: next_page()
state["since"] = time.monotonic()
redraw(True); display.refresh()
gc.collect()

SCROLL_MS = 45
last_sec = -1
last_listen = last_scroll = last_btn = ticks_ms()
while load_settings.app_running:
    t = ticks_ms()
    if ticks_diff(t, last_listen) >= 120:
        last_listen = t
        ampule.listen(socket)
    if ticks_diff(t, last_btn) >= 30:
        last_btn = t
        b = check_if_button_pressed()
        if b == 1: next_page()
        elif b == 2: load_settings.app_running = False; break
    if scroll["tg"] is not None and ticks_diff(t, last_scroll) >= SCROLL_MS:
        last_scroll = t
        scroll["x"] = (scroll["x"] + 1) % scroll["w"]
        scroll_show()
        display.refresh()
    now = time.monotonic()
    loc = local_now()
    if not loc and now - state.get("retry", 0) >= 30:     # no clock yet: try again now and then
        state["retry"] = now
        if sync_time(): state["synced"] = now
        if not weather["ok"]: fetch_weather()
    sec = loc % 86400
    if sec != last_sec:                       # once a second: the page is drawn again
        last_sec = sec
        hold = cfg["secs"] * (2 if scroll["tg"] is not None else 1)
        if cfg["secs"] and now - state["since"] >= hold and sum(cfg["pages"]) > 1:
            if now - weather["last"] >= WX_MIN:   # between pages: the screen may stand still a moment
                fetch_weather()
            if now - state.get("synced", 0) >= 6 * 3600 and sync_time(): state["synced"] = now
            next_page()
        else:
            redraw(); display.refresh()
        if not cfg["secs"] and now - weather["last"] >= WX_MIN: fetch_weather()
    time.sleep(0.005)

drop_scroll()
