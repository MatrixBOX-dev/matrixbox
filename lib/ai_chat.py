"""The agent console: the /chat page and the routes it calls.

The page posts a message to /chat/send, then calls /chat/step until the reply is complete. The
device answers other requests in between, so it stays responsive. The routes keep answering
while an app runs (their paths are promoted to system routes).
"""
import json

import ampule
import load_settings
import web_components
import web_interface


def _settings():
    import __main__
    return __main__.settings


def _api_settings():
    s = _settings()
    return s.get("ai_key", ""), s.get("ai_model", "")


def _route(rule, method="POST"):
    """Register a /chat route. The function returns the JSON answer. A ValueError or TypeError is
    the caller's mistake (400); anything else is a device error (500)."""
    def register(func):
        def handler(request):
            try:
                return (200, {}, json.dumps(func(request)))
            except (ValueError, TypeError) as e:
                return (400, {}, json.dumps({"error": str(e)}))
            except Exception as e:
                print("chat error:", type(e).__name__)
                return (500, {}, json.dumps({"error": str(e)}))
        ampule.route(rule, method)(handler)
        ampule.promote_to_system_route(rule)
        return func
    return register


@_route("/chat/models")
def _models(request):
    import ai_agent
    data = json.loads(request.body) if request.body else {}
    if not isinstance(data, dict) or not isinstance(data.get("key", ""), str):
        raise ValueError("Expected a key string")
    key = data.get("key", "").strip() or _api_settings()[0]
    return {"models": ai_agent.list_models(key)}


@_route("/chat/prompt")
def _pull_prompt(request):
    import ai_agent
    result = ai_agent.refresh_prompt()
    return {"ok": result == "ok", "result": result}


@_route("/chat/settings")
def _save_settings(request):
    import __main__
    import ai_agent
    data = json.loads(request.body)
    if not isinstance(data, dict):
        raise ValueError("Expected a settings object")
    key, model = data.get("key", ""), data.get("model", "")
    if not isinstance(key, str) or not isinstance(model, str):
        raise ValueError("Expected text values")
    key, model = key.strip(), model.strip()
    current = dict(__main__.settings)
    key = key or current.get("ai_key", "")  # a blank key keeps the stored one
    if not key:
        raise ValueError("Enter an API key")
    if ai_agent.is_github_token(key):
        raise ValueError(ai_agent.GITHUB_MSG)
    if not model:
        raise ValueError("Choose a model")
    if len(key) > 1024 or len(model) > 200:
        raise ValueError("API key or model is too long")
    current.update({"ai_key": key, "ai_model": model})
    if not __main__.savesettings(current):
        raise OSError("Could not save settings. The device filesystem may be read-only.")
    __main__.settings.update(current)
    return {"ok": True, "model": model}


@_route("/chat/send")
def _send(request):
    import ai_agent
    ai_agent.begin(request.body)
    return ai_agent.step(*_api_settings())


@_route("/chat/step")
def _step(request):
    import ai_agent
    return ai_agent.step(*_api_settings())


@_route("/chat/continue")
def _continue(request):
    import ai_agent
    return ai_agent.resume(*_api_settings())


@_route("/chat/cancel")
def _cancel(request):
    import ai_agent
    return ai_agent.cancel()


@_route("/chat/clear")
def _clear(request):
    import ai_agent
    ai_agent.clear_history()
    return {"ok": True}


@_route("/chat/history", "GET")
def _history(request):
    import ai_agent
    return ai_agent.get_history()


@_route("/chat/notes", "GET")
def _notes_get(request):
    import ai_agent
    return {"notes": ai_agent.get_notes()}


@_route("/chat/notes")
def _notes_set(request):
    import ai_agent
    ai_agent.set_notes(request.body)
    return {"ok": True}


# Console look, in the theme's colours. Font and sizes as the Terminal page. The second block
# lays the page out to the full screen height (100dvh: the height really visible on a phone, so
# the input row is not hidden behind the browser's own bottom bar).
_CSS = """<style>
.term{display:flex;flex-direction:column;flex:1;min-height:0;font-family:'Cascadia Mono','Fira Code','Consolas',monospace;font-size:.85rem;line-height:1.6;color:var(--text)}
#chat-setup{flex-shrink:0;border-bottom:1px solid var(--border);padding:8px 14px;background:var(--surface);font-family:'Segoe UI',system-ui,-apple-system,sans-serif}
#chat-setup .setup-head{display:flex;align-items:center;gap:12px}
#chat-setup .setup-text{flex:1 1 auto;min-width:0}
#chat-setup .setup-text[hidden],#chat-setup .setup-body[hidden]{display:none}
#chat-setup .setup-acts{display:flex;gap:6px;flex-wrap:nowrap;flex:none;margin-left:auto;text-transform:none;letter-spacing:0}
#chat-setup .setup-body{margin-top:8px}
#chat-setup .setup-title{margin:0;color:var(--text);font-size:.85rem;font-weight:600}
#chat-setup .setup-help{color:var(--muted);font-size:.75rem;margin:2px 0 0}
#chat-setup .setup-row{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr) auto;gap:8px;align-items:center}
#chat-setup .setup-row input,#chat-setup .setup-row select{width:100%;height:34px;margin:0;padding:0 10px;font-size:.85rem;background:var(--surface2);border:1.5px solid var(--border);border-radius:var(--r);color:var(--text);box-sizing:border-box;min-width:0}
#key-in{-webkit-text-security:disc;text-security:disc}
#key-in:placeholder-shown{-webkit-text-security:none;text-security:none}
@media (max-width:520px){#chat-setup .setup-row{grid-template-columns:minmax(0,1fr) minmax(0,1fr)}#key-save{grid-column:1/-1;justify-self:end}#chat-setup .setup-head{flex-direction:column;align-items:stretch;gap:8px}#chat-setup .setup-acts{order:-1;margin-left:0}#chat-setup .setup-acts .btn{flex:1 1 0;min-width:0;padding-left:4px;padding-right:4px}}
#chat-output{flex:1;overflow-y:auto;padding:14px 16px;white-space:pre-wrap;word-break:break-word;min-height:0}
#chat-output .you{color:var(--accent);margin-top:8px}
#chat-output .ai{margin:2px 0}
#chat-output .tool{color:var(--muted);font-size:.78rem;border-left:2px solid var(--border);padding-left:8px;margin:3px 0}
#chat-output .err{color:#ff7070;margin:2px 0}
#chat-output .note{color:var(--muted);font-size:.8rem;margin:2px 0}
#chat-notes{flex-shrink:0;border-top:1px solid var(--border);padding:4px 14px;font-size:.8rem}
#chat-notes summary{cursor:pointer;color:var(--muted)}
#chat-notes textarea{width:100%;box-sizing:border-box;margin-top:4px;background:var(--surface2);border:1.5px solid var(--border);border-radius:var(--r);color:var(--text);font:inherit;font-size:.85rem;padding:6px;min-height:60px}
#input-row{display:flex;align-items:stretch;padding:10px 14px;padding-bottom:max(10px,env(safe-area-inset-bottom));border-top:1px solid var(--border);background:var(--surface);flex-shrink:0;gap:8px}
#chat-input{flex:1;background:var(--surface2);border:1.5px solid var(--border);border-radius:var(--r);outline:none;color:var(--text);font:inherit;font-size:.88rem;caret-color:var(--accent);padding:9px 12px;resize:none;min-height:38px;max-height:30vh;overflow-y:auto;line-height:1.4;box-sizing:border-box}
#chat-input:focus{border-color:var(--accent);box-shadow:0 0 0 3px rgba(255,138,31,.2)}
#chat-send,#chat-stop,#chat-restart{flex-shrink:0;padding-top:0;padding-bottom:0}
html{height:100%;overflow:hidden}
body{display:flex;flex-direction:column;height:100vh;height:100dvh;min-height:0!important;overflow:hidden;padding-bottom:0!important}
.page{max-width:none!important;margin:0!important;padding:0!important;flex:1;display:flex;flex-direction:column;min-height:0;overflow:hidden}
</style>"""

# The key field is a text field drawn with dots (-webkit-text-security), not type="password":
# browsers offer to save and generate passwords for every password field and ignore
# autocomplete="off" there.
_BODY = """<div class="term">
<div id="chat-setup">
<div class="setup-head">
<div class="setup-text" id="chat-setup-text"@HIDDEN@>
<p class="setup-title">Key &amp; model</p>
<p class="setup-help">Enter a key to load the models. Keys are stored on the device, not encrypted.</p>
</div>
<div class="setup-acts"><button type="button" class="btn btn-sm" id="chat-clear">@@new_chat@@New chat</button><button type="button" class="btn btn-sm" id="chat-pull">@@pull@@Pull prompt</button><button type="button" class="btn btn-sm" id="chat-setup-toggle" aria-controls="chat-setup-body" aria-expanded="@EXPANDED@">@@key@@Key &amp; model</button></div>
</div>
<div class="setup-body" id="chat-setup-body"@HIDDEN@>
<div class="setup-row">
<input type="text" id="key-in" name="mbx-agent-key" autocomplete="off" autocapitalize="off" autocorrect="off" spellcheck="false" data-lpignore="true" data-1p-ignore="true" data-form-type="other" placeholder="Anthropic API key (sk-ant-...)" aria-label="Anthropic API key">
<select id="model-sel" aria-label="Model"></select>
<button type="button" class="btn btn-sm" id="key-save">@@save@@Save</button>
</div>
</div>
</div>
<div id="chat-output"></div>
<details id="chat-notes"><summary>memory notes (sent with every message)</summary>
<textarea id="notes-text" placeholder="Things Claude should always remember, e.g. your preferences, which apps you use."></textarea>
<div><button class="btn btn-sm" id="notes-save">@@save@@Save notes</button></div>
</details>
<div id="input-row">
<textarea id="chat-input" rows="1" spellcheck="false" autocomplete="off" placeholder="Message Claude" title="Enter sends, Shift+Enter starts a new line"></textarea>
<button class="btn btn-sm" id="chat-send">@@send@@Send</button>
<button class="btn btn-sm btn-ghost" id="chat-stop" style="display:none">Stop</button>
<button class="btn btn-sm" id="chat-continue" style="display:none">Continue</button>
<button class="btn btn-sm btn-ghost" id="chat-restart" style="display:none">Restart device</button>
</div>
</div>
<script>
var out=document.getElementById('chat-output'),input=document.getElementById('chat-input'),sendBtn=document.getElementById('chat-send'),stopBtn=document.getElementById('chat-stop'),restartBtn=document.getElementById('chat-restart'),contBtn=document.getElementById('chat-continue');
var busy=false,stopping=false;
var DOING={read_file:'Reading',write_file:'Writing',patch_file:'Editing'},OTHER={list_dir:'Listing folder',delete:'Deleting',mkdir:'Creating folder',disk_usage:'Checking disk space',run_code:'Running code',restart:'Restarting device'};
var keyIn=document.getElementById('key-in'),modelSel=document.getElementById('model-sel'),keySave=document.getElementById('key-save'),SAVED=@MODEL@;
function line(c,t){var d=document.createElement('div');d.className=c;d.textContent=t;out.appendChild(d);out.scrollTop=out.scrollHeight}
function post(u,b){return fetch(u,{method:'POST',body:b||''}).then(function(r){return r.json().then(function(d){if(!r.ok)throw new Error(d.error||('HTTP '+r.status));return d})})}
function toolStatus(r){var w=DOING[r.tool]?DOING[r.tool]+(r.path&&/\\.py$/.test(r.path)?' code':' file'):OTHER[r.tool]||r.tool;var t=r.path?' '+r.path:'';if(r.ok)return w+t+' ... done';return w+t+' failed'+(r.error?': '+r.error:'')}
function cleanText(t){var i=t.lastIndexOf('\\n[');return i>=0&&t.charAt(t.length-1)===']'?t.substring(0,i):t}
function show(d){if(d.reply)line('ai',d.reply);(d.results||[]).forEach(function(r){line('tool',toolStatus(r))});if(d.error)line('err',d.error);if(d.restart_required)restartBtn.style.display=''}
function setBusy(on){busy=on;sendBtn.disabled=on;sendBtn.style.display=on?'none':'';stopBtn.style.display=on?'':'none'}
function loop(d){if(stopping)return;if(d.paused){contBtn.style.display='';return}if(!d.more)return;return post('/chat/step').then(function(nd){show(nd);return loop(nd)})}
function drive(p){busy=true;stopping=false;setBusy(true);contBtn.style.display='none';p.then(function(d){show(d);return loop(d)}).catch(function(e){line('err','Error: '+e.message)}).finally(function(){busy=false;setBusy(false);input.focus()})}
function run(m){line('you','> '+m);drive(post('/chat/send',m))}
function cont(){drive(post('/chat/continue'))}
function send(){var m=input.value.trim();if(!m||busy)return;if(m.length>4000){line('err','Message exceeds 4000 characters.');return}input.value='';autoGrow();run(m)}
function stop(){stopping=true;post('/chat/cancel').then(function(){line('note','Stopped.')}).catch(function(e){line('err','Stop failed: '+e.message)})}
function autoGrow(){input.style.height='auto';input.style.height=Math.min(input.scrollHeight,window.innerHeight*0.3)+'px'}
function fillModels(ids,cur){modelSel.innerHTML='';if(!ids.length){var n=document.createElement('option');n.value='';n.textContent='enter a key to load models';modelSel.appendChild(n);return}ids.forEach(function(id){var o=document.createElement('option');o.value=id;o.textContent=id;if(id===cur)o.selected=true;modelSel.appendChild(o)})}
function loadModels(k){modelSel.disabled=true;return post('/chat/models',JSON.stringify({key:k})).then(function(d){fillModels(d.models,SAVED)}).catch(function(e){line('err','Models: '+e.message)}).finally(function(){modelSel.disabled=false})}
keyIn.addEventListener('change',function(){var k=keyIn.value.trim();if(k)loadModels(k)});
keySave.addEventListener('click',function(){var k=keyIn.value.trim(),m=modelSel.value;keySave.disabled=true;post('/chat/settings',JSON.stringify({key:k,model:m})).then(function(d){SAVED=d.model;keyIn.value='';line('note','Saved. Model: '+d.model)}).catch(function(e){line('err','Save: '+e.message)}).finally(function(){keySave.disabled=false})});
document.getElementById('chat-setup-toggle').addEventListener('click',function(ev){var b=document.getElementById('chat-setup-body'),s=b.hidden;b.hidden=!s;document.getElementById('chat-setup-text').hidden=!s;ev.currentTarget.setAttribute('aria-expanded',String(s))});
fillModels(SAVED?[SAVED]:[],SAVED);
sendBtn.addEventListener('click',send);stopBtn.addEventListener('click',stop);contBtn.addEventListener('click',cont);
restartBtn.addEventListener('click',function(){if(confirm('Restart device?'))fetch('/reset',{method:'POST'})});
input.addEventListener('input',autoGrow);
input.addEventListener('keydown',function(ev){if(ev.key==='Enter'&&!ev.shiftKey){ev.preventDefault();send()}});
document.getElementById('chat-clear').addEventListener('click',function(ev){ev.preventDefault();ev.stopPropagation();if(busy){line('err','Stop the reply first.');return}if(!confirm('Start a new chat? The stored conversation is deleted. Memory notes are kept.'))return;post('/chat/clear').then(function(){out.innerHTML='';line('note','New chat. Memory notes still apply.')}).catch(function(e){line('err',e.message)})});
document.getElementById('chat-pull').addEventListener('click',function(ev){ev.preventDefault();ev.stopPropagation();if(busy){line('err','Wait for the reply to finish.');return}line('note','Pulling the system prompt from the repository...');post('/chat/prompt','').then(function(d){line(d.ok?'note':'err',d.ok?'System prompt updated.':'Pull failed: '+d.result)}).catch(function(e){line('err','Pull failed: '+e.message)})});
document.getElementById('notes-save').addEventListener('click',function(){post('/chat/notes',document.getElementById('notes-text').value).then(function(){line('note','Memory notes saved.')}).catch(function(e){line('err','Notes: '+e.message)})});
fetch('/chat/notes').then(function(r){return r.json()}).then(function(d){document.getElementById('notes-text').value=d.notes||''});
fetch('/chat/history').then(function(r){return r.json()}).then(function(h){if(!h.length){line('note','Hello! I can read, write and change files on this MatrixBox. What would you like to do?');return}h.forEach(function(m){line(m.role==='user'?'you':'ai',m.role==='user'?'> '+m.content:cleanText(m.content))})}).catch(function(e){line('err','History: '+e.message)});
</script>"""

for _name in ("new_chat", "pull", "key", "save", "send"):
    _BODY = _BODY.replace("@@%s@@" % _name, web_components.icon(_name))


def _page_html():
    key, model = _api_settings()
    # The key panel is open only while there is no key yet.
    return (_CSS + _BODY.replace("@HIDDEN@", " hidden" if key else "")
            .replace("@EXPANDED@", "false" if key else "true")
            .replace("@MODEL@", json.dumps(model or "").replace("<", "\\u003c")))


@ampule.route("/chat", method="GET")
def _page(request):
    return (200, {}, web_interface._shell(_page_html(), "Agent", "/chat",
                                          app=bool(load_settings.app_running)))


ampule.promote_to_system_route("/chat")
