from __main__ import *
import sys, time, gc
import load_screen
from check_button import check_if_button_pressed
from load_screen import *

microcontroller.cpu.frequency = 160000000

DISP_W = settings["width"]
DISP_H = settings["height"]

try:
    with open("stocksettings.txt") as f:
        cfg = json.loads(f.read())
except:
    cfg = {"symbols": "AAPL,MSFT,GOOG,AMZN,TSLA", "interval": 60}

if "mode" not in cfg:
    cfg["mode"] = "scroll"
if "graph_range" not in cfg:
    cfg["graph_range"] = "1d"
# Appearance and speed options (1-5 for the speeds; 1 = on for border and background)
cfg.setdefault("border", 0)
cfg.setdefault("background", 1)
cfg.setdefault("border_color", "#5a5a66")
cfg.setdefault("scroll_speed", 3)
cfg.setdefault("list_speed", 3)

with open("stocks.html") as f: html_body = f.read()

# -- PALETTE -------------------------------------------------------------------
# Bitmaps are made with 16 values, so the app uses palette slots 0-15.
# __init__.py saves the palette before this file runs and restores it on exit.
C_BLACK, C_PANEL, C_EDGE, C_GRID = 0, 1, 2, 3
C_RED, C_TEXT, C_MUTED, C_GREEN = 4, 5, 6, 7
C_GREEN_DIM, C_RED_DIM, C_ORANGE, C_ZEBRA = 8, 9, 10, 11
C_RED_EDGE, C_GREEN_EDGE, C_GREEN_HI, C_SHADOW = 12, 13, 14, 15

# Frame delay per step, for the speed settings 1 (slow) to 5 (fast)
SPEED_DELAY = {1: 0.10, 2: 0.06, 3: 0.03, 4: 0.02, 5: 0.012}

def _border_rgb():
    """The colour picked on the web page, as "#rrggbb"."""
    hexs = str(cfg.get("border_color", ""))
    if len(hexs) == 7 and hexs[0] == "#" and all(c in "0123456789abcdef" for c in hexs[1:]):
        return (int(hexs[1:3], 16), int(hexs[3:5], 16), int(hexs[5:7], 16))
    return (90, 90, 102)

def _setup_palette():
    border_rgb = _border_rgb()
    colors = (
        (C_BLACK,      (0, 0, 0)),
        (C_PANEL,      (14, 14, 20)),
        (C_EDGE,       border_rgb),
        (C_GRID,       (26, 26, 34)),
        (C_RED,        (255, 70, 70)),
        (C_TEXT,       (240, 240, 246)),
        (C_MUTED,      (125, 125, 140)),
        (C_GREEN,      (60, 235, 130)),
        (C_GREEN_DIM,  (8, 58, 32)),
        (C_RED_DIM,    (64, 12, 14)),
        (C_ORANGE,     (255, 138, 31)),
        (C_ZEBRA,      (24, 24, 32)),
        (C_RED_EDGE,   (150, 30, 30)),
        (C_GREEN_EDGE, (20, 120, 62)),
        (C_GREEN_HI,   (190, 255, 215)),
        (C_SHADOW,     (60, 60, 72)),
    )
    for slot, rgb in colors:
        palette[slot] = rgb

_setup_palette()

ARROW_W = 6
ITEM_GAP = 5
ROW_PAD = 2

quotes = []  # list of (symbol, price, change_pct)

_font_map = {"small": font_small, "large": font_large}
current_font = _font_map.get(cfg.get("font", "small"), font_small)

def _fetch_one(sym):
    """Fetch a single symbol via Yahoo chart API. Returns (price, pct) or None."""
    try:
        url = "https://query1.finance.yahoo.com/v8/finance/chart/" + sym + "?range=1d&interval=1d"
        resp = requests.get(url, headers={"User-Agent": "MatrixBox"})
        data = json.loads(resp.text)
        resp.close()
        meta = data["chart"]["result"][0]["meta"]
        price = meta["regularMarketPrice"]
        prev = meta["chartPreviousClose"]
        pct = ((price - prev) / prev) * 100 if prev else 0
        return (price, pct)
    except Exception as e:
        print("Fetch error for", sym, ":", e)
        try: resp.close()
        except: pass
        return None

def fetch_quotes():
    global quotes
    syms = cfg["symbols"].replace(" ", "")
    if not syms:
        return
    result = []
    for sym in syms.split(","):
        sym = sym.strip()
        if not sym:
            continue
        q = _fetch_one(sym)
        if q:
            result.append((sym, q[0], q[1]))
        gc.collect()
    quotes = result
    print("Fetched:", quotes)

# Friendly names for the LED panel and the page (Yahoo symbols on the left)
DISPLAY_NAMES = {"GC=F": "GOLD", "SI=F": "SILVER", "BTC-USD": "BTC"}
MAX_SYMBOLS = 8

def _display_name(sym):
    return DISPLAY_NAMES.get(sym, sym)

def _save_cfg():
    try:
        with open("stocksettings.txt", "w") as f:
            f.write(json.dumps(cfg))
    except: pass

def _fmt_price(price):
    p_str = str(price)
    if "." in p_str:
        whole, dec = p_str.split(".", 1)
        p_str = whole + "." + dec[:2]
    return p_str

def build_ticker_string():
    """List of (SYM, price, "+1.2%", is_up) for every quote."""
    parts = []
    for sym, price, pct in quotes:
        sign = "+" if pct >= 0 else ""
        parts.append((_display_name(sym).upper(), _fmt_price(price), sign + "{:.1f}".format(pct) + "%", pct >= 0))
    return parts

# -- DRAWING HELPERS -----------------------------------------------------------

def _text_w(string, f):
    """Pixel width of a string, the same way _render_text_to_bmp() draws it."""
    w = 0
    for ch in str(string):
        if ch not in f: ch = "_"
        w += f[ch][0]
    return w

_ink_cache = {}

def _ink(f):
    """(top row, height) of the capitals and digits in a bitmap font. The font cell
    is taller than the capitals, so centring the cell would sit the text high."""
    key = id(f)
    if key not in _ink_cache:
        fh = f["fontheight"]
        top, bot = fh, -1
        for ch in "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ":
            if ch in f and isinstance(f[ch][1], int):
                for h in range(fh):
                    if f[ch][h + 1]:
                        top = min(top, h)
                        bot = max(bot, h)
        if bot < 0:
            top, bot = 0, fh - 1
        _ink_cache[key] = (top, bot - top + 1)
    return _ink_cache[key]

def _ty(f, box_y, box_h):
    """Text y that puts the capitals in the middle of a box."""
    top, ih = _ink(f)
    return box_y + (box_h - ih) // 2 - top

def _arrow_y(f, ty):
    """Arrow top so its 5 rows are centred on the capitals drawn at ty."""
    top, ih = _ink(f)
    return ty + top + (ih - 5) // 2

def _pset(bmp, x, y, c):
    if 0 <= x < bmp.width and 0 <= y < bmp.height:
        bmp[x, y] = c

def _rect(bmp, x, y, w, h, c):
    x0 = max(0, x)
    y0 = max(0, y)
    x1 = min(bmp.width, x + w)
    y1 = min(bmp.height, y + h)
    for yy in range(y0, y1):
        for xx in range(x0, x1):
            bmp[xx, yy] = c

def _card(bmp, x, y, w, h, fill, edge):
    """Card panel. Background off: black instead of the panel colour.
    Border on: a 1px edge and cut corners. A lighter top row gives shading."""
    if not cfg.get("background", 1):
        fill = C_BLACK
    shade = C_ZEBRA if cfg.get("background", 1) else fill
    if cfg.get("border", 0):
        _rect(bmp, x, y, w, h, edge)
        _rect(bmp, x + 1, y + 1, w - 2, h - 2, fill)
        _rect(bmp, x + 1, y + 1, w - 2, 1, shade)
        _pset(bmp, x, y, C_BLACK)
        _pset(bmp, x + w - 1, y, C_BLACK)
        _pset(bmp, x, y + h - 1, C_BLACK)
        _pset(bmp, x + w - 1, y + h - 1, C_BLACK)
    else:
        _rect(bmp, x, y, w, h, fill)
        _rect(bmp, x, y, w, 1, shade)

def _draw_arrow_up(bmp, x, y, color, bmp_w, bmp_h):
    _safe_pset_bmp(bmp, x + 2, y, color, bmp_w, bmp_h)
    _safe_pset_bmp(bmp, x + 1, y + 1, color, bmp_w, bmp_h)
    _safe_pset_bmp(bmp, x + 2, y + 1, color, bmp_w, bmp_h)
    _safe_pset_bmp(bmp, x + 3, y + 1, color, bmp_w, bmp_h)
    _safe_pset_bmp(bmp, x + 2, y + 2, color, bmp_w, bmp_h)
    _safe_pset_bmp(bmp, x + 2, y + 3, color, bmp_w, bmp_h)
    _safe_pset_bmp(bmp, x + 2, y + 4, color, bmp_w, bmp_h)

def _draw_arrow_down(bmp, x, y, color, bmp_w, bmp_h):
    _safe_pset_bmp(bmp, x + 2, y, color, bmp_w, bmp_h)
    _safe_pset_bmp(bmp, x + 2, y + 1, color, bmp_w, bmp_h)
    _safe_pset_bmp(bmp, x + 2, y + 2, color, bmp_w, bmp_h)
    _safe_pset_bmp(bmp, x + 1, y + 3, color, bmp_w, bmp_h)
    _safe_pset_bmp(bmp, x + 2, y + 3, color, bmp_w, bmp_h)
    _safe_pset_bmp(bmp, x + 3, y + 3, color, bmp_w, bmp_h)
    _safe_pset_bmp(bmp, x + 2, y + 4, color, bmp_w, bmp_h)

def _safe_pset_bmp(bmp, x, y, c, bmp_w, bmp_h):
    if 0 <= x < bmp_w and 0 <= y < bmp_h:
        bmp[x, y] = c

def _render_text_to_bmp(bmp, string, start_x, y_top, color_idx, f, bmp_w, bmp_h, clip_x=None):
    """Draw a string with a bitmap font. Pixels at x >= clip_x are left out (used for reveals)."""
    fh = f["fontheight"]
    px = start_x
    for ch in str(string):
        if ch not in f:
            ch = "_"
        glyph = f[ch]
        gw = glyph[0]
        is_bitmap = isinstance(glyph[1], int)
        if is_bitmap:
            for w in range(gw):
                sx = px + w
                if sx < 0 or sx >= bmp_w:
                    continue
                if clip_x is not None and sx >= clip_x:
                    continue
                inv_w = gw - w
                for h in range(fh):
                    sy = y_top + h
                    if sy < 0 or sy >= bmp_h:
                        continue
                    bit = (glyph[h + 1] >> inv_w) & 1
                    if bit:
                        bmp[sx, sy] = color_idx
        px += gw
    return px

# -- TICKER (scroll mode): one card per quote ----------------------------------

ticker_bmp = None
ticker_tg = None
ticker_w = 0

def _card_h(f):
    return _ink(f)[1] + 4

def _item_w(sym, price, pct_str, f):
    return 4 + _text_w(sym + " " + price, f) + 3 + ARROW_W + _text_w(pct_str, f) + 4

def _draw_quote_card(bmp, x, y, sym, price, pct_str, up, f, bmp_w, bmp_h):
    """One quote as a small dark card: white symbol and price, coloured change."""
    col = C_GREEN if up else C_RED
    w = _item_w(sym, price, pct_str, f)
    _card(bmp, x, y, w, _card_h(f), C_PANEL, C_EDGE)
    ty = _ty(f, y, _card_h(f))
    px = _render_text_to_bmp(bmp, sym + " " + price, x + 4, ty, C_TEXT, f, bmp_w, bmp_h)
    ax = px + 3
    ay = _arrow_y(f, ty)
    if up:
        _draw_arrow_up(bmp, ax, ay, col, bmp_w, bmp_h)
    else:
        _draw_arrow_down(bmp, ax, ay, col, bmp_w, bmp_h)
    _render_text_to_bmp(bmp, pct_str, ax + ARROW_W, ty, col, f, bmp_w, bmp_h)

def build_ticker_bitmap():
    """Render all quotes into a wide bitmap. Called once when data or font changes."""
    global ticker_bmp, ticker_tg, ticker_w
    parts = build_ticker_string()
    if not parts:
        ticker_w = 0
        display.root_group = displayio.Group()
        return

    f = current_font
    y = max(0, (DISP_H - _card_h(f)) // 2)

    # Screen-wide padding at both ends so the text scrolls in and out
    total_w = DISP_W
    for sym, price, pct_str, up in parts:
        total_w += _item_w(sym, price, pct_str, f) + ITEM_GAP
    total_w += DISP_W

    ticker_bmp = displayio.Bitmap(total_w, DISP_H, 16)
    ticker_bmp.fill(C_BLACK)

    x = DISP_W
    for sym, price, pct_str, up in parts:
        _draw_quote_card(ticker_bmp, x, y, sym, price, pct_str, up, f, total_w, DISP_H)
        x += _item_w(sym, price, pct_str, f) + ITEM_GAP

    ticker_w = total_w

    ticker_tg = displayio.TileGrid(ticker_bmp, pixel_shader=palette)
    ticker_tg.x = 0
    root = displayio.Group()
    root.append(ticker_tg)
    display.root_group = root
    gc.collect()

# -- LIST MODE -----------------------------------------------------------------
list_bmp = None
list_tg = None
list_h = 0
list_scroll_y = 0

# -- GRAPH MODE ----------------------------------------------------------------
graph_sym_idx    = 0
graph_sym        = ""
graph_closes     = []
graph_last_adv   = 0.0

# (API range, API interval) per display range label
_GRAPH_PARAMS = {
    "1d":  ("1d",  "5m"),
    "5d":  ("5d",  "15m"),
    "1mo": ("1mo", "1d"),
}

def _render_list_rows(bmp, parts, y_offset, f, bmp_w, bmp_h):
    """Striped rows: colour bar on the left, symbol and price, change in a coloured pill on the right."""
    fh = f["fontheight"]
    row_h = fh + ROW_PAD
    for i, (sym, price, pct_str, up) in enumerate(parts):
        y = y_offset + 1 + i * row_h
        if y - 1 >= bmp_h:
            break
        col = C_GREEN if up else C_RED
        if cfg.get("background", 1):
            _rect(bmp, 0, y - 1, bmp_w, row_h, C_ZEBRA if i % 2 == 0 else C_PANEL)
        _rect(bmp, 0, y - 1, 2, row_h, col)

        pill_h = _ink(f)[1] + 2
        pill_y = y + (fh - pill_h) // 2
        pill_w = ARROW_W + _text_w(pct_str, f) + 6
        pill_x = bmp_w - pill_w - 2
        _rect(bmp, pill_x, pill_y, pill_w, pill_h, C_GREEN_DIM if up else C_RED_DIM)
        pty = _ty(f, pill_y, pill_h)
        ax = pill_x + 3
        ay = _arrow_y(f, pty)
        if up:
            _draw_arrow_up(bmp, ax, ay, col, bmp_w, bmp_h)
        else:
            _draw_arrow_down(bmp, ax, ay, col, bmp_w, bmp_h)
        _render_text_to_bmp(bmp, pct_str, ax + ARROW_W, pty, col, f, bmp_w, bmp_h)

        _render_text_to_bmp(bmp, sym + " " + price, 5, _ty(f, y, fh), C_TEXT, f, bmp_w, bmp_h, clip_x=pill_x - 3)

def build_list_bitmap():
    """Render quotes as rows into a tall bitmap for list display.
    If the list is taller than the screen, duplicate the rows plus a
    screen-height gap so vertical scrolling wraps seamlessly."""
    global list_bmp, list_tg, list_h, list_scroll_y
    parts = build_ticker_string()
    if not parts:
        list_h = 0
        display.root_group = displayio.Group()
        return

    f = current_font
    fh = f["fontheight"]
    row_h = fh + ROW_PAD
    one_set_h = len(parts) * row_h + 1   # +1: top margin before the first row

    if one_set_h <= DISP_H:
        # Everything fits — no scrolling needed
        total_h = DISP_H
        list_bmp = displayio.Bitmap(DISP_W, total_h, 16)
        list_bmp.fill(C_BLACK)
        _render_list_rows(list_bmp, parts, 0, f, DISP_W, total_h)
        list_h = 0  # signal: no scrolling
    else:
        # Duplicate rows with a DISP_H gap for seamless wrap
        total_h = one_set_h + DISP_H + one_set_h
        list_bmp = displayio.Bitmap(DISP_W, total_h, 16)
        list_bmp.fill(C_BLACK)
        _render_list_rows(list_bmp, parts, 0, f, DISP_W, total_h)
        _render_list_rows(list_bmp, parts, one_set_h + DISP_H, f, DISP_W, total_h)
        list_h = one_set_h + DISP_H  # wrap point

    list_scroll_y = 0
    list_tg = displayio.TileGrid(list_bmp, pixel_shader=palette)
    list_tg.x = 0
    list_tg.y = 0
    root = displayio.Group()
    root.append(list_tg)
    display.root_group = root
    gc.collect()

def _rebuild_current_mode():
    if cfg["mode"] == "list":
        build_list_bitmap()
    elif cfg["mode"] == "graph":
        build_graph_bitmap()
    else:
        build_ticker_bitmap()

def _fetch_history(sym):
    """Fetch closing prices for charting. Returns list of floats."""
    rng, ivl = _GRAPH_PARAMS.get(cfg.get("graph_range", "1d"), ("1d", "5m"))
    gc.collect()
    try:
        url = ("https://query1.finance.yahoo.com/v8/finance/chart/" + sym
               + "?range=" + rng + "&interval=" + ivl)
        resp = requests.get(url, headers={"User-Agent": "MatrixBox"})
        data = json.loads(resp.text)
        resp.close()
        raw = data["chart"]["result"][0]["indicators"]["quote"][0]["close"]
        gc.collect()
        return [c for c in raw if c is not None]
    except Exception as e:
        print("History error", sym, ":", e)
        try: resp.close()
        except: pass
        return []

def build_graph_bitmap():
    """Line chart with a shaded area under it, dotted grid, dashed open-price line and a label pill."""
    global graph_sym_idx, graph_sym, graph_closes, graph_last_adv

    syms = [s.strip() for s in cfg["symbols"].replace(" ", "").split(",") if s.strip()]
    if not syms:
        display.root_group = displayio.Group()
        return
    graph_sym_idx = graph_sym_idx % len(syms)
    sym = syms[graph_sym_idx]

    if sym != graph_sym:
        graph_closes = _fetch_history(sym)
        graph_sym = sym
    graph_last_adv = time.monotonic()

    f        = font_small
    fh       = f["fontheight"]
    bmp = displayio.Bitmap(DISP_W, DISP_H, 16)
    bmp.fill(C_BLACK)

    closes = graph_closes
    if not closes or len(closes) < 2:
        _render_text_to_bmp(bmp, sym + " no data", 3, 2, C_MUTED, f, DISP_W, DISP_H)
    else:
        up        = closes[-1] >= closes[0]
        col       = C_GREEN if up else C_RED
        area_col  = C_GREEN_DIM if up else C_RED_DIM
        pct       = ((closes[-1] - closes[0]) / closes[0]) * 100 if closes[0] else 0
        sign      = "+" if pct >= 0 else ""
        label_sym = _display_name(sym) + " "
        pct_str   = sign + "{:.1f}".format(pct) + "%"

        # Label pill, top left; the last price sits on the right of the same row
        lbl_h = _ink(f)[1] + 2
        lbl_w = min(DISP_W, _text_w(label_sym + pct_str, f) + 6)
        _card(bmp, 0, 0, lbl_w, lbl_h, C_PANEL, C_EDGE)
        lty = _ty(f, 0, lbl_h)
        end_x = _render_text_to_bmp(bmp, label_sym, 3, lty, C_TEXT, f, DISP_W, DISP_H)
        _render_text_to_bmp(bmp, pct_str, end_x, lty, col, f, DISP_W, DISP_H)
        last_s = _fmt_price(closes[-1])
        last_w = _text_w(last_s, f)
        if lbl_w + last_w + 8 < DISP_W:
            _render_text_to_bmp(bmp, last_s, DISP_W - last_w - 2, lty, C_TEXT, f, DISP_W, DISP_H)

        # Chart area below the label
        y0 = lbl_h + 2
        y1 = DISP_H - 1
        H  = y1 - y0 + 1
        mn = min(closes)
        mx = max(closes)
        if mx == mn:
            mx = mn + 0.001

        def py(p):
            return y0 + int((mx - p) / (mx - mn) * (H - 1))

        # Dotted grid lines
        for g in (1, 2):
            gy = y0 + (H * g) // 3
            for xi in range(0, DISP_W, 3):
                _pset(bmp, xi, gy, C_GRID)

        # One y value per screen column
        n = len(closes)
        ys = []
        for xi in range(DISP_W):
            ci = xi * (n - 1) // max(DISP_W - 1, 1)
            ys.append(py(closes[ci]))

        # Shaded area under the line
        for xi in range(DISP_W):
            for yy in range(ys[xi] + 1, y1 + 1):
                bmp[xi, yy] = area_col

        # Dashed baseline at the opening price
        base_y = py(closes[0])
        for xi in range(0, DISP_W, 3):
            _pset(bmp, xi, base_y, C_MUTED)

        # The line itself, connecting neighbouring columns
        prev_y = None
        for xi in range(DISP_W):
            y = ys[xi]
            if prev_y is None:
                ya, yb = y, y
            else:
                ya, yb = min(prev_y, y), max(prev_y, y)
            for yy in range(ya, yb + 1):
                bmp[xi, yy] = col
            prev_y = y

        # Bright dot on the latest value
        _rect(bmp, DISP_W - 2, ys[-1] - 1, 2, 2, C_GREEN_HI if up else C_TEXT)

    tg = displayio.TileGrid(bmp, pixel_shader=palette)
    root = displayio.Group()
    root.append(tg)
    display.root_group = root
    display.refresh()
    gc.collect()

# -- SPLASH --------------------------------------------------------------------
# A small trend line draws itself, then "Stocks" wipes in beside it.
_TREND = ((0, 8), (3, 6), (5, 7), (8, 3), (10, 5), (13, 0))   # points in a 14x9 box

def _trend_path():
    path = []
    for i in range(len(_TREND) - 1):
        x0, y0 = _TREND[i]
        x1, y1 = _TREND[i + 1]
        steps = max(abs(x1 - x0), abs(y1 - y0))
        for s in range(steps):
            path.append((x0 + int(round((x1 - x0) * s / steps)), y0 + int(round((y1 - y0) * s / steps))))
    path.append(_TREND[-1])
    return path

def splash():
    word = "Stocks"
    tiny = "matrixbox"
    fl = font_large
    fm = font_mini
    lh = fl["fontheight"]
    mh = fm["fontheight"]
    icon_w, icon_h, gap = 14, 9, 4

    word_w = _text_w(word, fl)
    block_w = icon_w + gap + word_w
    x_icon = max(0, (DISP_W - block_w) // 2)
    x_word = x_icon + icon_w + gap
    y_block = max(0, (DISP_H - (mh + 2 + lh)) // 2)
    y_word = y_block + mh + 2
    y_icon = y_word + (lh - icon_h) // 2
    tiny_x = max(0, (DISP_W - _text_w(tiny, fm)) // 2)

    path = _trend_path()
    sb = displayio.Bitmap(DISP_W, DISP_H, 16)
    root = displayio.Group()
    root.append(displayio.TileGrid(sb, pixel_shader=palette))
    display.root_group = root

    t0 = time.monotonic()
    while True:
        t = time.monotonic() - t0
        if t >= 2.4:
            break
        sb.fill(C_BLACK)
        _render_text_to_bmp(sb, tiny, tiny_x, y_block, C_ORANGE, fm, DISP_W, DISP_H)

        # trend line draws left to right
        p = min(1.0, max(0.0, (t - 0.15) / 0.7))
        for x, y in path[:int(p * len(path))]:
            _pset(sb, x_icon + x, y_icon + y, C_GREEN)
        if p >= 1.0:
            ex, ey = _TREND[-1]
            _rect(sb, x_icon + ex - 1, y_icon + ey - 1, 3, 3, C_GREEN_HI)

        # the word wipes in from the left with a shadow
        p2 = min(1.0, max(0.0, (t - 0.8) / 0.6))
        reveal = x_word + int(p2 * word_w)
        _render_text_to_bmp(sb, word, x_word + 1, y_word + 1, C_SHADOW, fl, DISP_W, DISP_H, clip_x=reveal + 1)
        _render_text_to_bmp(sb, word, x_word, y_word, C_TEXT, fl, DISP_W, DISP_H, clip_x=reveal)

        display.refresh()
        time.sleep(0.03)

# -- WEB -----------------------------------------------------------------------

_URL_SAFE = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-_.~"

def _url_quote(s):
    out = []
    for ch in s:
        if ch in _URL_SAFE:
            out.append(ch)
        else:
            for b in ch.encode("utf-8"):
                out.append("%%%02X" % b)
    return "".join(out)

@ampule.route("/search", method="GET")
def search_symbols(request):
    """Looks a name up on Yahoo (the device fetches it). Returns [[symbol, name, type], ...]."""
    q = ""
    if "q" in request.params:
        q = ampule.url_decoder(request.params["q"]).strip()
    if not q:
        return (200, {}, "[]")
    try:
        gc.collect()
        url = ("https://query1.finance.yahoo.com/v1/finance/search?q=" + _url_quote(q)
               + "&quotesCount=8&newsCount=0")
        resp = requests.get(url, headers={"User-Agent": "MatrixBox"})
        data = json.loads(resp.text)
        resp.close()
        out = []
        for it in data.get("quotes", [])[:8]:
            sym = it.get("symbol")
            if not sym:
                continue
            name = it.get("shortname") or it.get("longname") or ""
            out.append([sym, name[:28], it.get("quoteType", "")])
        return (200, {}, json.dumps(out))
    except Exception as e:
        print("Search error:", e)
        return (200, {}, "[]")

@ampule.route("/", method="GET")
def stock_interface(request):
    return (200, {}, header("Stocks", app=True) + html_body + footer())

@ampule.route("/exit", method="GET")
def exit_interface(request):
    load_settings.app_running = False
    return (302, {"Location": "/"}, "")
    ##return (200, {}, """<meta http-equiv="refresh" content="0; url=../" />""")

@ampule.route("/settings", method="GET")
def get_settings(request):
    return (200, {}, json.dumps(cfg))

@ampule.route("/quotes", method="GET")
def get_quotes(request):
    return (200, {}, json.dumps([[sym, price, pct, _display_name(sym)] for sym, price, pct in quotes]))

@ampule.route("/", method="POST")
def stock_post(request):
    global cfg
    print("POST:", request.params)
    rebuild = False
    if "symbols" in request.params:
        cfg["symbols"] = ampule.url_decoder(request.params["symbols"]).upper()
        fetch_quotes()
        rebuild = True
    if "scroll_speed" in request.params:
        try: cfg["scroll_speed"] = min(5, max(1, int(request.params["scroll_speed"])))
        except: pass
    if "list_speed" in request.params:
        try: cfg["list_speed"] = min(5, max(1, int(request.params["list_speed"])))
        except: pass
    if "border" in request.params:
        cfg["border"] = 1 if request.params["border"] == "1" else 0
        rebuild = True
    if "background" in request.params:
        cfg["background"] = 1 if request.params["background"] == "1" else 0
        rebuild = True
    if "border_color" in request.params:
        # sent without the "#": six hex digits
        bc = request.params["border_color"].lower()
        if len(bc) == 6 and all(c in "0123456789abcdef" for c in bc):
            cfg["border_color"] = "#" + bc
            _setup_palette()
    if "interval" in request.params:
        try: cfg["interval"] = int(request.params["interval"])
        except: pass
    if "font" in request.params:
        global current_font
        cfg["font"] = request.params["font"]
        current_font = _font_map.get(cfg["font"], font_small)
        rebuild = True
    if "mode" in request.params and request.params["mode"] in ("scroll", "list", "graph"):
        cfg["mode"] = request.params["mode"]
        rebuild = True
    if "graph_range" in request.params and request.params["graph_range"] in ("1d","5d","1mo"):
        cfg["graph_range"] = request.params["graph_range"]
        if cfg["mode"] == "graph":
            global graph_sym
            graph_sym = ""  # force re-fetch on next build
            rebuild = True
    if "remove" in request.params:
        sym = ampule.url_decoder(request.params["remove"]).upper()
        syms = [x for x in cfg["symbols"].replace(" ", "").split(",") if x and x != sym]
        cfg["symbols"] = ",".join(syms)
        quotes[:] = [q for q in quotes if q[0] != sym]
        rebuild = True
        _save_cfg()
    if "add" in request.params:
        sym = ampule.url_decoder(request.params["add"]).strip().upper()
        syms = [x for x in cfg["symbols"].replace(" ", "").split(",") if x]
        ok_chars = all(c in "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789.-=^" for c in sym)
        if not sym or not ok_chars or len(sym) > 12:
            return (200, {}, "invalid")
        if sym in syms:
            return (200, {}, "exists")
        if len(syms) >= MAX_SYMBOLS:
            return (200, {}, "full")
        syms.append(sym)
        cfg["symbols"] = ",".join(syms)
        fetch_quotes()
        if sym not in [q[0] for q in quotes]:
            cfg["symbols"] = ",".join([x for x in syms if x != sym])
            return (200, {}, "notfound")
        rebuild = True
        _save_cfg()
    if rebuild:
        _rebuild_current_mode()
    if "save" in request.params:
        _save_cfg()
    return (200, {}, "ok")

# Main loop
splash()
fetch_quotes()
_rebuild_current_mode()
last_fetch     = time.monotonic()
graph_last_adv = time.monotonic()
while load_settings.app_running:
    spd = SPEED_DELAY.get(cfg.get("scroll_speed", 3), 0.03)

    if cfg["mode"] == "list":
        spd = SPEED_DELAY.get(cfg.get("list_speed", 3), 0.03)
        if list_tg and list_h > 0:
            # Seamless continuous scroll
            list_scroll_y += 1
            if list_scroll_y >= list_h:
                list_scroll_y = 0
            list_tg.y = -list_scroll_y
            display.refresh()
        elif list_tg:
            display.refresh()
        else:
            pprint("no data", 0)
    elif cfg["mode"] == "graph":
        # Static display; advance symbol after dwell period
        dwell = cfg.get("graph_dwell", 8)
        if time.monotonic() - graph_last_adv >= dwell:
            syms = [s.strip() for s in cfg["symbols"].replace(" ","").split(",") if s.strip()]
            graph_sym_idx = (graph_sym_idx + 1) % max(1, len(syms))
            graph_sym = ""  # force re-fetch
            build_graph_bitmap()
        spd = 0.1  # no need for fast loop in static graph mode
    else:
        if ticker_tg and ticker_w > 0:
            ticker_tg.x -= 1
            if ticker_tg.x < -ticker_w + DISP_W:
                ticker_tg.x = 0
            display.refresh()
        else:
            pprint("no data", 0)

    time.sleep(spd)
    ampule.listen(socket)

    b = check_if_button_pressed()
    if b == 1:
        # Cycle scroll → list → graph → scroll
        _modes = ["scroll", "list", "graph"]
        cur = cfg["mode"] if cfg["mode"] in _modes else "scroll"
        cfg["mode"] = _modes[(_modes.index(cur) + 1) % len(_modes)]
        if cfg["mode"] == "graph":
            graph_sym = ""  # force fresh fetch on entry
        _rebuild_current_mode()
    elif b == 2:
        load_settings.app_running = False

    # Periodic refresh
    if time.monotonic() - last_fetch > cfg.get("interval", 60):
        fetch_quotes()
        if cfg["mode"] != "graph":
            _rebuild_current_mode()
        last_fetch = time.monotonic()
        gc.collect()
