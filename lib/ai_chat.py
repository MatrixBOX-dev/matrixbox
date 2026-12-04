"""Console chat, used by the AI page (/ai) and the chat page (/chat).

Routes (all under /chat):
  GET  /chat            the page (full height, input row at the bottom)
  POST /chat/send       body = message; starts the turn and runs the first step
  POST /chat/step       runs the next model call of the turn in progress
  POST /chat/cancel     stops the turn in progress
  POST /chat/clear      stops and deletes the conversation
  GET  /chat/history    stored conversation (JSON list)
  GET  /chat/notes      owner notes (JSON {"notes": ...})
  POST /chat/notes      body = new notes text

The page calls /chat/send, then /chat/step until the reply is complete. The
device answers other requests between steps, so the device stays responsive.

console_html(embed=True) returns the same console for use inside another page
(the /ai page), at a fixed height. The API key and model come from AI Settings.
"""
import json
import ampule
import load_settings
import web_interface


def _json(code, obj):
    return (code, {}, json.dumps(obj))


def _err(e, code=500):
    return _json(code, {"error": str(e)})


def _main_settings():
    # The same dict the rest of the device (and the old /ai/settings route) uses.
    import __main__
    return __main__.settings


def _provider():
    # Anthropic only: the UI no longer offers other providers.
    s = _main_settings()
    return "anthropic", s.get("ai_key", ""), s.get("ai_model", "")


@ampule.route("/chat/models", method="POST")
def _chat_models(request):
    import ai_agent
    try:
        data = json.loads(request.body) if request.body else {}
        if not isinstance(data, dict) or not isinstance(data.get("key", ""), str):
            raise ValueError("Expected a key string")
        key = data.get("key", "").strip() or _main_settings().get("ai_key", "")
        return _json(200, {"models": ai_agent.list_models(key)})
    except ValueError as e:
        return _err(e, 400)
    except Exception as e:
        print("chat models error:", type(e).__name__)
        return _err(e)


@ampule.route("/chat/prompt", method="POST")
def _chat_prompt(request):
    """Fetch system_prompt.md from the repository (repository_url) and cache it."""
    import ai_agent
    try:
        r = ai_agent._refresh_prompt()
        return _json(200, {"ok": r == "ok", "result": r})
    except Exception as e:
        return _err(e)


@ampule.route("/chat/settings", method="POST")
def _chat_settings(request):
    import __main__
    try:
        data = json.loads(request.body)
        if not isinstance(data, dict):
            raise ValueError("Expected a settings object")
        key, model = data.get("key", ""), data.get("model", "")
        if not isinstance(key, str) or not isinstance(model, str):
            raise ValueError("Expected text values")
        key, model = key.strip(), model.strip()
        current = dict(__main__.settings)
        if not key:
            key = current.get("ai_key", "")   # blank key keeps the stored one
        if not key:
            raise ValueError("Enter an API key")
        if any(key.startswith(p) for p in ("github_pat_", "ghp_", "gho_")):
            raise ValueError("Enter an Anthropic API key, not a GitHub token")
        if not model:
            raise ValueError("Choose a model")
        if len(key) > 1024 or len(model) > 200:
            raise ValueError("API key or model is too long")
        current.update({"ai_provider": "anthropic", "ai_key": key, "ai_model": model})
        if not __main__.savesettings(current):
            return _json(500, {"error": "Could not save settings. The device filesystem may be read-only."})
        __main__.settings.update(current)
        return _json(200, {"ok": True, "model": model})
    except (ValueError, TypeError) as e:
        return _err(e, 400)
    except Exception as e:
        print("chat settings error:", type(e).__name__)
        return _err(e)


def _advance():
    import ai_agent
    provider, key, model = _provider()
    return ai_agent.step(provider, key, model)


@ampule.route("/chat/send", method="POST")
def _chat_send(request):
    import ai_agent
    try:
        ai_agent.begin(request.body)
        return _json(200, _advance())
    except ValueError as e:
        return _err(e, 400)
    except Exception as e:
        print("chat send error:", type(e).__name__)
        return _err(e)


@ampule.route("/chat/step", method="POST")
def _chat_step(request):
    try:
        return _json(200, _advance())
    except ValueError as e:
        return _err(e, 400)
    except Exception as e:
        print("chat step error:", type(e).__name__)
        return _err(e)


@ampule.route("/chat/cancel", method="POST")
def _chat_cancel(request):
    import ai_agent
    try:
        return _json(200, ai_agent.cancel())
    except Exception as e:
        return _err(e)


@ampule.route("/chat/clear", method="POST")
def _chat_clear(request):
    import ai_agent
    try:
        ai_agent.cancel()
        ai_agent.clear_history()
        return _json(200, {"ok": True})
    except Exception as e:
        return _err(e)


@ampule.route("/chat/history", method="GET")
def _chat_history(request):
    import ai_agent
    try:
        return _json(200, ai_agent.get_history())
    except Exception as e:
        return _err(e)


@ampule.route("/chat/notes", method="GET")
def _chat_notes_get(request):
    import ai_agent
    try:
        return _json(200, {"notes": ai_agent.get_notes()})
    except Exception as e:
        return _err(e)


@ampule.route("/chat/notes", method="POST")
def _chat_notes_post(request):
    import ai_agent
    try:
        ai_agent.set_notes(request.body)
        return _json(200, {"ok": True})
    except ValueError as e:
        return _err(e, 400)
    except Exception as e:
        return _err(e)


def _esc(text):
    return (str(text).replace("&", "&amp;").replace("<", "&lt;")
            .replace(">", "&gt;").replace('"', "&quot;"))


# Console look, in the theme's colours. Shared by both pages.
_CSS = """<style>
.term{display:flex;flex-direction:column;min-height:0;font-family:ui-monospace,Consolas,"Courier New",monospace;font-size:.88rem;line-height:1.5;color:var(--text)}
.term-embed{height:62vh;flex:none;border:1px solid var(--border);border-radius:var(--r);overflow:hidden;margin-bottom:12px;background:var(--surface)}
#chat-meta{padding:6px 12px;font-size:.75rem;color:var(--muted);border-bottom:1px solid var(--border);flex-shrink:0;display:flex;justify-content:space-between;gap:8px;flex-wrap:wrap}
#chat-meta a{color:var(--accent)}
#chat-setup{flex-shrink:0;border-bottom:1px solid var(--border);padding:6px 12px;font-size:.82rem}
#chat-setup summary{cursor:pointer;color:var(--muted)}
#chat-setup .setup-row{display:flex;gap:8px;margin:6px 0}
#chat-setup input{flex:1;background:var(--surface2);border:1.5px solid var(--border);border-radius:var(--r);color:var(--text);font:inherit;padding:6px 8px;box-sizing:border-box;min-width:0}
#chat-setup select{width:100%;box-sizing:border-box;background:var(--surface2);border:1.5px solid var(--border);border-radius:var(--r);color:var(--text);font:inherit;font-size:.85rem;max-height:9em;overflow-y:auto}
#chat-setup .setup-help{color:var(--muted);font-size:.75rem;margin:4px 0}
#chat-output{flex:1;overflow-y:auto;padding:8px 12px;white-space:pre-wrap;word-break:break-word;min-height:0}
#chat-output .you{color:var(--accent);margin-top:8px}
#chat-output .ai{margin:2px 0}
#chat-output .tool{color:var(--muted);font-size:.78rem;border-left:2px solid var(--border);padding-left:8px;margin:3px 0}
#chat-output .err{color:#ff7070;margin:2px 0}
#chat-output .note{color:var(--muted);font-size:.8rem;margin:2px 0}
#chat-notes{flex-shrink:0;border-top:1px solid var(--border);padding:4px 12px;font-size:.8rem}
#chat-notes summary{cursor:pointer;color:var(--muted)}
#chat-notes textarea{width:100%;box-sizing:border-box;margin-top:4px;background:var(--surface2);border:1.5px solid var(--border);border-radius:var(--r);color:var(--text);font:inherit;font-size:.85rem;padding:6px;min-height:60px}
#input-row{display:flex;align-items:flex-start;padding:8px 12px;border-top:1px solid var(--border);background:var(--surface);flex-shrink:0;gap:6px}
#prompt{color:var(--accent);font-weight:bold;line-height:1.5;padding-top:4px;flex-shrink:0;user-select:none}
#chat-input{flex:1;background:transparent;border:0;outline:none;color:var(--text);font:inherit;caret-color:var(--accent);padding:4px 0;resize:none;min-height:24px;max-height:30vh;overflow-y:auto;line-height:1.5;box-sizing:border-box}
#chat-send,#chat-stop,#chat-restart{flex-shrink:0}
</style>"""

# Full-height layout, used only by the /chat page.
_FULL_CSS = """<style>
body{display:flex;flex-direction:column;height:100vh;overflow:hidden;padding-bottom:0!important}
.page{max-width:none!important;margin:0!important;padding:0!important;flex:1;display:flex;flex-direction:column;min-height:0;overflow:hidden}
.term{flex:1}
</style>"""

_BODY = """<div class="__CLS__">
<div id="chat-meta"><span>__TITLE__ &middot; <span id="chat-where">__WHERE__</span></span><span><a href="#" id="chat-clear">new chat</a> &middot; <a href="#" id="chat-pull">pull prompt</a> &middot; <a href="#" id="chat-setup-toggle">key &amp; model</a></span></div>
<details id="chat-setup"__SETUP_OPEN__>
<summary>API key and model</summary>
<div class="setup-row">
<input type="password" id="key-in" autocomplete="new-password" placeholder="Anthropic API key (sk-ant-...)">
</div>
<p class="setup-help">Enter a key to load the models. Keys are stored on the device, not encrypted.</p>
<select id="model-sel" size="6"></select>
<div class="setup-row"><button class="btn btn-sm" id="key-save">save</button></div>
</details>
<div id="chat-output"></div>
<details id="chat-notes"><summary>memory notes (sent with every message)</summary>
<textarea id="notes-text" placeholder="Things Claude should always remember, e.g. your preferences, which apps you use."></textarea>
<div><button class="btn btn-sm" id="notes-save">save notes</button></div>
</details>
<div id="input-row">
<span id="prompt">&gt;</span>
<textarea id="chat-input" rows="1" spellcheck="false" autocomplete="off" placeholder="Message Claude (Enter sends, Shift+Enter for a new line)"></textarea>
<button class="btn btn-sm" id="chat-send">send</button>
<button class="btn btn-sm btn-ghost" id="chat-stop" style="display:none">stop</button>
<button class="btn btn-sm btn-ghost" id="chat-restart" style="display:none">restart device</button>
</div>
</div>
<script>
var out = document.getElementById('chat-output');
var input = document.getElementById('chat-input');
var sendBtn = document.getElementById('chat-send');
var stopBtn = document.getElementById('chat-stop');
var restartBtn = document.getElementById('chat-restart');
var busy = false, stopping = false;
var MAX_STEPS = 14;   // safety net on the page; the device also limits tool calls

function line(cls, text) {
  var d = document.createElement('div');
  d.className = cls;
  d.textContent = text;
  out.appendChild(d);
  out.scrollTop = out.scrollHeight;
}

function post(url, body) {
  return fetch(url, {method: 'POST', body: body || ''}).then(function (r) {
    return r.json().then(function (d) {
      if (!r.ok) throw new Error(d.error || ('HTTP ' + r.status));
      return d;
    });
  });
}

function toolStatus(r) {
  // One short line per tool call: what it is doing, not the code or output.
  var isCode = !!(r.path && /\.py$/.test(r.path));
  var what = {
    read_file: isCode ? 'Reading code' : 'Reading file',
    write_file: isCode ? 'Writing code' : 'Writing file',
    patch_file: isCode ? 'Editing code' : 'Editing file',
    list_dir: 'Listing folder',
    delete: 'Deleting',
    mkdir: 'Creating folder',
    disk_usage: 'Checking disk space',
    run_code: 'Running code',
    restart: 'Restarting device'
  }[r.tool] || r.tool;
  var target = r.path ? ' ' + r.path : '';
  if (r.ok) return what + target + ' ... done';
  return what + target + ' failed' + (r.error ? ': ' + r.error : '');
}

// Stored replies end with a short tool summary after a newline and "[": drop it for display.
function cleanText(t) {
  var i = t.lastIndexOf('\\n[');
  return (i >= 0 && t.charAt(t.length - 1) === ']') ? t.substring(0, i) : t;
}

function show(d) {
  if (d.reply) line('ai', d.reply);
  (d.results || []).forEach(function (r) { line('tool', toolStatus(r)); });
  if (d.error) line('err', d.error);
  if (d.restart_required) restartBtn.style.display = '';
}

function setBusy(on) {
  busy = on;
  sendBtn.disabled = on;
  sendBtn.style.display = on ? 'none' : '';
  stopBtn.style.display = on ? '' : 'none';
}

function loop(d, n) {
  if (!d.more || stopping) return;
  if (n >= MAX_STEPS) {
    line('err', 'Stopped after ' + MAX_STEPS + ' steps.');
    return post('/chat/cancel');
  }
  return post('/chat/step').then(function (nd) {
    show(nd);
    return loop(nd, n + 1);
  });
}

function run(msg) {
  busy = true; stopping = false; setBusy(true);
  line('you', '> ' + msg);
  post('/chat/send', msg).then(function (d) {
    show(d);
    return loop(d, 0);
  }).catch(function (e) {
    line('err', 'Error: ' + e.message);
  }).finally(function () {
    busy = false; setBusy(false); input.focus();
  });
}

function send() {
  var msg = input.value.trim();
  if (!msg || busy) return;
  if (msg.length > 4000) { line('err', 'Message exceeds 4000 characters.'); return; }
  input.value = '';
  autoGrow();
  run(msg);
}

function stop() {
  stopping = true;
  post('/chat/cancel').then(function () {
    line('note', 'Stopped.');
  }).catch(function (e) {
    line('err', 'Stop failed: ' + e.message);
  });
}

function autoGrow() {
  input.style.height = 'auto';
  input.style.height = Math.min(input.scrollHeight, window.innerHeight * 0.3) + 'px';
}

var setup = document.getElementById('chat-setup');
var keyIn = document.getElementById('key-in');
var modelSel = document.getElementById('model-sel');
var keySave = document.getElementById('key-save');
var SAVED_MODEL = __MODEL__;

function fillModels(ids, cur) {
  modelSel.innerHTML = '';
  if (!ids.length) {
    var none = document.createElement('option');
    none.value = '';
    none.textContent = 'enter a key to load models';
    modelSel.appendChild(none);
    return;
  }
  ids.forEach(function (id) {
    var o = document.createElement('option');
    o.value = id;
    o.textContent = id;
    if (id === cur) o.selected = true;
    modelSel.appendChild(o);
  });
}

function loadModels(key) {
  modelSel.disabled = true;
  return post('/chat/models', JSON.stringify({key: key})).then(function (d) {
    fillModels(d.models, SAVED_MODEL);
  }).catch(function (e) {
    line('err', 'Models: ' + e.message);
  }).finally(function () {
    modelSel.disabled = false;
  });
}

keyIn.addEventListener('change', function () {
  var k = keyIn.value.trim();
  if (k) loadModels(k);
});
keySave.addEventListener('click', function () {
  var k = keyIn.value.trim(), m = modelSel.value;
  keySave.disabled = true;
  post('/chat/settings', JSON.stringify({key: k, model: m})).then(function (d) {
    SAVED_MODEL = d.model;
    keyIn.value = '';
    document.getElementById('chat-where').textContent = 'Claude / ' + d.model;
    line('note', 'Saved. Model: ' + d.model);
  }).catch(function (e) {
    line('err', 'Save: ' + e.message);
  }).finally(function () {
    keySave.disabled = false;
  });
});
document.getElementById('chat-setup-toggle').addEventListener('click', function (ev) {
  ev.preventDefault();
  setup.open = !setup.open;
});
fillModels(SAVED_MODEL ? [SAVED_MODEL] : [], SAVED_MODEL);

sendBtn.addEventListener('click', send);
stopBtn.addEventListener('click', stop);
restartBtn.addEventListener('click', function () {
  if (confirm('Restart device?')) fetch('/reset', {method: 'POST'});
});
input.addEventListener('input', autoGrow);
input.addEventListener('keydown', function (ev) {
  if (ev.key === 'Enter' && !ev.shiftKey) { ev.preventDefault(); send(); }
});
document.getElementById('chat-clear').addEventListener('click', function (ev) {
  ev.preventDefault();
  if (busy) { line('err', 'Stop the reply first.'); return; }
  if (!confirm('Start a new chat? The stored conversation is deleted. Memory notes are kept.')) return;
  post('/chat/clear').then(function () {
    out.innerHTML = '';
    line('note', 'New chat. Memory notes still apply.');
  }).catch(function (e) { line('err', e.message); });
});
document.getElementById('chat-pull').addEventListener('click', function (ev) {
  ev.preventDefault();
  if (busy) { line('err', 'Wait for the reply to finish.'); return; }
  line('note', 'Pulling the system prompt from the repository...');
  post('/chat/prompt', '').then(function (d) {
    line(d.ok ? 'note' : 'err', d.ok ? 'System prompt updated.' : 'Pull failed: ' + d.result);
  }).catch(function (e) { line('err', 'Pull failed: ' + e.message); });
});
document.getElementById('notes-save').addEventListener('click', function () {
  post('/chat/notes', document.getElementById('notes-text').value).then(function () {
    line('note', 'Memory notes saved.');
  }).catch(function (e) { line('err', 'Notes: ' + e.message); });
});

fetch('/chat/notes').then(function (r) { return r.json(); }).then(function (d) {
  document.getElementById('notes-text').value = d.notes || '';
});
fetch('/chat/history').then(function (r) { return r.json(); }).then(function (h) {
  if (!h.length) { line('note', 'Hello! I can read, write and change files on this MatrixBox. What would you like to do?'); return; }
  h.forEach(function (m) { line(m.role === 'user' ? 'you' : 'ai', m.role === 'user' ? '> ' + m.content : cleanText(m.content)); });
}).catch(function (e) { line('err', 'History: ' + e.message); });
</script>"""


def console_html(embed=False):
    """The console. embed=True gives a fixed-height block for another page."""
    provider, key, model = _provider()
    where = _esc("Claude / %s" % (model or "no model"))
    if not key:
        where += " (no key yet)"
    # Open the key panel when there is no key yet.
    return (_CSS + ("" if embed else _FULL_CSS)
            + _BODY.replace("__CLS__", "term term-embed" if embed else "term")
                   .replace("__TITLE__", "MatrixBOX Claude chat")
                   .replace("__WHERE__", where)
                   .replace("__SETUP_OPEN__", "" if key else " open")
                   .replace("__MODEL__", json.dumps(model or "").replace("<", "\\u003c")))


@ampule.route("/chat", method="GET")
def _chat_page(request):
    in_app = bool(load_settings.app_running)
    return (200, {}, web_interface._shell(console_html(), "MatrixBOX Claude chat", "/chat", app=in_app))
