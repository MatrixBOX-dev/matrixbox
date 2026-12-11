# Fonts

Fonts shared by several apps. On the device they are installed with the system
into `/fonts`, which is on the import path after `/lib`, so an app imports a
font by its module name (`import font_compact`).

- The system fonts (`font_mini`, `font_small`, `font_large`) stay in `/lib`:
  boards on a system before v1.020 do not download this folder, and the
  device must start without it.
- A board updated from an older system gets `/fonts` with its next system
  update after v1.020, so an app should fall back to a system font (or its
  own copy) when `import` of a font from here fails.
- Glyph format: the same as `lib/font_small.py`.
