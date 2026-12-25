
























import json, time
import wifi

try:
 import _bleio
except ImportError:
 _bleio = None

_NUS = "6E400001-B5A3-F393-E0A9-E50E24DCCA9E"
_RX  = "6E400002-B5A3-F393-E0A9-E50E24DCCA9E"
_TX  = "6E400003-B5A3-F393-E0A9-E50E24DCCA9E"
_MAX_LINE = 1024

_s = None
_line = b""
_checked = 0
_shown = False
_heard = 0
_FIRST = 20

_talked = False
_IDLE = 180

failed = ""
_wifi_ok = False


def _settings():
 import __main__
 return __main__.settings


def wanted():


 try:
  import __main__
  if __main__.setup_open: return True
 except Exception: pass
 try:
  if int(_settings().get("ble_setup", 0)): return True
 except Exception: pass
 return not wifi.radio.connected


def _name():
 try:
  import __main__
  tail = str(__main__.macid)[len("matrixbox-"):]
 except Exception:
  tail = ""
 return "MatrixBOX-" + tail


def _make():
 global _s, failed
 if _s is not None: return True
 if _bleio is None:
  failed = "no Bluetooth in this CircuitPython build"
  return False
 try:
  B = _bleio; C = B.Characteristic
  if not B.adapter.enabled: B.adapter.enabled = True
  svc = B.Service(B.UUID(_NUS))
  rx = C.add_to_service(svc, B.UUID(_RX), properties=C.WRITE | C.WRITE_NO_RESPONSE,
read_perm=B.Attribute.NO_ACCESS, write_perm=B.Attribute.OPEN,
max_length=244, fixed_length=False)
  tx = C.add_to_service(svc, B.UUID(_TX), properties=C.NOTIFY | C.READ,
read_perm=B.Attribute.OPEN, write_perm=B.Attribute.NO_ACCESS,
max_length=244, fixed_length=False)
  name = _name()
  B.adapter.name = name
  uuid_le = bytes(reversed(bytes.fromhex(_NUS.replace("-", ""))))
  _s = {"svc": svc,


"rx": B.CharacteristicBuffer(rx, timeout=0.05, buffer_size=1024),
"tx": B.PacketBuffer(tx, buffer_size=4, max_packet_size=244),
"adv": bytes([2, 1, 6, 17, 7]) + uuid_le,
"sr": bytes([len(name) + 1, 9]) + name.encode()}
  return True
 except Exception as e:
  failed = str(e)
  print("ble_setup:", e)
  return False


def stop():

 if _bleio is None or _s is None: return
 global _shown
 _shown = False
 try:
  a = _bleio.adapter
  if a.advertising: a.stop_advertising()
  for c in a.connections: c.disconnect()
 except Exception as e:
  print("ble_setup stop:", e)


def connected():


 try: return _s is not None and _bleio.adapter.connected
 except Exception: return False


def _screen(on):


 global _shown
 if on == _shown: return
 _shown = on
 if on:
  _status("Bluetooth paired", "blue")
  return
 try:
  import __main__
  __main__.render_home_screen()
 except Exception as e:
  print("ble_setup screen:", e)


def _status(text, color="white"):


 if not _shown: return
 try:
  import __main__, load_screen
  load_screen.window.fill(0)
  load_screen.line_window = []
  __main__.pprint("Setup", line=0, color="brightwhite", _refresh=False)
  __main__.pprint(text, line=-1, color=color)
 except Exception as e:
  print("ble_setup screen:", e)


def _send(obj):
 data = (json.dumps(obj) + "\n").encode()
 tx = _s["tx"]
 try:
  size = tx.outgoing_packet_length
 except Exception:
  return
 for i in range(0, len(data), size):
  try: tx.write(data[i:i + size])
  except Exception as e:
   print("ble_setup send:", e)
   return


def _info():
 s = _settings()
 try:
  w, h = int(s.get("width", 0)), int(s.get("height", 0))
  size = {(64, 32): "XS", (128, 32): "X", (192, 32): "XL", (128, 64): "2X"}.get((w, h)) or "%dx%d" % (w, h)
 except Exception:
  size = ""
 con = bool(wifi.radio.connected)
 return {"ok": True, "name": _name(), "size": size, "connected": con,
"ssid": str(s.get("ssid", "")) if con else "",
"ip": str(wifi.radio.ipv4_address) if con else "", "host": _host()}


def _host():

 try:
  import wlan
  return wlan.host_name()
 except Exception:
  return ""


def _scan():
 best = {}
 try:
  for n in wifi.radio.start_scanning_networks(start_channel=1, stop_channel=14):
   if not n.ssid: continue
   if n.ssid not in best or n.rssi > best[n.ssid]["rssi"]:
    is_open = False
    try: is_open = wifi.AuthMode.OPEN in n.authmode and len(n.authmode) == 1
    except Exception: pass
    best[n.ssid] = {"ssid": n.ssid, "rssi": n.rssi, "ch": n.channel, "open": is_open}
 finally:
  wifi.radio.stop_scanning_networks()
 nets = sorted(best.values(), key=lambda n: -n["rssi"])[:12]
 return {"ok": True, "networks": nets}


def _wifi(cmd):
 global _wifi_ok
 import __main__, wlan
 s = _settings()
 ssid = str(cmd.get("ssid", "")); password = str(cmd.get("password", ""))
 if not ssid: return {"ok": False, "error": "No network name"}
 old = (s.get("ssid"), s.get("password"), s.get("channel", 0))
 was_connected = bool(wifi.radio.connected)
 _send({"status": "connecting", "ssid": ssid})
 _status("Connecting WiFi...")
 s["ssid"] = ssid; s["password"] = password; s["channel"] = 0
 try:
  if was_connected: wifi.radio.stop_station()
 except Exception as e: print("ble_setup:", e)
 wlan.connect_to_network(timeout=12, silent=True, save=True)
 if wifi.radio.connected:


  _wifi_ok = True
  answer = {"ok": True, "ssid": ssid, "ip": str(wifi.radio.ipv4_address), "host": _host()}
  if cmd.get("pair"):
   p = _pair({"name": cmd.get("pair")})
   if p.get("ok"): answer.update(token=p["token"], id=p["id"])
  _send(answer)
  _status("WiFi connected", "green")
  time.sleep(2)
  return None
 error = wlan.STATUS or "Could not connect"


 if "distance" in str(error).lower() or "unknown failure" in str(error).lower():
  error = "Wrong password, or the board is too far from the router"

 s["ssid"], s["password"], s["channel"] = old
 if was_connected:
  wlan.connect_to_network(timeout=12, silent=True)
 _status("WiFi failed", "red")
 return {"ok": False, "error": str(error), "restored": bool(wifi.radio.connected)}


def _pair(cmd):
 import __main__
 if not (_wifi_ok or getattr(__main__, "setup_open", False)):
  return {"ok": False, "error": "Set the WiFi first, or pair with the code on the display"}
 import app_settings
 try:
  p = app_settings.add_phone(cmd.get("name"))
 except OSError:
  return {"ok": False, "error": "The board could not save (its drive is read-only)"}
 return {"ok": True, "token": p["token"], "id": p["id"]}


def _handle(raw):
 try:
  cmd = json.loads(raw)
  c = cmd.get("cmd")
  if c == "info": return _info()
  if c == "scan": return _scan()
  if c == "wifi": return _wifi(cmd)
  if c == "pair": return _pair(cmd)
  return {"ok": False, "error": "Unknown command"}
 except Exception as e:
  return {"ok": False, "error": str(e)}


def poll():
 global _line, _checked, _heard, _talked, _wifi_ok
 if _bleio is None or failed: return
 a = _bleio.adapter
 try:
  if not a.connected:
   now = time.monotonic()
   if now < _checked + 1 and not _shown: return
   _checked = now
   _line = b""; _heard = 0; _talked = False; _wifi_ok = False
   _screen(False)
   if _s is not None: _s["rx"].reset_input_buffer()
   want = wanted()
   if want and not a.advertising:
    if _make(): a.start_advertising(_s["adv"], scan_response=_s["sr"], connectable=True, interval=0.1)
   elif not want and _s is not None and a.advertising:
    a.stop_advertising()
   return
  if _s is None: return
  _screen(True)
  rx = _s["rx"]
  now = time.monotonic()
  if not _heard: _heard = now
  if not rx.in_waiting:
   if now > _heard + (_IDLE if _talked else _FIRST):
    for c in a.connections: c.disconnect()
   return
  while rx.in_waiting:
   _line += rx.read(rx.in_waiting)
   if len(_line) > _MAX_LINE: _line = b""
   while b"\n" in _line:
    raw, _line = _line.split(b"\n", 1)
    if raw.strip():
     answer = _handle(raw)
     if answer is not None: _send(answer)
  _heard = time.monotonic(); _talked = True
 except Exception as e:
  print("ble_setup poll:", e)
