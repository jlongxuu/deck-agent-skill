#!/usr/bin/env python3
"""Drive the PowerPoint half of the build: open a .ppttc, save what comes out.

    python3 engine/fill_chart.py build/out.ppttc -o build/filled.pptx

think-cell offers no command line on macOS, so the only way to run a .ppttc is
to open it the way a double-click does. Phase 0 recorded that as the one step a
person had to perform. F14 removed the second half of it: PowerPoint answers
AppleScript, so the save after think-cell finishes is a scripted call.

What this module does, in order:

    1. count the presentations already open
    2. `open` the .ppttc, which is what a double-click does
    3. poll until the count rises, then wait for the layout to settle
    4. save the new presentation to the target path
    5. close it without leaving a window behind

Addressing
----------
Every call goes through the bundle id:

    tell application id "com.microsoft.Powerpoint"

not through the application name. This machine carries the app as
`Microsoft PowerPoint 2`, a second copy left by an installer, so a tell block
naming `Microsoft PowerPoint` returns `Can't get application` and reads like a
disabled scripting interface when nothing is disabled. The bundle id does not
depend on what the bundle is called. Note the lower-case `p` in `Powerpoint`;
that is what the bundle declares.

Failures are separated because they lead to different actions
-------------------------------------------------------------
    FillError.NO_APP        PowerPoint is not installed, or not scriptable
    FillError.NO_PERMISSION the terminal may not control PowerPoint yet
    FillError.TIMEOUT       no new presentation appeared. think-cell may be
                            slower than the wait, or it wrote into a document
                            that was already open
    FillError.SAVE_REFUSED  the save call itself returned an error
    FillError.NO_FILE       the call reported success and nothing landed,
                            which is what a sandbox denial looks like

A sandbox denial is worth its own code. PowerPoint is sandboxed, so the first
save into a directory raises a Grant File Access dialog. Until somebody answers
it the save neither errors nor writes, and a caller that only checked the
return value would report success over an empty directory.
"""

import argparse
import fcntl
import os
import re
import subprocess
import sys
import time
from contextlib import contextmanager
from pathlib import Path

BUNDLE_ID = "com.microsoft.Powerpoint"

# How long think-cell may take to build a chart before we call it a failure,
# and how long to let the layout settle once the window exists. The second
# number matters: `open` returns as soon as the document is created, which is
# before think-cell has drawn into it.
DEFAULT_TIMEOUT = 120
DEFAULT_SETTLE = 3.0
POLL_INTERVAL = 1.0

# ONE fill at a time (owner order 2026-10-07). PowerPoint is a single desktop
# application: `fill` counts the open documents, opens a .ppttc and saves
# "the active presentation". Two fills at once therefore save each other's
# work - measured 2026-10-06, a probe fill came back holding the data of a
# page a parallel build was making, and that build's own page was refused by
# the label gate because its chart carried someone else's numbers. The lock
# is an advisory flock on a file, taken in the ENGINE: the Desktop agent and
# a terminal session are different processes and only the operating system
# can hold a lock across both.
FILL_LOCK_PATH = Path(__file__).resolve().parents[1] / "build" / "pp_io" / ".fill.lock"
FILL_LOCK_WAIT = 120.0
_FILL_LOCK_DEPTH = {}   # lock path -> how many times THIS process holds it


class FillError(Exception):
    """A failure with a reason code, so a caller can tell the cases apart."""

    NO_APP = "no-app"
    NO_PERMISSION = "no-permission"
    TIMEOUT = "timeout"
    SAVE_REFUSED = "save-refused"
    EXPORT_FAILED = "export-failed"
    NO_FILE = "no-file"
    BUSY = "busy"

    def __init__(self, code, message, hint=None):
        super().__init__(message)
        self.code = code
        self.hint = hint

    def report(self):
        lines = ["cannot fill the chart (%s): %s" % (self.code, self)]
        if self.hint:
            lines.extend("    " + line for line in self.hint.splitlines())
        return "\n".join(lines)


@contextmanager
def fill_lock(timeout=FILL_LOCK_WAIT, path=None, log=None):
    """Hold the one-fill-at-a-time lock, waiting up to `timeout` seconds.

    An advisory flock, so a process that dies releases it: the operating
    system drops the lock when the file handle goes, with nothing to clean
    up by hand. The holder writes its pid and the time it started into the
    file, so a wait can say WHO is holding it.
    """
    say = log or (lambda _message: None)
    lock_path = Path(path or FILL_LOCK_PATH)
    key = str(lock_path)
    # flock is held per OPEN FILE DESCRIPTION, so a second open() inside the
    # same process would block on a lock this process already holds. Nothing
    # nests today (a build fills, then exports, one after the other), and a
    # count keeps it that way if something ever does.
    if _FILL_LOCK_DEPTH.get(key):
        _FILL_LOCK_DEPTH[key] += 1
        try:
            yield lock_path
        finally:
            _FILL_LOCK_DEPTH[key] -= 1
        return
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    handle = open(lock_path, "a+", encoding="utf-8")  # noqa: SIM115 - held for the block
    deadline = time.time() + float(timeout)
    announced = False
    while True:
        try:
            fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
            break
        except OSError:
            if time.time() >= deadline:
                handle.seek(0)
                who = (handle.read() or "").strip() or "(the holder wrote nothing)"
                handle.close()
                raise FillError(
                    FillError.BUSY,
                    "another fill has held the PowerPoint lock for more than %ds: %s" % (int(timeout), who),
                    "Only one fill may drive PowerPoint at a time. Wait for the other one to finish,\n"
                    "or, if nothing is running, the holder died without releasing: check for a\n"
                    "PowerPoint window waiting on a dialog.")
            if not announced:
                handle.seek(0)
                who = (handle.read() or "").strip()
                say("another fill holds the PowerPoint lock%s; waiting" % ((" (%s)" % who) if who else ""))
                announced = True
            time.sleep(1.0)
    try:
        handle.seek(0)
        handle.truncate()
        handle.write("pid %d since %s\n" % (os.getpid(), time.strftime("%Y-%m-%d %H:%M:%S")))
        handle.flush()
        if announced:
            say("the PowerPoint lock is free, going ahead")
        _FILL_LOCK_DEPTH[key] = 1
        yield lock_path
    finally:
        _FILL_LOCK_DEPTH.pop(key, None)
        try:
            fcntl.flock(handle.fileno(), fcntl.LOCK_UN)
        finally:
            handle.close()


def _osascript(script, timeout=60):
    """Run one AppleScript. Returns (ok, output)."""
    try:
        done = subprocess.run(
            ["osascript", "-e", script],
            capture_output=True, text=True, timeout=timeout,
        )
    except FileNotFoundError as exc:
        raise FillError(FillError.NO_APP, "osascript is not available") from exc
    except subprocess.TimeoutExpired as exc:
        raise FillError(
            FillError.TIMEOUT,
            "AppleScript did not return within %ss" % timeout,
            "A Grant File Access dialog may be waiting behind another window.",
        ) from exc
    out = (done.stdout or done.stderr or "").strip()
    return done.returncode == 0, out


def _tell(body, timeout=60):
    return _osascript(
        'tell application id "%s"\n%s\nend tell' % (BUNDLE_ID, body), timeout=timeout
    )


def _classify(output):
    """Turn an AppleScript error string into a reason code and a hint."""
    low = output.lower()
    if "not allowed" in low or "not authorized" in low or "-1743" in low:
        return FillError.NO_PERMISSION, (
            "Allow your terminal to control PowerPoint:\n"
            "System Settings > Privacy and Security > Automation"
        )
    if "can't get application" in low or "-1728" in low or "-600" in low:
        return FillError.NO_APP, (
            "PowerPoint did not answer on bundle id %s.\n"
            "Check it is installed and can be launched by hand." % BUNDLE_ID
        )
    return None, None


def presentation_count():
    """How many presentations PowerPoint currently holds.

    Retries briefly on -600: back-to-back fills race PowerPoint's own
    relaunch after the previous fill quit it (observed 2026-08-30).
    """
    for attempt in range(3):
        ok, out = _tell("    count of presentations")
        if ok:
            break
        if "-600" in out and attempt < 2:
            time.sleep(3)
            continue
        break
    if not ok:
        code, hint = _classify(out)
        raise FillError(code or FillError.NO_APP, out, hint)
    try:
        return int(out)
    except ValueError:
        raise FillError(FillError.NO_APP, "unexpected reply from PowerPoint: %r" % out)


def presentation_names():
    """Names of every open presentation, for by-product cleanup (BY1).

    One direct query, newline-joined. The obvious AppleScript loop
    (`repeat with p in presentations`) blocks for the full osascript
    timeout against a live PowerPoint - measured 2026-08-28 - while
    `name of every presentation` answers instantly.
    """
    ok, out = _tell(
        "    try\n"
        "        set AppleScript's text item delimiters to linefeed\n"
        "        return (name of every presentation) as string\n"
        "    on error\n"
        "        return \"\"\n"
        "    end try",
        timeout=15,
    )
    if not ok:
        return []
    return [n for n in (out or "").splitlines()
            if n.strip() and n.strip() != "missing value"]


def _front_modal_name():
    """Name of a sheet/dialog in front of PowerPoint, or None.

    Uses System Events; returns None when accessibility is not granted or
    nothing modal is up. Detection only - never clicks anything.
    """
    # A modal window with an EMPTY name is still a dialog (the repair prompt
    # for a broken file has no title; missed 2026-09-14, every open then
    # timed out with nothing reported): it is named by its first text.
    # Subrole is useless for PowerPoint: measured 2026-08-28, an ordinary
    # document window reports AXDialog while the start screen reports
    # AXStandardWindow. AXModal=true plus a known-dialog name allowlist is
    # what actually separates a blocking dialog from working windows.
    script = (
        'tell application "System Events"\n'
        'try\n'
        'tell (first process whose bundle identifier is "com.microsoft.Powerpoint")\n'
        'set outv to ""\n'
        'repeat with w in windows\n'
        'set isModal to false\n'
        'try\n'
        'set isModal to (value of attribute "AXModal" of w) as boolean\n'
        'end try\n'
        'if isModal or (name of w) is "Grant File Access" then\n'
        'set outv to name of w\n'
        'if outv is "" or outv is missing value then\n'
        'set outv to "(unnamed dialog)"\n'
        'try\n'
        'set outv to "(unnamed dialog) " & (value of first static text of w)\n'
        'end try\n'
        'end if\n'
        'end if\n'
        'end repeat\n'
        'return outv\n'
        'end tell\n'
        'on error\n'
        'return ""\n'
        'end try\n'
        'end tell'
    )
    proc = subprocess.run(["osascript", "-e", script], capture_output=True, text=True)
    name = (proc.stdout or "").strip()
    return name or None


def fill(ppttc, target, timeout=DEFAULT_TIMEOUT, settle=DEFAULT_SETTLE, log=None, lock_wait=FILL_LOCK_WAIT):
    """Open a .ppttc, save the deck think-cell produces, close it.

    One at a time: the whole PowerPoint half runs under fill_lock, so a
    second caller waits instead of saving the first one's document (owner
    order 2026-10-07). The .ppttc is validated before the lock is asked
    for, so a malformed file fails at once instead of queueing.

    Returns the Path that was written.
    """
    say = log or (lambda _message: None)
    ppttc = Path(ppttc).resolve()
    if not ppttc.exists():
        raise FillError(FillError.NO_FILE, "no such file: %s" % ppttc)

    # the think-cell contract, checked before the hand-over (owner ruling
    # 2026-09-15): a cell think-cell would refuse with a dialog is refused
    # here in plain words instead
    try:
        import json as _json
        from engine.render import validate_ppttc
        _problems = validate_ppttc(_json.loads(ppttc.read_text(encoding="utf-8")))
    except ValueError as exc:
        raise FillError(FillError.NO_FILE, "%s is not JSON: %s" % (ppttc.name, exc))
    if _problems:
        raise FillError(FillError.NO_FILE, "%s breaks the think-cell .ppttc contract, not handed over:\n  %s"
                        % (ppttc.name, "\n  ".join(_problems[:8])),
                        "Every data cell is null or an object with exactly one of string / number / percentage / date.")

    target = Path(target).resolve()
    target.parent.mkdir(parents=True, exist_ok=True)
    # Remove any earlier output first. Without this a save that silently fails
    # leaves last run's file in place and the check below passes on a stale
    # deck, which is the same trap the demo scripts avoid by comparing mtimes.
    if target.exists():
        target.unlink()

    with fill_lock(lock_wait, log=say):
        return _fill_locked(ppttc, target, timeout, settle, say)


def _fill_locked(ppttc, target, timeout, settle, say):
    """The PowerPoint half of `fill`, with the lock already held."""
    before = presentation_count()
    say("PowerPoint has %d presentation(s) open" % before)

    before_names = set(presentation_names())

    def _close_by_products():
        # BY1: leave no window behind - on success or failure. A cold
        # PowerPoint start opens a blank document beside the one think-cell
        # builds, and an error path used to strand the built one too. Skip
        # entirely if a modal is up: close calls hang against a dialog, and
        # the dialog is the thing the operator needs to see.
        if _front_modal_name():
            say("warning: a dialog is open in PowerPoint; leaving windows for the operator")
            return
        for name in presentation_names():
            if name in before_names:
                continue
            ok2, out2 = _tell(
                '    try\n'
                '        close presentation "%s" saving no\n'
                '        return "closed"\n'
                '    on error errMsg number errNum\n'
                '        return "error " & errNum & ": " & errMsg\n'
                '    end try' % name.replace('"', '\\"')
            )
            if ok2 and out2 == "closed":
                say("closed by-product presentation %r" % name)
            else:
                say("warning: leftover presentation %r not closed: %s" % (name, out2))
        # A windowless presentation handle survives every scripted close
        # (measured 2026-08-28: saved=true, no window, does not accumulate -
        # likely the think-cell add-in's reference to the last document).
        # The only true zero is quitting PowerPoint, so when no user document
        # was open at the start (before == 0), quit it; an empty PowerPoint
        # loses nothing. With user documents open, leave the app running and
        # say what remains.
        if before == 0:
            ok3, _ = _tell("    quit saving no", timeout=30)
            say("quit PowerPoint (no user documents were open)" if ok3
                else "warning: could not quit PowerPoint")
        else:
            leftover = [n for n in presentation_names() if n not in before_names]
            if leftover:
                say("note: windowless presentation handle remains (%s); it holds "
                    "no window and no unsaved data, and goes away when "
                    "PowerPoint quits" % ", ".join(leftover))

    say("opening %s" % ppttc.name)
    opened = subprocess.run(["open", str(ppttc)], capture_output=True, text=True)
    try:
        if opened.returncode != 0:
            raise FillError(
                FillError.NO_APP,
                "`open` refused the file: %s" % (opened.stderr or "").strip(),
                "Check that .ppttc is associated with think-cell.",
            )

        deadline = time.time() + timeout
        while time.time() < deadline:
            time.sleep(POLL_INTERVAL)
            if presentation_count() > before:
                break
        else:
            # BT4: a modal in front of PowerPoint (Grant File Access, most
            # often - docs/INSTALL.md A1) produces exactly this timeout while the
            # real problem is an unanswered dialog. Look before blaming time.
            modal = _front_modal_name()
            if modal:
                raise FillError(
                    FillError.TIMEOUT,
                    "PowerPoint is showing a dialog: %r - waiting for "
                    "authorisation, not slow" % modal,
                    "Answer the dialog in PowerPoint (for Grant File Access,\n"
                    "click Select and grant the template path), then rerun.\n"
                    "See docs/INSTALL.md appendix A2 for the quarantine cause.",
                )
            raise FillError(
                FillError.TIMEOUT,
                "no new presentation after %ss" % timeout,
                "think-cell may need longer, so try a larger --timeout.\n"
                "It can also mean think-cell wrote into a document that was\n"
                "already open, which is finding F9. Check the template.\n"
                "Also check PowerPoint for a Grant File Access dialog that\n"
                "opened behind another window (docs/INSTALL.md A1).",
            )

        # The window exists before the chart is drawn. Give the layout a moment.
        say("presentation appeared, letting the layout settle")
        time.sleep(settle)

        say("saving to %s" % target)
        ok, out = _tell(
            # errMsg and errNum, not message and number: those are AppleScript
            # parameter names and using them here is a syntax error, not a
            # shadowed variable.
            '    try\n'
            '        save active presentation in POSIX file "%s"\n'
            '        return "saved"\n'
            '    on error errMsg number errNum\n'
            '        return "error " & errNum & ": " & errMsg\n'
            '    end try' % target
        )
        if not ok or out.startswith("error "):
            code, hint = _classify(out)
            raise FillError(code or FillError.SAVE_REFUSED, out, hint)

        if not target.exists():
            raise FillError(
                FillError.NO_FILE,
                "the save reported success and no file arrived at %s" % target,
                "PowerPoint is sandboxed. The first save into a directory raises a\n"
                "Grant File Access dialog that has to be answered with Select.\n"
                "Look for it behind other windows, allow the directory, and rerun.",
            )

        say("saved %d bytes" % target.stat().st_size)

        # Close without saving again. The document is already on disk under the
        # name we chose, and leaving windows open across a deck build would stack
        # one per page.
        close_ok, close_out = _tell("    close active presentation saving no")
        if not close_ok:
            say("warning: could not close the presentation: %s" % close_out)

        return target
    finally:
        _close_by_products()



PREVIEW_WIDTH_PX = 1600  # 12192000 EMU wide -> 1600 x 900, the size every downstream reader expects


def preview_pdf_path(stem):
    """Where PowerPoint may write a preview PDF without asking. The
    sandboxed PowerPoint raises a Grant File Access sheet for every
    directory it has not been granted, one directory at a time (measured
    2026-09-16: /private/tmp, build/pp_io/_previews and a page directory
    under build/standalone all asked; the Desktop never did, for a pptx
    save-as and for a PDF). So the PDF is a hidden temporary file on the
    Desktop, removed as soon as it is rendered; DWDG_PREVIEW_DIR names
    another directory the person has granted."""
    import os
    base = Path(os.environ.get("DWDG_PREVIEW_DIR") or (Path.home() / "Desktop"))
    return base / (".dwdg_preview_%s_%d.pdf" % (re.sub(r"[^A-Za-z0-9_\-]+", "-", str(stem))[:60], os.getpid()))


def export_pdf(presentation_name, pdf_path, timeout=90):
    """`save <open presentation> in <pdf> as save as PDF` and wait for the
    file. Measured 2026-09-16: PowerPoint's save-as PNG / JPG report success
    and write nothing (twice, in build and on the Desktop), save-as PDF
    writes the file (39 KB for one page, 3 s) and does not retarget the
    open document. Nothing touches the clipboard. pdf_path must sit in the
    open document's own directory (or on the Desktop): the sandboxed
    PowerPoint raises a Grant File Access sheet for any other directory
    (measured 2026-09-16 on /private/tmp and on build/pp_io/_previews)."""
    pdf_path = Path(pdf_path)
    pdf_path.parent.mkdir(parents=True, exist_ok=True)
    pdf_path.unlink(missing_ok=True)
    script = 'tell application id "%s"\nset p to presentation "%s"\nsave p in POSIX file "%s" as save as PDF\nreturn "done"\nend tell' % (BUNDLE_ID, presentation_name, pdf_path)
    # the save is watched, not awaited: a directory PowerPoint may not write
    # to raises a Grant File Access sheet and the AppleScript would hang on
    # it (measured 2026-09-16 on a directory under /private/tmp); the sheet is
    # reported and left to the person, never clicked
    proc = subprocess.Popen(["osascript", "-e", script], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    deadline = time.time() + timeout
    modal = None
    while proc.poll() is None and time.time() < deadline:
        time.sleep(0.5)
        if int((time.time() * 2)) % 4 == 0:
            modal = _front_modal_name()
            if modal:
                break
    if modal:
        # the AppleScript is left running: it returns when the person answers
        # the sheet (killing it mid-save preceded a PowerPoint crash on
        # 2026-09-16); detection only, nothing is clicked
        raise FillError(FillError.EXPORT_FAILED,
                        "PowerPoint shows a dialog while saving the PDF to %s: %r" % (pdf_path.parent, modal),
                        "PowerPoint may not write to that directory. Answer the dialog (Select grants the directory once; Cancel leaves it); "
                        "previews go to the Desktop by default, DWDG_PREVIEW_DIR names another granted directory.")
    if proc.poll() is None:
        raise FillError(FillError.TIMEOUT, "PowerPoint did not finish the PDF export of %s within %d s" % (presentation_name, timeout),
                        "A dialog may be waiting behind another window.")
    out = (proc.stdout.read() or proc.stderr.read() or "").strip()
    ok = proc.returncode == 0
    wait_until = time.time() + 30
    while time.time() < wait_until and not (pdf_path.exists() and pdf_path.stat().st_size > 0):
        time.sleep(0.5)
    if not ok or not pdf_path.exists() or pdf_path.stat().st_size == 0:
        raise FillError(FillError.EXPORT_FAILED, "no PDF written for %s: %s" % (presentation_name, out or "(no output)"),
                        "PowerPoint did not export the presentation to PDF; check it is running and not showing a dialog.")
    return pdf_path


def pdf_page_png(pdf_path, page_no, png_path, width_px=PREVIEW_WIDTH_PX):
    """One PDF page to PNG at width_px (PyMuPDF). Returns the PNG path."""
    import fitz
    doc = fitz.open(str(pdf_path))
    try:
        if not 1 <= page_no <= len(doc):
            raise FillError(FillError.EXPORT_FAILED, "PDF has %d page(s), no page %d" % (len(doc), page_no), "")
        page = doc[page_no - 1]
        z = float(width_px) / page.rect.width
        pix = page.get_pixmap(matrix=fitz.Matrix(z, z), alpha=False)
        Path(png_path).parent.mkdir(parents=True, exist_ok=True)
        pix.save(str(png_path))
    finally:
        doc.close()
    return Path(png_path)


def export_slide_png(pptx, png, timeout=90, log=None, lock_wait=FILL_LOCK_WAIT):
    """PowerPoint draws the finished page - think-cell columns included -
    as a PDF (`save ... as save as PDF` on the tool's own copy of the
    document), PyMuPDF renders page 1 to PNG. Owner ruling 2026-09-10
    (preview must show the chart bodies; Quick Look does not draw them);
    owner order 2026-09-16: no clipboard (the earlier route, `copy object
    slide 1` and the clipboard's PNG, collided with the consultant's own
    copy and paste).

    Discipline: the source pptx is verified unchanged (sha256) afterwards;
    the presentation is closed by object reference, never by index; the
    PDF stays beside the PNG.

    It takes the same one-at-a-time lock as `fill` (owner order 2026-10-07):
    this opens a document in PowerPoint and saves it as a PDF, so a fill
    running at the same moment would be looking at an application holding
    somebody else's document. The lock covers the PowerPoint half only; the
    PDF is rendered to PNG locally, with the lock already released.
    """
    import hashlib
    say = log or (lambda _m: None)
    pptx = Path(pptx).resolve()
    png = Path(png).resolve()
    png.parent.mkdir(parents=True, exist_ok=True)
    if png.exists():
        png.unlink()
    before = hashlib.sha256(pptx.read_bytes()).hexdigest()
    pdf = preview_pdf_path(pptx.stem)
    from engine.pp_session import temp_document
    say("exporting %s through PowerPoint (PDF route, no clipboard)" % pptx.name)
    try:
        with fill_lock(lock_wait, log=say):
            with temp_document(pptx, "export_slide_png", timeout=timeout) as name:
                time.sleep(2)
                export_pdf(name, pdf, timeout=timeout)
        after = hashlib.sha256(pptx.read_bytes()).hexdigest()
        if after != before:
            raise FillError(FillError.EXPORT_FAILED,
                            "PowerPoint CHANGED the source file during export "
                            "(sha256 %s -> %s)" % (before[:12], after[:12]),
                            "The final was altered by the preview step; rebuild it.")
        pdf_page_png(pdf, 1, png)
    except RuntimeError as exc:
        raise FillError(FillError.EXPORT_FAILED, str(exc), "PowerPoint did not open the page for the preview export.")
    finally:
        pdf.unlink(missing_ok=True)
    if not png.exists() or png.stat().st_size == 0:
        raise FillError(FillError.EXPORT_FAILED, "no PNG rendered", "The PDF export landed but the render produced nothing.")
    say("preview written: %s (%d bytes, rendered from PowerPoint's PDF export); source pptx unchanged (sha verified)"
        % (png, png.stat().st_size))
    return png


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("ppttc")
    parser.add_argument("-o", "--out", required=True, help="where to save the filled deck")
    parser.add_argument("--timeout", type=int, default=DEFAULT_TIMEOUT)
    parser.add_argument("--settle", type=float, default=DEFAULT_SETTLE)
    args = parser.parse_args()

    try:
        written = fill(args.ppttc, args.out, timeout=args.timeout, settle=args.settle,
                       log=lambda m: print("  %s" % m))
    except FillError as exc:
        print(exc.report(), file=sys.stderr)
        return 1
    print("filled      %s" % written)
    return 0


if __name__ == "__main__":
    sys.exit(main())
