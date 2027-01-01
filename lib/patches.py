from __main__ import *
import builtins
import microcontroller
import os
import sys
import time
import __main__
import ampule
import load_screen
import load_settings

# Disk-write guard. Every write-capable operation runs inside a "quiet" section:
# the LED panel is blanked before the write starts and restored only after the
# file is closed (flash is written on flush/close) plus a short settle delay.
# Nested sections share one blank/restore cycle through a depth counter.
#
# Covered: open() in write/append/create/update modes, os.remove, os.rmdir,
# os.mkdir and os.rename. Everything is set up here, so no other file needs to
# change: open() is replaced on builtins, and os is replaced by a guarded stand-in
# in sys.modules (for every import that runs afterwards) and in __main__ (so
# main.py's own os calls are covered too).
#
# Modules that imported os before this file loaded (load_screen, load_settings,
# main.py's first line) get the guarded stand-in too, at the end of this file: an
# app's "from load_screen import *" copied load_screen's real os into the app.
#
# The display is looked up through load_screen at call time, not captured from
# __main__, because the matrix is rebuilt by init_display() (e.g. bit depth
# changes) and a captured reference would point at a stale, offscreen object.

SETTLE_S = 0.1  # pause after the last flash write before the LEDs come back
# Writes come in bursts (uploads in chunks, settings saved on every option change,
# an app saving its state in its own loop after a web request). Switching the LEDs
# back on after each one made the panel flash and, with a bright image on a large
# panel, could reset the board. Once the board is running (ampule.listen() has been
# called), every write keeps the LEDs off until HOLD_S after the last one, and the
# LEDs come back on once, from the ampule.listen() wrapper below. Writes during
# start-up, before that, keep the short SETTLE_S pause.
#
# Since 1.058 the wrapper does not hand the board back to the app with the LEDs off: it
# waits out what is left of HOLD_S and turns them on. (Departures saved a setting inside a
# request and then fetched for many seconds without listening: the display stayed black all
# that time.) Only a request that says more writes follow at once (burst(): a file upload
# in pieces) still leaves the LEDs off for the next request.
HOLD_S = 0.5    # tested on a 2X with a bright picture: uploads, Smooth shades, Delete

# Every write also runs at the board's normal processor speed (1.070). The installer, and apps
# such as Flights and Text, raise the speed to 240 MHz. An S3-Zero on a weak supply (an XS on
# a computer's USB port) lost power the moment it wrote to the flash at that speed, with WiFi
# on: it restarted with BROWNOUT in the log, and a cut in the middle of a write can cost the
# whole drive (the first block of the drive is written again with every file). At 160 MHz the
# same board wrote 90 KB in one go, so a write lowers the speed and raises it again after.
WRITE_HZ = 160000000

_real_os = os
_real_open = open

schedule = None      # lib/screen_schedule.py, set by main.py: the display on/off schedule
checkin = None       # lib/checkin.py, set by main.py: the daily check-in with MatrixBOX
brightness = None    # lib/brightness.py, set by main.py: the brightness setting looks at the colours
message = None       # lib/message.py, set at the first message (lib/app_settings.py): its time and pages

_depth = 0
_was_hidden = False
_led_at_entry = False
_running = False     # ampule.listen() has been called: the board is up
_restore_at = None   # time.monotonic() when held-off LEDs come back on
_burst = False       # an upload in pieces is going on (burst()); over when the LEDs come back on
_speed = None        # the processor speed to return to after the write (None: not lowered)


def _slow():
    global _speed
    try:
        _hz = microcontroller.cpu.frequency
        if _hz > WRITE_HZ:
            microcontroller.cpu.frequency = WRITE_HZ
            _speed = _hz
    except Exception as e:
        print("diskguard: speed", e)


def _fast():
    global _speed
    if _speed is None:
        return
    _hz, _speed = _speed, None
    try:
        # Only when nobody set another speed meanwhile (a file can stay open for a while)
        if microcontroller.cpu.frequency == WRITE_HZ:
            microcontroller.cpu.frequency = _hz
    except Exception as e:
        print("diskguard: speed", e)


def _root():
    return load_screen.display.root_group


def _panel(on):
    # Switches the LED panel itself off or on (RGBMatrix: brightness 0 pauses it, any other
    # value runs it). This works at once, whatever the display shows, and does not depend on
    # the refresh that hides the picture.
    # During the off hours of the display schedule (lib/screen_schedule.py) the panel stays off.
    try:
        if on and schedule and schedule.dark(): return
        load_screen.display.brightness = 1.0 if on else 0.0
    except Exception as e:
        print("diskguard: panel", on, e)


def _enter():
    global _depth, _was_hidden, _led_at_entry, _restore_at
    if _depth == 0:
        _slow()
        _panel(False)
        try:
            if _restore_at is None:      # LEDs not already held off by an earlier write
                _was_hidden = _root().hidden
                _led_at_entry = load_settings.led_off
            _restore_at = None
            _root().hidden = True
            load_screen.display.refresh()
        except Exception as e:
            print("diskguard: blank failed:", e)
    _depth += 1


def _restore():
    global _restore_at, _burst
    _restore_at = None
    _burst = False
    try:
        hidden = _was_hidden
        if load_settings.led_off != _led_at_entry:   # LED button pressed meanwhile: it decides
            hidden = load_settings.led_off
        _root().hidden = hidden
        load_screen.display.refresh()
    except Exception as e:
        print("diskguard: restore failed:", e)
    _panel(True)


def _leave():
    global _depth, _restore_at
    if _depth <= 0:
        return
    _depth -= 1
    if _depth == 0:
        _fast()      # the file is closed, so the flash is written
        if _running:
            _restore_at = time.monotonic() + HOLD_S
        else:
            time.sleep(SETTLE_S)
            _restore()


class _Quiet:
    """Context manager for an operation that completes inside the with-block."""
    def __enter__(self):
        _enter()
        return self

    def __exit__(self, *exc):
        _leave()
        return False


class _GuardedFile:
    """File opened for writing. The guard is held from open until close, so the
    flush that actually hits flash happens while the LEDs are off."""

    def __init__(self, f):
        self._f = f
        self._held = True

    def _release(self):
        if self._held:
            self._held = False
            _leave()

    def close(self):
        try:
            self._f.close()
        finally:
            self._release()

    def __getattr__(self, name):
        return getattr(self._f, name)

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()
        return False

    def __del__(self):
        # Safety net for files never closed explicitly; without it the
        # display would stay blank for the rest of the session.
        self._release()


def _open_hook(file, mode="r", *args, **kwargs):
    if "w" in mode or "a" in mode or "x" in mode or "+" in mode:
        _enter()
        try:
            f = _real_open(file, mode, *args, **kwargs)
        except Exception:
            _leave()  # open failed: nothing will close it, so release now
            raise
        return _GuardedFile(f)
    return _real_open(file, mode, *args, **kwargs)


class _GuardedOs:
    """Stands in for the os module. Only the four write operations are wrapped;
    every other attribute is passed straight through to the real module."""

    def __getattr__(self, name):
        return getattr(_real_os, name)

    def remove(self, path):
        with _Quiet():
            return _real_os.remove(path)

    def rmdir(self, path):
        with _Quiet():
            return _real_os.rmdir(path)

    def mkdir(self, path, *args, **kwargs):
        with _Quiet():
            return _real_os.mkdir(path, *args, **kwargs)

    def rename(self, old, new):
        with _Quiet():
            return _real_os.rename(old, new)


def defer(hidden):
    """While the LEDs are held off, keeps `hidden` as the state to return to and returns True:
    the caller leaves the panel as it is. Returns False when nothing is held."""
    global _was_hidden
    if _depth == 0 and _restore_at is None:
        return False
    _was_hidden = hidden
    return True


def holding():
    """True while the LEDs are held off for a write."""
    return _depth > 0 or _restore_at is not None


def tick():
    """Turns held-off LEDs back on once HOLD_S has passed since the last write. Called after
    every ampule.listen(), and by code that draws while it runs for a long time without one
    (the installer's progress bar)."""
    if _restore_at is not None and _depth == 0 and time.monotonic() >= _restore_at:
        _restore()


def burst():
    """Called by a request that is one piece of many (a file upload): the LEDs stay off between
    the pieces, and come back on HOLD_S after the last one, as before 1.058."""
    global _burst
    _burst = True


def release():
    """Waits out what is left of HOLD_S after the last write and turns held-off LEDs back on.
    Called after every ampule.listen(), so the app always gets the board back with the display on."""
    if _restore_at is None or _depth != 0:
        return
    wait = _restore_at - time.monotonic()
    if wait > 0:
        time.sleep(min(wait, HOLD_S))
    _restore()


_real_listen = ampule.listen


def _listen(*args, **kwargs):
    global _running
    _running = True
    try:
        _answer = _real_listen(*args, **kwargs)
    finally:
        if _burst: tick()        # pieces of an upload: on again HOLD_S after the last one
        else: release()
        if schedule: schedule.tick()      # the display on/off schedule looks at the clock
        if checkin: checkin.tick()        # the daily check-in, when it is due
        if brightness: brightness.tick()  # the brightness setting: colours an app has set
        if message: message.tick()        # a message on the display: its pages, and its end
    # The button, also in an app that does not read it (check_button.py). It ends an app that does
    # not leave on a hold with SystemExit, so that is let through.
    _button = getattr(sys.modules.get("check_button"), "poll", None)
    if _button: _button()
    return _answer


print("Patching disk writes")
ampule.listen = _listen
builtins.open = _open_hook
_guarded_os = _GuardedOs()
sys.modules["os"] = _guarded_os
__main__.os = _guarded_os
# Modules loaded before this file (load_screen, load_settings, ...) hold the real os, and an app's
# "from load_screen import *" copies it into the app, past the guard (Images' os.remove on Delete).
for _m in list(sys.modules.values()):
    try:
        if getattr(_m, "os", None) is _real_os:
            _m.os = _guarded_os
    except Exception:
        pass
