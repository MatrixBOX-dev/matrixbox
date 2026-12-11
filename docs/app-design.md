# MatrixBOX app design guide

How a MatrixBOX app should look and behave, on the LEDs and on its web page,
so every app feels like part of the same product. The official apps follow
these rules; new apps (yours, or made with the built-in agent) should too.

> This folder (`docs/`) is not installed on boards: only the top-level files,
> `lib/` are. The apps and the shared fonts are in their own repositories
> ([matrixbox-apps](https://github.com/MatrixBOX-dev/matrixbox-apps),
> [matrixbox-fonts](https://github.com/MatrixBOX-dev/matrixbox-fonts)).

## 1. Principles

- **One glance.** The board is read from across a room. Show what matters
  most, large and steady, and leave out the rest.
- **Calm.** Few colours, little movement. Things move only when they have to
  (text that does not fit, a new value).
- **Works on every board.** XS, X, XL and 2X, in both skins of the web page,
  on a phone and a computer.
- **The board explains itself.** Errors are short on the LEDs and in full on
  the web page; nothing fails silently.

## 2. The LED screen

### Sizes

| Board | Pixels | Note |
|---|---|---|
| XS | 64 × 32 | Little room: one idea per screen, nearly full storage |
| X | 128 × 32 | |
| XL | 192 × 32 | Mounted turned 180°: choosing XL in Settings sets the rotation to 180, and the system then turns everything an app draws. An app never turns its own drawing |
| 2X | 128 × 64 | Two rows of 32 |

- Never hard-code a size: use `settings["width"]` and `settings["height"]`
  (or `display.width` / `display.height`) and lay out from those.
- Design the XS first. If it reads well on 64 × 32 it can grow; the other
  way round rarely works.
- Test on every size before a release (the simulator has all four).

### Text and fonts

- System fonts: **Mini** (`font_mini`, small print), **Small** (`font_small`,
  normal text), **Large** (`font_large`, big text). They are always there.
- Shared fonts (system v1.020 and later): **Compact**, **Bold**, **Tall**,
  **Segment 24**. How to use them: the [matrixbox-fonts](https://github.com/MatrixBOX-dev/matrixbox-fonts) README.
- At most two fonts on one screen, plus Mini for small print.
- Centre text by its ink, not its box: every glyph has a blank first column,
  so subtract it when centring.
- Text that does not fit scrolls. A single long line slides back and forth
  (ping-pong) and rests at each end; a list moves a line at a time and pauses.
  Don't cut words off.
- Numbers that change (clocks, prices, countdowns) keep the same width so
  nothing around them jumps.

### Colours

- The background is black. Draw with the palette names: `white`,
  `brightwhite`, `grey`, `yellow`, `orange`, `red`, `green`, `blue`,
  `light_blue`, `pink`.
- **Orange is the MatrixBOX colour**: use it for the one thing that matters
  most on the screen, not as a fill.
- At most four or five colours on a screen, each with a job (for example:
  main text, softer secondary text, an accent for labels, a highlight for
  warnings). Keep the same job for the same colour across the app's screens.
- Red means a problem (late, failed, offline); green means good. Don't use
  them for decoration.
- Don't light pixels that carry no information (no "unlit" segment shadows
  behind digits, no frames for decoration).
- Own colours (palette slots or a higher `bit_depth`) look different on LEDs
  than on a screen: apply gamma (about 2.2) and check them on a real board at
  low brightness. Pale and pastel colours turn white on LEDs.
- Default brightness low (about 2–3 of 10): the boards are bright indoors.

### The button

| Press | Does |
|---|---|
| Short (`check_if_button_pressed() == 1`) | Next page or view of the app |
| Long, 0.8 s (`== 2`) | Leave the app |

**Every app must leave on a long press. No exceptions.** The button is the
only way to get out of an app without the web page, so an app that does not
react to it traps the user until the board is restarted. An app with one view
may ignore short presses, but never the long press.

- Check the button in the main loop, often enough that a long press leaves
  within about a second, also during scrolling, waiting and retries.
- Long work (a download, drawing a big screen) is split up or checks the
  button in between, so it never blocks leaving for more than a few seconds.
- Leaving means ending the main loop: set `load_settings.app_running = False`
  (or `sys.exit()`), and the system takes the board back to the start page.

```python
while load_settings.app_running:
    ampule.listen(socket)                     # the web page
    b = check_if_button_pressed()
    if b == 2:                                # long press: leave the app
        load_settings.app_running = False
        break
    if b == 1: next_view()                    # short press: next view
    draw_frame()
```

### Starting, waiting and errors

- The system shows "*appname*..." while an app starts; the app's first screen
  should come within a few seconds.
- While waiting for data, show something useful (the last data, or a short
  "Loading" in Mini), never a blank screen for long.
- Errors on the LEDs: one or two words (`No WiFi`, `No data`). The full
  reason goes to the web page with `load_settings.notify(text, "error")` and
  to the log with `load_settings.log_error(text)`.
- When leaving, give back what you changed (palette, `bit_depth`): the system
  has a safety net, but don't rely on it.

### Smooth movement

- Keep frames even: do network fetches and heavy drawing at still moments,
  not in the middle of a scroll.
- An open web page polls the board; each request stalls the app about
  150 ms. Poll from your own page no more often than every 3 s, and not at
  all when the tab is hidden.

## 3. The web page

Every app's page is a settings page for that app, opened from the board's
web interface while the app runs.

### Frame

- Start with the system's frame: `header("App name", app=True)` and end with
  `footer()`. For a page built as one HTML template, use `navbar("App name",
  app=True)` and `css()` (as Departures and Flights do). Never build your own
  navbar or tab icon: the shared navbar has Home, Settings, Apps, Exit App,
  the skin switch and the board's status, and the tab icon and title
  ("MatrixBOX 2X") come from the system.
- The content sits in `.page` (at most 480 px wide). Group settings in
  `.card` blocks, each starting with a `.section-title`.
- **Every app has an "×" button that leaves the app**, at the top of its
  page, on the same row as the app's title and at the right end of it (see
  News or Flights). It opens `/exit`, which ends the app and shows the
  board's start page:
  `<a class="app-close" href="/exit" title="Exit app" aria-label="Exit app">&times;</a>`.
  The system has no style for it yet: copy the `.brand-header` and
  `.app-close` rules from `news/news.html` in matrixbox-apps (a 34 px square, black with
  a white "×", white with a black "×" in the dark skin, red when pointed at).
  This goes for third party apps too. It is the web page's way out, as the
  long press is the button's.
- Official MatrixBOX apps have a brand header at the top of the page: the
  logo, then only the app's name (not "MatrixBOX" in words: the logo says
  it), and the "×" button.
- A third party app chooses its own header and logo. It does not use the
  MatrixBOX logo.

### Colours and the two skins

- Pages have a light and a dark skin; the user switches them in the navbar.
  Use the CSS variables, never fixed colours: `--bg`, `--surface`,
  `--surface2`, `--surface3`, `--text`, `--muted`, `--border`, `--accent`
  (orange `#ff8a1f`), `--r` and `--r-lg` (corner radius), `--shadow`.
- Check every page in both skins.
- Controls are black and white (switches, slider knobs, primary buttons);
  orange is for focus, links and the one thing to notice.
- The logo on every official app's page: the orange MatrixBOX symbol (S9).
  Third party apps use their own.

### Controls

Use the system's controls so every app works the same:

| Need | Use |
|---|---|
| On/off | `checkbox(id, checked, label, name=...)` from `web_components` (a switch) |
| A number in a range | `<div class="range-wrap"><input type="range">` + `.range-val` |
| One of a few | segmented buttons (Departures' font size) or a `select` |
| Password or key | `password_field()` (with show/hide) |
| An icon | `icon(name)` from `web_components` |
| A message | `load_settings.notify()` (shows as a toast), not `alert()` |

- Labels are short, in sentence case (the system shows `label` in small
  upper-case letters).
- Ask for confirmation only before something that cannot be undone
  (deleting), with the browser's `confirm()`.
- **No Save button: every change saves itself.** The page sends each change
  to the board as it is made, and the board uses it at once, without a
  restart where possible.
  - A switch, a `select` or a segmented button saves when it changes.
  - A slider saves when it is let go, not while it is dragged.
  - A text field saves when the user leaves it or presses Enter, not at each
    key.
  - Send only the setting that changed, as Departures does, not the whole
    form.
  - A change that worked needs no message: the board showing it is the
    answer. A change that failed shows an error toast and the control goes
    back to its old value.
  - Each save writes a file, and the display stands still for a moment
    while it does. So never save on a timer or while a value is still
    moving, and do not write when the value is the same as before.
  - A button is still right for an action (Search, Test, Delete, Restore
    standard settings), and for something that must be sent in one piece,
    such as a password or a key: name the button after what it does
    ("Connect"), not "Save".
- Every control is at least 34 px high, and the page works on a 360 px wide
  phone.

### Content

- Language: English, plain words, no jargon. Say what a setting does, not
  how it is stored.
- No external CSS, JavaScript or web fonts: the page must work when the
  board is on its own network without internet. (Calling a public data
  service from the browser, like Open-Meteo place search, is fine as an
  extra.)
- Keep pages small: they are built and sent by the board.

## 4. In the Apps page

- `description` in the version file: one sentence that says what the app
  shows ("News headlines from around the world, scrolling on the board like
  a news feed").
- Version numbers of official MatrixBOX apps: a new app starts at `1.001`,
  and every update adds the smallest step, `0.001` (1.001, 1.002, ...
  1.009, 1.010). Always three decimals, and never a number lower than one
  already released: boards compare the numbers to see if there is an
  update. An app released before this rule goes on from its own number in
  steps of 0.001 (0.93 becomes 0.931). The version is the name of the
  version file (`v1.001`) and of its newest list of release notes.
- Release notes per version: what the user will notice, in plain words, one
  point per change.
- App folder name: lower case, one word, not the name of a Python module
  (`time`, `json`, ...) and not `apps`, `fonts` or `lib`.
- An app only uses paths inside its own folder (relative paths), never its
  own folder's full path: apps live in `/apps/<name>` from system v1.020 and
  in `/<name>` before that.

## 5. Checklist before a release

- [ ] Looks right on XS, X, XL and 2X (simulator, then a real board).
- [ ] A long press leaves the app within about a second, from every view
      and also while it loads or waits for data. Short press = next view.
- [ ] No more than two fonts and four or five colours per screen; orange for
      what matters most.
- [ ] Long text scrolls, nothing is cut off; frames are even.
- [ ] Errors: a word or two on the LEDs, the reason on the web page.
- [ ] Web page: an "×" button next to the app's title that leaves the app.
- [ ] Web page: system navbar, cards, system controls; checked in light and
      dark and on a phone.
- [ ] Version: one step (0.001) higher than the last one released.
- [ ] Version file: description, release notes, `"fonts"` and `"system"` if
      it uses shared fonts.
