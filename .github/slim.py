"""Makes the copy of the system that boards download (the `dist` branch): every .py file without its
comments, docstrings and trailing spaces, with one space per indentation level. Nothing else changes.
(The same script as in matrixbox-apps, where it makes the apps' copy.)

- Every line stays on its line, so a line number in a board's error log is the same as in main.
- The text inside strings (the web pages' HTML, CSS and scripts) is never touched.
- Each slimmed file is checked: Python must read it as the same program as the original, statement
  for statement on the same lines. If any file fails the check, nothing is written and the job fails,
  so `dist` keeps its last good copy.

Other files (version files, fonts, pictures) are copied unchanged. The folder .github and the
readme files are left out.

    python slim.py <source folder> <output folder>
"""
import ast
import io
import json, os
import shutil
import sys
import tokenize

SKIP_DIRS = {".git", ".github"}
SKIP_FILES = {"README.md", "LICENSE", "LICENSE.md", ".gitignore"}


def _docstrings(tree):
    """The docstring expressions that can go: the first statement of a module, class or function,
    when something else follows it (so the body never becomes empty)."""
    out = []
    for n in ast.walk(tree):
        if isinstance(n, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
            b = n.body
            if len(b) > 1 and isinstance(b[0], ast.Expr) and isinstance(b[0].value, ast.Constant) \
                    and isinstance(b[0].value.value, str):
                out.append(b[0])
    return out


def _char_col(line, byte_col):
    return len(line.encode("utf-8")[:byte_col].decode("utf-8"))


def slim(src):
    lines = src.split("\n")
    toks = list(tokenize.generate_tokens(io.StringIO(src).readline))
    tree = ast.parse(src)

    # Rows whose start (leading spaces) or end (trailing spaces) lies inside a string.
    keep_start, keep_end = set(), set()
    fstack = []
    def _protect(sr, er):
        for r in range(sr + 1, er + 1): keep_start.add(r)
        for r in range(sr, er): keep_end.add(r)
    for t in toks:
        name = tokenize.tok_name[t.type]
        if name == "FSTRING_START": fstack.append(t.start[0])
        elif name == "FSTRING_END":
            sr = fstack.pop()
            if t.end[0] > sr: _protect(sr, t.end[0])
        elif t.type == tokenize.STRING and t.end[0] > t.start[0]:
            _protect(t.start[0], t.end[0])

    # What goes: comments and docstrings (row, col) spans, in characters.
    cuts = []
    for t in toks:
        if t.type == tokenize.COMMENT:
            cuts.append((t.start, t.end))
    for d in _docstrings(tree):
        sr, er = d.lineno, d.end_lineno
        sc = _char_col(lines[sr - 1], d.col_offset)
        ec = _char_col(lines[er - 1], d.end_col_offset)
        # only when the docstring has its lines to itself
        if lines[sr - 1][:sc].strip() or lines[er - 1][ec:].strip(): continue
        cuts.append(((sr, sc), (er, ec)))
        for r in range(sr, er + 1):
            keep_start.discard(r); keep_end.discard(r)

    # Indentation depth of every row that starts a statement.
    depth_of = {}
    depth = 0
    at_start = True
    for t in toks:
        if t.type == tokenize.INDENT: depth += 1; continue
        if t.type == tokenize.DEDENT: depth -= 1; continue
        if t.type in (tokenize.NL, tokenize.COMMENT, tokenize.ENCODING): continue
        if t.type == tokenize.NEWLINE: at_start = True; continue
        if at_start:
            depth_of[t.start[0]] = depth
            at_start = False

    rows = [list(l) for l in lines]
    for (sr, sc), (er, ec) in sorted(cuts, reverse=True):
        if sr == er:
            del rows[sr - 1][sc:ec]
        else:
            rows[sr - 1] = rows[sr - 1][:sc]
            for r in range(sr + 1, er): rows[r - 1] = []
            rows[er - 1] = rows[er - 1][ec:]
    out = []
    for i, chars in enumerate(rows):
        r = i + 1
        line = "".join(chars)
        if r not in keep_end: line = line.rstrip()
        if r not in keep_start:
            body = line.lstrip(" \t")
            if not body: line = body
            elif r in depth_of: line = " " * depth_of[r] + body
            else: line = body                         # a continuation line inside brackets
        out.append(line)
    # no empty lines at the very end (the file keeps one closing newline)
    while out and out[-1] == "": out.pop()
    return "\n".join(out) + "\n"


def _shape(tree, drop):
    """The program without the dropped docstrings: what it does, and which lines each statement
    and expression sits on."""
    ids = {id(d) for d in drop}
    for n in ast.walk(tree):
        for field in ("body",):
            b = getattr(n, field, None)
            if isinstance(b, list):
                setattr(n, field, [s for s in b if id(s) not in ids])
    lines = [(type(n).__name__, n.lineno) for n in ast.walk(tree) if hasattr(n, "lineno")]
    return ast.dump(tree, include_attributes=False), lines


def check(src, new):
    a = ast.parse(src)
    a_shape = _shape(a, _docstrings(a))
    b = ast.parse(new)
    b_shape = _shape(b, [])
    if a_shape[0] != b_shape[0]: return "the program changed"
    if a_shape[1] != b_shape[1]: return "a statement moved to another line"
    if len(new.split("\n")) > len(src.split("\n")) + 1: return "lines were added"
    compile(new, "slim", "exec")
    return ""


SETTING_TYPES = ("switch", "range", "number", "choice", "multi", "text", "password", "colour", "list", "custom")


def compact_settings(text):
    """settings.json without whitespace, after checking its shape (raises ValueError)."""
    s = json.loads(text)
    if not isinstance(s, dict) or not isinstance(s.get("file"), str) or not isinstance(s.get("sections"), list):
        raise ValueError('needs "file" and "sections"')
    keys = set()
    for sec in s["sections"]:
        if not isinstance(sec, dict) or not isinstance(sec.get("settings"), list):
            raise ValueError('every section needs "settings"')
        for st in sec["settings"]:
            if not isinstance(st, dict) or not st.get("key") or not st.get("label"):
                raise ValueError('every setting needs "key" and "label"')
            if st.get("type") not in SETTING_TYPES:
                raise ValueError("unknown type %r for %s" % (st.get("type"), st["key"]))
            if st["key"] in keys: raise ValueError("key %s twice" % st["key"])
            keys.add(st["key"])
    return json.dumps(s, separators=(",", ":"), ensure_ascii=False) + "\n"


def main(src_dir, out_dir):
    failures = []
    total_in = total_out = 0
    plan = []
    for root, dirs, files in os.walk(src_dir):
        dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS)
        for f in sorted(files):
            if f in SKIP_FILES: continue
            p = os.path.join(root, f)
            rel = os.path.relpath(p, src_dir)
            if f.endswith(".py"):
                with open(p, encoding="utf-8", newline="") as fh: src = fh.read()
                src = src.replace("\r\n", "\n")
                try:
                    new = slim(src)
                    why = check(src, new)
                except Exception as e:
                    why = type(e).__name__ + ": " + str(e)
                if why:
                    failures.append(rel + ": " + why); continue
                total_in += len(src.encode("utf-8")); total_out += len(new.encode("utf-8"))
                plan.append((rel, new))
            elif f == "settings.json":
                # The app's settings as data (app-design.md): checked, and sent without whitespace
                try:
                    with open(p, encoding="utf-8") as fh: new = compact_settings(fh.read())
                except Exception as e:
                    failures.append(rel + ": " + type(e).__name__ + ": " + str(e)); continue
                plan.append((rel, new))
            elif f.endswith(".json"):
                # Other data files (such as departures/operators.json): checked, sent without whitespace
                try:
                    with open(p, encoding="utf-8") as fh: new = json.dumps(json.loads(fh.read()), separators=(",", ":"), ensure_ascii=False) + "\n"
                except Exception as e:
                    failures.append(rel + ": " + type(e).__name__ + ": " + str(e)); continue
                plan.append((rel, new))
            else:
                plan.append((rel, None))
    if failures:
        print("Not written, these files failed the check:")
        for f in failures: print("  " + f)
        sys.exit(1)
    if os.path.exists(out_dir): shutil.rmtree(out_dir)
    for rel, new in plan:
        dst = os.path.join(out_dir, rel)
        os.makedirs(os.path.dirname(dst) or ".", exist_ok=True)
        if new is None: shutil.copyfile(os.path.join(src_dir, rel), dst)
        else:
            with open(dst, "w", encoding="utf-8", newline="\n") as fh: fh.write(new)
    print("Python files: %d bytes -> %d bytes (%d%% smaller)" % (total_in, total_out, 100 - 100 * total_out // max(total_in, 1)))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
