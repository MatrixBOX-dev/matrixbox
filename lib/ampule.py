# Ampule --> https://github.com/deckerego/ampule
import gc
import io
import re
import time
from errno import EAGAIN, ECONNRESET

BUFFER_SIZE = 1024*8
_recv_buffer = bytearray(BUFFER_SIZE)
_recv_view = memoryview(_recv_buffer)   # slices of this do not copy
routes = []
system_routes = []
variable_re = re.compile("^<([a-zA-Z]+)>$")

# listen() runs every loop iteration in every context (home + apps), so
# timing entry-to-entry here captures full iteration cost from one place.
_last_loop_ts = None
_loop_ms = 0

def loop_time_ms():
    return round(_loop_ms, 1)

def url_decoder(s):
    """Decode a www-form-urlencoded string ('+' -> space, %XX -> byte).

    Request.params values are left raw (see __parse_params below), so any
    route handler that needs free-text input (query values that may contain
    spaces, punctuation, or non-ASCII) should decode it with this first.
    """
    out = bytearray()
    s = s.replace("+", " ")
    i = 0
    while i < len(s):
        c = s[i]
        if c == "%" and i + 2 < len(s):
            try:
                out.append(int(s[i + 1:i + 3], 16))
                i += 3
                continue
            except ValueError:
                pass
        out.extend(c.encode("utf-8"))
        i += 1
    try:
        return bytes(out).decode("utf-8")
    except UnicodeError:
        return s

def parse_qs(body):
    """Parse an application/x-www-form-urlencoded body into a dict.

    Both keys and values are decoded with url_decoder(). For a repeated
    key, the last occurrence wins -- this matches web_components.checkbox()'s
    zero_fallback pattern, where a checked box's own "1" is placed after its
    always-present hidden "0" in form/DOM order, so FormData submits
    "field=0&field=1" when checked and only "field=0" when unchecked.
    """
    params = {}
    if not body:
        return params
    for pair in body.split("&"):
        if not pair:
            continue
        key, sep, value = pair.partition("=")
        key = url_decoder(key)
        if sep:
            value = url_decoder(value)
        params[key] = value
    return params

class Request:
    def __init__(self, method, full_path):
        self.method = method
        self.path = full_path.split("?")[0]
        self.params = Request.__parse_params(full_path)
        self.headers = {}
        self.body = None

    @staticmethod
    def __parse_params(path):
        query_string = path.split("?")[1] if "?" in path else ""
        param_list = query_string.split("&")
        params = {}
        for param in param_list:
            key_val = param.split("=")
            if len(key_val) == 2:
                params[key_val[0]] = key_val[1]
        return params


def __parse_headers(reader):
    headers = {}
    for line in reader:
        if line == b'\r\n': break
        title, content = str(line, "utf-8").split(":", 1)
        headers[title.strip().lower()] = content.strip()
    return headers

def __parse_body(reader, headers):
    cl = int(headers.get('content-length', 0))
    if cl > 0:
        data = reader.read(cl)
    else:
        data = reader.read()
    return str(data, "utf-8") if data else ""

def __read_request(client):
    message = bytearray()
    hdr_end = -1
    content_length = 0
    last_data = time.monotonic()

    while time.monotonic() - last_data < 2.0:
        try:
            num_received = client.recv_into(_recv_buffer)
            if num_received == 0:
                break
            # Cut the packet at its first NUL byte. One C-level search instead of a
            # Python loop over every received byte (up to 8 KB per recv).
            nul = _recv_buffer.find(b'\x00', 0, num_received)
            if nul >= 0:
                num_received = nul
            if num_received > 0:
                message.extend(_recv_view[:num_received])
                last_data = time.monotonic()
            if hdr_end < 0:
                hdr_end = message.find(b'\r\n\r\n')
                if hdr_end >= 0:
                    for line in str(message[:hdr_end], 'utf-8').split('\r\n'):
                        if line.lower().startswith('content-length:'):
                            content_length = int(line.split(':', 1)[1].strip())
                            break
            if hdr_end >= 0 and len(message) - (hdr_end + 4) >= content_length:
                break
        except OSError as error:
            if error.errno == EAGAIN:
                time.sleep(0.01)
                continue
            break

    if not message:
        return None

    reader = io.BytesIO(message)
    line = str(reader.readline(), "utf-8")
    parts = line.rstrip("\r\n").split(None, 2)
    if len(parts) < 3:
        return None
    (method, full_path, _) = parts

    request = Request(method, full_path)
    request.headers = __parse_headers(reader)
    request.body = __parse_body(reader, request.headers)

    return request

# A board whose LEDs take their power through the controller (the power check found it
# "limited", lib/power_guard.py) loses power when it sends a big page with the LEDs lit:
# measured on a 2X, Departures' settings page (84 KB, 4 to 5 seconds of sending) cut the
# power at WiFi power 17 and 18, with the screen dimmed by the power guard; with the panel
# off the same page went through. So on those boards only, the panel is off while a big
# answer is sent. Small answers (the terminal, the status polls) never cut the power.
TIDY_OVER = 16384       # answers over this many bytes are followed by a tidy-up of the memory (see listen)
BLANK_OVER = 8192       # answers over this many bytes are sent with the panel off
BLANK_AFTER_S = 0.3     # the radio still sends what is buffered when send() returns

def _panel_off(size):
    """Turns the LED panel off for a big answer on a power-limited board. Returns what to
    hand to _panel_on(), or None when nothing was turned off."""
    if size <= BLANK_OVER: return None
    try:
        import sys
        ls = sys.modules.get("load_screen")
        if not ls or not ls._power_budget: return None      # not a power-limited board
        d = ls.display
        was = d.brightness
        if not was: return None                             # off already (a write, the schedule)
        d.brightness = 0
        return (d, was)
    except Exception as e:
        print("ampule: panel off:", e)
        return None

def _panel_on(dark):
    if not dark: return
    try:
        time.sleep(BLANK_AFTER_S)
        dark[0].brightness = dark[1]
    except Exception as e:
        print("ampule: panel on:", e)

def __send_response(client, code, headers, data):
    headers['Access-Control-Allow-Origin'] = '*'
    if "Content-Type" not in headers: headers["Content-Type"] = "text/html; charset=utf-8"   # a route may set its own (the favicon is an SVG image)
    headers["Server"] = "Ampule/0.0.1-alpha (CircuitPython)"
    headers["Connection"] = "close"
    if isinstance(data, str):
        # A big page (Departures' settings page is about 76 KB) needs one free piece of memory of
        # its size; right after an app starts the free memory is in small pieces. Tidy up once.
        try: data = data.encode("utf-8")
        except MemoryError:
            gc.collect()
            data = data.encode("utf-8")
    headers["Content-Length"] = len(data)

    head = ("HTTP/1.0 %i OK\r\n" % code) + "".join("%s: %s\r\n" % (k, v) for k, v in headers.items()) + "\r\n"
    # The head and the page go out one after the other: joined, the page would need a second
    # copy of its size in memory at the same moment.
    dark = _panel_off(len(data))
    try:
        sent = __send_all(client, memoryview(head.encode()))
        sent += __send_all(client, memoryview(data))   # slicing a memoryview does not copy the rest of the page
        return sent + __send_all(client, memoryview(b"\r\n"))
    finally:
        _panel_on(dark)

def __send_all(client, response_view):
    # unreliable sockets on ESP32-S2: see https://github.com/adafruit/circuitpython/issues/4420#issuecomment-814695753
    response_length = len(response_view)
    bytes_sent_total = 0
    if not response_length: return 0
    while True:
        try:
            bytes_sent = client.send(response_view[bytes_sent_total:])
            bytes_sent_total += bytes_sent
            if bytes_sent_total >= response_length:
                return bytes_sent_total
            else:
                continue
        except OSError as e:
            if e.errno == 11:       # EAGAIN: no bytes have been transfered
                time.sleep(0.01)   # short: a full send buffer usually drains within milliseconds
                continue
            else:
                return bytes_sent_total

def __on_request(method, rule, request_handler):
    regex = "^"
    rule_parts = rule.split("/")
    for part in rule_parts:
        # Is this portion of the path a variable?
        var = variable_re.match(part)
        if var:
            # If so, allow any alphanumeric value
            regex += r"([a-zA-Z0-9_-]+)\/"
        else:
            # Otherwise exact match
            regex += part + r"\/"
    regex += "?$"
    routes.append(
        (re.compile(regex), {"method": method, "func": request_handler})
    )
    return request_handler

def __match_route(path, method):
    for matcher, route in system_routes + routes:
        match = matcher.match(path)
        if match and method == route["method"]:
            return (match.groups(), route)
    return None

def listen(socket):
    global _last_loop_ts, _loop_ms
    now = time.monotonic_ns()
    if _last_loop_ts is not None:
        elapsed_ms = (now - _last_loop_ts) / 1_000_000
        _loop_ms = elapsed_ms if _loop_ms == 0 else _loop_ms * 0.8 + elapsed_ms * 0.2
    _last_loop_ts = now

    try:
        client, _ = socket.accept()
    except OSError as e:
        if e.errno == EAGAIN: 
            #time.sleep(0.1)
            return
        if e.errno == ECONNRESET: return
        #print("OS Error with socket:", e)
        raise e

    request = None
    try:
        request = __read_request(client)
        if request is None:
            return
        # garbage from earlier work is cleared before the request runs (CircuitPython only collects when it runs out)
        #gc.collect() # This had to be commented out in order to keep the main LOOP tight. Enabling it fixes the RAM overhead. A solution is needed.
        match = __match_route(request.path, request.method)
        if match:
            args, route = match
            try:
                status, headers, body = route["func"](request, *args)
            except MemoryError:
                # Only a plain page load is tried again: a request that changes something might
                # already have changed it.
                if request.method != "GET" or request.params: raise
                gc.collect()
                status, headers, body = route["func"](request, *args)
            big = isinstance(body, (str, bytes)) and len(body) > TIDY_OVER
            if isinstance(body, str):
                # The text of the page is let go as soon as its bytes are made: both are the
                # size of the page, and the text was kept here until the page was sent.
                try: body = body.encode("utf-8")
                except MemoryError:
                    gc.collect()
                    body = body.encode("utf-8")
            __send_response(client, status, headers, body)
            if big:
                # After a big page the memory is tidied at once (since system 1.100). Building
                # it can make Python take a second block of memory, which leaves too little
                # for secure connections (https); a tidy-up right away gives that block back
                # before anything that stays is made in it. (About 0.2 s, after big pages only.)
                body = request = None
                gc.collect()
        else:
            #__send_response(client, 404, {}, "Not found") # 2026-09-06 Trying to fix web-UI bug 
            #__send_response(client, 200, {}, """<meta http-equiv="refresh" content="0; url=../" />""")
            __send_response(client, 302, {"Location": "/"}, "")
    except BaseException as e:
        print("Error with request:", e)
        try:
            gc.collect()
            body = _error_page(e, request is not None and request.method == "GET" and not request.params)
            __send_response(client, 500, {}, body)
        except:
            pass
    finally:
        client.close()

_ERROR_PAGE = ('<!DOCTYPE html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
               '%s<title>MatrixBOX</title><style>body{margin:0;min-height:100vh;display:flex;align-items:center;justify-content:center;'
               'background:#141414;color:#eee;font:16px/1.5 system-ui,-apple-system,sans-serif}div{max-width:420px;padding:24px}'
               'h1{font-size:20px;margin:0 0 8px}p{margin:0 0 10px;color:#bbb}a{color:#f39200}small{color:#777}a.b{display:inline-block;margin-top:14px;padding:10px 22px;border-radius:10px;background:#f39200;color:#141414;font-weight:700;text-decoration:none}</style></head>'
               # the button asks for /exit: it closes the running app (which may be what fails) and opens the start page
               '<body><div><h1>%s</h1>%s<p><a class="b" href="/exit">Return to main page</a></p></div></body></html>')

def _error_page(e, retry):
    """The page a request gets when it failed on the board (kept small: memory may be short)."""
    if isinstance(e, MemoryError):
        # Free memory comes back by itself: the page reloads a moment later.
        return _ERROR_PAGE % ('<meta http-equiv="refresh" content="3">' if retry else "",
                              "One moment",
                              "<p>The board was short of memory for this page" + (" and tries again in a few seconds." if retry else ". Try again in a few seconds.") + "</p>")
    why = str(e).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")[:200]
    return _ERROR_PAGE % ("", "Something went wrong",
                          "<p>The board could not show this page. Reload it.</p>"
                          "<p>If it keeps happening, restart the board. If that does not help, install the firmware again: "
                          "<a href='https://matrixbox.app/pages/setup#flash'>matrixbox.app/pages/setup</a></p>"
                          "<small>" + type(e).__name__ + (": " + why if why else "") + "</small>")

def route(rule, method='GET'):
    """Anything under /system/... is also promoted to system_route"""
    def decorator(func):
        __on_request(method, rule, func)
        if rule.startswith("/system/"):
            promote_to_system_route(rule)
        return func
    return decorator

def promote_to_system_route(path):
    """Move every already-registered route at `path` (every method on it)
    from `routes` into `system_routes`."""
    for r in list(routes):
        if r[0].match(path):
            system_routes.append(r)
            routes.remove(r)
