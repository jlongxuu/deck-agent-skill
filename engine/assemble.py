#!/usr/bin/env python3
"""Assemble finished single pages into one deck (E2, ruled 2026-08-31).

The primitive is `copy object slide 1 of presentation X` + `paste object
view of document window 1` - the scripted equivalent of the UI copy-paste
revision_01 s14 proved keeps think-cell objects alive; s25 proved it end
to end (chart-data-applied post-merge, agenda recalculating live).

Disciplines this module owns:

  pp_io    Everything PowerPoint opens or saves lives FLAT in build/pp_io/
           (SETUP s5.1): macOS grants sandbox access per directory path,
           so one directory means one Grant File Access click ever. Deck
           and page ride in the FILENAME; finished artefacts are moved out
           by Python, which the sandbox does not gate.
  s22      Assembly is whole-slide only. Nothing here addresses a chart
           frame, and the caller must run qa_pptx --ppttc per chart page
           afterwards because the s22 failure mode is silent.
  s24-era  AppleScript lessons: detect by name diff, close by the
           post-save name, never bare quit, verify every manipulation by
           reading the slide count back, check for a modal dialog before
           declaring any failure.

    python3 engine/assemble.py page1.final.pptx page2.final.pptx ... \
        -o build/decks/bcm_rfp/deck.final.pptx
"""

import argparse
import shutil
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from engine.fill_chart import _front_modal_name, _tell, presentation_names

REPO = Path(__file__).resolve().parents[1]
PP_IO = REPO / "build" / "pp_io"


class AssembleError(Exception):
    pass


def _die(msg):
    raise AssembleError("%s (modal=%r)" % (msg, _front_modal_name()))


def _dequarantine(path):
    subprocess.run(["xattr", "-d", "com.apple.quarantine", str(path)],
                   capture_output=True)


def _wait_open(name, timeout=60):
    deadline = time.time() + timeout
    while time.time() < deadline:
        if name in presentation_names():
            return
        time.sleep(2)
    _die("%s never opened" % name)


def _slides_of(name):
    ok, out = _tell('    count of slides of presentation "%s"' % name)
    return int(out) if ok and out.strip().isdigit() else -1


def assemble(sources, out_path, settle=4):
    """Merge the single-slide decks at `sources`, in order, into out_path.

    Every file PowerPoint touches is staged flat into build/pp_io/ first
    with an assembly prefix; the result is MOVED to out_path afterwards.
    """
    sources = [Path(s) for s in sources]
    out_path = Path(out_path)
    for s in sources:
        if not s.exists():
            raise AssembleError("source missing: %s" % s)
    if presentation_names():
        raise AssembleError(
            "PowerPoint is not clean (%r). Close everything (or quit) and "
            "rerun." % presentation_names())

    PP_IO.mkdir(parents=True, exist_ok=True)
    staged = []
    for i, s in enumerate(sources, 1):
        dst = PP_IO / ("asm__p%02d__%s" % (i, s.name))
        shutil.copy(s, dst)
        _dequarantine(dst)
        staged.append(dst)

    target = staged[0]
    subprocess.run(["open", str(target)], check=True)
    _wait_open(target.name)
    time.sleep(2)
    if _slides_of(target.name) != 1:
        _die("target %s is not a single-slide page" % target.name)
    print("assembling on %s" % target.name)

    for i, src in enumerate(staged[1:], start=2):
        subprocess.run(["open", str(src)], check=True)
        _wait_open(src.name)
        time.sleep(2)
        ok, out = _tell('    copy object slide 1 of presentation "%s"' % src.name)
        if not ok:
            _die("copy object failed on %s: %s" % (src.name, out))
        _tell('    close presentation "%s" saving no' % src.name)
        time.sleep(1)
        if src.name in presentation_names():
            _die("source %s did not close" % src.name)
        before = _slides_of(target.name)
        # Owner order 2026-10-05, two lines unfrozen: the paste used to go to
        # `view of document window 1`, an index that is whatever PowerPoint
        # has there - five pages of wp_part2 landed in a colleague's file on
        # a shared drive that way. A paste follows the ACTIVE window even
        # when the view names the presentation (measured 2026-10-05), so the
        # target is raised by full path first and every open file is counted
        # before and after.
        from engine.live_deck import focus_deck, landing_report, presentations_open
        _ok_focus, _active = focus_deck(target)
        if not _ok_focus:
            _die("the target %s would not come to the front (PowerPoint's active window is %s); nothing was pasted"
                 % (target.name, Path(_active).name if _active else "unknown"))
        _open_before = presentations_open()
        ok, out = _tell('    paste object view of document window 1 of presentation "%s"' % target.name)
        time.sleep(settle)
        _lines, _problems = landing_report(_open_before, presentations_open(), target, 1)
        if _problems:
            _die("the paste did not land where it was aimed. %s Nothing was deleted from any other file."
                 % " ".join(_problems))
        print("  landing %s" % _lines[0])
        after = _slides_of(target.name)
        if after != before + 1:
            _die("paste did not land for %s: slides %d -> %d (%s)"
                 % (src.name, before, after, out))
        print("  pasted %-40s %d -> %d" % (src.name, before, after))

    merged = PP_IO / ("asm__merged__" + out_path.name)
    merged.unlink(missing_ok=True)
    ok, out = _tell('    save presentation "%s" in POSIX file "%s"'
                    % (target.name, merged))
    time.sleep(2)
    if not merged.exists():
        _die("save produced no file: %s" % out)
    # the quit is gone (owner order 2026-10-05): this module shares PowerPoint
    # with the consultant's own open files, and quitting takes them down too.
    # The two documents this run opened are closed by name and waited for,
    # which the quit used to cover up.
    # PowerPoint keeps a closed document in its list for up to two minutes
    # (measured 2026-09-13/14), so the close is polled on that budget. The
    # quit used to hide this.
    for _name in (merged.name, target.name):
        _tell('    close presentation "%s" saving no' % _name)
        _deadline = time.time() + 180
        while time.time() < _deadline and _name in presentation_names():
            time.sleep(2)
        if _name in presentation_names():
            print("  note  %s still listed by PowerPoint after 180 s; it is left alone, nothing else was touched" % _name)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    shutil.move(str(merged), out_path)
    for f in staged:
        f.unlink(missing_ok=True)
    print("assembled %d pages -> %s (%d bytes)"
          % (len(sources), out_path, out_path.stat().st_size))
    return out_path


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("sources", nargs="+", help="single-page .pptx files, in deck order")
    ap.add_argument("-o", "--out", required=True)
    ap.add_argument("--settle", type=float, default=4)
    args = ap.parse_args()
    try:
        assemble(args.sources, args.out, settle=args.settle)
    except AssembleError as exc:
        print("STOP:", exc)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
