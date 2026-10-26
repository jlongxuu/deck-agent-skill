#!/usr/bin/env python3
"""Fixture: check_deck warns about a page that leaves the body band half empty.

Two pages built from the template, same words, two compositions:

  page 1   three column heads with rules and three short bodies, the shape
           a model reaches for when it treats the twelve example pages as a
           menu. The bodies stop about halfway down the band.
  page 2   the same three strands as full width row label blocks, sized to
           their text and filled out to 5998177.

Asserts exactly one fill-ratio warning, on page 1, and that the warning
never turns the run into a FAIL.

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

STRANDS = [
    ("Energy prices",
     ["Wholesale gas fell back from the 2022 peak",
      "Electricity stayed dear against gas in several markets",
      "The running cost case weakened where the ratio widened"]),
    ("Support schemes",
     ["Grant rules changed or paused in four markets",
      "Buyers waited for the next scheme rather than ordering",
      "Installers cut stock ahead of the change"]),
    ("Household finances",
     ["Higher rates slowed new build and renovation",
      "Cost of living pushed out discretionary spend",
      "Replacement demand held up better than new build"]),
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


def _write(shape, paragraphs, size=12, bold=False, role="dk1", bullets=False):
    from pptx.enum.text import PP_ALIGN
    from pptx.util import Pt
    tf = shape.text_frame
    tf.word_wrap = True
    tf.clear()
    for i, text in enumerate(paragraphs):
        para = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        if bullets and text:
            _bullet(para)
        para.alignment = PP_ALIGN.LEFT
        run = para.add_run()
        run.text = text
        run.font.size, run.font.bold, run.font.name = Pt(size), bold, "Arial"
        run.font.color.theme_color = _theme(role)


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

    # page 1: three column heads with rules, bodies at content height
    slide = _page(prs, "Three columns leave the lower half of the band empty")
    frame_left, frame_width, gutter = 548640, 11091672, 301440
    col_w = (frame_width - 2 * gutter) // 3
    for i, (head, items) in enumerate(STRANDS):
        x = frame_left + i * (col_w + gutter)
        box = slide.shapes.add_textbox(Emu(x), Emu(BODY_TOP), Emu(col_w), Emu(304800))
        box.name = "slot_col%d_head" % (i + 1)
        _write(box, [head], size=14, bold=True, role="tx2")
        line = slide.shapes.add_connector(1, Emu(x + 91440), Emu(1824724),
                                          Emu(x + col_w - 91440), Emu(1824724))
        line.name = "slot_col%d_rule" % (i + 1)
        body = slide.shapes.add_textbox(Emu(x), Emu(1908563), Emu(col_w), Emu(1050000))
        body.name = "slot_col%d_body" % (i + 1)
        _write(body, items, bullets=True)

    # page 2: the same strands as full width row label blocks, filling the band
    slide = _page(prs, "The same three strands as rows fill the whole band")
    label_x, label_w, body_x = 605873, 1403400, 2146075
    body_w = CONTENT_RIGHT - body_x
    n = len(STRANDS)
    height = (BODY_BOTTOM - BODY_TOP - ROW_GAP * (n - 1)) // n
    top = BODY_TOP
    for i, (head, items) in enumerate(STRANDS, 1):
        last = i == n
        h = (BODY_BOTTOM - top) if last else height
        label = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Emu(label_x), Emu(top),
                                       Emu(label_w), Emu(h))
        label.name = "slot_label_%d" % i
        label.line.fill.background()
        label.shadow.inherit = False
        label.fill.solid()
        label.fill.fore_color.theme_color = _theme("tx2")
        label.text_frame.vertical_anchor = MSO_ANCHOR.MIDDLE
        _write(label, [head], size=14, bold=True, role="lt1")
        body = slide.shapes.add_textbox(Emu(body_x), Emu(top), Emu(body_w), Emu(h))
        body.name = "slot_body_%d" % i
        body.text_frame.vertical_anchor = MSO_ANCHOR.MIDDLE
        _write(body, items, bullets=True)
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
