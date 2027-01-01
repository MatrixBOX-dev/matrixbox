

try: import finish_update
except Exception as e:
 finish_update = None
 print("finish_update:", e)

try:
 import sys, wifi, socketpool, time, os, json, microcontroller, ampule, gc
 import load_settings
 import digitalio, board
 import adafruit_connection_manager, adafruit_requests
 settings =  load_settings.settings()
 import load_screen
 from load_screen import *
 from check_button import *
 import patches
 import storage
 import mxdraw
except Exception as _cut:

 if finish_update: finish_update.run("the system does not load (" + str(_cut) + ")")
 raise

try:
 if finish_update and finish_update.needed(): finish_update.run()
except Exception as e: print("finish_update:", e)




try:
 import power_guard
 _power = power_guard.startup(load_screen, load_settings.log_error)
 _budget = power_guard.start_budget(_power, load_screen.matrix.width, load_screen.matrix.height)
 if _budget:
  load_screen.set_power_budget(_budget)
  display = load_screen.display
 _top_step = power_guard.top_step(_budget, load_screen.matrix.width, load_screen.matrix.height)
except Exception as e:
 print("power_guard:", e)
 _top_step = 5



try:
 import brightness
 brightness.setup(load_screen, load_settings, settings.get("brightness", 5), _top_step)
 patches.brightness = brightness
except Exception as e:
 print("brightness:", e)




try:
 _to_move = load_settings.apps_to_move()
 if _to_move:
  with patches._Quiet():
   print("Moved into /apps:", load_settings.move_apps_into_folder(_to_move))
except Exception as e:
 print("move apps:", e)


try:
 _old_versions = load_settings.remove_old_system_versions()
 if _old_versions:
  print("Removed old version files:", _old_versions)
except Exception as error:
 print("old version files:", error)






_LOGO_STYLE = 0
_LOGO_GAP = 0
_LOGO_BAND_TOP = 1
_LOGO_BAND_H = 12
_LOGO_DROP = (-9, -5, -2, 0, 1, 0)
_LOGO_STAGGER = 4
_LOGO_SLIDE = 8
_LOGO_FRAME_MS = 36
_LOGO_MATRIX_COLOR = 2
_LOGO_BOX_COLOR = 11
_LOGO_RO_COLOR = 4
_LOGO_UP = 1

def _logo_ink(font, text):

 top, bottom = font["fontheight"], -1
 for ch in text:
  if ch not in font:
   continue
  g = font[ch]
  for h in range(font["fontheight"]):
   bits = g[h + 1]
   if isinstance(bits, int) and bits:
    if h < top: top = h
    if h > bottom: bottom = h
 return top, bottom

def _logo_box_font():
 return load_screen.font_small if _LOGO_STYLE == 1 else load_screen.font_large

def _logo_layout():



 fs, fb = load_screen.font_large, _logo_box_font()
 mat_w = load_screen.strlen("Matrix", fs)
 mat_top, mat_bot = _logo_ink(fs, "Matrix")
 box_top, box_bot = _logo_ink(fb, "BOX")
 ink_h = box_bot - box_top + 1
 box_y = _LOGO_BAND_TOP + (_LOGO_BAND_H - ink_h) // 2 - box_top - _LOGO_UP
 mat_y = box_y + box_bot - mat_bot
 if _LOGO_STYLE == 1:
  x0 = 0
  return (x0, mat_y), (x0 + mat_w, box_y)
 return (0, mat_y), (mat_w + _LOGO_GAP, box_y)

def _logo_box_color():
 return _LOGO_BOX_COLOR

def _logo_dot():


 try:
  if not storage.getmount("/").readonly: return
 except Exception:
  return
 fb = _logo_box_font()
 (mx, my), (bx, by) = _logo_layout()
 px = bx + load_screen.strlen("BOX", fb) + 1
 py = by + _logo_ink(fb, "BOX")[1]
 win = load_screen.window
 if 0 <= px < win.width and 0 <= py < win.height: win[px, py] = _LOGO_RO_COLOR

def _logo_text(text, x, y, font, color):
 mxdraw.text(load_screen.window, text, x, y, color, font)

def _logo_clear():

 win = load_screen.window
 mxdraw.rect(win, 0, 0, win.width, _LOGO_BAND_TOP + _LOGO_BAND_H, 0)

def logo_static():

 _logo_clear()
 (mx, my), (bx, by) = _logo_layout()
 _logo_text("Matrix", mx, my, load_screen.font_large, _LOGO_MATRIX_COLOR)
 _logo_text("BOX", bx, by, _logo_box_font(), _logo_box_color())
 _logo_dot()

show_logo = logo_static

def logo_intro():


 load_screen.window.fill(0)
 fs, fl = load_screen.font_large, _logo_box_font()
 (mx, my), (bx, by) = _logo_layout()
 color = _logo_box_color()
 mat_w = load_screen.strlen("Matrix", fs)
 letters = []
 x = bx
 for ch in "BOX":
  letters.append((ch, x))
  x += fl[ch][0]
 drop_start = _LOGO_SLIDE
 total = drop_start + (len(letters) - 1) * _LOGO_STAGGER + len(_LOGO_DROP)
 logo_static()
 due = time.monotonic_ns()
 for f in range(total):
  _logo_clear()
  if f < _LOGO_SLIDE:
   k = f + 1
   sx = mx + (-mat_w - mx) * (_LOGO_SLIDE - k) // _LOGO_SLIDE
  else:
   sx = mx
  _logo_text("Matrix", sx, my, fs, _LOGO_MATRIX_COLOR)
  for i, (ch, lx) in enumerate(letters):
   step = f - drop_start - i * _LOGO_STAGGER
   if step < 0:
    continue
   dy = _LOGO_DROP[step] if step < len(_LOGO_DROP) else 0
   _logo_text(ch, lx, by + dy, fl, color)
  load_screen.display.refresh()
  if check_if_button_pressed():
   break
  due += _LOGO_FRAME_MS * 1000000
  wait = due - time.monotonic_ns()
  if wait > 0: time.sleep(wait / 1000000000)
 logo_static()


 load_screen.display.refresh()



if sys.implementation.name == "circuitpython" or os.getenv("MATRIXBOX_LOGO_INTRO"):
 logo_intro()
else:
 load_screen.window.fill(0)
 logo_static()
 load_screen.display.refresh()

wifi.radio.tx_power = 9.0
pool = socketpool.SocketPool(wifi.radio)
socket = pool.socket()
socket.setblocking(False)
socket.setsockopt(pool.SOL_SOCKET, pool.SO_REUSEADDR, 1)
socket.bind(('', 80))
socket.listen(5)
socket_timeout = 5





macid = "matrixbox-" + "".join(["%02x" % i for i in wifi.radio.mac_address])[-4:]
ssl_context = adafruit_connection_manager.get_radio_ssl_context(wifi.radio)
requests = adafruit_requests.Session(pool, ssl_context)
screensaver = time.monotonic()





SETUP_ENTRY = "WiFi setup"
setup_open = False


RESTART_ENTRY = "Restart"


UNPAIR_ENTRY = "Unpair all"

def restart_board():
 clearscreen(lines=True)
 logo_static()


 if time_button(): pprint("Release button", line=-1, color="orange", clear=True, _refresh=True)
 _up = time.monotonic()
 while time.monotonic() - _up < 0.5:
  if time_button(): _up = time.monotonic()
  time.sleep(0.02)
 pprint("Restarting...", line=-1, color="orange", clear=True, _refresh=True)
 time.sleep(0.5)
 microcontroller.reset()

def unpair_all():
 try: sys.modules["app_settings"].forget_all()
 except Exception as e: print("unpair:", e)
 clearscreen(lines=True)
 pcenter([("Phones", "brightwhite"), ("unpaired", "orange")])
 time.sleep(2)
 render_home_screen()

def open_setup():
 global setup_open
 setup_open = True
 wlan.setup_opened()
 if not wifi.radio.ap_active: wlan.start_hotspot()
 else: render_home_screen()

def close_setup():
 global setup_open
 setup_open = False
 if wifi.radio.connected and not settings.get("keep_setup_network", 1):
  try: wifi.radio.stop_ap()
  except Exception as e: print(e)
 render_home_screen()

def _menu(setup_first=False):



 m = getattr(load_settings, "installed_apps_list", None)
 if m is None: m = []
 if SETUP_ENTRY not in m:
  m = [a for a in installed_apps() if a != "No apps found"] + [SETUP_ENTRY, RESTART_ENTRY]
  try:
   if sys.modules["app_settings"].has_phones(): m.append(UNPAIR_ENTRY)
  except Exception: pass
  load_settings.installed_apps_list = m
  setup_first = setup_first or not wifi.radio.connected
 if setup_first:
  i = m.index(SETUP_ENTRY)
  m[:] = m[i:] + m[:i]
 return m

@ampule.route("/exit", method="GET")
def webinterface(request):
 load_settings.app_running = False

 return (302, {"Location": "/"}, "")

@ampule.route("/", method="GET")
def webinterface(request):
 if load_settings.app_running:
  return (200, {}, str(exitbutton) + f"""<br> running app {load_settings.app_running}""")
 if request.params:
  if "run" in request.params: load_settings.app_running = request.params["run"]
 return (200, {}, select_app())

def initialize_app():
 global autostart, setup_open
 setup_open = False
 ampule_routes_backup = ampule.routes.copy()
 palette_backup = [load_screen.palette[i] for i in range(12)]

 try:
  clearscreen(lines=True)
  pcenter([(f"{load_settings.app_running}...", "brightwhite")])
  os.chdir(_app_dir(load_settings.app_running))
  try: sys.modules["installer"].drop_staged()
  except Exception: pass

  try: sys.modules["ble_setup"].stop()
  except Exception: pass
  time.sleep(0.5)



  ampule.routes.clear()

  load_settings.in_app = True
  import __init__
 except Exception as e:

  print(f"{e}")
  clearscreen(lines=True)
  pcenter([(f"{load_settings.app_running}...", "brightwhite"), ("Start failed", "white")])
  _why = f"{load_settings.app_running} could not start: {type(e).__name__}: {e}"
  load_settings.notify(_why, "error")

  _at = load_settings.error_place(e)
  load_settings.log_error(_why + (" (at " + _at + ")" if _at else ""))
  time.sleep(2)
  settings["autostart"] = 0
 except BaseException:

  pass
 finally:
  load_settings.in_app = False
  try: sys.modules["check_button"].app_done()
  except Exception as e: print("button:", e)




  init_display(bit_depth=4)

  try: sys.modules["mxdraw"].clear()
  except Exception: pass









  for i, backup in enumerate(palette_backup):
   load_screen.palette[i] = backup
  try: microcontroller.cpu.frequency = 160000000
  except: pass
  autostart = False

  load_settings.wake_hook = None
  load_settings.double_hook = None
  load_settings.led_off = False

  try: sys.modules["app_settings"].hook = None
  except Exception: pass
  ampule.routes = ampule_routes_backup.copy()
  try:
   for codefile in os.listdir():
    try: del sys.modules[codefile.rsplit(".", 1)[0]]
    except: pass
  except: pass
  gc.collect()
  load_screen.display.root_group = load_screen.rf_group
  os.chdir("/")
  if not wifi.radio.connected: _menu(setup_first=True)
  render_home_screen()

  try: screen_schedule.panel()
  except Exception as e: print("panel:", e)



 nxt = getattr(load_settings, "run_next", None)
 load_settings.run_next = None
 return nxt if nxt and nxt in installed_apps() else False

def savesettings(settings):
 print("Saving...")
 clearscreen(True)
 saved = True
 try:


  with open("/settings.txt","w") as f:
   f.write(json.dumps(settings))
 except Exception as e:

  print("Read only!", e)
  saved = False
 clearscreen(False)
 return saved

def _app_dir(app):


 f = getattr(load_settings, "app_dir", None)
 return f(app) if f else app

def installed_apps():
 f = getattr(load_settings, "installed_apps", None)
 if f:
  installed_apps = f()
 else:
  installed_apps = []
  for app in os.listdir("/"):
   if "." in app or app == "LICENSE": continue
   try:
    if "__init__.py" in os.listdir("/" + app): installed_apps.append(app)
   except OSError: pass
 return installed_apps if len(installed_apps) else ["No apps found"]

def _menu_position(m):


 try: return (len(m) - 2 - (UNPAIR_ENTRY in m) - m.index(SETUP_ENTRY)) % len(m)
 except Exception: return 0

def show_first_app():
 m = _menu()

 _dots = getattr(load_screen, "position_dots", None)
 pprint(m[0], line=-1, color="orange", clear=True, _refresh=not _dots)
 if _dots: _dots(_menu_position(m), len(m), _refresh=True)

def render_home_screen():



 clearscreen(lines=True)
 if setup_open and wifi.radio.ap_active:

  load_screen.window.fill(0)
  wlan.show_setup_on_led()
  wlan.show_status_on_led()
  return
 logo_static()
 if wifi.radio.connected:


  _ip = wifi.radio.ipv4_address
  _wifi_address = f"IP: {_ip}" if _ip else "OFFLINE"
 else:
  _wifi_address = "No WiFi"
 pprint(_wifi_address, line=2)

 pprint("Select app:", line=3)
 show_first_app()
def next_program_in_list(run=False):
 m = _menu()
 if run:
  if m[0] == SETUP_ENTRY: open_setup()
  elif m[0] == RESTART_ENTRY: restart_board()
  elif m[0] == UNPAIR_ENTRY: unpair_all()
  else: load_settings.app_running = m[0]
  return
 print(m)
 old = m[0]
 m.append(m.pop(0))

 if not hasattr(load_screen, "roll_line"):
  scroll_line(m[0], color="orange")
  return
 load_screen.position_dots(_menu_position(m), len(m))
 load_screen.roll_line(m[0], old, color="orange")

def check_for_button_next_program():
 global screensaver


 if getattr(load_settings, "restart_pending", False): restart_board()
 if _updater: _updater.tick()
 b = check_if_button_pressed()
 if setup_open:

  if b == 2: close_setup()
  screensaver = time.monotonic()
 elif b == 1: next_program_in_list()
 elif b == 2: next_program_in_list(run=True)
 if load_settings.app_running:
  load_settings.app_running = initialize_app()
  screensaver = time.monotonic()

autostart = settings["autostart"]
screensaver_app = settings.get("screensaver", "starcloud")
wifi.radio.tx_power = float(settings["wifi_power"])



screen_schedule = None
try:
 import screen_schedule
 patches.schedule = screen_schedule
except Exception as e: print("screen_schedule:", e)

try:
 import checkin
 patches.checkin = checkin
except Exception as e: print("checkin:", e)

try:
 from web_interface import *
 import wlan
except Exception as _cut:

 try:
  if finish_update: finish_update.run("the web pages do not load (" + str(_cut) + ")")
 except Exception as e: print("finish_update:", e)
 raise
_pair_poll = None
try:
 import app_settings
 _pair_poll = getattr(app_settings, "poll", None)
except Exception as e: print("app_settings:", e)
_updater = None
try:
 import updater as _updater

 if _updater.busy(): autostart = False
except Exception as e: print("updater:", e)
try: import ble_setup
except Exception as e:
 print("ble_setup:", e)
 ble_setup = None
wlan.connect_to_network()







if not wifi.radio.connected and globals().get("_code"): raise SystemExit

if not wifi.radio.connected and not autostart: setup_open = True

while 1:
 print("Entered main loop")
 while not wifi.radio.connected and not wifi.radio.ap_active:
  check_network_again_timer = time.monotonic()
  wlan.start_hotspot()

 while wifi.radio.ap_active and not wifi.radio.connected:
  ampule.listen(socket)
  wlan.setup_tick(setup_open)
  if ble_setup: ble_setup.poll()
  if autostart:
   print(ampule.listen(socket))
   load_settings.app_running = autostart
  check_for_button_next_program()
  if time.monotonic() > check_network_again_timer + 10 and not (ble_setup and ble_setup.connected()) and not wlan.retries_paused(setup_open):
   print("Attempting... " + str(wifi.radio.tx_power))
   wifi.radio.tx_power += 1
   if wifi.radio.tx_power == 21: wifi.radio.tx_power = 18
   check_network_again_timer = wlan.connect_to_network(timeout=3, silent=True)
   if setup_open: wlan.show_status_on_led()
  if wifi.radio.connected and not settings.get("keep_setup_network", 1): wifi.radio.stop_ap()

 while wifi.radio.connected or wifi.radio.ap_active:
  if wifi.radio.connected: setup_open = False
  settings["wifi_power"] = wifi.radio.tx_power
  if settings.get("keep_setup_network", 1) and not wifi.radio.ap_active: wlan.start_hotspot()
  render_home_screen()
  while wifi.radio.connected:
   if autostart:
    print(ampule.listen(socket))
    load_settings.app_running = autostart
   elif not load_settings.app_running: ampule.listen(socket)
   check_for_button_next_program()
   if ble_setup: ble_setup.poll()
   if _pair_poll: _pair_poll()
   wlan.home_tick()
   wlan.setup_tick(setup_open)
   wlan.close_setup_network(setup_open)

   _inst = sys.modules.get("installer")
   if load_settings.led_off or (_updater and _updater.busy()) or (screen_schedule and screen_schedule.dark()) or (_inst and _inst.staged_busy()):


    screensaver = time.monotonic()

   _saver = (screen_schedule and screen_schedule.app()) or screensaver_app
   if _saver and time.monotonic() > screensaver + 60:
    try: load_settings.app_running = _saver
    except Exception as e: pprint(e)
    screensaver = time.monotonic()



  if not wifi.radio.connected:
   _menu(setup_first=True)
   render_home_screen()
   check_network_again_timer = time.monotonic()
   break
