import sys, wifi, socketpool, time, os, json, microcontroller, storage

import digitalio, board
_whole = True       # everything below loaded: the system can be started from here (see the end)
try: import ampule
except: _whole = False
try:
    import load_settings
    settings =  load_settings.settings()
except: _whole = False



if not "S2" in os.uname().machine:  # Träskylt:
    try:
        from load_screen import *
        import check_button
        from check_button import *
        # from check_button import check_if_button_pressed
    except:
        _whole = False
        def pprint(text, line=0,color=0):
            return
        def time_button(): return
else:
    _whole = False
    def pprint(text, line=0,color=0): return
    def time_button(): return

def check_if_button_pressed_on_boot():
    try:
        return time_button()
    except Exception as e:
        print(e)
        return 1

def lock():
    storage.disable_usb_drive()
    storage.remount("/", False)

# From here on the work is done in functions. This file stays under the system for as long as it
# runs (see the end), and what its own lines need of the call stack stays in use with it: lines
# with try in try, or calls with many values, would take that from every app.
def _drive():
    # Locks the drive or leaves it to the computer. True: unlocked, USB is wanted.
    if "unlock" in os.listdir():
        lock()
        try: os.remove("unlock")
        except: pass
        storage.enable_usb_drive()
        pprint("Unlocked drive",  line=1, color="red")
        time.sleep(1)
        return True
    if check_if_button_pressed_on_boot():
        pprint("Unlocked drive",  line=1, color="red")
        time.sleep(1)
        return True
    # (until system 1.089 "Booting..." and "Hold to unlock" stood here for a second. The button
    # was read before that second began, so it only made the start longer.)
    lock()
    return False

def _tidy():
    try: os.remove("code.py")
    except: pass
    try: os.remove("reboot_required")
    except: pass

# The call stack: CircuitPython gives running code 1536 bytes of it, and a big page of an app
# used nearly all of that ("pystack exhausted", now and then, on a page that worked before).
# settings.toml in the top folder sets the size; CircuitPython reads it when the board starts.
_STACK_KEY = "CIRCUITPY_PYSTACK_SIZE"
_STACK = 4096

# Python's memory (since system 1.099): CircuitPython starts it small and, each time it is full,
# adds a block as large as all it has so far. The last such step (about 1 MB, after the Apps page)
# took nearly all the board had left, and secure connections (https) then failed until a restart:
# News without headlines, "MemoryError" in an update. With this line Python has 1.5 MB from the
# start, in one piece, and about 600 KB stays free for WiFi and secure connections. (A 2X can
# still add one block of about 360 KB for a moment, on the Apps page while an app runs; https
# was tested to work then too, with about 215 KB free.)
_HEAP_KEY = "CIRCUITPY_HEAP_START_SIZE"
_HEAP = 1572864

def _stack():
    # True: this start has the bigger call stack and the fixed memory. If not, the lines are
    # written for the next start (other lines of a settings.toml that is there are kept).
    want = ((_STACK_KEY, _STACK), (_HEAP_KEY, _HEAP))
    try:
        if all([int(os.getenv(k) or 0) >= v for k, v in want]): return True
    except Exception: pass
    try:
        try:
            with open("/settings.toml") as f: lines = f.read().split("\n")
        except OSError: lines = []
        lines = [l for l in lines if not l.strip().startswith((_STACK_KEY, _HEAP_KEY))]
        while lines and not lines[-1].strip(): lines.pop()
        for k, v in want: lines.append(k + "=" + str(v))
        with open("/settings.toml", "w") as f: f.write("\n".join(lines) + "\n")
    except Exception as e: print("settings.toml:", e)
    return False

# The system is started from here, in this same run (since system 1.090): the text of main.py is
# run with this file's names as its own. Before, this file ended and CircuitPython started main.py
# in a new run. For that the panel was taken down and built a second time (dark, with stray pixels
# lit) and USB started, which also made the start longer.
# main.py is "__main__" to every file that asks (from __main__ import *), as before: the names it
# makes land here. main.py itself is the same file as before.
# USB does not start in this run: no drive and no serial console. For those, hold the button at
# the start. This file then ends as it always did, and CircuitPython starts main.py with USB.
# The same happens when a file above did not load, when main.py cannot be read or run, and when
# the system stops with an error (the log gets a line first). And at the one start that has the
# small call stack still: this file takes some of it for as long as the system runs.
# And, since system 1.095, when the board finds no WiFi at its start: main.py then ends this run
# itself (see there). A board without WiFi is the one that is set up over the USB cable
# (matrixbox.app/setup talks to the serial console), so it must be a USB device.
def _system():
    # main.py, ready to run. None: this file is to end.
    if _usb: return None            # (the board cannot write: the call stack is seen to next time)
    if not _stack() or not _whole: return None
    try:
        check_button._scan()        # a press during the text above is not one on the start page
        check_button._forget()
    except Exception: pass
    try:
        # main.py reads the settings once more. It gets the ones load_screen and check_button
        # hold already, so that a change in Settings reaches them (as when main.py loaded them).
        same, read = settings, load_settings.settings
        def again():
            load_settings.settings = read
            return same
        load_settings.settings = again
        with open("/main.py") as f: text = f.read()
        return compile(text, "main.py", "exec")
    except Exception as e:
        _stopped(e)
        return None

def _stopped(e):
    try:
        at = load_settings.error_place(e)
        load_settings.log_error("The system stopped (" + type(e).__name__ + ": " + str(e) + (", at " + at if at else "") + "). It starts again, with USB.")
    except Exception: pass
    try: print("boot.py: the system stopped:", repr(e))
    except Exception: pass

_usb = _drive()
_tidy()
_code = _system()
# (check_if_button_pressed_on_boot stays: the loop that matrixbox.app/flash adds at the end of
# this file calls it. That loop is reached again when this file ends, see below.)
del lock, _drive, _tidy, _system, _stack


#try: clearscreen(True)
#except Exception as e: pprint(str(e))
#while True: pass

if _code:
    try: exec(_code, globals())
    # main.py ended this run itself: the board found no WiFi at its start (since system 1.095).
    # Nothing is wrong and nothing goes to the log; CircuitPython starts main.py next, with USB.
    except SystemExit: pass
    except BaseException as _e: _stopped(_e)
