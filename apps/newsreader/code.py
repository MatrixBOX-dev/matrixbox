from __main__ import *
import sys, time, gc
import load_screen
from check_button import check_if_button_pressed
from load_screen import *
try: import bitmaptools
except: bitmaptools = None
try: from supervisor import ticks_ms         # a small int: no memory used per call
except: ticks_ms = lambda: int(time.monotonic() * 1000) & 0x1FFFFFFF

def ticks_diff(a, b):
    """a - b in ms, for ticks_ms values (they wrap after 2**29 ms)."""
    return ((a - b + 0x10000000) & 0x1FFFFFFF) - 0x10000000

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
# id: (tag on the board, name, group, kind, url)
# kind "rss" reads RSS and Atom feeds, "hn" the Hacker News search API (JSON).
SOURCES = {
    "svt": ("SVT", "SVT Nyheter", "Sweden", "rss", "https://www.svt.se/nyheter/rss.xml"),
    "ekot": ("SR", "Sveriges Radio Ekot", "Sweden", "rss", "https://api.sr.se/api/rss/program/83"),
    "dn": ("DN", "Dagens Nyheter", "Sweden", "rss", "https://www.dn.se/rss/"),
    "svd": ("SVD", "Svenska Dagbladet", "Sweden", "rss", "https://www.svd.se/feed/articles.rss"),
    "ab": ("AB", "Aftonbladet", "Sweden", "rss", "https://rss.aftonbladet.se/rss2/small/pages/sections/senastenytt/"),
    "exp": ("EXP", "Expressen", "Sweden", "rss", "https://www.expressen.se/rss/nyheter"),
    "bbc": ("BBC", "BBC News World", "World", "rss", "https://feeds.bbci.co.uk/news/world/rss.xml"),
    "aj": ("AJ", "Al Jazeera", "World", "rss", "https://www.aljazeera.com/xml/rss/all.xml"),
    "gu": ("GU", "The Guardian World", "World", "rss", "https://www.theguardian.com/world/rss"),
    "nyt": ("NYT", "New York Times World", "World", "rss", "https://rss.nytimes.com/services/xml/rss/nyt/World.xml"),
    "npr": ("NPR", "NPR News", "World", "rss", "https://feeds.npr.org/1001/rss.xml"),
    "sky": ("SKY", "Sky News World", "World", "rss", "https://feeds.skynews.com/feeds/rss/world.xml"),
    "wsj": ("WSJ", "Wall Street Journal World", "World", "rss", "https://feeds.a.dj.com/rss/RSSWorldNews.xml"),
    "ts": ("TS", "Tagesschau", "World", "rss", "https://www.tagesschau.de/xml/rss2/"),
    "euro": ("EURO", "Euronews", "Europe", "rss", "https://www.euronews.com/rss"),
    "f24": ("F24", "France 24", "Europe", "rss", "https://www.france24.com/en/rss"),
    "dw": ("DW", "Deutsche Welle", "Europe", "rss", "https://rss.dw.com/rdf/rss-en-all"),
    "pol": ("POL", "Politico Europe", "Europe", "rss", "https://www.politico.eu/feed/"),
    "gue": ("GU", "The Guardian Europe", "Europe", "rss", "https://www.theguardian.com/world/europe-news/rss"),
    "lm": ("LM", "Le Monde (FR)", "Europe", "rss", "https://www.lemonde.fr/rss/une.xml"),
    "spi": ("SPI", "Der Spiegel (DE)", "Europe", "rss", "https://www.spiegel.de/schlagzeilen/index.rss"),
    "pais": ("PAIS", "El País (ES)", "Europe", "rss", "https://feeds.elpais.com/mrss-s/pages/ep/site/elpais.com/portada"),
    "cds": ("CDS", "Corriere della Sera (IT)", "Europe", "rss", "https://xml2.corriereobjects.it/rss/homepage.xml"),
    "nos": ("NOS", "NOS Nieuws (NL)", "Europe", "rss", "https://feeds.nos.nl/nosnieuwsalgemeen"),
    "nrk": ("NRK", "NRK (NO)", "Europe", "rss", "https://www.nrk.no/toppsaker.rss"),
    "dr": ("DR", "DR Nyheder (DK)", "Europe", "rss", "https://www.dr.dk/nyheder/service/feeds/senestenyt"),
    "yle": ("YLE", "Yle Uutiset (FI)", "Europe", "rss", "https://yle.fi/rss/uutiset/paauutiset"),
    "hn": ("HN", "Hacker News", "Tech", "hn", "https://hn.algolia.com/api/v1/search?tags=front_page"),
}
SOURCE_ORDER = ("svt", "ekot", "dn", "svd", "ab", "exp",
                "euro", "f24", "dw", "pol", "gue", "lm", "spi", "pais", "cds", "nos", "nrk", "dr", "yle",
                "bbc", "aj", "gu", "nyt", "npr", "sky", "wsj", "ts", "hn")
MAX_CUSTOM = 3

# -- SETTINGS ------------------------------------------------------------------
try:
    with open(CFG_FILE) as f:
        cfg = json.loads(f.read())
except:
    cfg = {}
cfg.setdefault("sources", ["svt", "ekot", "svd", "ab", "bbc"])
cfg.setdefault("custom", [])          # [{"name": ..., "url": ...}]
cfg.setdefault("mode", "feed")
if "font" in cfg:                     # v0.2 had one font for everything
    cfg.setdefault("hl_font", cfg["font"]); cfg.setdefault("body_font", cfg.pop("font"))
cfg.setdefault("hl_font", "small")    # headlines (and source, age): small or mini
cfg.setdefault("body_font", "small")  # the text under headlines
cfg.setdefault("clock", 1)
cfg.setdefault("age", 1)
if "color" in cfg:                    # v0.1 had one text colour: it was the headlines' colour
    cfg.setdefault("hl_color", cfg.pop("color"))
cfg.setdefault("hl_color", "white")   # headlines
cfg.setdefault("src_color", "yellow") # source names (SVT, BBC ...)
cfg.setdefault("txt_color", "grey")   # clock and how old a headline is
cfg.setdefault("body_color", "orange")  # the text under a headline
cfg.setdefault("summary", 0)          # paragraphs of text shown under each headline: 0, 1 or 2
cfg.setdefault("speed", 5)
cfg.setdefault("brightness", 1)
if "pause" in cfg:                    # v0.2: a feed stop on/off
    cfg.setdefault("stop", 3 if cfg.pop("pause") else 0)
cfg.setdefault("stop", 3)             # seconds a headline stands still (feed at the top, list before it scrolls)
cfg.setdefault("wx", 0)               # weather in the top bar
cfg.setdefault("wx_place", None)      # {"name": ..., "lat": ..., "lon": ...}
cfg.setdefault("per_source", 5)
cfg.setdefault("interval", 10)        # minutes between updates
cfg.setdefault("tz", 60)              # minutes east of UTC, used only if the time server is out
if cfg["mode"] not in MODES: cfg["mode"] = "list"
for _k in ("hl_font", "body_font"):
    if cfg[_k] not in ("small", "mini"): cfg[_k] = "small"

def save_cfg():
    try:
        with open(CFG_FILE, "w") as f:
            f.write(json.dumps(cfg))
    except Exception as e:
        print("Could not save settings:", e)

with open("newsreader.html") as f: html_body = f.read()

def _src(sid):
    """(tag, name, group, kind, url) of a source, own feeds included (ids c0, c1 ...)."""
    if sid in SOURCES: return SOURCES[sid]
    if sid[:1] == "c":
        try:
            i = int(sid[1:])
            c = cfg["custom"][i]
            tag = c.get("tag") or c["name"][:4].upper()
            return (tag, c["name"], "Own", "rss", c["url"])
        except: pass
    return None

def enabled_sources():
    out = [s for s in SOURCE_ORDER if s in cfg["sources"]]
    for i in range(len(cfg["custom"])):
        out.append("c" + str(i))
    return out

# -- PALETTE -------------------------------------------------------------------
# Colours to choose on the web page: headlines, the text under them, source names,
# other text (clock, age).
# The age is drawn in a dimmer shade of the text colour. Brightness 1-5 scales them all.
C_BLACK, C_HL, C_SRC, C_TXT, C_AGE, C_DIM, C_BODY = 0, 1, 2, 3, 4, 5, 6
T = 15                # "no pixel" in the letter bitmaps (never shown)
COLORS = {"orange": (250, 100, 0), "amber": (220, 140, 0), "yellow": (230, 190, 0), "green": (40, 220, 60),
          "cyan": (0, 200, 220), "blue": (50, 110, 255), "red": (255, 30, 20), "pink": (255, 70, 160),
          "white": (170, 170, 170), "grey": (80, 80, 80)}
COLOR_KEYS = ("hl_color", "src_color", "txt_color", "body_color")

def _scale(rgb, k=1.0):
    b = min(5, max(1, int(cfg.get("brightness", 3)))) / 5 * k
    # a lit channel never drops below the panel's lowest step, or a dim colour would go dark
    return tuple((max(16, int(v * b)) if v else 0) for v in rgb)

def _rgb(key, dflt):
    return COLORS.get(cfg.get(key), COLORS[dflt])

def setup_palette():
    palette[C_BLACK] = (0, 0, 0)
    palette[C_HL] = _scale(_rgb("hl_color", "white"))
    palette[C_SRC] = _scale(_rgb("src_color", "yellow"))
    palette[C_TXT] = _scale(_rgb("txt_color", "grey"))
    palette[C_AGE] = _scale(_rgb("txt_color", "grey"), 0.5)
    palette[C_BODY] = _scale(_rgb("body_color", "orange"))
    palette[C_DIM] = _scale((22, 22, 22))
    palette[T] = (0, 0, 0)

# -- TEXT ----------------------------------------------------------------------
# Two fonts: Small (the Departures font, capitals 7 px) and Mini (5 px, lower case only).
# The Small font has no ( ) ; " $ and its comma is empty, the Mini font has no " $.
# These stand in for them.
_OVR_S = {
    ",": ["...", "...", "...", "...", "...", "..#", "..#", ".#."],
    ";": ["...", "...", "...", "..#", "...", "..#", "..#", ".#."],
    "(": ["...#", "..#.", ".#..", ".#..", ".#..", "..#.", "...#", "...."],
    ")": [".#..", "..#.", "...#", "...#", "...#", "..#.", ".#..", "...."],
    '"': [".#.#", ".#.#", "....", "....", "....", "....", "....", "...."],
    "$": ["..#..", ".####", "#.#..", ".###.", "..#.#", "####.", "..#..", "....."],
}
_OVR_M = {
    '"': ["#.#.", "#.#.", "....", "....", "....", "...."],
    "$": [".##.", "##..", ".#..", "..##", "##..", "...."],
}
# Letters the fonts lack, written with ones they have
_FOLD = {"ñ": "n", "Ñ": "N", "ç": "c", "Ç": "C", "à": "a", "À": "A", "ã": "a", "Ã": "A", "ì": "i", "î": "i",
         "ï": "i", "ò": "o", "õ": "o", "ù": "u", "û": "u", "ê": "e", "È": "E", "Ê": "E", "ş": "s", "Ş": "S",
         "ğ": "g", "ı": "i", "İ": "I", "ț": "t", "ș": "s", "ā": "a", "ē": "e", "ī": "i", "ō": "o", "ū": "u",
         "[": "(", "]": ")", "{": "(", "}": ")", "<": "(", "=": "-", "@": "a", "|": "/", "~": "-", "\\": "/",
         "ÿ": "y", "œ": "oe", "Œ": "OE", "Î": "I", "Ù": "U", "Û": "U", "Ì": "I", "Ò": "O",
         "½": " 1/2", "¼": " 1/4", "¾": " 3/4", "×": "x", "€": "EUR", "£": "GBP", "¤": "", "°": "", "ʼ": "'", "´": "'", "`": "'", '"': "'"}
# Typographic characters in headlines, mapped before anything is drawn
_REPL = {"’": "'", "‘": "'", "“": '"', "”": '"', "„": '"', "«": '"', "»": '"',
         "–": "-", "—": "-", "…": "...", " ": " ", "′": "'", "″": '"', "​": "",
         "‐": "-", "‑": "-", "•": "-", "·": "-", "✓": "-", "✔": "-", "►": "-", "▶": "-", "\t": " ", "\n": " ", "\r": " "}
_ENT = {"amp": "&", "lt": "<", "gt": ">", "quot": '"', "apos": "'", "nbsp": " ", "ndash": "-", "mdash": "-",
        "hellip": "...", "rsquo": "'", "lsquo": "'", "ldquo": '"', "rdquo": '"', "laquo": '"', "raquo": '"'}

def _overrides(f):
    if f is font_small: return _OVR_S
    if f is font_mini: return _OVR_M
    return None

_GL = {}
GSTAT = [0, 0]        # letter bitmaps made, ms spent making them

def glyph(f, ch, c):
    """The letter as a small bitmap: colour c where it is lit, T elsewhere (None: the font lacks it)."""
    key = (id(f), ch, c)
    if key in _GL: return _GL[key]
    _t0 = ticks_ms()
    if len(_GL) > 1500: _GL.clear()          # 3 colours x 2 fonts of letters fit well within this
    ov = _overrides(f)
    rows = ov.get(ch) if ov else None
    fh = f_height(f)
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
                for y in range(min(fh, len(fg) - 1)):
                    if (fg[y + 1] >> sh) & 1: g[x, y] = c
    _GL[key] = g
    GSTAT[0] += 1; GSTAT[1] += ticks_diff(ticks_ms(), _t0)
    return g

def f_height(f):
    """Rows of a letter bitmap: the Mini font's comma reaches one row below its height."""
    return 6 if f is font_mini else f["fontheight"]

_CM = {}              # (font, character) -> the letters it is drawn with

def _map_ch(ch, f, ov):
    if ch in ov or ch in f: return ch
    if ch in _FOLD:
        out = ""
        for c2 in _FOLD[ch]:
            if c2 in ov or c2 in f: out += c2
            elif c2.lower() in f: out += c2.lower()
        return out
    if ch.lower() in f: return ch.lower()
    if ch.upper() in f: return ch.upper()
    return ""

def _chars(s, f):
    """The characters of s as the font can draw them, one by one (a generator, so a long
    headline can be worked through a few letters at a time)."""
    ov = _overrides(f) or {}
    fid = id(f)
    for ch in s:
        m = _CM.get((fid, ch))
        if m is None:
            m = _map_ch(ch, f, ov)
            _CM[(fid, ch)] = m
        if len(m) == 1: yield m
        else:
            for c2 in m: yield c2

def ch_w(f, ch, ov):
    """Width of a letter, read from the font (no letter bitmap needs to be made)."""
    r = ov.get(ch)
    if r: return len(r[0])
    fg = f.get(ch)
    if fg and isinstance(fg[1], int): return fg[0]
    return 0

def text_w(s, f):
    ov = _overrides(f) or {}
    w = 0
    for ch in _chars(s, f): w += ch_w(f, ch, ov)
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

def wrap_steps(s, f, width, lines):
    """Word-wraps s into lines (no wider than width), a few words per step (a generator).
    Each word is measured once; a line's width is the sum of its words and spaces."""
    sp = text_w(" ", f)
    cur, cw, n = "", 0, 0
    for word in s.split(" "):
        if not word: continue
        ww = text_w(word, f)
        n += 1
        yield
        if cur and cw + sp + ww <= width:
            cur, cw = cur + " " + word, cw + sp + ww
            continue
        if cur: lines.append(cur)
        cur, cw = word, ww
        while cw > width and len(cur) > 1:        # a word longer than the row
            cut = len(cur) - 1
            while cut > 1 and text_w(cur[:cut], f) > width: cut -= 1
            lines.append(cur[:cut])
            cur = cur[cut:]
            cw = text_w(cur, f)
            yield
    if cur: lines.append(cur)

def wrap(s, f, width):
    lines = []
    for _ in wrap_steps(s, f, width, lines): pass
    return lines

# Row heights: the letters plus a gap
def pitch(f):
    return 7 if f is font_mini else 9

def hl_font():
    return font_mini if cfg.get("hl_font") == "mini" else font_small

def bd_font():
    return font_mini if cfg.get("body_font") == "mini" else font_small

def base(f):
    """Rows from the top of a letter to its baseline."""
    return 5 if f is font_mini else 7

def line_fonts(with_body):
    """(row height, {font: y offset}) of a line with the headline font and maybe the body font,
    their letters on one baseline."""
    fs = [hl_font()]
    if with_body and bd_font() is not fs[0]: fs.append(bd_font())
    b = max([base(f) for f in fs])
    return max([pitch(f) for f in fs]), {id(f): b - base(f) for f in fs}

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

PARA_MAX = 320        # letters kept of each paragraph of a news text

def paragraphs(raw, title):
    """The first two paragraphs of a news text (RSS description or Atom summary, often HTML)."""
    if not raw: return ()
    s = _unent(raw)
    if "&" in s: s = _unent(s)
    for br in ("</p>", "</P>", "<br>", "<br/>", "<br />", "<BR>"):
        if br in s: s = s.replace(br, "\n")
    out = []
    for para in clean_lines(s):
        if para == title or len(para) < 3: continue
        if len(para) > PARA_MAX:
            cut = para.rfind(" ", 0, PARA_MAX - 3)
            para = para[:cut if cut > 40 else PARA_MAX - 3] + "..."
        out.append(para)
        if len(out) == 2: break
    return tuple(out)

def clean_lines(s):
    return [clean(x) for x in s.split("\n") if x.strip()]

def _item(block):
    t = _tag(block, b"title")
    if not t: return None
    title = clean(t)
    if not title: return None
    d = _tag(block, b"pubDate") or _tag(block, b"published") or _tag(block, b"dc:date") or _tag(block, b"updated")
    body = paragraphs(_tag(block, b"description") or _tag(block, b"summary"), title)
    return [title, parse_date(d)[0] if d else 0, body]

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
    if sid == "_wx": return fetch_weather()
    s = _src(sid)
    if not s: return
    n = int(cfg.get("per_source", 5))
    url = s[4]
    if s[3] == "hn": url += "&hitsPerPage=" + str(n) + "&attributesToRetrieve=title,created_at_i"
    gc.collect()
    resp = None
    t0 = time.monotonic()
    try:
        resp = requests.get(url, headers={"User-Agent": "MatrixBOX-Newsreader/0.1", "Accept-Encoding": "identity"}, timeout=10)
        if resp.status_code != 200: raise ValueError("HTTP " + str(resp.status_code))
        _time_from_header(resp)
        if s[3] == "hn":
            items = [[clean(h.get("title", "")), int(h.get("created_at_i", 0)), ()] for h in resp.json().get("hits", [])[:n]]
        else:
            items = parse_feed(resp, n)
        by_source[sid] = [[sid, it[0], it[1], it[2]] for it in items if it[0]]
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
    fetch_queue[:] = enabled_sources() + (["_wx"] if wx_on() else [])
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

# -- TOP BAR -------------------------------------------------------------------
# One row in the Mini font (7 px): the weather on the left, the clock on the right.
BAR_H = 7
BAR = {"bmp": None, "tg": None, "drawn": None}
WX = {"temp": None, "code": None, "at": 0}

def wx_on():
    return bool(cfg.get("wx") and cfg.get("wx_place"))

def bar_on():
    return bool(cfg.get("clock", 1) or wx_on())

def top_h():
    return BAR_H if bar_on() else 0

def bar_layer():
    if BAR["bmp"] is None:
        BAR["bmp"] = displayio.Bitmap(DISP_W, BAR_H, 16)
        BAR["tg"] = displayio.TileGrid(BAR["bmp"], pixel_shader=palette)
    BAR["drawn"] = None
    return BAR["tg"]

# Open-Meteo weather codes, in words
_WX_WORDS = ((0, "clear"), (1, "mostly clear"), (2, "partly cloudy"), (3, "cloudy"), (45, "fog"), (48, "fog"),
             (51, "drizzle"), (56, "freezing drizzle"), (61, "rain"), (66, "freezing rain"), (71, "snow"),
             (77, "snow grains"), (80, "showers"), (85, "snow showers"), (95, "thunder"))

def wx_word(code):
    w = ""
    for c, word in _WX_WORDS:
        if code is not None and code >= c: w = word
    return w

def wx_texts():
    """The weather from longest to shortest, the first that fits is shown."""
    if not wx_on() or WX["temp"] is None: return ()
    t = str(int(WX["temp"] + (0.5 if WX["temp"] >= 0 else -0.5))) + "°"
    name = cfg["wx_place"].get("name", "")
    word = wx_word(WX["code"])
    return (name + " " + t + " " + word, name + " " + t, t + " " + word, t)

def draw_bar(force=False):
    bmp = BAR["bmp"]
    if bmp is None: return False
    key = (clock_text() if cfg.get("clock", 1) else None, fetch["busy"], WX["at"])
    if key == BAR["drawn"] and not force: return False
    BAR["drawn"] = key
    f = font_mini
    bmp.fill(C_BLACK)
    right = DISP_W
    if key[0] is not None:
        t = key[0] or "--:--"
        right = DISP_W - text_w(t, f)
        draw_text(bmp, t, right, 0, C_TXT, f)
    if key[1]: rect(bmp, right - 4, 2, right - 2, 4, C_HL)     # a dot while news is loading
    for w in wx_texts():
        if text_w(w, f) <= right - 6:
            draw_text(bmp, w, 0, 0, C_TXT, f)
            break
    return True

def fetch_weather():
    pl = cfg.get("wx_place")
    if not pl: return
    resp = None
    try:
        url = ("https://api.open-meteo.com/v1/forecast?latitude=" + str(pl["lat"]) + "&longitude=" + str(pl["lon"]) +
               "&current=temperature_2m,weather_code")
        resp = requests.get(url, headers={"User-Agent": "MatrixBOX-Newsreader/0.2"}, timeout=10)
        if resp.status_code != 200: raise ValueError("HTTP " + str(resp.status_code))
        cur = resp.json()["current"]
        WX["temp"], WX["code"] = float(cur["temperature_2m"]), int(cur["weather_code"])
        WX["at"] = time.monotonic()
        status["_wx"] = "ok"
    except Exception as e:
        status["_wx"] = "error: " + str(e)
        print("Weather:", e)
    finally:
        try: resp.close()
        except: pass
    gc.collect()

# -- DRAWING BETWEEN FRAMES ----------------------------------------------------
# Drawing a whole headline takes longer than one frame, so the next headline of each
# ticker row and of the feed is drawn ahead, a few letters at a time, in the spare
# milliseconds between frames. A job is a generator; its result goes in job["bmp"].
JOBS = []

def run_jobs(budget_ms):
    """Works on the jobs while at least 3 ms of budget_ms are left (a step takes 1-3 ms)."""
    t0 = ticks_ms()
    while JOBS and budget_ms - ticks_diff(ticks_ms(), t0) >= 3:
        j = JOBS[0]
        t1 = ticks_ms()
        j["n"] += 1
        try: next(j["gen"])
        except StopIteration:
            j["done"] = True
            JOBS.pop(0)
            PERF["jobs"].append([j["n"], ticks_diff(ticks_ms(), j["t0"])])
            if len(PERF["jobs"]) > 8: PERF["jobs"].pop(0)
        d = ticks_diff(ticks_ms(), t1)
        if d > 12:
            PERF["steps"].append([j.get("st"), d])
            if len(PERF["steps"]) > 12: PERF["steps"].pop(0)
    return bool(JOBS)

def finish(job):
    """The job's bitmap, finishing it now if the spare time did not suffice."""
    if not job["done"]:
        t0 = ticks_ms()
        for _ in job["gen"]: pass
        PERF["finish"].append([job.get("st"), ticks_diff(ticks_ms(), t0)])
        if len(PERF["finish"]) > 8: PERF["finish"].pop(0)
        job["done"] = True
        if job in JOBS: JOBS.remove(job)
    return job["bmp"]

def new_job(gen_fn, *args):
    job = {"bmp": None, "done": False, "t0": ticks_ms(), "n": 0}
    job["gen"] = gen_fn(job, *args)
    JOBS.append(job)
    return job

def _draw_steps(bmp, s, x, y, c, f, every=2):
    """draw_text, a few letters per step (a generator). Leaves the end x in bmp's job via the caller."""
    n = 0
    for ch in _chars(s, f):
        g = glyph(f, ch, c)
        if g is None: continue
        if x + g.width > bmp.width: break
        _blit(bmp, g, x, y)
        x += g.width
        n += 1
        if n % every == 0: yield x
    yield x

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

_LIST_SEP = "   "

def stop_s():
    return max(0, int(cfg.get("stop", 3)))

def list_build(root):
    hf, bf = hl_font(), bd_font()
    p, off = line_fonts(int(cfg.get("summary", 0)) > 0)
    oh = off[id(hf)]
    top = top_h()
    nrows = max(1, (DISP_H - top) // p)
    n = len(headlines)
    if L["start"] >= n: L["start"] = 0
    page = [headlines[(L["start"] + i) % n] for i in range(min(nrows, n))]
    # XS (64 wide) with the Small font: a bar instead of the source's name, and no age, to leave room
    compact = DISP_W <= 64 and hf is font_small
    tag_w = 2 if compact and page else 0
    for h in page:
        if not compact: tag_w = max(tag_w, text_w(_src(h[0])[0], hf))
    base_bmp = displayio.Bitmap(DISP_W, DISP_H - top, 16)
    rows = []
    for r, h in enumerate(page):
        y = r * p + 1
        if compact: rect(base_bmp, 0, y + oh, 2, y + oh + pitch(hf) - 2, C_SRC)
        else: draw_text(base_bmp, _src(h[0])[0], 0, y + oh, C_SRC, hf)
        age, aw, x0, x1 = _row_parts(h, hf, DISP_W, tag_w)
        if age: draw_text(base_bmp, age, DISP_W - aw, y + oh, C_AGE, hf)
        draw_text(base_bmp, h[1], x0, y + oh, C_HL, hf, x_max=x1)
        tw = text_w(h[1], hf)
        b = body_of(h)
        if b: tw += text_w(_LIST_SEP + " ".join(b), bf)
        rows.append((h, y, x0, x1, tw))
    tg = displayio.TileGrid(base_bmp, pixel_shader=palette)
    tg.y = top
    root.append(tg)
    L["rows"], L["row"], L["phase"], L["t"], L["f"], L["p"], L["off"] = rows, -1, "next", time.monotonic(), hf, p, off
    L["win"] = L["win_tg"] = L["full"] = None
    if not page:
        msg = "Loading news..." if fetch["busy"] or not by_source else "No headlines"
        draw_text(base_bmp, msg, 0, 1, C_HL, hf)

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
        hf, bf, p, off = L["f"], bd_font(), L["p"], L["off"]
        full = displayio.Bitmap(tw, p, 16)
        x = draw_text(full, h[1], 0, off[id(hf)], C_HL, hf)
        b = body_of(h)
        if b: draw_text(full, _LIST_SEP + " ".join(b), x, off.get(id(bf), 0), C_BODY, bf)
        win = displayio.Bitmap(x1 - x0, p, 16)
        bitmaptools.blit(win, full, 0, 0, x1=0, y1=0, x2=x1 - x0, y2=p)
        wtg = displayio.TileGrid(win, pixel_shader=palette)
        wtg.x, wtg.y = x0, top_h() + y
        root.append(wtg)
        L["full"], L["win"], L["win_tg"], L["pos"] = full, win, wtg, 0
        L["phase"], L["t"] = "hold", now
        return True
    if ph == "hold":
        if now - L["t"] > stop_s(): L["phase"] = "scroll"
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
        # a page with nothing to scroll stays a little longer, then the next headlines come
        if now - L["t"] > (stop_s() + 3 if not any(r[4] > r[3] - r[2] for r in L["rows"]) else 2.0):
            n = len(headlines)
            per = max(1, (DISP_H - top_h()) // L["p"])
            if n > per: L["start"] = (L["start"] + per) % n
            else: L["start"] = 0
            build_mode()
            return True
    return False

# -- TICKER MODE (sideways) ----------------------------------------------------
TK = {"lanes": [], "cursor": 0}
TK_GAP = 24           # pixels between two headlines in a row

def body_of(h):
    """The paragraphs to show under a headline: none unless chosen on the web page."""
    n = int(cfg.get("summary", 0))
    if not n or len(h) < 4: return ()
    return h[3][:n]

def _measure_steps(s, f, acc):
    """Adds the width of s to acc[0], a few letters per step (a generator)."""
    ov = _overrides(f) or {}
    n = 0
    for ch in _chars(s, f):
        acc[0] += ch_w(f, ch, ov)
        n += 1
        if n % 8 == 0: yield

def _ticker_job(job, h, f):
    # one line: source, headline, age (headline font), then the text under the headline if chosen
    hf, bf = hl_font(), bd_font()
    parts = [(_src(h[0])[0] + " ", C_SRC, hf), (h[1], C_HL, hf)]
    age = age_text(h[2])
    if age: parts.append(("   " + age, C_AGE, hf))
    b = body_of(h)
    if b: parts.append(("   " + " ".join(b), C_BODY, bf))
    p, off = TK["p"], TK["off"]
    yield
    acc = [0]
    for s, c, pf in parts:
        for _ in _measure_steps(s, pf, acc): yield
    bmp = displayio.Bitmap(max(1, acc[0]), p, 16)
    yield
    x = 0
    for s, c, pf in parts:
        for x in _draw_steps(bmp, s, x, off.get(id(pf), 0), c, pf): yield
    job["bmp"] = bmp

def _next_headline():
    if not headlines: return None
    h = headlines[TK["cursor"] % len(headlines)]
    TK["cursor"] = (TK["cursor"] + 1) % len(headlines)
    return h

def ticker_build(root):
    f = hl_font()
    p, off = line_fonts(int(cfg.get("summary", 0)) > 0)
    TK["p"], TK["off"] = p, off
    top = top_h()
    n = max(1, min(3, (DISP_H - top) // p))
    space = (DISP_H - top) // n
    TK["lanes"], TK["f"], TK["empty"] = [], f, not headlines
    for i in range(n):
        y = top + i * space + (space - p) // 2 + 1
        # items: [tile grid, x, width] of the headlines now in the row; the rows start staggered
        ln = {"items": [], "y": y, "start": DISP_W + i * (DISP_W // 3), "job": None}
        if headlines: ln["job"] = new_job(_ticker_job, _next_headline(), f)
        TK["lanes"].append(ln)
    if not headlines:
        bmp = displayio.Bitmap(DISP_W, p, 16)
        draw_text(bmp, "Loading news..." if fetch["busy"] or not by_source else "No headlines", 0, 0, C_HL, f)
        tg = displayio.TileGrid(bmp, pixel_shader=palette)
        tg.y = top + 1
        root.append(tg)

def ticker_tick(now, root):
    """Every row moves one pixel left; the next headline follows TK_GAP pixels after the last."""
    if not headlines: return False
    for ln in TK["lanes"]:
        items = ln["items"]
        for it in items:
            it[1] -= 1
            it[0].x = it[1]
        if items and items[0][1] + items[0][2] <= 0:
            drop(root, items[0][0])
            items.pop(0)
        if items: nx = items[-1][1] + items[-1][2] + TK_GAP
        else:
            if ln["start"] > DISP_W: ln["start"] -= 1
            nx = ln["start"]
        if nx <= DISP_W:
            if ln["job"] is None: ln["job"] = new_job(_ticker_job, _next_headline(), TK["f"])
            bmp = finish(ln["job"])
            tg = displayio.TileGrid(bmp, pixel_shader=palette)
            tg.x, tg.y = nx, ln["y"]
            root.append(tg)
            items.append([tg, nx, bmp.width])
            # the row's next headline is drawn while this one goes by
            ln["job"] = new_job(_ticker_job, _next_headline(), TK["f"])
    return True

# -- FEED MODE (upwards) -------------------------------------------------------
FD = {"items": [], "cursor": 0, "hold": 0.0}

def _feed_job(job, h, f):
    bf = bd_font()
    p, pb = pitch(f), pitch(bf)
    lines = []
    job["st"] = "wrap"
    for _ in wrap_steps(h[1], f, DISP_W - 1, lines): yield
    job["st"] = "bwrap"
    # the text under the headline: each paragraph wrapped, a small gap before each
    blines = []
    for para in body_of(h):
        bl = []
        for _ in wrap_steps(para, bf, DISP_W - 1, bl): yield
        blines.append(bl)
    hh = p + len(lines) * p + 5 + sum([3 + len(bl) * pb for bl in blines])
    job["st"] = "alloc"
    bmp = displayio.Bitmap(DISP_W, hh, 16)
    yield
    job["st"] = "head"
    for x in _draw_steps(bmp, _src(h[0])[0], 0, 1, C_SRC, f): yield
    age = age_text(h[2])
    if age:
        for x in _draw_steps(bmp, age, DISP_W - text_w(age, f), 1, C_AGE, f): yield
    job["st"] = "hl"
    y = p + 1
    for ln in lines:
        for x in _draw_steps(bmp, ln, 0, y, C_HL, f): yield
        y += p
    job["st"] = "body"
    for bl in blines:
        y += 3
        for ln in bl:
            for x in _draw_steps(bmp, ln, 0, y, C_BODY, bf): yield
            y += pb
    for xx in range(0, DISP_W, 2):          # dotted line between headlines
        bmp[xx, hh - 2] = C_DIM
    job["bmp"] = bmp

def feed_build(root):
    FD["items"], FD["f"], FD["hold"], FD["ahead"] = [], hl_font(), 0.0, []
    if not headlines:
        f = FD["f"]
        bmp = displayio.Bitmap(DISP_W, pitch(f), 16)
        draw_text(bmp, "Loading news..." if fetch["busy"] or not by_source else "No headlines", 0, 0, C_HL, f)
        tg = displayio.TileGrid(bmp, pixel_shader=palette)
        tg.y = top_h() + 1
        root.append(tg)
        return
    # the first headline starts at the top, the rest follow below it
    _feed_append(root, top_h())

def _feed_next_job():
    h = headlines[FD["cursor"] % len(headlines)]
    FD["cursor"] = (FD["cursor"] + 1) % len(headlines)
    return new_job(_feed_job, h, FD["f"])

FEED_AHEAD = 2        # items drawn ahead: with text under the headlines one can take longer
                      # to draw than a short item takes to scroll by

def _feed_append(root, y):
    ahead = FD["ahead"]
    if not ahead: ahead.append(_feed_next_job())
    bmp = finish(ahead.pop(0))
    tg = displayio.TileGrid(bmp, pixel_shader=palette)
    tg.y = y
    root.append(tg)
    FD["items"].append(tg)
    while len(ahead) < FEED_AHEAD: ahead.append(_feed_next_job())    # drawn while this one moves up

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
    if stop_s() and len(items) > 0:
        for tg in items:
            if tg.y == top:
                FD["hold"] = now + stop_s()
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
    JOBS.clear()
    gc.collect()
    root = displayio.Group()
    m = cfg["mode"]
    if m == "list": list_build(root)
    elif m == "ticker": ticker_build(root)
    else: feed_build(root)
    screen.append(root)
    if bar_on():
        screen.append(bar_layer())
        draw_bar(force=True)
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
    lines = [("Newsreader", C_HL), (tags, C_SRC)]
    if DISP_H >= 64: lines += [("Settings:", C_TXT), ("IP: " + ip, C_TXT)]
    else: lines += [("IP: " + ip, C_TXT)]
    for i, (s, c) in enumerate(lines):
        if (i + 1) * p > DISP_H: break
        draw_text(bmp, s, 0, i * p + 1, c, f)
    if status_line and DISP_H >= 64:
        draw_text(bmp, status_line, 0, DISP_H - p + 1, C_HL, f)
    g = displayio.Group()
    g.append(displayio.TileGrid(bmp, pixel_shader=palette))
    display.root_group = g
    display.refresh()

# -- WEB -----------------------------------------------------------------------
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
        out.append([sid, s[0], s[1], s[2], 1 if sid in cfg["sources"] else 0, status.get(sid, "")])
    for i in range(len(cfg["custom"])):
        sid = "c" + str(i)
        s = _src(sid)
        out.append([sid, s[0], s[1], s[2], 1, status.get(sid, ""), s[4]])
    return (200, {}, json.dumps(out))

@ampule.route("/headlines", method="GET")
def get_headlines(request):
    out = []
    for h in headlines[:40]:
        s = _src(h[0])
        if s: out.append([s[0], h[1], age_text(h[2]), s[1]])
    return (200, {}, json.dumps({"items": out, "busy": fetch["busy"], "updated": fetch["updated"], "clock": clock_text(),
                              "wx": wx_texts()[:1], "wx_status": status.get("_wx", ""),
                              "fps": fetch.get("fps", 0), "mem": gc.mem_free(), "perf": PERF}))

def _int(v, lo, hi, dflt):
    try: return min(hi, max(lo, int(v)))
    except: return dflt

@ampule.route("/", method="POST")
def post(request):
    q = request.params
    rebuild = refetch = pal = False
    if "mode" in q and q["mode"] in MODES:
        cfg["mode"] = q["mode"]; rebuild = True
    for k in ("hl_font", "body_font"):
        if k in q and q[k] in ("small", "mini"):
            cfg[k] = q[k]; rebuild = True
    if "clock" in q:
        cfg["clock"] = 1 if q["clock"] == "1" else 0; rebuild = True
    if "age" in q:
        cfg["age"] = 1 if q["age"] == "1" else 0; rebuild = True
    if "summary" in q:
        cfg["summary"] = _int(q["summary"], 0, 2, 0); rebuild = True
    if "stop" in q: cfg["stop"] = _int(q["stop"], 0, 30, 3)
    wx = False
    if "wx_lat" in q and "wx_lon" in q:
        try:
            cfg["wx_place"] = {"name": ampule.url_decoder(q.get("wx_name", "")).strip()[:20],
                               "lat": round(float(q["wx_lat"]), 3), "lon": round(float(q["wx_lon"]), 3)}
            cfg["wx"] = 1
            WX["temp"] = None
            wx = rebuild = True
        except: return (200, {}, "badplace")
    if "wx" in q:
        cfg["wx"] = 1 if q["wx"] == "1" else 0; wx = rebuild = True
    for k in COLOR_KEYS:
        if k in q and q[k] in COLORS:
            cfg[k] = q[k]; pal = True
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
    elif wx and wx_on() and "_wx" not in fetch_queue:
        fetch_queue.append("_wx")
        fetch["busy"], fetch["next_step"] = True, time.monotonic()
    if rebuild: build_mode()
    elif pal: display.refresh()
    save_cfg()
    return (200, {}, "ok")

# -- MAIN LOOP -----------------------------------------------------------------
# Smooth movement needs every one-pixel step to come at exactly the same interval.
# Each frame gets a fixed time slot (STEP_MS by speed): the screen moves and is refreshed
# at the start of the slot, and the rest of the slot goes to the web page, the button and
# drawing the next headlines ahead, each only when it fits in the time that is left.
STEP_MS = {1: 50, 2: 40, 3: 32, 4: 26, 5: 21}
# In the feed every step moves the whole screen, and redrawing all of it takes ~45 ms on
# a 2X, so the feed's steps can not come closer than about 50 ms
FEED_STEP_MS = {1: 80, 2: 70, 3: 60, 4: 52, 5: 48}
LISTEN_MS = 150       # how often the web page is looked at
# Frame intervals, for checking smoothness on /headlines: on time (within 3 ms), up to
# 6, 12, 25, 50, 100, 250 ms late, more
PERF = {"hist": [0] * 8, "slow": [], "work": 0, "steps": [], "finish": [], "jobs": [], "g": GSTAT, "big": {}}
_LATE = (3, 6, 12, 25, 50, 100, 250)

def _button():
    b = check_if_button_pressed()
    if b == 1:
        cfg["mode"] = MODES[(MODES.index(cfg["mode"]) + 1) % len(MODES)]
        save_cfg()
        build_mode()
        return True
    if b == 2: load_settings.app_running = False
    return False

setup_palette()
startup("Loading news...")
sync_time()
for sid in enabled_sources():
    startup("Loading " + _src(sid)[0] + "...")
    fetch_source(sid)
if wx_on(): fetch_weather()
merge()
fetch["last"] = time.monotonic()
build_mode()
gc.collect()
seen_version = fetch["version"]

frame = 0
fps_t0 = time.monotonic()
next_t = prev_t = last_listen = last_btn = ticks_ms()
op, op_ms = "", 0          # the longest piece of work done between the last two frames
while load_settings.app_running:
    # 1. wait for this frame's moment, using the spare time
    while True:
        t = ticks_ms()
        left = ticks_diff(next_t, t)
        if left <= 0 and ticks_diff(t, last_listen) < 4 * LISTEN_MS and ticks_diff(t, last_btn) < 120: break
        k = ""
        since = ticks_diff(t, last_listen)
        # the web page and the button are looked at in spare time, but also when there
        # is none (a frame that comes late then is better than a board that does not answer)
        if (left > 8 and since >= LISTEN_MS) or since >= 4 * LISTEN_MS:
            last_listen = t
            ampule.listen(socket)
            k = "web"
        elif (left > 3 and ticks_diff(t, last_btn) >= 30) or ticks_diff(t, last_btn) >= 120:
            last_btn = t
            if _button(): next_t = ticks_ms()
            k = "button"
        elif JOBS and left > 4:
            run_jobs(left - 1)
            k = "draw"
        elif left > 14:
            time.sleep(0.01)            # (sleep wakes in 10 ms steps: only when there is time)
            k = "sleep"
        if k:
            d = ticks_diff(ticks_ms(), t)
            if d > op_ms: op, op_ms = k, d

    # 2. the frame: one step of movement, then the refresh
    t0 = ticks_ms()
    step = STEP_MS.get(cfg.get("speed", 3), 32)
    if cfg["mode"] == "feed": step = FEED_STEP_MS.get(cfg.get("speed", 3), 60)
    d = ticks_diff(t0, prev_t)
    prev_t = t0
    late = d - step
    b = 0
    while b < 7 and late > _LATE[b]: b += 1
    PERF["hist"][b] += 1
    if b >= 3:                          # 12 ms or more late: remember why
        PERF["slow"].append([d, PERF["work"], op, op_ms])
        if len(PERF["slow"]) > 12: PERF["slow"].pop(0)
    if b >= 6:                          # 100 ms or more: count by cause
        k = op if op_ms > 60 else ("frame" if PERF["work"] > 60 else "other")
        PERF["big"][k] = PERF["big"].get(k, 0) + 1
    op, op_ms = "", 0
    next_t += step
    if ticks_diff(t0, next_t) >= 0: next_t = t0 + step     # far behind: start the rhythm again

    now = time.monotonic()
    frame += 1
    if frame % 100 == 0:            # frames per second, shown on the web page's /headlines
        fetch["fps"] = round(100 / max(0.001, now - fps_t0), 1)
        fps_t0 = now
    m = cfg["mode"]
    if m == "list": changed = list_tick(now, root)
    elif m == "ticker": changed = ticker_tick(now, root)
    else: changed = feed_tick(now, root)
    if frame % 20 == 0 and bar_on() and draw_bar(): changed = True
    if changed: display.refresh()
    PERF["work"] = ticks_diff(ticks_ms(), t0)

    # 3. news, one source at a time at a still moment (this takes a second or two)
    if fetch_step(now):
        # new headlines: the list takes them at its next page, the other modes as they go;
        # a screen still showing "Loading news..." is drawn again at once
        if fetch["version"] != seen_version:
            seen_version = fetch["version"]
            if m == "list" and L["phase"] in ("page", "next"): build_mode()
            elif m == "ticker" and TK.get("empty") and headlines: build_mode()
            elif m == "feed" and not FD["items"]: build_mode()
        if bar_on() and draw_bar(): display.refresh()
        next_t = prev_t = ticks_ms()        # a still moment: no frame counts as late
