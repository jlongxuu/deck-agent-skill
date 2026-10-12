#!/usr/bin/env python3
"""Live deck: pages appended to a deck that stays open in PowerPoint
(owner ruling 2026-09-13, built after the 2026-09-13 probe: the fill step
is independent of open documents, an append takes about five seconds,
think-cell objects survive, existing pages are untouched).

Standalone path only. engine/assemble.py (the deck path's merge) and
engine/assemble_standalone.py (assemble_pages, for people who collect
pages first) are not changed; this module uses the same AppleScript
primitives - copy object / paste object - through engine.fill_chart.
Those two go through the clipboard (PowerPoint.sdef, read 2026-09-16: no
insert-from-file, no duplicate across presentations), so the paste is
wrapped in engine.clipboard_guard (save, notify, restore) and the pasted
slide is checked against the page before the deck is saved. Previews no
longer touch the clipboard (PDF export, rendered).

  start_deck   ~/Desktop/<deck_name>.pptx (or out_dir/<deck_name>.pptx) from the pages' own master
               (one blank placeholder slide, replaced by the first append),
               opened in PowerPoint, recorded as the ACTIVE deck by name and
               path in build/pp_io/live_deck.json
  open_deck    an existing deck becomes the active deck (recognised when
               PowerPoint already has it open, opened otherwise)
  append_page  a finished single-page final goes to the END of the active
               deck: view moved to the last slide, paste, placeholder
               removed on the first append, saved in place, then the file
               is read back: existing pages compared with the file as it
               was before this append (any difference reported, never
               silent), the new slide compared with the page final, and
               the deliverable QA of assemble_pages rerun on the deck.

The target document is always addressed by NAME and verified by full path,
never by window index.
"""

import json
import os
import re
import shutil
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

REPO = Path(__file__).resolve().parents[1]
PP_IO = REPO / "build" / "pp_io"
# where a new deck lands (owner order 2026-09-16): the Desktop, so the
# consultant finds it; DWDG_DECK_HOME overrides, start_deck's out_dir per call
DECK_HOME = Path(os.environ.get("DWDG_DECK_HOME") or (Path.home() / "Desktop"))


def _show(path):
    """a path for the return text: repo-relative inside the repo, ~ for home"""
    p = Path(path)
    s = str(p)
    if s.startswith(str(REPO) + "/"):
        return str(p.relative_to(REPO))
    home = str(Path.home())
    return "~" + s[len(home):] if s.startswith(home + "/") else s
TEMPLATE = REPO / "brand" / "dwdg" / "layouts" / "data_table.pptx"  # any page template: the same master and theme
P_NS = "{http://schemas.openxmlformats.org/presentationml/2006/main}"
R_NS = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"
A_NS = "{http://schemas.openxmlformats.org/drawingml/2006/main}"


def state_path():
    return Path(os.environ.get("DWDG_LIVE_DECK_STATE") or (PP_IO / "live_deck.json"))


class LiveDeckRefused(Exception):
    """A refusal relayed verbatim; the deck is not touched."""


# ---------------------------------------------------------------------------
# state
# ---------------------------------------------------------------------------

def load_state():
    p = state_path()
    try:
        return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {"active": None, "decks": {}}
    except ValueError:
        return {"active": None, "decks": {}}


def save_state(st):
    p = state_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(st, indent=1, ensure_ascii=False), encoding="utf-8")


def _remember_opened(name, path, tool):
    """The consultant's document (deck opened for them): kept open, recorded
    with class consultant in build/pp_io/tool_opened.json (engine.pp_session)."""
    from engine.pp_session import remember
    remember(name, path, tool, keep=True)


def prune_state(st):
    """Owner ruling 2026-09-14: a deck record whose file is gone from disk
    is dropped, the active record cleared. Returns the lines to report."""
    lines = []
    act = st.get("active")
    if act and not Path(act.get("path", "")).exists():
        lines.append("active deck record cleared: %s is no longer on disk (deck %s)" % (act.get("path"), act.get("deck_name")))
        st["active"] = None
    decks = st.get("decks") or {}
    dead = [k for k in decks if not Path(k).exists()]
    for k in dead:
        lines.append("deck record dropped: %s is no longer on disk" % k)
        decks.pop(k, None)
    if lines:
        save_state(st)
    return lines


def require_active_deck():
    st = load_state()
    pruned = prune_state(st)
    act = st.get("active")
    if not act:
        raise LiveDeckRefused(("%s. " % "; ".join(pruned) if pruned else "") +
                              "no active deck: call start_deck (a new deck) or open_deck (an existing one) first, "
                              "then render_page with append: true")
    return st, act


def resolve_deck(name_or_path):
    s = str(name_or_path or "").strip()
    if not s:
        raise LiveDeckRefused("open_deck needs a deck_name (a directory under build/pp_io or build/decks_standalone) or a .pptx path")
    cands = []
    if "/" in s or s.endswith(".pptx"):
        # a path: absolute, ~-relative, relative to the home directory
        # ("Desktop/x.pptx") or relative to the repo
        p = Path(s).expanduser()
        if p.is_absolute():
            cands.append(p)
        else:
            cands += [Path.home() / p, REPO / p]
        if not s.endswith(".pptx"):
            cands = [c / (c.name + ".pptx") for c in cands] + cands
    else:
        # a bare name: the Desktop deck (2026-09-16 default), then the
        # <name>/<name>.pptx decks under build (2026-09-13 naming), then
        # the earlier deck.pptx
        cands.append(DECK_HOME / (s + ".pptx"))
        for root in (PP_IO, REPO / "build" / "decks_standalone"):
            cands += [root / s / (s + ".pptx"), root / s / "deck.pptx"]
    for c in cands:
        if c.exists():
            return c.resolve()
    raise LiveDeckRefused("no deck found for %r; looked at %s" % (s, ", ".join(_show(c) for c in cands)))


# ---------------------------------------------------------------------------
# file-side helpers
# ---------------------------------------------------------------------------

STATUS_WORDS = ("preliminary", "draft", "final")


def strip_status_chips(pptx_path):
    """Remove the status chip ("Preliminary") from EVERY slide layout of a
    file and verify on re-read (standalone: no page carries a chip; a
    pasted page lands on the deck's copy of its layout, so the deck's
    layouts must be clean too - the 2026-09-13 native-table finding).
    Returns the removed (layout, shape) pairs."""
    from pptx import Presentation
    prs = Presentation(str(pptx_path))
    gone = []
    for lay in prs.slide_layouts:
        for sh in list(lay.shapes):
            if sh.has_text_frame and sh.text_frame.text.strip().lower() in STATUS_WORDS:
                gone.append((lay.name, sh.name))
                sh._element.getparent().remove(sh._element)
    if gone:
        prs.save(str(pptx_path))
        left = [(l.name, sh.name) for l in Presentation(str(pptx_path)).slide_layouts for sh in l.shapes
                if sh.has_text_frame and sh.text_frame.text.strip().lower() in STATUS_WORDS]
        if left:
            raise LiveDeckRefused("status chip still on a layout after removal: %s" % left)
    return gone


def check_structure(pptx_path, what):
    """gate 0 after a write (owner ruling 2026-09-14): part ownership plus the
    slide list. A miss keeps the file where it is, copies it into
    build/experiments as evidence and refuses; never silent."""
    from engine.verify_stamp import keep_evidence, package_structure_violations
    problems = package_structure_violations(pptx_path)
    if problems:
        copy = keep_evidence(pptx_path, "%s: %s" % (what, "; ".join(problems)))
        raise LiveDeckRefused("gate 0 (package structure) FAILED after %s: %s. The file is left in place; evidence copy: %s"
                              % (what, "; ".join(problems), copy))
    return "gate 0 (package structure) PASS after %s" % what


def make_empty_deck(path):
    """The pages' master and theme with ONE blank placeholder slide (a
    zero-slide file gives paste nothing to land after; the placeholder is
    deleted on the first append). Cheapest form that keeps every layout."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy(TEMPLATE, path)
    from pptx import Presentation
    prs = Presentation(str(path))
    slide = prs.slides[0]
    for sh in list(slide.shapes):
        sh._element.getparent().remove(sh._element)
    prs.save(str(path))
    strip_status_chips(path)
    check_structure(path, "creating the empty deck")
    return path


def fingerprints(pptx_path):
    """Per slide: shape names, texts, think-cell / OLE count, cached number."""
    from pptx import Presentation
    from pptx.enum.shapes import MSO_SHAPE_TYPE
    out = []
    for sl in Presentation(str(pptx_path)).slides:
        names, texts, tc, num = [], {}, 0, None
        for sh in sl.shapes:
            names.append(sh.name)
            if sh.has_text_frame:
                texts[sh.name] = sh.text_frame.text
            if getattr(sh, "has_table", False) and sh.has_table:
                texts[sh.name] = "\n".join(c.text for r in sh.table.rows for c in r.cells)
            if sh.shape_type == MSO_SHAPE_TYPE.EMBEDDED_OLE_OBJECT or "think-cell" in (sh.name or "").lower() \
                    or sh._element.find(".//" + P_NS + "custDataLst") is not None:
                tc += 1
            ph = sh._element.find(".//" + P_NS + "ph")
            if ph is not None and ph.get("type") == "sldNum":
                num = "".join(t.text or "" for t in sh._element.iter(A_NS + "t")).strip()
        out.append({"names": names, "texts": texts, "tc": tc, "num": num})
    return out


def _is_sldnum(name, fp):
    return fp["num"] is not None and name in fp["texts"] and fp["texts"][name] == fp["num"]


def compare_existing(before, after):
    """Existing slides, file before the append vs file after. Structural
    differences (shape set, think-cell count) are damage; text differences
    are edits made in PowerPoint since the last save and are KEPT - both
    are reported, nothing is silent."""
    lines, damage = [], False
    for i, (b, a) in enumerate(zip(before, after), 1):
        if b["names"] != a["names"] or b["tc"] != a["tc"]:
            damage = True
            lines.append("slide %d: STRUCTURE DIFFERS (shapes %d -> %d, think-cell or OLE %d -> %d)"
                         % (i, len(b["names"]), len(a["names"]), b["tc"], a["tc"]))
            continue
        changed = [(n, b["texts"].get(n), a["texts"].get(n)) for n in b["names"]
                   if b["texts"].get(n) != a["texts"].get(n) and not _is_sldnum(n, a)]
        if changed:
            for n, old, new in changed:
                lines.append("slide %d: text of %s changed since the last save and is kept as edited in PowerPoint: %r -> %r"
                             % (i, n, (old or "")[:80], (new or "")[:80]))
        else:
            lines.append("slide %d: same (shapes, texts, think-cell or OLE objects)" % i)
    return lines, damage


def compare_new(new_fp, final_fp):
    diffs = []
    if new_fp["names"] != final_fp["names"]:
        diffs.append("shape names differ (%d vs %d)" % (len(new_fp["names"]), len(final_fp["names"])))
    if new_fp["tc"] != final_fp["tc"]:
        diffs.append("think-cell or OLE %d vs %d" % (new_fp["tc"], final_fp["tc"]))
    for n in final_fp["names"]:
        if new_fp["texts"].get(n) != final_fp["texts"].get(n) and not _is_sldnum(n, new_fp):
            diffs.append("text of %s differs" % n)
    return diffs


def layout_context(deck_path=None, series=None, at_no=None):
    """What the two layout rules need to know about the deck, read from the
    state and never from a guess (owner order 2026-09-22):

      prev_no / prev_layout  the slide this page will follow and the layout it
                             used. None when this is the first page, when the
                             deck is not tracked, or when that slide was added
                             by hand - a hand page has no record, so there is
                             nothing to repeat and nothing to vary from.
      series_no / series_layout / series_count  the FIRST page carrying this
                             series name, the layout it took, and how many
                             pages the series already has.

    at_no is the slide being replaced (its predecessor is slide at_no - 1);
    with no at_no the page is appended after the last slide.
    """
    out = {"prev_no": None, "prev_layout": None, "series_no": None, "series_layout": None,
           "series_count": 0, "series_pos": None}
    st = load_state() or {}
    act = st.get("active") or {}
    deck = Path(deck_path or act.get("path") or "")
    if not str(deck) or not deck.exists():
        return out
    pages = [p for p in (act.get("pages") or [])]  # slide-indexed: index i is slide i+1
    n_prev = (int(at_no) - 1) if at_no else len(pages)
    if 1 <= n_prev <= len(pages):
        rec = pages[n_prev - 1]
        if rec:
            out["prev_no"], out["prev_layout"] = n_prev, rec.get("layout")
    if series:
        members = [(i + 1, p) for i, p in enumerate(pages) if p and p.get("series") == series]
        out["series_count"] = len(members)
        # which page of the series THIS one is (owner order 2026-10-12). A
        # page being REPLACED is already among the members, so its position
        # is its own rank; only an appended page is the next one. Reporting
        # count + 1 for both told the consultant that slide 1 of plantest was
        # "page 6 in series" on every rebuild.
        nos = [no for no, _ in members]
        out["series_pos"] = (nos.index(int(at_no)) + 1) if (at_no and int(at_no) in nos) else len(members) + 1
        if members:
            out["series_no"], out["series_layout"] = members[0][0], members[0][1].get("layout")
    return out


def page_map(deck_path, page_records):
    """One entry per SLIDE of the deck, in slide order: (slide number, the
    state's page record or None). A slide matches a record when the record's
    final has the same shapes and the same texts (compare_new, which ignores
    the slide number) - the same comparison the append and replace paths use
    to prove a page landed. A slide that matches no record was added by hand
    in PowerPoint: the state knows nothing about it and there is no
    page_intent to read (owner order 2026-09-17).

    The state's list is NOT slide order: pages inserted by hand shift every
    slide after them, so the record at index N is not slide N.
    """
    deck_fp = fingerprints(deck_path)
    recs = [p for p in (page_records or []) if p]
    finals = {}
    for rec in recs:
        f = rec.get("final")
        if not f or not Path(f).exists():
            continue
        try:
            finals[rec["name"]] = fingerprints(f)[0]
        except Exception:  # noqa: BLE001 - an unreadable final just cannot match
            continue
    out, used = [], set()
    for n, slide_fp in enumerate(deck_fp, 1):
        hit = None
        for rec in recs:
            name = rec.get("name")
            if name in used or name not in finals:
                continue
            if not compare_new(slide_fp, finals[name]):
                hit = rec
                used.add(name)
                break
        out.append((n, hit, slide_fp))
    return out


def infer_layout(slide, mapping_doc):
    """Best-overlap guess of a slide's mapping layout from its shape names
    (the slide layout names in the master are all 'Title and subtitle')."""
    names = {sh.name for sh in slide.shapes}
    if any(n.startswith("table_") for n in names):
        return "data_table"
    best, score = "unknown", 0.0
    for lay, entry in mapping_doc["layouts"].items():
        els = {e.get("shape_name") for e in (entry.get("elements") or {}).values() if isinstance(e, dict) and e.get("kind") == "text"}
        els.discard(None)
        if not els:
            continue
        s = len(names & els) / float(len(els))
        if s > score:
            best, score = lay, s
    return best if score >= 0.6 else "unknown"


def deck_layouts(deck_path, page_records):
    import yaml
    from pptx import Presentation
    mdoc = yaml.safe_load((REPO / "brand/dwdg/mapping.yaml").read_text(encoding="utf-8"))
    out = []
    for i, sl in enumerate(Presentation(str(deck_path)).slides):
        rec = page_records[i] if i < len(page_records) else None
        out.append((rec or {}).get("layout") or infer_layout(sl, mdoc))
    return out


# ---------------------------------------------------------------------------
# PowerPoint side
# ---------------------------------------------------------------------------

def _pp():
    from engine.fill_chart import BUNDLE_ID, _osascript, _tell, presentation_names
    return BUNDLE_ID, _osascript, _tell, presentation_names


def _open_and_wait(path, timeout=90):
    _, _, _, names = _pp()
    name = Path(path).name
    subprocess.run(["open", str(path)], check=True)
    deadline = time.time() + timeout
    from engine.fill_chart import _front_modal_name
    while time.time() < deadline:
        if name in names():
            return name
        modal = _front_modal_name()
        if modal:
            raise LiveDeckRefused("PowerPoint shows a dialog while opening %s: %r (a repair prompt means the file failed "
                                  "PowerPoint's own structure check; the file is left as it is, nothing was repaired)" % (name, modal))
        time.sleep(2)
    raise LiveDeckRefused("PowerPoint did not open %s within %d s" % (name, timeout))


def _full_name(name):
    _, _, tell, _ = _pp()
    ok, out = tell('    full name of presentation "%s"' % name)
    return out.strip() if ok else ""


def ensure_deck_open(path):
    """The deck open in PowerPoint under its file name, verified by full
    path; another file with the same name open is a refusal."""
    _, _, _, names = _pp()
    path = Path(path).resolve()
    if path.name in names():
        full = _full_name(path.name)
        if full and Path(full).resolve() != path:
            raise LiveDeckRefused("PowerPoint has another %s open (%s); close it first, the active deck is %s"
                                  % (path.name, full, path))
        return path.name, "already open"
    gone = strip_status_chips(path)  # standalone: no layout of a deck carries a chip (2026-09-13)
    if gone:
        check_structure(path, "removing status chips before opening")  # a write, so gate 0 (2026-09-14)
    _open_and_wait(path)
    time.sleep(2)
    full = _full_name(path.name)
    if full and Path(full).resolve() != path:
        raise LiveDeckRefused("PowerPoint opened %s but reports %s" % (path, full))
    return path.name, "opened" + (", %d status chip(s) removed from its layouts first" % len(gone) if gone else "")


def _close_and_wait(name, timeout=30):
    _, _, tell, names = _pp()
    tell('    close presentation "%s" saving no' % name)
    deadline = time.time() + timeout
    while time.time() < deadline:
        if name not in names():
            return True
        time.sleep(1)
    return False


def backup_deck(deck_path, why, log=print, keep=5):
    """A copy of the deck before the tool changes it, in the deck's own
    directory under the repository (owner order 2026-10-05): the newest
    `keep` are kept, older ones go. Returns the backup path."""
    import shutil as _sh
    from engine.deck_paths import backups_dir, keep_newest
    deck = Path(deck_path)
    d = backups_dir(deck)
    d.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    dst = d / ("%s.bak_%s_%s.pptx" % (deck.stem, stamp, why))
    n = 1
    while dst.exists():  # two appends inside one second must not overwrite each other's backup
        n += 1
        dst = d / ("%s.bak_%s-%d_%s.pptx" % (deck.stem, stamp, n, why))
    _sh.copy2(deck, dst)
    dropped = keep_newest(d, "%s.bak_*.pptx" % deck.stem, keep)
    log("backup      %s%s" % (dst, (" (%d older backup(s) removed, %d kept)" % (len(dropped), keep)) if dropped else ""))
    return dst


def powerpoint_running():
    """True when PowerPoint is already running. Asking System Events does NOT
    launch it, while any `tell application id ...` does - which is why the
    enumeration asks this first (owner order 2026-10-06: a selftest must not
    start PowerPoint just to find out that nothing is open)."""
    import subprocess
    try:
        out = subprocess.run(["osascript", "-e",
                              'tell application "System Events" to (name of processes) contains "Microsoft PowerPoint"'],
                             capture_output=True, text=True, timeout=20)
        return out.stdout.strip().lower() == "true"
    except Exception:  # noqa: BLE001 - no answer means do not assume it is open
        return False


def presentations_open():
    """[{path, name, slides}] for every presentation PowerPoint holds, in its
    own order (owner order 2026-10-05).

    The paste that put five of wp_part2's pages into a colleague's file on a
    shared drive landed there because the paste target was addressed as
    `view of document window 1`, with no presentation named: `document
    window 1` is a FIXED index, not the window the user is looking at
    (measured 2026-10-05: four ways of raising another window - set index to
    1, select, activate presentation, open the file again - are all accepted
    by PowerPoint and none of them changes which presentation `document
    window 1` names). So the only safe landing check is to name the
    presentation on the paste and to count the slides of EVERY open file
    before and after.

    The plural queries answer instantly; the obvious repeat loop blocks for
    the whole osascript timeout (measured 2026-08-28).
    """
    if not powerpoint_running():
        return []
    _, _, tell, _ = _pp()
    ok1, paths = tell('    set AppleScript\'s text item delimiters to "|"\n    return (full name of every presentation) as text')
    ok2, counts = tell('    set AppleScript\'s text item delimiters to "|"\n    return (count of slides of every presentation) as text')
    if not (ok1 and ok2):
        return []
    # with nothing open AppleScript answers "missing value", not an empty list
    ps = [x for x in paths.strip().split("|") if x.strip() and x.strip() != "missing value" and x.strip().startswith("/")]
    cs = [x for x in counts.strip().split("|") if x.strip()]
    out = []
    for i, path in enumerate(ps):
        n = int(cs[i]) if i < len(cs) and cs[i].strip().lstrip("-").isdigit() else -1
        out.append({"path": str(Path(path).resolve()), "name": Path(path).name, "slides": n})
    return out


def active_document():
    """The presentation a paste lands in: PowerPoint's ACTIVE window.

    Measured 2026-10-05, and this is the whole incident: `paste object` goes
    to the active window even when the view is written out in full as
    `view of document window 1 of presentation "<deck>"`. A real append with
    another file active put three slides into that other file and none into
    the deck. Naming the presentation is not enough; the deck has to BE the
    active window before anything is pasted.
    """
    _, _, tell, _ = _pp()
    ok, out = tell('    return full name of presentation of active window')
    return str(Path(out.strip()).resolve()) if ok and out.strip() and out.strip() != "missing value" else ""


def focus_deck(deck_path, tries=3):
    """Make the deck the active window, by its full path, and verify.

    The only sequence that moves PowerPoint's active window (measured
    2026-10-05 against eight others, including `set active window to`,
    `select`, `set index to 1` and `activate presentation`, all of which
    report success and change nothing): bring the application forward, then
    open the file again by path. Opening an already-open file does not
    reload it, it raises its window.

    Returns (True, path) when the deck is active, (False, whatever is
    active) when it refuses to come forward. The caller must not paste on
    False: the paste would land in that other file.
    """
    want = str(Path(deck_path).resolve())
    _, _, tell, _ = _pp()
    for _ in range(max(1, tries)):
        tell("    activate")
        tell('    open POSIX file "%s"' % want)
        time.sleep(1.5)
        now = active_document()
        if now == want:
            return True, now
    return False, active_document()


def landing_report(before, after, target_path, expect_delta):
    """(lines, problems) comparing two snapshots of the open presentations.

    The target must have gained exactly expect_delta slides and EVERY other
    open presentation must be untouched. A file that changed is named with
    the count, and nothing is ever deleted from it: a page pasted into
    someone else's deck is their file to fix (owner order 2026-10-05).
    """
    target = str(Path(target_path).resolve())
    b = {p["path"]: p for p in before}
    a = {p["path"]: p for p in after}
    lines, problems = [], []
    nb = b.get(target, {}).get("slides")
    na = a.get(target, {}).get("slides")
    if nb is None or na is None:
        problems.append("the deck %s was not open before or after the paste" % Path(target).name)
    elif na != nb + expect_delta:
        problems.append("%s went from %d to %d slide(s), expected %d" % (Path(target).name, nb, na, nb + expect_delta))
    others = []
    for path, rec in a.items():
        if path == target:
            continue
        was = b.get(path)
        if was is None:
            others.append("%s (opened during the paste, %d slide(s))" % (rec["name"], rec["slides"]))
            continue
        if rec["slides"] != was["slides"]:
            problems.append("%s gained %+d slide(s) (%d -> %d) - the paste landed in it. It is NOT touched by this tool: "
                            "open it and remove the pasted slide(s) by hand, or let its owner do it"
                            % (rec["name"], rec["slides"] - was["slides"], was["slides"], rec["slides"]))
        else:
            others.append("%s %d slide(s), unchanged" % (rec["name"], rec["slides"]))
    for path, rec in b.items():
        if path not in a and path != target:
            others.append("%s (closed during the paste)" % rec["name"])
    lines.append("pasted into %s, %s slides before, %s after; other open presentations unchanged: %s"
                 % (target, nb, na, "; ".join(others) if others else "none open"))
    return lines, problems


def _slide_count(name):
    _, _, tell, _ = _pp()
    ok, out = tell('    count of slides of presentation "%s"' % name)
    return int(out.strip()) if ok and out.strip().isdigit() else -1


def _wait_count(name, want, timeout=20):
    deadline = time.time() + timeout
    n = -1
    while time.time() < deadline:
        n = _slide_count(name)
        if n == want:
            return n
        time.sleep(1)
    return n


# ---------------------------------------------------------------------------
# tools
# ---------------------------------------------------------------------------

def inherit_sources(deck, from_deck_name, log=print):
    """Copy another deck's source records into this deck's store (owner
    order 2026-10-05). Raises on a conflict, naming every key."""
    from engine.source_store import copy_records
    other = resolve_deck(from_deck_name)
    res = copy_records(other, deck)
    if res["conflicts"]:
        raise LiveDeckRefused("inherit_sources_from %s: %d key(s) already in this deck's store with DIFFERENT content: "
                              "%s. Nothing was copied. Decide which version is right, then copy_sources the rest by key."
                              % (Path(other).stem, len(res["conflicts"]), ", ".join(res["conflicts"])))
    log("sources     %d record(s) copied from %s, %d already identical%s; this deck's store now holds %d"
        % (len(res["copied"]), Path(other).stem, len(res["skipped"]),
           ", %d key(s) that deck does not have: %s" % (len(res["missing"]), ", ".join(res["missing"])) if res["missing"] else "",
           res.get("total", 0)))
    return res


def start_deck(deck_name, out_dir=None, log=print, inherit_sources_from=None):
    """A new deck at <out_dir or DECK_HOME>/<deck_name>.pptx (owner order
    2026-09-16: the Desktop by default, so the consultant finds it)."""
    if not re.fullmatch(r"[A-Za-z0-9_\-]{1,64}", str(deck_name or "")):
        raise LiveDeckRefused("deck_name must be letters, digits, underscore or hyphen (got %r)" % deck_name)
    base = Path(str(out_dir)).expanduser() if str(out_dir or "").strip() else DECK_HOME
    if not base.is_absolute():
        base = Path.home() / base
    path = base / (deck_name + ".pptx")
    taken = [path] + [c for c in (PP_IO / deck_name / (deck_name + ".pptx"), PP_IO / deck_name / "deck.pptx") if c.exists()]
    for c in taken:
        if c.exists():
            raise LiveDeckRefused("%s already exists (%d bytes, %s). Two ways out: start_deck with another deck_name, "
                                  "or open_deck %s to keep appending to it."
                                  % (_show(c), c.stat().st_size,
                                     time.strftime("%Y-%m-%d %H:%M", time.localtime(c.stat().st_mtime)), deck_name))
    if base.exists() and not base.is_dir():
        raise LiveDeckRefused("out_dir %s is not a directory" % _show(base))
    make_empty_deck(path)
    log("created     %s (the pages' master and theme, one blank placeholder slide)" % _show(path))
    name, how = ensure_deck_open(path)
    _remember_opened(name, path, "start_deck")
    st = load_state()
    for ln in prune_state(st):
        log("state       " + ln)
    rec = {"deck_name": deck_name, "path": str(path), "name": name, "placeholder_pending": True, "pages": [],
           "started_at": datetime.now().isoformat(timespec="seconds")}
    st["active"] = rec
    st.setdefault("decks", {})[str(path)] = rec
    save_state(st)
    log("active deck %s (%s in PowerPoint, recorded by name and path in %s)" % (_show(path), how, _show(state_path())))
    inherited = inherit_sources(path, inherit_sources_from, log=log) if inherit_sources_from else None
    return {"path": path, "name": name, "how": how, "pages": 0, "inherited_sources": inherited}


def open_deck(name_or_path, log=print, inherit_sources_from=None):
    path = resolve_deck(name_or_path)
    name, how = ensure_deck_open(path)
    _remember_opened(name, path, "open_deck")
    st = load_state()
    for ln in prune_state(st):
        log("state       " + ln)
    known = (st.get("decks") or {}).get(str(path)) or {}
    n = len(fingerprints(path))
    pages = list(known.get("pages") or [])
    if len(pages) != n:
        pages = pages[:n] if len(pages) > n else pages + [None] * (n - len(pages))
    rec = {"deck_name": known.get("deck_name") or (path.parent.name if path.parent.name == path.stem else path.stem), "path": str(path), "name": name,
           "placeholder_pending": bool(known.get("placeholder_pending")) and n == 1 and not fingerprints(path)[0]["names"],
           "pages": [p for p in pages if p] if all(pages) else pages, "opened_at": datetime.now().isoformat(timespec="seconds")}
    st["active"] = rec
    st.setdefault("decks", {})[str(path)] = rec
    save_state(st)
    layouts = deck_layouts(path, [p or {} for p in pages])
    log("active deck %s (%s in PowerPoint): %d page(s)" % (_show(path), how, n))
    inherited = inherit_sources(path, inherit_sources_from, log=log) if inherit_sources_from else None
    return {"path": path, "name": name, "how": how, "pages": n, "layouts": layouts, "records": pages,
            "inherited_sources": inherited}


def page_takes_package_route(final_path):
    """True when this page is written straight into the deck's package.

    Table pages took this route from 2026-10-06; the owner then opened a
    chart page moved the same way in PowerPoint and walked the seven checks
    (no repair prompt, the chart draws, think-cell's toolbar lights up, its
    datasheet opens with the right numbers, an edit redraws the chart, and it
    all survives a save and reopen), so CHART PAGES take it too. The
    clipboard is still in the code and DWDG_FORCE_CLIPBOARD=1 selects it, as
    a way back if a page ever lands wrong.
    """
    if os.environ.get("DWDG_FORCE_CLIPBOARD") == "1":
        return False
    try:
        from engine.package_merge import _zip_dict
        parts = _zip_dict(final_path)
        return "ppt/slides/slide1.xml" in parts
    except Exception:  # noqa: BLE001 - any doubt means the proven route
        return False


def _append_by_package(final_path, page_record, log=print):
    """The clipboard-free append (owner order 2026-10-06), with everything
    the clipboard path does around it: a backup, gate 0, the integrity
    comparison against the page's own final, the deck's page records rebuilt
    from the saved file, the deliverable QA, and a landing line that says
    which route was taken. The deck is saved and closed first and reopened
    afterwards, exactly as edit_page does it."""
    import shutil as _sh
    from engine.package_merge import MergeRefused, append_page_by_package
    st, act = require_active_deck()
    deck = Path(act["path"]).resolve()
    final_path = Path(final_path).resolve()
    if not final_path.exists():
        raise LiveDeckRefused("page final missing: %s" % final_path)
    name, how = ensure_deck_open(deck)
    _flush_and_close(name)  # the consultant's unsaved edits are saved first
    before_fp = fingerprints(deck)
    placeholder = bool(act.get("placeholder_pending")) and len(before_fp) == 1 and not before_fp[0]["names"]
    backup = backup_deck(deck, "append_package", log=log)
    try:
        res = append_page_by_package(final_path, deck, log=log, keep_backup=False)
    except (MergeRefused, LiveDeckRefused) as exc:
        _sh.copy(backup, deck)
        ensure_deck_open(deck)
        raise LiveDeckRefused("the package append was refused and the deck was restored from its backup: %s" % exc)
    except Exception as exc:  # noqa: BLE001 - restore, reopen, report
        _sh.copy(backup, deck)
        ensure_deck_open(deck)
        raise LiveDeckRefused("the package append failed and the deck was restored from its backup: %s: %s"
                              % (type(exc).__name__, exc))
    after_fp = fingerprints(deck)
    new_idx = len(after_fp) - 1
    if placeholder:
        # the blank first slide goes, exactly as the clipboard path drops it
        from pptx import Presentation as _Prs
        _prs = _Prs(str(deck))
        _el = list(_prs.slides._sldIdLst)[0]
        _rid = _el.get(R_NS + "id")
        _prs.slides._sldIdLst.remove(_el)
        _prs.part.drop_rel(_rid)
        _prs.save(str(deck))
        check_structure(deck, "the package append (placeholder removed)")
        after_fp = fingerprints(deck)
        new_idx = len(after_fp) - 1
        log("placeholder blank slide removed; the deck now starts with this page")
    existing_before = [] if placeholder else before_fp
    existing_after = [] if placeholder else after_fp[:len(before_fp)]
    lines, damage = compare_existing(existing_before, existing_after)
    new_diffs = compare_new(after_fp[new_idx], fingerprints(final_path)[0])
    new_line = "slide %d (new): %s" % (new_idx + 1,
                                       "same as the page final (shapes, texts, think-cell or OLE objects)" if not new_diffs
                                       else "DIFFERS from the page final: " + "; ".join(new_diffs))
    for ln in lines + [new_line]:
        log("integrity   " + ln)
    known = [p for p in (act.get("pages") or []) if p] if not placeholder else []
    rec = {"name": page_record.get("name"), "final": str(final_path), "layout": page_record.get("layout"),
           "manifest": str(page_record.get("manifest") or ""), "section": page_record.get("section"),
           "series": page_record.get("series"), "kind": page_record.get("kind") or "page",
           "appended_at": datetime.now().isoformat(timespec="seconds")}
    known = [p for p in known if p.get("name") != rec["name"]] + [rec]
    pages = [hit for _n, hit, _fp in page_map(deck, known)]
    act.update({"placeholder_pending": False, "pages": pages})
    st["active"] = act
    st.setdefault("decks", {})[str(deck)] = act
    save_state(st)
    from engine.assemble_standalone import deck_qa
    recs = []
    for i in range(len(after_fp)):
        p = pages[i] if i < len(pages) else None
        man = {}
        if p and p.get("manifest") and Path(p["manifest"]).exists():
            try:
                man = json.loads(Path(p["manifest"]).read_text(encoding="utf-8"))
            except ValueError:
                man = {}
        recs.append({"name": (p or {}).get("name") or "slide %d" % (i + 1), "final": Path((p or {}).get("final") or final_path),
                     "layout": (p or {}).get("layout") or "unknown", "manifest": man, "note": None})
    qa_lines, qa_failed = deck_qa(deck, recs, log)
    ensure_deck_open(deck)
    landing = ("appended by package into %s, %d slides before, %d after; no clipboard and no PowerPoint window was "
               "used, so nothing else could receive it" % (deck, len(before_fp) if not placeholder else 0, len(after_fp)))
    log("landing     %s" % landing)
    return {"deck": deck, "name": name, "pages": len(after_fp), "page_number": new_idx + 1,
            "integrity": lines + [new_line], "damage": damage or bool(new_diffs),
            "qa": qa_lines, "qa_failed": qa_failed, "landing": landing, "route": "package",
            "parts": res["parts"], "backup": backup}


def _replace_by_package(final_path, page_record, replace_no, log=print):
    """Replace page N without the clipboard (owner order 2026-10-06).

    Three package steps on a COPY of the deck - append the new page at the
    end, remove the old page N with the parts only it used, move the new page
    into position N - then gate 0 on the copy, and only then does the copy
    become the deck. The deck itself is untouched until that last move, so a
    failure anywhere leaves it exactly as it was.
    """
    import shutil as _sh
    from engine.package_merge import MergeRefused, append_page_by_package, delete_slide, move_slide
    st, act = require_active_deck()
    deck = Path(act["path"]).resolve()
    final_path = Path(final_path).resolve()
    replace_no = int(replace_no)
    if not final_path.exists():
        raise LiveDeckRefused("page final missing: %s" % final_path)
    name, how = ensure_deck_open(deck)
    _flush_and_close(name)
    before_fp = fingerprints(deck)
    if not 1 <= replace_no <= len(before_fp):
        ensure_deck_open(deck)
        raise LiveDeckRefused("the active deck has %d page(s), there is no page %d" % (len(before_fp), replace_no))
    from engine.deck_settings import load_settings as _lds, settings_path_for_deck as _spd
    try:
        _locked = set((_lds(_spd(deck)) or {}).get("locked_pages") or [])
    except Exception:  # noqa: BLE001 - unreadable settings never block a build
        _locked = set()
    if replace_no in _locked:
        ensure_deck_open(deck)
        raise LiveDeckRefused("page %d of this deck is locked (deck settings, locked_pages). A locked page was finished "
                              "by hand and replacing it would discard that work." % replace_no)
    backup = backup_deck(deck, "replace_package", log=log)
    work = deck.with_name(deck.stem + ".package_replace.tmp.pptx")
    work.unlink(missing_ok=True)
    _sh.copy(deck, work)
    try:
        res = append_page_by_package(final_path, work, log=log, keep_backup=False)
        gone = delete_slide(work, replace_no)
        check_structure(work, "the package replace (old page removed)")
        n_now = len(fingerprints(work))
        move_slide(work, n_now, replace_no)
        check_structure(work, "the package replace (new page moved into place)")
        after_fp = fingerprints(work)
        if len(after_fp) != len(before_fp):
            raise LiveDeckRefused("the deck would have %d page(s) instead of %d; nothing was written"
                                  % (len(after_fp), len(before_fp)))
        new_diffs = compare_new(after_fp[replace_no - 1], fingerprints(final_path)[0])
        if new_diffs:
            raise LiveDeckRefused("the page at position %d is not the page that was rendered: %s"
                                  % (replace_no, "; ".join(new_diffs)))
    except (MergeRefused, LiveDeckRefused) as exc:
        work.unlink(missing_ok=True)
        ensure_deck_open(deck)
        raise LiveDeckRefused("the package replace was refused; the deck was not written: %s" % exc)
    except Exception as exc:  # noqa: BLE001
        work.unlink(missing_ok=True)
        ensure_deck_open(deck)
        raise LiveDeckRefused("the package replace failed; the deck was not written: %s: %s" % (type(exc).__name__, exc))
    _sh.move(str(work), str(deck))
    check_structure(deck, "the package replace")
    log("package     old page %d removed with %d part(s) only it used; the new page sits at position %d"
        % (replace_no, len(gone), replace_no))
    idx = [i for i in range(len(before_fp)) if i != replace_no - 1]
    lines, damage = compare_existing([before_fp[i] for i in idx], [after_fp[i] for i in idx])
    lines = [re.sub(r"^slide (\d+):", lambda m: "slide %d:" % (idx[int(m.group(1)) - 1] + 1), ln) for ln in lines]
    new_line = "slide %d (replaced): same as the page final (shapes, texts, think-cell or OLE objects)" % replace_no
    for ln in lines + [new_line]:
        log("integrity   " + ln)
    known = [p for p in (act.get("pages") or []) if p]
    rec = {"name": page_record.get("name"), "final": str(final_path), "layout": page_record.get("layout"),
           "manifest": str(page_record.get("manifest") or ""), "section": page_record.get("section"),
           "series": page_record.get("series"), "kind": page_record.get("kind") or "page",
           "appended_at": datetime.now().isoformat(timespec="seconds")}
    known = [p for p in known if p.get("name") != rec["name"]] + [rec]
    pages = [hit for _n, hit, _fp in page_map(deck, known)]
    act.update({"placeholder_pending": False, "pages": pages})
    st["active"] = act
    st.setdefault("decks", {})[str(deck)] = act
    save_state(st)
    from engine.assemble_standalone import deck_qa
    recs = []
    for i in range(len(after_fp)):
        p = pages[i] if i < len(pages) else None
        man = {}
        if p and p.get("manifest") and Path(p["manifest"]).exists():
            try:
                man = json.loads(Path(p["manifest"]).read_text(encoding="utf-8"))
            except ValueError:
                man = {}
        recs.append({"name": (p or {}).get("name") or "slide %d" % (i + 1), "final": Path((p or {}).get("final") or final_path),
                     "layout": (p or {}).get("layout") or "unknown", "manifest": man, "note": None})
    qa_lines, qa_failed = deck_qa(deck, recs, log)
    ensure_deck_open(deck)
    landing = ("replaced slide %d by package in %s, %d slides before, %d after; no clipboard and no PowerPoint window "
               "was used, so nothing else could receive it" % (replace_no, deck, len(before_fp), len(after_fp)))
    log("landing     %s" % landing)
    return {"deck": deck, "name": name, "pages": len(after_fp), "page_number": replace_no,
            "integrity": lines + [new_line], "damage": damage, "qa": qa_lines, "qa_failed": qa_failed,
            "landing": landing, "route": "package", "parts": res["parts"], "removed": gone, "backup": backup}


def append_page(final_path, page_record, log=print, settle=4):
    """page_record: {name, final, layout, manifest (path)} for the QA scope."""
    # a pure table page needs neither PowerPoint nor the clipboard (owner
    # order 2026-10-06); anything with a think-cell chart keeps the route
    # that is proven to keep the chart alive
    if page_takes_package_route(final_path):
        return _append_by_package(final_path, page_record, log=log)
    return _insert_page(final_path, page_record, None, log, settle)


def replace_page(final_path, page_record, page_no, log=print, settle=4):
    """The new page decides the route (owner order 2026-10-06): a pure table
    page is written into the package, anything with a think-cell chart keeps
    the clipboard. What the OLD page is does not matter - removing a page
    takes whatever parts it owned, chart or not."""
    if page_takes_package_route(final_path):
        return _replace_by_package(final_path, page_record, page_no, log=log)
    # the clipboard route (owner ruling 2026-09-13): paste after the page,
    # delete the old one, save in place; every other slide is compared with
    # the file as it was before
    return _insert_page(final_path, page_record, int(page_no), log, settle)


def _insert_page(final_path, page_record, replace_no, log, settle):
    st, act = require_active_deck()
    deck = Path(act["path"]).resolve()
    final_path = Path(final_path).resolve()
    if not final_path.exists():
        raise LiveDeckRefused("page final missing: %s" % final_path)
    BUNDLE_ID, osa, tell, names = _pp()
    name, how = ensure_deck_open(deck)
    before_fp = fingerprints(deck)
    placeholder = bool(act.get("placeholder_pending")) and len(before_fp) == 1 and not before_fp[0]["names"]
    n0 = _slide_count(name)
    if n0 != len(before_fp):
        log("note        PowerPoint shows %d slide(s), the saved file %d: unsaved changes in PowerPoint are kept" % (n0, len(before_fp)))
    if replace_no is not None and not 1 <= replace_no <= n0:
        raise LiveDeckRefused("replace: the active deck has %d page(s), there is no page %d" % (n0, replace_no))
    # copy the page. PowerPoint's dictionary has no insert-from-file and no
    # duplicate across presentations (PowerPoint.sdef, read 2026-09-16), so
    # the slide travels through the clipboard: the consultant's clipboard is
    # saved first, they are told, and it is restored after the paste; what
    # lands is checked against the source before anything is saved.
    from engine.pp_session import remember as _remember, forget as _forget, close_no_save as _close_no_save
    from engine.clipboard_guard import ClipboardGuard
    # where the paste may land (owner order 2026-10-05): every open file is
    # counted before and after, and the file an unqualified paste would hit
    # is recorded. The deck itself was already verified by full path in
    # ensure_deck_open.
    backup_deck(deck, "replace" if replace_no is not None else "append", log=log)
    open_before = presentations_open()
    deck_resolved = str(deck)
    if not any(p["path"] == deck_resolved for p in open_before):
        raise LiveDeckRefused("the deck %s is not among the presentations PowerPoint reports open (%s); nothing was pasted"
                              % (deck, ", ".join(p["name"] for p in open_before) or "none"))
    log("landing     %d presentation(s) open: %s" % (len(open_before), "; ".join("%s %d page(s)" % (p["name"], p["slides"]) for p in open_before)))
    src = _open_and_wait(final_path)
    _remember(src, final_path, "append_page", keep=False)  # the tool's own: closed below, changes discarded
    time.sleep(2)
    ok, out = tell('    return (count of shapes of slide 1 of presentation "%s") as text' % src)
    src_count = int(out.strip()) if ok and out.strip().isdigit() else -1
    ok, out = tell('    set AppleScript\'s text item delimiters to "|"\n    return (name of every shape of slide 1 of presentation "%s") as text' % src)
    src_names = sorted(n for n in out.split("|") if n and not n.startswith("Chart")) if ok else None
    guard = ClipboardGuard().save()
    guard.notify(10)
    log("clipboard   saved (%s); the consultant is told not to copy or paste for about 10 s" % (guard.flavours[:60] or "empty"))
    ok, out = tell('    copy object slide 1 of presentation "%s"' % src)
    if not ok:
        log(guard.restore())
        if _close_no_save(src):
            _forget(final_path)
        raise LiveDeckRefused("copy object failed on %s: %s" % (src, out.strip()[:160]))
    if _close_no_save(src, timeout=30):
        _forget(final_path)
    else:
        log("note        %s is slow to close; continuing (the clipboard already holds the slide; it is closed at the end of the round)" % src)
    # the deck's own window: it must be ACTIVE before anything is pasted
    # (owner order 2026-10-05). The source page was open a moment ago, so
    # the active window is not the deck until this runs.
    _focused, _active_now = focus_deck(deck)
    if not _focused:
        log(guard.restore())
        raise LiveDeckRefused("the deck's window would not come to the front: PowerPoint's active window is %s. "
                              "Nothing was pasted - a paste goes to the active window whatever the script names, "
                              "which is how pages end up in somebody else's file. Click the deck's window and retry."
                              % (Path(_active_now).name if _active_now else "unknown"))
    log("landing     the deck is the active window, verified by full path: %s" % _active_now)
    target = replace_no if replace_no is not None else max(n0, 1)
    view = 'view of document window 1 of presentation "%s"' % name
    ok, out = tell('    go to slide (%s) number %d' % (view, target))
    if not ok:
        # the fallback used to drop the presentation from the view
        # ("view of document window 1") and paste into whatever sat at that
        # fixed index: that is how five of wp_part2's pages landed in a
        # colleague's file on a shared drive (2026-10-05). An unqualified
        # view is never used again - the deck is named or nothing is pasted.
        tell("    activate")
        time.sleep(1)
        ok, out = tell('    go to slide (%s) number %d' % (view, target))
        if not ok:
            log(guard.restore())
            raise LiveDeckRefused("could not move the deck's own window to slide %d (%s). Nothing was pasted: the tool "
                                  "never pastes into a window it cannot name, because an unnamed window is whatever "
                                  "PowerPoint has at that index, which may be another file."
                                  % (target, out.strip()[:160]))
    # the paste is retried a bounded number of times (measured 2026-09-16: a
    # first paste into a freshly created deck sometimes lands nothing while
    # the same clipboard pastes on the next try), and only while the
    # clipboard still holds what copy object put there: its flavour
    # signature is read after the copy and checked before every paste, so
    # whatever the consultant copies in between is never pasted. No
    # activate: the tool does not bring PowerPoint to the front.
    from engine.clipboard_guard import _osa as _clip_osa
    _sig_ok, slide_sig = _clip_osa("return clipboard info")
    ok, out = tell('    return (count of shapes of slide %d of presentation "%s") as text' % (target, name))
    target_shapes0 = int(out.strip()) if ok and out.strip().isdigit() else None
    attempts = 0
    n1 = n0
    collision = None
    for attempts in range(1, 4):
        _ok2, now_sig = _clip_osa("return clipboard info")
        if _sig_ok and _ok2 and now_sig != slide_sig:
            collision = "the clipboard changed between the copy and the paste (something else was copied); nothing was pasted"
            break
        _still, _who = focus_deck(deck, tries=2)
        if not _still:
            collision = ("the deck stopped being the active window before the paste (%s is active); nothing was pasted"
                         % (Path(_who).name if _who else "another file"))
            break
        ok, out = tell("    paste object %s" % view)
        time.sleep(settle)
        n1 = _wait_count(name, n0 + 1, timeout=8 if attempts < 3 else 20)
        if n1 == n0 + 1:
            break
        # nothing landed as a slide: if the target slide gained shapes, the
        # paste went onto it (foreign content) and is undone
        ok, out = tell('    return (count of shapes of slide %d of presentation "%s") as text' % (target, name))
        shapes_now = int(out.strip()) if ok and out.strip().isdigit() else None
        if target_shapes0 is not None and shapes_now is not None and shapes_now > target_shapes0:
            tell('    undo presentation "%s"' % name)
            time.sleep(1)
            ok, out = tell('    return (count of shapes of slide %d of presentation "%s") as text' % (target, name))
            back = int(out.strip()) if ok and out.strip().isdigit() else None
            if back != target_shapes0:
                for _ in range(shapes_now - target_shapes0):
                    tell('    delete shape (count of shapes of slide %d of presentation "%s") of slide %d of presentation "%s"' % (target, name, target, name))
                ok, out = tell('    return (count of shapes of slide %d of presentation "%s") as text' % (target, name))
                back = int(out.strip()) if ok and out.strip().isdigit() else None
            collision = ("the paste put %d foreign shape(s) on slide %d instead of a new slide (the clipboard no longer held the page); "
                         "they were %s" % (shapes_now - target_shapes0, target, "removed" if back == target_shapes0 else "NOT all removed (%s shapes now)" % back))
            break
        tell('    go to slide (%s) number %d' % (view, target))
    clip_line = guard.restore()
    log(clip_line)
    # where the slides actually went (owner order 2026-10-05): the deck gains
    # exactly one, every other open file is untouched. Checked before the
    # content checks below, because a page in somebody else's deck has to be
    # reported even when the paste "worked".
    open_after = presentations_open()
    _land_lines, _land_problems = landing_report(open_before, open_after, deck, 1)
    for _l in _land_lines:
        log("landing     %s" % _l)
    if _land_problems:
        raise LiveDeckRefused("the paste did not land where it was aimed. %s The deck was NOT saved, and no slide was "
                              "deleted from any other file: nothing in another presentation is touched by this tool. %s"
                              % (" ".join(_land_problems), clip_line.strip()))
    if collision:
        raise LiveDeckRefused("%s. The deck was NOT saved; retry, and do not copy or paste while the tool reports the clipboard in use. %s" % (collision, clip_line.strip()))
    if n1 != n0 + 1:
        raise LiveDeckRefused("paste did not land in %d attempt(s): slides %d -> %d (%s). The deck was NOT saved. %s" % (attempts, n0, n1, out.strip()[:120], clip_line.strip()))
    if attempts > 1:
        log("note        the paste landed on attempt %d" % attempts)
    # what landed must be the page (a clipboard collision pastes whatever the
    # consultant copied): shape count and names against the source slide
    k = target + 1
    ok, out = tell('    return (count of shapes of slide %d of presentation "%s") as text' % (k, name))
    got_count = int(out.strip()) if ok and out.strip().isdigit() else -2
    ok, out = tell('    set AppleScript\'s text item delimiters to "|"\n    return (name of every shape of slide %d of presentation "%s") as text' % (k, name))
    got_names = sorted(n for n in out.split("|") if n and not n.startswith("Chart")) if ok else None
    if src_count >= 0 and (got_count != src_count or (src_names is not None and got_names is not None and got_names != src_names)):
        tell('    delete slide %d of presentation "%s"' % (k, name))
        back = _wait_count(name, n0)
        raise LiveDeckRefused("the paste landed something other than the page (%d shape(s) instead of %d%s): the clipboard changed between "
                              "the copy and the paste. The pasted slide was %s; the deck was NOT saved. Retry, and do not copy or paste while the "
                              "tool reports the clipboard in use. %s"
                              % (got_count, src_count, "" if got_names == src_names else "; shape names differ", "removed" if back == n0 else "NOT removed (%d slides now)" % back, clip_line.strip()))
    log("checked     the pasted slide matches the page: %d shape(s), same shape names" % got_count)
    if replace_no is not None:
        # the new slide sits at replace_no + 1; the old one goes
        ok, out = tell('    delete slide %d of presentation "%s"' % (replace_no, name))
        n1 = _wait_count(name, n0)
        if n1 != n0:
            raise LiveDeckRefused("old page %d not removed (%s); slides %d. The deck was NOT saved." % (replace_no, out.strip()[:120], n1))
        log("replaced    slide %d of %s with %s (%s)" % (replace_no, name, final_path.name, how))
    else:
        log("appended    %s -> slide %d of %s (%s)" % (final_path.name, n1, name, how))
    if placeholder:
        ok, out = tell('    delete slide 1 of presentation "%s"' % name)
        n1 = _wait_count(name, n0)
        if n1 != n0:
            raise LiveDeckRefused("placeholder slide not removed (%s); slides %d. The deck was NOT saved." % (out.strip()[:120], n1))
        log("placeholder blank slide removed; the deck now starts with this page")
    # save in place, wait for the file
    mtime0 = deck.stat().st_mtime
    ok, out = tell('    save presentation "%s"' % name)
    deadline = time.time() + 30
    while time.time() < deadline and deck.stat().st_mtime <= mtime0:
        time.sleep(1)
    if deck.stat().st_mtime <= mtime0:
        raise LiveDeckRefused("save reported %r but %s did not change on disk within 30 s (file access grant for %s?)"
                              % (out.strip()[:80], deck.name, deck.parent))
    after_fp = fingerprints(deck)
    if len(after_fp) != n1:
        raise LiveDeckRefused("saved file has %d slide(s), PowerPoint shows %d" % (len(after_fp), n1))
    log("saved       %s in place: %d slide(s) on disk" % (name, len(after_fp)))
    log("structure   " + check_structure(deck, "the append" if replace_no is None else "the replace"))
    # integrity
    new_idx = (replace_no - 1) if replace_no is not None else (len(after_fp) - 1)
    if placeholder:
        existing_before, existing_after, idx_map = [], [], []
    elif replace_no is not None:
        idx_map = [i for i in range(len(before_fp)) if i != new_idx]
        existing_before = [before_fp[i] for i in idx_map]
        existing_after = [after_fp[i] for i in idx_map]
    else:
        idx_map = list(range(len(before_fp)))
        existing_before, existing_after = before_fp, after_fp[:len(before_fp)]
    lines, damage = compare_existing(existing_before, existing_after)
    lines = [re.sub(r"^slide (\d+):", lambda m: "slide %d:" % (idx_map[int(m.group(1)) - 1] + 1), ln) for ln in lines]
    new_diffs = compare_new(after_fp[new_idx], fingerprints(final_path)[0])
    new_line = "slide %d (%s): %s" % (new_idx + 1, "replaced" if replace_no is not None else "new",
                                      "same as the page final (shapes, texts, think-cell or OLE objects)" if not new_diffs
                                      else "DIFFERS from the page final: " + "; ".join(new_diffs))
    for ln in lines + [new_line]:
        log("integrity   " + ln)
    # state (rebuilt from the saved file, owner order 2026-09-17)
    #
    # `pages` is SLIDE-INDEXED: entry N describes slide N+1, None where a
    # slide was added or changed by hand. It used to be maintained by hand -
    # the old code dropped every None (compacting the list, so records slid
    # down to lower indexes) and then wrote the new record at the slide's
    # index, overwriting whichever record had slid into that slot. That is
    # how wp_part2 lost the record of its last page. It is now DERIVED after
    # every write: every slide of the saved deck is matched against the
    # records we know (page_map, the same fingerprint comparison that proves
    # a page landed), so no record is ever written over a neighbour's slot
    # and a hand-added slide keeps its None. A record whose final no longer
    # matches any slide is dropped: the page it named is not in the deck.
    known = [p for p in (act.get("pages") or []) if p] if not placeholder else []
    rec = {"name": page_record.get("name"), "final": str(final_path), "layout": page_record.get("layout"),
           "manifest": str(page_record.get("manifest") or ""), "section": page_record.get("section"),
           # the set this page belongs to, when the consultant named one (owner
           # order 2026-09-22): the later pages of a series read it to keep the
           # layout of the first
           "series": page_record.get("series"),
           "kind": page_record.get("kind") or "page", "appended_at": datetime.now().isoformat(timespec="seconds")}
    known = [p for p in known if p.get("name") != rec["name"]] + [rec]
    pages = [hit for _n, hit, _fp in page_map(deck, known)]
    act.update({"placeholder_pending": False, "pages": pages})
    st["active"] = act
    st.setdefault("decks", {})[str(deck)] = act
    save_state(st)
    # deliverable QA (the assemble_pages set) on the saved deck
    from engine.assemble_standalone import deck_qa
    recs = []
    for i in range(len(after_fp)):
        p = pages[i] if i < len(pages) else None
        man = {}
        if p and p.get("manifest") and Path(p["manifest"]).exists():
            try:
                man = json.loads(Path(p["manifest"]).read_text(encoding="utf-8"))
            except ValueError:
                man = {}
        recs.append({"name": (p or {}).get("name") or "slide %d" % (i + 1), "final": Path((p or {}).get("final") or final_path),
                     "layout": (p or {}).get("layout") or "unknown", "manifest": man, "note": None})
    qa_lines, qa_failed = deck_qa(deck, recs, log)
    return {"deck": deck, "name": name, "pages": len(after_fp), "page_number": new_idx + 1, "integrity": lines + [new_line],
            "damage": damage or bool(new_diffs), "qa": qa_lines, "qa_failed": qa_failed,
            "landing": _land_lines[0] if _land_lines else ""}


# ---------------------------------------------------------------------------
# edit_page: style acts on a finished page of the active deck, no re-render
# ---------------------------------------------------------------------------

THEME_ROLES = ("tx1", "tx2", "bg1", "bg2", "accent1", "accent2", "accent3", "accent4", "accent5", "accent6", "dk1", "dk2", "lt1", "lt2")


def _theme_enum(role):
    from engine.build_table import theme_enum
    try:
        return theme_enum(role)
    except ValueError as exc:
        raise LiveDeckRefused(str(exc))


def _colors_with_defaults(colors, cats):
    """chart_colors may be a list of categories or a map with empty roles:
    the roles then follow the brand's emphasis order (owner ruling 2026-09-14)."""
    from engine.build_table import emphasis_order
    order = emphasis_order()
    if isinstance(colors, list):
        colors = {str(c): None for c in colors}
    out, i = {}, 0
    for cat, role in (colors or {}).items():
        if not role:
            if i >= len(order):
                raise LiveDeckRefused("more uncoloured categories than emphasis colours (%d)" % len(order))
            role = order[i]; i += 1
        out[str(cat)] = role
    return out


def _page_series_unit(rec):
    """The page's series unit (rows, columns, flags) from its own page_intent."""
    import yaml
    if not rec or not rec.get("final"):
        return None
    f = Path(rec["final"]).parent / "page_intent.yaml"
    if not f.exists():
        return None
    intent = yaml.safe_load(f.read_text(encoding="utf-8")) or {}
    for u in intent.get("units") or []:
        if isinstance(u, dict) and u.get("kind") == "series":
            return u
    return None


def chart_frame_on(slide):
    return any(getattr(sh, "has_chart", False) and sh.has_chart for sh in slide.shapes)


def _page_categories(rec):
    """The chart's category labels, from the page's own page_intent."""
    import yaml
    if not rec or not rec.get("final"):
        return []
    d = Path(rec["final"]).parent
    for f in (d / "page_intent.yaml",):
        if f.exists():
            intent = yaml.safe_load(f.read_text(encoding="utf-8")) or {}
            for u in intent.get("units") or []:
                if isinstance(u, dict) and u.get("kind") == "series":
                    return [str(c) for c in (u.get("columns") or [])]
    return []


def _flush_and_close(name, timeout=180):  # PowerPoint drops a document from its list up to ~2 min after close (measured 2026-09-13/14)
    """Save what PowerPoint holds (a consultant's unsaved edits are kept),
    then close the deck so the file can be edited; polled, never assumed."""
    _, _, tell, names = _pp()
    ok, out = tell('    save presentation "%s"' % name)
    time.sleep(2)
    if not _close_and_wait(name, timeout=timeout):
        raise LiveDeckRefused("PowerPoint did not close %s within %d s; nothing was changed" % (name, timeout))


FOOTER_SHAPES = ("slot_footnote", "slot_legend")
SCOPE_HELP = ("scope is one of: page (default) | column N | column head N | column body N | row N | header row | "
              "label column | cell rN cM (r0 = header row, c0 = label column) | rail | rail entry N")


def _is_footer_shape(sh):
    return sh.name in FOOTER_SHAPES or "footnote" in sh.name.lower() or "legend" in sh.name.lower()


def _is_slide_number(sh):
    ph = sh._element.find(".//" + P_NS + "ph")
    return ph is not None and ph.get("type") == "sldNum"


def resolve_size_scope(slide, scope):
    """Owner ruling 2026-09-14: a consultant changes the content size of a
    whole page or of one part of it. Returns (paragraphs, label) - the
    paragraphs whose runs take the size - or raises LiveDeckRefused. The
    footer never resolves: it stays at 8 pt. Addressing follows the table
    unit (data rows and data columns are 1-based; the header row is r0 and
    the label column c0), the column layouts (column N = head + body of
    slot_colN_*) and the rail (paragraph groups split by the empty gap
    paragraph, 1-based)."""
    import re as _re
    text = " ".join(str(scope or "page").strip().lower().split())
    text = text.replace("the ", "").replace("whole ", "").replace("entire ", "").strip() or "page"
    tables = [sh for sh in slide.shapes if getattr(sh, "has_table", False) and sh.has_table]
    cols = sorted({int(m.group(1)) for sh in slide.shapes for m in [_re.match(r"slot_col(\d+)_(head|body)$", sh.name)] if m})
    rail = next((sh for sh in slide.shapes if sh.name == "slot_right_body"), None)
    rail_head = next((sh for sh in slide.shapes if sh.name == "slot_right_header"), None)

    def paras_of(sh):
        return list(sh.text_frame.paragraphs) if sh.has_text_frame else []

    def rail_entries():
        groups, cur = [], []
        for para in paras_of(rail):
            if para.text.strip():
                cur.append(para)
            elif cur:
                groups.append(cur); cur = []
        if cur:
            groups.append(cur)
        return groups

    if "footer" in text or "footnote" in text or "source" in text:
        raise LiveDeckRefused("the footer stays at 8 pt (locked); content_size does not touch it")
    if text in ("page", "all", "everything", "content"):
        out = []
        for sh in slide.shapes:
            if sh.name == "slot_title" or _is_footer_shape(sh) or _is_slide_number(sh):
                continue
            if getattr(sh, "has_table", False) and sh.has_table:
                out += [para for r_ in sh.table.rows for c in r_.cells for para in c.text_frame.paragraphs]
            elif sh.has_text_frame:
                out += paras_of(sh)
        return out, "page"
    m = _re.match(r"^(?:rail|right column|right rail|insights)(?: entry| item| point| bullet)? ?(\d+)?$", text)
    if m:
        if rail is None:
            raise LiveDeckRefused("this page has no rail (slot_right_body); %s" % SCOPE_HELP)
        if m.group(1):
            n = int(m.group(1)); groups = rail_entries()
            if not 1 <= n <= len(groups):
                raise LiveDeckRefused("the rail has %d entr%s, there is no entry %d" % (len(groups), "y" if len(groups) == 1 else "ies", n))
            return groups[n - 1], "rail entry %d" % n
        return paras_of(rail) + (paras_of(rail_head) if rail_head is not None else []), "rail"
    if text in ("header row", "head row", "table header", "headers"):
        if not tables:
            raise LiveDeckRefused("this page has no table; %s" % SCOPE_HELP)
        return [para for c in tables[0].table.rows[0].cells for para in c.text_frame.paragraphs], "header row"
    if text in ("label column", "row labels", "first column", "labels"):
        if not tables:
            raise LiveDeckRefused("this page has no table; %s" % SCOPE_HELP)
        t = tables[0].table
        return [para for ri in range(1, len(t.rows)) for para in t.cell(ri, 0).text_frame.paragraphs], "label column"
    m = _re.match(r"^cell r?(\d+)[ ,]+c?(\d+)$", text)
    if m:
        if not tables:
            raise LiveDeckRefused("this page has no table; %s" % SCOPE_HELP)
        t = tables[0].table; r, c = int(m.group(1)), int(m.group(2))
        if not (0 <= r < len(t.rows) and 0 <= c < len(t.columns)):
            raise LiveDeckRefused("the table has %d data row(s) and %d data column(s); cell r%d c%d is outside it"
                                  % (len(t.rows) - 1, len(t.columns) - 1, r, c))
        return list(t.cell(r, c).text_frame.paragraphs), "cell r%d c%d" % (r, c)
    m = _re.match(r"^row (\d+)$", text)
    if m:
        if not tables:
            raise LiveDeckRefused("this page has no table rows; %s" % SCOPE_HELP)
        t = tables[0].table; r = int(m.group(1))
        if not 1 <= r <= len(t.rows) - 1:
            raise LiveDeckRefused("row %d is outside the %d data row(s) (header row is 'header row')" % (r, len(t.rows) - 1))
        return [para for c in t.rows[r].cells for para in c.text_frame.paragraphs], "row %d" % r
    m = _re.match(r"^column ?(head|header|heading|body)? ?(\d+)$", text) or _re.match(r"^column (\d+) ?(head|header|heading|body)$", text)
    if m:
        part, n = (m.group(1), int(m.group(2))) if m.re.pattern.startswith("^column ?(") else (m.group(2), int(m.group(1)))
        if tables:
            t = tables[0].table
            if not 1 <= n <= len(t.columns) - 1:
                raise LiveDeckRefused("column %d is outside the %d data column(s) (the label column is 'label column')" % (n, len(t.columns) - 1))
            rows = range(0, len(t.rows)) if part in (None, "") else (range(0, 1) if part != "body" else range(1, len(t.rows)))
            return [para for ri in rows for para in t.cell(ri, n).text_frame.paragraphs], "column %d%s" % (n, " " + part if part else "")
        if cols:
            if n not in cols:
                raise LiveDeckRefused("this page has column(s) %s, there is no column %d" % (cols, n))
            names = {"body": ["slot_col%d_body" % n], None: ["slot_col%d_head" % n, "slot_col%d_body" % n], "": None}
            names = names.get(part if part in (None, "body") else "head", ["slot_col%d_head" % n])
            out = [para for sh in slide.shapes if sh.name in names for para in paras_of(sh)]
            return out, "column %d%s" % (n, " " + part if part else "")
        if rail is not None:
            raise LiveDeckRefused("this page has a chart and a rail, no numbered columns; use 'rail' or 'rail entry N'")
        raise LiveDeckRefused("this page has no columns; %s" % SCOPE_HELP)
    raise LiveDeckRefused("scope %r is not understood; %s" % (scope, SCOPE_HELP))


TC_HINT = ("it is a think-cell object: the chart frame, the page's OLE object or one of the labels think-cell "
           "draws. Change it in the think-cell interface on the slide; the pipeline never writes into one, "
           "because think-cell rebuilds the shape from its own data and the edit would be lost or corrupt it")


def _is_think_cell(sh):
    """A shape think-cell owns: the chart frame, the OLE data object, or any
    shape carrying think-cell's own tag list (its labels)."""
    if "think-cell" in sh.name.lower():
        return True
    if getattr(sh, "has_chart", False) and sh.has_chart:
        return True
    if sh.shape_type is not None and "OLE" in str(sh.shape_type):
        return True
    return sh._element.find(".//" + P_NS + "custDataLst") is not None


def _addressed_shape(slide, name, page_no, allow_table=False):
    """The shape an op names, by shape name or by the role words title and
    footnote (owner order 2026-10-05). A think-cell object is refused here,
    once, for every op that addresses a shape."""
    want = str(name or "").strip()
    if not want:
        raise LiveDeckRefused("this op needs `name`: the shape to change (deck_map lists the shape names of every page)")
    alias = {"title": ("slot_title",), "footnote": ("slot_footnote", "slot_legend")}
    names = alias.get(want.lower(), (want,))
    hits = [sh for sh in slide.shapes if sh.name in names]
    if not hits:
        raise LiveDeckRefused("no shape named %r on page %d. The page carries: %s"
                              % (want, page_no, ", ".join(sorted(sh.name for sh in slide.shapes))[:400]))
    sh = hits[0]
    if _is_think_cell(sh):
        raise LiveDeckRefused("%r is not editable here: %s" % (sh.name, TC_HINT))
    return sh


def _shape_geometry(sh):
    return {"left": int(sh.left or 0), "top": int(sh.top or 0),
            "width": int(sh.width or 0), "height": int(sh.height or 0)}


def _emu_from(op, key):
    """left / top given in EMU (left_emu) or centimetres (left_cm)."""
    if op.get(key + "_emu") is not None:
        return int(op[key + "_emu"])
    if op.get(key + "_cm") is not None:
        return int(round(float(op[key + "_cm"]) * 360000))
    if op.get(key) is not None:
        return int(op[key])
    return None


def _set_runs_text(para, text):
    """Replace a paragraph's text and keep the first run's formatting: the
    size, weight and colour the page was built with survive the edit."""
    runs = list(para.runs)
    if not runs:
        para.text = text
        return
    runs[0].text = text
    for r in runs[1:]:
        r._r.getparent().remove(r._r)


def house_style_problems(text, slot="slots.body"):
    """The blocking house-style rules this text breaks (owner order
    2026-10-05): a text edit goes through the same rule set a rendered page
    does, so a review change cannot smuggle in a banned construction."""
    from engine.style import load_style_rules
    rules = load_style_rules(str(REPO / "config/style_rules.md"))
    return ["%s: %s" % (h.rule, h.message()) for h in rules.check(str(text), slot=slot) if h.severity == "block"]


def edit_page(page_no, ops, log=print):
    """ops: list of {op: chart_colors {colors}, highlight_col {col, label},
    shade_row {row}, delete_shape {name}, content_size {pt, scope},
    chart_labels {decimals, percentages, series_names}, recolor {}}. The deck is
    saved and closed, the file edited, the brand and typography gates run
    on that slide; on a miss the file is restored from its backup. The deck
    is reopened either way. Returns {png, lines, applied}."""
    import shutil as _sh
    from pptx import Presentation
    from pptx.util import Pt, Emu
    st, act = require_active_deck()
    deck = Path(act["path"]).resolve()
    page_no = int(page_no)
    fps = fingerprints(deck)
    if not ops or not isinstance(ops, list):
        raise LiveDeckRefused("edit_page needs ops: a list of {op: chart_colors | highlight_col | shade_row | delete_shape | content_size, ...}")
    name, how = ensure_deck_open(deck)
    _flush_and_close(name)
    fps = fingerprints(deck)
    if not 1 <= page_no <= len(fps):
        ensure_deck_open(deck)
        raise LiveDeckRefused("the active deck has %d page(s), there is no page %d" % (len(fps), page_no))
    # a page the deck declares finished by hand is not edited either (owner
    # order 2026-10-05): the lock used to guard render_page's replace only
    from engine.deck_settings import load_settings as _lds, settings_path_for_deck as _spd
    try:
        _locked = set((_lds(_spd(deck)) or {}).get("locked_pages") or [])
    except Exception:  # noqa: BLE001 - unreadable settings never block an edit
        _locked = set()
    if page_no in _locked:
        ensure_deck_open(deck)
        raise LiveDeckRefused("page %d of this deck is locked (deck settings, locked_pages); edit_page refuses it. "
                              "get_deck_settings shows the list; update_deck_settings with unlock_pages: [\"%d\"] "
                              "unlocks it if the consultant says so." % (page_no, page_no))
    pages = act.get("pages") or []
    rec = pages[page_no - 1] if page_no - 1 < len(pages) else None
    from engine.deck_paths import backups_dir as _bdir
    _bdir(deck).mkdir(parents=True, exist_ok=True)
    backup = _bdir(deck) / (deck.stem + ".before_edit.pptx")
    _sh.copy(deck, backup)
    prs = Presentation(str(deck))
    slide = prs.slides[page_no - 1]
    applied = []
    hand_sized = []
    label_plans = []
    recolor_expect = 0
    try:
        for op in ops:
            kind = (op or {}).get("op")
            if kind == "chart_colors":
                cats = _page_categories(rec)
                colors = _colors_with_defaults(op.get("colors") or {}, cats)
                charts = [sh for sh in slide.shapes if getattr(sh, "has_chart", False) and sh.has_chart]
                if not charts:
                    raise LiveDeckRefused("page %d carries no chart" % page_no)
                if not cats:
                    raise LiveDeckRefused("the chart's categories are unknown (no page_intent beside the page final); colours need the category order")
                from engine.chart_colors import color_chart_points
                for role in colors.values():
                    _theme_enum(role)  # theme roles only, refused otherwise
                for ch in charts:
                    try:
                        color_chart_points(ch.chart, cats, colors)
                    except ValueError as exc:
                        raise LiveDeckRefused(str(exc))
                applied.append("chart colours: %s" % ", ".join("%s -> %s" % kv for kv in colors.items()))
            elif kind in ("highlight_col", "shade_row"):
                tables = [sh for sh in slide.shapes if getattr(sh, "has_table", False) and sh.has_table]
                if not tables:
                    raise LiveDeckRefused("page %d carries no table" % page_no)
                gf = tables[0]
                from qa.qa_brand import read_theme
                scheme, _ = read_theme(str(deck))
                import yaml
                style = ((yaml.safe_load((REPO / "brand/dwdg/mapping.yaml").read_text(encoding="utf-8"))["layouts"]["data_table"]
                          .get("table_style") or {}).get("content") or {})
                from engine.build_table import content_style, _resolve_color
                stl = content_style(style)
                if kind == "shade_row":
                    r = int(op.get("row") or 0)
                    if not 1 <= r <= len(gf.table.rows) - 1:
                        raise LiveDeckRefused("shade_row %d is outside the %d data row(s)" % (r, len(gf.table.rows) - 1))
                    from pptx.dml.color import RGBColor
                    fill = _resolve_color(stl["shade"]["fill"], scheme)
                    for c in range(len(gf.table.columns)):
                        cell = gf.table.cell(r, c)
                        cell.fill.solid(); cell.fill.fore_color.rgb = RGBColor.from_string(fill)
                    applied.append("row %d shaded" % r)
                else:
                    col = int(op.get("col") or 0)
                    label = str(op.get("label") or "")
                    n_data = len(gf.table.columns) - 1
                    if not 1 <= col <= n_data:
                        raise LiveDeckRefused("highlight_col %d is outside the %d data column(s)" % (col, n_data))
                    from engine.text_metrics import line_emu
                    from pptx.enum.shapes import MSO_SHAPE
                    from pptx.enum.text import PP_ALIGN
                    from pptx.dml.color import RGBColor
                    size = None
                    for r_ in range(len(gf.table.rows)):
                        for c_ in range(len(gf.table.columns)):
                            for para in gf.table.cell(r_, c_).text_frame.paragraphs:
                                for run in para.runs:
                                    if run.font.size:
                                        size = run.font.size.pt
                    size = size or 12
                    label_h = line_emu(size) + 2 * stl["cell_margin_emu"]
                    # make room: the table moves down by the tag height and the
                    # data rows give up that height equally
                    n_rows = len(gf.table.rows) - 1
                    cut = label_h // max(1, n_rows)
                    for r_ in range(1, len(gf.table.rows)):
                        gf.table.rows[r_].height = Emu(max(200000, gf.table.rows[r_].height - cut))
                    gf.top = Emu(gf.top + label_h)
                    gf.height = Emu(sum(r_.height for r_ in gf.table.rows))
                    x = gf.left + sum(gf.table.columns[i].width for i in range(col))
                    w = gf.table.columns[col].width
                    frame = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, x, gf.top, w, gf.height)
                    frame.name = "%s_highlight_frame" % gf.name
                    frame.fill.background()
                    frame.line.color.rgb = RGBColor.from_string(_resolve_color(stl["highlight"]["line"], scheme))
                    frame.line.width = Emu(int(stl["highlight"].get("w", 19050)))
                    frame.shadow.inherit = False
                    tag = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, x, gf.top - label_h, w, Emu(label_h))
                    tag.name = "%s_highlight_label" % gf.name
                    tag.fill.solid(); tag.fill.fore_color.rgb = RGBColor.from_string(_resolve_color(stl["highlight"]["label_fill"], scheme))
                    tag.line.fill.background(); tag.shadow.inherit = False
                    tf = tag.text_frame; tf.text = label
                    tf.margin_top = tf.margin_bottom = Emu(0)
                    for para in tf.paragraphs:
                        para.alignment = PP_ALIGN.CENTER
                        for run in para.runs:
                            run.font.size = Pt(size); run.font.bold = True
                            run.font.color.rgb = RGBColor.from_string(_resolve_color(stl["highlight"]["label_color"], scheme))
                    applied.append("column %d framed with the tag %r" % (col, label))
            elif kind in ("delete_shape", "delete"):
                sh = _addressed_shape(slide, op.get("name"), page_no, allow_table=True)
                nm = sh.name
                for other in [x for x in slide.shapes if x.name == nm]:
                    if _is_think_cell(other):
                        raise LiveDeckRefused("%r is not deleted here: %s" % (nm, TC_HINT))
                    other._element.getparent().remove(other._element)
                applied.append("shape %r deleted" % nm)
            elif kind == "content_size":
                try:
                    pt = float(op.get("pt") or 0)
                except (TypeError, ValueError):
                    pt = 0
                if not 6 <= pt <= 40:
                    raise LiveDeckRefused("content_size needs pt, a font size in points (6 to 40; the default band is 11 to 14)")
                paras, label = resolve_size_scope(slide, op.get("scope"))
                n_runs = 0
                for para in paras:
                    for run in para.runs:
                        run.font.size = Pt(pt); n_runs += 1
                if n_runs == 0:
                    raise LiveDeckRefused("scope %r holds no text on page %d" % (label, page_no))
                band_note = "" if 11 <= pt <= 14 else "; outside the default 11 to 14 pt band, applied as asked"
                applied.append("content size %gpt on %d run(s), scope: %s%s" % (pt, n_runs, label, band_note))
                hand_sized.append({"pt": pt, "scope": label, "runs": n_runs})
            elif kind == "chart_labels":
                # owner ruling 2026-09-15: the three think-cell label settings
                # per page, on a finished page (engine/chart_labels)
                from engine.chart_labels import ChartLabelError, apply as _apply_labels, field_problems, plan_from_series
                over = {k: op[k] for k in ("decimals", "percentages", "series_names") if k in op}
                if not over:
                    raise LiveDeckRefused("chart_labels needs one of decimals (auto | 0 | 1), percentages (true | false), "
                                          "series_names (true | false | legend)")
                probs = field_problems("chart_labels", over.get("decimals"), over.get("percentages"), over.get("series_names"))
                if probs:
                    raise LiveDeckRefused("; ".join(probs))
                unit = _page_series_unit(rec)
                if not unit:
                    raise LiveDeckRefused("the chart's series are unknown (no page_intent beside the page final); chart labels need the rows")
                if not chart_frame_on(slide):
                    raise LiveDeckRefused("page %d carries no chart" % page_no)
                from engine.page_intent import order_series_columns
                _cols, _rows, _ = order_series_columns(unit)
                plan = plan_from_series(_rows, _cols, bool(unit.get("parts_of_one_total")),
                                        decimals=over.get("decimals", unit.get("decimals", "auto")),
                                        percentages=over.get("percentages", unit.get("percentages")),
                                        series_names=over.get("series_names", unit.get("series_names", True)))
                try:
                    lines_ = _apply_labels(slide, plan)
                except ChartLabelError as exc:
                    raise LiveDeckRefused(str(exc))
                label_plans.append(plan)
                applied.append("chart labels: %s (%s)" % ("; ".join(lines_), "; ".join(plan["notes"])))
            elif kind == "recolor":
                # owner order 2026-09-16: think-cell rebuilds the chart when it is
                # moved or edited in PowerPoint and the data-point fills go with it;
                # this writes the page's own colours back from its intent
                unit = _page_series_unit(rec)
                if not unit:
                    raise LiveDeckRefused("the chart's series are unknown (no page_intent beside the page final); recolor needs the intent")
                charts = [sh for sh in slide.shapes if getattr(sh, "has_chart", False) and sh.has_chart]
                if not charts:
                    raise LiveDeckRefused("page %d carries no chart" % page_no)
                if not unit.get("colors") and unit.get("forecast_from") is None:
                    raise LiveDeckRefused("page %d has no point colours to restore: its series unit names neither colors nor forecast_from" % page_no)
                from engine.page_intent import order_series_columns
                _cols, _rows, _ = order_series_columns(unit)
                cats = [str(c) for c in _cols]
                from engine.chart_colors import color_chart_points, point_fills, point_tints, tint_points
                from engine.chart_labels import recolour_labels_in_columns
                done = []
                for ch in charts:
                    try:
                        if unit.get("colors"):
                            done += [("colour",) + tuple(x) for x in color_chart_points(ch.chart, cats, _colors_with_defaults(unit["colors"], cats))]
                        if unit.get("forecast_from") is not None:
                            done += [("tint", c, si) for c, si, _ in tint_points(ch.chart, cats, str(unit["forecast_from"]))]
                    except ValueError as exc:
                        raise LiveDeckRefused(str(exc))
                relab = recolour_labels_in_columns(slide, cats, str(unit["forecast_from"])) if unit.get("forecast_from") is not None else 0
                recolor_expect = len(done)
                applied.append("chart recoloured from the page intent: %d data-point fill(s) (%s), %d label(s) turned dk1"
                               % (len(done), ", ".join(sorted({d[0] for d in done})), relab))
            elif kind == "relabel":
                # the labels this pipeline writes are static text (think-cell's
                # own field is replaced); after someone edits the datasheet the
                # bars move and the numbers do not. This rewrites them from the
                # chart's current data (owner order 2026-10-06).
                from engine.chart_labels import relabel_from_chart, chart_values
                from engine.page_intent import order_series_columns
                unit0 = _page_series_unit(rec)
                if not unit0 or not (unit0.get("rows") or {}):
                    raise LiveDeckRefused("the page's own data is unknown (no page_intent beside the page final); "
                                          "relabel needs it to tell which value each stale label stood for")
                cats, _old_rows, _ = order_series_columns(unit0)
                cats = [str(c) for c in cats]
                old_rows = [(k, [float(x or 0) for x in v]) for k, v in _old_rows.items()]
                # the page's OWN label plan decides the format, not a fresh
                # derivation: the spec beside the page final records what was
                # printed (decimals, percentages), and a relabel must not add
                # percentages a page deliberately prints without
                _plan_spec = {}
                if rec and rec.get("final"):
                    _sp = Path(rec["final"]).parent / "spec.yaml"
                    if _sp.exists():
                        try:
                            import yaml as _yaml_rl
                            _plan_spec = (_yaml_rl.safe_load(_sp.read_text(encoding="utf-8")) or {}).get("chart_labels") or {}
                        except Exception:  # noqa: BLE001 - an unreadable spec falls back to the op's own values
                            _plan_spec = {}
                unit = unit0 or {}
                _dec = op.get("decimals", _plan_spec.get("decimals", unit.get("decimals", 0)))
                try:
                    _dec = 0 if str(_dec) == "auto" else int(_dec)
                except (TypeError, ValueError):
                    _dec = 0
                _pct = op.get("percentages", _plan_spec.get("percentages", bool(unit.get("parts_of_one_total"))))
                changes, probs = relabel_from_chart(slide, cats, old_rows, decimals=_dec, percentages=bool(_pct))
                if probs:
                    raise LiveDeckRefused("relabel refused, nothing was changed:\n- " + "\n- ".join(probs))
                if not changes:
                    applied.append("relabel: every label already matches the chart's data")
                else:
                    applied.append("relabel: %d label(s) rewritten from the chart's data (%s)"
                                   % (len(changes), "; ".join("%s %s -> %s" % c for c in changes[:6])
                                      + (" and more" if len(changes) > 6 else "")))
                # what relabel CANNOT repair (measured 2026-10-06): when
                # think-cell rebuilds the chart it may draw the stack in the
                # opposite order and it drops the data-point fills, so the
                # numbers come back right on a page that is drawn wrong. Both
                # are read off the file and said out loud, because relabel
                # touches text only - not one shape moved in the measurement.
                from engine.chart_labels import match_series as _ms, chart_frame as _cf
                from engine.chart_colors import point_fills as _pf
                _map, _ = _ms(old_rows, chart_values(slide))
                if _map and [_map[i] for i in sorted(_map)] != sorted(_map.values()):
                    applied.append("WARNING the chart holds its series in a different order from this page's data, so "
                                   "think-cell has rebuilt it: look at the page, the segments may now be stacked the "
                                   "other way up and the value labels sit where they were")
                if unit0.get("forecast_from") and not _pf(_cf(slide).chart):
                    applied.append("WARNING the forecast columns have lost their lighter fill (think-cell drops the "
                                   "data-point colours when it rebuilds a chart): run chart_colors to put them back")
            elif kind == "set_text":
                sh = _addressed_shape(slide, op.get("name"), page_no)
                if not sh.has_text_frame:
                    raise LiveDeckRefused("%r holds no text" % sh.name)
                paras = op.get("paragraphs")
                if paras is None:
                    if op.get("text") is None:
                        raise LiveDeckRefused("set_text needs `text` (one paragraph) or `paragraphs` (one string per paragraph)")
                    paras = [str(op["text"])]
                paras = [str(x) for x in paras]
                before = sh.text_frame.text
                _probs = []
                for t in paras:
                    _probs += house_style_problems(t, slot="slots.%s" % sh.name)
                if _probs:
                    raise LiveDeckRefused("the new text breaks house style, nothing was changed:\n- " + "\n- ".join(_probs))
                have = list(sh.text_frame.paragraphs)
                if len(paras) > len(have):
                    raise LiveDeckRefused("%r has %d paragraph(s), the op gives %d; give one string per existing paragraph "
                                          "(the renderer owns how many there are)" % (sh.name, len(have), len(paras)))
                for para, t in zip(have, paras):
                    _set_runs_text(para, t)
                for para in have[len(paras):]:
                    _set_runs_text(para, "")
                applied.append("set_text %s: %r -> %r" % (sh.name, before[:60], sh.text_frame.text[:60]))
            elif kind == "set_cell":
                sh = _addressed_shape(slide, op.get("name"), page_no, allow_table=True)
                if not (getattr(sh, "has_table", False) and sh.has_table):
                    raise LiveDeckRefused("%r is not a table" % sh.name)
                tbl = sh.table
                try:
                    r, c = int(op.get("row")), int(op.get("col"))
                except (TypeError, ValueError):
                    raise LiveDeckRefused("set_cell needs row and col, counted from 1 over the grid as it prints "
                                          "(row 1 is the header row, column 1 the row-label column)")
                if not (1 <= r <= len(tbl.rows) and 1 <= c <= len(tbl.columns)):
                    raise LiveDeckRefused("%r is %d row(s) by %d column(s); row %s column %s is outside it"
                                          % (sh.name, len(tbl.rows), len(tbl.columns), r, c))
                text = str(op.get("text") if op.get("text") is not None else "")
                _probs = house_style_problems(text, slot="slots.%s" % sh.name)
                if _probs:
                    raise LiveDeckRefused("the new cell text breaks house style, nothing was changed:\n- " + "\n- ".join(_probs))
                cell = tbl.cell(r - 1, c - 1)
                before = cell.text
                _ps = list(cell.text_frame.paragraphs)
                _set_runs_text(_ps[0], text)
                for para in _ps[1:]:
                    _set_runs_text(para, "")
                applied.append("set_cell %s r%dc%d: %r -> %r" % (sh.name, r, c, before[:40], text[:40]))
            elif kind == "move":
                sh = _addressed_shape(slide, op.get("name"), page_no)
                before = _shape_geometry(sh)
                l, t = _emu_from(op, "left"), _emu_from(op, "top")
                if l is None and t is None:
                    raise LiveDeckRefused("move needs left and/or top, in EMU (left_emu) or centimetres (left_cm)")
                if l is not None:
                    sh.left = Emu(int(l))
                if t is not None:
                    sh.top = Emu(int(t))
                applied.append("move %s: left %d -> %d, top %d -> %d"
                               % (sh.name, before["left"], int(sh.left), before["top"], int(sh.top)))
            elif kind == "swap":
                names = op.get("names") or []
                if len(names) != 2:
                    raise LiveDeckRefused("swap needs names: [<shape>, <shape>] - the two shapes trade places")
                a_sh = _addressed_shape(slide, names[0], page_no)
                b_sh = _addressed_shape(slide, names[1], page_no)
                ga, gb = _shape_geometry(a_sh), _shape_geometry(b_sh)
                for sh_, g in ((a_sh, gb), (b_sh, ga)):
                    sh_.left, sh_.top, sh_.width, sh_.height = Emu(g["left"]), Emu(g["top"]), Emu(g["width"]), Emu(g["height"])
                applied.append("swap %s <-> %s: %s <-> %s" % (a_sh.name, b_sh.name, ga, gb))
            elif kind == "set_notes":
                text = str(op.get("text") if op.get("text") is not None else "")
                # the notes pane is the operator's message, not slide copy, so
                # only the rules the style file scopes to notes apply
                _probs = house_style_problems(text, slot="notes[0]")
                if _probs:
                    raise LiveDeckRefused("the speaker notes break house style, nothing was changed:\n- " + "\n- ".join(_probs))
                before = slide.notes_slide.notes_text_frame.text if slide.has_notes_slide else ""
                slide.notes_slide.notes_text_frame.text = text
                applied.append("set_notes: %d character(s) -> %d" % (len(before), len(text)))
            else:
                raise LiveDeckRefused("unknown op %r; ops are set_text, set_cell, move, swap, delete_shape, set_notes, "
                                      "relabel, chart_colors, highlight_col, shade_row, content_size, chart_labels, "
                                      "recolor" % kind)
        prs.save(str(deck))
        check_structure(deck, "edit_page")  # a miss raises LiveDeckRefused -> rollback below
        if recolor_expect:
            from engine.chart_colors import point_fills as _pf, point_tints as _pt
            _sl2 = Presentation(str(deck)).slides[page_no - 1]
            _back = sum(len(_pf(sh.chart)) + len(_pt(sh.chart)) for sh in _sl2.shapes if getattr(sh, "has_chart", False) and sh.has_chart)
            if _back < recolor_expect:
                raise LiveDeckRefused("recolor read back %d data-point fill(s) on the deck, %d were written" % (_back, recolor_expect))
        if label_plans:
            from engine.chart_labels import verify as _verify_labels
            _probs = _verify_labels(Presentation(str(deck)).slides[page_no - 1], label_plans[-1])
            if _probs:
                raise LiveDeckRefused("chart labels read back on the deck: " + "; ".join(_probs))
        # gates on that slide, in the page's own scope
        from qa.qa_brand import check_brand
        from qa.qa_typography import check_typography
        layout = (rec or {}).get("layout") or "unknown"
        man = {}
        if rec and rec.get("manifest") and Path(rec["manifest"]).exists():
            man = json.loads(Path(rec["manifest"]).read_text(encoding="utf-8"))
        scope = set((man.get("slots") or {}).keys()) | {sh.name for sh in Presentation(str(deck)).slides[page_no - 1].shapes
                                                       if (getattr(sh, "has_table", False) and sh.has_table) or sh.name.endswith(("_highlight_label", "_highlight_frame"))}
        scope = {x for x in scope if not x.startswith(("table:", "band:"))}
        problems = []
        if layout != "unknown" and scope:
            bp, bchk = check_brand(str(deck), str(REPO / "brand/dwdg/mapping.yaml"), layout, scope=scope, slide_index=page_no - 1)
            problems += ["brand: " + x for x in bp if "zero runs checked" not in x]
            was_hand = bool(hand_sized or (rec or {}).get("hand_sized"))
            tp, tchk, tsizes, _ = check_typography(str(deck), str(REPO / "brand/dwdg/mapping.yaml"), layout, scope=scope, slide_index=page_no - 1,
                                                   hand_sized=was_hand)
            problems += ["typography: " + x for x in tp if "zero runs checked" not in x]
            gate_line = "gates on page %d: brand %d run(s), typography %d run(s), content sizes %s%s" % (
                page_no, bchk, tchk, sorted(tsizes),
                " (hand-set sizes: the one-size-per-page rule and the 11 to 14 band do not apply; the footer stays 8 pt)" if was_hand else "")
        else:
            gate_line = "gates on page %d: skipped (no page record for this slide; render it with this tool to get one)" % page_no
        if problems:
            _sh.copy(backup, deck)
            ensure_deck_open(deck)
            raise LiveDeckRefused("edit rolled back, the gates refused it:\n- " + "\n- ".join(problems))
    except LiveDeckRefused:
        if deck.exists() and backup.exists():
            _sh.copy(backup, deck)
        ensure_deck_open(deck)
        raise
    except Exception as exc:  # noqa: BLE001 - restore, reopen, report
        _sh.copy(backup, deck)
        ensure_deck_open(deck)
        raise LiveDeckRefused("edit failed and was rolled back: %s: %s" % (type(exc).__name__, exc))
    backup.unlink(missing_ok=True)
    if hand_sized and rec is not None:
        # the marker that a person set these sizes (owner ruling 2026-09-14):
        # later gates on this page read it and leave the sizes alone
        marks = list(rec.get("hand_sized") or [])
        marks += [dict(h, at=datetime.now().isoformat(timespec="seconds")) for h in hand_sized]
        rec["hand_sized"] = marks
        save_state(st)
        log("hand-sized  page %d marked: %s" % (page_no, "; ".join("%gpt on %s" % (h["pt"], h["scope"]) for h in hand_sized)))
    log("edited      page %d of %s: %s" % (page_no, name, "; ".join(applied)))
    log(gate_line)
    ensure_deck_open(deck)
    # the preview used to land beside the deck, i.e. on the Desktop (owner
    # order 2026-10-05): twenty-four of them were sitting there. It keeps a
    # page number and a timestamp, three per page.
    from engine.deck_paths import previews_dir as _pdir, keep_newest as _keep
    _pv = _pdir(deck); _pv.mkdir(parents=True, exist_ok=True)
    png = _pv / ("%s_page%02d_edit_%s.png" % (deck.stem, page_no, datetime.now().strftime("%Y%m%d_%H%M%S")))
    export_slide_of_deck(deck, page_no, png, log)
    _dropped = _keep(_pv, "%s_page%02d_edit_*.png" % (deck.stem, page_no), 3)
    _keep(_pv, "%s_page%02d_edit_*.preview1600.png" % (deck.stem, page_no), 3)
    if _dropped:
        log("previews    %d older preview(s) of page %d removed, 3 kept" % (len(_dropped), page_no))
    return {"deck": deck, "page_number": page_no, "applied": applied, "png": png, "gate_line": gate_line}


def export_slide_of_deck(deck_path, page_no, png, log=print, timeout=120):
    """One slide of the (open) deck to PNG: PowerPoint saves the deck as a
    PDF under build/pp_io/_previews (owner order 2026-09-16: no clipboard),
    PyMuPDF renders the page; the deck file is verified unchanged."""
    import hashlib
    from engine.fill_chart import export_pdf, pdf_page_png, FillError
    deck_path = Path(deck_path).resolve()
    name, _ = ensure_deck_open(deck_path)
    before = hashlib.sha256(deck_path.read_bytes()).hexdigest()
    png = Path(png); png.unlink(missing_ok=True)
    # the PDF lands where PowerPoint may write without asking (see
    # fill_chart.preview_pdf_path) and is removed once rendered
    from engine.fill_chart import preview_pdf_path
    pdf = preview_pdf_path(deck_path.stem)
    try:
        export_pdf(name, pdf, timeout=timeout)
        pdf_page_png(pdf, page_no, png)
    except FillError as exc:
        raise LiveDeckRefused("preview export failed: %s" % exc)
    finally:
        pdf.unlink(missing_ok=True)
    if hashlib.sha256(deck_path.read_bytes()).hexdigest() != before:
        raise LiveDeckRefused("PowerPoint changed the deck during the preview export")
    if not png.exists() or png.stat().st_size == 0:
        raise LiveDeckRefused("preview export failed: no PNG rendered from %s" % pdf)
    log("preview     %s (PowerPoint PDF export of page %d, rendered)" % (png, page_no))
    return png


def main():
    import argparse
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    s1 = sub.add_parser("start"); s1.add_argument("deck_name")
    s2 = sub.add_parser("open"); s2.add_argument("deck")
    s3 = sub.add_parser("append"); s3.add_argument("final"); s3.add_argument("--layout", default="unknown"); s3.add_argument("--name", default="")
    args = ap.parse_args()
    try:
        if args.cmd == "start":
            r = start_deck(args.deck_name)
        elif args.cmd == "open":
            r = open_deck(args.deck)
            print("pages: %d; layouts: %s" % (r["pages"], ", ".join(r["layouts"])))
        else:
            r = append_page(args.final, {"name": args.name or Path(args.final).stem, "final": args.final, "layout": args.layout, "manifest": ""})
            print("deck %s: %d page(s), this page is number %d; QA %s" % (r["deck"], r["pages"], r["page_number"], "FAIL" if r["qa_failed"] else "PASS"))
    except LiveDeckRefused as exc:
        print("REFUSED: %s" % exc)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())


# ---------------------------------------------------------------------------
# table of contents (owner ruling 2026-09-14): a native page on the master's
# "Agenda" slide layout, one numbered line per deck section, generated from
# the active deck's page records and refreshed on demand. The think-cell
# agenda object of the deck path is tc-managed (chapter names are a hand act
# in the think-cell UI, M1 negative probe on record) and is not reused.
# ---------------------------------------------------------------------------

TOC_MARKER = "toc_sections"
TOC_LAYOUT = "Agenda"
TOC_TITLE = "Agenda"


def deck_sections(pages):
    """Section names in order of first appearance; pages without one stay out."""
    out = []
    for p in pages or []:
        sec = (p or {}).get("section")
        if sec and (p or {}).get("kind") != "toc" and str(sec) not in out:
            out.append(str(sec))
    return out


def _toc_index(prs):
    for i, sl in enumerate(prs.slides):
        if any(sh.name == TOC_MARKER for sh in sl.shapes):
            return i
    return None


def _deck_closed_or_refuse(deck, what):
    """These two work on the FILE, so PowerPoint must not be holding it
    (owner order 2026-10-05). Saying so is better than saving over an open
    document: PowerPoint would write its own copy back on top."""
    open_now = {p["path"]: p for p in presentations_open()}
    if str(Path(deck).resolve()) in open_now:
        raise LiveDeckRefused("%s works on the closed file, and PowerPoint has %s open. Close it in PowerPoint "
                              "(the deck keeps everything it has saved) and run this again."
                              % (what, Path(deck).name))


def _page_guard(deck, page_no, n_pages, what):
    """The checks both page operations share: a real page number and no lock."""
    if not 1 <= page_no <= n_pages:
        raise LiveDeckRefused("the deck has %d page(s), there is no page %d" % (n_pages, page_no))
    from engine.deck_settings import load_settings as _lds, settings_path_for_deck as _spd
    try:
        locked = set((_lds(_spd(deck)) or {}).get("locked_pages") or [])
    except Exception:  # noqa: BLE001
        locked = set()
    if page_no in locked:
        raise LiveDeckRefused("page %d of this deck is locked (deck settings, locked_pages); %s refuses it. "
                              "update_deck_settings with unlock_pages: [\"%d\"] unlocks it if the consultant says so."
                              % (page_no, what, page_no))


def delete_page(page_no, log=print):
    """Remove one page from the active deck, file level, PowerPoint closed.

    The slide's relationship is dropped from the presentation, which takes
    the slide part out of the package graph; every part only that slide
    reached (its rels, its think-cell tags, its OLE object, its chart and
    the chart's workbook, media nothing else uses) goes with it, and every
    part another slide still reaches stays. That is the 2026-09-14 failure
    class - a delete that left parts behind and a later insert that reused
    a part name - so gate 0 runs on the saved file and the page records are
    rebuilt from it.
    """
    import shutil as _sh
    from pptx import Presentation
    st, act = require_active_deck()
    deck = Path(act["path"]).resolve()
    _deck_closed_or_refuse(deck, "delete_page")
    before_fp = fingerprints(deck)
    _page_guard(deck, int(page_no), len(before_fp), "delete_page")
    page_no = int(page_no)
    backup = backup_deck(deck, "delete_page", log=log)
    before_parts = _package_parts(deck)
    from engine.package_merge import delete_slide as _del_slide
    gone = _del_slide(deck, page_no)
    try:
        check_structure(deck, "delete_page")
    except LiveDeckRefused:
        _sh.copy(backup, deck)
        raise
    after_parts = _package_parts(deck)
    kept_shared = len(after_parts)
    log("deleted     page %d of %s: %d part(s) removed with it (%s%s), %d part(s) kept"
        % (page_no, deck.name, len(gone), ", ".join(x.split("/")[-1] for x in gone[:6]),
           " and more" if len(gone) > 6 else "", kept_shared))
    pages = [p for p in (act.get("pages") or [])]
    if page_no - 1 < len(pages):
        pages.pop(page_no - 1)
    act["pages"] = pages
    st["active"] = act
    st.setdefault("decks", {})[str(deck)] = act
    save_state(st)
    after_fp = fingerprints(deck)
    log("structure   gate 0 (package structure) PASS after delete_page; %d page(s) left" % len(after_fp))
    return {"deck": deck, "page_number": page_no, "pages": len(after_fp), "parts_removed": gone, "backup": backup}


def move_page(from_no, to_no, log=print):
    """Reorder the active deck: only the slide list moves, no part is
    touched (owner order 2026-10-05). PowerPoint must be closed."""
    import shutil as _sh
    from pptx import Presentation
    st, act = require_active_deck()
    deck = Path(act["path"]).resolve()
    _deck_closed_or_refuse(deck, "move_page")
    n = len(fingerprints(deck))
    from_no, to_no = int(from_no), int(to_no)
    _page_guard(deck, from_no, n, "move_page")
    if not 1 <= to_no <= n:
        raise LiveDeckRefused("the deck has %d page(s); page %d cannot move to position %d" % (n, from_no, to_no))
    if from_no == to_no:
        raise LiveDeckRefused("page %d is already at position %d" % (from_no, to_no))
    backup = backup_deck(deck, "move_page", log=log)
    before_parts = _package_parts(deck)
    from engine.package_merge import move_slide as _mv_slide
    _mv_slide(deck, from_no, to_no)
    try:
        check_structure(deck, "move_page")
    except LiveDeckRefused:
        _sh.copy(backup, deck)
        raise
    # python-pptx renumbers the SLIDE parts by position when it saves, so
    # slide1..slideN are expected to be re-dealt; everything else - media,
    # charts, embeddings, tags, layouts, the master - must be untouched, and
    # the number of slide parts must match (measured 2026-10-05).
    def _non_slides(parts):
        return {p for p in parts if not p.startswith("ppt/slides/")}, len([p for p in parts if p.startswith("ppt/slides/slide")])
    _b_rest, _b_n = _non_slides(before_parts)
    _a_rest, _a_n = _non_slides(_package_parts(deck))
    if _b_rest != _a_rest or _b_n != _a_n:
        _sh.copy(backup, deck)
        raise LiveDeckRefused("move_page changed the package's parts, which a reorder must never do (%d part(s) differ, "
                              "slide parts %d -> %d); rolled back"
                              % (len(_b_rest ^ _a_rest), _b_n, _a_n))
    pages = [p for p in (act.get("pages") or [])]
    while len(pages) < n:
        pages.append(None)
    rec = pages.pop(from_no - 1)
    pages.insert(to_no - 1, rec)
    act["pages"] = pages
    st["active"] = act
    st.setdefault("decks", {})[str(deck)] = act
    save_state(st)
    log("moved       page %d to position %d in %s; the package's %d part(s) are untouched"
        % (from_no, to_no, deck.name, len(before_parts)))
    log("structure   gate 0 (package structure) PASS after move_page")
    return {"deck": deck, "from": from_no, "to": to_no, "pages": n, "backup": backup}


def _package_parts(path):
    import zipfile
    with zipfile.ZipFile(str(path)) as z:
        return set(z.namelist())


def _move_slide(prs, from_index, to_index):
    sldIdLst = prs.slides._sldIdLst
    el = list(sldIdLst)[from_index]
    sldIdLst.remove(el)
    sldIdLst.insert(to_index, el)


def _next_slide_partname(prs):
    """One above the highest slide part number in the PACKAGE (not the slide
    count): a number left by a deleted or renumbered part is never reused, so
    the new part cannot collide with one that still exists - the 2026-09-14
    toc_demo failure was python-pptx's count-plus-one landing on a live part."""
    from pptx.opc.packuri import PackURI
    nums = [0]
    for part in prs.part.package.iter_parts():
        m = re.fullmatch(r"/ppt/slides/slide(\d+)\.xml", str(part.partname))
        if m:
            nums.append(int(m.group(1)))
    return PackURI("/ppt/slides/slide%d.xml" % (max(nums) + 1))


def _fresh_shape_id(slide):
    ids = [int(e.get("id")) for e in slide._element.iter() if e.tag.endswith("}cNvPr") and str(e.get("id", "")).isdigit()]
    return max(ids + [1]) + 1


def write_toc(deck_path, sections, position):
    """File-side. An existing table of contents is rewritten IN PLACE (no
    delete, no add); only when none exists is a slide added, with a part
    name above every existing slide part. Verified on re-read; gate 0 after
    the save. Returns the slide index."""
    from copy import deepcopy
    from pptx import Presentation
    prs = Presentation(str(deck_path))
    old = _toc_index(prs)
    if old is not None:
        slide = prs.slides[old]
        body = next(sh for sh in slide.shapes if sh.name == TOC_MARKER)
        tf = body.text_frame
        tf.text = sections[0]
        for sec in sections[1:]:
            tf.add_paragraph().text = sec
        for para in tf.paragraphs:
            para.level = 0
        title = next((sh for sh in slide.shapes if sh.name == "slot_title"), None)
        if title is not None and title.has_text_frame:
            title.text_frame.text = TOC_TITLE
        target = old
    else:
        layout = next((l for l in prs.slide_layouts if l.name == TOC_LAYOUT), None)
        if layout is None:
            raise LiveDeckRefused("the deck's master has no %r slide layout" % TOC_LAYOUT)
        slide = prs.slides.add_slide(layout)
        slide.part.partname = _next_slide_partname(prs)
        title = next((ph for ph in slide.placeholders if ph.placeholder_format.type == 1), None)
        body = next((ph for ph in slide.placeholders if ph.placeholder_format.type in (7, 2)), None)
        if title is None or body is None:
            raise LiveDeckRefused("the Agenda layout lacks a title or a body placeholder")
        title.name = "slot_title"
        title.text_frame.text = TOC_TITLE
        body.name = TOC_MARKER
        tf = body.text_frame
        tf.text = sections[0]
        for sec in sections[1:]:
            tf.add_paragraph().text = sec
        for para in tf.paragraphs:
            para.level = 0  # the layout's level-1 list style numbers the lines (arabicPeriod)
        for sh in layout.shapes:  # slide number: cloned from the layout's placeholder, with a fresh shape id
            ph = sh._element.find(".//" + P_NS + "ph")
            if ph is not None and ph.get("type") == "sldNum":
                clone = deepcopy(sh._element)
                cnv = clone.find(".//" + P_NS + "cNvPr")
                if cnv is not None:
                    cnv.set("id", str(_fresh_shape_id(slide)))
                slide.shapes._spTree.append(clone)
                break
        new_index = len(prs.slides) - 1
        target = max(0, min(position, new_index))
        if new_index != target:
            _move_slide(prs, new_index, target)
    prs.save(str(deck_path))
    check_structure(deck_path, "writing the table of contents")
    back = Presentation(str(deck_path))
    idx = _toc_index(back)
    if idx != target:
        raise LiveDeckRefused("table of contents not at position %d after save (found %s)" % (target + 1, idx))
    texts = [pg.text for pg in next(sh for sh in back.slides[idx].shapes if sh.name == TOC_MARKER).text_frame.paragraphs]
    if texts != list(sections):
        raise LiveDeckRefused("table of contents read back %r, expected %r" % (texts, list(sections)))
    return idx


def refresh_toc(log=print):
    """Insert or refresh the table of contents of the active deck: after the
    cover when the first page is one, else first. Deck saved and closed for
    the file edit, brand gate on the new slide, every other slide compared
    with the file as it was, deck reopened, page exported to PNG."""
    import shutil as _sh
    from pptx import Presentation
    st, act = require_active_deck()
    deck = Path(act["path"]).resolve()
    pages = list(act.get("pages") or [])
    sections = deck_sections(pages)
    if not sections:
        raise LiveDeckRefused("no page of the active deck carries a section (page_intent field `section`); "
                              "the table of contents has nothing to list")
    name, how = ensure_deck_open(deck)
    _flush_and_close(name)
    before = fingerprints(deck)
    old_idx = _toc_index(Presentation(str(deck)))
    first_is_cover = bool(pages) and (pages[0] or {}).get("kind") == "cover"
    if not first_is_cover and before:
        first_is_cover = (Presentation(str(deck)).slides[0].slide_layout.name or "").startswith("Cover")
    position = 1 if first_is_cover else 0
    from engine.deck_paths import backups_dir as _bdir2
    _bdir2(deck).mkdir(parents=True, exist_ok=True)
    backup = _bdir2(deck) / (deck.stem + ".before_toc.pptx")
    _sh.copy(deck, backup)
    try:
        idx = write_toc(deck, sections, position)
        from qa.qa_brand import check_brand
        probs, checked = check_brand(str(deck), str(REPO / "brand/dwdg/mapping.yaml"), "tc_agenda_object",
                                     scope={"slot_title", TOC_MARKER}, slide_index=idx)
        probs = [x for x in probs if "zero runs checked" not in x]
        if probs:
            raise LiveDeckRefused("table of contents rolled back, the brand gate refused it: " + "; ".join(probs))
    except LiveDeckRefused:
        _sh.copy(backup, deck); ensure_deck_open(deck); raise
    except Exception as exc:  # noqa: BLE001
        _sh.copy(backup, deck); ensure_deck_open(deck)
        raise LiveDeckRefused("table of contents failed and was rolled back: %s: %s" % (type(exc).__name__, exc))
    backup.unlink(missing_ok=True)
    after = fingerprints(deck)
    before_wo = [fp for i, fp in enumerate(before) if i != old_idx]
    after_wo = [fp for i, fp in enumerate(after) if i != idx]
    lines, damage = compare_existing(before_wo, after_wo)
    for ln in lines:
        log("integrity   " + ln)
    recs = [pg for pg in pages if (pg or {}).get("kind") != "toc"]
    recs.insert(idx, {"name": "toc", "final": "", "layout": "toc", "manifest": "", "section": None, "kind": "toc",
                      "appended_at": datetime.now().isoformat(timespec="seconds")})
    act["pages"] = recs
    st["active"] = act
    st.setdefault("decks", {})[str(deck)] = act
    save_state(st)
    log("toc         %s in %s: %d section(s) at slide %d (%s): %s"
        % ("refreshed" if old_idx is not None else "inserted", name, len(sections), idx + 1,
           "after the cover" if position == 1 else "first page", " / ".join(sections)))
    ensure_deck_open(deck)
    png = deck.parent / ("%s_toc.png" % deck.stem)
    export_slide_of_deck(deck, idx + 1, png, log)
    return {"deck": deck, "page_number": idx + 1, "sections": sections, "pages": len(after), "png": png,
            "integrity": lines, "damage": damage, "refreshed": old_idx is not None}

