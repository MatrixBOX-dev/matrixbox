"""System stylesheet of the web pages: the light skin, the navbar and the shared rules,
and the dark skin (scoped to html.dark). web_interface.css() returns it; apps add their
own rules after it. Pure CSS in strings: no imports, no settings."""

NAV_CSS = """
#toasts{position:fixed;left:0;right:0;bottom:18px;z-index:300;display:flex;flex-direction:column;align-items:center;gap:8px;pointer-events:none;padding:0 14px}
.toast{pointer-events:auto;max-width:440px;width:100%;background:#000;color:#fff;border-left:5px solid #ff8a1f;border-radius:10px;padding:12px 14px;font-size:.86rem;font-weight:600;line-height:1.35;box-shadow:0 6px 24px rgba(0,0,0,.35);cursor:pointer}
.toast-error{border-left-color:#e03c3c}
.navbar{--text:#fff;--muted:#a8a8a8;--border:rgba(255,255,255,.2);--surface:#0c0c0c;--surface2:#161616;--surface3:#2a2a2a;--shadow:0 4px 24px rgba(0,0,0,.5);position:sticky;top:0;z-index:100;background:#000;padding:0 16px;display:flex;align-items:center;height:52px;gap:6px;backdrop-filter:blur(16px);-webkit-backdrop-filter:blur(16px)}
.nav-brand{color:#fff;margin-right:6px;text-decoration:none;flex-shrink:0}
.mxlogo{display:block;width:94px;height:auto}
.nav-size{background:#fff;color:#000;font-size:.62rem;font-weight:800;letter-spacing:.6px;line-height:1;padding:5px 7px;border-radius:6px;text-decoration:none;margin-right:8px;flex-shrink:0}
.nav-size:hover{opacity:.85}
.nav-sep{color:var(--muted);opacity:.5;margin-right:6px;font-size:.85rem;flex-shrink:0}
.nav-title{font-weight:600;font-size:.9rem;color:var(--muted);min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.nav-link{color:var(--muted);text-decoration:none;font-size:.76rem;padding:5px 9px;border-radius:7px;transition:color .15s,background .15s;font-weight:500}
.nav-link:hover{color:var(--text);background:var(--surface2)}
.nav-spacer{flex:1}
.nav-info{color:var(--muted);font-size:.68rem;letter-spacing:.2px;text-align:center;line-height:1.4;position:absolute;left:50%;transform:translateX(-50%);white-space:nowrap;background:none;border:0;margin:0;padding:0 6px;font-family:inherit;cursor:pointer}
.nav-info .ln{display:block}
.nav-info .ni-perf{display:none}
.nav-info.perf .ni-perf{display:block}
.nav-info.perf .ni-time{display:none}
.wsig path{stroke:rgba(255,255,255,.3)}
.wsig path.on{stroke:#00c853}
.off .wsig path{stroke:#ff4b4b}
.nav-x{color:var(--muted);font-size:1rem;font-weight:700;text-decoration:none;width:32px;height:32px;display:flex;align-items:center;justify-content:center;border-radius:8px;border:1px solid var(--border);background:none;cursor:pointer;transition:color .15s,border-color .15s,background .15s;flex-shrink:0}
.nav-x:hover{color:#ff6060;border-color:rgba(255,96,96,.4);background:rgba(255,96,96,.08)}
.nav-exit{color:var(--text)}
.nav-exit:hover{color:#fff;border-color:#e03c3c;background:#e03c3c}
.nav-menu{position:relative;flex-shrink:0}
.nav-menu-list{display:none;position:absolute;top:46px;right:0;background:var(--surface2);border:1px solid var(--border);border-radius:var(--r);box-shadow:var(--shadow);min-width:170px;padding:6px;flex-direction:column;gap:2px;z-index:101}
.nav-menu-list.open{display:flex}
.nav-menu-list hr{border:0;border-top:1px solid var(--border);margin:4px 0}
.nav-menu-set{padding:4px 10px 6px;display:flex;flex-direction:column;gap:6px}
.nav-menu-lbl{color:var(--muted);font-size:.68rem;font-weight:600}
.nav-seg{display:flex;gap:2px;padding:2px;border:1px solid var(--border);border-radius:8px}
.nav-seg button{flex:1;display:flex;align-items:center;justify-content:center;gap:6px;padding:5px;border:0;border-radius:6px;background:none;color:var(--muted);font:inherit;font-size:.78rem;cursor:pointer}
.nav-seg button:hover{color:var(--text)}
html:not(.dark) .seg-l,html.dark .seg-d{background:var(--surface3);color:var(--text)}
.led-nav .range-wrap{margin-top:0}
.nav-menu-item{color:var(--text);text-decoration:none;font-size:.8rem;padding:8px 10px;border-radius:7px;display:flex;align-items:center;gap:8px;background:none;border:none;width:100%;text-align:left;cursor:pointer;font-family:inherit}
.nav-menu-item:hover{background:var(--surface3)}
.ro-badge{display:inline-block;color:#ff4b4b;font-size:.62rem;font-weight:800;letter-spacing:.8px;padding:2px 6px;border:1px solid rgba(255,75,75,.5);border-radius:5px;background:rgba(255,75,75,.1);margin-right:6px;vertical-align:middle;flex-shrink:0}
.nav-menu-item.reboot-needed{animation:reboot-blink 1s ease-in-out infinite}
.nav-icon{width:18px;height:18px;flex-shrink:0;display:block}
.nav-menu-info{padding:4px 10px 8px;margin-bottom:4px;border-bottom:1px solid var(--border);color:var(--muted);font-size:.68rem;letter-spacing:.2px;line-height:1.4;max-width:220px}
@media (max-width:480px){
.navbar{padding:0 8px;gap:4px}
.nav-brand{margin-right:2px}
.nav-brand .mxlogo{width:84px}
.nav-spacer{display:none}
.nav-info{position:static;transform:none;flex:1;min-width:0;overflow:hidden;padding:0 2px;font-size:.64rem}
}
@media (max-width:350px){.nav-size{display:none}}
.nav-pop{position:relative;flex-shrink:0}
.nav-pop>summary{width:32px;height:32px;display:flex;align-items:center;justify-content:center;border:1px solid var(--border);border-radius:8px;color:var(--muted);list-style:none;cursor:pointer;transition:color .15s,border-color .15s,background .15s}
.nav-pop>summary:hover{color:#fff;border-color:rgba(255,255,255,.5);background:rgba(255,255,255,.08)}
.nav-pop>summary::-webkit-details-marker{display:none}
@media (max-width:480px){
.nav-pop{position:static}
.navbar .nav-pop-panel{right:8px;top:calc(100% + 4px)}
}
.nav-pop[open]>summary{color:var(--text);border-color:var(--accent);margin:0}
.nav-pop>summary.led-off{color:#ff4040;border-color:rgba(255,64,64,.6);background:rgba(255,64,64,.1)}
.led-nav .nav-pop-panel{width:230px}
.nav-pop-panel{--text:#121212;--muted:#6b6b6b;--border:#d8d8d8;--surface:#fff;--surface2:#f6f6f6;--surface3:#ececec;--shadow:0 4px 24px rgba(0,0,0,.25);color:var(--text);position:absolute;right:0;top:calc(100% + 8px);width:min(300px,calc(100vw - 28px));padding:12px;background:var(--surface);border:1px solid var(--border);border-radius:var(--r-lg);box-shadow:var(--shadow);z-index:110;display:flex;flex-direction:column;gap:8px}
.nav-pop-row{display:flex;align-items:center;justify-content:space-between}
.nav-pop-panel label:not(.switch){font-size:.68rem;color:var(--muted);margin:4px 0 0}
.nav-pop-row label{margin:0}
.nav-pop-panel select,.nav-pop-panel input[type="text"],.nav-pop-panel input[type="password"]{width:100%;height:34px;padding:0 8px;font-size:.8rem;color:var(--text);background-color:var(--surface2);border:1px solid var(--border);border-radius:8px;font-family:inherit}
.wifi-nav-rescan{background:none;border:1px solid var(--border);border-radius:6px;color:var(--muted);cursor:pointer;width:28px;height:24px;font-size:.85rem}
.wifi-nav-rescan:hover{color:var(--text)}
.wifi-nav-rescan:disabled{opacity:.4}
.wifi-nav-connect{margin-top:4px;display:inline-flex;align-items:center;justify-content:center;gap:6px;height:34px;border-radius:8px;border:none;background:#000;color:#fff;font-weight:600;cursor:pointer;font-family:inherit}
.wifi-nav-connect:disabled{opacity:.5}
@keyframes reboot-blink{0%,100%{color:#ff6060;border-color:rgba(255,96,96,.7);background:rgba(255,96,96,.15)}50%{color:var(--muted);border-color:var(--border);background:transparent}}
.nav-x.reboot-needed{animation:reboot-blink 1s ease-in-out infinite}
"""


def css():
    return """
:root{--bg:#e9e9e9;--surface:#fff;--surface2:#f6f6f6;--surface3:#ececec;--accent:#ff8a1f;--accent2:#ff8a1f;--text:#121212;--muted:#6b6b6b;--border:#d8d8d8;--r:10px;--r-lg:12px;--shadow:0 2px 10px rgba(0,0,0,.06)}
*{box-sizing:border-box;margin:0;padding:0}
body{background:var(--bg);color:var(--text);font-family:'Segoe UI',system-ui,-apple-system,sans-serif;min-height:100vh;padding-bottom:40px}
""" + NAV_CSS + """
.page{max-width:480px;margin:0 auto;padding:16px 14px}
.logo{text-align:center;padding:26px 0 18px}
.logo h1{font-size:1.8rem;font-weight:800;color:var(--text);letter-spacing:-.5px}
.logo .mxlogo{width:230px;max-width:80%;margin:0 auto}
.card.motd{padding:0;overflow:hidden;border:2px solid var(--accent);box-shadow:0 4px 18px rgba(255,138,31,.35)}
.motd-title{background:var(--accent);color:#000;font-size:.74rem;font-weight:800;letter-spacing:1.4px;padding:8px 14px}
.motd-text{padding:12px 14px;font-size:.95rem;font-weight:600;line-height:1.45;overflow-wrap:anywhere}
.logo p{color:var(--muted);font-size:.82rem;margin-top:6px}
.app-title{padding:22px 16px 6px}
.card{background:var(--surface);border:1px solid var(--border);border-radius:var(--r-lg);padding:16px;margin-bottom:10px;box-shadow:var(--shadow)}
.section-title{font-size:.65rem;color:var(--muted);text-transform:uppercase;letter-spacing:1.4px;font-weight:700;margin-bottom:12px;padding-bottom:8px;border-bottom:1px solid var(--border)}
.app-item,.download-item{display:flex;align-items:center;justify-content:space-between;padding:10px 0;border-bottom:1px solid var(--border)}
.app-item:last-child,.download-item:last-child{border-bottom:none}
.app-name{font-size:.92rem;font-weight:500;text-transform:capitalize;color:var(--text)}
.download-name{font-size:.92rem;font-weight:500;color:var(--text)}
.download-name.not-installed{font-weight:300}
label{display:block;font-size:.67rem;color:var(--muted);text-transform:uppercase;letter-spacing:.9px;margin:13px 0 5px;font-weight:600}
input[type="text"],input[type="password"],select{width:100%;background:var(--surface2);border:1.5px solid var(--border);border-radius:var(--r);padding:10px 12px;color:var(--text);font-size:.93rem;outline:none;transition:border-color .15s,box-shadow .15s;-webkit-appearance:none}
input[type="text"]:focus,input[type="password"]:focus,select:focus{border-color:var(--accent);box-shadow:0 0 0 3px rgba(255,138,31,.2)}
.pw-wrap{position:relative}
.pw-wrap input[type="password"],.pw-wrap input[type="text"],.pw-wrap select{padding-right:38px}
.pw-toggle{position:absolute;right:4px;top:50%;transform:translateY(-50%);background:none;border:none;cursor:pointer;font-size:1rem;line-height:1;padding:6px;color:var(--muted)}
.pw-toggle svg{width:18px;height:18px;display:block}
.pw-toggle .pw-off{display:none}
.pw-toggle.shown .pw-off{display:inline}
.pw-toggle:hover{color:var(--text)}
.pw-toggle.spinning{animation:spin-centered .6s linear infinite}
@keyframes spin-centered{to{transform:translateY(-50%) rotate(360deg)}}
select option{background:var(--surface2)}
/* The dropdown arrow (the browser's own is hidden by appearance:none): black, white in dark mode */
select{background-image:url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='12' height='8' viewBox='0 0 12 8'%3E%3Cpath d='M1 1.5l5 5 5-5' fill='none' stroke='%23000' stroke-width='1.8' stroke-linecap='round' stroke-linejoin='round'/%3E%3C/svg%3E") !important;background-repeat:no-repeat !important;background-position:right 11px center !important;background-size:12px 8px !important;padding-right:32px !important}
.pw-wrap select{background-position:right 40px center !important;padding-right:60px !important}
.range-wrap{display:flex;align-items:center;gap:10px;margin-top:5px}
.range-wrap input[type="range"]{flex:1;-webkit-appearance:none;appearance:none;height:5px;border-radius:3px;background:var(--surface3);outline:none}
.range-wrap input[type="range"]::-webkit-slider-thumb{-webkit-appearance:none;width:18px;height:18px;border-radius:50%;background:#000;cursor:pointer;border:2px solid #fff;box-shadow:0 1px 4px rgba(0,0,0,.3)}
.range-val{min-width:34px;text-align:center;font-size:.85rem;font-weight:700;color:var(--text);background:var(--surface2);padding:3px 7px;border-radius:7px}
.toggle-row{display:flex;align-items:center;justify-content:space-between;gap:12px;padding:10px 0;border-bottom:1px solid var(--border)}
.toggle-row:last-child{border-bottom:none}
.toggle-row label{margin:0}
.app-behavior .toggle-row{border-bottom:none;padding:4px 0 8px}
.toggle-row .toggle-label{font-size:.85rem;color:var(--text);text-transform:none;letter-spacing:0;font-weight:500;flex:1}
.switch{position:relative;display:inline-block;width:42px;height:24px;flex-shrink:0}
.switch input{opacity:0;width:0;height:0;position:absolute}
.switch .slider{position:absolute;cursor:pointer;inset:0;background:#cfcfcf;border-radius:24px;transition:.2s;border:1px solid transparent}
.switch .slider:before{content:"";position:absolute;height:18px;width:18px;left:2px;top:2px;background:#fff;border-radius:50%;transition:.2s}
.switch input:checked+.slider{background:#000}
.switch input:checked+.slider:before{transform:translateX(18px);background:#fff;box-shadow:0 1px 4px rgba(0,0,0,.4)}
details>summary{display:flex;align-items:center;gap:6px;cursor:pointer;color:var(--muted);font-size:.7rem;line-height:1.2;text-transform:uppercase;letter-spacing:1.2px;font-weight:700;list-style:none;padding:4px 0}
details>summary::-webkit-details-marker{display:none}
details>summary .caret{display:inline-block;font-size:.6rem;transition:transform .15s}
details[open]>summary{margin-bottom:8px;color:var(--text)}
details[open]>summary .caret{transform:rotate(180deg)}
.ver-notes{font-size:.71rem;color:#888;margin-top:4px;line-height:1.6}
.ver-notes ul{margin:0;padding-left:16px}
.ver-notes>summary.ver-label{display:inline-flex;font-size:.71rem;text-transform:none;letter-spacing:0;font-weight:700;color:var(--text);padding:1px 0;gap:4px}
.ver-notes[open]>summary.ver-label{margin-bottom:0}
.ver-more>summary{font-size:.68rem;text-transform:none;letter-spacing:0;font-weight:600;padding:2px 0;margin-top:2px}
.ver-more[open]>summary{margin-bottom:0}
.swatch-row{display:flex;align-items:center;gap:8px;margin-top:6px;flex-wrap:wrap}
.color-swatch{width:26px;height:26px;border-radius:7px;border:2px solid var(--border);cursor:pointer;transition:transform .1s,border-color .1s}
.color-swatch:hover,.color-swatch.active{transform:scale(1.15);border-color:#000}
input[type="color"]{width:36px;height:36px;border:2px solid var(--border);border-radius:8px;background:var(--surface2);cursor:pointer;padding:2px;-webkit-appearance:none}
input[type="color"]::-webkit-color-swatch-wrapper{padding:0;border-radius:5px}
input[type="color"]::-webkit-color-swatch{border:none;border-radius:5px}
.btn{display:inline-flex;align-items:center;justify-content:center;gap:6px;padding:9px 18px;border:none;border-radius:var(--r);font-size:.86rem;font-weight:600;cursor:pointer;transition:opacity .15s,transform .1s,box-shadow .15s;color:#fff;background:#000;text-decoration:none;box-shadow:none}
.btn:hover{opacity:.88;transform:translateY(-1px)}
.btn:active{transform:translateY(0);opacity:1;box-shadow:none}
.btn-sm{padding:6px 12px;font-size:.8rem}
/* Icon buttons (Apps page): the icon alone where there is hover, with the word in a tip above it;
   the icon and the word on a phone (no hover). Colours follow the button (currentColor). */
.ibtn{position:relative;padding:6px 9px}
.ibtn svg{display:block;flex-shrink:0}
@media (hover:hover){.ibtn .ib-t{display:none}
.ibtn:hover::after,.ibtn:focus-visible::after{content:attr(data-tip);position:absolute;bottom:calc(100% + 6px);left:50%;transform:translateX(-50%);background:#000;color:#fff;font-size:.7rem;font-weight:600;padding:4px 8px;border-radius:6px;white-space:nowrap;pointer-events:none;z-index:20}
html.dark .ibtn:hover::after,html.dark .ibtn:focus-visible::after{background:#fff;color:#000}}
@media (hover:none){.ibtn{padding:6px 10px;gap:5px}}
.btn-full{width:100%;padding:12px;font-size:.93rem;margin-top:10px}
.btn-danger{background:linear-gradient(135deg,#e03c3c,#ff6060);color:#fff;box-shadow:0 2px 12px rgba(224,60,60,.3)}
.btn-success{background:#000;color:#fff;box-shadow:none}
.btn-warning{background:#000;color:#fff;box-shadow:none}
.btn-ghost{background:var(--surface2);border:1px solid var(--border);color:var(--text);box-shadow:none}
.btn-ghost:hover{border-color:var(--accent);background:var(--surface3)}
.seg{display:flex;background:var(--surface2);border-radius:var(--r);padding:3px;gap:2px;border:1px solid var(--border)}
.seg button{flex:1;padding:6px 10px;border:none;border-radius:8px;font-size:.8rem;font-weight:600;cursor:pointer;background:none;color:var(--muted);transition:all .15s}
.seg button.on{background:#000;color:#fff}
.field-help{font-size:.75rem;color:var(--muted);line-height:1.5;margin:6px 0 12px}
.field-warn{font-size:.75rem;line-height:1.5;margin:0 0 12px;padding:8px 10px;border-left:3px solid #e03c3c;background:rgba(224,60,60,.08);color:var(--text);border-radius:6px}
.action-row{display:flex;gap:8px;flex-wrap:wrap}.action-row-fill{flex-wrap:nowrap}.action-row-fill .btn{flex:1;min-width:0;padding-left:4px;padding-right:4px;justify-content:center;text-align:center}
.back-btn{display:inline-flex;align-items:center;gap:6px;color:var(--muted);text-decoration:none;font-size:.83rem;padding:8px 13px;border-radius:var(--r);background:var(--surface);border:1px solid var(--border);margin-top:14px;transition:color .15s,border-color .15s}
.back-btn:hover{color:var(--text);border-color:var(--accent)}
.error-msg{color:#ff7070;font-size:.82rem;margin-top:10px;text-align:center}
.page a:not(.btn):not(.back-btn){color:var(--accent);font-weight:600}
@keyframes spin{to{transform:rotate(360deg)}}
/* Update button: orange in the light and the dark skin. While it works it keeps its size and shows a ring that turns. */
.btn-update{background:var(--accent);color:#000}
.btn-update span,html.dark .btn.btn-update span{color:#000 !important}
.btn-spin{display:block;width:14px;height:14px;border:2px solid currentColor;border-top-color:transparent;border-radius:50%;animation:spin .7s linear infinite}
@keyframes store-pulse{0%,100%{box-shadow:0 0 0 0 rgba(255,138,31,0)}60%{box-shadow:0 0 0 5px rgba(255,138,31,.3)}}
.busy-warn{position:fixed;top:52px;left:0;right:0;background:var(--accent);color:#000;text-align:center;font-weight:700;font-size:.86rem;padding:10px;z-index:200;letter-spacing:.3px}
""" + _dark_css()

def _dark_css():
    return """
html.dark{color-scheme:dark;--bg:#111111;--surface:#1a1a1a;--surface2:#252525;--surface3:#2c2c2c;--text:#f5f5f5;--muted:#ababab;--border:#333}
html.dark .nav-pop-panel{--text:#f5f5f5;--muted:#ababab;--surface:#1a1a1a;--surface2:#252525;--surface3:#2c2c2c;--border:#333}
html.dark body, html.dark .page { background:#111111 !important; color:#f5f5f5 !important; }
html.dark .card { background:#1a1a1a !important; color:#f5f5f5 !important; border-color:#333 !important; }
html.dark .section-title, html.dark h1, html.dark h2, html.dark h3, html.dark label, html.dark p, html.dark span:not([style]), html.dark td, html.dark th, html.dark summary { color:#f5f5f5 !important; }
html.dark input, html.dark textarea { background:#252525 !important; color:#ffffff !important; border-color:#555 !important; }
html.dark select { background-color:#252525 !important; background-image:url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='12' height='8' viewBox='0 0 12 8'%3E%3Cpath d='M1 1.5l5 5 5-5' fill='none' stroke='%23fff' stroke-width='1.8' stroke-linecap='round' stroke-linejoin='round'/%3E%3C/svg%3E") !important; color:#ffffff !important; border-color:#555 !important; }
html.dark .switch .slider{background:#3d3d3d}
html.dark .switch input:checked+.slider{background:#fff;border-color:#fff}
html.dark .switch input:checked+.slider:before{background:#000;box-shadow:none}
html.dark .btn:not(.btn-ghost):not(.btn-danger):not(.btn-outline-secondary):not(.btn-update){background:#fff !important;color:#000 !important;box-shadow:none}
html.dark .btn:not(.btn-ghost):not(.btn-danger):not(.btn-outline-secondary):not(.btn-update) span,html.dark .btn:not(.btn-ghost):not(.btn-danger):not(.btn-outline-secondary):not(.btn-update) svg{color:#000 !important}
html.dark .seg button.on{background:#fff;color:#000}
html.dark .range-wrap input[type="range"]::-webkit-slider-thumb{background:#fff;border-color:#000;box-shadow:0 0 0 1px #fff}
html.dark .range-wrap input[type="range"]::-moz-range-thumb{background:#fff;border:2px solid #000}
html.dark .range-val{background:#252525}
html.dark input[type="radio"],html.dark input[type="checkbox"]{accent-color:#fff}
html.dark .wifi-nav-connect{background:#fff;color:#000}
"""
