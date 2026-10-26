#!/usr/bin/env python3
"""Fixture: check_deck warns about a page that leaves the body band half empty.

Two pages built from the template, same words, two compositions:

  page 1   three short strands in three columns, the shape a model reaches
           for when it treats the twelve example pages as a menu. The
           bodies stop about halfway down the band.
  page 2   enough content, in full width headed blocks at the page's
           content size, to cover the band honestly.

The ratio counts the height each block's TEXT needs, so page 2 earns its
figure by carrying more words, never by being drawn taller. Asserts exactly
one fill-ratio warning, on page 1, and that the warning never turns the run
into a FAIL.

    python3 scripts/dev/fixture_fill_ratio.py
"""
import copy
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
SKILL = REPO / "skill/dwdg-slides"
CHECK = SKILL / "scripts/check_deck.py"

A = "{http://schemas.openxmlformats.org/drawingml/2006/main}"
P = "{http://schemas.openxmlformats.org/presentationml/2006/main}"
RID = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"

BODY_TOP, BODY_BOTTOM = 1436085, 5998177
CONTENT_LEFT, CONTENT_RIGHT = 550800, 11676000
ROW_GAP = 167679

# page 1: short strands, the kind that leave a three column page half empty
THIN = [
    ("Energy prices", ["Wholesale gas fell back", "Electricity stayed dear"]),
    ("Support schemes", ["Grant rules paused", "Buyers waited"]),
    ("Household finances", ["Rates slowed new build", "Spending tightened"]),
]

# page 2: the same three heads carrying enough to cover the band
FULL = [
    ("Energy prices",
     ["Wholesale gas fell back from the 2022 peak across the northwest markets",
      "Electricity stayed dear against gas in several markets through the year",
      "The running cost case weakened wherever the price ratio widened again",
      "Network charges and levies moved the retail ratio further than wholesale",
      "The payback a household was quoted in 2022 no longer held in 2024"]),
    ("Support schemes",
     ["Grant rules changed or paused in four markets inside eighteen months",
      "Buyers waited for the next scheme instead of ordering under the old one",
      "Installers cut stock ahead of the change and were slow to rebuild it",
      "Applications bunched at the deadlines and emptied in between",
      "Confidence recovered slowly even where the money came back"]),
    ("Household finances",
     ["Higher rates slowed new build and the renovation that goes with it",
      "Cost of living pushed discretionary spending out of the year",
      "Replacement demand held up better than new build in every market",
      "Credit for a heat pump competed with credit for everything else",
      "The decision moved from an upgrade to a repair in many households"]),
]


def _theme(role):
    from pptx.dml.color import MSO_THEME_COLOR
    return {"dk1": MSO_THEME_COLOR.TEXT_1, "lt1": MSO_THEME_COLOR.BACKGROUND_1,
            "tx2": MSO_THEME_COLOR.TEXT_2}[role]


def _bullet(para):
    from lxml import etree
    pPr = para._p.get_or_add_pPr()
    for tag in ("buNone", "buChar", "buAutoNum", "buClr", "buSzPct", "buFont"):
        for el in pPr.findall(A + tag):
            pPr.remove(el)
    pPr.set("marL", "171450")
    pPr.set("indent", "-171450")
    clr = etree.SubElement(pPr, A + "buClr")
    etree.SubElement(clr, A + "schemeClr").set("val", "tx2")
    etree.SubElement(pPr, A + "buSzPct").set("val", "100000")
    etree.SubElement(pPr, A + "buFont").set("typeface", "Arial")
    etree.SubElement(pPr, A + "buChar").set("char", "•")


def _write(shape, paragraphs, size, bold=False, role="dk1", bullets=False,
           bold_first=False):
    from pptx.enum.text import PP_ALIGN
    from pptx.util import Pt
    tf = shape.text_frame
    tf.word_wrap = True
    tf.clear()
    for i, text in enumerate(paragraphs):
        para = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        if bullets and text and not (bold_first and i == 0):
            _bullet(para)
        para.alignment = PP_ALIGN.LEFT
        run = para.add_run()
        run.text = text
        run.font.size = Pt(size)
        run.font.bold = (i == 0) if bold_first else bold
        run.font.name = "Arial"
        run.font.color.theme_color = _theme(role)


def _needed(paragraphs, size, width_emu, inset=91440, indent=171450,
            top_bottom=45700):
    """The height this text needs, the way check_deck measures it."""
    import json
    glyphs = json.loads((SKILL / "assets/glyph_widths.json").read_text())
    face = glyphs["faces"]["Arial|regular"]
    adv, dflt = face["advance"], face["default_advance"]

    def w(text):
        return sum(adv.get(c, dflt) for c in text) / 1000.0 * size

    room = (width_emu - 2 * inset - indent) / 12700.0
    total = 0
    for text in paragraphs:
        n, cur, space = 1, 0.0, w(" ")
        for word in text.split():
            x = w(word)
            add = x if cur == 0 else space + x
            if cur + add > room and cur > 0:
                n += 1
                cur = x
            else:
                cur += add
        total += n * 1.2 * size * 12700
    return int(total + 2 * top_bottom)


def _page(prs, title_text):
    from pptx.enum.text import PP_ALIGN
    from pptx.util import Pt
    layout = next(l for l in prs.slide_layouts if l.name == "Title and subtitle")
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
    run = para.add_run()
    run.text = title_text
    run.font.size, run.font.bold, run.font.name = Pt(22), True, "Trebuchet MS"
    run.font.color.theme_color = _theme("tx2")

    fn = next(p for p in slide.placeholders if p.placeholder_format.idx == 18)
    fn.name = "slot_footnote"
    tf = fn.text_frame
    tf.clear()
    tf.word_wrap = True
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    from lxml import etree
    para = tf.paragraphs[0]
    lead = para.add_run()
    lead.text = "Sources: "
    lead.font.size, lead.font.name = Pt(8), "Arial"
    lead.font.color.theme_color = _theme("dk1")
    link = para.add_run()
    link.text = "Sample source"
    link.font.size, link.font.name = Pt(8), "Arial"
    link.hyperlink.address = "https://example.org/sample"
    link.font.underline = True
    rPr = link._r.get_or_add_rPr()
    for old_fill in rPr.findall(A + "solidFill"):
        rPr.remove(old_fill)
    fill = etree.Element(A + "solidFill")
    etree.SubElement(fill, A + "schemeClr").set("val", "hlink")
    rPr.insert(0, fill)
    return slide


def build(path):
    from pptx import Presentation
    from pptx.enum.shapes import MSO_SHAPE
    from pptx.enum.text import MSO_ANCHOR
    from pptx.util import Emu

    shutil.copyfile(SKILL / "template.pptx", path)
    prs = Presentation(str(path))
    lst = prs.slides._sldIdLst
    for el in list(lst):
        prs.part.drop_rel(el.get(RID))
        lst.remove(el)

    # page 1: three short strands in three columns
    slide = _page(prs, "Three short strands leave the lower half of the band empty")
    frame_left, frame_width, gutter = 548640, 11091672, 301440
    col_w = (frame_width - 2 * gutter) // 3
    for i, (head, items) in enumerate(THIN):
        x = frame_left + i * (col_w + gutter)
        box = slide.shapes.add_textbox(Emu(x), Emu(BODY_TOP), Emu(col_w), Emu(304800))
        box.name = "slot_col%d_head" % (i + 1)
        _write(box, [head], size=14, bold=True, role="tx2")
        line = slide.shapes.add_connector(1, Emu(x + 91440), Emu(1824724),
                                          Emu(x + col_w - 91440), Emu(1824724))
        line.name = "slot_col%d_rule" % (i + 1)
        body = slide.shapes.add_textbox(Emu(x), Emu(1908563), Emu(col_w), Emu(600000))
        body.name = "slot_col%d_body" % (i + 1)
        _write(body, items, size=14, bullets=True)

    # page 2: enough content, full width, to cover the band on its own words
    slide = _page(prs, "Enough content covers the band without a box being stretched")
    full_w = CONTENT_RIGHT - CONTENT_LEFT
    heights = [_needed(["%s" % h] + i, 14, full_w) for h, i in FULL]
    top = BODY_TOP
    for i, ((head, items), h) in enumerate(zip(FULL, heights), 1):
        box = slide.shapes.add_textbox(Emu(CONTENT_LEFT), Emu(top), Emu(full_w), Emu(h))
        box.name = "block_%d" % i
        _write(box, [head] + items, size=14, bold_first=True, bullets=True)
        top += h + ROW_GAP

    cp = prs.core_properties
    cp.title = "Fill ratio fixture"
    cp.author = "DoWellDoGood"
    cp.last_modified_by = ""
    prs.save(str(path))


def main():
    with tempfile.TemporaryDirectory() as tmp:
        deck = Path(tmp) / "fill.pptx"
        build(deck)
        out = subprocess.run([sys.executable, str(CHECK), str(deck)],
                             capture_output=True, text=True, cwd=str(REPO))
        print(out.stdout.rstrip())
        if (out.stderr or "").strip():
            print(out.stderr.rstrip(), file=sys.stderr)

        lines = out.stdout.splitlines()
        warns = [l for l in lines if l.startswith("warn ") and "fill-ratio" in l]
        last = lines[-1] if lines else ""

        fails = []
        if len(warns) != 1:
            fails.append("expected 1 fill-ratio warning, got %d" % len(warns))
        elif not warns[0].startswith("warn p1 "):
            fails.append("the warning is not on page 1: %r" % warns[0][:60])
        if any(l.startswith("warn p2 ") and "fill-ratio" in l for l in lines):
            fails.append("page 2 fills the band and was warned about anyway")
        if not re.search(r"1 warning\(s\)", last):
            fails.append("the summary does not count one warning: %r" % last)
        if not last.startswith("PASS"):
            fails.append("a warning turned the run into a FAIL: %r" % last)
        if out.returncode != 0:
            fails.append("a warning changed the exit code to %d" % out.returncode)

        print()
        for line in fails:
            print("FIXTURE FAILED: %s" % line)
        print("fixture PASS" if not fails else "fixture FAIL (%d)" % len(fails))
        return 0 if not fails else 1


if __name__ == "__main__":
    sys.exit(main())
