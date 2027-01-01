from __main__ import *
import digitalio, board, sys, time, microcontroller, supervisor, load_settings

# The board scans the button by itself in the background (keypad) and notes when it went down and up,
# so a press is not missed, and a double press not misread, while an app is busy (a download, a slow
# drawing). All times are supervisor.ticks_ms(); they start over after six days (_diff).
_long_ms = 800      # held this long counts as a hold
_noise_ms = 40      # shorter presses are noise, and so are shorter gaps in a press
_bounce_ms = 60     # a release counts when the button has stayed up this long
_double_ms = 500    # a second press this soon after the first release makes it a double press

_down_at = None     # when the press going on (or just released) began
_up_at = None       # when it was released; None while the button is down
_held = False       # this press has been reported as a hold already
_short_at = None    # a short press that may become a double press: when it was released
_got = []           # what has been pressed and not been asked for yet: 1 short, 2 hold, 3 double

def _diff(a, b): return ((a - b + 0x10000000) & 0x1fffffff) - 0x10000000

def _double_on():
    return getattr(load_settings, "in_app", False) and getattr(load_settings, "double_hook", None) is not None

def _settle():
    # The press is over: what was it?
    global _down_at, _up_at, _held, _short_at
    if _down_at is None or _up_at is None: return
    ms, up, held = _diff(_up_at, _down_at), _up_at, _held
    _down_at = _up_at = None
    _held = False
    if held or ms < _noise_ms: return
    if ms >= _long_ms:
        _short_at = None
        _got.append(2)
    elif _short_at is not None:
        _short_at = None
        _got.append(3)
    elif _double_on(): _short_at = up
    else: _got.append(1)

def _edge(down, t):
    # The button went down or up at the time t.
    global _down_at, _up_at, _short_at
    if not down:
        if _down_at is not None and _up_at is None: _up_at = t
        return
    if _down_at is not None:
        if _up_at is None: return
        if _diff(t, _up_at) < _bounce_ms:       # a bounce: still the same press
            _up_at = None
            return
        _settle()
    if _short_at is not None and _diff(t, _short_at) > _double_ms:
        _short_at = None
        _got.append(1)
    _down_at = t

def _scan():
    # Takes in what the button has done since the last look.
    global _held, _short_at
    if _keys:
        if _keys.events.overflowed:             # (64 changes without a look: start afresh)
            _keys.events.clear()
            _forget()
            _keys.reset()
        while True:
            e = _keys.events.get()
            if not e: break
            _edge(e.pressed, e.timestamp)
    else: _edge(not _pin.value, supervisor.ticks_ms())
    now = supervisor.ticks_ms()
    if _up_at is not None:
        if _diff(now, _up_at) >= _bounce_ms: _settle()
    elif _down_at is not None and not _held and _diff(now, _down_at) >= _long_ms:
        _held = True
        _short_at = None
        _got.append(2)
    if _down_at is None and _short_at is not None and _diff(now, _short_at) > _double_ms:
        _short_at = None
        _got.append(1)

def _forget():
    global _down_at, _up_at, _held, _short_at
    _down_at = _up_at = _short_at = None
    _held = False
    _got.clear()

def time_button():
    # 1 while the button is down
    _scan()
    return 1 if _down_at is not None and _up_at is None else 0

# While an app runs, the system decides what the button does, also in an app that never looks at it
# (system 1.059). poll() runs after every ampule.listen() (patches.py) and reads the button too.
#   short press: the display goes off and on. The app is not told.
#   double press: an app that has set load_settings.double_hook gets it called (system 1.061). In
#                other apps two quick presses are short presses. While the display is off, a double
#                press only switches it on. A short press waits _double_ms in an app with a hook.
#   hold:        the app is told (2) and load_settings.app_running is False. An app that is still
#                running LEAVE_S later is ended with SystemExit, out of its next listen() or check;
#                one that catches that too is ended by a restart of the board, RESTART_S after it.
LEAVE_S = 3
RESTART_S = 8
_pending = 0        # a hold seen by poll() that the app has not asked for yet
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
        # A message on the display (lib/message.py): a press takes it away and does nothing else.
        try:
            m = sys.modules.get("message")
            if m and m.clear(): return 0
        except Exception as e: print("message:", e)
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
        else:
            if b == 1 or load_settings.led_off: _toggle()
            elif not load_settings.wake_app(): load_settings.double_press()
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
    # 0 nothing, 1 a short press (only on the start screen), 2 a hold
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
    global _pending
    if not _in_app(): return
    b = _event(True)
    if b: _pending = b
    if load_settings.led_off:                        # an app that lights the panel itself
        try:
            import load_screen
            if load_screen.display.brightness: sys.modules["screen_schedule"].panel()
        except Exception as e: print("button panel:", e)
    if not b: _end_app()

def _read_button(strict=True):
    # 0 nothing, 1 short, 2 hold, 3 double. Of several presses made while the app was busy the last
    # one counts, but a hold always does. (strict: no longer used, kept for apps that pass it)
    _scan()
    if settings.get("enable_button", 1) == 0:
        _got.clear()
        return 0
    if not _got: return 0
    b = 2 if 2 in _got else _got[-1]
    _got.clear()
    return b

if "S2" in os.uname().machine:  # Träskylt:
    use_pin = board.IO14
    if "16" in os.listdir(): use_pin = board.IO16
elif "N16" in os.uname().machine: use_pin = board.GPIO4
else: use_pin = board.RX # RX-pinnen för ena
button = digitalio.DigitalInOut(use_pin)
button.direction = digitalio.Direction.INPUT
button.pull = digitalio.Pull.UP

class _Button:
    # What apps know as "button": .value is False while it is down, as for the pin itself.
    @property
    def value(self): return not time_button()

_pin = button
_keys = None
if not button.value: _edge(True, supervisor.ticks_ms())     # down already (boot.py: unlocks the drive)
try: import keypad
except ImportError: keypad = None       # (the simulator) the pin is read at every look instead
# Not on the XL (192 wide): the panel glitches while keypad scans, at any scan interval
# (seen on two boards on 1.083). There the pin is read at every look, as up to 1.060.
if keypad and settings["width"] != 192:
    button.deinit()
    _keys = keypad.Keys((use_pin,), value_when_pressed=False, pull=True)
    button = _Button()
    if _down_at is not None:
        # Let go before the first scan? Then no release would ever be noted.
        time.sleep(0.05)
        if not len(_keys.events): _forget()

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
