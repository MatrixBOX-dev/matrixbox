from __main__ import *
import digitalio, board, sys, time, microcontroller, load_settings
def time_button():
    return 1 - button.value

_btn_state = 0  # 0=IDLE, 1=WAIT_DEBOUNCE, 2=WAIT_LONG, 3=WAIT_RELEASE, 4=CONFIRM_RELEASE
_btn_time = 0
_release_time = 0
_long_threshold = 0.8  # seconds held before counted as long press
_noise_threshold = 0.04  # presses shorter than this are treated as noise

# While an app runs, the system decides what the button does, also in an app that never looks at it
# (system 1.059). poll() runs after every ampule.listen() (patches.py) and reads the button too.
#   short press: the display goes off and on. The app is not told, unless it has a display switch
#                of its own (load_settings.led_hook: Departures); then it does the switching.
#   hold:        the app is told (2) and load_settings.app_running is False. An app that is still
#                running LEAVE_S later is ended with SystemExit, out of its next listen() or check;
#                one that catches that too is ended by a restart of the board, RESTART_S after it.
LEAVE_S = 3
RESTART_S = 8
_pending = 0        # a press seen by poll() that the app has not asked for yet
_pending_at = 0
_leave_at = None    # when an app that was told to leave is ended
_leave_n = 0        # how often it has come by since then

def _in_app():
    return getattr(load_settings, "in_app", False)

def _toggle():
    try: sys.modules["web_interface"]._led_toggle()      # the same switch as on the web page
    except Exception as e: print("button led:", e)

def _event(strict):
    # Reads the button, does the system's part, returns what the app is to be told.
    global _leave_at, _leave_n
    b = _read_button(strict)
    if b:
        # During the off hours of the display schedule (lib/screen_schedule.py) a press only
        # switches the display on.
        try:
            s = sys.modules.get("screen_schedule")
            if s and s.wake(): return 0
        except Exception as e: print("schedule:", e)
    if b and _in_app():
        if b == 2:
            load_settings.app_running = False
            _leave_at = time.monotonic() + LEAVE_S
            _leave_n = 0
        elif not load_settings.led_hook:
            _toggle()
            return 0
    return b

def _end_app():
    # Ends an app that has not left by itself after a hold.
    global _leave_n
    if _leave_at is None: return
    _leave_n += 1
    late = time.monotonic() - _leave_at
    if late < 0 or _leave_n < 3: return
    if late > RESTART_S and not time_button():     # (a button still down at start unlocks the drive)
        try: load_settings.log_error("An app did not close when the button was held: the board restarted")
        except Exception: pass
        microcontroller.reset()
    print("Button: the app is ended by the system")
    raise SystemExit

def app_done():
    """main.py, when an app has ended: nothing of it is left for the next one."""
    global _pending, _leave_at
    _pending = 0
    _leave_at = None

def check_if_button_pressed(strict=True):
    # 0 nothing, 1 a short press (start screen, and apps with led_hook), 2 a hold
    global _pending
    b = _event(strict)
    if _in_app():
        if _pending:
            if not b: b = _pending
            _pending = 0
        if not b: _end_app()
    return b

def poll():
    """After every ampule.listen() (patches.py): the button works in an app that does not read it."""
    global _pending, _pending_at
    if not _in_app(): return
    b = _event(True)
    now = time.monotonic()
    if b and _pending != 2:
        _pending = b
        _pending_at = now
    elif _pending == 1 and now - _pending_at > 1:   # the app does not ask: the system switches
        _pending = 0
        _toggle()
    if load_settings.led_off:                        # an app that lights the panel itself
        try:
            import load_screen
            if load_screen.display.brightness: sys.modules["screen_schedule"].panel()
        except Exception as e: print("button panel:", e)
    if not b: _end_app()

def _read_button(strict=True):
    global _btn_state, _btn_time, _release_time
    if settings.get("enable_button", 1) == 0:
        return 0
    now = time.monotonic()
    pressed = time_button()

    if _btn_state == 0:
        if pressed:
            _btn_time = now
            _btn_state = 1
        return 0

    if _btn_state == 1:  # noise filter on press
        if strict and now - _btn_time < _noise_threshold:
            return 0  # too short — wait
        if not pressed:
            _btn_state = 0  # gone within noise window — discard
            return 0
        _btn_state = 2  # held long enough to be real — proceed
        return 0

    if _btn_state == 2:  # waiting for long threshold
        if now - _btn_time >= _long_threshold:
            _btn_state = 3
            return 2
        if not pressed:
            # don't immediately fire - debounce the release too
            _release_time = now
            _btn_state = 4
        return 0

    if _btn_state == 3:  # wait for release after long press
        if not pressed:
            _btn_state = 0
        return 0

    if _btn_state == 4:  # confirm release (debounce)
        if pressed:
            _btn_state = 2  # bounce - still holding
            return 0
        if now - _release_time >= debounce_delay:
            _btn_state = 0
            return 1
        return 0

    return 0
    
    

if "S2" in os.uname().machine:  # Träskylt:
    use_pin = board.IO14
    if "16" in os.listdir(): use_pin = board.IO16
    button = digitalio.DigitalInOut(use_pin)
elif "N16" in os.uname().machine: button = digitalio.DigitalInOut(board.GPIO4)

else: button = digitalio.DigitalInOut(board.RX) # RX-pinnen för ena
button.direction = digitalio.Direction.INPUT
button.pull = digitalio.Pull.UP

if "S2" in os.uname().machine:  gbutton = digitalio.DigitalInOut(board.IO17) # Träskylt:
elif "N16" in os.uname().machine: gbutton = digitalio.DigitalInOut(board.GPIO5)
else: gbutton = digitalio.DigitalInOut(board.TX) # TX-pinnena för andra
gbutton.direction = digitalio.Direction.INPUT
gbutton.pull = digitalio.Pull.DOWN

last_button_state = False

button_delay = 15000
debounce_delay = 0.2
short_button = 100
long_button = 20000
if settings["width"] == 192 or settings["height"] == 64:
    short_button = 1000
    long_button = 2000
