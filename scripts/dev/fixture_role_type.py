#!/usr/bin/env python3
"""Fixture: check_deck catches type that does not match the brand.

Two pages, one fault each:

  page 1   the title written regular instead of bold. Everything else is
           right, so only the weight is reported.
  page 2   a table whose cells are written at 11 while the rest of the
           page's content is at 14. One content size per page is the rule,
           and the mapping's native table carries NO size of its own.

    python3 scripts/dev/fixture_role_type.py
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
CONTENT_LEFT = 550800


def _role(name):
    from pptx.dml.color import MSO_THEME_COLOR as M
    return {"tx1": M.TEXT_1, "tx2": M.TEXT_2, "dk1": M.DARK_1,
            "lt1": M.LIGHT_1}[name]


def _write(tf, paragraphs, size, bold, role, font="Arial"):
    from pptx.enum.text import PP_ALIGN
    from pptx.util import Pt
    tf.word_wrap = True
    tf.clear()
    for i, text in enumerate(paragraphs):
        para = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        para.alignment = PP_ALIGN.LEFT
        run = para.add_run()
        run.text = text
        run.font.size, run.font.bold, run.font.name = Pt(size), bold, font
        run.font.color.theme_color = _role(role)


def _page(prs, title_text, title_bold=True):
    from lxml import etree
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
    _write(title.text_frame, [title_text], 22, title_bold, "tx2", "Trebuchet MS")

    fn = next(p for p in slide.placeholders if p.placeholder_format.idx == 18)
    fn.name = "slot_footnote"
    tf = fn.text_frame
    tf.clear()
    tf.word_wrap = True
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    para = tf.paragraphs[0]
    lead = para.add_run()
    lead.text = "Sources: "
    lead.font.size, lead.font.bold, lead.font.name = Pt(8), False, "Arial"
    lead.font.color.theme_color = _role("tx1")
    link = para.add_run()
    link.text = "Sample source"
    link.font.size, link.font.bold, link.font.name = Pt(8), False, "Arial"
    link.hyperlink.address = "https://example.org/sample"
    link.font.underline = True
    rPr = link._r.get_or_add_rPr()
    for old in rPr.findall(A + "solidFill"):
        rPr.remove(old)
    fill = etree.Element(A + "solidFill")
    etree.SubElement(fill, A + "schemeClr").set("val", "hlink")
    rPr.insert(0, fill)
    return slide


def build(path):
    from pptx import Presentation
    from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
    from pptx.util import Emu, Pt

    shutil.copyfile(SKILL / "template.pptx", path)
    prs = Presentation(str(path))
    lst = prs.slides._sldIdLst
    for el in list(lst):
        prs.part.drop_rel(el.get(RID))
        lst.remove(el)

    # page 1: the title is regular where the brand fixes it bold
    slide = _page(prs, "This title is written regular where the brand is bold",
                  title_bold=False)
    box = slide.shapes.add_textbox(Emu(CONTENT_LEFT), Emu(BODY_TOP),
                                   Emu(9000000), Emu(4000000))
    box.name = "block_one"
    _write(box.text_frame, ["One line of ordinary content at 14 pt"],
           14, False, "dk1")

    # page 2: the table is at 11 while the rest of the content is at 14
    slide = _page(prs, "This page sets its table two points under its text")
    box = slide.shapes.add_textbox(Emu(CONTENT_LEFT), Emu(BODY_TOP),
                                   Emu(5000000), Emu(1200000))
    box.name = "block_two"
    _write(box.text_frame, ["Ordinary content on this page is 14 pt"],
           14, False, "dk1")
    frame = slide.shapes.add_table(2, 2, Emu(6200000), Emu(BODY_TOP),
                                   Emu(5000000), Emu(900000))
    frame.name = "table_small"
    table = frame.table
    table.first_row = True
    table.horz_banding = False
    cells = [["Link", "Status"], ["Phosphate", "Agreement"]]
    for ri, row in enumerate(cells):
        for ci, text in enumerate(row):
            cell = table.cell(ri, ci)
            cell.text = text
            cell.margin_left = cell.margin_right = Emu(36000)
            cell.margin_top = cell.margin_bottom = Emu(36000)
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            para = cell.text_frame.paragraphs[0]
            para.alignment = PP_ALIGN.CENTER if ri == 0 else PP_ALIGN.LEFT
            run = para.runs[0]
            run.font.size, run.font.bold, run.font.name = Pt(11), ri == 0, "Arial"
            run.font.color.theme_color = _role("lt1" if ri == 0 else "dk1")
            cell.fill.solid()
            cell.fill.fore_color.theme_color = _role("tx2" if ri == 0 else "lt1")

    cp = prs.core_properties
    cp.title = "Role type fixture"
    cp.author = "DoWellDoGood"
    cp.last_modified_by = ""
    prs.save(str(path))


def main():
    with tempfile.TemporaryDirectory() as tmp:
        deck = Path(tmp) / "roles.pptx"
        build(deck)
        out = subprocess.run([sys.executable, str(CHECK), str(deck)],
                             capture_output=True, text=True, cwd=str(REPO))
        print(out.stdout.rstrip())
        if (out.stderr or "").strip():
            print(out.stderr.rstrip(), file=sys.stderr)

        lines = [l for l in out.stdout.splitlines() if l.startswith("p")]
        weight = [l for l in lines if "type-role-weight" in l and l.startswith("p1 ")]
        mixed = [l for l in lines if "type-content-mixed" in l and l.startswith("p2 ")]

        fails = []
        if len(weight) != 1:
            fails.append("expected 1 title weight problem on page 1, got %d" % len(weight))
        elif "regular" not in weight[0] or "bold" not in weight[0]:
            fails.append("the weight problem does not name what it found and wants")
        if len(mixed) != 1:
            fails.append("expected 1 mixed content size problem on page 2, got %d" % len(mixed))
        elif not ("11 pt" in mixed[0] and "14 pt" in mixed[0]):
            fails.append("the mixed size problem does not name both sizes")
        if any("type-role" in l and l.startswith("p2 ") for l in lines):
            fails.append("page 2's type was reported and only its table is wrong")

        print()
        for line in fails:
            print("FIXTURE FAILED: %s" % line)
        print("fixture PASS" if not fails else "fixture FAIL (%d)" % len(fails))
        return 0 if not fails else 1


if __name__ == "__main__":
    sys.exit(main())
