import time

import ampule
import bitmaptools
import web_components
import web_interface
import load_screen
import load_settings

from __main__ import (
    macid,
    pool,
    pprint,
    render_home_screen,
    savesettings,
    settings,
    wifi,
)

# All WiFi radio management: connecting, AP/hotspot fallback, connection
# status, and the shared "this device isn't on WiFi yet" UI + connect flow,
# usable from any app or route via wlan.is_connected() / wlan.setup_content()
# / wlan.setup_page(). Routes live under /system/wifi/... so they're
# auto-promoted (see ampule.py) and reachable from inside any app.
#
# Expected usage from an app:
#
#     import wlan
#
#     def main_loop():
#         while True:
#             if not wlan.is_connected():
#                 wlan.show_setup_on_led()
#                 continue
#
#             ...  # normal app behavior
#
#     @ampule.route('/', method='GET')
#     def index(request):
#         if not wlan.is_connected():
#             return wlan.setup_page()
#
#         return (200, {}, normal_app_page())
#
# wlan.config_card() is the full picker+power+channel card shared by the
# home page and /system/settings; wlan.credentials_fields() is just the
# network/password part, reused by wlan.setup_content()'s standalone page.
#
# apps/departures has its own separate copy, untouched for now.
#
# web_interface is imported eagerly since this module is only ever
# imported from inside web_interface.py's own execution.
#
# macid, the boot-time socket/tx_power bring-up, and the shared HTTP
# session (pool/socket/requests) stay in main.py -- fetch_data.py reads
# macid via a `from __main__ import *` that runs before web_interface.py
# (and this module) are ever loaded, and pool/socket/requests are plain
# HTTP/TCP plumbing used directly by nearly every app, not WiFi-radio setup.


STATUS = ""

def keep_setup_network():
    return bool(int(settings.get("keep_setup_network", 1)))


_ap_check = 0

def close_setup_network(setup_open=False):
    # Called from the start-screen loop: stops the setup network when it is not wanted (setting off,
    # WiFi connected, "WiFi setup" not open) and no phone is joined to it. At most every 5 seconds.
    global _ap_check
    if time.monotonic() < _ap_check: return
    _ap_check = time.monotonic() + 5
    try:
        if wifi.radio.ap_active and wifi.radio.connected and not setup_open and not keep_setup_network() \
                and not ap_clients():
            wifi.radio.stop_ap()
            print("Setup network closed")
    except Exception as e:
        print("close setup network:", e)


def ap_clients():
    # True while a phone or other device is joined to the device's own network.
    try:
        return bool(wifi.radio.ap_active and len(wifi.radio.stations_ap) > 0)
    except Exception:
        return False


_SETUP_PAUSE_SECONDS = 300
_joined_since = None
_opened_since = None    # when someone chose WiFi setup on the board's start page


def setup_opened():
    global _opened_since
    _opened_since = time.monotonic()


def retries_paused(setup_open=False):
    # Each WiFi retry blocks for seconds and can take the radio off the setup network's channel, so
    # they wait while a phone is joined, or about to join after setup was opened by hand. Not
    # forever: a forgotten phone or setup screen must not keep the board offline.
    global _joined_since, _opened_since
    now = time.monotonic()
    if not setup_open:
        _opened_since = None

    if not ap_clients():
        _joined_since = None
    elif _joined_since is None:
        _joined_since = now

    opened = _opened_since is not None and now - _opened_since < _SETUP_PAUSE_SECONDS
    joined = _joined_since is not None and now - _joined_since < _SETUP_PAUSE_SECONDS

    return opened or joined


def connect_to_network(timeout=False, silent=False, save=False):
    # Never draws. save=True only for an explicit user-initiated connect --
    # boot/retry reuse stored settings and have nothing new to persist.
    global STATUS

    if silent and wifi.radio.connected:
        start_mdns()
        return time.monotonic()

    STATUS = ""
    # No network chosen yet (a new board, or one waiting in WiFi setup): there is nothing to
    # try. Before, each try failed with "ssid length must be 1-32" and filled the error log.
    if not str(settings.get("ssid", "") or "").strip():
        STATUS = "No WiFi network chosen"
        return time.monotonic()

    print("Connecting...")

    try:
        channel = settings.get("channel", 0)
        if channel:
            wifi.radio.connect(
                str(settings["ssid"]),
                str(settings["password"]),
                channel=int(channel),
                timeout=timeout,
            )
        else:
            wifi.radio.connect(
                str(settings["ssid"]), str(settings["password"]), timeout=timeout
            )
        if save and wifi.radio.connected:
            # A board set up on a new network closes its setup network (main.py does, once no phone
            # is joined to it); "Keep setup network on" in the settings turns it on again.
            settings["keep_setup_network"] = 0
            try:
                if wifi.radio.ap_active and not ap_clients(): wifi.radio.stop_ap()   # Bluetooth setup
            except Exception as e: print("stop_ap:", e)
            if not savesettings(settings):
                STATUS = "Connected, but couldn't save settings (read-only filesystem)"
                load_settings.notify(STATUS, "error")

    except Exception as e:
        if "unknown failure" in str(e).lower():
            e = "Router distance!"
        if "no network with" in str(e).lower():
            e = "Network not found"
        if "authentication failure" in str(e).lower():
            e = "Wrong password"

        print(e)
        STATUS = str(e)
        if not silent:   # the background retry repeats every few seconds: no pop-up for those
            load_settings.notify("WiFi " + str(settings.get("ssid", "")) + ": " + STATUS, "error")
        load_settings.log_error("WiFi " + str(settings.get("ssid", "")) + ": " + STATUS)

    start_mdns()
    return time.monotonic()


_mdns = None    # the mDNS server once started (False: this board cannot)
_name = ""      # the name in use on the WiFi (longer than the usual one when that was taken)


def host_name():
    # The board's name on the WiFi, without ".local": its setup network's name, "matrixbox-c194",
    # or its long name once it has met another board with that name (see start_mdns).
    return _name or str(macid).lower()


def name_changed():
    # True when the usual name was taken and the board uses a longer one.
    return bool(_name) and _name != str(macid).lower()


def board_id():
    # The chip's own WiFi address as 12 hex digits: unlike the short name, no two boards share it.
    # The phone app keeps it to be sure a board found under its name is the same board.
    try:
        return "".join("%02x" % b for b in wifi.radio.mac_address)
    except Exception:
        return ""


NAME_FILE = "/hostname.txt"     # the long name, once the board has met another with its short name


def _long_kept(bid):
    # The long name kept in NAME_FILE ("" none). Only this board's own: a file copied from another
    # board, or one written by an earlier system, is not used.
    try:
        with open(NAME_FILE) as f: n = f.read().strip().lower()
        return n if bid and n == "matrixbox-" + bid[-6:] else ""
    except Exception:
        return ""


def _keep_long(name):
    try:
        with open(NAME_FILE, "w") as f: f.write(name)
    except Exception as e:      # the drive is unlocked over USB: the long name is used until the next start
        print("mdns name not kept:", e)


def start_mdns():
    # Once WiFi is up, the board answers to matrixbox-c194.local and announces a "_matrixbox._tcp"
    # service (with its model), so the phone app finds it again when the router gives it another
    # address. The WiFi chip answers by itself: this costs the apps no time.
    global _mdns, _name
    if _mdns is not None or not wifi.radio.connected:
        return
    try:
        import mdns
        s = mdns.Server(wifi.radio)
        # The short name ends in the last 4 characters of the board's id, so two boards seldom
        # share it (1 in 65536 for a pair), but they can. A board that finds another one on this network with its short
        # name (or with a long name that ends the same way) takes its long name, with the last 6
        # characters of its id: "matrixbox-eac194" (16 characters, the longest that fits the XS's
        # start screen). It keeps the long name from then on (NAME_FILE), so the name does not
        # depend on which of the boards started first: both end up with their own long name.
        # (Looking takes about a second, once, at the first WiFi connection after a start.)
        short = str(macid).lower()
        bid = board_id()
        long = _long_kept(bid)
        try:
            if not long and bid:
                me = str(wifi.radio.ipv4_address)
                for r in s.find(service_type="_matrixbox", protocol="_tcp", timeout=1):
                    h = str(r.hostname).lower()
                    if str(r.ipv4_address) != me and (h == short or (len(h) == 16 and h.endswith(short[len("matrixbox-"):]))):
                        long = "matrixbox-" + bid[-6:]
                        _keep_long(long)
                        break
        except Exception as e:
            print("mdns find:", e)
        name = long or short
        _name = name
        s.hostname = name
        s.instance_name = "MatrixBOX-" + name[len("matrixbox-"):]
        try:
            s.advertise_service(service_type="_matrixbox", protocol="_tcp", port=80,
                                txt_records=["model=" + web_interface._model(), "id=" + board_id()])
        except TypeError:   # a CircuitPython without TXT records
            s.advertise_service(service_type="_matrixbox", protocol="_tcp", port=80)
        _mdns = s
    except Exception as e:
        print("mdns:", e)
        _mdns = False


_alt = [0, False]    # when the start screen's address row last changed, and whether it shows the name


def home_tick():
    # Called by main.py's start-screen loop. The address row switches every 3 seconds between
    # the address ("IP: ...", or "No WiFi") and the board's name ("matrixbox-c194"), so a board
    # can be told from the others by looking at it: the name is what the phone app, the
    # router's list and the setup network show. (Until 1.096 only a board with a longer name,
    # one that had met another board with its short name, showed its name here.)
    now = time.monotonic()
    if now < _alt[0] + 3:
        return
    try:
        import __main__
        if load_settings.app_running or getattr(__main__, "setup_open", False):
            return
        a = __import__("sys").modules.get("app_settings")
        if a and a._pair.get("code"):     # the pairing code is on the display
            return
    except Exception:
        return
    _alt[0] = now
    _alt[1] = not _alt[1]
    if _alt[1]:
        pprint(host_name(), line=2)
    elif wifi.radio.connected:
        _ip = wifi.radio.ipv4_address
        pprint("IP: " + str(_ip) if _ip else "OFFLINE", line=2)
    else:
        pprint("No WiFi", line=2)


def start_hotspot():
    # Before a phone can join: a scan later would take the radio off the setup network's channel
    if not wifi.radio.connected and _networks is None:
        try:
            _scan_networks()
        except Exception as e:
            print("scan:", e)

    try:
        wifi.radio.start_ap(ssid=macid)
        render_home_screen()
    except Exception as e:
        pprint(str(e))


def is_connected():
    return wifi.radio.connected


def _bluetooth_on():
    # True when the board offers Bluetooth setup right now (lib/ble_setup.py).
    try:
        import sys
        b = sys.modules.get("ble_setup")
        return bool(b and b._bleio is not None and not b.failed and b.wanted())
    except Exception as e:
        print("bluetooth on:", e)
        return False


def _row(label, value, line):
    # One row in two tones: the label in the normal, dim white and the value after it in
    # bright white. The value is drawn over the row without clearing it; in the small font
    # a space is one pixel wide, so that many spaces put it right behind the label.
    pprint(label, line=line, _refresh=False)
    pprint(" " * load_screen.strlen(label) + value, line=line, color="brightwhite", clear=False, _clearscreen=False)


def _text_width():
    # The room the setup text has: the display's width, less the QR code when it stands beside it.
    width = load_screen.display.width
    if _code_fits_beside_text():
        width = max(_SETUP_TEXT_WIDTH, width - _code_side())
    return width


def _label(label, value):
    # The label with a space after it, or without when the row is too long for the display.
    wide = load_screen.strlen(label + " " + value) <= _text_width()
    return label + " " if wide else label


# The QR code that joins the setup network. It is always the same kind: version 2 (25x25), error
# correction L, mask 0. That holds 32 characters and joining "matrixbox-c194" takes exactly 32, so a
# general QR library is not needed. https://www.thonky.com/qr-code-tutorial/
_CODE_SIZE = 25
# The parts that are the same in every such code, one number per row, the leftmost module highest
_CODE_FRAME = (
    0x1fc007f, 0x1040041, 0x175005d, 0x174005d, 0x174005d, 0x1040041, 0x1fd557f, 0x10000, 0x1df00c4,
    0, 0x40000, 0, 0x40000, 0, 0x40000, 0, 0x401f0, 0x10110, 0x1fd0150, 0x1050110, 0x17501f0,
    0x1740000, 0x1750000, 0x1050000, 0x1fd0000,
)
_CODE_DIVISOR = (216, 194, 159, 111, 199, 94, 95, 113, 157, 193)     # for 10 error correction bytes


def _multiply(left, right):
    # In the finite field the error correction of QR codes uses
    product = 0
    for bit in range(7, -1, -1):
        product = (product << 1) ^ ((product >> 7) * 0x11D)
        if (right >> bit) & 1:
            product ^= left

    return product


def _codewords(text):
    # Byte mode (4 bits), the length (8 bits), the text, an end mark (4 bits), padding to 34 bytes
    bits = (0b0100 << 8) | len(text)
    for value in text:
        bits = (bits << 8) | value

    data = (bits << 4).to_bytes(len(text) + 2, "big") + (b"\xec\x11" * 16)[:32 - len(text)]
    check = [0] * 10
    for value in data:
        factor = value ^ check.pop(0)
        check.append(0)
        for index in range(10):
            check[index] ^= _multiply(_CODE_DIVISOR[index], factor)

    return data + bytes(check)


def _make_code(text):
    # The rows of the QR code as numbers, like _CODE_FRAME. The bits go up and down in pairs of
    # columns from the bottom right, around the fixed parts.
    rows = list(_CODE_FRAME)
    codewords = _codewords(text)
    position = 0
    for right in (24, 22, 20, 18, 16, 14, 12, 10, 8, 5, 3, 1):
        for step in range(_CODE_SIZE):
            row = step if right in (22, 18, 14, 10, 5, 1) else 24 - step
            for column in (right, right - 1):
                if (row == 6 or (column < 9 and (row < 9 or row > 16)) or (column > 16 and row < 9)
                        or (16 <= column <= 20 and 16 <= row <= 20)):
                    continue

                bit = (row + column + 1) & 1
                if position < len(codewords) * 8:
                    bit ^= (codewords[position >> 3] >> (7 - (position & 7))) & 1

                rows[row] |= bit << (24 - column)
                position += 1

    return rows


# A phone that joins the setup network looks up an address of its maker to check for internet
# access. Answering with the board's own address makes it open the setup page by itself.
_dns_socket = None      # (False: could not be opened, setup works without it)
_dns_buffer = bytearray(512)


def _dns_answer(query, address):
    # Other record types get an empty answer, so the phone does not wait for one. None when it is
    # not a question. https://www.rfc-editor.org/rfc/rfc1035#section-4
    if len(query) < 12 or query[2] & 0xF8 or query[4:6] != b"\x00\x01":
        return None

    end = 12
    while end < len(query) and query[end]:
        end += query[end] + 1

    end += 5
    if end > len(query):
        return None

    has_address = query[end - 4:end - 2] == b"\x00\x01"
    answer = query[:2] + b"\x81\x80\x00\x01" + bytes([0, has_address]) + bytes(4) + query[12:end]
    if has_address:
        # The name (a pointer to the question), type A, internet, kept for 60 seconds, 4 bytes
        answer += b"\xc0\x0c\x00\x01\x00\x01\x00\x00\x00\x3c\x00\x04"
        answer += bytes([int(part) for part in address.split(".")])

    return answer


def _poll_dns():
    global _dns_socket
    if _dns_socket is None and wifi.radio.ipv4_address_ap:
        try:
            _dns_socket = pool.socket(pool.AF_INET, pool.SOCK_DGRAM)
            _dns_socket.setblocking(False)
            # Only on the setup network's address: the home network must not get these answers
            _dns_socket.bind((str(wifi.radio.ipv4_address_ap), 53))
        except Exception as e:
            print("setup network DNS:", e)
            _close_dns()
            _dns_socket = False

    if not _dns_socket:
        return

    try:
        length, sender = _dns_socket.recvfrom_into(_dns_buffer)
        answer = _dns_answer(bytes(_dns_buffer[:length]), str(wifi.radio.ipv4_address_ap))
        if answer:
            _dns_socket.sendto(answer, sender)
    except OSError:      # nothing asked
        pass


def _close_dns():
    global _dns_socket
    if _dns_socket:
        _dns_socket.close()

    _dns_socket = None


@ampule.route("/hotspot-detect.html", method="GET")
@ampule.route("/generate_204", method="GET")
def _internet_check(request):
    # The checks of iPhones and Android phones. Not a redirect: an iPhone's check follows it, and
    # the start page is slow to make (it scans for networks).
    return (200, {}, f'<meta http-equiv="refresh" content="0; url=http://{wifi.radio.ipv4_address_ap}/">')


_SETUP_TEXT_WIDTH = 64     # the instructions are made to fit the XS
_SETUP_PAGE_SECONDS = 5    # how long the XS shows the QR code, and then the text
_code_rows = None
_code_page = False         # the XS shows the QR code (and not the text) now
_page_since = -60          # when that last changed


def _code_side():
    # The QR code with its light margin is a square of 32 pixels, or 64 on the 2X. A board
    # with a power budget (lib/power_guard.py) keeps it at 32: the large one has four times
    # the light, more than a weak supply gives even at the lowest level.
    if getattr(load_screen, "_power_budget", None): return 32
    return 32 * max(1, min(load_screen.display.width, load_screen.display.height) // 32)


def _code_fits_beside_text():
    # To the right of the text, or below it on a display that stands on its side
    width, height = load_screen.display.width, load_screen.display.height
    side = _code_side()
    return width - side >= _SETUP_TEXT_WIDTH or (width >= _SETUP_TEXT_WIDTH and height - side >= 32)


def _draw_join_code():
    global _code_rows
    if not _code_rows: _code_rows = _make_code(f"WIFI:T:nopass;S:{macid};;".encode())
    window, side = load_screen.window, _code_side()
    scale = side // 32
    left, top = load_screen.display.width - side, load_screen.display.height - side
    # On the 2X one column stays dark: the longest text row ends right at the code
    bitmaptools.fill_region(window, left + scale - 1, top, left + side, top + side, 2)
    margin = (side - _CODE_SIZE * scale) // 2
    for row, modules in enumerate(_code_rows):
        y = top + margin + row * scale
        for column in range(_CODE_SIZE):
            if (modules >> (24 - column)) & 1:
                x = left + margin + column * scale
                bitmaptools.fill_region(window, x, y, x + scale, y + scale, 0)


def _show_setup_text():
    # Setup instructions. With Bluetooth setup on, five rows show both ways: the board's own
    # WiFi network with the address to open there, and the short address of the Bluetooth
    # setup page (matrixbox.app/bt leads to it). What the customer has to type is bright.
    # The bottom row doubles as the status row during Bluetooth setup (see ble_setup._status).
    if _bluetooth_on():
        ip = str(wifi.radio.ipv4_address_ap)
        # Where "WiFi:" and the network's name do not fit on one row (64 pixels of text: XS and
        # 2X), the heading says what the name is and the name has the row to itself.
        if load_screen.strlen("WiFi:" + str(macid)) <= _text_width():
            pprint("Setup", line=0, color="orange", _refresh=False)
            _row(_label("WiFi:", str(macid)), str(macid), 1)
        else:
            pprint("WiFi setup", line=0, color="orange", _refresh=False)
            _row("", str(macid), 1)
        _row(_label("IP:", ip), ip, 2)
        pprint("Or Bluetooth:", line=3, _refresh=False)
        return
    # Show wifi name and device IP for setup instructions.
    # One space per pixel so name and IP align.
    pprint("1. Connect to WiFi", line=0, _refresh=False)
    pprint(f"       {macid}", line=1, color="orange", _refresh=False)
    pprint("2. Browse to", line=2, _refresh=False)
    pprint(f"       IP: {wifi.radio.ipv4_address_ap!s}", line=3, color="orange", _refresh=False)


def show_setup_on_led():
    # The instructions with a QR code that joins the board's network. Where both do not fit (XS)
    # they take turns, the code first; setup_tick() or calling this again turns the page.
    global _code_page, _page_since
    if _code_fits_beside_text():
        _show_setup_text()
        _draw_join_code()
        load_screen.refresh()
        return
    now = time.monotonic()
    elapsed = now - _page_since
    if elapsed >= _SETUP_PAGE_SECONDS:
        # Long ago means setup was just opened: start with the code
        _code_page = elapsed > 3 * _SETUP_PAGE_SECONDS or not _code_page
        _page_since = now
    load_screen.window.fill(0)
    if _code_page:
        for line, text, color in ((0, "WiFi", "orange"), (1, "setup", "orange"), (3, "Scan", "white"), (4, "to join", "white")):
            pprint(text, line=line, color=color, _refresh=False)
        _draw_join_code()
    else:
        _show_setup_text()
    load_screen.refresh()


def show_status_on_led():
    # The bottom row. The last connection error (STATUS) is not printed here any more: it
    # pops up on the web page (see connect_to_network). With Bluetooth setup on, the row
    # holds the address of the setup page, unless Bluetooth setup is showing a status there.
    if _bluetooth_status_shown(): return
    if _code_page: return
    text = "matrixbox.app/bt" if _bluetooth_on() else ""
    # Spaces (one pixel each) clear the rest of the row up to the QR code, which stays
    pprint(text + " " * (_SETUP_TEXT_WIDTH - load_screen.strlen(text)), line=4, color="brightwhite", _clearscreen=False)


def _bluetooth_status_shown():
    try:
        import sys
        return sys.modules["ble_setup"]._shown
    except Exception:
        return False


def setup_tick(setup_open):
    # Called by main.py's loops: makes phones that join the setup network open the setup page,
    # and turns the page of the instructions on the XS.
    if not wifi.radio.ap_active or (wifi.radio.connected and not setup_open):
        _close_dns()
        return
    _poll_dns()
    if not setup_open or time.monotonic() - _page_since < _SETUP_PAGE_SECONDS: return
    if _code_fits_beside_text() or _bluetooth_status_shown(): return
    show_setup_on_led()
    show_status_on_led()


def _esc(text):
    """A network name as HTML text and as an attribute value: a name with ' was cut at it."""
    return str(text).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace("'", "&#39;").replace('"', "&quot;")


def _current_options(current_ssid=""):
    """No-scan option list: stored ssid (if any) plus "Enter manually..."."""
    if current_ssid:
        return (
            f"<option value='{_esc(current_ssid)}' selected>{_esc(current_ssid)}</option>"
            "<option value='__manual__'>Enter manually&hellip;</option>"
        )
    return "<option value='__manual__' selected>Enter manually&hellip;</option>"


_networks = None    # (name, channel) from the last scan; None until a scan has finished, [] when it found none


def _scan_networks():
    global _networks
    found = []
    try:
        for network in wifi.radio.start_scanning_networks(start_channel=1, stop_channel=14):
            if network.ssid:
                found.append((network.ssid, network.channel))
    finally:
        wifi.radio.stop_scanning_networks()

    _networks = found


def _scan_options(current_ssid="", rescan=False):
    """<option> tags from a live scan, plus "Enter manually...". Keeps
    current_ssid as its own selected option if not found in range."""
    networks = ""
    matched_current = False
    if rescan or _networks is None:
        _scan_networks()

    for name, channel in _networks:
        selected = ""
        if name == current_ssid:
            selected = "selected"
            matched_current = True
        networks += f"<option value='{_esc(name)}' data-ch='{channel}' {selected}>{_esc(name)} (ch {channel})</option>"

    if current_ssid and not matched_current:
        networks = (
            f"<option value='{_esc(current_ssid)}' selected>{_esc(current_ssid)} (not found)</option>"
            + networks
        )
    elif not current_ssid:
        # Nothing is chosen for the user: the page stores the selected network when it opens
        networks = "<option value='' selected>Choose network&hellip;</option>" + networks

    networks += "<option value='__manual__'>Enter manually&hellip;</option>"
    return networks


def credentials_fields(current_ssid=""):
    """Network picker + password field, shared by the AP-setup page and
    /system/settings. Only auto-scans while disconnected -- scanning while
    connected can drop the radio off its own AP, so once connected only
    the rescan button (⟳) scans."""
    options = (
        _scan_options(current_ssid)
        if not wifi.radio.connected
        else _current_options(current_ssid)
    )
    return f"""<label for="ssid">Network</label>
<div class="pw-wrap">
<select id="ssid" name="ssid">{options}</select>
<button type="button" class="pw-toggle" id="ssid_rescan" title="Rescan for networks" aria-label="Rescan for networks">&#x21bb;</button>
</div>
<input type="text" id="ssid_manual" placeholder="Network name" value="" style="display:none;margin-top:6px">
<script>
(function() {{
    var _ssid = document.getElementById("ssid");
    var _manual = document.getElementById("ssid_manual");
    var _rescanBtn = document.getElementById("ssid_rescan");
    function _sendSSID(v, ch) {{
        fetch("/system/wifi/ssid?v=" + encodeURIComponent(v) + "&channel=" + (ch || ""), {{ method: "POST" }});
    }}
    function _applySelection(focusManual) {{
        var opt = _ssid.options[_ssid.selectedIndex];
        if (opt.value === "__manual__") {{
            _manual.style.display = "block";
            // only steal focus on "change" -- "click" also fires on reopen and would block re-selecting
            if (focusManual) _manual.focus();
            return;
        }}
        _manual.style.display = "none";
        if (!opt.value) return;
        _sendSSID(opt.value, opt.getAttribute("data-ch") || "");
    }}
    _ssid.addEventListener("change", function() {{ _applySelection(true); }});
    _ssid.addEventListener("click", function() {{ _applySelection(false); }});
    _manual.addEventListener("blur", function() {{
        if (_manual.value) _sendSSID(_manual.value, "");
    }});
    _rescanBtn.addEventListener("click", function() {{
        var current = _ssid.options[_ssid.selectedIndex].value;
        if (current === "__manual__") current = _manual.value;
        _rescanBtn.disabled = true;
        _rescanBtn.classList.add("spinning");
        fetch("/system/wifi/scan?current=" + encodeURIComponent(current))
            .then(function(r) {{ return r.text(); }})
            .then(function(html) {{
                _ssid.innerHTML = html;
                _applySelection(false);
            }})
            .finally(function() {{
                _rescanBtn.disabled = false;
                _rescanBtn.classList.remove("spinning");
            }});
    }});
    if (_ssid.options[_ssid.selectedIndex].value !== "__manual__") _applySelection(false);
}})();
</script>
<label for="password">Password</label>
{web_components.password_field("password", "password", "Enter password")}
<script>
document.getElementById("password").addEventListener("blur", function(e) {{
    var p = e.target.value;
    if (!p) return;   // left empty: the stored password stays (an empty one was stored before)
    fetch("/system/wifi/password?v=" + encodeURIComponent(p), {{ method: "POST" }});
}});
</script>"""


def status_banner():
    """Last STATUS error on its own, for pages that don't show the full config_card()."""
    wifi_error = str(STATUS)
    return f'<p class="error-msg">{wifi_error}</p>' if wifi_error else ""


def config_card():
    """Full WiFi card (picker, power, channel, connect, error) shared by home and /system/settings."""
    try:
        power = int(float(settings.get("wifi_power", 9)))
    except:
        power = 9
    try:
        channel = int(settings.get("channel", 0))
    except:
        channel = 0
    channel_label = "Auto" if channel == 0 else str(channel)
    error_html = status_banner()
    return f"""<div class="card"><div class="section-title">WiFi</div>
{credentials_fields(settings.get("ssid", ""))}
<label for="wifi_power">WiFi Power</label>
<div class="range-wrap">
<input type="range" id="wifi_power" min="7" max="20" step="1" value="{power}" oninput="document.getElementById('v_wifi_power').textContent=this.value" onchange="fetch('/system/wifi/power?v='+this.value,{{method:'POST'}})">
<span class="range-val" id="v_wifi_power">{power}</span>
</div>
<label for="channel">Channel</label>
<div class="range-wrap">
<input type="range" id="channel" min="0" max="13" step="1" value="{channel}" title="0 = auto-detect" oninput="var v=parseInt(this.value);document.getElementById('v_channel').textContent=v===0?'Auto':v;" onchange="fetch('/system/wifi/ssid?channel='+this.value,{{method:'POST'}})">
<span class="range-val" id="v_channel">{channel_label}</span>
</div>
<div style="font-size:.75rem;color:var(--muted);margin-top:3px">2.4GHz only &mdash; valid channels are 1&ndash;13 (1&ndash;11 in North America). Leave on Auto unless you're connecting to a hidden network or want a faster reconnect by skipping the scan.</div>
<button class="btn btn-full" style="margin-top:10px" onclick="fetch('/system/wifi/connect').then(function(){{location.reload()}})">{web_components.icon("wifi")}Connect</button>
{error_html}
</div>"""


def setup_content():
    wifi_error = str(STATUS)
    error_html = f'<p class="error-msg">{wifi_error}</p>' if wifi_error else ""
    return f"""<div class="logo">
    <h1>WiFi Setup</h1>
    <p>Connect to a wireless network</p>
</div>
<div class="card">
    <p><strong>Before you press Connect:</strong> the device will leave its own network ({macid}) and join yours. Your phone will disconnect from it. Reconnect your phone to your home Wi-Fi, then open the address shown on the device's screen.</p>
    {credentials_fields(settings.get("ssid", ""))}
    <button class="btn btn-full" onclick="fetch('/system/wifi/connect').then(function(){{location.reload()}})">{web_components.icon("wifi")}Connect</button>
    {error_html}
</div>"""


def setup_page(title="WiFi Setup"):
    # Convenience for the common case: an app that already uses
    # web_interface's header()/footer() can just return wlan.setup_page().
    return (
        200,
        {},
        web_interface.header(title, app=True)
        + setup_content()
        + web_interface.footer(),
    )


@ampule.route("/system/wifi/scan", method="GET")
def _scan(request):
    current = ampule.url_decoder(request.params.get("current", ""))
    options = _scan_options(current, rescan=True)
    return (200, {}, options)


@ampule.route("/system/wifi/ssid", method="POST")
def _set_ssid(request):
    if request.params and "v" in request.params:
        settings["ssid"] = ampule.url_decoder(request.params["v"])
    if request.params and "channel" in request.params:
        try:
            settings["channel"] = int(request.params["channel"])
        except:
            pass
    return (200, {}, "")


@ampule.route("/system/wifi/power", method="POST")
def _set_power(request):
    if request.params and "v" in request.params:
        settings["wifi_power"] = float(request.params["v"])
        wifi.radio.tx_power = settings["wifi_power"]
    return (200, {}, "")


@ampule.route("/system/wifi/password", method="POST")
def _set_password(request):
    if request.params and "v" in request.params:
        settings["password"] = ampule.url_decoder(request.params["v"])
    return (200, {}, "")


@ampule.route("/system/wifi/ap_toggle", method="GET")
def _ap_toggle(request):
    settings["keep_setup_network"] = 0 if keep_setup_network() else 1
    savesettings(settings)
    if wifi.radio.connected:
        if keep_setup_network() and not wifi.radio.ap_active:
            start_hotspot()
        elif not keep_setup_network() and wifi.radio.ap_active:
            try: wifi.radio.stop_ap()
            except Exception as e: print("stop_ap:", e)
    return (302, {"Location": "/system/settings"}, "")


@ampule.route("/system/wifi/connect", method="GET")
def _connect(_):
    connect_to_network(save=True)
    render_home_screen()
    return (200, {}, """<meta http-equiv="refresh" content="0; url=../" />""")
