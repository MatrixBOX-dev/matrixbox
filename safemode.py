






import microcontroller

LOG = "/errors.txt"
MARK = "Safe mode: "
LOG_MAX = 5


def _note():
 import supervisor



 try: microcontroller.cpu.frequency = 160000000
 except Exception: pass
 reason = str(supervisor.runtime.safe_mode_reason).split(".")[-1]
 try: reset = str(microcontroller.cpu.reset_reason).split(".")[-1]
 except Exception: reset = "?"
 try:
  with open(LOG) as f: lines = [l for l in f.read().split("\n") if l]
 except OSError:
  lines = []
 row = 0
 for l in reversed(lines):
  if MARK not in l: break
  row += 1
 if row >= LOG_MAX: return
 lines = lines[-40:]
 lines.append("[start] " + MARK + reason + " (last reset: " + reset + "). The board restarted itself.")
 body = "\n".join(lines)
 while len(body) > 3000 and "\n" in body: body = body.split("\n", 1)[1]
 import storage
 storage.remount("/", False)
 with open(LOG, "w") as f: f.write(body + "\n")


try: _note()
except Exception as e: print("safemode:", e)
microcontroller.reset()
