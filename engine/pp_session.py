"""Which PowerPoint documents this tool opened, and closing the ones it owns.

Owner ruling 2026-09-14: a document the tool opens for ITSELF (a page final
copied into a deck, a measurement copy, a probe, a diagnosis draft, a
preview export) is closed as soon as it is used, changes discarded, no save
prompt; a document opened FOR the consultant (the active deck, a file the
consultant asked to see) stays open. At the end of every tool round the
record below is settled: every tool-owned entry still open is closed, the
record is pruned. Nothing here closes by window index and nothing quits
PowerPoint.

Record: build/pp_io/tool_opened.json, one row per document -
{name, path, full_name, tool, opened_at, class} with class "consultant"
(kept) or "tool" (closed at the end of the round).
"""
import json
import subprocess
import sys
import time
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
PP_IO = REPO / "build" / "pp_io"
OPENED = PP_IO / "tool_opened.json"
CLOSE_TIMEOUT = 180  # PowerPoint drops a closed document from its list up to ~2 min later (measured 2026-09-13/14)


def _pp():
    sys.path.insert(0, str(REPO))
    from engine.fill_chart import BUNDLE_ID, _osascript, _tell, presentation_names, _front_modal_name
    return BUNDLE_ID, _osascript, _tell, presentation_names, _front_modal_name


def load():
    try:
        rows = json.loads(OPENED.read_text(encoding="utf-8")) if OPENED.exists() else []
    except ValueError:
        rows = []
    return rows if isinstance(rows, list) else []


def save(rows):
    OPENED.parent.mkdir(parents=True, exist_ok=True)
    OPENED.write_text(json.dumps(rows, indent=1), encoding="utf-8")


def remember(name, path, tool, keep):
    """Record one opened document. keep=True: opened for the consultant;
    keep=False: the tool's own, to be closed."""
    path = str(Path(path).resolve())
    rows = [r for r in load() if r.get("path") != path]
    rows.append({"name": name, "path": path, "full_name": path, "tool": tool,
                 "opened_at": datetime.now().isoformat(timespec="seconds"),
                 "class": "consultant" if keep else "tool"})
    save(rows)


def forget(path):
    path = str(Path(path).resolve())
    save([r for r in load() if r.get("path") != path])


def open_names():
    return _pp()[3]()


def dialog_name():
    return _pp()[4]()


def close_no_save(name, timeout=CLOSE_TIMEOUT):
    """Close ONE document by name with its changes discarded - PowerPoint
    shows no save prompt for `saving no` - then poll until the name has
    left the list. Returns True when it is gone."""
    _, _, tell, names, _ = _pp()
    if name not in names():
        return True
    tell('    close presentation "%s" saving no' % name)
    deadline = time.time() + timeout
    while time.time() < deadline:
        if name not in names():
            return True
        time.sleep(1)
    return False


def _launch(path):
    subprocess.run(["open", str(path)], check=True)


def open_temp(path, tool, timeout=90):
    """Open a tool-owned document, record it, return its PowerPoint name.
    A dialog while opening is a refusal (nothing is clicked)."""
    _, _, _, names, modal = _pp()
    path = Path(path).resolve()
    name = path.name
    if name in names():
        remember(name, path, tool, keep=False)
        return name
    _launch(path)
    remember(name, path, tool, keep=False)
    deadline = time.time() + timeout
    while time.time() < deadline:
        if name in names():
            return name
        m = modal()
        if m:
            raise RuntimeError("PowerPoint shows a dialog while opening %s: %r" % (name, m))
        time.sleep(2)
    raise RuntimeError("PowerPoint did not open %s within %d s" % (name, timeout))


@contextmanager
def temp_document(path, tool, timeout=90, close_timeout=CLOSE_TIMEOUT):
    """with temp_document(p, "measure") as name: ... - closed with changes
    discarded on the way out, the record row dropped once it is gone."""
    name = open_temp(path, tool, timeout)
    try:
        yield name
    finally:
        if close_no_save(name, close_timeout):
            forget(path)


def finish_round(log=None, close_timeout=CLOSE_TIMEOUT):
    """Settle the record at the end of a tool round: close every tool-owned
    document still open (changes discarded), drop rows whose document is
    closed or whose file is gone, keep the consultant's. Returns the lines
    for the tool's return text."""
    say = log or (lambda _m: None)
    _, _, _, names, modal = _pp()
    open_now = names()
    rows = load()
    keep_rows, lines = [], []
    for r in rows:
        name, cls = r.get("name"), r.get("class") or "consultant"
        if cls == "tool":
            if name in open_now:
                gone = close_no_save(name, close_timeout)
                lines.append("closed the tool's own document %s (changes discarded%s)" % (name, "" if gone else "; still listed after %d s" % close_timeout))
                if not gone:
                    keep_rows.append(r)
            continue  # a closed tool document leaves the record
        if not Path(r.get("path", "")).exists():
            lines.append("record dropped: %s is no longer on disk" % name)
            continue
        keep_rows.append(r)
    save(keep_rows)
    for ln in lines:
        say(ln)
    return lines


def open_documents_report():
    """One line per document open in PowerPoint, tagged from the record and
    the live-deck state."""
    open_now = open_names()
    rows = {r.get("name"): r for r in load()}
    active = None
    try:
        sys.path.insert(0, str(REPO))
        from engine.live_deck import load_state
        act = load_state().get("active") or {}
        active = act.get("name")
    except Exception:  # noqa: BLE001 - the report never blocks a tool
        active = None
    out = []
    for n in open_now:
        if n == active:
            tag = "active deck"
        elif n in rows:
            tag = "%s, opened by %s" % (rows[n].get("class", "consultant"), rows[n].get("tool", "?"))
        else:
            tag = "not opened by this tool"
        out.append("%s (%s)" % (n, tag))
    return out


def powerpoint_running():
    """True when a PowerPoint process exists; asking AppleScript otherwise
    would launch the application."""
    done = subprocess.run(["pgrep", "-x", "Microsoft PowerPoint"], capture_output=True, text=True)
    return done.returncode == 0 and bool(done.stdout.strip())


def wrapup_lines():
    """The lines every PowerPoint-touching tool round ends with: what was
    closed, what is left open, whether a dialog is showing."""
    if not powerpoint_running():
        return ["PowerPoint is not running: no document open"]
    lines = finish_round()
    docs = open_documents_report()
    lines.append("PowerPoint documents open now: %s" % ("; ".join(docs) if docs else "none"))
    d = dialog_name()
    if d:
        lines.append("PowerPoint shows a dialog: %r" % d)
    return lines


def main(argv):
    cmd = argv[1] if len(argv) > 1 else "status"
    if cmd == "status":
        for ln in open_documents_report() or ["(no document open)"]:
            print(ln)
        d = dialog_name()
        print("dialog: %s" % (d or "none"))
        for r in load():
            print("record: %s [%s] %s" % (r.get("name"), r.get("class", "consultant"), r.get("tool")))
    elif cmd == "close-temp":
        for ln in wrapup_lines():
            print(ln)
    elif cmd == "close" and len(argv) > 2:
        p = Path(argv[2]).resolve()
        ok = close_no_save(p.name)
        if ok:
            forget(p)
        print("%s: %s" % (p.name, "closed, changes discarded" if ok else "still listed after %d s" % CLOSE_TIMEOUT))
    else:
        print("usage: python3 -m engine.pp_session status | close-temp | close <path>")
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
