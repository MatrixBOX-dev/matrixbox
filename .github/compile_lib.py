"""Makes the compiled copy of the system that boards download (branch "dist").

Every lib/*.py is compiled to .mpy with CircuitPython's own compiler (mpy-cross, the version
in the workflow). A compiled file is kept only when it is smaller than the .py; the boards
download the .py from main for the others. Root files (main.py, boot.py, ...) are never
compiled: CircuitPython starts them as .py.

Writes into OUT:
  lib/<name>.mpy   the compiled files
  dist.json        {"source": the main commit these were made from, "mpy": the .mpy format
                    version (the low byte of sys.implementation._mpy on a board), "circuitpython": the
                    compiler's version, "files": {"lib/<name>.mpy": size, ...}}
The board's installer (lib/installer.py, system 1.038+) uses dist only when "source" is the
commit it installs and "mpy" is its own format: otherwise it downloads the .py files.

Usage: python compile_lib.py <mpy-cross> <checkout> <out> <commit> <circuitpython version>
Fails (and so leaves dist unchanged) when a file does not compile.
"""
import json
import os
import subprocess
import sys


def mpy_number(head):
    # The .mpy header: b"C", the format version, then (arch << 2) | sub-version. Only bytecode
    # (arch 0) is wanted: it runs on every board with the same format version.
    if len(head) < 3 or head[0:1] != b"C" or head[2] >> 2:
        raise SystemExit("not a CircuitPython bytecode .mpy header: %r" % head[:3])
    return head[1]


def main():
    mpy_cross, src, out, commit, cp = sys.argv[1:6]
    os.makedirs(os.path.join(out, "lib"), exist_ok=True)
    files, number, saved = {}, None, 0
    for name in sorted(os.listdir(os.path.join(src, "lib"))):
        if not name.endswith(".py"):
            continue
        py = os.path.join(src, "lib", name)
        mpy = os.path.join(out, "lib", name[:-3] + ".mpy")
        # -s: the name shown in error messages on the board, as with the .py
        subprocess.run([mpy_cross, "-s", "lib/" + name, "-o", mpy, py], check=True)
        with open(mpy, "rb") as f:
            n = mpy_number(f.read(3))
        if number is None:
            number = n
        elif n != number:
            raise SystemExit("mixed .mpy formats")
        a, b = os.path.getsize(py), os.path.getsize(mpy)
        if b >= a:
            os.remove(mpy)
            print("%-34s %7d  (kept as .py: compiled is %d)" % (name, a, b))
            continue
        files["lib/" + name[:-3] + ".mpy"] = b
        saved += a - b
        print("%-34s %7d -> %7d" % (name, a, b))
    if not files:
        raise SystemExit("nothing compiled")
    with open(os.path.join(out, "dist.json"), "w") as f:
        json.dump({"source": commit, "mpy": number, "circuitpython": cp, "files": files}, f, indent=1, sort_keys=True)
    print("%d files compiled, %d bytes smaller in all" % (len(files), saved))


main()
