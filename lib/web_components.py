# Small, self-contained HTML component functions for the device's web UI.
# No hardware or __main__ imports, no route registration -- any app can
# `import web_components` cheaply, without pulling in web_interface's
# settings/bootloader/install-app routes as a side effect.
#
# Every component here expects the caller's page to include the CSS classes
# it renders (.toggle-row/.switch/.slider, .pw-wrap/.pw-toggle, .btn/.btn-full)
# -- see web_interface.css() or apps/departures/css.py for the shared rules.

# ---- The MatrixBOX logo -------------------------------------------------------------------
# The logo of matrixbox.app as a drawing (1.6 KB, no picture file, no internet needed): "Matrix"
# in dots, in the text colour of where it stands, and a small board that shows "BOX" in orange.
# Every dot is a zero-length line with round ends; the unit is one dot step.
# LOGO is the whole drawing (the menu bar, on every page); LOGO_AGAIN draws the same once more
# from the one in the bar (the big logo on the start page), so the page does not carry it twice.
_LOGO_OPEN = '<svg class="mxlogo" viewBox="-0.53 -1.61 55.66 10.63" role="img" aria-label="MatrixBOX">'
LOGO = (_LOGO_OPEN + '<g id="mxl" fill="none" stroke-width=".86" stroke-linecap="round">'
        '<path d="M0 1h0M4 1h0M13 1h0M23 1h0M0 2h0M1 2h0M3 2h0M4 2h0M13 2h0M0 3h0M2 3h0M4 3h0M7 3h0M8 3h0M9 3h0M12 3h0M13 3h0M14 3h0M15 3h0M17 3h0M19 3h0M20 3h0M22 3h0M23 3h0M26 3h0M30 3h0M0 4h0M2 4h0M4 4h0M10 4h0M13 4h0M17 4h0M18 4h0M23 4h0M27 4h0M29 4h0M0 5h0M4 5h0M7 5h0M8 5h0M9 5h0M10 5h0M13 5h0M17 5h0M23 5h0M28 5h0M0 6h0M4 6h0M6 6h0M10 6h0M13 6h0M17 6h0M23 6h0M27 6h0M29 6h0M0 7h0M4 7h0M7 7h0M8 7h0M9 7h0M10 7h0M14 7h0M15 7h0M17 7h0M22 7h0M23 7h0M24 7h0M26 7h0M30 7h0" stroke="currentColor"/><g transform="translate(33.09)"><path d="M17.67 -0.92v-0.22a0.39 0.39 0 0 1 0.39 -0.39h0.95a0.39 0.39 0 0 1 0.39 0.39v0.22" fill="#141414" stroke="#3a3a3a" stroke-width="0.17"/><rect x="-0.92" y="-0.92" width="22.82" height="9.88" rx="1.17" fill="#141414" stroke="#3a3a3a" stroke-width="0.17"/><path d="M0 0h21M0 1h21M0 2h21M0 3h21M0 4h21M0 5h21M0 6h21M0 7h21M0 8h21" stroke="#2b2b2b" stroke-width=".71" stroke-dasharray="0 1"/><path d="M1 1h0M2 1h0M3 1h0M4 1h0M5 1h0M9 1h0M10 1h0M11 1h0M12 1h0M15 1h0M16 1h0M19 1h0M20 1h0M1 2h0M2 2h0M5 2h0M6 2h0M8 2h0M9 2h0M12 2h0M13 2h0M15 2h0M16 2h0M19 2h0M20 2h0M1 3h0M2 3h0M5 3h0M6 3h0M8 3h0M9 3h0M12 3h0M13 3h0M16 3h0M17 3h0M18 3h0M19 3h0M1 4h0M2 4h0M3 4h0M4 4h0M5 4h0M8 4h0M9 4h0M12 4h0M13 4h0M17 4h0M18 4h0M1 5h0M2 5h0M5 5h0M6 5h0M8 5h0M9 5h0M12 5h0M13 5h0M16 5h0M17 5h0M18 5h0M19 5h0M1 6h0M2 6h0M5 6h0M6 6h0M8 6h0M9 6h0M12 6h0M13 6h0M15 6h0M16 6h0M19 6h0M20 6h0M1 7h0M2 7h0M3 7h0M4 7h0M5 7h0M9 7h0M10 7h0M11 7h0M12 7h0M15 7h0M16 7h0M19 7h0M20 7h0" stroke="#ff8a1f"/></g></g></svg>')
LOGO_AGAIN = _LOGO_OPEN + '<use href="#mxl"/></svg>'

# ---- Button icons -----------------------------------------------------------------------
# One set of simple line icons (16 x 16, drawn in the button's text colour, so they are right in
# the light and the dark skin). icon(name) gives the <svg>; put it before the button's word.
ICONS = {
    "run": '<path d="M5 3v10l8.5-5z" fill="currentColor" stroke="none"/>',
    "run_online": '<path d="M4.6 12.8a3.1 3.1 0 0 1-.4-6.2 4.1 4.1 0 0 1 7.8-.9 3.3 3.3 0 0 1 .6 7.1z"/><path d="M7 7.4v3.6l3-1.8z" fill="currentColor" stroke="none"/>',
    "install": '<path d="M8 2v8M4.5 6.5 8 10l3.5-3.5M2.5 11v2.5h11V11"/>',
    "reinstall": '<path d="M13.2 8.6A5.2 5.2 0 1 1 11.6 4"/><path d="M12.5 1.5v3h-3"/>',
    "update": '<circle cx="8" cy="8" r="6"/><path d="M8 4.8v6.2M5.4 8.6 8 11.2l2.6-2.6"/>',
    "save": '<path d="M2.5 2.5h8.5l2.5 2.5v8.5h-11z"/><path d="M5 2.5v3h5v-3M5 13.5V9.5h6v4"/>',
    "wifi": '<path d="M1.5 6.2a9.5 9.5 0 0 1 13 0M3.9 8.8a6 6 0 0 1 8.2 0M6.3 11.3a2.6 2.6 0 0 1 3.4 0"/><circle cx="8" cy="13.4" r=".9" fill="currentColor" stroke="none"/>',
    "unlock": '<rect x="3" y="7" width="10" height="7" rx="1.5"/><path d="M5.5 7V4.8a2.5 2.5 0 0 1 4.9-.7"/><path d="M8 9.8v1.4"/>',
    "back": '<path d="M13 8H3M7 4 3 8l4 4"/>',
    "trash": '<path d="M2.5 4.2h11M6.2 4.2V2.6h3.6v1.6M4 4.2l.7 9.3h6.6l.7-9.3M6.8 6.8v4.4M9.2 6.8v4.4"/>',
    "terminal": '<path d="M3 4.5 6.5 8 3 11.5M8.5 12H13"/>',
    "new_chat": '<path d="M2.5 3h11v8h-6l-3 2.5V11h-2z"/><path d="M8 5v4M6 7h4"/>',
    "pull": '<path d="M8 1.8v7.7M4.8 6.3 8 9.5l3.2-3.2"/><path d="M2.5 11.5v2h11v-2"/>',
    "key": '<circle cx="5.2" cy="10.8" r="2.7"/><path d="M7.1 8.9 13.5 2.5M11.2 4.8l1.7 1.7M9.6 6.4l1.3 1.3"/>',
    "send": '<path d="M14 2 7 9M14 2 9.6 14 7 9 2 6.4z"/>',
    "refresh": '<path d="M13.2 8.6A5.2 5.2 0 1 1 11.6 4"/><path d="M12.5 1.5v3h-3"/>',
    "rotate": '<path d="M11.5 4.5A5 5 0 1 0 12.5 9"/><path d="M12.5 1.5v3.5H9"/>',
    "list": '<path d="M5.5 4h8M5.5 8h8M5.5 12h8"/><circle cx="2.6" cy="4" r=".8" fill="currentColor" stroke="none"/><circle cx="2.6" cy="8" r=".8" fill="currentColor" stroke="none"/><circle cx="2.6" cy="12" r=".8" fill="currentColor" stroke="none"/>',
}

def icon(name, size=16):
    return ('<svg class="bi" width="' + str(size) + '" height="' + str(size) + '" viewBox="0 0 16 16" fill="none" stroke="currentColor" '
            'stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">' + ICONS[name] + '</svg>')

def checkbox(field_id, checked, label, name=None, onchange="", zero_fallback=False):
    # Toggle-switch styling matching apps/departures' _chk().
    ck = " checked" if checked else ""
    name_attr = f' name="{name}" value="1"' if name else ""
    onchange_attr = f' onchange="{onchange}"' if onchange else ""
    hidden = f'<input type="hidden" name="{name}" value="0">' if zero_fallback and name else ""
    return f"""<div class="toggle-row">
<label for="{field_id}" class="toggle-label">{label}</label>
{hidden}<label class="switch"><input type="checkbox" id="{field_id}"{name_attr}{ck}{onchange_attr}><span class="slider"></span></label>
</div>"""

def save_button(label="Save Settings", form_id=None, onclick=None):
    # Fixed styling so every settings form saves with the same look.
    if onclick:
        return f'<button type="button" class="btn btn-full btn-success" onclick="{onclick}">{icon("save")}{label}</button>'
    form_attr = f' form="{form_id}"' if form_id else ""
    return f'<button type="submit" class="btn btn-full btn-success"{form_attr}>{icon("save")}{label}</button>'

def password_field(field_id, name, placeholder):
    return f"""<div class="pw-wrap">
<input type="password" id="{field_id}" name="{name}" placeholder="{placeholder}">
<button type="button" class="pw-toggle" aria-label="Show password" onclick="var i=document.getElementById('{field_id}');i.type=i.type==='password'?'text':'password';this.classList.toggle('shown',i.type==='text')"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M2 12s3.6-7 10-7 10 7 10 7-3.6 7-10 7S2 12 2 12z"/><circle cx="12" cy="12" r="3"/><path class="pw-off" d="M4 4l16 16"/></svg></button>
</div>"""
