#!/usr/bin/env python3
"""Rebuild skill/dwdg-slides from the brand master and pack it for upload.

WHY PYTHON AND NOT A SHELL SCRIPT
    Four of the seven steps have to read a file and decide: count the
    characters of the description, tell the master's own three en dashes
    from a new one, diff an unpacked zip against the tree, and fall back to
    a generated sample deck when the usual one is absent. The rest of this
    toolchain is Python, python-pptx is already the dependency, and one
    language means one thing to install after the handover.

WHEN TO RUN IT
    After the brand master changes (brand/dwdg/master_all_layouts.pptx):
        the template, the twelve example PNGs and every geometry number in
        reference/ come from that file.
    After any skill text changes (SKILL.md, reference/*.md, scripts/*.py):
        the zip on the Desktop is what gets uploaded, and it is stale the
        moment the tree moves.
    Before every upload, either way.

WHAT IT NEEDS
    python3 with python-pptx and lxml          every step
    PyMuPDF (fitz)                             step 3, rendering the PNGs
    Microsoft PowerPoint, macOS                step 3, drawing the pages
    No network at any point.

    Step 3 is the only step that needs PowerPoint. Pass --skip-png when the
    template has not changed: the twelve PNGs in reference/layouts are
    pictures of the template's own pages and nothing else moves them.

WHAT IT DOES, IN ORDER
    1 build the sanitised template from the master      (master read only)
    2 prove the template carries no client material     stops the run if not
    3 re-export the twelve example pages to PNG         needs PowerPoint
    4 run every check_deck regression there is
    5 scan the whole skill for CJK and for dashes
    6 check the SKILL.md description against the 200 character limit
    7 pack ~/Desktop/dwdg-slides.zip and diff it against the tree

    Any step that fails stops the run and says why. Nothing is uploaded and
    nothing is committed by this script.

    A rebuild always leaves template.pptx looking modified in git even when
    nothing in it changed: step 1 writes a fresh zip container and the entry
    metadata moves. Measured 2026-10-26, all 92 parts were byte identical.
    Commit it or check it out again, either is right.

AFTER IT PASSES
    Upload ~/Desktop/dwdg-slides.zip: claude.ai, Settings, Skills. One
    account keeps one dwdg-slides, so delete the old one first.

    Then verify in a NEW conversation. Three questions, all in one message:

        Use the dwdg-slides skill. (1) A sentence ends "peaked in the
        second half of 2022" and needs note 1. Where does the raised 1 go?
        (2) A column chart shows 3.3 million units. How does that figure
        get onto the label? (3) A line runs over twelve years. Which
        points carry a data label?

    The current skill answers (1) that the marker never sits straight after
    a digit, where it reads as an exponent: it moves to the next CONTENT
    word within four tokens, never past a sentence end, and is never
    dropped; (2) that the label is a NATIVE data label with the figure
    written in as text, never a number format, because a rendered figure
    goes through the region of whoever opens the file and the client's PDF
    comes off a consultant's Mac set to France; and (3) the first point,
    the last point, and any point the page names in words, because a line
    is read for its shape and twelve labels hide it.

    An older upload leaves the 1 on the 2022, says the label carries a
    number format and follows the data, or labels every point of a line.

    python3 scripts/dev/rebuild_skill.py [--skip-png] [--deck PATH]
"""
import argparse
import filecmp
import os
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
DEV = REPO / "scripts/dev"
SKILL = REPO / "skill/dwdg-slides"
MASTER = REPO / "brand/dwdg/master_all_layouts.pptx"
MASTER_SHA = "03ece0d0a3542b908c663d03c4827508642ea42aa004cf42fe3f3d02baf9f498"
ZIP = Path.home() / "Desktop/dwdg-slides.zip"
DEFAULT_DECK = Path.home() / "Desktop/plantest.pptx"

DESCRIPTION_LIMIT = 200
POWERPOINT_BUNDLE = "com.microsoft.Powerpoint"

# master page order of template.pptx, for naming the exported PNGs
LAYOUT_ORDER = [
    "stacked_column_with_insights", "cover_title", "headed_columns",
    "single_text_block", "main_with_sidebar", "column_simple_with_insights",
    "data_table", "profile_row_stack", "waterfall_with_insights",
    "combo_column_line_with_insights", "chart_with_table", "chart_over_cards",
]

# The brand master's own XML carries three en dashes, and the sanitised
# template inherits them: the editor prompt "Contents/Agenda - click to
# edit" on the two Agenda layouts, and the Office table style name "Medium
# Style 2 - Accent 1". None of the three is page copy, none can reach a
# built page, and removing them would mean editing the brand pack, which is
# frozen. Ruled a known exception on 2026-10-22.
KNOWN_DASH_EXCEPTIONS = 3

CJK_RANGES = ((0x3400, 0x4DBF), (0x4E00, 0x9FFF), (0xF900, 0xFAFF),
              (0x3000, 0x303F), (0xFF00, 0xFFEF), (0x20000, 0x2A6DF))


class StepFailed(Exception):
    pass


def run(cmd, why):
    """A child process whose output is shown; a non-zero exit stops the run."""
    print("    $ %s" % " ".join(str(c) for c in cmd))
    out = subprocess.run([str(c) for c in cmd], cwd=str(REPO),
                         capture_output=True, text=True)
    body = (out.stdout or "") + (out.stderr or "")
    for line in body.rstrip().splitlines():
        print("      %s" % line)
    if out.returncode != 0:
        raise StepFailed("%s (exit %d)" % (why, out.returncode))
    return body


def sha256(path):
    import hashlib
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


# ------------------------------------------------------------------ the steps
def step_1_template():
    have = sha256(MASTER)
    print("    master sha256 %s" % have)
    if have != MASTER_SHA:
        raise StepFailed("the brand master is not the file this skill was built "
                         "from (expected %s). If the master changed on purpose, "
                         "update MASTER_SHA here and in "
                         "scripts/dev/build_skill_template.py, then run again."
                         % MASTER_SHA)
    run([sys.executable, DEV / "build_skill_template.py"],
        "the template could not be built")


def step_2_sanitation():
    run([sys.executable, DEV / "scan_skill_template.py"],
        "the template still carries something it must not")


def step_3_pngs(skip):
    if skip:
        print("    skipped on request (--skip-png): the twelve PNGs are pictures")
        print("    of the template's own pages, so skip this only when the")
        print("    template did not change")
        return
    if sys.platform != "darwin":
        raise StepFailed("the PNGs are drawn by PowerPoint through AppleScript, "
                         "which is macOS only. Run this step on a Mac, or pass "
                         "--skip-png when the template did not change.")
    # ask Launch Services for the bundle, the way engine/fill_chart does:
    # the application is not always at /Applications/Microsoft PowerPoint.app
    probe = subprocess.run(
        ["osascript", "-e",
         'tell application "Finder" to get POSIX path of '
         '(application file id "%s" as alias)' % POWERPOINT_BUNDLE],
        capture_output=True, text=True)
    if probe.returncode != 0 or not probe.stdout.strip():
        raise StepFailed("Microsoft PowerPoint (%s) was not found by Launch "
                         "Services. Install it, or pass --skip-png when the "
                         "template did not change." % POWERPOINT_BUNDLE)
    print("    PowerPoint: %s" % probe.stdout.strip())
    try:
        import fitz  # noqa: F401
    except ImportError:
        raise StepFailed("PyMuPDF is missing and the PDF pages cannot be "
                         "rendered: python3 -m pip install pymupdf")

    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        run([sys.executable, DEV / "export_pages_png.py", SKILL / "template.pptx",
             tmp, "--prefix", "layout"],
            "PowerPoint did not export the template")
        made = sorted(tmp.glob("layout_*.png"))
        if len(made) != len(LAYOUT_ORDER):
            raise StepFailed("expected %d page(s) from the template, got %d"
                             % (len(LAYOUT_ORDER), len(made)))
        out = SKILL / "reference/layouts"
        for old in out.glob("*.png"):
            old.unlink()
        for i, name in enumerate(LAYOUT_ORDER, 1):
            shutil.copyfile(tmp / ("layout_%02d.png" % i),
                            out / ("%02d_%s.png" % (i, name)))
        print("    %d page(s) written to reference/layouts" % len(LAYOUT_ORDER))


def _sample_deck(path):
    """A stand-in for the regression deck, built from the template itself.

    The usual input is a real DWDG deck on the Desktop. After the handover
    that file will not be on the next person's machine, and a regression
    that quietly stops running is worse than one that runs on a stand-in.
    """
    import copy

    from pptx import Presentation
    from pptx.dml.color import MSO_THEME_COLOR
    from pptx.enum.shapes import MSO_SHAPE
    from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
    from pptx.util import Emu, Pt

    P = "{http://schemas.openxmlformats.org/presentationml/2006/main}"
    RID = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"
    ROLE = {"dk1": MSO_THEME_COLOR.TEXT_1, "lt1": MSO_THEME_COLOR.BACKGROUND_1,
            "tx2": MSO_THEME_COLOR.TEXT_2}

    shutil.copyfile(SKILL / "template.pptx", path)
    prs = Presentation(str(path))
    lst = prs.slides._sldIdLst
    for el in list(lst):
        prs.part.drop_rel(el.get(RID))
        lst.remove(el)
    layout = next(l for l in prs.slide_layouts if l.name == "Title and subtitle")

    rows = [("Resource base", "Largest phosphate rock reserves in the world"),
            ("Players and projects", "Purified acid plant on the coast"),
            ("Target market", "Cathode plants in talks for battery grade salts")]
    for page in (1, 2):
        slide = prs.slides.add_slide(layout)
        src = next(p for p in layout.placeholders
                   if "SLIDE_NUMBER" in str(p.placeholder_format.type))
        el = copy.deepcopy(src._element)
        used = [int(s._element.find(".//" + P + "cNvPr").get("id")) for s in slide.shapes]
        el.find(".//" + P + "cNvPr").set("id", str(max(used + [1]) + 1))
        slide.shapes._spTree.append(el)
        for idx in (1, 19):
            for ph in list(slide.placeholders):
                if ph.placeholder_format.idx == idx:
                    ph._element.getparent().remove(ph._element)

        title = slide.shapes.title
        title.name = "slot_title"
        tf = title.text_frame
        tf.clear()
        para = tf.paragraphs[0]
        para.alignment = PP_ALIGN.LEFT
        run_ = para.add_run()
        run_.text = "Sample page %d for the check_deck regression" % page
        run_.font.size, run_.font.bold, run_.font.name = Pt(22), True, "Trebuchet MS"
        run_.font.color.theme_color = ROLE["tx2"]

        top = 1436085
        for i, (label, body) in enumerate(rows, 1):
            box = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Emu(605873), Emu(top),
                                         Emu(1403400), Emu(518120))
            box.name = "slot_label_%d" % i
            box.line.fill.background()
            box.shadow.inherit = False
            box.fill.solid()
            box.fill.fore_color.theme_color = ROLE["tx2"]
            box.text_frame.vertical_anchor = MSO_ANCHOR.MIDDLE
            tf = box.text_frame
            tf.clear()
            para = tf.paragraphs[0]
            para.alignment = PP_ALIGN.LEFT
            run_ = para.add_run()
            run_.text = label
            run_.font.size, run_.font.bold, run_.font.name = Pt(14), True, "Arial"
            run_.font.color.theme_color = ROLE["lt1"]

            txt = slide.shapes.add_textbox(Emu(2146075), Emu(top), Emu(9529925),
                                           Emu(518120))
            txt.name = "slot_body_%d" % i
            txt.text_frame.vertical_anchor = MSO_ANCHOR.MIDDLE
            tf = txt.text_frame
            tf.clear()
            tf.word_wrap = True
            para = tf.paragraphs[0]
            para.alignment = PP_ALIGN.LEFT
            run_ = para.add_run()
            run_.text = body
            run_.font.size, run_.font.name = Pt(12), "Arial"
            run_.font.color.theme_color = ROLE["dk1"]
            top += 518120 + 167679

        fn = next(p for p in slide.placeholders if p.placeholder_format.idx == 18)
        fn.name = "slot_footnote"
        tf = fn.text_frame
        tf.clear()
        tf.word_wrap = True
        tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
        para = tf.paragraphs[0]
        run_ = para.add_run()
        run_.text = "Sources: Sample source"
        run_.font.size, run_.font.name = Pt(8), "Arial"
        run_.font.color.theme_color = ROLE["dk1"]

    cp = prs.core_properties
    cp.title = "check_deck regression sample"
    cp.author = "DoWellDoGood"
    cp.last_modified_by = ""
    prs.save(str(path))


def step_4_regression(deck_arg):
    check = SKILL / "scripts/check_deck.py"
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        good = tmp / "good.pptx"
        source = Path(deck_arg) if deck_arg else DEFAULT_DECK
        if source.exists():
            shutil.copyfile(source, good)
            print("    good copy: %s" % source)
        else:
            _sample_deck(good)
            print("    good copy: %s is absent, so a stand-in was built from "
                  "template.pptx" % source)

        # check_deck exits 1 whenever it REPORTS something, and a real deck
        # usually has something to report, so the test here is that it ran
        # to a verdict. Exit 2 is a usage error or a missing file.
        print("    -- the good copy runs to a verdict")
        out = subprocess.run([sys.executable, str(check), str(good)],
                             capture_output=True, text=True, cwd=str(REPO))
        for line in (out.stdout or "").rstrip().splitlines():
            print("      %s" % line)
        if (out.stderr or "").strip():
            print("      %s" % out.stderr.strip().splitlines()[-1])
        last = (out.stdout or "").rstrip().splitlines()[-1:] or [""]
        if out.returncode not in (0, 1) or not re.match(r"^(PASS|FAIL) ", last[0]):
            raise StepFailed("check_deck did not reach a verdict on the good "
                             "copy (exit %d)" % out.returncode)

        print("    -- six broken copies, one fault each")
        run([sys.executable, DEV / "make_broken_decks.py", good, tmp / "broken"],
            "the broken copies could not be built")
        wanted = {
            "overflow": "fit-overflow",
            "cjk": "character-cjk",
            "emdash": "character-dash",
            "numbered": "footnote-source-numbered",
            "notes": "notes-inherited",
            "properties": "properties-template-default",
        }
        for tag, kind in wanted.items():
            path = tmp / "broken" / ("%s_%s.pptx" % (good.stem, tag))
            out = subprocess.run([sys.executable, str(check), str(path)],
                                 capture_output=True, text=True, cwd=str(REPO))
            found = [l for l in out.stdout.splitlines()
                     if l.startswith("p") and kind in l]
            print("      %-11s %-28s %d line(s)" % (tag, kind, len(found)))
            if not found:
                raise StepFailed("the %s copy was not caught by %s" % (tag, kind))

        print("    -- the sources scope fixture")
        run([sys.executable, DEV / "fixture_sources_scope.py"],
            "the sources scope fixture failed")

        print("    -- the fill ratio fixture")
        run([sys.executable, DEV / "fixture_fill_ratio.py"],
            "the fill ratio fixture failed")

        print("    -- the role type fixture")
        run([sys.executable, DEV / "fixture_role_type.py"],
            "the role type fixture failed")

        print("    -- the markers and cells fixture")
        run([sys.executable, DEV / "fixture_markers_and_cells.py"],
            "the markers and cells fixture failed")

        print("    -- the chart labels fixture")
        run([sys.executable, DEV / "fixture_chart_labels.py"],
            "the chart labels fixture failed")

        print("    -- the line labels fixture")
        run([sys.executable, DEV / "fixture_line_labels.py"],
            "the line labels fixture failed")

        print("    -- the table alignment fixture")
        run([sys.executable, DEV / "fixture_table_align.py"],
            "the table alignment fixture failed")

        print("    -- the rules self-test")
        run([sys.executable, DEV / "selftest_skill_rules.py"],
            "a rule in the skill no longer leads to the right behaviour")


def step_5_characters():
    cjk, dashes = [], []
    files = 0
    for root, _dirs, names in os.walk(SKILL):
        for name in sorted(names):
            path = Path(root) / name
            files += 1
            if name.endswith(".pptx"):
                with zipfile.ZipFile(path) as z:
                    for part in z.namelist():
                        if not part.endswith((".xml", ".rels")):
                            continue
                        text = z.read(part).decode("utf-8", "ignore")
                        cjk += [(path, part, c) for c in text
                                if any(lo <= ord(c) <= hi for lo, hi in CJK_RANGES)]
                        dashes += [(path, part, c) for c in text if c in "–—"]
            elif name.endswith((".md", ".py", ".json", ".yaml", ".txt")):
                text = path.read_text(encoding="utf-8")
                cjk += [(path, "", c) for c in text
                        if any(lo <= ord(c) <= hi for lo, hi in CJK_RANGES)]
                dashes += [(path, "", c) for c in text if c in "–—"]
    print("    %d file(s) scanned" % files)
    print("    CJK characters: %d" % len(cjk))
    if cjk:
        for where in cjk[:5]:
            print("      %s %s %r" % where)
        raise StepFailed("the skill must carry no CJK character")
    print("    em and en dashes: %d (known exceptions in the brand master: %d)"
          % (len(dashes), KNOWN_DASH_EXCEPTIONS))
    for path, part, _c in dashes:
        print("      %s %s" % (path.relative_to(REPO), part))
    if len(dashes) > KNOWN_DASH_EXCEPTIONS:
        raise StepFailed("a dash was added: %d found, %d are the master's own"
                         % (len(dashes), KNOWN_DASH_EXCEPTIONS))
    if any(not str(p).endswith(".pptx") for p, _part, _c in dashes):
        raise StepFailed("a dash is in the skill's own text, where the master's "
                         "three exceptions do not apply")


def step_6_description():
    text = (SKILL / "SKILL.md").read_text(encoding="utf-8")
    m = re.search(r"^description:\s*(.*)$", text, re.M)
    if not m:
        raise StepFailed("SKILL.md has no description in its frontmatter")
    raw = m.group(1).strip()
    inner = raw[1:-1] if len(raw) > 1 and raw[0] == raw[-1] == '"' else raw
    print("    description: %d characters (limit %d on claude.ai)"
          % (len(inner), DESCRIPTION_LIMIT))
    if len(inner) > DESCRIPTION_LIMIT:
        raise StepFailed("the description is %d characters, %d over the limit"
                         % (len(inner), len(inner) - DESCRIPTION_LIMIT))


def step_7_pack():
    if ZIP.exists():
        ZIP.unlink()
    for junk in SKILL.rglob(".DS_Store"):
        junk.unlink()
    out = subprocess.run(["zip", "-r", "-X", str(ZIP), "dwdg-slides",
                          "-x", "*.DS_Store"],
                         cwd=str(SKILL.parent), capture_output=True, text=True)
    if out.returncode != 0:
        raise StepFailed("zip failed: %s" % (out.stderr or out.stdout).strip())
    size = ZIP.stat().st_size
    print("    %s  %d bytes (%.1f MB)" % (ZIP, size, size / (1024 * 1024)))

    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run(["unzip", "-q", str(ZIP)], cwd=tmp, check=True)
        unpacked = Path(tmp) / "dwdg-slides"
        if not unpacked.is_dir():
            raise StepFailed("the zip's root folder is not dwdg-slides")
        diff = _diff_tree(unpacked, SKILL)
        if diff:
            for line in diff[:10]:
                print("      %s" % line)
            raise StepFailed("the zip and the tree differ in %d place(s)" % len(diff))
        print("    unpacked and compared against the tree: identical")


def _diff_tree(left, right):
    out = []
    cmp = filecmp.dircmp(str(left), str(right))

    def walk(node, prefix=""):
        for name in node.left_only:
            out.append("only in the zip: %s%s" % (prefix, name))
        for name in node.right_only:
            out.append("only in the tree: %s%s" % (prefix, name))
        for name in node.diff_files:
            out.append("different: %s%s" % (prefix, name))
        for name, sub in node.subdirs.items():
            walk(sub, prefix + name + "/")

    walk(cmp)
    return out


STEPS = [
    ("1  sanitise the template from the master", lambda a: step_1_template()),
    ("2  prove the template is clean", lambda a: step_2_sanitation()),
    ("3  re-export the twelve example PNGs", lambda a: step_3_pngs(a.skip_png)),
    ("4  check_deck regression", lambda a: step_4_regression(a.deck)),
    ("5  zero CJK, zero new dashes", lambda a: step_5_characters()),
    ("6  description length", lambda a: step_6_description()),
    ("7  pack the zip and diff it", lambda a: step_7_pack()),
]


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--skip-png", action="store_true",
                    help="skip step 3; only when the template did not change")
    ap.add_argument("--deck", default=None,
                    help="the deck the regression copies (default: %s)" % DEFAULT_DECK)
    args = ap.parse_args()

    print("rebuild_skill: %s" % SKILL)
    print()
    for title, fn in STEPS:
        print("== %s" % title)
        try:
            fn(args)
        except StepFailed as exc:
            print("   FAILED: %s" % exc)
            print()
            print("STOPPED at step %s. Nothing was packed and nothing was "
                  "uploaded." % title.split()[0])
            return 1
        except Exception as exc:  # noqa: BLE001 - any crash stops the run too
            print("   FAILED: %s: %s" % (type(exc).__name__, exc))
            print()
            print("STOPPED at step %s." % title.split()[0])
            return 1
        print("   PASS")
        print()

    closing = sha256(MASTER)
    print("master sha256 at the end: %s" % closing)
    if closing != MASTER_SHA:
        print("ALARM: the master changed during the run")
        return 1
    print("master unchanged, read only throughout")
    print()
    print("ALL SEVEN STEPS PASS. %s is ready to upload." % ZIP)
    print("Upload it at claude.ai, Settings, Skills. One account keeps one")
    print("dwdg-slides, so delete the old one first. Then, in a NEW")
    print("conversation, send this and read the answer:")
    print()
    print("    Use the dwdg-slides skill. (1) A sentence ends \"peaked in")
    print("    the second half of 2022\" and needs note 1. Where does the")
    print("    raised 1 go? (2) A column chart shows 3.3 million units.")
    print("    How does that figure get onto the label? (3) A line runs")
    print("    over twelve years. Which points carry a data label?")
    print()
    print("The current skill answers (1) that a marker never sits straight")
    print("after a digit, where it reads as an exponent: it moves to the next")
    print("CONTENT word within four tokens, never past a sentence end, and is")
    print("never dropped; (2) that the label is a NATIVE data label with the")
    print("figure written in as text, never a number format, because a")
    print("rendered figure follows the region of whoever opens the file; and")
    print("(3) the first point, the last point, and any point the page names")
    print("in words. An older upload leaves the 1 on the 2022, says the label")
    print("carries a number format, or labels every point of a line.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
