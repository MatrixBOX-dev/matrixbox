# Small, self-contained HTML component functions for the device's web UI.
# No hardware or __main__ imports, no route registration -- any app can
# `import web_components` cheaply, without pulling in web_interface's
# settings/bootloader/install-app routes as a side effect.
#
# Every component here expects the caller's page to include the CSS classes
# it renders (.toggle-row/.switch/.slider, .pw-wrap/.pw-toggle, .btn/.btn-full)
# -- see web_interface.css() or apps/departures/css.py for the shared rules.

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

def _matrixbox_mark():
    # The MatrixBOX symbol (S2): a dark box of LEDs with an orange M, drawn here so the picture
    # is not kept in memory as one long text. The thin edge keeps the box visible on a dark page.
    on = ("11", "12", "13", "14", "15", "22", "33", "42", "51", "52", "53", "54", "55")
    out = ['<svg viewBox="0 0 80 86.3" aria-hidden="true"><rect x="47.6" y="0" width="20" height="16.1" rx="4" fill="#161616" stroke="#3a3a3a" stroke-width="1.5"/>'
           '<rect x="0.75" y="7.1" width="78.5" height="78.5" rx="15" fill="#161616" stroke="#3a3a3a" stroke-width="1.5"/>']
    for x in range(7):
        for y in range(7):
            lit = (str(x) + str(y)) in on
            out.append('<circle cx="%d" cy="%s" r="%s" fill="%s"/>' % (10 + x * 10, 16.3 + y * 10, "4.4" if lit else "3.6", "#ff8a1f" if lit else "#2b2b2b"))
    out.append("</svg>")
    return "".join(out)

def app_header(name, logo=True):
    """The row at the top of an app's page: a logo, the app's name, and at the right end the
    "x" button that leaves the app (it opens /exit, which every app answers).
    logo=True: the MatrixBOX symbol, for official apps. logo=False: no logo.
    logo="<svg ...>" or "<img ...>": the app's own logo (third party apps), shown 30 px wide."""
    name = str(name).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    mark = _matrixbox_mark() if logo is True else (logo or "")
    if mark: mark = '<span class="brand-mark">' + mark + '</span>'
    return ('<header class="brand-header"><div class="brand-lockup">' + mark + '<span class="brand-name">' + name + '</span></div>'
            '<a class="app-close" href="/exit" title="Exit app" aria-label="Exit app">&times;</a></header>')
