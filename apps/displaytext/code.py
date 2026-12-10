import sys, json, time
import displayio
import gc
import wifi
import storage

import load_screen
from __main__ import *

# `from __main__ import *` above only copies whatever display/palette/etc.
# objects existed in __main__'s namespace at this exact moment -- a one-time
# snapshot, not a live reference. displaytext/__init__.py just rebuilt all of
# these (init_display(bit_depth=5)) before importing this file, so fetching
# them directly from load_screen guarantees this file draws into the
# Bitmap/Palette that are actually on screen right now, not a stale,
# orphaned pre-rebuild one (see the same bug/fix in flights/code.py).
display = load_screen.display
window = load_screen.window
palette = load_screen.palette
matrix = load_screen.matrix
rf_group = load_screen.rf_group
tile_groupgroup = load_screen.tile_groupgroup

microcontroller.cpu.frequency = 240000000
exit = False

DISPLAY_WIDTH = settings["width"]
DISPLAY_HEIGHT = settings["height"]

# Writing to a file that already ships with the app (not a new file created
# at runtime) is deliberate, not cosmetic: on
# this device, creating a brand-new file reliably fails with "stream
# operation not supported" -- confirmed by testing both a direct write to a
# new ".json" file and a new ".tmp" file for an atomic rename,
# both of which hit the exact same error a plain overwrite of this
# pre-existing file does not. So there's no working way to create a new
# file here at all, which also rules out the usual temp-file-then-rename
# safety net below (the temp file would itself be a new file). A write that
# fails or is interrupted partway through can still corrupt this file, same
# as before, but it's the only option that can actually persist anything on
# this particular filesystem.
SETTINGS_FILE = "displaytext.txt"

FONTS = {"mini": font_mini, "small": font_small, "large": font_large}
MODES = ("s", "h", "v")  # static, horizontal scroll, vertical scroll
ALIGNS = ("left", "center", "right")
VALIGNS = ("top", "middle", "bottom")
MAX_SCALE = 6
MIN_SPEED, MAX_SPEED = 1, 200  # panel pixels per second
MAX_COLORS = 7    # own colors for parts of the text, each needing a palette slot
MAX_RUNS = 500    # colored stretches kept, so a pasted rainbow can't exhaust memory

# At bit_depth=5 any channel below ~11 rounds down to 0, so a dark but non-black
# pick would vanish. Non-zero channels are raised to this floor instead.
_MIN_CHANNEL = 11

# Colors saved by older versions of the app were palette names, not hex.
LEGACY_COLORS = {"yellow": "#cccc00", "white": "#cccccc", "brightwhite": "#ffffff", "blue": "#0088ff",
                 "red": "#ff2222", "green": "#00dd00", "orange": "#ff8800", "pink": "#ff66aa",
                 "light_blue": "#66aaff", "grey": "#444444"}
_LEGACY_SHADOW_INDEX = 13  # palette slot older versions kept a custom shadow color in

_FOREGROUND = 1
_SHADOW = 2
_FIRST_CUSTOM = 3

with open("displaytext.html") as f: html_body = f.read()


def parse_hex_color(raw):
    """'#rrggbb' / 'rrggbb' -> '#rrggbb', or None when it isn't a color."""
    raw = raw.replace("%23", "").replace("#", "").lower()
    if len(raw) != 6:
        return None

    try:
        int(raw, 16)
    except ValueError:
        return None

    return "#" + raw


def display_rgb(hex_color):
    """'#rrggbb' -> (r, g, b) with dark channels lifted to the visible floor."""
    channels = (int(hex_color[i:i + 2], 16) for i in (1, 3, 5))

    return tuple(c if c == 0 else max(c, _MIN_CHANNEL) for c in channels)


def clamp(value, low, high):
    return max(low, min(high, value))


def color_distance(first, second):
    return sum((a - b) ** 2 for a, b in zip(display_rgb(first), display_rgb(second)))


class TextLayout:
    """Measuring, wrapping and drawing text with the bitmap fonts, for every display mode.
    The web page's preview mirrors these rules line for line, so keep the two in step."""


    @staticmethod
    def prepare(text, lowercase):
        # The mini font only has lowercase glyphs. Character by character, so per-character
        # colors still line up when a letter would lowercase into two.
        if not lowercase:
            return text

        return "".join(char.lower() if len(char.lower()) == 1 else char for char in text)


    @staticmethod
    def glyph_for(font, char):
        glyph = font.get(char)
        if glyph is None:
            glyph = font.get("_")

        return glyph


    @staticmethod
    def pixel_set(glyph, row, column):
        data = glyph[row + 1]
        if isinstance(data, int):
            # Columns read bits width..1, the way the system's own text drawing does.
            return (data >> (glyph[0] - column)) & 1

        return column < len(data) and data[column] != "0"


    @staticmethod
    def text_width(text, font):
        width = 0
        for char in text:
            glyph = TextLayout.glyph_for(font, char)
            if glyph:
                width += glyph[0]

        return width


    @staticmethod
    def ink_box(text, font, shadow):
        """(left, top, right, bottom) of the drawn pixels relative to the text's origin,
        right/bottom exclusive, or None when nothing is drawn."""
        height = font["fontheight"]
        left = top = 1 << 30
        right = bottom = -1
        x = 0
        for char in text:
            glyph = TextLayout.glyph_for(font, char)
            if not glyph:
                continue

            rows = min(height, len(glyph) - 1)
            for row in range(rows):
                for column in range(glyph[0]):
                    if TextLayout.pixel_set(glyph, row, column):
                        left = min(left, x + column)
                        right = max(right, x + column + 1)
                        top = min(top, row)
                        bottom = max(bottom, row + 1)

            x += glyph[0]

        if right < 0:
            return None

        if shadow:
            right += 1
            bottom += 1

        return left, top, right, bottom


    @staticmethod
    def draw(bitmap, x, y, text, colors, font, shadow_color):
        """Draws text with its origin at (x, y), clipped to the bitmap, each character in
        its own palette index from colors; a shadow_color of 0 draws no shadow."""
        passes = ((1, shadow_color), (0, None)) if shadow_color else ((0, None),)
        height = font["fontheight"]
        for shift, shared in passes:
            cursor = x + shift
            for index, char in enumerate(text):
                glyph = TextLayout.glyph_for(font, char)
                if not glyph:
                    continue

                value = shared if shared is not None else colors[index]

                rows = min(height, len(glyph) - 1)
                for row in range(rows):
                    pixel_y = y + shift + row
                    if not 0 <= pixel_y < bitmap.height:
                        continue

                    for column in range(glyph[0]):
                        pixel_x = cursor + column
                        if 0 <= pixel_x < bitmap.width and TextLayout.pixel_set(glyph, row, column):
                            bitmap[pixel_x, pixel_y] = value

                cursor += glyph[0]


    @staticmethod
    def wrap(line, font, max_width, shadow):
        """Splits one line into (start, end) slices no wider than max_width, at spaces
        where it can. Slices rather than strings, so per-character colors follow along."""
        extra = 1 if shadow else 0

        def fits(start, end):
            return TextLayout.text_width(line[start:end], font) + extra <= max_width

        slices = []
        start = end = 0
        word_start = 0
        for word in line.split(" "):
            word_end = word_start + len(word)
            candidate_start = word_start if start == end else start
            if fits(candidate_start, word_end) or start == end and word_start == word_end:
                start, end = candidate_start, word_end
                word_start = word_end + 1
                continue

            if start != end:
                slices.append((start, end))

            start, end = word_start, word_end
            while end - start > 1 and not fits(start, end):
                cut = end - 1
                while cut > start + 1 and not fits(start, cut):
                    cut -= 1

                slices.append((start, cut))
                start = cut

            word_start = word_end + 1

        slices.append((start, end))

        return slices


    @staticmethod
    def _align_x(box, align):
        left, _, right, _ = box
        if align == "right":
            return -right

        if align == "center":
            return -((left + right) // 2)

        return -left


    @staticmethod
    def place_block(lines, font, shadow, align, pitch):
        """Origins for (text, colors) lines stacked pitch rows apart and aligned to each
        other by their ink, as (text, colors, x, y)."""
        placed = []
        for index, (text, colors) in enumerate(lines):
            box = TextLayout.ink_box(text, font, shadow)
            if box:
                placed.append((text, colors, TextLayout._align_x(box, align), index * pitch))

        return placed


    @staticmethod
    def bounds(placed, font, shadow):
        """The ink box around every placed line, or None when nothing is drawn."""
        result = None
        for text, _, x, y in placed:
            box = TextLayout.ink_box(text, font, shadow)
            if not box:
                continue

            box = (box[0] + x, box[1] + y, box[2] + x, box[3] + y)
            if result is None:
                result = box
            else:
                result = (min(result[0], box[0]), min(result[1], box[1]),
                          max(result[2], box[2]), max(result[3], box[3]))

        return result


    @staticmethod
    def render(placed, font, box, make_bitmap, shadow_color):
        """A bitmap holding exactly the given box, with every placed line drawn into it."""
        left, top, right, bottom = box
        bitmap = make_bitmap(max(1, right - left), max(1, bottom - top))
        for text, colors, x, y in placed:
            TextLayout.draw(bitmap, x - left, y - top, text, colors, font, shadow_color)

        return bitmap


    @staticmethod
    def aligned_offset(free, align):
        """Where a block starts along one axis given the free space around it."""
        if align in ("right", "bottom"):
            return free

        if align in ("center", "middle"):
            return free // 2

        return 0


    @staticmethod
    def color_slots(runs, length, default_index, first_index, slot_count, distance):
        """Palette index per character from (start, end, color) runs, and the colors for
        the slots from first_index on. Past slot_count colors, a run reuses the closest slot."""
        indexes = [default_index] * length
        slots = []
        for start, end, color in runs:
            if color in slots:
                slot = slots.index(color)
            elif len(slots) < slot_count:
                slots.append(color)
                slot = len(slots) - 1
            else:
                slot = min(range(len(slots)), key=lambda index: distance(slots[index], color))

            for position in range(max(0, start), min(end, length)):
                indexes[position] = first_index + slot

        return indexes, slots


class TextDisplay:
    """The app's settings and the scene drawn from them: a cropped bitmap of the
    text, placed (and moved, when scrolling) in panel pixels."""

    def __init__(self):
        self.state = {
            "text": "http://" + str(wifi.radio.ipv4_address),
            "mode": "h", "font": "large", "scale": 1,
            "align": "center", "valign": "top", "offset_x": 0, "offset_y": 0,
            "speed": 60, "reverse": 1, "color": "#ffffff", "shadow": "#000000",
            "colors": [],  # [start, end, "#rrggbb"] runs over text, in characters
        }
        self.palette = displayio.Palette(_FIRST_CUSTOM + MAX_COLORS)
        self.palette[0] = 0x000000
        self.slot_colors = []
        self.motion_group = None
        self.block_width = 1   # scene size in panel pixels
        self.block_height = 1
        self.position = 0.0    # scroll position along the moving axis, in panel pixels

    # ---- settings ----

    def apply(self, changes):
        """Validates and applies partial settings, redrawing only as much as they need."""
        state = self.state
        before = dict(state)
        if "text" in changes and "colors" not in changes:
            # Colors are positions in the old text; they'd land on the wrong letters.
            changes = dict(changes)
            changes["colors"] = []

        for key, value in changes.items():
            try:
                self._apply_one(state, key, value)
            except (ValueError, TypeError):
                print("displaytext: ignored", key, "=", value)

        redraw_keys = ("text", "colors", "mode", "font", "scale", "align")
        if any(state[key] != before[key] for key in redraw_keys) or self._has_shadow(state) != self._has_shadow(before):
            self.rebuild()
            return

        self._apply_colors()
        if state["reverse"] != before["reverse"]:
            self._reset_motion()

        self._place()

    @staticmethod
    def _apply_one(state, key, value):
        if key == "text":
            state["text"] = str(value).replace("\r", "")
        elif key == "mode":
            state["mode"] = "s" if value == "t" else value if value in MODES else state["mode"]
        elif key == "font" and value in FONTS:
            state["font"] = value
        elif key == "scale":
            state["scale"] = clamp(int(value), 1, MAX_SCALE)
        elif key == "align" and value in ALIGNS:
            state["align"] = value
        elif key == "valign" and value in VALIGNS:
            state["valign"] = value
        elif key == "offset_x":
            state["offset_x"] = clamp(int(value), -DISPLAY_WIDTH, DISPLAY_WIDTH)
        elif key == "offset_y":
            state["offset_y"] = clamp(int(value), -DISPLAY_HEIGHT, DISPLAY_HEIGHT)
        elif key == "speed":
            state["speed"] = clamp(int(value), MIN_SPEED, MAX_SPEED)
        elif key == "reverse":
            state["reverse"] = 1 if int(value) else 0
        elif key in ("color", "shadow"):
            color = parse_hex_color(str(value))
            if color:
                state[key] = color
        elif key == "colors":
            runs = []
            for start, end, color in value[:MAX_RUNS]:
                color = parse_hex_color(str(color))
                if color and 0 <= int(start) < int(end):
                    runs.append([int(start), int(end), color])

            runs.sort(key=lambda run: run[0])
            state["colors"] = runs

    @staticmethod
    def _has_shadow(state):
        # A black shadow is invisible on the LEDs, so it isn't drawn and doesn't count when aligning.
        return state["shadow"] != "#000000"

    def to_json(self):
        info = dict(self.state)
        info["w"] = DISPLAY_WIDTH
        info["h"] = DISPLAY_HEIGHT

        return json.dumps(info)

    def save(self):
        """Writes the settings to flash; returns None or the reason it failed."""
        try:
            # json.dump(obj, f) streams the serialization into f via repeated
            # internal .write() calls as it walks the object -- on this device
            # that's exactly what raises "stream operation not supported",
            # regardless of filename. json.dumps(obj) + a single f.write() call
            # is the pattern already proven to work here, so build the full
            # string first and write it once.
            saved = dict(self.state)
            saved["version"] = 2
            with open(SETTINGS_FILE, "w") as f:
                f.write(json.dumps(saved))
        except Exception as e:
            print("displaytext: save failed:", e)
            try:
                if storage.getmount("/").readonly:
                    return "the storage is read-only (USB connected?)"
            except Exception:
                pass

            return str(e)

        return None

    def load(self):
        try:
            with open(SETTINGS_FILE) as f:
                saved = json.load(f)
        except Exception as e:
            print("displaytext: load failed (using defaults):", e)
            return

        if saved.get("version") != 2:
            saved = self._migrate(saved)

        for key, value in saved.items():
            if key in self.state:
                try:
                    self._apply_one(self.state, key, value)
                except (ValueError, TypeError):
                    pass

    @staticmethod
    def _migrate(saved):
        """Settings in the format of version 1.0 and older."""
        migrated = {}
        for key in ("mode", "font", "align", "scale", "reverse", "text"):
            if key in saved:
                migrated[key] = saved[key]

        if "offset" in saved:
            migrated["offset_y"] = saved["offset"]

        if saved.get("custom_rgb"):
            migrated["color"] = "#%02x%02x%02x" % tuple(saved["custom_rgb"])
        elif saved.get("color") in LEGACY_COLORS:
            migrated["color"] = LEGACY_COLORS[saved["color"]]

        if saved.get("custom_shadow_rgb") and saved.get("shadow") == _LEGACY_SHADOW_INDEX:
            migrated["shadow"] = "#%02x%02x%02x" % tuple(saved["custom_shadow_rgb"])

        if saved.get("mode") == "t" and saved.get("tw"):
            # Typewriter text was lines of colored segments; "white" meant the text color.
            text = ""
            runs = []
            for line_index, line in enumerate(saved["tw"]):
                if line_index:
                    text += "\n"

                for segment in line:
                    part = segment.get("t", "")
                    name = segment.get("c")
                    color = LEGACY_COLORS.get(name) if name != "white" else None
                    if name and name[0] == "#":
                        color = parse_hex_color(name)

                    if color and part:
                        runs.append([len(text), len(text) + len(part), color])

                    text += part

            migrated["text"] = text
            migrated["colors"] = runs

        return migrated

    # ---- scene ----

    def rebuild(self):
        state = self.state
        font = FONTS[state["font"]]
        scale = state["scale"]
        shadow = self._has_shadow(state)
        text = TextLayout.prepare(state["text"], state["font"] == "mini")
        colors, self.slot_colors = TextLayout.color_slots(
            state["colors"], len(text), _FOREGROUND, _FIRST_CUSTOM, MAX_COLORS, color_distance,
        )
        lines = []
        start = 0
        for line in text.split("\n"):
            lines.append((start, start + len(line)))
            start += len(line) + 1

        line_height = font["fontheight"] + 1

        if state["mode"] == "h":
            # Scrolling sideways keeps the lines as typed, unwrapped, and moves them together.
            unwrapped = [(text[start:end], colors[start:end]) for start, end in lines]
            placed = TextLayout.place_block(unwrapped, font, shadow, state["align"], line_height)
        else:
            wrapped = []
            for line_start, line_end in lines:
                slices = TextLayout.wrap(text[line_start:line_end], font, DISPLAY_WIDTH // scale, shadow)
                for start, end in slices:
                    wrapped.append((text[line_start + start:line_start + end], colors[line_start + start:line_start + end]))

            # Scrolling up or down shows one line per screen, like a ticker.
            pitch = line_height if state["mode"] == "s" else max(DISPLAY_HEIGHT // scale, line_height)
            placed = TextLayout.place_block(wrapped, font, shadow, state["align"], pitch)

        box = TextLayout.bounds(placed, font, shadow) or (0, 0, 1, 1)
        self.motion_group = None
        display.root_group = displayio.Group()  # let go of the old scene before drawing the new one
        gc.collect()
        bitmap = TextLayout.render(
            placed, font, box, lambda w, h: displayio.Bitmap(w, h, _FIRST_CUSTOM + MAX_COLORS),
            _SHADOW if shadow else 0,
        )
        self.block_width = bitmap.width * scale
        self.block_height = bitmap.height * scale

        # The scaled group sits inside an unscaled root so its x/y stay in panel
        # pixels: scrolling moves one panel pixel at a time at every scale.
        self.motion_group = displayio.Group(scale=scale)
        self.motion_group.append(displayio.TileGrid(bitmap, pixel_shader=self.palette))
        root = displayio.Group()
        root.append(self.motion_group)
        root.hidden = load_settings.led_off  # a new root would otherwise relight a panel switched off from the menu
        display.root_group = root

        self._apply_colors()
        self._reset_motion()
        self._place()

    def _apply_colors(self):
        self.palette[_FOREGROUND] = display_rgb(self.state["color"])
        self.palette[_SHADOW] = display_rgb(self.state["shadow"])
        for slot in range(MAX_COLORS):
            color = self.slot_colors[slot] if slot < len(self.slot_colors) else "#000000"
            self.palette[_FIRST_CUSTOM + slot] = display_rgb(color)

    def _horizontal_start(self):
        state = self.state
        free = DISPLAY_WIDTH - self.block_width
        if free < 0:
            return state["offset_x"]

        return TextLayout.aligned_offset(free, state["align"]) + state["offset_x"]

    def _vertical_start(self):
        state = self.state
        free = DISPLAY_HEIGHT - self.block_height
        if free < 0:
            # Taller than the panel: show the end, where newly typed text goes.
            return free + state["offset_y"]

        return TextLayout.aligned_offset(free, state["valign"]) + state["offset_y"]

    def _reset_motion(self):
        # Scrolling text enters from the edge it moves away from.
        mode, reverse = self.state["mode"], self.state["reverse"]
        if mode == "h":
            self.position = DISPLAY_WIDTH if reverse else -self.block_width
        elif mode == "v":
            self.position = DISPLAY_HEIGHT if reverse else -self.block_height

    def _place(self):
        if self.motion_group is None:
            return

        mode = self.state["mode"]
        self.motion_group.x = int(self.position) if mode == "h" else self._horizontal_start()
        self.motion_group.y = int(self.position) if mode == "v" else self._vertical_start()

    def step(self, seconds):
        """Moves scrolling text on by the time since the last frame."""
        mode = self.state["mode"]
        if mode == "s":
            return

        if mode == "h":
            screen, block = DISPLAY_WIDTH, self.block_width
        else:
            screen, block = DISPLAY_HEIGHT, self.block_height

        distance = self.state["speed"] * seconds
        if self.state["reverse"]:
            self.position -= distance
            if self.position <= -block:
                self.position += screen + block
        else:
            self.position += distance
            if self.position >= screen:
                self.position -= screen + block

        self._place()

    def next_mode(self):
        self.apply({"mode": MODES[(MODES.index(self.state["mode"]) + 1) % len(MODES)]})


text_display = TextDisplay()

# ---------------------------------------------------------
#  WEB ROUTES
# ---------------------------------------------------------

_JSON = {"Content-Type": "application/json"}


@ampule.route("/exit", method="GET")
def web_exit(request):
    global exit
    exit = True
    return (302, {"Location": "/"}, "")


@ampule.route("/state", method="GET")
def web_state(request):
    return (200, _JSON, text_display.to_json())


@ampule.route("/state", method="POST")
def web_update(request):
    try:
        text_display.apply(json.loads(request.body or "{}"))
    except ValueError as e:
        return (400, _JSON, json.dumps({"error": str(e)}))

    return (200, _JSON, text_display.to_json())


@ampule.route("/save", method="POST")
def web_save(request):
    error = text_display.save()
    if error:
        return (500, _JSON, json.dumps({"error": error}))

    return (200, _JSON, '{"saved":true}')


@ampule.route("/glyphs", method="GET")
def web_glyphs(request):
    # The page's preview draws with the device's own fonts, fetched a few characters at a time.
    font = FONTS.get(request.params.get("font"), font_large)
    chars = ampule.url_decoder(request.params.get("c", "")) + "_"
    glyphs = {}
    for char in chars:
        if char in font:
            glyphs[char] = font[char]

    return (200, _JSON, json.dumps({"height": font["fontheight"], "glyphs": glyphs}))


@ampule.route("/", method="GET")
def web_page(request):
    return (200, {}, header("Display Text", app=True) + html_body + footer())


@ampule.route("/", method="POST")
def web_legacy(request):
    # The query-string API of version 1.0, kept for scripts that drive the display.
    params = request.params
    changes = {}
    if "text" in params:
        changes["text"] = ampule.url_decoder(params["text"]).replace("\\n", "\n")
    if "mode" in params:
        changes["mode"] = params["mode"]
    if "scroll" in params:
        changes["mode"] = "h" if text_display.state["mode"] == "s" else "s"
    if "size" in params:
        changes["font"] = params["size"]
    for key in ("align", "scale", "reverse", "speed", "valign", "offset_x", "offset_y"):
        if key in params:
            changes[key] = params[key]
    if "offset" in params:
        changes["offset_y"] = params["offset"]
    if "rgb" in params:
        changes["color"] = params["rgb"]
    if "shadow_rgb" in params:
        changes["shadow"] = params["shadow_rgb"]
    if params.get("color") in LEGACY_COLORS:
        changes["color"] = LEGACY_COLORS[params["color"]]
    if params.get("shadow_color") in LEGACY_COLORS:
        changes["shadow"] = LEGACY_COLORS[params["shadow_color"]]
    if "btc" in params:
        changes["text"] = btc_text()

    text_display.apply(changes)
    text_display.save()

    return (200, {}, "OK")

# ---------------------------------------------------------
#  BTC TEXT
# ---------------------------------------------------------

def btc_text():
    try:
        data = requests.get(
            "https://min-api.cryptocompare.com/data/generateAvg?fsym=BTC&tsym=USD&e=coinbase"
        ).text
        data = json.loads(data)

        return "₿ $" + data["DISPLAY"]["PRICE"].replace("$ ", "").split(".")[0]
    except Exception as e:
        return str(e)

# ---------------------------------------------------------
#  SPLASH
# ---------------------------------------------------------

SPLASH_TEXT = "Displaytext"
SPLASH_SCALE = 1
_SPLASH_GREY = 14          # dedicated palette slot for the splash's grey shadow

def splash():
    """Startup splash: SPLASH_TEXT in orange with a grey drop shadow scrolls once,
    right to left, across the screen at SPLASH_SCALE x. Any button press skips it."""
    font = font_large
    text_w = strlen(SPLASH_TEXT, font) + 1  # +1 for the shadow's offset
    palette[_SPLASH_GREY] = (25, 25, 25)

    # Everything below is in pre-scale units: the group's scale multiplies them.
    view_w = DISPLAY_WIDTH // SPLASH_SCALE
    view_h = DISPLAY_HEIGHT // SPLASH_SCALE
    bmp = displayio.Bitmap(text_w, view_h, 16)
    pprint(
        SPLASH_TEXT, line=0, font=font, color="orange", _refresh=False,
        window=bmp, block=True, shadow_color=_SPLASH_GREY,
        top_offset=max(0, (view_h - font["fontheight"]) // 2 - 1),
    )
    tg = displayio.TileGrid(bmp, pixel_shader=palette, x=view_w, y=0)
    group = displayio.Group(scale=SPLASH_SCALE)
    group.append(tg)
    display.root_group = group

    for x in range(view_w, -text_w - 1, -1):
        tg.x = x
        display.refresh()
        if check_if_button_pressed():
            break

# ---------------------------------------------------------
#  INITIALIZE
# ---------------------------------------------------------

clearscreen()
splash()
text_display.load()
text_display.rebuild()

# ---------------------------------------------------------
#  MAIN LOOP
# ---------------------------------------------------------

last_frame = time.monotonic_ns()
while not exit:
    ampule.listen(socket)

    # Scrolling follows the clock rather than the loop, so the speed setting holds
    # however long a web request took; a long stall is capped to avoid a jump.
    now = time.monotonic_ns()
    text_display.step(min((now - last_frame) / 1e9, 0.1))
    last_frame = now
    refresh()

    button = check_if_button_pressed()
    if button == 1:
        text_display.next_mode()
    if button == 2:
        sys.exit()

clearscreen()
