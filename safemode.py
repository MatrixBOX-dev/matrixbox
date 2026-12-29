# Runs instead of boot.py and main.py when CircuitPython has stopped itself in "safe mode":
# after a hard crash, a watchdog reset, too little power (brownout) and the like.
#
# The board restarts, as before, so that it comes back by itself. New: the reason is first
# written to /errors.txt (the same log the system keeps, shown on the board's web page), so a
# board that keeps restarting tells why. After LOG_MAX such lines in a row nothing more is
# written (a restart loop must not wear out the flash); the board still restarts.
import microcontroller

LOG = "/errors.txt"
MARK = "Safe mode: "
LOG_MAX = 5


def _note():
    import supervisor
    # The board's normal speed before the write: this file runs instead of boot.py, at the
    # chip's start speed (240 MHz), and often right after the power dipped (BROWNOUT). A power
    # loss in the middle of a write can cost the whole drive.
    try: microcontroller.cpu.frequency = 160000000
    except Exception: pass
    reason = str(supervisor.runtime.safe_mode_reason).split(".")[-1]
    try: reset = str(microcontroller.cpu.reset_reason).split(".")[-1]
    except Exception: reset = "?"
    try:
        with open(LOG) as f: lines = [l for l in f.read().split("\n") if l]
    except OSError:
        lines = []
    row = 0                                   # safe-mode lines at the end of the log
    for l in reversed(lines):
        if MARK not in l: break
        row += 1
    if row >= LOG_MAX: return
    lines = lines[-40:]
    lines.append("[start] " + MARK + reason + " (last reset: " + reset + "). The board restarted itself.")
    body = "\n".join(lines)
    while len(body) > 3000 and "\n" in body: body = body.split("\n", 1)[1]
    import storage
    storage.remount("/", False)               # let this program write (USB has not started yet)
    with open(LOG, "w") as f: f.write(body + "\n")


try: _note()
except Exception as e: print("safemode:", e)
microcontroller.reset()
