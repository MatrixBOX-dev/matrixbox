from __main__ import *
import sys, time, gc
import load_screen
from check_button import check_if_button_pressed
from load_screen import *
try: import bitmaptools
except: bitmaptools = None

# Newsreader (draft): headlines from news feeds (RSS/Atom) and news APIs (JSON),
# shown the way the Departures app shows departures.
#   list   - rows like the departure list: source, headline, age; a long headline
#            scrolls in its row, one row at a time, then the next page comes
#   ticker - each row scrolls headlines sideways
#   feed   - whole headlines, word-wrapped, scroll upwards
# The button: short press = next mode, long press = leave the app.

microcontroller.cpu.frequency = 160000000

DISP_W = settings["width"]
DISP_H = settings["height"]
CFG_FILE = "newssettings.txt"
MODES = ("list", "ticker", "feed")

# -- SOURCES -------------------------------------------------------------------
# id: (tag on the board, name, group, colour, kind, url)
# kind "rss" reads RSS and Atom feeds, "hn" the Hacker News search API (JSON).
SOURCES = {
    "svt": ("SVT", "SVT Nyheter", "Sweden", (0, 200, 90), "rss", "https://www.svt.se/nyheter/rss.xml"),
    "ekot": ("SR", "Sveriges Radio Ekot", "Sweden", (40, 140, 255), "rss", "https://api.sr.se/api/rss/program/83"),
    "dn": ("DN", "Dagens Nyheter", "Sweden", (255, 60, 60), "rss", "https://www.dn.se/rss/"),
    "svd": ("SVD", "Svenska Dagbladet", "Sweden", (90, 150, 255), "rss", "https://www.svd.se/feed/articles.rss"),
    "ab": ("AB", "Aftonbladet", "Sweden", (255, 220, 0), "rss", "https://rss.aftonbladet.se/rss2/small/pages/sections/senastenytt/"),
    "exp": ("EXP", "Expressen", "Sweden", (255, 40, 40), "rss", "https://www.expressen.se/rss/nyheter"),
    "bbc": ("BBC", "BBC News World", "World", (255, 50, 50), "rss", "https://feeds.bbci.co.uk/news/world/rss.xml"),
    "aj": ("AJ", "Al Jazeera", "World", (255, 170, 0), "rss", "https://www.aljazeera.com/xml/rss/all.xml"),
    "gu": ("GU", "The Guardian World", "World", (60, 120, 255), "rss", "https://www.theguardian.com/world/rss"),
    "nyt": ("NYT", "New York Times World", "World", (200, 200, 200), "rss", "https://rss.nytimes.com/services/xml/rss/nyt/World.xml"),
    "npr": ("NPR", "NPR News", "World", (80, 120, 255), "rss", "https://feeds.npr.org/1001/rss.xml"),
    "sky": ("SKY", "Sky News World", "World", (0, 170, 255), "rss", "https://feeds.skynews.com/feeds/rss/world.xml"),
    "wsj": ("WSJ", "Wall Street Journal World", "World", (180, 180, 180), "rss", "https://feeds.a.dj.com/rss/RSSWorldNews.xml"),
    "ts": ("TS", "Tagesschau", "World", (40, 110, 255), "rss", "https://www.tagesschau.de/xml/rss2/"),
    "hn": ("HN", "Hacker News", "Tech", (255, 102, 0), "hn", "https://hn.algolia.com/api/v1/search?tags=front_page"),
}
SOURCE_ORDER = ("svt", "ekot", "dn", "svd", "ab", "exp", "bbc", "aj", "gu", "nyt", "npr", "sky", "wsj", "ts", "hn")
CUSTOM_COLORS = ((255, 120, 200), (120, 255, 200), (200, 140, 255))
MAX_CUSTOM = 3

# -- SETTINGS ------------------------------------------------------------------
try:
    with open(CFG_FILE) as f:
        cfg = json.loads(f.read())
except:
    cfg = {}
cfg.setdefault("sources", ["svt", "ekot", "bbc", "aj"])
cfg.setdefault("custom", [])          # [{"name": ..., "url": ...}]
cfg.setdefault("mode", "list")
cfg.setdefault("font", "auto")        # auto, small, large
cfg.setdefault("clock", 1)
cfg.setdefault("age", 1)
cfg.setdefault("color", "orange")
cfg.setdefault("speed", 3)
cfg.setdefault("brightness", 3)
cfg.setdefault("pause", 1)            # feed: stop for a moment at each headline
cfg.setdefault("per_source", 5)
cfg.setdefault("interval", 10)        # minutes between updates
cfg.setdefault("tz", 60)              # minutes east of UTC, used only if the time server is out
if cfg["mode"] not in MODES: cfg["mode"] = "list"

def save_cfg():
    try:
        with open(CFG_FILE, "w") as f:
            f.write(json.dumps(cfg))
    except Exception as e:
        print("Could not save settings:", e)

with open("newsreader.html") as f: html_body = f.read()

def _src(sid):
    """(tag, name, group, rgb, kind, url) of a source, own feeds included (ids c0, c1 ...)."""
    if sid in SOURCES: return SOURCES[sid]
    if sid[:1] == "c":
        try:
            i = int(sid[1:])
            c = cfg["custom"][i]
            tag = c.get("tag") or c["name"][:4].upper()
            return (tag, c["name"], "Own", CUSTOM_COLORS[i % len(CUSTOM_COLORS)], "rss", c["url"])
        except: pass
    return None

def enabled_sources():
    out = [s for s in SOURCE_ORDER if s in cfg["sources"]]
    for i in range(len(cfg["custom"])):
        out.append("c" + str(i))
    return out

# -- PALETTE -------------------------------------------------------------------
# Colours as in Departures: orange text, white clock, grey extra info, at a brightness 1-5.
C_BLACK, C_TEXT, C_WHITE, C_GREY, C_DIM = 0, 1, 2, 3, 4
C_TAG0 = 5            # 5-14: one colour per source
T = 15                # "no pixel" in the letter bitmaps (never shown)
TEXT_COLORS = {"orange": (250, 100, 0), "amber": (200, 100, 0), "yellow": (230, 180, 0), "white": (170, 170, 170)}
_tag_slot = {}

def _scale(rgb):
    k = min(5, max(1, int(cfg.get("brightness", 3))))
    return (rgb[0] * k // 5, rgb[1] * k // 5, rgb[2] * k // 5)

def setup_palette():
    palette[C_BLACK] = (0, 0, 0)
    palette[C_TEXT] = _scale(TEXT_COLORS.get(cfg.get("color"), TEXT_COLORS["orange"]))
    palette[C_WHITE] = _scale((170, 170, 170))
    palette[C_GREY] = _scale((70, 70, 70))
    palette[C_DIM] = _scale((22, 22, 22))
    palette[T] = (0, 0, 0)
    _tag_slot.clear()
    for i, sid in enumerate(enabled_sources()[:10]):
        s = _src(sid)
        palette[C_TAG0 + i] = _scale(s[3])
        _tag_slot[sid] = C_TAG0 + i

def tag_color(sid):
    return _tag_slot.get(sid, C_GREY)

# -- TEXT ----------------------------------------------------------------------
# The board fonts have no ( ) ; " $ in the Small font and no ( ) ; $ in the Large one,
# and the Small font's comma is empty. These stand in for them.
_OVR_S = {
    ",": ["...", "...", "...", "...", "...", "..#", "..#", ".#."],
    ";": ["...", "...", "...", "..#", "...", "..#", "..#", ".#."],
    "(": ["...#", "..#.", ".#..", ".#..", ".#..", "..#.", "...#", "...."],
    ")": [".#..", "..#.", "...#", "...#", "...#", "..#.", ".#..", "...."],
    '"': [".#.#", ".#.#", "....", "....", "....", "....", "....", "...."],
    "$": ["..#..", ".####", "#.#..", ".###.", "..#.#", "####.", "..#..", "....."],
}
_OVR_L = {
    "(": ["...##", "..##.", ".##..", ".##..", ".##..", ".##..", ".##..", ".##..", "..##.", "...##"],
    ")": [".##..", "..##.", "...##", "...##", "...##", "...##", "...##", "...##", "..##.", ".##.."],
    ";": ["...", "...", "...", ".##", ".##", "...", "...", "...", ".##", ".##", ".#."],
    "$": ["...##..", "..#####", ".##.##.", ".##.##.", "..####.", "...####", "...##.#", "...##.#", ".#####.", "...##.."],
}
# Letters the fonts lack, written with ones they have
_FOLD = {"ñ": "n", "Ñ": "N", "ç": "c", "Ç": "C", "à": "a", "À": "A", "ã": "a", "Ã": "A", "ì": "i", "î": "i",
         "ï": "i", "ò": "o", "õ": "o", "ù": "u", "û": "u", "ê": "e", "È": "E", "Ê": "E", "ş": "s", "Ş": "S",
         "ğ": "g", "ı": "i", "İ": "I", "ț": "t", "ș": "s", "ā": "a", "ē": "e", "ī": "i", "ō": "o", "ū": "u",
         "[": "(", "]": ")", "{": "(", "}": ")", "<": "(", "=": "-", "@": "a", "|": "/", "~": "-", "\\": "/",
         "½": " 1/2", "¼": " 1/4", "¾": " 3/4", "×": "x", "€": "EUR", "£": "GBP", "¤": "", "°": "", "ʼ": "'", "´": "'", "`": "'", '"': "'"}
# Typographic characters in headlines, mapped before anything is drawn
_REPL = {"’": "'", "‘": "'", "“": '"', "”": '"', "„": '"', "«": '"', "»": '"',
         "–": "-", "—": "-", "…": "...", " ": " ", "′": "'", "″": '"', "​": "",
         "‐": "-", "‑": "-", "•": "-", "·": "-", "\t": " ", "\n": " ", "\r": " "}
_ENT = {"amp": "&", "lt": "<", "gt": ">", "quot": '"', "apos": "'", "nbsp": " ", "ndash": "-", "mdash": "-",
        "hellip": "...", "rsquo": "'", "lsquo": "'", "ldquo": '"', "rdquo": '"', "laquo": '"', "raquo": '"'}

def _overrides(f):
    if f is font_small: return _OVR_S
    if f is font_large: return _OVR_L
    return None

_GL = {}

def glyph(f, ch, c):
    """The letter as a small bitmap: colour c where it is lit, T elsewhere (None: the font lacks it)."""
    key = (id(f), ch, c)
    if key in _GL: return _GL[key]
    if len(_GL) > 400: _GL.clear()
    ov = _overrides(f)
    rows = ov.get(ch) if ov else None
    fh = f["fontheight"]
    g = None
    if rows:
        gw = len(rows[0])
        g = displayio.Bitmap(gw, fh, 16)
        g.fill(T)
        for y in range(len(rows)):
            r = rows[y]
            for x in range(gw):
                if r[x] == "#": g[x, y] = c
    elif ch in f and isinstance(f[ch][1], int):
        fg = f[ch]
        gw = fg[0]
        if gw > 0:
            g = displayio.Bitmap(gw, fh, 16)
            g.fill(T)
            for x in range(gw):
                sh = gw - x
                for y in range(fh):
                    if (fg[y + 1] >> sh) & 1: g[x, y] = c
    _GL[key] = g
    return g

def _chars(s, f):
    """The characters of s as the font can draw them."""
    ov = _overrides(f) or {}
    out = []
    for ch in s:
        if ch in ov or ch in f:
            out.append(ch)
        elif ch in _FOLD:
            for c2 in _FOLD[ch]:
                if c2 in ov or c2 in f: out.append(c2)
        elif ch.upper() in f:
            out.append(ch.upper())
    return out

def text_w(s, f):
    w = 0
    for ch in _chars(s, f):
        g = glyph(f, ch, C_TEXT)
        if g: w += g.width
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

def draw_text(bmp, s, x, y, c, f, x_max=None):
    """Draws s with its left edge at x; letters that would pass x_max are left out. Returns the end x."""
    lim = bmp.width if x_max is None else min(x_max, bmp.width)
    for ch in _chars(s, f):
        g = glyph(f, ch, c)
        if g is None: continue
        if x + g.width > lim: break
        if x + g.width > 0: _blit(bmp, g, x, y)
        x += g.width
    return x

def rect(bmp, x0, y0, x1, y1, c):
    x0 = max(0, x0); y0 = max(0, y0); x1 = min(bmp.width, x1); y1 = min(bmp.height, y1)
    if x1 <= x0 or y1 <= y0: return
    if bitmaptools: bitmaptools.fill_region(bmp, x0, y0, x1, y1, c)
    else:
        for yy in range(y0, y1):
            for xx in range(x0, x1): bmp[xx, yy] = c

def wrap(s, f, width):
    """Word-wraps s to lines no wider than width."""
    lines, cur = [], ""
    for word in s.split(" "):
        if not word: continue
        trial = word if not cur else cur + " " + word
        if text_w(trial, f) <= width:
            cur = trial
            continue
        if cur: lines.append(cur)
        cur = word
        while text_w(cur, f) > width and len(cur) > 1:      # a word longer than the row
            cut = len(cur) - 1
            while cut > 1 and text_w(cur[:cut], f) > width: cut -= 1
            lines.append(cur[:cut])
            cur = cur[cut:]
    if cur: lines.append(cur)
    return lines

# Row heights: the lit part of the capitals plus a gap
def pitch(f):
    return 9 if f is font_small else 13

def body_font(mode=None):
    m = mode or cfg["mode"]
    fs = cfg.get("font", "auto")
    if fs == "small": return font_small
    if fs == "large": return font_large
    if m == "ticker" and DISP_H >= 64: return font_large
    return font_small

# -- TIME ----------------------------------------------------------------------
# The clock comes from the Date header of the T-skylt time server (local time with
# its UTC offset), as in the Time app; the feeds' own Date header is the fallback.
_MON = {"Jan": 1, "Feb": 2, "Mar": 3, "Apr": 4, "May": 5, "Jun": 6, "Jul": 7, "Aug": 8, "Sep": 9, "Oct": 10, "Nov": 11, "Dec": 12}
_TZ = {"GMT": 0, "UTC": 0, "UT": 0, "Z": 0, "EST": -300, "EDT": -240, "CST": -360, "CDT": -300,
       "PST": -480, "PDT": -420, "CET": 60, "CEST": 120, "BST": 60}
clock = {"utc": 0, "mono": 0.0, "off": cfg["tz"] * 60, "src": ""}

def _days(y, m, d):
    """Days from 1970-01-01 (proleptic Gregorian)."""
    if m <= 2: y -= 1
    era = y // 400
    yoe = y - era * 400
    doy = (153 * (m + (-3 if m > 2 else 9)) + 2) // 5 + d - 1
    doe = yoe * 365 + yoe // 4 - yoe // 100 + doy
    return era * 146097 + doe - 719468

def _tz_secs(z):
    z = z.strip()
    if not z: return 0
    if z in _TZ: return _TZ[z] * 60
    sign = -1 if z[0] == "-" else 1
    z = z[1:].replace(":", "") if z[0] in "+-" else z
    if len(z) >= 4 and z[:4].isdigit(): return sign * (int(z[:2]) * 3600 + int(z[2:4]) * 60)
    if len(z) == 2 and z.isdigit(): return sign * int(z) * 3600
    return 0

def parse_date(s):
    """(UTC seconds, offset seconds) of an RFC 822 date (RSS, HTTP) or an ISO 8601 one (Atom). (0, 0) if unreadable."""
    try:
        s = s.strip()
        if len(s) >= 19 and s[4] == "-" and s[10] in "T ":
            y, mo, d = int(s[0:4]), int(s[5:7]), int(s[8:10])
            hh, mm, ss = int(s[11:13]), int(s[14:16]), int(s[17:19])
            rest = s[19:]
            if rest[:1] == ".":
                i = 1
                while i < len(rest) and rest[i].isdigit(): i += 1
                rest = rest[i:]
            off = _tz_secs(rest)
        else:
            p = s.split()
            if p[0][-1:] == ",": p = p[1:]
            d, mo, y = int(p[0]), _MON[p[1][:3]], int(p[2])
            if y < 100: y += 2000
            t = p[3].split(":")
            hh, mm = int(t[0]), int(t[1])
            ss = int(t[2]) if len(t) > 2 else 0
            off = _tz_secs(p[4]) if len(p) > 4 else 0
        return _days(y, mo, d) * 86400 + hh * 3600 + mm * 60 + ss - off, off
    except Exception as e:
        return 0, 0

def sync_time():
    try:
        with pool.socket() as s:
            s.settimeout(5)
            s.connect(("data.t-skylt.se", 89))
            s.sendall(b"GET / HTTP/1.0\r\nHost: data.t-skylt.se\r\n\r\n")
            buf = bytearray(512)
            n = s.recv_into(buf)
            raw = bytes(buf[:n]).decode("utf-8")
        ds = raw.split("Date:", 1)[1].split("\r\n")[0]
        utc, off = parse_date(ds)
        if utc:
            clock["utc"], clock["mono"], clock["off"], clock["src"] = utc, time.monotonic(), off, "t-skylt"
            return True
    except Exception as e:
        print("Time server:", e)
    return False

def _time_from_header(resp):
    if clock["src"] == "t-skylt": return
    try:
        utc, off = parse_date(resp.headers.get("date", ""))
        if utc:
            clock["utc"], clock["mono"], clock["src"] = utc, time.monotonic(), "feed"
            clock["off"] = cfg["tz"] * 60
    except: pass

def now_utc():
    if not clock["utc"]: return 0
    return clock["utc"] + int(time.monotonic() - clock["mono"])

def clock_text():
    u = now_utc()
    if not u: return ""
    loc = u + clock["off"]
    h, m = (loc // 3600) % 24, (loc // 60) % 60
    return ("0" if h < 10 else "") + str(h) + ":" + ("0" if m < 10 else "") + str(m)

def age_text(ts, short=False):
    """How old a headline is: "26 min", "3 h", "2 d" (short: "26m", "3h", "2d")."""
    u = now_utc()
    if not cfg.get("age", 1) or not ts or not u: return ""
    a = (u - ts) // 60
    if a < 1: return "now"
    if short:
        if a < 60: return str(a) + "m"
        if a < 48 * 60: return str(a // 60) + "h"
        return str(a // 1440) + "d"
    if a < 60: return str(a) + " min"
    if a < 48 * 60: return str(a // 60) + " h"
    return str(a // 1440) + " d"

# -- FETCHING ------------------------------------------------------------------
# Feeds are read as they arrive, 1 KB at a time, and only the first headlines are kept,
# so a feed of 150 KB never has to fit in memory as a whole.
headlines = []        # [source id, title, UTC seconds], newest first
by_source = {}        # source id -> its items, kept when a later fetch fails
status = {}           # source id -> "ok 5" / error text, for the web page
fetch_queue = []
fetch = {"last": -1e9, "next_step": 0.0, "busy": False, "version": 0, "updated": ""}

def _unent(s):
    if "&" not in s: return s
    out, i = [], 0
    while True:
        j = s.find("&", i)
        if j < 0:
            out.append(s[i:]); break
        k = s.find(";", j)
        if k < 0 or k - j > 10:
            out.append(s[i:j + 1]); i = j + 1; continue
        out.append(s[i:j])
        e = s[j + 1:k]
        try:
            if e[:2] in ("#x", "#X"): out.append(chr(int(e[2:], 16)))
            elif e[:1] == "#": out.append(chr(int(e[1:])))
            elif e in _ENT: out.append(_ENT[e])
            else: out.append(s[j:k + 1])
        except: out.append(s[j:k + 1])
        i = k + 1
    return "".join(out)

def clean(s):
    s = _unent(s)
    if "&" in s: s = _unent(s)               # some feeds escape twice
    if "<" in s:                             # markup inside a title
        out, i = [], 0
        while True:
            j = s.find("<", i)
            if j < 0: out.append(s[i:]); break
            out.append(s[i:j])
            k = s.find(">", j)
            if k < 0: break
            i = k + 1
        s = "".join(out)
    s = "".join([_REPL.get(ch, ch) for ch in s])
    return " ".join(s.split())

def _tag(block, name):
    """Text of the first <name ...>...</name> in block (bytes), or None."""
    i = block.find(b"<" + name)
    while i >= 0:
        nx = block[i + 1 + len(name):i + 2 + len(name)]
        if nx in (b">", b" ", b"\t", b"\n", b"\r", b"/"): break
        i = block.find(b"<" + name, i + 1)
    if i < 0: return None
    k = block.find(b">", i)
    if k < 0 or block[k - 1:k] == b"/": return None
    e = block.find(b"</" + name + b">", k)
    if e < 0: return None
    v = block[k + 1:e].strip()
    if v[:9] == b"<![CDATA[":
        v = v[9:]
        if v[-3:] == b"]]>": v = v[:-3]
    try: return v.decode("utf-8")
    except: return None

def _item(block):
    t = _tag(block, b"title")
    if not t: return None
    title = clean(t)
    if not title: return None
    d = _tag(block, b"pubDate") or _tag(block, b"published") or _tag(block, b"dc:date") or _tag(block, b"updated")
    return [title, parse_date(d)[0] if d else 0]

_OPEN = (b"<item>", b"<item ", b"<entry>", b"<entry ")

def parse_feed(resp, n):
    items, buf, inside, close, got = [], b"", False, b"", None
    for chunk in resp.iter_content(chunk_size=1024):
        buf += chunk
        while True:
            if not inside:
                i, t = -1, None
                for o in _OPEN:
                    j = buf.find(o)
                    if j >= 0 and (i < 0 or j < i): i, t = j, o
                if i < 0:
                    buf = buf[-8:]
                    break
                close = b"</item>" if t[:5] == b"<item" else b"</entry>"
                buf, inside, got = buf[i:], True, None
            j = buf.find(close)
            if j < 0:
                if len(buf) > 6000:                 # a very long item: keep its title, skip the rest
                    if got is None: got = _item(buf) or False
                    buf = buf[-16:]
                break
            it = got if got else _item(buf[:j])
            buf, inside = buf[j + len(close):], False
            if it: items.append(it)
            if len(items) >= n: return items
    return items

def fetch_source(sid):
    s = _src(sid)
    if not s: return
    n = int(cfg.get("per_source", 5))
    url = s[5]
    if s[4] == "hn": url += "&hitsPerPage=" + str(n) + "&attributesToRetrieve=title,created_at_i"
    gc.collect()
    resp = None
    t0 = time.monotonic()
    try:
        resp = requests.get(url, headers={"User-Agent": "MatrixBOX-Newsreader/0.1", "Accept-Encoding": "identity"}, timeout=10)
        if resp.status_code != 200: raise ValueError("HTTP " + str(resp.status_code))
        _time_from_header(resp)
        if s[4] == "hn":
            items = [[clean(h.get("title", "")), int(h.get("created_at_i", 0))] for h in resp.json().get("hits", [])[:n]]
        else:
            items = parse_feed(resp, n)
        by_source[sid] = [[sid, it[0], it[1]] for it in items if it[0]]
        status[sid] = "ok " + str(len(items))
        print("News:", sid, len(items), "headlines in", int((time.monotonic() - t0) * 1000), "ms")
    except Exception as e:
        status[sid] = "error: " + str(e)
        print("News:", sid, "failed:", e)
    finally:
        try: resp.close()
        except: pass
    gc.collect()

def merge():
    global headlines
    on = enabled_sources()
    allh = []
    for sid in on:
        allh += by_source.get(sid, [])
    # newest first; headlines without a date after the dated ones
    allh.sort(key=lambda h: -h[2] if h[2] else 0)
    headlines = allh
    fetch["version"] += 1
    fetch["updated"] = clock_text()

def start_fetch():
    fetch_queue[:] = enabled_sources()
    fetch["last"] = fetch["next_step"] = time.monotonic()
    fetch["busy"] = bool(fetch_queue)

def quiet_moment():
    """True while the screen stands still anyway (a list row waiting, a feed headline held),
    so the seconds a download takes are not seen as a jerk."""
    m = cfg["mode"]
    if m == "list": return L["phase"] in ("hold", "end", "page")
    if m == "feed": return time.monotonic() < FD["hold"] - 1.0 or not FD["items"]
    return False

def fetch_step(now):
    """Fetches one source per call, at a still moment when there is one (the screen stands
    still while a source loads); the ticker never stands still, so it waits 4 s between sources."""
    if not fetch_queue:
        if now - fetch["last"] > int(cfg.get("interval", 10)) * 60: start_fetch()
        return False
    if now < fetch["next_step"]: return False
    if not quiet_moment() and now < fetch["next_step"] + 15 and cfg["mode"] != "ticker": return False
    sid = fetch_queue.pop(0)
    fetch_source(sid)
    if cfg["mode"] == "list" and L["phase"] == "hold": L["t"] = time.monotonic() - 1.0
    if cfg["mode"] == "feed" and FD["hold"]: FD["hold"] = time.monotonic() + 0.5
    fetch["next_step"] = time.monotonic() + (4.0 if cfg["mode"] == "ticker" else 0.5)
    if not fetch_queue:
        fetch["busy"] = False
        merge()
        if clock["src"] != "t-skylt": sync_time()
    return True

# -- CLOCK ROW -----------------------------------------------------------------
CLOCK_H = 9
clock_bmp = displayio.Bitmap(DISP_W, CLOCK_H, 16)
clock_tg = displayio.TileGrid(clock_bmp, pixel_shader=palette)
_clock_drawn = [None]

def top_h():
    return CLOCK_H if cfg.get("clock", 1) else 0

def draw_clock(force=False):
    key = (clock_text(), fetch["busy"])
    if key == _clock_drawn[0] and not force: return False
    _clock_drawn[0] = key
    clock_bmp.fill(C_BLACK)
    t = key[0] or "--:--"
    draw_text(clock_bmp, t, (DISP_W - text_w(t, font_small)) // 2, 0, C_WHITE, font_small)
    if key[1]: rect(clock_bmp, DISP_W - 2, 0, DISP_W, 2, C_TEXT)     # a dot while news is loading
    return True

# -- LIST MODE (like the departure list) ---------------------------------------
L = {"start": 0, "row": -1, "phase": "", "t": 0.0, "pos": 0, "rows": [], "full": None, "win": None, "win_tg": None,
     "version": -1}

def _row_parts(h, f, avail_w, tag_w):
    """(age text, text area x0, x1) of one row."""
    age = "" if DISP_W <= 64 else age_text(h[2], short=True)
    aw = text_w(age, f) if age else 0
    x0 = tag_w + 3 if tag_w else 0
    x1 = avail_w - (aw + 4 if aw else 0)
    return age, aw, x0, x1

def list_build(root):
    f = body_font("list")
    p = pitch(f)
    top = top_h()
    nrows = max(1, (DISP_H - top) // p)
    n = len(headlines)
    if L["start"] >= n: L["start"] = 0
    page = [headlines[(L["start"] + i) % n] for i in range(min(nrows, n))]
    # XS (64 wide): a coloured bar instead of the source's name, and no age, to leave room for the text
    compact = DISP_W <= 64
    tag_w = 2 if compact and page else 0
    for h in page:
        if not compact: tag_w = max(tag_w, text_w(_src(h[0])[0], f))
    base = displayio.Bitmap(DISP_W, DISP_H - top, 16)
    rows = []
    for r, h in enumerate(page):
        y = r * p + 1
        if compact: rect(base, 0, y, 2, y + p - 2, tag_color(h[0]))
        else: draw_text(base, _src(h[0])[0], 0, y, tag_color(h[0]), f)
        age, aw, x0, x1 = _row_parts(h, f, DISP_W, tag_w)
        if age: draw_text(base, age, DISP_W - aw, y, C_GREY, f)
        draw_text(base, h[1], x0, y, C_TEXT, f, x_max=x1)
        rows.append((h, y, x0, x1, text_w(h[1], f)))
    tg = displayio.TileGrid(base, pixel_shader=palette)
    tg.y = top
    root.append(tg)
    L["rows"], L["row"], L["phase"], L["t"], L["f"] = rows, -1, "next", time.monotonic(), f
    L["win"] = L["win_tg"] = L["full"] = None
    if not page:
        msg = "Loading news..." if fetch["busy"] or not by_source else "No headlines"
        draw_text(base, msg, 0, 1, C_TEXT, f)

def list_tick(now, root):
    """One row at a time: a headline too long for its row scrolls to its end, then back."""
    ph = L["phase"]
    if ph == "next":
        L["row"] += 1
        while L["row"] < len(L["rows"]):
            h, y, x0, x1, tw = L["rows"][L["row"]]
            if tw > x1 - x0: break
            L["row"] += 1
        if L["row"] >= len(L["rows"]):
            L["phase"], L["t"] = "page", now
            return False
        h, y, x0, x1, tw = L["rows"][L["row"]]
        f = L["f"]
        p = pitch(f)
        full = displayio.Bitmap(tw, p, 16)
        draw_text(full, h[1], 0, 0, C_TEXT, f)
        win = displayio.Bitmap(x1 - x0, p, 16)
        bitmaptools.blit(win, full, 0, 0, x1=0, y1=0, x2=x1 - x0, y2=p)
        wtg = displayio.TileGrid(win, pixel_shader=palette)
        wtg.x, wtg.y = x0, top_h() + y
        root.append(wtg)
        L["full"], L["win"], L["win_tg"], L["pos"] = full, win, wtg, 0
        L["phase"], L["t"] = "hold", now
        return True
    if ph == "hold":
        if now - L["t"] > 2.0: L["phase"] = "scroll"
        return False
    if ph == "scroll":
        full, win = L["full"], L["win"]
        L["pos"] += 1
        bitmaptools.blit(win, full, 0, 0, x1=L["pos"], y1=0, x2=L["pos"] + win.width, y2=win.height)
        if L["pos"] >= full.width - win.width:
            L["phase"], L["t"] = "end", now
        return True
    if ph == "end":
        if now - L["t"] > 1.5:
            drop(root, L["win_tg"])
            L["win"] = L["win_tg"] = L["full"] = None
            L["phase"] = "next"
            return True
        return False
    if ph == "page":
        # a page with nothing to scroll stays for 6 s, then the next headlines come
        if now - L["t"] > (6.0 if not any(r[4] > r[3] - r[2] for r in L["rows"]) else 2.0):
            n = len(headlines)
            per = max(1, (DISP_H - top_h()) // pitch(L["f"]))
            if n > per: L["start"] = (L["start"] + per) % n
            else: L["start"] = 0
            build_mode()
            return True
    return False

# -- TICKER MODE (sideways) ----------------------------------------------------
TK = {"lanes": [], "cursor": 0}

def _ticker_bitmap(h, f):
    tag = _src(h[0])[0]
    age = age_text(h[2])
    sep = "   "
    w = text_w(tag + " ", f) + text_w(h[1], f) + (text_w(sep + age, f) if age else 0)
    p = pitch(f)
    bmp = displayio.Bitmap(max(1, w), p, 16)
    x = draw_text(bmp, tag + " ", 0, 0, tag_color(h[0]), f)
    x = draw_text(bmp, h[1], x, 0, C_TEXT, f)
    if age: draw_text(bmp, sep + age, x, 0, C_GREY, f)
    return bmp

def _next_headline():
    if not headlines: return None
    h = headlines[TK["cursor"] % len(headlines)]
    TK["cursor"] = (TK["cursor"] + 1) % len(headlines)
    return h

def ticker_build(root):
    f = body_font("ticker")
    p = pitch(f)
    top = top_h()
    n = max(1, min(3, (DISP_H - top) // p))
    space = (DISP_H - top) // n
    TK["lanes"], TK["f"] = [], f
    for i in range(n):
        y = top + i * space + (space - p) // 2 + 1
        TK["lanes"].append({"tg": None, "y": y, "x": DISP_W + i * (DISP_W // 3), "w": 0})
    if not headlines:
        bmp = displayio.Bitmap(DISP_W, p, 16)
        draw_text(bmp, "Loading news..." if fetch["busy"] or not by_source else "No headlines", 0, 0, C_TEXT, f)
        tg = displayio.TileGrid(bmp, pixel_shader=palette)
        tg.y = top + 1
        root.append(tg)

def ticker_tick(now, root):
    if not headlines: return False
    for ln in TK["lanes"]:
        if ln["tg"] is None or ln["x"] + ln["w"] < 0:
            if ln["tg"] is not None:
                drop(root, ln["tg"])
                ln["tg"] = None
                ln["x"] = DISP_W + 24
            if ln["x"] <= DISP_W:
                h = _next_headline()
                bmp = _ticker_bitmap(h, TK["f"])
                tg = displayio.TileGrid(bmp, pixel_shader=palette)
                tg.y = ln["y"]
                root.append(tg)
                ln["tg"], ln["w"] = tg, bmp.width
        ln["x"] -= 1
        if ln["tg"] is not None: ln["tg"].x = ln["x"]
    return True

# -- FEED MODE (upwards) -------------------------------------------------------
FD = {"items": [], "cursor": 0, "hold": 0.0}

def _feed_bitmap(h, f):
    fs = font_small
    ps, p = pitch(fs), pitch(f)
    lines = wrap(h[1], f, DISP_W - 1)
    gap = 5
    hh = ps + len(lines) * p + gap
    bmp = displayio.Bitmap(DISP_W, hh, 16)
    x = draw_text(bmp, _src(h[0])[0], 0, 1, tag_color(h[0]), fs)
    age = age_text(h[2])
    if age: draw_text(bmp, age, DISP_W - text_w(age, fs), 1, C_GREY, fs)
    y = ps + 1
    for ln in lines:
        draw_text(bmp, ln, 0, y, C_TEXT, f)
        y += p
    for xx in range(0, DISP_W, 2):          # dotted line between headlines
        bmp[xx, hh - 2] = C_DIM
    return bmp

def feed_build(root):
    FD["items"], FD["f"], FD["hold"] = [], body_font("feed"), 0.0
    if not headlines:
        f = FD["f"]
        bmp = displayio.Bitmap(DISP_W, pitch(f), 16)
        draw_text(bmp, "Loading news..." if fetch["busy"] or not by_source else "No headlines", 0, 0, C_TEXT, f)
        tg = displayio.TileGrid(bmp, pixel_shader=palette)
        tg.y = top_h() + 1
        root.append(tg)
        return
    # the first headline starts at the top, the rest follow below it
    _feed_append(root, top_h())

def _feed_append(root, y):
    h = headlines[FD["cursor"] % len(headlines)]
    FD["cursor"] = (FD["cursor"] + 1) % len(headlines)
    bmp = _feed_bitmap(h, FD["f"])
    tg = displayio.TileGrid(bmp, pixel_shader=palette)
    tg.y = y
    root.append(tg)
    FD["items"].append(tg)

def feed_tick(now, root):
    items = FD["items"]
    if not items: return False
    top = top_h()
    while items[-1].y + items[-1].tile_height < DISP_H:
        _feed_append(root, items[-1].y + items[-1].tile_height)
    if now < FD["hold"]: return False
    for tg in items: tg.y -= 1
    if items[0].y + items[0].tile_height <= top:
        drop(root, items[0])
        items.pop(0)
    # a headline that has reached the top stays there for a moment
    if cfg.get("pause", 1) and len(items) > 0:
        for tg in items:
            if tg.y == top:
                FD["hold"] = now + 2.5
                break
    return True

# -- MODE SWITCHING ------------------------------------------------------------
# The screen: the mode's layers (root) with the clock row on top. One screen group for
# the whole run: a layer can only be in one group, so the clock row is taken out and put back.
screen = displayio.Group()
root = displayio.Group()

def drop(group, layer):
    """Takes layer out of group (by position: works with the simulator's Group too)."""
    for i in range(len(group)):
        if group[i] is layer:
            group.pop(i)
            return

def build_mode():
    global root
    while len(screen): screen.pop()
    root = None
    gc.collect()
    root = displayio.Group()
    m = cfg["mode"]
    if m == "list": list_build(root)
    elif m == "ticker": ticker_build(root)
    else: feed_build(root)
    screen.append(root)
    if cfg.get("clock", 1):
        draw_clock(force=True)
        screen.append(clock_tg)
    display.root_group = screen
    display.refresh()
    gc.collect()

# -- START-UP SCREEN (like the Departures start-up screen) --------------------
def startup(status_line=""):
    bmp = displayio.Bitmap(DISP_W, DISP_H, 16)
    f = font_small
    p = pitch(f)
    tags = " ".join([_src(s)[0] for s in enabled_sources()])
    ip = str(wifi.radio.ipv4_address) if wifi.radio.ipv4_address else ""
    lines = [("Newsreader", C_TEXT), (tags, C_GREY)]
    if DISP_H >= 64: lines += [("Settings:", C_GREY), ("IP: " + ip, C_GREY)]
    else: lines += [("IP: " + ip, C_GREY)]
    for i, (s, c) in enumerate(lines):
        if (i + 1) * p > DISP_H: break
        draw_text(bmp, s, 0, i * p + 1, c, f)
    if status_line and DISP_H >= 64:
        draw_text(bmp, status_line, 0, DISP_H - p + 1, C_TEXT, f)
    g = displayio.Group()
    g.append(displayio.TileGrid(bmp, pixel_shader=palette))
    display.root_group = g
    display.refresh()

# -- WEB -----------------------------------------------------------------------
def _hex(rgb):
    return "#%02x%02x%02x" % rgb

@ampule.route("/", method="GET")
def page(request):
    return (200, {}, header("Newsreader", app=True) + html_body + footer())

@ampule.route("/exit", method="GET")
def exit_app(request):
    load_settings.app_running = False
    return (302, {"Location": "/"}, "")

@ampule.route("/settings", method="GET")
def get_settings(request):
    return (200, {}, json.dumps(cfg))

@ampule.route("/sources", method="GET")
def get_sources(request):
    out = []
    for sid in SOURCE_ORDER:
        s = SOURCES[sid]
        out.append([sid, s[0], s[1], s[2], _hex(s[3]), 1 if sid in cfg["sources"] else 0, status.get(sid, "")])
    for i in range(len(cfg["custom"])):
        sid = "c" + str(i)
        s = _src(sid)
        out.append([sid, s[0], s[1], s[2], _hex(s[3]), 1, status.get(sid, ""), s[5]])
    return (200, {}, json.dumps(out))

@ampule.route("/headlines", method="GET")
def get_headlines(request):
    out = []
    for h in headlines[:40]:
        s = _src(h[0])
        if s: out.append([s[0], _hex(s[3]), h[1], age_text(h[2]), s[1]])
    return (200, {}, json.dumps({"items": out, "busy": fetch["busy"], "updated": fetch["updated"], "clock": clock_text(),
                              "fps": fetch.get("fps", 0), "mem": gc.mem_free()}))

def _int(v, lo, hi, dflt):
    try: return min(hi, max(lo, int(v)))
    except: return dflt

@ampule.route("/", method="POST")
def post(request):
    q = request.params
    rebuild = refetch = pal = False
    if "mode" in q and q["mode"] in MODES:
        cfg["mode"] = q["mode"]; rebuild = True
    if "font" in q and q["font"] in ("auto", "small", "large"):
        cfg["font"] = q["font"]; rebuild = True
    if "clock" in q:
        cfg["clock"] = 1 if q["clock"] == "1" else 0; rebuild = True
    if "age" in q:
        cfg["age"] = 1 if q["age"] == "1" else 0; rebuild = True
    if "pause" in q:
        cfg["pause"] = 1 if q["pause"] == "1" else 0
    if "color" in q and q["color"] in TEXT_COLORS:
        cfg["color"] = q["color"]; pal = True
    if "speed" in q: cfg["speed"] = _int(q["speed"], 1, 5, 3)
    if "brightness" in q:
        cfg["brightness"] = _int(q["brightness"], 1, 5, 3); pal = True
    if "interval" in q: cfg["interval"] = _int(q["interval"], 2, 120, 10)
    if "per_source" in q:
        cfg["per_source"] = _int(q["per_source"], 1, 15, 5); refetch = True
    if "tz" in q:
        cfg["tz"] = _int(q["tz"], -720, 840, 60)
        if clock["src"] != "t-skylt": clock["off"] = cfg["tz"] * 60
    if "on" in q and q["on"] in SOURCES:
        if q["on"] not in cfg["sources"]: cfg["sources"].append(q["on"])
        pal = refetch = True
    if "off" in q:
        if q["off"] in cfg["sources"]: cfg["sources"].remove(q["off"])
        by_source.pop(q["off"], None)
        merge(); pal = rebuild = True
    if "add_url" in q:
        url = ampule.url_decoder(q["add_url"]).strip()
        name = ampule.url_decoder(q.get("add_name", "")).strip()[:24] or "Feed"
        if url[:7] != "http://" and url[:8] != "https://":
            return (200, {}, "badurl")
        if len(cfg["custom"]) >= MAX_CUSTOM:
            return (200, {}, "full")
        cfg["custom"].append({"name": name, "url": url, "tag": name[:4].upper()})
        pal = refetch = True
    if "del_custom" in q:
        i = _int(q["del_custom"], 0, 99, -1)
        if 0 <= i < len(cfg["custom"]):
            cfg["custom"].pop(i)
            by_source.clear()          # the ids of the own feeds after it move up one
            merge()
            pal = refetch = rebuild = True
    if "refresh" in q: refetch = True
    if pal: setup_palette()
    if refetch: start_fetch()
    if rebuild or pal: build_mode()
    save_cfg()
    return (200, {}, "ok")

# -- MAIN LOOP -----------------------------------------------------------------
# Time per frame (one pixel of movement) for the speed settings 1 (slow) to 5 (fast)
FRAME_TIME = {1: 0.07, 2: 0.05, 3: 0.035, 4: 0.025, 5: 0.012}

setup_palette()
startup("Loading news...")
sync_time()
for sid in enabled_sources():
    startup("Loading " + _src(sid)[0] + "...")
    fetch_source(sid)
merge()
fetch["last"] = time.monotonic()
build_mode()
seen_version = fetch["version"]

frame = 0
fps_t0 = time.monotonic()
while load_settings.app_running:
    now = time.monotonic()
    frame += 1
    if frame % 100 == 0:            # frames per second, shown on the web page's /headlines
        fetch["fps"] = round(100 / max(0.001, now - fps_t0), 1)
        fps_t0 = now
    m = cfg["mode"]
    if m == "list": changed = list_tick(now, root)
    elif m == "ticker": changed = ticker_tick(now, root)
    else: changed = feed_tick(now, root)
    if cfg.get("clock", 1) and draw_clock(): changed = True
    if changed: display.refresh()
    # the web page every 4th frame and the button every 2nd, as in Departures' scroll view
    # (each look at the web page costs time and leaves garbage)
    if frame % 4 == 0: ampule.listen(socket)
    if frame % 2 == 0:
        b = check_if_button_pressed()
        if b == 1:
            cfg["mode"] = MODES[(MODES.index(cfg["mode"]) + 1) % len(MODES)]
            save_cfg()
            build_mode()
        elif b == 2:
            load_settings.app_running = False

    if fetch_step(time.monotonic()):
        # new headlines: the list takes them at its next page, the other modes as they go;
        # a screen still showing "Loading news..." is drawn again at once
        if fetch["version"] != seen_version:
            seen_version = fetch["version"]
            if m == "list" and L["phase"] in ("page", "next"): build_mode()
            elif m == "ticker" and TK["lanes"] and not TK["lanes"][0]["tg"] and headlines: build_mode()
            elif m == "feed" and not FD["items"]: build_mode()
        if cfg.get("clock", 1) and draw_clock(): display.refresh()

    rest = FRAME_TIME.get(cfg.get("speed", 3), 0.035) - (time.monotonic() - now)
    if rest > 0: time.sleep(rest)
