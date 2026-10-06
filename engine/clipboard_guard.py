"""The clipboard around a PowerPoint copy object / paste object (owner order
2026-09-16). PowerPoint's AppleScript dictionary (PowerPoint.sdef, read
2026-09-16) offers no insert-from-file and no duplicate across presentations:
a slide moves between files ONLY through the clipboard. While the tool copies
and pastes, whatever the consultant copies collides with the slide, in both
directions (their text lands on the deck, or their paste yields a slide). So
the tool saves the clipboard before, tells the consultant, and restores it
after.

What is saved and restored: plain text (pbpaste / pbcopy), a PNG picture
(written to a file, read back), a file reference (a Finder copy, as its
POSIX path). Not restored: styled text keeps only its characters; several
files copied together keep only the first; application-private flavours (a
copied PowerPoint shape, an Excel range) are lost - the restore note says
so. Detection and restore only: nothing here clicks or reads any dialog.
"""
import subprocess
import tempfile
import time
from pathlib import Path


def _osa(script, timeout=20):
    try:
        r = subprocess.run(["osascript", "-e", script], capture_output=True, text=True, timeout=timeout)
    except (subprocess.TimeoutExpired, FileNotFoundError):
        return False, ""
    return r.returncode == 0, (r.stdout or "").strip()


class ClipboardGuard:
    def __init__(self):
        self.text = None
        self.png = None
        self.furl = None
        self.flavours = ""
        self.t0 = None
        self.t1 = None

    def save(self):
        """Read the clipboard's text, picture and file reference."""
        try:
            self.text = subprocess.run(["pbpaste"], capture_output=True, text=True, timeout=10).stdout
        except (subprocess.TimeoutExpired, FileNotFoundError):
            self.text = None
        ok, info = _osa("return clipboard info")
        self.flavours = info if ok else ""
        # a file reference only when the clipboard really carries one
        # (coercing text to «class furl» succeeds on any text with a colon)
        self.furl = None
        if "furl" in self.flavours:
            ok, path = _osa("return POSIX path of (the clipboard as «class furl»)")
            self.furl = path if ok and path else None
        if "PNGf" in self.flavours or "TIFF" in self.flavours or "picture" in self.flavours.lower():
            f = Path(tempfile.mkdtemp()) / "clipboard.png"
            ok, _ = _osa('set d to (the clipboard as «class PNGf»)\nset fh to open for access (POSIX file "%s") with write permission\n'
                         'set eof fh to 0\nwrite d to fh\nclose access fh\nreturn "ok"' % f)
            self.png = f if ok and f.exists() and f.stat().st_size > 0 else None
        self.t0 = time.time()
        return self

    def notify(self, seconds=10):
        """A notification banner for the consultant; the return text repeats it."""
        _osa('display notification "The deck tool is using the clipboard for about %d seconds. Do not copy or paste until it is done." '
             'with title "dwdg-deck"' % seconds, timeout=10)

    def restore(self):
        """Put the saved content back. Returns the note for the return text."""
        self.t1 = time.time()
        used = "%d s" % round((self.t1 - (self.t0 or self.t1)))
        if self.furl:
            ok, _ = _osa('set the clipboard to (POSIX file "%s")\nreturn "ok"' % self.furl)
            return "clipboard   in use %s; the file reference on it (%s) was %s" % (used, Path(self.furl).name, "restored" if ok else "NOT restored")
        if self.text:
            try:
                subprocess.run(["pbcopy"], input=self.text, text=True, timeout=10)
                back = subprocess.run(["pbpaste"], capture_output=True, text=True, timeout=10).stdout == self.text
            except (subprocess.TimeoutExpired, FileNotFoundError):
                back = False
            styled = " (plain characters only; styling was not kept)" if "styled" in self.flavours else ""
            return "clipboard   in use %s; the text on it (%d characters) was %s%s" % (used, len(self.text), "restored" if back else "NOT restored", styled)
        if self.png:
            ok, _ = _osa('set the clipboard to (read (POSIX file "%s") as «class PNGf»)\nreturn "ok"' % self.png)
            return "clipboard   in use %s; the picture on it was %s" % (used, "restored" if ok else "NOT restored")
        if self.flavours:
            return "clipboard   in use %s; its previous content (%s) could not be saved and is gone" % (used, self.flavours[:80])
        return "clipboard   in use %s; it was empty before" % used
