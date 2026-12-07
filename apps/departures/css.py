# Departures' own rules, added after the system stylesheet (web_interface.css()).
# The colours, cards, buttons, switches and the navbar come from the system; this
# file only holds what the system pages do not have (station dropdown, line chips,
# segmented toggles, tables) and the few sizes this denser page needs.
# Link rules start with ".page .dropdown"/".page .brand-header" so they outrank the
# system's ".page a:not(.btn):not(.back-btn)".
_app_css = """
body{font-size:14px;line-height:1.5}
.brand-header{display:flex;align-items:center;justify-content:space-between;gap:12px;margin:0 6px 12px}
.brand-lockup{display:flex;align-items:center;gap:8px;color:var(--text);font:inherit;background:none;border:0;padding:0;cursor:pointer;text-align:left}
.brand-name{font-size:1.45rem;font-weight:800;letter-spacing:-.6px;color:var(--text)}
.brand-name b{color:var(--accent);font-weight:900}
.brand-name span{font-weight:500;color:var(--text)}
.page .brand-header a.app-close{width:34px;height:34px;flex-shrink:0;display:flex;align-items:center;justify-content:center;border-radius:9px;background:#000;color:#fff;text-decoration:none}
.page .brand-header a.app-close:hover{background:#e03c3c;text-decoration:none}
.app-close .nav-icon{width:18px;height:18px}
html.dark .page .brand-header a.app-close{background:#fff;color:#000;border:0}
html.dark .page .brand-header a.app-close:hover{background:#e03c3c;color:#fff}
.tm-row{display:flex;align-items:center;gap:8px;margin-bottom:8px}
.tm-btns{display:flex;gap:8px;margin-top:14px}
.tm-btns .btn{flex:1;min-width:0;margin-top:0}
.tm-day{flex:0 0 84px;min-width:0;text-transform:capitalize;font-size:.85rem}
.tm-row input[type=time]{flex:1 1 0;min-width:0;width:auto;padding:0 8px}
@media (max-width:400px){.tm-day{flex-basis:74px;font-size:.8rem}.tm-row{gap:6px}}
.page .brand-header a.signup-link{font-family:Georgia,serif;font-size:1.15rem;font-style:italic;text-decoration:underline;color:var(--text);white-space:nowrap}
.signup-card input[type=email]{height:42px;font-size:1rem}
.email-collapsed .signup-link,.email-collapsed .signup-card{display:none}
.form-row{display:flex;gap:10px;flex-wrap:wrap;align-items:flex-end}
.col{flex:1;min-width:110px}
label,.control-label{display:block;font-size:.67rem;color:var(--muted);text-transform:uppercase;letter-spacing:.9px;margin:0 0 5px;font-weight:600}
.page input[type=text],.page select,.form-control{height:38px;padding:0 12px;font-size:.85rem}
.form-control:focus{border-color:var(--accent);box-shadow:0 0 0 3px rgba(255,138,31,.2)}
.page input:disabled,.page select:disabled{opacity:.35}
.btn{height:38px;padding:0 16px;font-size:.85rem}
button:disabled,.btn:disabled{opacity:.3;cursor:not-allowed;transform:none;box-shadow:none}
.btn-sm{height:30px;padding:0 12px;font-size:.78rem}
.btn-full{height:44px;padding:0 16px;font-size:.93rem}
.btn-dark{background:#000;color:#fff;box-shadow:none}
.btn-outline-secondary{background:transparent;border:1px solid var(--border);color:var(--muted);box-shadow:none}
.btn-outline-secondary:hover{border-color:var(--accent);color:var(--text);background:var(--surface3)}
.seg-toggle-cb{display:none}
.seg-toggle{display:flex;background:var(--surface2);border-radius:var(--r);padding:3px;gap:2px;border:1px solid var(--border);cursor:pointer;flex-shrink:0}
.seg-toggle div{flex:1;height:28px;display:flex;align-items:center;justify-content:center;padding:0 10px;border-radius:8px;font-size:.8rem;font-weight:600;color:var(--muted);white-space:nowrap;transition:all .15s}
.seg-toggle-cb+.seg-toggle div:first-child{background:#000;color:#fff}
.seg-toggle-cb:checked+.seg-toggle div:first-child{background:none;color:var(--muted)}
.seg-toggle-cb:checked+.seg-toggle div:last-child{background:#000;color:#fff}
.dropdown{position:relative;display:inline-block}
.dropbtn{height:38px;min-width:150px;background:var(--surface2);border:1.5px solid var(--border);color:var(--text);padding:0 12px;border-radius:var(--r);cursor:pointer;font-size:.85rem;transition:border-color .15s;display:inline-flex;align-items:center;gap:4px}
.dropbtn:hover{border-color:var(--accent)}
.dropdown-content{display:none;position:absolute;left:0;top:calc(100% + 4px);background:var(--surface2);border:1px solid var(--border);border-radius:var(--r);z-index:10;box-shadow:var(--shadow);padding:10px;min-width:280px}
.dropdown.open .dropdown-content{display:block}
.dd-grid{column-count:2;column-gap:8px}
.page .dropdown .dd-grid a{display:block;break-inside:avoid;margin-bottom:2px;padding:5px 8px;color:var(--text);font-size:.85rem;font-weight:500;border-radius:7px;white-space:nowrap}
.page .dropdown .dd-grid a:hover{background:var(--surface3);text-decoration:none}
.page .dropdown .dd-grid a.dd-sel{background:#000;color:#fff}
.dd-ops{margin-top:8px;border-top:1px solid var(--border);padding-top:8px}
.page .dropdown .dd-ops a{display:block;margin-bottom:2px;padding:5px 8px;color:var(--text);text-decoration:none;font-size:.85rem;font-weight:500;border-radius:7px;white-space:nowrap}
.page .dropdown .dd-ops a:hover{background:var(--surface3)}
.page .dropdown .dd-ops a.dd-sel{background:#000;color:#fff}
.btn-check{display:none}
.btn-check+label.btn{display:inline-flex;opacity:.3;transition:opacity .15s}
.btn-check:checked+label.btn{opacity:1}
.color-swatch-btn{width:34px;height:34px;border-radius:9px;border:2px solid var(--border);cursor:pointer;transition:transform .1s,border-color .1s;flex-shrink:0;padding:0}
.color-swatch-btn:hover{transform:scale(1.08)}
.color-swatch-btn.active{border-color:var(--text);box-shadow:0 0 0 2px rgba(0,0,0,.15)}
.line-chip{display:inline-flex;align-items:center;gap:6px;height:32px;padding:0 12px 0 8px;border-radius:20px;border:1px solid var(--border);background:var(--surface2);color:var(--muted);cursor:pointer;font-size:.78rem;font-weight:600;transition:all .15s}
.line-chip .dot{width:12px;height:12px;border-radius:50%;flex-shrink:0}
.btn-check+.line-chip .dot{opacity:.35}
.btn-check:checked+.line-chip{color:var(--text);background:var(--surface)}
.btn-check:checked+.line-chip .dot{opacity:1}
.form-check{padding:2px 0 2px 24px;position:relative}
.form-check-input{position:absolute;left:0;top:3px;accent-color:#000}
.form-check-label{font-size:.83rem;color:var(--text)}
html.dark .seg-toggle-cb+.seg-toggle div:first-child,html.dark .seg-toggle-cb:checked+.seg-toggle div:last-child{background:#fff;color:#000}
html.dark .seg-toggle-cb:checked+.seg-toggle div:first-child{background:none;color:var(--muted)}
html.dark .page .dropdown .dd-grid a.dd-sel,html.dark .page .dropdown .dd-ops a.dd-sel,html.dark .scr-btn.act{background:#fff;color:#000}
html.dark .form-check-input{accent-color:#fff}
table{width:100%;border-collapse:collapse;table-layout:fixed}
td{padding:9px 6px;border-bottom:1px solid var(--border);color:var(--text);font-size:.8rem;vertical-align:middle}
td:first-child{width:44%;color:var(--muted);font-size:.72rem;text-transform:uppercase;letter-spacing:.5px}
tr:last-child td{border-bottom:none}
.noline td{border-bottom:none}
#clock_rows,#slmsgs{border-bottom:1px solid var(--border)}
.card>details>summary:after{content:" \\25BC"}
.card>details[open]>summary:after{content:" \\25B2"}
.grp{margin-bottom:14px}
.grp:last-child{margin-bottom:0}
.grp-title{font-size:.65rem;text-transform:uppercase;letter-spacing:.9px;color:var(--muted);margin-bottom:8px;font-weight:700}
.tt-grid{display:grid;grid-template-columns:1fr 1fr;column-gap:16px}
.tt-grid .toggle-label{text-transform:capitalize}
.page a:hover{text-decoration:underline}
small{font-size:.8rem;color:var(--muted)}
.toggle-row.nb{border-bottom:none;padding-bottom:2px}
.sep{border-top:1px solid var(--border)}
.seg button{height:28px;padding:0 10px}
.scr-btn{height:30px;padding:0 12px;background:var(--surface2);color:var(--muted);border:1px solid var(--border);border-radius:8px;font-size:.8rem;font-weight:700;cursor:pointer;transition:all .15s}
.scr-btn.act{background:#000;color:#fff;border-color:transparent}
.spin{display:inline-block;width:.8rem;height:.8rem;border:2px solid rgba(255,255,255,.35);border-top-color:#fff;border-radius:50%;animation:sp .6s linear infinite}
@keyframes sp{to{transform:rotate(360deg)}}
@keyframes guide-pulse{0%,100%{box-shadow:0 0 0 0 rgba(255,138,31,0)}60%{box-shadow:0 0 0 5px rgba(255,138,31,.35)}}
.page a{text-decoration:none}
.form-control{width:100%;background:var(--surface2);border:1.5px solid var(--border);border-radius:var(--r);color:var(--text);outline:none;transition:border-color .15s,box-shadow .15s;-webkit-appearance:none}"""
