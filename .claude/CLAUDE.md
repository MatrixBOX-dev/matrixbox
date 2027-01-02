# Notes for Claude (and any other agent) working in this repo

This file is in `.claude/` on purpose: the boards' updater installs every file at the top of this
repo (except README and LICENSE) onto customers' boards, and skips other folders. Do not put a
CLAUDE.md, notes or other non-board files at the top level.

(Team members: the company-wide rules are in the private repo `matrixbox/handbook`.)

This public repo is the MatrixBOX system: what customers' boards run (CircuitPython 10 on ESP32-S3).
`system_prompt.md` is the prompt of the AI assistant on the board; read it for the device's limits.

- **A merge to `main` is a release.** Boards update themselves from it. Every system change renames
  the version file at the top (`v1.0NN`, one step up) and adds release notes in plain words from the
  customer's side. A change merged without the rename never reaches the boards.
- **Flash images do not follow `main`.** A newly flashed board (matrixbox.app/flash) gets the system
  version its image was built with. After merging an important change (start, memory, WiFi setup,
  updates, power, crashes), advise the person you work with to rebuild the flash images.
- **Never break boot.** `main.py`, `boot.py`, `safemode.py` and `lib/` start the board and its web
  server. Keep changes small, test them on a real board before merging (at least one small board,
  XS or 2X, which have little free flash), and keep the board reachable if something fails.
- Every board size works: XS 64x32, X 128x32, 2X 128x64, XL 192x32. Two board types: S3-Zero (4 MB
  flash) and N16R8 (16 MB).
- CircuitPython limits (see `system_prompt.md`): no `str.isalnum`. Do not count on `hashlib`: it is in
  the 10.1.4 build tested on an S3-Zero, other builds are not checked. (`rsplit` and a tuple argument
  to `startswith`/`endswith` work there, and the system uses them.)
- Never write a UTF-8 byte-order mark into a board file (the board stops booting). Keep a file's
  existing line endings; check the diff size before committing.
- Apps live in `MatrixBOX-dev/matrixbox-apps` and shared fonts in `MatrixBOX-dev/matrixbox-fonts`,
  not here. App rules: `app-design.md` there.
- Never put keys, customer data or internal notes here: this repo is public.
