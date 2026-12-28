"""MatrixBOX AI agent: Claude works on the board the way it works in a terminal.

It has Python on the board, a file editor, the web and a restart, with no approval step and no
protected files. The page calls begin(msg), then step() until its result has no "more": one
model call per step, so the board answers other requests in between.

Three rules keep this cheap (the same as in the Control center's chat):
  1. The chat only grows. Every message is saved exactly as it was sent or received (Claude's
     thinking too) and sent back unchanged. Anthropic refuses a changed history on current
     models, and a changed history cannot be read from its cache.
  2. The instructions (/system_prompt.md) and the list of tools are the same for every request.
     What changes (the owner's notes) goes into the owner's message.
  3. Every request asks for prompt caching, so a step pays full price only for what is new.

The chat is in /ai_chat.log, one message per line. A request is sent from that file piece by
piece, so the chat is never whole in memory. Messages of the answer in progress wait in memory
and are written together (every write turns the LEDs off for a moment). When the file outgrows
the board's flash, Anthropic writes a summary of the chat and the chat goes on from the summary.
"""
import gc
import json
import os
import time

PROMPT_PATH = "/system_prompt.md"
LOG_PATH = "/ai_chat.log"
OLD_LOG_PATH = "/ai_log.json"     # the chat of the agent before this one: removed, its format is not used
NOTES_PATH = "/ai_notes.txt"
API_URL = "https://api.anthropic.com/v1/messages"
MODELS_URL = "https://api.anthropic.com/v1/models?limit=100"
API_VERSION = "2023-06-01"
COMPACT_BETA = "compact-2026-09-04"                 # the summary of a chat that got too big
FALLBACK_BETA = "server-side-fallback-2026-07-01"   # another model answers when the chosen one declines
MODEL_CHARS = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-._/:"
GITHUB_TOKENS = ("github_pat_", "ghp_", "gho_")
GITHUB_MSG = "Enter an Anthropic API key, not a GitHub token"

FALLBACK_PROMPT = ("You are Claude, working on a MatrixBOX: an ESP32-S3 with CircuitPython and an RGB LED "
                   "matrix. You have full access to the board through your tools. Act, check your work, "
                   "and answer briefly.")

# Sizes that come from the board, not from a wish to limit Claude: its memory and its flash.
MAX_TOKENS = 16000        # the longest one reply may be (a reply is read into memory whole)
API_TIMEOUT = 300         # seconds to wait for one reply
API_TRIES = 3             # tries for one request when Anthropic is busy
RESULT_MAX = 16000        # characters of one tool result; a longer one keeps its start and its end
FETCH_TOKENS = 6000       # the most of one web page Anthropic sends back (it must fit in memory)
TAIL_MAX = 24000          # bytes of new messages held in memory before they are written
LOG_MIN = 40000           # the chat file may always grow to this before it is summarized,
LOG_MAX = 160000          # never past this, and in between to a third of the free flash
SEND_CHUNK = 2048
CHECK_PY_MAX = 48000      # a bigger .py file is not test-compiled after a change (memory)
CUTS_MAX = 4

BUSY_CODES = (408, 409, 429, 500, 502, 503, 504, 529)
THINKING = ("thinking", "redacted_thinking")
AUTO = "[board] "         # starts a message the board wrote itself, not the owner
GO_ON = AUTO + "Your reply was cut off by the length limit of one reply. Go on from exactly where it stopped."
CUT_TOOL = (AUTO + "Your tool call (%s) was cut off by the length limit of one reply, so it did not run: "
            "nothing was written or run. Do it again in smaller parts: create a long file with a first "
            "part and add the rest with insert, and change a file that exists with str_replace.")
AFTER_SUMMARY = (AUTO + "The chat so far was replaced by the summary above, to save space on the board. "
                 "Go on from where the summary ends.")
SUMMARY = ("Summarize this chat inside <summary></summary> tags, for yourself: you go on from the summary "
           "alone. Keep what the owner asked for and what is still open, what you did and found (paths, "
           "names, values, errors), decisions and the owner's wishes. Do not call any tools while writing "
           "this summary; respond with text only.")
RESTART_TEXT = ("The board restarts now. The chat is kept: your next step runs when the board is back, "
                "in about a minute. Names you defined with python are gone after the restart.")

# The same list for every request: a changed list starts the cache again.
TOOLS = [
    {"type": "web_search_20260318", "name": "web_search"},
    {"type": "web_fetch_20260318", "name": "web_fetch", "max_content_tokens": FETCH_TOKENS},
    {"type": "text_editor_20250728", "name": "str_replace_based_edit_tool"},
    {"name": "python",
     "description": "Run Python on the board (CircuitPython on an ESP32-S3) and get what it prints, or "
                    "the error with its traceback. An expression gives its value. The code runs with "
                    "everything the board's main program has (settings, requests, os, the display "
                    "functions of load_screen ...) and may import any module on the board. Names you "
                    "define stay for later calls, until a restart. The board does nothing else while "
                    "the code runs (its web pages and the app on the display wait), so keep loops "
                    "short and bounded.",
     "input_schema": {"type": "object", "properties": {"code": {"type": "string"}}, "required": ["code"]}},
    {"name": "restart",
     "description": "Restart the board, for example to load changed code. The chat is kept and you get "
                    "the next step when the board is back, so you can check that the change works.",
     "input_schema": {"type": "object", "properties": {}}},
]

_LIVE = ("matrix", "display", "window", "palette", "rf_group", "tile_groupgroup")   # rebuilt with the display

_tail = []            # messages not yet on flash, each as the bytes of its line in the chat file
_open = None          # True: an answer is owed (the chat ends with a message for Claude). None: not looked up yet
_notes_seen = None    # the owner's notes as this chat last got them
_cuts = 0             # replies cut off by the length limit in this answer
_no_summary = 0       # after a summary that failed: the chat size at which one is tried again
_env = None           # the names python code runs with
_session = None
OFF = {"model": "", "fallback": False, "compact": False, "hour": False, "auto": False}


# ---------------------------------------------------------------- files and text

def _atomic_write(path, text):
    """Write path + '.tmp', then swap it in: a power cut leaves the old file or the new one."""
    tmp = path + ".tmp"
    with open(tmp, "w") as f:
        f.write(text)
    _swap(tmp, path)


def _swap(tmp, path):
    try:
        os.remove(path)
    except OSError:
        pass
    os.rename(tmp, path)


def _norm(path):
    parts = []
    for p in path.replace("\\", "/").split("/"):
        if p == "..":
            if parts:
                parts.pop()
        elif p not in ("", "."):
            parts.append(p)
    return "/" + "/".join(parts)


def _scrub(text, key):
    """Remove the API key from text that is shown or stored."""
    text = str(text)
    if key and len(key) > 8:
        text = text.replace(key, "[key]")
    return text


def is_github_token(key):
    return any(key.startswith(p) for p in GITHUB_TOKENS)


def _clip(text):
    """A long result keeps its start and its end; the middle is left out, and a line says so."""
    if len(text) <= RESULT_MAX:
        return text
    head, tail = RESULT_MAX * 2 // 3, RESULT_MAX // 3
    return (text[:head] + "\n\n[... %d characters left out here ...]\n\n" % (len(text) - head - tail)
            + text[len(text) - tail:])


def _trace(e):
    try:
        import traceback
        t = traceback.format_exception(e)
        return (t if isinstance(t, str) else "".join(t)).rstrip("\n")
    except Exception:
        return type(e).__name__ + ": " + str(e)


# ---------------------------------------------------------------- prompt and notes

def _load_prompt():
    try:
        with open(PROMPT_PATH) as f:
            return f.read()
    except OSError:
        return FALLBACK_PROMPT


def refresh_prompt():
    """Fetch system_prompt.md from the repository (repository_url) and cache it.
    Returns "ok" or the reason it failed."""
    try:
        import load_settings
        url = load_settings.settings().get("repository_url", "")
        if not url:
            return "no repository_url"
        session = _get_session()
        gc.collect()
        resp = session.get(url.rstrip("/") + "/system_prompt.md")
        if resp.status_code != 200:
            status = resp.status_code
            resp.close()
            return "http %d" % status
        text = resp.text
        resp.close()
        _atomic_write(PROMPT_PATH, text)
        del text
        gc.collect()
        return "ok"
    except Exception as e:
        return str(e)


def get_notes():
    try:
        with open(NOTES_PATH) as f:
            return f.read().strip()
    except OSError:
        return ""


def set_notes(text):
    if not isinstance(text, str):
        raise ValueError("Notes must be text")
    _atomic_write(NOTES_PATH, text.strip())


# ---------------------------------------------------------------- the chat file

def _line(role, content):
    return ('{"role":"%s","content":%s}' % (role, json.dumps(content))).encode("utf-8")


def _add(role, content):
    global _open
    _tail.append(_line(role, content))
    _open = role == "user"


def _file_size():
    try:
        return os.stat(LOG_PATH)[6]
    except OSError:
        return 0


def _chat_size():
    return _file_size() + sum(len(m) + 2 for m in _tail)


def _free():
    st = os.statvfs("/")
    return st[1] * st[3]


def _budget():
    """How big the chat file may get on this board before it is summarized."""
    return max(LOG_MIN, min(LOG_MAX, (_free() + _file_size()) // 3))


def _flush():
    """Writes the messages held in memory to the chat file, in one go."""
    if not _tail:
        return
    size = _file_size()
    need = sum(len(m) + 2 for m in _tail)
    if _free() < need + 8192:
        raise OSError("the board's flash is full (%d bytes free, the chat needs %d)" % (_free(), need))
    with open(LOG_PATH, "ab") as f:
        for i, m in enumerate(_tail):
            if size or i:
                f.write(b",\n")
            f.write(m)
    del _tail[:]


def _save():
    """_flush() for the end of a step: returns the reason when the chat could not be written."""
    try:
        _flush()
    except OSError as e:
        return "Could not save the chat: " + str(e)
    return None


def _is_open():
    """True when the chat ends with a message for Claude (an answer is owed). After a restart this is
    read from the chat file: the start of its last line says who wrote it."""
    global _open
    if _open is None:
        at, pos, head = 0, 0, b""
        try:
            with open(LOG_PATH, "rb") as f:
                while True:
                    b = f.read(SEND_CHUNK)
                    if not b:
                        break
                    i = b.rfind(b"\n")
                    if i >= 0:
                        at = pos + i + 1
                    pos += len(b)
                f.seek(at)
                head = f.read(24)
        except OSError:
            pass
        _open = b'"user"' in head
    return _open


def _messages():
    """Every saved message, oldest first, one at a time."""
    try:
        f = open(LOG_PATH)
    except OSError:
        f = None
    if f:
        try:
            while True:
                line = f.readline()
                if not line:
                    break
                line = line.strip()
                if line.endswith(","):
                    line = line[:-1]
                if line:
                    try:
                        yield json.loads(line)
                    except ValueError:
                        pass
        finally:
            f.close()
    for m in list(_tail):
        yield json.loads(str(m, "utf-8"))


def _drop_thinking():
    """Takes Claude's thinking blocks out of the saved chat, for good. Anthropic ties each thinking
    block to the exact chat and instructions it was made in; after the instructions or the model
    change it can refuse the old blocks. The words and the tool steps stay. Returns how many
    messages changed."""
    _flush()
    n, first, tmp = 0, True, LOG_PATH + ".tmp"
    with open(tmp, "wb") as out:
        for m in _messages():
            c = m["content"]
            if m["role"] == "assistant" and isinstance(c, list):
                kept = [b for b in c if b.get("type") not in THINKING]
                if len(kept) != len(c):
                    n += 1
                    c = kept
                if not c:
                    continue
            if not first:
                out.write(b",\n")
            out.write(_line(m["role"], c))
            first = False
    if n:
        _swap(tmp, LOG_PATH)
    else:
        os.remove(tmp)
    return n


def _tool_note(b):
    """One short line for the page about a tool call."""
    name, a = b.get("name", ""), b.get("input")
    if not isinstance(a, dict):
        a = {}
    if name == "python":
        return "python: " + " ".join(str(a.get("code", "")).split())[:80]
    if name == "str_replace_based_edit_tool":
        return "%s %s" % (a.get("command", "file"), a.get("path", ""))
    if name == "web_search":
        return 'searched the web for "%s"' % str(a.get("query", ""))[:60]
    if name == "web_fetch":
        return "read " + str(a.get("url", "a web page"))[:90]
    return str(name).replace("_", " ")


def get_history():
    """The chat for the page: what the owner wrote, what Claude answered and a line per tool call."""
    out = []
    for m in _messages():
        c = m.get("content")
        if isinstance(c, str):
            c = [{"type": "text", "text": c}]
        if not isinstance(c, list):
            continue
        texts = [b.get("text", "") for b in c if b.get("type") == "text"]
        if m.get("role") == "user":
            # the owner's words are the last text block; tool results and the board's own lines are not shown
            if texts and not texts[-1].startswith(AUTO) and not any(b.get("type") == "tool_result" for b in c):
                out.append({"role": "user", "text": texts[-1]})
            continue
        notes = [_tool_note(b) for b in c if b.get("type") in ("tool_use", "server_tool_use")]
        if any(b.get("type") == "compaction" for b in c):
            notes.insert(0, "the earlier chat was summarized to save space on the board")
        text = "".join(texts).strip()
        if text or notes:
            out.append({"role": "assistant", "text": text, "notes": notes})
    return {"messages": out, "open": bool(_is_open())}


def clear_history():
    global _open, _notes_seen, _cuts, _no_summary
    del _tail[:]
    _open, _notes_seen, _cuts, _no_summary = False, None, 0, 0
    for p in (LOG_PATH, LOG_PATH + ".tmp", OLD_LOG_PATH, OLD_LOG_PATH + ".tmp", OLD_LOG_PATH + ".bad"):
        try:
            os.remove(p)
        except OSError:
            pass


# ---------------------------------------------------------------- the API

def _make_session(requests_module, pool, ssl):
    class _Session(requests_module.Session):
        """Sends a _Body as the library sends a file, in pieces of our size (the library's own are 36 bytes)."""

        @staticmethod
        def _get_file_length(body):
            return body.length

        def _send_file(self, socket, body):
            for piece in body.pieces():
                self._send(socket, piece)

    return _Session(pool, ssl)


def _get_session():
    global _session
    if _session is None:
        import adafruit_requests, adafruit_connection_manager, wifi, socketpool
        pool = socketpool.SocketPool(wifi.radio)
        ssl = adafruit_connection_manager.get_radio_ssl_context(wifi.radio)
        _session = _make_session(adafruit_requests, pool, ssl)
    return _session


class _Body:
    """The request as a file for adafruit_requests: its fixed start, the chat file from flash and the
    newest messages from memory, piece by piece."""
    read = True       # the library takes anything with "read" for a file

    def __init__(self, head):
        self.head = head
        self.n = _file_size()
        self.length = len(head) + self.n + 2
        for i, m in enumerate(_tail):
            self.length += len(m) + (2 if (self.n or i) else 0)

    def pieces(self):
        yield self.head
        if self.n:
            with open(LOG_PATH, "rb") as f:
                left = self.n
                while left:
                    b = f.read(min(SEND_CHUNK, left))
                    if not b:
                        break
                    left -= len(b)
                    yield b
        for i, m in enumerate(_tail):
            if self.n or i:
                yield b",\n"
            for o in range(0, len(m), SEND_CHUNK):
                yield m[o:o + SEND_CHUNK]
        yield b"]}"


def _head(model, summarize):
    """The start of a request, up to the messages, and its beta header. The instructions and the tools
    never change; the cache marks make every step read all earlier steps from the cache."""
    cache = {"type": "ephemeral"} if OFF["hour"] else {"type": "ephemeral", "ttl": "1h"}
    body = {"model": model, "max_tokens": MAX_TOKENS,
            "system": [{"type": "text", "text": _load_prompt(), "cache_control": cache}], "tools": TOOLS}
    betas = []
    if not OFF["compact"]:
        betas.append(COMPACT_BETA)
    if summarize:
        body["compaction"] = {"type": "summarize", "instructions": SUMMARY}
    elif not OFF["fallback"]:
        body["fallbacks"] = "default"
        betas.append(FALLBACK_BETA)
    if not OFF["auto"]:
        body["cache_control"] = cache
    return (json.dumps(body)[:-1] + ',"messages":[').encode("utf-8"), ",".join(betas)


def _post(key, model, summarize):
    """One request. Returns (reply, 200, "", 0) or (None, status, Anthropic's message, seconds to wait)."""
    head, betas = _head(model, summarize)
    headers = {"x-api-key": key, "anthropic-version": API_VERSION, "content-type": "application/json"}
    if betas:
        headers["anthropic-beta"] = betas
    body = _Body(head)
    del head
    gc.collect()
    resp = _get_session().post(API_URL, data=body, headers=headers, timeout=API_TIMEOUT)
    try:
        status = resp.status_code
        if status == 200:
            return resp.json(), 200, "", 0
        text = resp.text
        try:
            detail = json.loads(text)["error"]["message"]
        except (ValueError, KeyError, TypeError):
            detail = text[:300]
        try:
            wait = float(resp.headers.get("retry-after") or 0)
        except (ValueError, TypeError):
            wait = 0
        return None, status, str(detail), wait
    finally:
        resp.close()


def _adapt(detail):
    """Anthropic said no to an extra this model or key does not have: leave it out from now on.
    True: try again."""
    d = detail.lower()
    if "fallback" in d and not OFF["fallback"]:
        OFF["fallback"] = True
    elif ("compact" in d or "context_management" in d) and not OFF["compact"]:
        OFF["compact"] = True
    elif "ttl" in d and not OFF["hour"]:
        OFF["hour"] = True
    elif "cache_control" in d and not OFF["auto"]:
        OFF["auto"] = True
    elif ("web_search" in d or "web_fetch" in d) and TOOLS[0]["type"] != "web_search_20250305":
        TOOLS[0]["type"], TOOLS[1]["type"] = "web_search_20250305", "web_fetch_20250910"   # an older model
    elif "beta" in d and not (OFF["fallback"] and OFF["compact"]):
        OFF["fallback"] = OFF["compact"] = True
    else:
        return False
    print("ai: left out after:", detail[:200])
    return True


def _error_text(status, detail):
    if not status:
        return "Could not reach Anthropic (%s)" % detail
    text = "Anthropic answered %d" % status
    if status in (401, 403):
        text += " (the key was refused: check it under Key & model)"
    elif status == 404:
        text += " (the model was not found: choose another under Key & model)"
    elif status == 429:
        text += " (too many requests, or the limit is reached)"
    return text + (": " + detail[:300] if detail else "")


def _call(key, model, summarize=False):
    """One request to Anthropic, tried again when Anthropic is busy. Returns (reply, None) or
    (None, error text). Errors never contain the key."""
    if not key or not model:
        return None, "Enter an API key and choose a model under Key & model."
    if is_github_token(key):
        return None, GITHUB_MSG
    if not all(c in MODEL_CHARS for c in model):
        return None, "The model ID contains characters that are not allowed."
    if OFF["model"] != model:       # another model: it may have the extras the last one did not
        OFF.update({"model": model, "fallback": False, "compact": False, "hour": False, "auto": False})
    tries, mended = 0, False
    while True:
        try:
            data, status, detail, wait = _post(key, model, summarize)
        except Exception as e:
            data, status, detail, wait = None, 0, type(e).__name__ + ": " + str(e), 0
        gc.collect()
        if data is not None:
            return data, None
        detail = _scrub(detail, key)
        if status == 400 and _adapt(detail):
            continue
        if status == 400 and not mended and ("thinking" in detail or "signature" in detail):
            mended = True           # the instructions or the model changed since Claude's saved thinking
            if _drop_thinking():
                print("ai: thinking taken out of the chat after:", detail[:200])
                continue
        tries += 1
        if status in BUSY_CODES and tries < API_TRIES:
            time.sleep(min(20, wait or (3, 10)[min(tries - 1, 1)]))
            continue
        return None, _error_text(status, detail)


def _usage(data):
    """Tokens of one reply: new input (full price or written to the cache), input read from the cache, output."""
    u = data.get("usage") or {}
    rows = [x for x in (u.get("iterations") or []) if isinstance(x, dict)] or [u]
    used = {"new": 0, "cached": 0, "out": 0}
    for x in rows:
        used["new"] += int(x.get("input_tokens") or 0) + int(x.get("cache_creation_input_tokens") or 0)
        used["cached"] += int(x.get("cache_read_input_tokens") or 0)
        used["out"] += int(x.get("output_tokens") or 0)
    print("ai: %s, in %d new + %d cached, out %d" % (data.get("stop_reason"), used["new"], used["cached"], used["out"]))
    return used


def list_models(key):
    """Model IDs this key can use, newest first. Errors never contain the key."""
    if not isinstance(key, str) or not key.strip():
        raise ValueError("Enter an API key first")
    key = key.strip()
    if is_github_token(key):
        raise ValueError(GITHUB_MSG)
    headers = {"x-api-key": key, "anthropic-version": API_VERSION}
    try:
        r = _get_session().get(MODELS_URL, headers=headers)
        status, text = r.status_code, r.text
        r.close()
    except Exception as e:
        raise ValueError(_scrub(type(e).__name__ + ": " + str(e), key))
    if status != 200:
        raise ValueError(_scrub("Anthropic returned HTTP %d: %s" % (status, text[:200]), key))
    ids = [m["id"] for m in json.loads(text).get("data", [])
           if isinstance(m, dict) and isinstance(m.get("id"), str)]
    if not ids:
        raise ValueError("Anthropic returned no models for this key")
    return sorted(ids, reverse=True)


# ---------------------------------------------------------------- tools
# Each returns (result for Claude, short note for the page, True if it failed).

def _python(args):
    global _env
    code = args.get("code")
    if not isinstance(code, str) or not code.strip():
        return "Give the code to run.", "python", True
    if _env is None:
        from __main__ import __dict__ as _main_names
        _env = dict(_main_names)
    try:
        import load_screen
        for name in _LIVE:
            if hasattr(load_screen, name):
                _env[name] = getattr(load_screen, name)
    except ImportError:
        pass
    out, size = [], [0]

    def _print(*a, **k):
        if size[0] < RESULT_MAX * 4:        # what is printed after that would be left out anyway
            s = k.get("sep", " ").join([str(x) for x in a]) + k.get("end", "\n")
            out.append(s)
            size[0] += len(s)

    _env["print"] = _print
    bad = False
    try:
        try:
            expr = compile(code, "<agent>", "eval")
        except SyntaxError:
            expr = None
        if expr is not None:
            value = eval(expr, _env)
            if value is not None:
                _print(repr(value))
        else:
            exec(code, _env)
    except (Exception, SystemExit) as e:
        bad = True
        out.append(_trace(e))
    text = "".join(out).rstrip("\n")
    del out
    gc.collect()
    return _clip(text) or "(no output)", _tool_note({"name": "python", "input": args}), bad


def _view(p, rng):
    st = os.stat(p)
    if st[0] & 0x4000:
        rows = []
        for n in sorted(os.listdir(p)):
            s = os.stat(p.rstrip("/") + "/" + n)
            rows.append(n + "/" if s[0] & 0x4000 else "%s  (%d bytes)" % (n, s[6]))
        return p + ":\n" + ("\n".join(rows) or "(empty)"), "listed " + p, False
    start, end = 1, -1
    if isinstance(rng, list) and len(rng) == 2:
        try:
            start, end = max(1, int(rng[0])), int(rng[1])
        except (TypeError, ValueError):
            return "view_range is two line numbers, [first, last]; last -1 means the end.", "read " + p, True
    out, used, i, stopped = [], 0, 0, 0
    try:
        with open(p) as f:
            while True:
                line = f.readline()
                if not line:
                    break
                i += 1
                if i < start or stopped or (end != -1 and i > end):
                    continue
                row = "%6d\t%s" % (i, line.rstrip("\r\n"))
                if out and used + len(row) > RESULT_MAX - 200:
                    stopped = i
                    continue
                out.append(row[:RESULT_MAX - 200])
                used += len(row) + 1
    except UnicodeError:
        return ("This is not a text file (%d bytes). Look at its bytes with python: open(path, 'rb')." % st[6],
                "read " + p, True)
    if start > i:
        return "The file has %d lines." % i, "read " + p, False
    text = "\n".join(out)
    if stopped:
        text += "\n[lines %d-%d of %d. Go on with view_range [%d, -1].]" % (start, stopped - 1, i, stopped)
    return text or "(the file is empty)", "read " + p, False


def _find(p, old):
    """How many times old is in the file, and where the first one starts. Read in pieces."""
    count, first, pos, buf = 0, -1, 0, b""
    with open(p, "rb") as f:
        while True:
            chunk = f.read(SEND_CHUNK)
            if not chunk:
                break
            buf += chunk
            i = buf.find(old)
            while i >= 0:
                if not count:
                    first = pos + i
                count += 1
                i = buf.find(old, i + len(old))
            cut = max(0, len(buf) - (len(old) - 1))     # a match can start in the last len(old)-1 bytes
            pos += cut
            buf = buf[cut:]
    return count, first


def _splice(p, at, cut, new):
    """Writes the file again with `cut` bytes at byte `at` replaced by new. Returns the line of `at`."""
    tmp, line = p + ".tmp", 1
    with open(p, "rb") as f, open(tmp, "wb") as out:
        left = at
        while left:
            b = f.read(min(SEND_CHUNK, left))
            if not b:
                break
            line += b.count(b"\n")
            out.write(b)
            left -= len(b)
        out.write(new)
        f.seek(at + cut)
        while True:
            b = f.read(SEND_CHUNK)
            if not b:
                break
            out.write(b)
    _swap(tmp, p)
    return line


def _line_start(p, n):
    """The byte where line n+1 starts. Returns (byte, line ends found up to it, file size, the file's
    last byte, True if the file has Windows line ends)."""
    off, seen, pos, last, crlf = 0, 0, 0, b"\n", False
    with open(p, "rb") as f:
        while True:
            b = f.read(SEND_CHUNK)
            if not b:
                break
            crlf = crlf or b"\r\n" in b
            i = -1
            while seen < n:
                i = b.find(b"\n", i + 1)
                if i < 0:
                    break
                seen += 1
                off = pos + i + 1
            pos += len(b)
            last = b[-1:]
    return off, seen, pos, last, crlf


def _compiles(p):
    """A line for Claude when a changed .py file does not compile. The file is written either way."""
    if not p.endswith(".py"):
        return ""
    try:
        if os.stat(p)[6] > CHECK_PY_MAX:
            return ""
        gc.collect()
        with open(p) as f:
            compile(f.read(), p, "exec")
    except SyntaxError as e:
        return "\nWarning: the file does not compile as it is now:\n" + _trace(e)
    except (MemoryError, OSError):
        pass
    finally:
        gc.collect()
    return ""


def _editor(args):
    """Anthropic's text editor tool, on the board's files."""
    cmd, path = args.get("command"), args.get("path")
    if not isinstance(path, str) or not path:
        return "Give the path of the file.", "editor", True
    p = _norm(path)
    try:
        if cmd == "view":
            return _view(p, args.get("view_range"))
        if cmd == "create":
            text = args.get("file_text")
            if not isinstance(text, str):
                return "Give the content as file_text.", "write " + p, True
            import load_settings
            load_settings.make_dirs(p[:p.rfind("/")])
            with open(p, "w") as f:
                f.write(text)
            return "Wrote %s (%d bytes).%s" % (p, os.stat(p)[6], _compiles(p)), "wrote " + p, False
        if cmd == "str_replace":
            old, new = args.get("old_str"), args.get("new_str", "")
            if not isinstance(old, str) or not old or not isinstance(new, str):
                return "Give old_str (the exact text now in the file) and new_str.", "change " + p, True
            old, new = old.encode("utf-8"), new.encode("utf-8")
            n, at = _find(p, old)
            if n == 0 and b"\n" in old and b"\r\n" not in old:      # a file with Windows line ends: match and write it its way
                old2 = old.replace(b"\n", b"\r\n")
                n, at = _find(p, old2)
                if n:
                    old, new = old2, new.replace(b"\r\n", b"\n").replace(b"\n", b"\r\n")
            if n == 0:
                return ("Nothing was changed: old_str is not in " + p + ". View that part of the file and copy "
                        "it exactly, with its spaces."), "change " + p + " (no match)", True
            if n > 1:
                return ("Nothing was changed: old_str is in the file %d times. Give more of the text around "
                        "it, so it is there once." % n), "change " + p + " (no match)", True
            line = _splice(p, at, len(old), new)
            return "Changed %s at line %d.%s" % (p, line, _compiles(p)), "changed " + p, False
        if cmd == "insert":
            new = args.get("insert_text", args.get("new_str"))
            try:
                n = int(args.get("insert_line"))
            except (TypeError, ValueError):
                n = -1
            if not isinstance(new, str) or n < 0:
                return "Give insert_line (0 puts it at the top) and insert_text.", "change " + p, True
            off, seen, size, last, crlf = _line_start(p, n)
            if not new.endswith("\n"):
                new += "\n"
            if seen < n:
                if seen != n - 1 or not size or last == b"\n":
                    return "The file has %d lines." % (seen + (1 if size and last != b"\n" else 0)), "change " + p, True
                off, new = size, "\n" + new         # after a last line that has no line end
            if crlf:
                new = new.replace("\r\n", "\n").replace("\n", "\r\n")
            _splice(p, off, 0, new.encode("utf-8"))
            return "Added the text to %s after line %d.%s" % (p, n, _compiles(p)), "changed " + p, False
    except OSError as e:
        return "%s: %s (%s)" % (type(e).__name__, e, p), "editor failed on " + p, True
    except MemoryError:
        gc.collect()
        return "The board has not enough memory for this. Work on a smaller part.", "editor failed on " + p, True
    return "Unknown command: use view, create, str_replace or insert.", "editor", True


def _run_tool(name, args):
    if not isinstance(args, dict):
        args = {}
    try:
        if name == "python":
            return _python(args)
        if name == "str_replace_based_edit_tool":
            return _editor(args)
        if name == "restart":
            return RESTART_TEXT, "restarting the board", False
        return "There is no tool called %s." % name, str(name), True
    except Exception as e:
        gc.collect()
        return "The tool failed (%s: %s)." % (type(e).__name__, e), str(name) + " failed", True


# ---------------------------------------------------------------- one answer

def _result(reply="", notes=None, more=False, error=None, restart=False, usage=None):
    return {"reply": reply, "notes": notes or [], "more": more, "error": error, "restart": restart,
            "usage": usage, "open": bool(_open)}


def begin(msg):
    """The owner writes a message. With the first message of a chat, and whenever they have changed,
    Claude also gets the owner's notes."""
    global _notes_seen, _cuts
    if not isinstance(msg, str) or not msg.strip():
        raise ValueError("Enter a message")
    for p in (OLD_LOG_PATH, OLD_LOG_PATH + ".bad"):
        try:
            os.stat(p)
            os.remove(p)
        except OSError:
            pass
    blocks = []
    notes = get_notes()
    if notes != _notes_seen:
        if notes:
            blocks.append({"type": "text", "text": "The owner's memory notes (facts and wishes the owner keeps "
                                                   "for you; they read like this now):\n\n" + notes})
        elif _notes_seen:
            blocks.append({"type": "text", "text": "The owner's memory notes are now empty."})
        _notes_seen = notes
    blocks.append({"type": "text", "text": msg.strip()})
    _cuts = 0
    _add("user", blocks)


def _summarize(key, model):
    """The chat file is too big for the board: Anthropic writes a summary and the chat starts again
    from it. When no summary comes, the chat goes on as it is and this is tried again later."""
    global _open, _no_summary
    size = _chat_size()
    data, err = _call(key, model, True)
    if err:
        _no_summary = size * 5 // 4
        return _result(notes=["the chat could not be summarized (%s)" % err], more=True)
    used = _usage(data)
    block = None
    for b in data.get("content") or []:
        if isinstance(b, dict) and b.get("type") == "compaction" and b.get("content"):
            block = b
    if data.get("stop_reason") != "compaction" or block is None:
        _no_summary = size * 5 // 4
        return _result(notes=["no summary of the chat this time (%s)" % data.get("stop_reason")], more=True, usage=used)
    tmp = LOG_PATH + ".tmp"
    with open(tmp, "wb") as f:
        f.write(_line("assistant", [block]))
        f.write(b",\n")
        f.write(_line("user", [{"type": "text", "text": AFTER_SUMMARY}]))
    _swap(tmp, LOG_PATH)
    del _tail[:]
    _open, _no_summary = True, 0
    return _result(notes=["summarized the chat so far, to save space on the board"], more=True, usage=used)


def _step(key, model):
    global _cuts, _open
    if not _is_open():
        raise ValueError("Nothing to answer: write a message first")
    size = _chat_size()
    if not OFF["compact"] and size > _budget() and size > _no_summary:
        return _summarize(key, model)
    data, err = _call(key, model)
    if err:
        return _result(error="; ".join([e for e in (err, _save()) if e]))
    used = _usage(data)
    stop = data.get("stop_reason")
    content = [b for b in (data.get("content") or []) if isinstance(b, dict)]
    why = (data.get("stop_details") or {}).get("explanation") or ""
    del data
    cut = []
    if stop == "max_tokens":        # a tool call cut off by the length limit has half its input: it never runs
        cut = [str(b.get("name", "")) for b in content if b.get("type") == "tool_use"]
        content = [b for b in content if b.get("type") != "tool_use"]
    text = "".join([b.get("text", "") for b in content if b.get("type") == "text"]).strip()
    notes = [_tool_note(b) for b in content
             if b.get("type") == "server_tool_use" and b.get("name") in ("web_search", "web_fetch")]
    if stop == "refusal":
        return _result(text, notes, error="; ".join([e for e in ("Claude declined to go on with this. " + why, _save()) if e]),
                       usage=used)
    sendable = any(b.get("type") not in THINKING for b in content)     # thinking alone cannot be sent back
    calls = [b for b in content if b.get("type") == "tool_use"]
    if calls:
        results, restart = [], False
        for b in calls:
            out, note, bad = _run_tool(b.get("name", ""), b.get("input"))
            notes.append(note + (" (failed)" if bad and "failed" not in note and "no match" not in note else ""))
            r = {"type": "tool_result", "tool_use_id": b.get("id"), "content": out}
            if bad:
                r["is_error"] = True
            results.append(r)
            restart = restart or b.get("name") == "restart"
        _add("assistant", content)
        _add("user", results)
        err = None
        if restart or sum(len(m) for m in _tail) > TAIL_MAX:
            err = _save()
        return _result(text, notes, more=not restart and not err, error=err, restart=restart and not err, usage=used)
    if stop == "pause_turn":        # Anthropic paused a long web search: send the same turn on
        if sendable:
            _add("assistant", content)
        _open = True
        return _result(text, notes, more=True, usage=used)
    if stop == "max_tokens":
        _cuts += 1
        notes.append((", ".join(cut) + " was cut off by the length limit: it did not run") if cut
                     else "the reply was cut off by the length limit")
        if sendable:
            _add("assistant", content)
        if _cuts >= CUTS_MAX:
            return _result(text + "\n\n(My replies kept running into the length limit, so I stopped here.)",
                           notes, error=_save(), usage=used)
        _add("user", [{"type": "text", "text": CUT_TOOL % ", ".join(cut) if cut else GO_ON}])
        return _result(text, notes, more=True, usage=used)
    if sendable:
        _add("assistant", content)
    return _result(text or "(Claude finished without writing an answer.)", notes, error=_save(), usage=used)


def step(key, model):
    """One model call and the tools it asks for. The page calls this until the result has no "more"."""
    try:
        return _step(key, model)
    except ValueError:
        raise
    except Exception as e:
        gc.collect()
        return _result(error="; ".join([x for x in ("%s: %s" % (type(e).__name__, e), _save()) if x]))


def cancel():
    """The owner pressed Stop: what was done so far is written to the chat file."""
    return _result(error=_save())
