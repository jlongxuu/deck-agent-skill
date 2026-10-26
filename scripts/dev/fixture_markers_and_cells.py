#!/usr/bin/env python3
"""Fixture: two of the rules added on 2026-10-26, each with its right form
beside its wrong one so the check is shown to tell them apart.

  page 1   a note marker straight after a digit, and the same note deferred
           to the next content word
  page 2   a table whose figure column carries a bullet in front of a single
           value, and a column of two fragments that correctly carries one
           bullet each

The chart label rules have their own fixture, fixture_chart_labels.py.

    python3 scripts/dev/fixture_markers_and_cells.py
"""
import copy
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
BODY_TOP = 1436085
CONTENT_LEFT, CONTENT_RIGHT = 550800, 11676000
SIZE = 14


def _role(name):
    from pptx.dml.color import MSO_THEME_COLOR as M
    return {"tx1": M.TEXT_1, "tx2": M.TEXT_2, "dk1": M.DARK_1,
            "lt1": M.LIGHT_1}[name]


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


def _run(para, text, size=SIZE, bold=False, role="dk1", raised=False):
    from pptx.util import Pt
    run = para.add_run()
    run.text = text
    run.font.size, run.font.bold, run.font.name = Pt(size), bold, "Arial"
    run.font.color.theme_color = _role(role)
    if raised:
        run._r.get_or_add_rPr().set("baseline", "30000")
    return run


def _page(prs, title_text, with_note=False):
    from lxml import etree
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
    _run(para, title_text, size=22, bold=True, role="tx2")
    tf.paragraphs[0].runs[0].font.name = "Trebuchet MS"

    fn = next(p for p in slide.placeholders if p.placeholder_format.idx == 18)
    fn.name = "slot_footnote"
    tf = fn.text_frame
    tf.clear()
    tf.word_wrap = True
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    para = tf.paragraphs[0]
    _run(para, "Sources: ", size=8)
    link = _run(para, "Sample source", size=8)
    link.hyperlink.address = "https://example.org/sample"
    link.font.underline = True
    rPr = link._r.get_or_add_rPr()
    for old in rPr.findall(A + "solidFill"):
        rPr.remove(old)
    fill = etree.Element(A + "solidFill")
    etree.SubElement(fill, A + "schemeClr").set("val", "hlink")
    rPr.insert(0, fill)
    if with_note:
        notes = tf.add_paragraph()
        _run(notes, "Notes: 1. The figure covers the four markets in scope.",
             size=8)
    return slide


def build(path):
    from pptx import Presentation
    from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
    from pptx.util import Emu

    shutil.copyfile(SKILL / "template.pptx", path)
    prs = Presentation(str(path))
    lst = prs.slides._sldIdLst
    for el in list(lst):
        prs.part.drop_rel(el.get(RID))
        lst.remove(el)

    # page 1: the marker on a digit, and the same note deferred correctly
    slide = _page(prs, "A note marker on a digit, and the same note deferred",
                  with_note=True)
    box = slide.shapes.add_textbox(Emu(CONTENT_LEFT), Emu(BODY_TOP),
                                   Emu(CONTENT_RIGHT - CONTENT_LEFT), Emu(1400000))
    box.name = "block_wrong"
    tf = box.text_frame
    tf.clear()
    tf.word_wrap = True
    para = tf.paragraphs[0]
    para.alignment = PP_ALIGN.LEFT
    _run(para, "Household gas prices peaked in the second half of 2022")
    _run(para, "1", raised=True)

    box = slide.shapes.add_textbox(Emu(CONTENT_LEFT), Emu(3200000),
                                   Emu(CONTENT_RIGHT - CONTENT_LEFT), Emu(1400000))
    box.name = "block_right"
    tf = box.text_frame
    tf.clear()
    tf.word_wrap = True
    para = tf.paragraphs[0]
    para.alignment = PP_ALIGN.LEFT
    _run(para, "Household gas prices peaked in 2022 and fell back")
    _run(para, "1", raised=True)
    _run(para, " in 2023")

    # page 2: a figure column bulleted per value, and a correct two line cell
    slide = _page(prs, "A bullet in front of a single value, and a correct cell")
    headers = ["Country", "Sales change", "Main policy change"]
    rows = [["Germany", ["-48%"], ["Revised heating law in force",
                                   "Municipal plans still unsettled"]],
            ["France", ["-39%"], ["Support scheme unstable"]]]
    frame = slide.shapes.add_table(len(rows) + 1, 3, Emu(CONTENT_LEFT),
                                   Emu(BODY_TOP), Emu(9000000), Emu(1800000))
    frame.name = "table_countries"
    table = frame.table
    table.first_row = True
    table.horz_banding = False
    for ci, text in enumerate(headers):
        cell = table.cell(0, ci)
        cell.text = text
        cell.fill.solid()
        cell.fill.fore_color.theme_color = _role("tx2")
        cell.vertical_anchor = MSO_ANCHOR.MIDDLE
        para = cell.text_frame.paragraphs[0]
        para.alignment = PP_ALIGN.CENTER
        run = para.runs[0]
        from pptx.util import Pt as _Pt
        run.font.size, run.font.bold, run.font.name = _Pt(SIZE), True, "Arial"
        run.font.color.theme_color = _role("lt1")
    for ri, row in enumerate(rows, 1):
        for ci, value in enumerate(row):
            cell = table.cell(ri, ci)
            cell.fill.solid()
            cell.fill.fore_color.theme_color = _role("lt1")
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            tf = cell.text_frame
            tf.clear()
            frags = [value] if isinstance(value, str) else value
            for fi, text in enumerate(frags):
                para = tf.paragraphs[0] if fi == 0 else tf.add_paragraph()
                # the fault: column 2 bullets a single value. Column 3 is
                # right: one bullet per fragment when there are two.
                if ci == 1 or (ci == 2 and len(frags) > 1):
                    _bullet(para)
                para.alignment = PP_ALIGN.CENTER if ci == 1 else PP_ALIGN.LEFT
                _run(para, text, bold=(ci == 0))

    cp = prs.core_properties
    cp.title = "Markers and cells fixture"
    cp.author = "DoWellDoGood"
    cp.last_modified_by = ""
    prs.save(str(path))


def main():
    with tempfile.TemporaryDirectory() as tmp:
        deck = Path(tmp) / "markers.pptx"
        build(deck)
        out = subprocess.run([sys.executable, str(CHECK), str(deck)],
                             capture_output=True, text=True, cwd=str(REPO))
        print(out.stdout.rstrip())
        if (out.stderr or "").strip():
            print(out.stderr.rstrip(), file=sys.stderr)

        lines = [l for l in out.stdout.splitlines() if l.startswith("p")]

        def hits(kind, page=None):
            return [l for l in lines if kind in l
                    and (page is None or l.startswith("p%d " % page))]

        fails = []
        if len(hits("marker-after-digit")) != 1:
            fails.append("expected 1 marker-after-digit, got %d"
                         % len(hits("marker-after-digit")))
        elif "block_wrong" not in hits("marker-after-digit")[0]:
            fails.append("the marker problem names the wrong shape")
        if len(hits("table-bullet-single")) != 2:
            fails.append("expected 2 table-bullet-single (the two figure "
                         "cells), got %d" % len(hits("table-bullet-single")))
        elif any("r2c3" in l or "r3c1" in l for l in hits("table-bullet-single")):
            fails.append("a correct cell was reported")
        if any("chart-" in l for l in lines):
            fails.append("a chart problem was reported and this fixture "
                         "carries no chart")

        print()
        for line in fails:
            print("FIXTURE FAILED: %s" % line)
        print("fixture PASS" if not fails else "fixture FAIL (%d)" % len(fails))
        return 0 if not fails else 1


if __name__ == "__main__":
    sys.exit(main())
