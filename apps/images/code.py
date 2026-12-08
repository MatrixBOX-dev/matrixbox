from __main__ import *
from load_screen import *
import sys, board, json, gc
import bitmaptools
import gifio
import struct
import time
from check_button import check_if_button_pressed

# Shows the images in images/: animated GIFs (gifio) and still 8-bit BMPs.
# Uploads go through the file manager's chunked upload route (see gif.html);
# this file only checks, stores and shows the uploaded file.

IMAGE_EXTS = (".gif", ".bmp")
exit = False
brightness = 0.25  # 0.0-1.0
MAX_GIF_BRIGHTNESS = 0.5
selected_gif = None
odg = None           # OnDiskGif being played, or None for a still BMP
next_due = 0.0       # monotonic time when the GIF's next frame is due
dim_bmp = None       # RAM copy of the GIF frame, after brightness
black_bmp = None
bmp_file = None      # open file behind the still BMP's OnDiskBitmap
bmp_pal = None       # palette of the still BMP
bmp_count = 0
bmp_table = None     # BMP colour table (BGRA), kept for brightness changes
brightness_changed = False
reload_pending = False
clock_window = displayio.TileGrid(window, pixel_shader=palette)
splash = displayio.Group(scale=1)
splash.append(clock_window)
display.root_group = splash
clearscreen()
try:
    os.stat("images")
except OSError:
    os.mkdir("images")


def list_images():
    names = []
    for name in os.listdir("images"):
        if name.startswith("."):
            continue
        if name.lower().endswith(IMAGE_EXTS):
            names.append(name)
    return sorted(names)

files = list_images()
_index = 0


def safe_name(raw):
    # request.params values are still URL-encoded, so decode them here.
    name = ampule.url_decoder(raw or "").replace("\\", "/").split("/")[-1].strip()
    name = name.lstrip(".")
    if not name.lower().endswith(IMAGE_EXTS):
        return None
    return name

def app_dir():
    return os.getcwd().rstrip("/")

settings_error = None

def save_settings():
    global settings_error
    try:
        with open("gif_settings.json", "w") as f:
            f.write(json.dumps({"brightness": brightness, "selected_gif": selected_gif}))
        settings_error = None
    except Exception as e:
        print("Could not save gif settings:", e)
        settings_error = "Settings not saved: " + str(e)

def load_settings():
    global brightness, selected_gif
    try:
        with open("gif_settings.json") as f:
            s = json.loads(f.read())
        brightness = s.get("brightness", 0.25)
        if brightness == 0.125:
            brightness = 0.25
        selected_gif = s.get("selected_gif")
    except:
        pass

load_settings()

if selected_gif and selected_gif in files:
    _index = files.index(selected_gif)


def warning_resp(resp):
    if settings_error:
        resp["warning"] = settings_error
    return (200, {}, json.dumps(resp))


@ampule.route("/exit", method="GET")
def webinterface(request):
    global exit
    exit = True
    return (302, {"Location": "/"}, "")

@ampule.route("/", method="GET")
def gif_webinterface(request):
    try:
        with open("gif.html") as f:
            html_body = f.read()
    except OSError:
        html_body = ""
    return (200, {}, header("GIF Player", app=True) + html_body + footer())

@ampule.route("/state", method="GET")
def webinterface_state(request):
    return (200, {}, json.dumps({"brightness": brightness, "current": selected_gif}))

@ampule.route("/gifs", method="GET")
def webinterface_list_images(request):
    items = []
    for name in list_images():
        try:
            size = os.stat("images/" + name)[6]
        except Exception:
            size = 0
        items.append({"n": name, "s": size})
    return (200, {}, json.dumps(items))

@ampule.route("/gifs/stage", method="POST")
def webinterface_stage(request):
    # Returns the absolute path the browser uploads to (/system/fm/upload).
    # The upload goes to a ".part" name, which list_images() ignores, so a
    # half-sent file never shows up in the list.
    name = safe_name(ampule.url_decoder(request.params.get("name", "")))
    if not name:
        return (200, {}, json.dumps({"error": "Only .gif and .bmp files"}))
    part = app_dir() + "/images/" + name + ".part"
    try:
        os.remove(part)
    except OSError:
        pass
    return (200, {}, json.dumps({"path": part}))

@ampule.route("/gifs/commit", method="POST")
def webinterface_commit(request):
    global _index, files
    name = safe_name(ampule.url_decoder(request.params.get("name", "")))
    if not name:
        return (200, {}, json.dumps({"ok": False, "error": "Only .gif and .bmp files"}))
    part = "images/" + name + ".part"
    final = "images/" + name
    try:
        os.stat(part)
    except OSError:
        return (200, {}, json.dumps({"ok": False, "error": "Upload not found"}))
    try:
        validate_image(part)
    except Exception as e:
        print("Upload check failed:", e)
        try:
            os.remove(part)
        except OSError:
            pass
        return (200, {}, json.dumps({"ok": False, "error": "Not a valid image: " + str(e)}))
    # The file is valid, so it can replace an existing file of the same name.
    try:
        os.remove(final)     # rename does not overwrite on this firmware
    except OSError:
        pass
    os.rename(part, final)
    try:
        load_img(final)
    except Exception as e:
        print("Show failed:", e)
        return (200, {}, json.dumps({"ok": False, "error": "Saved, but could not show it: " + str(e)}))
    files = list_images()
    if name in files:
        _index = files.index(name)
    return warning_resp({"ok": True, "name": name})

@ampule.route("/gifs/delete", method="POST")
def webinterface_delete_image(request):
    global reload_pending
    name = safe_name(ampule.url_decoder(request.params.get("name", "")))
    if not name:
        return (200, {}, json.dumps({"ok": False, "error": "Invalid name"}))
    try:
        os.remove("images/" + name)
    except Exception as e:
        return (200, {}, json.dumps({"ok": False, "error": str(e)}))
    if name == selected_gif:
        # The loop switches to another image: the open file is gone.
        reload_pending = True
    return (200, {}, json.dumps({"ok": True}))

@ampule.route("/gifs/select", method="POST")
def webinterface_select_image(request):
    global _index, files
    name = safe_name(ampule.url_decoder(request.params.get("name", "")))
    if not name:
        return (200, {}, json.dumps({"ok": False, "error": "Invalid name"}))
    try:
        files = list_images()
        load_img("images/" + name)
        if name in files:
            _index = files.index(name)
        return warning_resp({"ok": True})
    except Exception as e:
        return (200, {}, json.dumps({"ok": False, "error": str(e)}))

@ampule.route('/', method="POST")
def webinterface_post(request):
    global _index, brightness, brightness_changed, reload_pending
    if "next" in request.params:
        _index += 1
        reload_pending = True
        return warning_resp({"ok": True})

    if "brightness" in request.params:
        try:
            brightness = float(request.params["brightness"])
            if brightness < 0.0: brightness = 0.0
            if brightness > 1.0: brightness = 1.0
            brightness_changed = True
        except:
            pass
        save_settings()
        return warning_resp({"ok": True})

    return (200, {}, """<meta http-equiv="refresh" content="0; url=./" />""")


def brightness_factor():
    # The square root keeps the lower presets visible.
    return (brightness ** 0.5) * MAX_GIF_BRIGHTNESS

def apply_brightness(dst, src, black, value):
    # bitmaptools.blit() from an on-disk bitmap crashes the board with no
    # Python exception (adafruit/circuitpython#5916), so use alphablend.
    if not 0.0 <= value <= 1.0:
        raise ValueError("Brightness must be between 0 and 1")
    bitmaptools.alphablend(
        dst, src, black,
        displayio.Colorspace.RGB565_SWAPPED,
        factor_1=brightness_factor(),
    )

def apply_bmp_brightness():
    # A still BMP is drawn through its palette, so brightness only rewrites
    # the palette entries; no pixels are touched.
    if bmp_pal is None or bmp_table is None:
        return
    f = brightness_factor()
    for i in range(bmp_count):
        b = bmp_table[i * 4]
        g = bmp_table[i * 4 + 1]
        r = bmp_table[i * 4 + 2]
        bmp_pal[i] = (int(r * f) << 16) | (int(g * f) << 8) | int(b * f)

def read_bmp_header(path):
    # Checks the header and returns (colour table bytes, colour count).
    # Only 8-bit, uncompressed BMPs are accepted.
    with open(path, "rb") as f:
        head = f.read(54)
        if head[:2] != b"BM":
            raise ValueError("Not a BMP file")
        data_offset = struct.unpack_from("<I", head, 10)[0]
        dib_size = struct.unpack_from("<I", head, 14)[0]
        bpp = struct.unpack_from("<H", head, 28)[0]
        compression = struct.unpack_from("<I", head, 30)[0]
        colors_used = struct.unpack_from("<I", head, 46)[0]
        if bpp != 8 or compression != 0:
            raise ValueError("BMP must be 8-bit and uncompressed")
        count = colors_used or 256
        table_start = 14 + dib_size
        if data_offset < table_start + count * 4:
            raise ValueError("BMP colour table is damaged")
        f.seek(table_start)
        table = f.read(count * 4)
        if len(table) != count * 4:
            raise ValueError("BMP colour table is damaged")
    return table, count

def validate_image(path):
    # Raises if `path` is not a playable image. Nothing is shown.
    if path.lower().endswith(".bmp"):
        read_bmp_header(path)
        with open(path, "rb") as f:
            displayio.OnDiskBitmap(f)
    else:
        gifio.OnDiskGif(path)
    gc.collect()

def load_bmp(path):
    # Returns the new tile and what it holds on to. Nothing on screen changes
    # until load_img() swaps the tile in.
    global bmp_pal, bmp_count, bmp_table
    table, count = read_bmp_header(path)
    new_file = open(path, "rb")
    try:
        bitmap = displayio.OnDiskBitmap(new_file)
    except Exception:
        new_file.close()
        raise
    pal = displayio.Palette(count)
    tile = displayio.TileGrid(bitmap, pixel_shader=pal)
    bmp_pal = pal
    bmp_count = count
    bmp_table = table
    apply_bmp_brightness()
    return tile, new_file

def load_gif(path):
    global odg, next_due, dim_bmp, black_bmp
    new_odg = gifio.OnDiskGif(path)
    w = new_odg.bitmap.width
    h = new_odg.bitmap.height
    black = displayio.Bitmap(w, h, 65536)
    dim = displayio.Bitmap(w, h, 65536)
    delay = new_odg.next_frame()    # first frame
    apply_brightness(dim, new_odg.bitmap, black, brightness)
    tile = displayio.TileGrid(
        dim,
        pixel_shader=displayio.ColorConverter(
            input_colorspace=displayio.Colorspace.RGB565_SWAPPED,
            dither=True,
        ),
    )
    odg = new_odg
    dim_bmp = dim
    black_bmp = black
    next_due = time.monotonic() + (delay or 0.1)
    return tile

def load_img(file=None):
    # Shows `file`, or the selected image in images/ when none is given.
    global selected_gif, files, bmp_file, odg
    if file is None:
        files = list_images()
        if not files:
            raise RuntimeError("No images in images/")
        file = "images/" + files[_index % len(files)]
    name = file.split("/")[-1]
    old_bmp_file = bmp_file
    if name.lower().endswith(".bmp"):
        tile, new_bmp_file = load_bmp(file)
        odg = None
    else:
        tile = load_gif(file)
        new_bmp_file = None
    # The new tile is ready: swap it in, then release what the old one used.
    while len(splash) > 1:
        splash.pop()
    splash.append(tile)
    bmp_file = new_bmp_file
    if old_bmp_file:
        old_bmp_file.close()
    if name != selected_gif:
        selected_gif = name
        save_settings()
    return name

def show_upload_prompt():
    while len(splash) > 1:
        splash.pop()
    pprint("Upload image", _refresh=True)

if not list_images():
    show_upload_prompt()
else:
    load_img()
time.sleep(0.5)

while not exit:
    ampule.listen(socket)
    time.sleep(0.01)
    if reload_pending:
        reload_pending = False
        try:
            if list_images():
                load_img()
            else:
                show_upload_prompt()
        except Exception as e:
            print("reload failed:", e)
    now = time.monotonic()
    if odg is not None and now >= next_due:
        # Each GIF frame stays for its own delay (a GIF frame delay is in
        # seconds); the loop used to advance a frame on every pass.
        try:
            delay = odg.next_frame()
            next_due = now + (delay or 0.1)
            apply_brightness(dim_bmp, odg.bitmap, black_bmp, brightness)
        except Exception as e:
            print("next_frame error:", e)
            next_due = now + 1.0
    if brightness_changed:
        brightness_changed = False
        try:
            if odg is not None:
                apply_brightness(dim_bmp, odg.bitmap, black_bmp, brightness)
            else:
                apply_bmp_brightness()
        except Exception as e:
            print("brightness error:", e)
    refresh()

    b = check_if_button_pressed()
    if b == 1:
        _index += 1
        try:
            load_img()
        except Exception as e:
            print("load_img failed:", e)
        time.sleep(0.2)
    elif b == 2:
        sys.exit()
