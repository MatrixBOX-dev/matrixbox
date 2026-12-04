import os, sys, json, tempfile, importlib

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "lib"))
import ai_agent as A

tmp = tempfile.mkdtemp(prefix="aiagent_")
A.LOG_PATH = os.path.join(tmp, "ai_log.json")
A.NOTES_PATH = os.path.join(tmp, "ai_notes.txt")
A.PROMPT_PATH = os.path.join(tmp, "system_prompt.md")
with open(A.PROMPT_PATH, "w") as f:
    f.write("BASE PROMPT")

results = []
def check(name, cond, detail=""):
    results.append((name, bool(cond)))
    print(("PASS " if cond else "FAIL ") + name + ("" if cond else "  -> " + str(detail)))

# ---- 1. path guard
def blocked(p, write):
    try:
        A._guard(p, write)
        return False
    except ValueError:
        return True

check("settings.txt read blocked", blocked("settings.txt", False))
check("traversal to settings blocked", blocked("/lib/../settings.txt", False))
check("double slash settings blocked", blocked("//settings.txt", True))
check("app settings blocked", blocked("/departures/settings.txt", False))
check("flights json blocked", blocked("/flights/flights_settings.json", False))
check("chat log blocked", blocked("/ai_log.json", False))
check("notes blocked", blocked("/ai_notes.txt", True))
check("lib write blocked", blocked("/lib/ai_agent.py", True))
check("lib read allowed", not blocked("/lib/ai_agent.py", False))
check("main.py write blocked", blocked("/main.py", True))
check("main.py read allowed", not blocked("/main.py", False))
check("normal app write allowed", not blocked("/time/code.py", True))
check("normal app read allowed", not blocked("/departures/functions.py", False))
check("time/timesettings still blocked (name contains settings)", blocked("/time/timesettings.txt", False))

# ---- 2. scripted fake model
script = []
seen = []
def fake_api(messages, provider, key, model):
    seen.append([dict(m) for m in messages])
    return script.pop(0), None

A._api_call = fake_api

def text_reply(t):
    return t  # non-native providers: plain JSON text

# turn 1
script.append(json.dumps({"reply": "Hi Sam, noted.", "tools": []}))
r = A.chat("My name is Sam.", "anthropic", "k", "m")
check("turn1 reply", r["reply"] == "Hi Sam, noted." and not r["more"] and r["error"] is None, r)

# turn 2 should see turn 1 in the messages
script.append(json.dumps({"reply": "Your name is Sam.", "tools": []}))
r = A.chat("What is my name?", "anthropic", "k", "m")
sent = seen[-1]
roles = [m["role"] for m in sent]
contents = [m["content"] for m in sent]
check("turn2 reply", r["reply"] == "Your name is Sam.", r)
check("memory: turn1 user message sent in turn2", "My name is Sam." in contents, contents)
check("memory: turn1 assistant reply sent in turn2", "Hi Sam, noted." in contents, contents)
check("messages start with system, then user", roles[0] == "system" and roles[1] == "user", roles)
check("history persisted to disk", len(A.get_history()) == 4, A.get_history())

# ---- 3. memory survives a reload of the module (simulated reboot)
importlib.reload(A)
A.LOG_PATH = os.path.join(tmp, "ai_log.json")
A.NOTES_PATH = os.path.join(tmp, "ai_notes.txt")
A.PROMPT_PATH = os.path.join(tmp, "system_prompt.md")
A._api_call = fake_api
script.append(json.dumps({"reply": "Sam, from memory.", "tools": []}))
A.chat("Still there?", "anthropic", "k", "m")
check("history survives reload", any("My name is Sam." in m["content"] for m in seen[-1]))

# ---- 4. owner notes go into system prompt
A.set_notes("Owner prefers short answers.")
script.append(json.dumps({"reply": "ok", "tools": []}))
A.chat("hello", "anthropic", "k", "m")
check("notes in system prompt", "Owner prefers short answers." in seen[-1][0]["content"])
try:
    A.set_notes("x" * (A.NOTES_MAX + 1))
    check("notes length limit enforced", False)
except ValueError:
    check("notes length limit enforced", True)

# ---- 5. multi-step tool use with step()
A.clear_history()
script.append(json.dumps({"reply": "Deleting it.", "tools": [{"tool": "delete", "args": {"path": "/settings.txt"}}]}))
script.append(json.dumps({"reply": "That file is protected, so I left it.", "tools": []}))
A.begin("delete settings")
s1 = A.step("anthropic", "k", "m")
check("step1 more=True while tools ran", s1["more"] is True, s1)
check("step1 returned tool result", len(s1["results"]) == 1 and s1["results"][0]["ok"] is False, s1["results"])
check("step1 result says protected", "Protected" in s1["results"][0]["error"], s1["results"])
s2 = A.step("anthropic", "k", "m")
check("step2 finishes", s2["more"] is False and s2["complete"] is True and s2["error"] is None, s2)
hist = A.get_history()
check("tool outcome stored in history", "delete FAILED" in hist[-1]["content"], hist[-1])

# ---- 6. cancel mid-turn
script.append(json.dumps({"reply": "Listing.", "tools": [{"tool": "disk_usage", "args": {}}]}))
A.begin("check disk")
A.step("anthropic", "k", "m")
c = A.cancel()
check("cancel returns not complete", c["complete"] is False and c["more"] is False, c)
check("cancel recorded", "[stopped by user]" in A.get_history()[-1]["content"], A.get_history()[-1])
check("cancel clears turn", not A.turn_active())

# ---- 7. step without a turn
try:
    A.step("anthropic", "k", "m")
    check("step without turn raises", False)
except ValueError:
    check("step without turn raises", True)

# ---- 8. restart tool sets restart_required
A.clear_history()
script.append(json.dumps({"reply": "Restarting.", "tools": [{"tool": "restart", "args": {}}]}))
rr = A.chat("restart please", "anthropic", "k", "m")
check("restart_required set", rr["restart_required"] is True, rr)

# ---- 9. key never appears in errors
KEY = "sk-ant-usr-SECRETVALUE123456789"
def boom(messages, provider, key, model):
    raise RuntimeError("request to https://x/?key=" + key + " failed")

# Fresh module instance so the real _api_call is in use (not the fake).
A2 = importlib.import_module("ai_agent")
importlib.reload(A2)
A2.LOG_PATH = os.path.join(tmp, "ai_log.json")
A2.NOTES_PATH = os.path.join(tmp, "ai_notes.txt")
A2.PROMPT_PATH = os.path.join(tmp, "system_prompt.md")
A2._call_provider = boom
resp, err = A2._api_call([{"role": "user", "content": "x"}], "gemini", KEY, "m")
check("error scrubbed of key (exception path)", err and KEY not in err and "[key]" in err, err)
A2._call_provider = lambda *a: (None, "bad " + KEY)
resp, err = A2._api_call([], "anthropic", KEY, "m")
check("error scrubbed of key (returned path)", KEY not in err, err)

# ---- 10. corrupt history is quarantined, not fatal
with open(A2.LOG_PATH, "w") as f:
    f.write("{not json")
h = A2.get_history()
check("corrupt history returns empty", h == [], h)
check("corrupt history kept as .bad", os.path.exists(A2.LOG_PATH + ".bad"))

# ---- 11. history budget + starts with user
A2.clear_history()
big = [{"role": "user" if i % 2 == 0 else "assistant", "content": "w" * 1000} for i in range(30)]
picked = A2._history_for_model(big)
check("history budget respected", sum(len(m["content"]) for m in picked) <= A2.HISTORY_CHARS + A2.MSG_CHARS)
check("history starts with user", picked[0]["role"] == "user", picked[0]["role"])
mixed = [{"role": "assistant", "content": "orphan"}] + big
picked2 = A2._history_for_model(mixed)
check("leading assistant dropped", picked2[0]["role"] == "user")

# ---- 12. tool result shrink for model
long = {"tool": "read_file", "ok": True, "content": "c" * 5000}
v = A2._model_view([long])[0]
check("model view shrinks content", len(v["content"]) < 2200, len(v["content"]))
check("original result untouched", len(long["content"]) == 5000)

# ---- 13. native protocol: tool_call ids are echoed back
A2.clear_history()
native_seen = []
native_script = [
    {"reply": "", "tools": [{"tool": "restart", "args": {}}],
     "message": {"role": "assistant", "content": "", "tool_calls": [
         {"id": "call_1", "type": "function", "function": {"name": "restart", "arguments": "{}"}}]}},
]
def fake_native(messages, provider, key, model):
    native_seen.append(messages)
    return native_script.pop(0), None
A2._api_call = fake_native
r = A2.chat("restart", "openai", "k", "m")
check("native restart flagged", r["restart_required"] is True, r)

# ---- 14. Anthropic native tool use
A3 = importlib.import_module("ai_agent")
importlib.reload(A3)
A3.LOG_PATH = os.path.join(tmp, "ai_log_anth.json")
A3.NOTES_PATH = os.path.join(tmp, "ai_notes_anth.txt")
A3.PROMPT_PATH = os.path.join(tmp, "system_prompt_anth.md")
A3.clear_history()

thinking_text = {"type": "thinking", "thinking": "hmm", "signature": "sig"}
r1 = A3._parse_anthropic({"content": [thinking_text, {"type": "text", "text": "Checking."}]})
check("thinking block skipped, text kept", r1["reply"] == "Checking." and r1["tools"] == [], r1)
check("thinking block kept in message for the API", r1["message"]["content"][0] == thinking_text)

r2 = A3._parse_anthropic({"content": [
    {"type": "text", "text": "Listing."},
    {"type": "tool_use", "id": "toolu_1", "name": "list_dir", "input": {"path": "/"}}]})
check("tool_use parsed with id", r2["tools"] == [{"tool": "list_dir", "args": {"path": "/"}, "id": "toolu_1"}], r2["tools"])

try:
    A3._parse_anthropic({"content": [thinking_text]})
    check("no-text reply raises", False)
except ValueError as e:
    check("no-text error names block types", "thinking" in str(e), str(e))

try:
    A3._parse_anthropic({"content": [{"type": "tool_use", "id": "x", "name": "bogus", "input": {}}]})
    check("unknown tool in anthropic reply rejected", False)
except ValueError:
    check("unknown tool in anthropic reply rejected", True)

anth_script = [
    {"reply": "Looking.", "tools": [{"tool": "disk_usage", "args": {}, "id": "toolu_9"}],
     "message": {"role": "assistant", "content": [
         {"type": "text", "text": "Looking."},
         {"type": "tool_use", "id": "toolu_9", "name": "disk_usage", "input": {}}]}},
    {"reply": "Done.", "tools": [],
     "message": {"role": "assistant", "content": [{"type": "text", "text": "Done."}]}},
]
anth_seen = []
def fake_anth(messages, provider, key, model):
    anth_seen.append([dict(m) for m in messages])
    return anth_script.pop(0), None
A3._api_call = fake_anth
r3 = A3.chat("how full is the disk?", "anthropic", "k", "m")
check("anthropic turn completes", r3["complete"] is True and r3["reply"] == "Done.", r3)
second = anth_seen[1]
tr = second[-1]
check("tool_result sent as user message", tr["role"] == "user" and isinstance(tr["content"], list), tr)
check("tool_result links to tool_use id", tr["content"][0]["tool_use_id"] == "toolu_9", tr)
check("assistant tool_use message precedes result", second[-2]["role"] == "assistant", second[-2]["role"])
check("context size counts block lists", A3._context_chars([{"role": "assistant", "content": [{"type": "text", "text": "x" * 500}]}]) > 400)

# ---- 15. older tool output is compacted, latest step kept whole
big_out = "z" * 2000
old_msgs = [
    {"role": "system", "content": "sys"},
    {"role": "user", "content": "fix dark mode"},
    {"role": "assistant", "content": "", "tool_calls": [{"id": "c1"}]},
    {"role": "tool", "tool_call_id": "c1", "content": big_out},
    {"role": "assistant", "content": "", "tool_calls": [{"id": "c2"}]},
    {"role": "tool", "tool_call_id": "c2", "content": big_out},
]
cv = A3._context_view(old_msgs)
check("older tool output shrunk", len(cv[3]["content"]) < 400, len(cv[3]["content"]))
check("latest tool output kept", cv[5]["content"] == big_out)
check("stored messages untouched", old_msgs[3]["content"] == big_out)
check("compaction shrinks total size", A3._context_chars(cv) < A3._context_chars(old_msgs) - 1000)
anth_msgs = [
    {"role": "user", "content": "go"},
    {"role": "assistant", "content": [{"type": "tool_use", "id": "t1", "name": "read_file", "input": {}}]},
    {"role": "user", "content": [{"type": "tool_result", "tool_use_id": "t1", "content": big_out}]},
    {"role": "assistant", "content": [{"type": "tool_use", "id": "t2", "name": "read_file", "input": {}}]},
    {"role": "user", "content": [{"type": "tool_result", "tool_use_id": "t2", "content": big_out}]},
]
acv = A3._context_view(anth_msgs)
check("anthropic older result shrunk", len(acv[2]["content"][0]["content"]) < 400)
check("anthropic latest result kept", acv[4]["content"][0]["content"] == big_out)
check("anthropic pairing kept", acv[2]["content"][0]["tool_use_id"] == "t1")
gem_msgs = [
    {"role": "user", "content": "go"},
    {"role": "assistant", "content": "{}"},
    {"role": "user", "content": "Tool results: " + big_out},
    {"role": "assistant", "content": "{}"},
]
check("text tool results shrunk", len(A3._context_view(gem_msgs)[2]["content"]) < 400)
check("user text kept when not a tool result", A3._context_view([{"role": "user", "content": "x" * 5000}, {"role": "assistant", "content": "ok"}])[0]["content"] == "x" * 5000)

# ---- 16. thinking blocks are left out of the view (signatures bind the prefix)
think_msgs = [
    {"role": "user", "content": "go"},
    {"role": "assistant", "content": [
        {"type": "thinking", "thinking": "hmm", "signature": "sig1"},
        {"type": "tool_use", "id": "t1", "name": "read_file", "input": {}}]},
    {"role": "user", "content": [{"type": "tool_result", "tool_use_id": "t1", "content": big_out}]},
    {"role": "assistant", "content": [
        {"type": "thinking", "thinking": "again", "signature": "sig2"},
        {"type": "tool_use", "id": "t2", "name": "read_file", "input": {}}]},
]
tv = A3._context_view(think_msgs)
check("thinking dropped from view", all(b["type"] != "thinking" for m in tv if isinstance(m["content"], list) for b in m["content"]), tv)
check("tool_use kept in view", tv[1]["content"][0]["id"] == "t1" and tv[3]["content"][0]["id"] == "t2", tv)
check("thinking kept in stored turn", think_msgs[1]["content"][0]["type"] == "thinking")
check("view stable across calls", A3._context_view(think_msgs) == tv)

# ---- 17. long multi-step Anthropic turn: every request must follow the API's rules
def anthropic_problems(msgs):
    problems = []
    body = msgs[1:] if msgs and msgs[0]["role"] == "system" else msgs
    if not body or body[0]["role"] != "user":
        problems.append("first message is not a user message")
    for i, m in enumerate(body):
        c = m["content"]
        if not c:
            problems.append("empty content at %d" % i)
        if isinstance(c, list):
            for b in c:
                if isinstance(b, dict) and b.get("type") in ("thinking", "redacted_thinking"):
                    problems.append("thinking block sent at %d" % i)
            if m["role"] == "assistant":
                ids = [b["id"] for b in c if isinstance(b, dict) and b.get("type") == "tool_use"]
                if ids:
                    nxt = body[i + 1] if i + 1 < len(body) else {"content": []}
                    nc = nxt["content"] if isinstance(nxt["content"], list) else []
                    got = [b.get("tool_use_id") for b in nc if isinstance(b, dict) and b.get("type") == "tool_result"]
                    if sorted(got) != sorted(ids):
                        problems.append("tool_use/tool_result mismatch after %d" % i)
    if A3._context_chars(msgs) > A3.CONTEXT_LIMIT:
        problems.append("request over CONTEXT_LIMIT: %d" % A3._context_chars(msgs))
    return problems

long_script = []
for k in range(11):
    tid = "toolu_L%d" % k
    long_script.append({"reply": "step %d" % k, "tools": [{"tool": "read_file", "args": {"path": "/x.py", "offset": 0, "limit": 4000}, "id": tid}],
                        "message": {"role": "assistant", "content": [
                            {"type": "thinking", "thinking": "reasoning %d" % k, "signature": "sig%d" % k},
                            {"type": "text", "text": "step %d" % k},
                            {"type": "tool_use", "id": tid, "name": "read_file", "input": {"path": "/x.py", "offset": 0, "limit": 4000}}]}})
long_script.append({"reply": "All done.", "tools": [], "message": {"role": "assistant", "content": [
    {"type": "thinking", "thinking": "finish", "signature": "sigF"},
    {"type": "text", "text": "All done."}]}})
long_seen, long_q = [], list(long_script)

def fake_long(messages, provider, key, model):
    long_seen.append([dict(m) for m in messages])
    return long_q.pop(0), None

_real_exec, _real_api = A3._exec_tools, A3._api_call
A3._exec_tools = lambda calls: [{"tool": c["tool"], "ok": True, "path": "/x.py", "content": "q" * 4000} for c in calls]
A3._api_call = fake_long
try:
    rl = A3.chat("read the file many times", "anthropic", "k", "m")
finally:
    A3._exec_tools, A3._api_call = _real_exec, _real_api
check("long turn completes", rl["complete"] is True and rl["reply"] == "All done.", rl)
bad = [(n, anthropic_problems(m)) for n, m in enumerate(long_seen) if anthropic_problems(m)]
check("every request follows API rules (%d requests)" % len(long_seen), not bad, bad)
check("long turn used 12 model calls", len(long_seen) == 12, len(long_seen))

failed = [n for n, ok in results if not ok]
print("\n%d checks, %d failed" % (len(results), len(failed)))
for n in failed:
    print("  FAILED:", n)
