#!/usr/bin/env python3
"""Fixture: a column of figures is centred, header and cells together.

style.md's table rule of 2026-10-26 says the header row is centred, a
column whose body cells are all figures is centred with its header, and
every other column is left aligned. Until this check existed the rule sat
in the manual and nothing held a page to it.

  page 1   the figures column centred with its header, the text columns
           left. Nothing is reported.
  page 2   the same table with the figures column left aligned, which is
           what python-pptx and the frozen engine both do by default. One
           table-align, naming the column, what it found and what style.md
           wants.

The figures column carries a note marker on one value, so the fixture also
holds the check to reading a raised number as a note and not as part of
the figure.

    python3 scripts/dev/fixture_table_align.py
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

SIZE = 14
BODY_TOP = 1436085
CONTENT_LEFT = 550800

HEADER = ["Country", "Sales change 2023 to 2024", "Main policy change"]
ROWS = [
    ["Germany", "-48%", "Revised heating law in force"],
    ["France", "-39%", "Support scheme unstable"],
    ["Netherlands", "-27%", "Incentives reduced"],
    ["UK", "+63%", "Grant scheme held"],
]
MARKED_ROW = 3          # the UK figure carries note 1


def _role(name):
    from pptx.dml.color import MSO_THEME_COLOR as M
    return {"tx1": M.TEXT_1, "tx2": M.TEXT_2, "dk1": M.DARK_1,
            "lt1": M.LIGHT_1}[name]


def _run(para, text, size=SIZE, bold=False, role="dk1", font="Arial"):
    from pptx.util import Pt
    run = para.add_run()
    run.text = text
    run.font.size, run.font.bold, run.font.name = Pt(size), bold, font
    run.font.color.theme_color = _role(role)
    return run


def _marker(para, number, size=SIZE, role="dk1"):
    """A raised note number, the way recipes.md writes one."""
    run = _run(para, str(number), size=size, role=role)
    run._r.get_or_add_rPr().set("baseline", "30000")
    return run


def _page(prs, title_text):
    from lxml import etree
    from pptx.enum.text import PP_ALIGN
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
    frame = title.text_frame
    frame.clear()
    para = frame.paragraphs[0]
    para.alignment = PP_ALIGN.LEFT
    _run(para, title_text, size=22, bold=True, role="tx2", font="Trebuchet MS")

    fn = next(p for p in slide.placeholders if p.placeholder_format.idx == 18)
    fn.name = "slot_footnote"
    frame = fn.text_frame
    frame.clear()
    frame.word_wrap = True
    frame.margin_left = frame.margin_right = 0
    frame.margin_top = frame.margin_bottom = 0
    para = frame.paragraphs[0]
    _run(para, "Sources: ", size=8, role="tx1")
    link = _run(para, "Sample source", size=8, role="tx1")
    link.hyperlink.address = "https://example.org/sample"
    link.font.underline = True
    rPr = link._r.get_or_add_rPr()
    for old in rPr.findall(A + "solidFill"):
        rPr.remove(old)
    fill = etree.Element(A + "solidFill")
    etree.SubElement(fill, A + "schemeClr").set("val", "hlink")
    rPr.insert(0, fill)
    notes = frame.add_paragraph()
    _run(notes, "Notes: 1. Hydronic heat pumps only.", size=8, role="tx1")
    return slide


def _table(slide, centre_figures):
    from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
    from pptx.util import Emu
    frame = slide.shapes.add_table(len(ROWS) + 1, 3, Emu(CONTENT_LEFT),
                                   Emu(BODY_TOP), Emu(7000000), Emu(2200000))
    frame.name = "table_countries"
    table = frame.table
    table.first_row = True
    table.horz_banding = False
    for ci, text in enumerate(HEADER):
        cell = table.cell(0, ci)
        cell.text_frame.clear()
        para = cell.text_frame.paragraphs[0]
        para.alignment = PP_ALIGN.CENTER
        _run(para, text, bold=True, role="lt1")
        cell.fill.solid()
        cell.fill.fore_color.theme_color = _role("tx2")
        cell.margin_left = cell.margin_right = Emu(36000)
        cell.margin_top = cell.margin_bottom = Emu(36000)
        cell.vertical_anchor = MSO_ANCHOR.MIDDLE
    for ri, row in enumerate(ROWS, 1):
        for ci, text in enumerate(row):
            cell = table.cell(ri, ci)
            cell.text_frame.clear()
            para = cell.text_frame.paragraphs[0]
            if ci == 1:
                para.alignment = (PP_ALIGN.CENTER if centre_figures
                                  else PP_ALIGN.LEFT)
            else:
                para.alignment = PP_ALIGN.LEFT
            _run(para, text, bold=(ci == 0))
            if ci == 1 and ri == MARKED_ROW + 1:
                _marker(para, 1)
            cell.fill.solid()
            cell.fill.fore_color.theme_color = _role("lt1")
            cell.margin_left = cell.margin_right = Emu(36000)
            cell.margin_top = cell.margin_bottom = Emu(36000)
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
    return table


def build(path):
    from pptx import Presentation
    shutil.copyfile(SKILL / "template.pptx", path)
    prs = Presentation(str(path))
    lst = prs.slides._sldIdLst
    for el in list(lst):
        prs.part.drop_rel(el.get(RID))
        lst.remove(el)
    _table(_page(prs, "This table centres its column of figures"), True)
    _table(_page(prs, "This table leaves its column of figures on the left"),
           False)
    cp = prs.core_properties
    cp.title = "Table alignment fixture"
    cp.author = "DoWellDoGood"
    cp.last_modified_by = ""
    prs.save(str(path))


def main():
    with tempfile.TemporaryDirectory() as tmp:
        deck = Path(tmp) / "align.pptx"
        build(deck)
        out = subprocess.run([sys.executable, str(CHECK), str(deck)],
                             capture_output=True, text=True, cwd=str(REPO))
        print(out.stdout.rstrip())
        if (out.stderr or "").strip():
            print(out.stderr.rstrip(), file=sys.stderr)

        lines = [l for l in out.stdout.splitlines() if l.startswith("p")]
        hits = [l for l in lines if "table-align" in l]

        fails = []
        if any(l.startswith("p1 ") for l in hits):
            fails.append("the centred table was reported: %r" % hits[0][:70])
        page2 = [l for l in hits if l.startswith("p2 ")]
        if len(page2) != 1:
            fails.append("expected 1 table-align on page 2, got %d" % len(page2))
        else:
            line = page2[0]
            for want in ("c2", "figures", "left"):
                if want not in line:
                    fails.append("the line does not carry %r" % want)

        print()
        for line in fails:
            print("FIXTURE FAILED: %s" % line)
        print("fixture PASS" if not fails else "fixture FAIL (%d)" % len(fails))
        return 0 if not fails else 1


if __name__ == "__main__":
    sys.exit(main())
