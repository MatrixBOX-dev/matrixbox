# Fonts

Fonts shared by apps. On the board they live in `/fonts` (system v1.020 and
later), which is on the import path after `/lib`.

| File | Font | Height |
|---|---|---|
| `font_compact.py` | Compact: text, a little narrower than Small | 7 |
| `font_bold.py` | Bold: headlines | 7 |
| `font_tall.py` | Tall | 11 |
| `font_seg24.py` | Segment: clock digits | 24 |

The system fonts `font_mini`, `font_small` and `font_large` are not here:
they stay in `/lib`, because the board itself needs them to start, and
systems before v1.020 never download this folder.

## Using a font in an app

1. **List it in the app's version file** (`apps/<app>/v<version>`), by name
   without `font_` and `.py`, together with the oldest system that installs
   fonts:

   ```json
   {"description": "...",
    "system": "1.020",
    "fonts": ["compact", "tall"],
    "v0.4": ["..."]}
   ```

   When the app is installed or updated, the board downloads each listed
   font from this folder into `/fonts`. A font that is already there with
   the same content is not written again, and an old copy of a listed font
   in the app's own folder is removed (it would hide the shared one). A
   board with an older system than `"system"` says "update the system
   first" instead of installing.

   When the app is deleted, each font it listed is removed from `/fonts`
   unless another installed app still uses it: lists it in its version
   file, or names it (`font_compact`) in one of its `.py` files. Fonts that
   the deleted app did not list are never removed.

2. **Import it by module name, with a fallback**, so the app still runs
   where the font is missing (a system before v1.020 installs the app but
   not its fonts, and "Run online" never downloads fonts):

   ```python
   try: from font_compact import font_compact
   except ImportError: font_compact = font_small
   ```

3. **Don't put a copy of a shared font in the app's folder.** The app's own
   folder is searched first, so a copy there hides the shared one, and two
   apps would end up with different versions of the same font.

## Fonts that only one app uses

Keep them in the app's folder, with the app's name in the file name
(`apps/glance/font_glance_icons8.py`), so they can never clash with a shared
font. Move a font here when a second app wants it.

## Format and changes

- Packed: `'char': [width, row0, row1, ...]` with a `"fontheight"` entry,
  one glyph per line, plain numbers (a quarter of the size of `0b` literals,
  which matters on the XS). Same bit convention as `lib/font_small.py`.
- A change here reaches a board the next time any app that lists the font is
  installed or updated, and then every app on that board uses it. Adding
  characters is safe; changing widths or heights of existing characters can
  move other apps' layouts, so check every app that lists the font.
