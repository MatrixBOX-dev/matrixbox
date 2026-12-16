"""Installer of the MatrixBox web interface: installs, updates and deletes apps and the
system from the GitHub repositories, with the progress bar on the display and the
storage checks. Used by web_interface.py (the Apps page and the install routes)."""
import __main__
from __main__ import *


def _fmt_size(b):
    if b < 1024: return str(b) + " B"
    elif b < 1024*1024: return str(b // 1024) + " KB"
    else: return "{:.1f} MB".format(b / (1024*1024))


def _free_space():
    s = os.statvfs("/")
    return s[0] * s[3]  # block size * free blocks


PIECE = 2048      # a downloaded file is kept in pieces of this size (see _get_pieces)


def _get_pieces(resp):
    """The body of a response as a list of pieces of at most PIECE bytes, read straight from the
    connection. A file is never one block in memory: right after a long run the free memory is in
    small pieces, and a large file (the system's web_interface.py is over 80 KB) could not get one
    (as text it even needed two: the bytes, then the text)."""
    pieces = []
    for piece in resp.iter_content(chunk_size=PIECE):
        pieces.append(piece)
    # A connection that drops ends the body early without an error: a file shorter than the
    # server said stops the install (the install route logs why) instead of being written cut off.
    want = resp.headers.get("content-length")
    if want and _size(pieces) != int(want):
        raise OSError("download cut off: " + str(_size(pieces)) + " of " + str(want) + " bytes")
    return pieces


def _size(pieces):
    n = 0
    for p in pieces: n += len(p)
    return n


def _text(pieces):
    # (only for the small files that are read: a version file, a font)
    return b"".join(pieces).decode("utf-8")


def _other_form(fname):
    # A system file in lib comes as .py or, compiled, as .mpy (system 1.038+, see _system_dist).
    # The other form of the same file is removed before the write: CircuitPython imports a .py
    # before an .mpy, so an old .py left next to a new .mpy would still be used.
    f = str(fname)
    if not f.startswith("lib/"): return None
    if f.endswith(".mpy"): return f[:-4] + ".py"
    if f.endswith(".py"): return f[:-3] + ".mpy"
    return None


def _space_needed(downloads, system=False):
    # Bytes of free storage an install needs for these (name, pieces) files, counted from the
    # current folder. A file is written over the one it replaces, so only what it grows by counts
    # (in whole storage blocks). system: the other form of a lib file (.py/.mpy) goes first, so
    # its room comes free too.
    bs = os.statvfs("/")[0] or 512
    blocks = lambda n: (n + bs - 1) // bs
    need = 0
    for fname, data in downloads:
        old = 0
        for f in (str(fname), _other_form(fname) if system else None):
            if not f: continue
            try: old += blocks(os.stat(f)[6])
            except OSError: pass
        need += max(0, blocks(_size(data)) - old) * bs
    return need + 4 * bs      # the new version marker and the folder entries


def _total_space():
    s = os.statvfs("/")
    return s[0] * s[2]  # block size * total blocks


def _draw_progress(current, total, filename, error=False, label="installing"):
    from load_screen import window, pset, font_mini
    w = display.width
    h = display.height

    # Draw filename on line 1 first (line=1 does NOT auto-refresh)
    name = filename.split("/")[-1]
    pprint(name, 1, color="orange", _refresh=False)
    # Draw progress bar (no refresh yet)
    bar_h = 4
    # The bar ends one dark row above the last text row ("Failed" is printed there): the same
    # distance on every display height. (On a 64-high display the text used to touch the bar.)
    _last_row_y = 6 * (int(5 * (h * 1 / 32)) - 1) + 1
    bar_y = min(h - bar_h - 9, _last_row_y - 2 - bar_h)
    bar_x = 1
    bar_w = w - 2
    for px in range(bar_x, bar_x + bar_w):
        pset(px, bar_y, 2)                 # frame in white
        pset(px, bar_y + bar_h, 2)
    for py in range(bar_y, bar_y + bar_h + 1):
        pset(bar_x, py, 2)
        pset(bar_x + bar_w - 1, py, 2)
    fill_w = int((bar_w - 2) * current / max(total, 1))
    for px in range(bar_x + 1, bar_x + 1 + fill_w):
        for py in range(bar_y + 1, bar_y + bar_h):
            pset(px, py, 7)
    # Draw label on line 0 LAST (line=0 auto-refreshes, showing complete frame)
    pprint(label + " " + str(current) + "/" + str(total), 0, color="brightwhite", _clearscreen=False)


def _bootstrapper_urls(app):
    """Returns (raw_url, file_list) if app/__init__.py has a # Bootstraps comment."""
    try:
        raw = api = None
        # Try local file first (reinstall), fall back to main repo (first install)
        content = None
        try:
            with open(load_settings.app_dir(app) + "/__init__.py") as f:
                content = f.read()
        except:
            r = requests.get(apps_base() + app + "/__init__.py", timeout=5)
            if r.status_code == 200:
                content = r.text
            r.close()
        if not content or not content.lstrip().startswith("# Bootstraps"):
            return None, None
        for line in content.split("\n"):
            line = line.strip()
            if line.startswith("_RAW"): raw = line.split('"')[1]
            elif line.startswith("_API"): api = line.split('"')[1]
        if not (raw and api): return None, None
        r = requests.get(api, headers={"User-Agent": "MatrixBOX"}, timeout=10)
        files = [i["path"] for i in json.loads(r.text)["tree"] if i["type"] == "blob"]
        r.close()
        return raw, files
    except: return None, None


# An install from the Apps page is two requests: the download (every file into memory, nothing
# written; the page shows the spinner) and the write (the files to disk; the page shows the bar).
# _staged keeps a download until its write request comes.
_staged = {}


def _key(app):
    return "/" if app == "system" else app


def _install_dir(app, third_party=False):
    """Where an app's files go: the folder it is installed in, or for a new install /apps/<name>.
    A new 3rd party app goes to the top folder: such an app may name its own folder in its code."""
    if load_settings.is_installed(app): return load_settings.app_dir(app)
    return "/" + app if third_party else load_settings.APPS_DIR + "/" + app


def _leave_download():
    try: microcontroller.cpu.frequency = 160000000
    except: pass
    os.chdir("/")


def _download(app, third_party=False, _retried=False, _compiled=True):
    """Step 1 of an install: download every file of the app, each must return 200. Nothing is
    written. Returns what _write() needs, or None when the install stops here (the failure is
    shown on the display and the start page comes back). _compiled: the system's lib files may
    come compiled (_system_dist); False: all as .py from main."""
    if app == "system": app = "/"
    _ext_prefix = ""
    if third_party:
        _ext_raw, _ext_files, _ext_prefix = _third_party_bootstrapper_urls(app)
    else:
        _ext_raw, _ext_files = _bootstrapper_urls(app) if app != "/" else (None, None)
    print("Install: ", app)
    applist = load_settings.latest_available_apps
    _files = _ext_files if _ext_files is not None else applist.get(app, [])
    no_of_files = len(_files)
    print("Applist: ", applist, " Files: ", no_of_files)
    os.chdir("/")
    app_path = "/"
    if app != "/":
        app_path = _install_dir(app, third_party)
        try: load_settings.make_dirs(app_path)
        except Exception as e: print("install folder:", e)
        try: os.chdir(app_path)
        except: pass
    from load_screen import window
    try: microcontroller.cpu.frequency = 240000000
    except: pass
    clearscreen(False)
    downloads = []
    dist = _system_dist() if app == "/" and _compiled else None
    gc.collect()   # a clean heap before the downloads (each file is kept in memory until the write)
    window.fill(0)
    for x, file in enumerate(_files):
        if "/" in file:
            parts = file.split("/")[:-1]
            path = ""
            for part in parts:
                path = path + "/" + part if path else part
                # os.stat is not guarded by the disk-write guard (patches.py); only a real mkdir blanks
                # the LEDs, so make the folder only when it is missing
                try: os.stat(path)
                except OSError:
                    try: os.mkdir(path)
                    except: pass
        print("File: ", file)
        _draw_progress(x, no_of_files, file)
        _url = (_ext_raw + _ext_prefix + file) if _ext_raw else ((apps_base() + app + "/" + file) if app != "/" else (repo_base() + file))
        name = file
        if dist and file[:4] == "lib/" and file[-3:] == ".py" and file[:-3] + ".mpy" in dist[1]:
            name = file[:-3] + ".mpy"
            _url = dist[0] + name
        resp = requests.get(_url)
        print(resp.status_code)
        if name != file:
            # A compiled file: it must come whole, in this board's format, with the size dist.json
            # gave. If not (should not happen: _system_dist checked the copy), the whole system
            # again as .py files from main.
            data = None
            try:
                if resp.status_code == 200: data = _get_pieces(resp)
            except Exception as e: print("compiled file:", e)
            try: resp.close()
            except: pass
            if not data or _size(data) != dist[1][name] or not _mpy_fits(data[0]):
                print("compiled system: falling back to .py")
                downloads = data = None
                gc.collect()
                _leave_download()
                return _download(app, third_party, _retried, _compiled=False)
            downloads.append((name, data))
            data = None
            gc.collect()
            _draw_progress(x + 1, no_of_files, file)
            continue
        if resp.status_code != 200:
            _draw_progress(x + 1, no_of_files, file, True)
            try: resp.close()
            except: pass
            # A file that is gone (404) usually means the file list in memory is from before
            # a release (the version file is renamed on every release). Fetch the list again
            # and, if it changed, start over once with the new one.
            if resp.status_code == 404 and not _retried and _ext_files is None:
                downloads = None
                gc.collect()
                pprint("Updating file list", color="white", line=-1, _refresh=True)
                _fresh = get_updates(force=True)
                if _fresh and _fresh.get(app, []) != _files:
                    load_settings.latest_available_apps = _fresh
                    _leave_download()
                    return _download(app, third_party, _retried=True)
            pprint("Failed", color="white", line=-1, _refresh=True)
            _why = "Install of " + ("system" if app == "/" else str(app)) + " failed: " + file + " (http " + str(resp.status_code) + ")"
            load_settings.notify(_why, "error")
            load_settings.log_error(_why)
            time.sleep(2)   # readable before the start page comes back
            _leave_download()
            _back_to_home_screen()
            return None
        # Every file is kept as it came, in pieces, and written as bytes (text files too: the
        # bytes on the drive are the same as when they went through text).
        data = _get_pieces(resp)
        if "/" not in file and file[0:1] == "v" and file[1:2].isdigit():
            data = [_latest_notes_only(file, _text(data)).encode("utf-8")]
        downloads.append((file, data))
        data = None
        gc.collect()   # the response buffers are not needed any more
        _draw_progress(x + 1, no_of_files, file)
    os.chdir("/")
    gc.collect()
    if app != "/":
        # What the app's version file asks for: a newer system, and the shared fonts it uses
        needs, fonts = _requirements(downloads)
        have = _system_version()
        if needs and have and _ver_num(needs) > _ver_num(have):
            downloads = None
            gc.collect()
            pprint("Update system", color="white", line=-1, _refresh=True)
            _why = str(app) + " needs system v" + needs + " (this board has v" + have + "). Update the system first, then install " + str(app) + "."
            load_settings.notify(_why, "error")
            load_settings.log_error(_why)
            time.sleep(2)
            _leave_download()
            _back_to_home_screen()
            return None
        for x, name in enumerate(fonts):
            fname = "font_" + name + ".py"
            _draw_progress(x, len(fonts), fname, label="fonts")
            resp = requests.get(fonts_base() + fname)
            ok = resp.status_code == 200
            if ok: downloads.append((load_settings.FONTS_DIR + "/" + fname, _get_pieces(resp)))
            _status = resp.status_code
            resp.close()
            gc.collect()
            if not ok:
                downloads = None
                gc.collect()
                _draw_progress(x + 1, len(fonts), fname, True, label="fonts")
                pprint("Failed", color="white", line=-1, _refresh=True)
                _why = "Install of " + str(app) + " failed: font " + fname + " (http " + str(_status) + ")"
                load_settings.notify(_why, "error")
                load_settings.log_error(_why)
                time.sleep(2)
                _leave_download()
                _back_to_home_screen()
                return None
            _draw_progress(x + 1, len(fonts), fname, label="fonts")
    else:
        fonts = []
    return {"app": app, "downloads": downloads, "ext_raw": _ext_raw, "dir": app_path, "fonts": fonts}


def _ver_num(v):
    try: return float(v)
    except (TypeError, ValueError): return 0.0


def _system_version():
    """The system version of this board ("1.020"), from the version file in the top folder."""
    try:
        for f in os.listdir("/"):
            if f[0] == "v" and f[1:2].isdigit(): return f[1:]
    except OSError: pass
    return ""


_FONT_NAME_CHARS = "abcdefghijklmnopqrstuvwxyz0123456789_"


def _latest_notes_only(fname, text):
    """A version file as the board keeps it: everything but the release notes of older versions
    (the description, "system", "fonts" and this version's notes). The Apps page reads the older
    notes from the repository; on the board they only took room (15 KB for Departures)."""
    try: data = json.loads(text)
    except Exception: return text
    if not isinstance(data, dict) or fname not in data: return text
    out = {}
    for k in data:
        if k == fname or not (k[0:1] == "v" and k[1:2].isdigit()): out[k] = data[k]
    return json.dumps(out)


def _requirements(downloads):
    """From an app's version file (JSON): "system", the oldest system version the app runs on,
    and "fonts", the shared fonts it uses (names without font_ and .py: "compact" is
    fonts/font_compact.py). Returns (system version or "", [font names])."""
    for fname, data in downloads:
        fname = str(fname)
        if "/" in fname or fname[0:1] != "v" or not fname[1:2].isdigit(): continue
        try: info = json.loads(data if isinstance(data, str) else _text(data))
        except Exception: return "", []
        if not isinstance(info, dict): return "", []
        needs = info.get("system", "")
        fonts = []
        for name in info.get("fonts", []) or []:
            if isinstance(name, str) and name and all(c in _FONT_NAME_CHARS for c in name) and name not in fonts:
                fonts.append(name)
        return (needs if isinstance(needs, str) else ""), fonts
    return "", []


def app_fonts(app_path):
    """The shared fonts an installed app lists in its version file (names, as in "fonts")."""
    try:
        for f in os.listdir(app_path):
            if f[0] == "v" and f[1:2].isdigit():
                with open(app_path + "/" + f) as fh:
                    return _requirements([(f, fh.read())])[1]
    except Exception as e:
        print("app fonts:", e)
    return []


def _names_in_file(path, needles, found):
    """Adds to the set found each of the texts in needles that the file holds. Read in pieces
    (an app's code can be large), each with the end of the piece before, so a text across two
    pieces is seen."""
    try:
        longest = max(len(n) for n in needles)
        keep = ""
        with open(path) as f:
            while True:
                piece = f.read(2048)
                if not piece: return
                text = keep + piece
                for n in needles:
                    if n not in found and n in text: found.add(n)
                if len(found) == len(needles): return
                keep = text[-(longest - 1):] if longest > 1 else ""
    except Exception as e:
        print("font scan " + path + ":", e)


def _scan_code(path, needles, found, depth=0):
    # the .py files of a folder and of its folders (an app's effects or skins), two levels down
    try: names = os.listdir(path)
    except OSError: return
    for f in names:
        if len(found) == len(needles): return
        p = path + "/" + f
        if f[-3:] == ".py": _names_in_file(p, needles, found)
        elif "." not in f and depth < 2: _scan_code(p, needles, found, depth + 1)


def fonts_in_use(names):
    """Those of the font names that an installed app uses: it lists the font in its version
    file, or names it (font_<name>) in its code. An app that uses a shared font without listing
    it keeps the font too."""
    used = set()
    needles = ["font_" + n for n in names]
    found = set()
    for app in load_settings.installed_apps():
        path = load_settings.app_dir(app)
        for n in app_fonts(path):
            if n in names: used.add(n)
        _scan_code(path, needles, found)
        if len(found) == len(needles): break
    for n in names:
        if "font_" + n in found: used.add(n)
    return used


def remove_unused_fonts(fonts):
    """After an app is deleted: removes from /fonts each of its fonts (the names its version
    file listed) that no installed app uses any more. Fonts the app did not list are never
    touched. Returns the names removed."""
    removed = []
    here = []
    for name in fonts:
        try:
            os.stat(load_settings.FONTS_DIR + "/font_" + name + ".py")
            here.append(name)
        except OSError: pass
    if not here: return removed
    used = fonts_in_use(here)
    for name in here:
        if name in used: continue
        try:
            os.remove(load_settings.FONTS_DIR + "/font_" + name + ".py")
            removed.append(name)
        except OSError as e:
            print("remove font " + name + ":", e)
    return removed


def _same_file(path, pieces):
    """True when the file at path already holds exactly these bytes (a shared font that another
    app installed): it is not written again."""
    try:
        if os.stat(path)[6] != _size(pieces): return False
        data = b"".join(pieces)      # (fonts are small)
        pos = 0
        with open(path, "rb") as f:
            while True:
                piece = f.read(1024)
                if not piece: break
                if data[pos:pos + len(piece)] != piece: return False
                pos += len(piece)
        return pos == len(data)
    except Exception:
        return False


def _drop_empty_folder(app, app_path):
    # A new app whose install stopped before the first file: its folder was made for the
    # download and would stay as an app that cannot start. (rmdir only removes an empty folder.)
    if app == "/" or not app_path or app_path == "/": return
    try: os.chdir("/")
    except Exception: pass
    try: os.rmdir(app_path)
    except OSError: pass


def _write(st):
    """Step 2 of an install: write the downloaded files, then finish the install.
    True when everything was written; False when it stopped (too little storage, or a file
    could not be written): the reason is then on the display, in a message and in the log."""
    app = st["app"]
    downloads = st["downloads"]
    _ext_raw = st["ext_raw"]
    app_path = st.get("dir") or "/"
    error_color = "green"
    from load_screen import window
    try:
        try: microcontroller.cpu.frequency = 240000000
        except: pass
        os.chdir("/")
        if app != "/":
            try: os.chdir(app_path)
            except: pass
        window.fill(0)
        display.refresh()
        # Not enough storage: stop before the first write. A write that runs out of room leaves
        # a cut-off file behind, and the app (or the system) would not start with it.
        try: _need, _free = _space_needed(downloads, app == "/"), _free_space()
        except Exception as e:
            print("space check:", e); _need, _free = 0, 1
        if _need > _free:
            downloads = None
            gc.collect()
            pprint("Storage full", color="white", line=-1, _refresh=True)
            _why = ("Install of " + ("system" if app == "/" else str(app)) + " stopped: not enough storage (" + _fmt_size(_need) + " needed, "
                    + _fmt_size(_free) + " free). Nothing was changed. Delete an app or a downloaded skin and try again.")
            load_settings.notify(_why, "error")
            load_settings.log_error(_why)
            time.sleep(2)
            _drop_empty_folder(app, app_path)
            _back_to_home_screen()
            return False
        if any(str(d[0]).startswith(load_settings.FONTS_DIR + "/") for d in downloads):
            try: load_settings.make_dirs(load_settings.FONTS_DIR)
            except Exception as e: print("fonts folder:", e)
        gc.collect()   # room for the writes
        for fname, data in downloads:
            if str(fname).startswith(load_settings.FONTS_DIR + "/") and _same_file(str(fname), data): continue
            other = _other_form(fname) if app == "/" else None
            if other:
                try: os.remove(other)
                except OSError: pass
            try:
                with open(str(fname), "wb") as f:
                    for piece in data: f.write(piece)
            except Exception as e:
                error_color = "red"
                _why = "Install: could not write " + str(fname) + " (" + str(e) + ")"
                load_settings.notify(_why, "error")
                load_settings.log_error(_why)
            gc.collect()
        downloads = None
        gc.collect()   # the downloaded files are released now
        ok = error_color != "red"
        # A copy of a shared font in the app's own folder (from a version before the app used
        # /fonts) would be imported instead of the shared one: it goes.
        if ok and app != "/":
            for name in st.get("fonts", []):
                try: os.remove(app_path + "/font_" + name + ".py")
                except OSError: pass
    finally:
        try: microcontroller.cpu.frequency = 160000000
        except: pass
        os.chdir("/")
    if not ok:
        # Failed: the old version marker stays, so the Apps page still offers the update, and
        # no restart is asked for.
        _back_to_home_screen()
        return False
    _finish(app, _ext_raw, app_path)
    return True


def _finish(app, _ext_raw, app_path=None):
    if app != "/" and not app_path: app_path = load_settings.app_dir(app)
    # Readme and licence files that older versions downloaded: give the storage back
    for _junk in _REPO_ONLY_FILES:
        try: os.remove(("/" if app == "/" else app_path + "/") + _junk)
        except OSError: pass
    # Update cached version: local now matches remote
    try:
        r_vers = getattr(load_settings, 'remote_versions', {})
        if app == "/":
            r_ver = r_vers.get("/", "")
            if r_ver:
                for _vdir in ("lib", "/"):
                    try:
                        for f in os.listdir(_vdir):
                            if f[0] == "v" and f[1:2].isdigit() and f[1:] != r_ver:
                                try: os.remove((_vdir if _vdir == "/" else _vdir + "/") + f)
                                except: pass
                    except: pass
        else:
            r_ver = r_vers.get(app, "")
            if r_ver:
                for f in os.listdir(app_path):
                    if f[0] == "v" and f[1:2].isdigit() and f[1:] != r_ver:
                        try: os.remove(app_path + "/" + f)
                        except: pass
    except: pass
    if _ext_raw:
        try:
            with open(app_path + "/.installed", "w") as f: f.write("")
        except: pass
    if app == "/":
        # The new system files are used after a restart. The Apps page asks for it; if the
        # user says no, the Restart entry of the menu blinks until the board restarts.
        try:
            with open("reboot_required", "w") as f: f.write("")
        except OSError: pass
    _back_to_home_screen()


def install_app(app, third_party=False, _retried=False):
    """Both steps at once (no page in between)."""
    st = _download(app, third_party, _retried)
    if st is not None:
        _write(st)


def stage_install(app, third_party=False):
    """Step 1 for the Apps page. True when every file is downloaded and waiting for commit_install()."""
    st = _download(app, third_party)
    _staged.pop(_key(app), None)
    if st is None:
        return False
    _staged[_key(app)] = st
    return True


def commit_install(app):
    """Step 2 for the Apps page: write what stage_install() downloaded.
    "written", "failed" (nothing or not everything was written) or "nothing" (nothing waits)."""
    st = _staged.pop(_key(app), None)
    if st is None:
        return "nothing"
    return "written" if _write(st) else "failed"


def _back_to_home_screen():
    # After an install or a delete: the normal start page again (logo, IP, "Select app:"
    # and the first app), with the app list read afresh so a new app is in it.
    load_settings.installed_apps_list = []
    try: __main__.render_home_screen()
    except Exception as e:
        print("home screen:", e)
        window.fill(0)
        __main__.show_logo()


def _repo_api_base():
    """Derive GitHub API repo path from repository_url.
    e.g. 'https://raw.githubusercontent.com/matrixbox/matrixbox/refs/heads/main/'
    -> owner='matrixbox', repo='matrixbox'
    """
    url = settings["repository_url"]
    parts = url.replace("https://", "").split("/")
    return parts[1], parts[2]


_cached_apps = None


# The list of what GitHub offers is kept for ten minutes. (Until system 1.008 it was kept until
# the board restarted: a board that had opened the Apps page once never saw a newer version.)
_cached_at = 0


# Downloads come from one snapshot of the repository (a commit id) instead of from "main".
# GitHub's raw file server keeps each file for up to 5 minutes, so right after a release "main"
# can hand out some new and some old files: a board then gets the new version file with old
# code and believes it is up to date. An address with a commit id always gives exactly that
# version. _snapshot is the commit the current catalogue was read from (None: not known, then
# the downloads use repository_url as before).
_snapshot = None


def _valid_sha(sha):
    return isinstance(sha, str) and len(sha) == 40 and all(c in "0123456789abcdef" for c in sha)


def repo_base():
    """Where the files of the current catalogue are downloaded from: repository_url, with the
    branch replaced by the snapshot's commit id when repository_url is the usual GitHub address
    of the main branch. Any other repository_url is used as it is."""
    url = settings["repository_url"]
    if not _valid_sha(_snapshot):
        return url
    parts = url.replace("https://", "", 1).split("/")
    if url.startswith("https://") and len(parts) >= 4 and parts[0] == "raw.githubusercontent.com" \
            and parts[3:] in (["refs", "heads", "main", ""], ["main", ""]):
        return "https://raw.githubusercontent.com/" + parts[1] + "/" + parts[2] + "/" + _snapshot + "/"
    return url


# Apps and the shared fonts have their own repositories (since the move), each folder at the root of
# its repository: apps/<name> is <name>/ there. The system (root files and lib) stays in repository_url.
_APPS_REPO = "MatrixBOX-dev/matrixbox-apps"
_FONTS_REPO = "MatrixBOX-dev/matrixbox-fonts"
# Apps come from the repository's "dist" branch (since system 1.028): a copy of main that GitHub
# makes after every change, with the comments taken out of the code (.github/slim.py there), so
# an app takes less room on the board. Every line stays on its line number. When "dist" cannot
# be read, the apps come from main as before.
APPS_BRANCH = "dist"
APPS_API_URL = "https://api.github.com/repos/" + _APPS_REPO + "/git/trees/" + APPS_BRANCH + "?recursive=1"

# The apps repository's commit id the catalogue was read from (the same idea as _snapshot), and
# the branch it came from.
_apps_snapshot = None
_apps_branch = APPS_BRANCH


def apps_base():
    """Where the apps are downloaded from: the apps repository, at the commit the catalogue was read from."""
    sha = _apps_snapshot if _valid_sha(_apps_snapshot) else _apps_branch
    return "https://raw.githubusercontent.com/" + _APPS_REPO + "/" + sha + "/"


def fonts_base():
    """Where the shared fonts are downloaded from: the fonts repository's main branch."""
    return "https://raw.githubusercontent.com/" + _FONTS_REPO + "/main/"


# The compiled copy of the system (since system 1.038): after every change on main, GitHub
# compiles lib/*.py to .mpy (CircuitPython's own compiler, .github/workflows/system-dist.yml)
# into the branch "dist", with dist.json saying which commit it was made from, the .mpy format
# and each file's size. Compiled files take about half the room. A system install uses them
# only when they were made from exactly the commit it installs and are in this board's format;
# otherwise every file comes as .py from main, as before.
SYSTEM_DIST = "dist"


def _system_dist():
    """(address, {"lib/<name>.mpy": size}) of the compiled copy of the commit being installed,
    or None (then all the system's files come from main)."""
    try:
        mine = getattr(sys.implementation, "_mpy", 0) & 0xff       # the .mpy format version
        if not mine or not _valid_sha(_snapshot): return None
        owner, repo = _repo_api_base()
        if repo_base() != "https://raw.githubusercontent.com/" + owner + "/" + repo + "/" + _snapshot + "/": return None
        sha = _latest_sha(owner, repo, SYSTEM_DIST)
        if not sha: return None
        base = "https://raw.githubusercontent.com/" + owner + "/" + repo + "/" + sha + "/"
        r = requests.get(base + "dist.json", timeout=10)
        try: d = json.loads(r.text) if r.status_code == 200 else None
        finally: r.close()
        if not isinstance(d, dict) or d.get("source") != _snapshot: return None
        if int(d.get("mpy") or 0) & 0xff != mine: return None
        files = d.get("files")
        return (base, files) if isinstance(files, dict) and files else None
    except Exception as e:
        print("compiled system:", e)
        return None


def _mpy_fits(head):
    # The first bytes of a compiled file: "C", the format version (the low byte of this board's
    # sys.implementation._mpy) and no machine code (arch 0). That is what CircuitPython checks
    # when it imports the file; the sub-version in _mpy only matters for machine code.
    mine = getattr(sys.implementation, "_mpy", 0)
    return len(head) >= 3 and head[0:1] == b"C" and head[1] == mine & 0xff and head[2] >> 2 == 0


def _latest_sha(owner, repo, branch="main"):
    """The commit id at the tip of a branch (a 40-character answer), or None."""
    try:
        r = requests.get(f"https://api.github.com/repos/{owner}/{repo}/commits/{branch}",
                         headers={"User-Agent": "MatrixBox", "Accept": "application/vnd.github.sha"}, timeout=10)
        try:
            sha = r.text.strip() if r.status_code == 200 else ""
        finally:
            r.close()
        return sha if _valid_sha(sha) else None
    except Exception as e:
        print("latest commit:", e)
        return None


_CACHE_SECS = 600


def _cache_fresh():
    return _cached_apps is not None and time.monotonic() - _cached_at < _CACHE_SECS


_THIRD_PARTY_APPS_API = "https://api.github.com/repos/MatrixBOX-dev/3rd_party_apps/git/trees/main?recursive=1"


_THIRD_PARTY_APPS_RAW = "https://raw.githubusercontent.com/MatrixBOX-dev/3rd_party_apps/refs/heads/main/"


def _store_api_url():
    """Address of the repository's file list at GitHub ("" when repository_url is not a GitHub one)."""
    try:
        owner, repo = _repo_api_base()
        if "raw.githubusercontent.com" not in settings["repository_url"] or not owner or not repo: return ""
        return f"https://api.github.com/repos/{owner}/{repo}/git/trees/main?recursive=1"
    except Exception as e:
        print("store api url:", e)
        return ""


_REPO_ONLY_FILES = ("README.md", "LICENSE.md", "LICENSE", ".gitignore")


def _catalog_from_paths(paths, sha=None, apps_paths=None, apps_sha=None, apps_branch=APPS_BRANCH):
    """Builds the catalogue ({app: [files]}, "/" = the system) from the file paths and keeps it in
    RAM. paths: the main repository's files (root files and lib; apps and fonts are ignored there).
    apps_paths: the apps repository's files, each from its root ("<app>/<file>"). The paths come
    from the board's own download (get_updates) or from the browser, which fetches them from GitHub
    itself so the board does not stop answering."""
    global _cached_apps, _cached_at, _snapshot, _apps_snapshot, _apps_branch
    apps = {}
    root_files = []
    paths = [p for p in paths if isinstance(p, str) and p.split("/")[0] not in ("apps", "fonts")]
    paths = paths + ["apps/" + p for p in (apps_paths or []) if isinstance(p, str)]
    for path in paths:
        if not isinstance(path, str) or not path or path[0] == "/" or "\\" in path or ".." in path.split("/"): continue
        parts = path.split("/")
        # Readme and licence files stay in the repository: a board has no use for them.
        if parts[-1] in _REPO_ONLY_FILES: continue
        if len(parts) == 1:
            root_files.append(parts[0])
            continue
        if parts[0] == "apps" and len(parts) > 2:
            dirname = parts[1]
            filename = "/".join(parts[2:])
        elif parts[0] == "lib":
            dirname = parts[0]
            filename = "/".join(parts[1:])
        elif parts[0] == "fonts":
            # Shared fonts (since system 1.020) are not part of the system: an app's install
            # downloads the ones its version file lists ("fonts"), into /fonts.
            continue
        else:
            continue
        if dirname not in apps: apps[dirname] = []
        apps[dirname].append(filename)
    # System = root files + lib folder
    system_files = root_files[:]
    if "lib" in apps:
        for f in apps["lib"]:
            system_files.append("lib/" + f)
    apps["/"] = system_files
    # Keep only dirs with __init__.py, "lib", or root "/"
    apps = {k: v for k, v in apps.items() if k in ("/", "lib") or "__init__.py" in v}
    # Extract remote versions from version files
    _remote_vers = {}
    for k, files in apps.items():
        for f in files:
            fn = f.split("/")[-1]
            if fn[0:1] == "v" and fn[1:2].isdigit():
                _remote_vers[k] = fn[1:]
                break
    if not system_files and len(apps) < 2:
        raise ValueError("the file list is empty")
    load_settings.remote_versions = _remote_vers
    # App metadata (description, icon, changelog) is loaded lazily per app by the page
    load_settings.remote_ver_data = {}
    _cached_apps = apps
    _snapshot = sha if _valid_sha(sha) else None
    _apps_snapshot = apps_sha if _valid_sha(apps_sha) else None
    _apps_branch = apps_branch if apps_branch in (APPS_BRANCH, "main") else APPS_BRANCH
    _cached_at = time.monotonic()
    return apps


def _tree_paths(repo, sha, branch="main"):
    """The file paths in a GitHub repository ("owner/repo") at a commit id, or at a branch."""
    url = f"https://api.github.com/repos/{repo}/git/trees/{sha or branch}?recursive=1"
    resp = requests.get(url, headers={"User-Agent": "MatrixBox"}, timeout=10)
    try:
        if resp.status_code != 200:
            raise RuntimeError("catalog request returned HTTP " + str(resp.status_code))
        tree = json.loads(resp.text)["tree"]
    finally:
        resp.close()
    if not isinstance(tree, list):
        raise ValueError("catalog response does not contain a file tree")
    return [item["path"] for item in tree if item["type"] == "blob"]


# The list data.t-skylt.se keeps of the standard repositories (made every 5 minutes from GitHub,
# which answers only 60 questions an hour per internet connection). Asked first; GitHub itself
# when it does not answer, when the list is to be fresh this minute (force), or for other repositories.
SERVER_LIST = "https://data.t-skylt.se/appstore/latest"

def _from_server():
    resp = requests.get(SERVER_LIST, headers={"User-Agent": "MatrixBox"}, timeout=10)
    try:
        if resp.status_code != 200: raise RuntimeError("HTTP " + str(resp.status_code))
        d = json.loads(resp.text)
    finally:
        resp.close()
    return _catalog_from_paths(d["system"]["paths"], d["system"]["sha"], d["apps"]["paths"], d["apps"]["sha"], d["apps"]["branch"])

def get_updates(force=False):
    global _cached_apps
    if _cache_fresh() and not force:
        return _cached_apps
    print(settings)
    try:
        owner, repo = _repo_api_base()
        if not force and (owner + "/" + repo).lower() == "matrixbox-dev/matrixbox":
            try: return _from_server()
            except Exception as e: print("app list from data.t-skylt.se:", e)
        sha = _latest_sha(owner, repo)
        paths = _tree_paths(owner + "/" + repo, sha)
        _owner, _repo = _APPS_REPO.split("/")
        try:
            _branch = APPS_BRANCH
            apps_sha = _latest_sha(_owner, _repo, _branch)
            apps_paths = _tree_paths(_APPS_REPO, apps_sha, _branch)
        except Exception as e:
            print("apps from", APPS_BRANCH, "not readable, from main:", e)
            _branch = "main"
            apps_sha = _latest_sha(_owner, _repo)
            apps_paths = _tree_paths(_APPS_REPO, apps_sha)
        apps = _catalog_from_paths(paths, sha, apps_paths, apps_sha, _branch)
    except Exception as e:
        print("get_updates error:", e)
        apps = None
    return apps


def _get_third_party_apps():
    resp = requests.get(_THIRD_PARTY_APPS_API, headers={"User-Agent": "MatrixBox"}, timeout=10)
    try:
        if resp.status_code != 200:
            raise RuntimeError("third-party catalog request returned HTTP " + str(resp.status_code))
        tree = json.loads(resp.text)["tree"]
    finally:
        resp.close()
    if not isinstance(tree, list):
        raise ValueError("third-party catalog response does not contain a file tree")
    apps = set()
    for item in tree:
        path = item.get("path", "")
        parts = path.split("/")
        if (item.get("type") == "blob" and len(parts) == 2 and
                parts[1] == "__init__.py" and
                all(c in "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-" for c in parts[0])):
            apps.add(parts[0])
    return sorted(apps)


def _third_party_bootstrapper_urls(app):
    if not app or not all(c in "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-" for c in app):
        raise ValueError("invalid third-party app name")
    response = requests.get(_THIRD_PARTY_APPS_RAW + app + "/__init__.py",
                            headers={"User-Agent": "MatrixBox"}, timeout=10)
    try:
        if response.status_code != 200:
            raise RuntimeError("third-party app source returned HTTP " + str(response.status_code))
        content = response.text
    finally:
        response.close()
    raw = api = prefix = None
    for line in content.split("\n"):
        line = line.strip()
        if line.startswith("_RAW"):
            raw = line.split('"')[1]
        elif line.startswith("_API"):
            api = line.split('"')[1]
        elif line.startswith("_PREFIX"):
            prefix = line.split('"')[1]
    if not (raw and api and prefix):
        raise ValueError("third-party app is missing its _RAW, _API, or _PREFIX source")
    if prefix.startswith("/") or not prefix.endswith("/") or ".." in prefix.split("/"):
        raise ValueError("third-party app has an invalid _PREFIX")
    response = requests.get(api, headers={"User-Agent": "MatrixBOX"}, timeout=10)
    try:
        if response.status_code != 200:
            raise RuntimeError("third-party app file list returned HTTP " + str(response.status_code))
        tree = json.loads(response.text)["tree"]
    finally:
        response.close()
    if not isinstance(tree, list):
        raise ValueError("third-party app response does not contain a file tree")
    files = []
    for item in tree:
        path = item.get("path", "")
        if item.get("type") != "blob" or not path.startswith(prefix):
            continue
        relative_path = path[len(prefix):]
        if relative_path and not relative_path.startswith("/") and ".." not in relative_path.split("/"):
            files.append(relative_path)
    if not files:
        raise ValueError("third-party app has no downloadable files")
    return raw, files, prefix


def _third_party_app_metadata(app):
    raw, files, prefix = _third_party_bootstrapper_urls(app)
    version_files = [name for name in files
                     if name.startswith("v") and name[1:2].isdigit()]
    if not version_files:
        return raw, files, prefix, "", {}
    version_file = max(version_files)
    response = requests.get(raw + prefix + version_file,
                            headers={"User-Agent": "MatrixBox"}, timeout=10)
    try:
        if response.status_code != 200:
            raise RuntimeError("third-party app version info returned HTTP " + str(response.status_code))
        metadata = json.loads(response.text)
    finally:
        response.close()
    if not isinstance(metadata, dict):
        raise ValueError("third-party app version info is not an object")
    return raw, files, prefix, version_file[1:], metadata
