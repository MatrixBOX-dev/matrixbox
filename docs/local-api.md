# The board's local API

A MatrixBOX answers plain HTTP on port 80 on your own network. Its web pages, the MatrixBOX
phone app and the [Home Assistant integration](https://github.com/MatrixBOX-dev/matrixbox-homeassistant)
all use the routes below, and so can anything else that sends an HTTP request: a script, a
home automation system, a button on another device.

- Address: the one on the board's start screen, or its name on the network,
  `http://matrixbox-c194.local/` (the last four characters differ per board). Boards also
  announce themselves as the mDNS service `_matrixbox._tcp` with `model` and `id`.
- Every route under `/system/` answers while an app runs too.
- Answers are JSON unless it says otherwise. A request stops the running app's picture for a
  moment (about 0.15 s), so ask rarely: once a minute is plenty for a status.
- Needs the system version named in each heading.

## Pairing

Reading the status and switching the display need no pairing, like the board's own web
pages. Everything that changes what the board does (start an app, change settings, show a
message) is answered only with a pairing token, sent as the header `X-Pair-Token`. A token
is given for a 6-digit code that the board shows on its display, so only someone who can
see the board can pair with it.

| Request | Does |
|---|---|
| `POST /system/pair/start` body `{"name": "My script"}` | The board shows a code for two minutes (a running app is closed for that time and starts again afterwards) |
| `POST /system/pair/finish` body `{"code": "123456", "name": "My script", "kind": "service"}` | `{"ok": true, "token": "...", "id": "..."}`. `kind` (1.101): send `"service"` from anything that is not a phone, so the phone app lists it apart and the board does not count it as a phone. A wrong code answers 403; five wrong codes or a code that has run out (410) need a new start |
| `GET /system/pair/check` | `{"ok": true, "paired": true}` when the token sent is known |
| `GET /system/pair/list`, `POST /system/pair/forget` body `{"id": ".."}` | The paired senders, each with `id`, `name`, `kind` (`phone` or `service`) and `me`; forget one |

Up to ten senders can be paired. "Unpair all" on the board's start screen forgets them all.
Without a valid token the paired routes answer 401 with `{"ok": false, "pair": true}`.

## Status (1.101 for the fields marked new)

`GET /system/state`

```json
{"app": "departures", "model": "2X", "host": "matrixbox-c194", "ip": "192.168.1.50",
 "id": "a0f262eac194", "led_off": false, "version": "1.101", "brightness": 4,
 "brightness_max": 5, "rssi": -58, "message": false, "boot": "4ccb57f7",
 "restart": false, "reboot_required": false, "phones": 1, "updating": false, "rerun": "departures"}
```

| Field | Means |
|---|---|
| `app` | The running app, `""` on the start screen |
| `model` | XS, X, XL or 2X |
| `id` | The board's own id (its WiFi address, 12 hex digits): never the same on two boards |
| `led_off` | The display is switched off (by the button, the switch, or the on/off schedule) |
| `version` (new) | The system's version |
| `brightness`, `brightness_max` (new) | The brightness step and the board's top step (5, or lower on a board with a weak power supply) |
| `rssi` (new) | WiFi signal in dBm |
| `message` (new) | A message is showing |
| `boot` | Changes at every start of the board |

`GET /system/apps` lists the installed apps: `{"system": "1.101", "running": "departures",
"free": .., "total": .., "apps": [{"name", "version", "description", "settings", "size"}]}`.

## The display

| Request | Does |
|---|---|
| `POST /system/led?on=1` or `?on=0` (1.101) | Switches the display on or off; nothing happens when it already is. Answers `{"off": false}`. The app keeps running while the display is off |
| `POST /system/led` | Switches over (what the web page's switch does) |
| `POST /system/brightness?v=3` | Sets the brightness step, 1 to `brightness_max`. Answers the step in use as text (1.101) |

## Apps (paired)

| Request | Does |
|---|---|
| `POST /system/run` body `{"app": "news"}` | Starts an app; the running one is closed first |
| `POST /system/run` body `{"stop": true}` | Closes the running app: the start screen shows |
| `GET /system/app-settings?app=news` | The app's settings as data: what they are (`schema`, from the app's `settings.json`) and their `values` |
| `POST /system/app-settings?app=news` body `{"key": "..", "value": ..}` | Changes one setting |
| `POST /system/app-action?app=<name>&action=<what>` body `{..}` | Hands something to the running app, for apps that take it (409 when the app does not run) |

How apps describe their settings: `app-design.md` in
[matrixbox-apps](https://github.com/MatrixBOX-dev/matrixbox-apps).

## A message on the display (1.101, paired)

`POST /system/message` body `{"text": "Someone at the door", "seconds": 15, "colour": "orange", "wake": false}`

The text shows over whatever the display shows, and the app underneath keeps running and
has its picture back afterwards. Answer: `{"ok": true, "shown": true, "seconds": 15, "pages": 1}`.

- `text`: up to 200 letters. It is drawn in the largest system font in which it fits the
  display whole, centred; a very long text is shown page after page in the smallest font.
- `seconds`: 1 to 600, 10 when left out. Pages get at least 3 seconds each.
- `colour`: `orange` (when left out), `white`, `red`, `green`, `blue`, `yellow`, `pink`,
  `light_blue`, or any colour as `"#rrggbb"`.
- `{"clear": true}` takes the message away before its time. So does a press on the board's
  button (the press then does nothing else).
- While the display is switched off (by hand or by its on/off schedule) no message is shown:
  the answer says `"shown": false`.
- `"wake": true` switches such a display on for the message and off again when it ends.

```sh
curl -X POST http://matrixbox-c194.local/system/message \
  -H "X-Pair-Token: <token>" -d '{"text": "The washing is done", "seconds": 20}'
```

## Other

| Request | Does |
|---|---|
| `POST /system/reset` | Restarts the board (no answer: it is gone at once) |
| `GET /system/schedule`, `POST /system/schedule` | The display on/off schedule (see `lib/screen_schedule.py`) |
| `GET /system/update`, `POST /system/update` (paired) | Updates the board carries out by itself (see `lib/updater.py`) |
