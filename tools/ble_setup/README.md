# Bluetooth setup (draft, for testing)

This branch (`ble-setup-draft`) is system 1.004 / Departures 0.998 plus the Bluetooth
draft. It is not a release: the version files are unchanged and `main` does not have it.

## What is new

A board without WiFi can get its WiFi network over Bluetooth from a web page, as a second
way next to the board's own setup network.

## Files that differ from main

| File | | What it does |
|---|---|---|
| `lib/ble_setup.py` | new | The Bluetooth service (commands: info, scan, wifi) |
| `main.py` | changed | Runs it on the home screen; no autostart without WiFi; no more flashing, stuck screen after WiFi is lost |
| `lib/wlan.py` | changed | Setup screen shows both ways (WiFi and Bluetooth) |
| `lib/load_settings.py` | changed | New system setting `ble_setup` (default 0) |
| `tools/ble_setup/index.html` | new | Stand-alone copy of the setup page; not needed on the board |

To put it on a board that runs 1.004, copy the first four files to the same paths on the
board (file manager in the web interface, or the USB drive) and restart.

## How to test

1. Start the board without a WiFi network it knows. The display shows:

   ```
   Setup
   WiFi: <board name>
   IP: 192.168.4.1
   Or Bluetooth:
   matrixbox.app/bt
   ```

2. Open https://matrixbox.app/bt in Chrome or Edge on Android, Windows or Mac
   (not iPhone, not Firefox, not Safari).
3. Press "Find board", pick "MatrixBOX-xxx", choose the network, type the password and
   press "Connect". The display shows "Bluetooth paired", "Connecting WiFi..." and then
   "WiFi connected" or "WiFi failed", each on a cleared screen with "Setup" on top.
4. After a successful connection Bluetooth switches off by itself.

## Good to know

- Bluetooth setup only runs on the home screen, and only while the board has no WiFi.
  Setting `"ble_setup": 1` in `/settings.txt` keeps it on with WiFi too (for testing).
- A board with an autostart app and no WiFi now stays on the home screen until WiFi
  connects, then starts the app.
- There is no pairing or encryption yet: anyone in range can set the WiFi while it is on.
- A wrong password and a weak signal cannot be told apart; the page says both.
- Tested on one XS only. The Bluetooth link sometimes drops on the first try when the
  signal is weak; the page retries up to four times.
- The live setup page is the shop page `matrixbox.app/pages/bluetooth` (theme section
  `mx-bluetooth`); `index.html` here is the stand-alone copy of it.
