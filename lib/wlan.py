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










































STATUS = ""

def keep_setup_network():
 return bool(int(settings.get("keep_setup_network", 1)))


_ap_check = 0

def close_setup_network(setup_open=False):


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

 try:
  return bool(wifi.radio.ap_active and len(wifi.radio.stations_ap) > 0)
 except Exception:
  return False


_SETUP_PAUSE_SECONDS = 300
_joined_since = None
_opened_since = None


def setup_opened():
 global _opened_since
 _opened_since = time.monotonic()


def retries_paused(setup_open=False):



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


 global STATUS

 if silent and wifi.radio.connected:
  start_mdns()
  return time.monotonic()

 STATUS = ""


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


   settings["keep_setup_network"] = 0
   try:
    if wifi.radio.ap_active and not ap_clients(): wifi.radio.stop_ap()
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
  if not silent:
   load_settings.notify("WiFi " + str(settings.get("ssid", "")) + ": " + STATUS, "error")
  load_settings.log_error("WiFi " + str(settings.get("ssid", "")) + ": " + STATUS)

 start_mdns()
 return time.monotonic()


_mdns = None
_name = ""


def host_name():


 return _name or str(macid).lower()


def name_changed():

 return bool(_name) and _name != str(macid).lower()


def board_id():


 try:
  return "".join("%02x" % b for b in wifi.radio.mac_address)
 except Exception:
  return ""


NAME_FILE = "/hostname.txt"


def _long_kept(bid):


 try:
  with open(NAME_FILE) as f: n = f.read().strip().lower()
  return n if bid and n == "matrixbox-" + bid[-6:] else ""
 except Exception:
  return ""


def _keep_long(name):
 try:
  with open(NAME_FILE, "w") as f: f.write(name)
 except Exception as e:
  print("mdns name not kept:", e)


def start_mdns():



 global _mdns, _name
 if _mdns is not None or not wifi.radio.connected:
  return
 try:
  import mdns
  s = mdns.Server(wifi.radio)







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
  except TypeError:
   s.advertise_service(service_type="_matrixbox", protocol="_tcp", port=80)
  _mdns = s
 except Exception as e:
  print("mdns:", e)
  _mdns = False


_alt = [0, False]


def home_tick():





 now = time.monotonic()
 if now < _alt[0] + 3:
  return
 try:
  import __main__
  if load_settings.app_running or getattr(__main__, "setup_open", False):
   return
  a = __import__("sys").modules.get("app_settings")
  if a and a._pair.get("code"):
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

 try:
  import sys
  b = sys.modules.get("ble_setup")
  return bool(b and b._bleio is not None and not b.failed and b.wanted())
 except Exception as e:
  print("bluetooth on:", e)
  return False


def _row(label, value, line):



 pprint(label, line=line, _refresh=False)
 pprint(" " * load_screen.strlen(label) + value, line=line, color="brightwhite", clear=False, _clearscreen=False)


def _text_width():

 width = load_screen.display.width
 if _code_fits_beside_text():
  width = max(_SETUP_TEXT_WIDTH, width - _code_side())
 return width


def _label(label, value):

 wide = load_screen.strlen(label + " " + value) <= _text_width()
 return label + " " if wide else label





_CODE_SIZE = 25

_CODE_FRAME = (
0x1fc007f, 0x1040041, 0x175005d, 0x174005d, 0x174005d, 0x1040041, 0x1fd557f, 0x10000, 0x1df00c4,
0, 0x40000, 0, 0x40000, 0, 0x40000, 0, 0x401f0, 0x10110, 0x1fd0150, 0x1050110, 0x17501f0,
0x1740000, 0x1750000, 0x1050000, 0x1fd0000,
)
_CODE_DIVISOR = (216, 194, 159, 111, 199, 94, 95, 113, 157, 193)


def _multiply(left, right):

 product = 0
 for bit in range(7, -1, -1):
  product = (product << 1) ^ ((product >> 7) * 0x11D)
  if (right >> bit) & 1:
   product ^= left

 return product


def _codewords(text):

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




_dns_socket = None
_dns_buffer = bytearray(512)


def _dns_answer(query, address):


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

  answer += b"\xc0\x0c\x00\x01\x00\x01\x00\x00\x00\x3c\x00\x04"
  answer += bytes([int(part) for part in address.split(".")])

 return answer


def _poll_dns():
 global _dns_socket
 if _dns_socket is None and wifi.radio.ipv4_address_ap:
  try:
   _dns_socket = pool.socket(pool.AF_INET, pool.SOCK_DGRAM)
   _dns_socket.setblocking(False)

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
 except OSError:
  pass


def _close_dns():
 global _dns_socket
 if _dns_socket:
  _dns_socket.close()

 _dns_socket = None


@ampule.route("/hotspot-detect.html", method="GET")
@ampule.route("/generate_204", method="GET")
def _internet_check(request):


 return (200, {}, f'<meta http-equiv="refresh" content="0; url=http://{wifi.radio.ipv4_address_ap}/">')


_SETUP_TEXT_WIDTH = 64
_SETUP_PAGE_SECONDS = 5
_code_rows = None
_code_page = False
_page_since = -60


def _code_side():



 if getattr(load_screen, "_power_budget", None): return 32
 return 32 * max(1, min(load_screen.display.width, load_screen.display.height) // 32)


def _code_fits_beside_text():

 width, height = load_screen.display.width, load_screen.display.height
 side = _code_side()
 return width - side >= _SETUP_TEXT_WIDTH or (width >= _SETUP_TEXT_WIDTH and height - side >= 32)


def _draw_join_code():
 global _code_rows
 if not _code_rows: _code_rows = _make_code(f"WIFI:T:nopass;S:{macid};;".encode())
 window, side = load_screen.window, _code_side()
 scale = side // 32
 left, top = load_screen.display.width - side, load_screen.display.height - side

 bitmaptools.fill_region(window, left + scale - 1, top, left + side, top + side, 2)
 margin = (side - _CODE_SIZE * scale) // 2
 for row, modules in enumerate(_code_rows):
  y = top + margin + row * scale
  for column in range(_CODE_SIZE):
   if (modules >> (24 - column)) & 1:
    x = left + margin + column * scale
    bitmaptools.fill_region(window, x, y, x + scale, y + scale, 0)


def _show_setup_text():




 if _bluetooth_on():
  ip = str(wifi.radio.ipv4_address_ap)


  if load_screen.strlen("WiFi:" + str(macid)) <= _text_width():
   pprint("Setup", line=0, color="orange", _refresh=False)
   _row(_label("WiFi:", str(macid)), str(macid), 1)
  else:
   pprint("WiFi setup", line=0, color="orange", _refresh=False)
   _row("", str(macid), 1)
  _row(_label("IP:", ip), ip, 2)
  pprint("Or Bluetooth:", line=3, _refresh=False)
  return


 pprint("1. Connect to WiFi", line=0, _refresh=False)
 pprint(f"       {macid}", line=1, color="orange", _refresh=False)
 pprint("2. Browse to", line=2, _refresh=False)
 pprint(f"       IP: {wifi.radio.ipv4_address_ap!s}", line=3, color="orange", _refresh=False)


def show_setup_on_led():


 global _code_page, _page_since
 if _code_fits_beside_text():
  _show_setup_text()
  _draw_join_code()
  load_screen.refresh()
  return
 now = time.monotonic()
 elapsed = now - _page_since
 if elapsed >= _SETUP_PAGE_SECONDS:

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



 if _bluetooth_status_shown(): return
 if _code_page: return
 text = "matrixbox.app/bt" if _bluetooth_on() else ""

 pprint(text + " " * (_SETUP_TEXT_WIDTH - load_screen.strlen(text)), line=4, color="brightwhite", _clearscreen=False)


def _bluetooth_status_shown():
 try:
  import sys
  return sys.modules["ble_setup"]._shown
 except Exception:
  return False


def setup_tick(setup_open):


 if not wifi.radio.ap_active or (wifi.radio.connected and not setup_open):
  _close_dns()
  return
 _poll_dns()
 if not setup_open or time.monotonic() - _page_since < _SETUP_PAGE_SECONDS: return
 if _code_fits_beside_text() or _bluetooth_status_shown(): return
 show_setup_on_led()
 show_status_on_led()


def _esc(text):

 return str(text).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace("'", "&#39;").replace('"', "&quot;")


def _current_options(current_ssid=""):

 if current_ssid:
  return (
f"<option value='{_esc(current_ssid)}' selected>{_esc(current_ssid)}</option>"
"<option value='__manual__'>Enter manually&hellip;</option>"
)
 return "<option value='__manual__' selected>Enter manually&hellip;</option>"


_networks = None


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

  networks = "<option value='' selected>Choose network&hellip;</option>" + networks

 networks += "<option value='__manual__'>Enter manually&hellip;</option>"
 return networks


def credentials_fields(current_ssid=""):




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

 wifi_error = str(STATUS)
 return f'<p class="error-msg">{wifi_error}</p>' if wifi_error else ""


def config_card():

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
