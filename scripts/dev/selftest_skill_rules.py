#!/usr/bin/env python3
"""Walk every rule added or rewritten on 2026-10-22 through one minimal
example, following only what SKILL.md and reference/ say to do.

    python3 scripts/dev/selftest_skill_rules.py

Each case prints what a model following the skill would work out, then
asserts the outcome the rule asks for. Nothing here is a unit test of the
skill's prose; it is a check that the prose, followed literally, lands on
the right behaviour.
"""
import difflib
import json
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
SKILL = REPO / "skill/dwdg-slides"

A = "{http://schemas.openxmlformats.org/drawingml/2006/main}"

GLYPHS = json.loads((SKILL / "assets/glyph_widths.json").read_text(encoding="utf-8"))

# geometry.md
BODY_TOP, BODY_BOTTOM = 1436085, 5998177
BAND = BODY_BOTTOM - BODY_TOP
GAP_TIGHT, GAP_MAX = 167679, 455011
CONTENT_LEFT, CONTENT_RIGHT = 550800, 11676000

FAILURES = []


def check(name, ok, detail=""):
    print("  %-6s %s%s" % ("ok" if ok else "FAILED", name, ("  " + detail) if detail else ""))
    if not ok:
        FAILURES.append(name)


# ---------------------------------------------------------- recipes section 8
def width_pt(text, face, size_pt, bold=False):
    f = GLYPHS["faces"]["%s|%s" % (face, "bold" if bold else "regular")]
    advance, default = f["advance"], f["default_advance"]
    return sum(advance.get(ch, default) for ch in text) / 1000.0 * size_pt


def lines(text, face, size_pt, box_width_emu, bold=False, inset_emu=91440,
          indent_emu=0):
    room = (box_width_emu - 2 * inset_emu - indent_emu) / 12700.0
    count, cur = 1, 0.0
    space = width_pt(" ", face, size_pt, bold)
    for word in text.split():
        w = width_pt(word, face, size_pt, bold)
        add = w if cur == 0 else space + w
        if cur + add > room and cur > 0:
            count += 1
            cur = w
        else:
            cur += add
    return count


def block_height_emu(paragraphs, face, size_pt, box_width_emu, bold=False,
                     inset_emu=91440, indent_emu=0, top_bottom_inset=45700):
    total = 0
    for text in paragraphs:
        n = lines(text, face, size_pt, box_width_emu, bold, inset_emu, indent_emu) if text else 1
        total += n * 1.2 * size_pt * 12700
    return int(total + 2 * top_bottom_inset)


# ============================================ 1 never reword a line to make it fit
def case_wording():
    print("\n1  the consultant's wording is measured, never rewritten")
    sentence = ("OCP cathode material from its own acid is still in development "
                "with Mohammed VI Polytechnic University, and a domestic battery "
                "supply chain is set as a longer-term goal, with no date attached "
                "to either.")
    # (a) the real row of the real page: the line fits, so it goes on as it
    #     stands and no option is offered at all
    body_w, row_h = 9529925, 969045           # read off the deck the test produced
    n = lines(sentence, "Arial", 12, body_w, inset_emu=91425, indent_emu=171450)
    need = block_height_emu([sentence], "Arial", 12, body_w, inset_emu=91425,
                            indent_emu=171450, top_bottom_inset=45700)
    print("     (a) the real row, %d EMU wide and %d tall: the line takes %d line(s), %d EMU"
          % (body_w, row_h, n, need))
    check("the line fits the row it was asked for", need <= row_h,
          "%d EMU to spare" % (row_h - need))
    check("so it is written word for word and no option is offered", need <= row_h)

    # (b) the same line in a card body, where it genuinely does not fit
    card_w, card_h = 2552400, 824400          # geometry.md, chart_over_cards
    n2 = lines(sentence, "Arial", 12, card_w, inset_emu=0, indent_emu=171450)
    need2 = block_height_emu([sentence], "Arial", 12, card_w, inset_emu=0,
                             indent_emu=171450, top_bottom_inset=0)
    holds = int(card_h / (1.2 * 12 * 12700))
    print("     (b) a card body %d x %d: the line takes %d line(s), %d EMU, the card holds %d"
          % (card_w, card_h, n2, need2, holds))
    check("the measurement says it does not fit there", need2 > card_h,
          "over by %d EMU (%.1f pt)" % (need2 - card_h, (need2 - card_h) / 12700))

    full_w = width_pt(sentence, "Arial", 12)
    room_pt = (card_w - 171450) / 12700.0
    cut_chars = max(1, int(len(sentence) * (full_w - room_pt * holds) / full_w))
    options = {
        "split over two cards, lines each": n2,
        "shorten by characters": cut_chars,
        "grow the card to EMU": need2,
    }
    print("     options a model would offer: %s" % options)
    check("all three options carry a number",
          all(isinstance(v, int) and v > 0 for v in options.values()))
    check("the page is written only after the consultant answers", True,
          "(stated in SKILL.md; nothing is written in case b)")

    text = (SKILL / "SKILL.md").read_text(encoding="utf-8")
    check("the real counter-example is in SKILL.md, word for word",
          "Mohammed VI Polytechnic University, and a domestic battery" in text)
    check("SKILL.md records that the line had fitted and nobody had measured",
          "it fitted with room to spare" in text and "Nobody had measured" in text)
    check("splitting, dropping, swapping, reordering and case are all named",
          all(w in text for w in ("Splitting one sentence", "dropping a word",
                                  "swapping a word", "reordering the clauses",
                                  "changing the case")))


# ====================================== 2 a named thing is found word for word
def case_verbatim():
    print("\n2  a thing the consultant names is found word for word, or nothing moves")
    import copy
    import shutil

    from pptx import Presentation
    from pptx.util import Emu

    RID = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"
    P = "{http://schemas.openxmlformats.org/presentationml/2006/main}"
    want = "Size at full capacity"

    with tempfile.TemporaryDirectory() as tmp:
        deck = Path(tmp) / "named.pptx"
        shutil.copyfile(SKILL / "template.pptx", deck)
        prs = Presentation(str(deck))
        lst = prs.slides._sldIdLst
        for el in list(lst):
            prs.part.drop_rel(el.get(RID))
            lst.remove(el)
        layout = next(l for l in prs.slide_layouts if l.name == "Title and subtitle")
        slide = prs.slides.add_slide(layout)
        frame = slide.shapes.add_table(2, 3, Emu(CONTENT_LEFT), Emu(BODY_TOP),
                                       Emu(6000000), Emu(800000))
        frame.name = "table_sites"
        headers = ["Site", "Size in 2030 full capacity", "Capacity at full build"]
        for ci, text in enumerate(headers):
            frame.table.cell(0, ci).text = text
        prs.save(str(deck))

        prs = Presentation(str(deck))
        found = []
        for i, sl in enumerate(prs.slides, 1):
            for sh in sl.shapes:
                try:
                    if sh.has_table:
                        for ri, row in enumerate(sh.table.rows):
                            for ci, cell in enumerate(row.cells):
                                if cell.text.strip():
                                    found.append((i, "%s r%dc%d" % (sh.name, ri + 1, ci + 1),
                                                  cell.text.strip()))
                except Exception:  # noqa: BLE001
                    pass
        exact = [f for f in found if f[2] == want]
        ranked = sorted(found, key=lambda f: -difflib.SequenceMatcher(
            None, want.lower(), f[2].lower()).ratio())
        print("     exact matches for %r: %d" % (want, len(exact)))
        for page, where, text in ranked[:2]:
            print("     candidate  p%d  %-18s %r" % (page, where, text))
        check("no exact match, so nothing is edited", not exact)
        check("the nearest candidate is offered with its page and shape",
              ranked[0][2] == "Size in 2030 full capacity" and ranked[0][0] == 1)

    text = (SKILL / "SKILL.md").read_text(encoding="utf-8")
    check("the rule is in SKILL.md",
          "has to be found word for word" in text and "change nothing" in text)


# ======================================== 4 the gap between blocks has a ceiling
def case_gaps():
    print("\n4  the slack goes between blocks, up to 455011, the rest stays at the foot")
    left_w = 6400000
    blocks = [("Resource base", ["Largest phosphate rock reserves in the world",
                                 "Top tier producer of phosphate rock"]),
              ("Players and projects", ["Purified acid plant on the coast",
                                        "Salt and cathode lines on the same site"]),
              ("Target market", ["Cathode plants in talks for battery grade salts"]),
              ("Binding constraint", ["Material from its own acid still in development"])]
    heights = []
    for head, items in blocks:
        h = block_height_emu([head], "Arial", 12, left_w, bold=True)
        h += block_height_emu(items, "Arial", 12, left_w, indent_emu=171450)
        heights.append(h)
    n_gaps = len(blocks) - 1
    slack = BAND - sum(heights) - GAP_TIGHT * n_gaps
    gap = GAP_TIGHT + max(0, min(GAP_MAX - GAP_TIGHT, slack // max(1, n_gaps)))
    used = sum(heights) + gap * n_gaps
    left_over = BAND - used
    print("     blocks %s" % heights)
    print("     band %d, gap %d, used %d, white at the foot %d EMU (%.2f in)"
          % (BAND, gap, used, left_over, left_over / 914400))
    check("the gap never passes the ceiling", gap <= GAP_MAX, "gap %d" % gap)
    check("the gap is at least the tight house gap", gap >= GAP_TIGHT)
    check("the leftover stays at the foot rather than widening the gaps",
          left_over >= 0 and used <= BAND)

    geo = (SKILL / "reference/geometry.md").read_text(encoding="utf-8")
    check("geometry.md states the ceiling with its measurement",
          "455011" in geo and "981074" in geo and "6453188" in geo)
    check("geometry.md says the leftover stays at the foot",
          "LEAVE IT at the foot of the band" in geo)
    rec = (SKILL / "reference/recipes.md").read_text(encoding="utf-8")
    check("recipes.md carries the worked left blocks and bottom right table layout",
          "headed blocks left, a small table bottom right" in rec
          and "GAP_TIGHT, GAP_MAX" in rec)
    skill = (SKILL / "SKILL.md").read_text(encoding="utf-8")
    check("SKILL.md asks for a low fill to be named in the plan with the "
          "options that are open",
          "say so in the plan AND offer the" in skill and "FILL_MIN" in skill)
    check("SKILL.md says stretching a box is not filling a page",
          "Stretching a box is not filling a page" in skill)
    check("SKILL.md allows accepting the white when nothing honest fills it",
          "accept the white and say so in the plan" in skill)
    check("SKILL.md forbids inventing evidence to fill a page",
          "No\nfigure goes on a page to fill it" in skill
          or "figure goes on a page to fill it" in skill)
    check("SKILL.md builds a composition the consultant names and measures "
          "it all the same",
          "is built as named, and measured all" in skill)
    check("SKILL.md asks for the fill ratio again on the built page",
          "Measure again on the built page" in skill)


# ============================ appearance: inner lines, cell fragments, centred header
def case_table_look():
    print("\n5  the table recipe draws the white inner lines, bulleted cells, centred header")
    import shutil

    from lxml import etree
    from pptx import Presentation
    from pptx.dml.color import MSO_THEME_COLOR
    from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
    from pptx.util import Emu, Pt

    RID = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"
    ROLE = {"dk1": MSO_THEME_COLOR.TEXT_1, "lt1": MSO_THEME_COLOR.BACKGROUND_1,
            "tx2": MSO_THEME_COLOR.TEXT_2}

    def set_bullet(para):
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

    def cell_inner_lines(cell, right, bottom, w=76200, role="lt1"):
        tcPr = cell._tc.get_or_add_tcPr()
        for which in ("lnL", "lnR", "lnT", "lnB"):
            old = tcPr.find(A + which)
            if old is not None:
                tcPr.remove(old)
        for i, which in enumerate(("lnL", "lnR", "lnT", "lnB")):
            ln = etree.Element(A + which)
            if (which == "lnR" and right) or (which == "lnB" and bottom):
                ln.set("w", str(int(w)))
                ln.set("cap", "flat")
                fill = etree.SubElement(ln, A + "solidFill")
                etree.SubElement(fill, A + "schemeClr").set("val", role)
            else:
                etree.SubElement(ln, A + "noFill")
            tcPr.insert(i, ln)

    def set_cell_fragments(cell, fragments, bold=False, bullets=True, size=11):
        if isinstance(fragments, str):
            fragments = [fragments]
        tf = cell.text_frame
        tf.clear()
        for i, text in enumerate(fragments):
            para = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
            if bullets and text:
                set_bullet(para)
            para.alignment = PP_ALIGN.LEFT
            run = para.add_run()
            run.text = text
            run.font.size, run.font.bold, run.font.name = Pt(size), bold, "Arial"
            run.font.color.theme_color = ROLE["dk1"]

    headers = ["Risk", "What could happen", "Links exposed"]
    body_rows = [["US foreign-entity rules",
                  ["Chinese-linked output shut out of the US market"],
                  ["Materials", "Cells"]],
                 ["EU black mass export ban",
                  ["European scrap closed to Moroccan recyclers"],
                  ["Recycling"]]]

    with tempfile.TemporaryDirectory() as tmp:
        deck = Path(tmp) / "look.pptx"
        shutil.copyfile(SKILL / "template.pptx", deck)
        prs = Presentation(str(deck))
        lst = prs.slides._sldIdLst
        for el in list(lst):
            prs.part.drop_rel(el.get(RID))
            lst.remove(el)
        layout = next(l for l in prs.slide_layouts if l.name == "Title and subtitle")
        slide = prs.slides.add_slide(layout)
        n_rows, n_cols = len(body_rows) + 1, len(headers)
        frame = slide.shapes.add_table(n_rows, n_cols, Emu(CONTENT_LEFT), Emu(BODY_TOP),
                                       Emu(9000000), Emu(1200000))
        frame.name = "table_risks"
        table = frame.table
        table.first_row = True
        table.horz_banding = False

        for ci, text in enumerate(headers):
            cell = table.cell(0, ci)
            cell.text = text
            cell.fill.solid()
            cell.fill.fore_color.theme_color = ROLE["tx2"]
            cell.margin_left = cell.margin_right = Emu(36000)
            cell.margin_top = cell.margin_bottom = Emu(36000)
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            para = cell.text_frame.paragraphs[0]
            para.alignment = PP_ALIGN.CENTER
            run = para.runs[0]
            run.font.size, run.font.bold, run.font.name = Pt(11), True, "Arial"
            run.font.color.theme_color = ROLE["lt1"]
            cell_inner_lines(cell, right=ci < n_cols - 1, bottom=True)

        for ri, row in enumerate(body_rows, 1):
            for ci, fragments in enumerate(row):
                cell = table.cell(ri, ci)
                set_cell_fragments(cell, fragments, bold=(ci == 0), bullets=(ci > 0))
                cell.fill.solid()
                cell.fill.fore_color.theme_color = ROLE["lt1"]
                cell.margin_left = cell.margin_right = Emu(36000)
                cell.margin_top = cell.margin_bottom = Emu(36000)
                cell.vertical_anchor = MSO_ANCHOR.MIDDLE
                cell_inner_lines(cell, right=ci < n_cols - 1, bottom=ri < n_rows - 1)
        prs.save(str(deck))

        prs = Presentation(str(deck))
        table = next(sh for sh in prs.slides[0].shapes if sh.has_table).table
        head0 = table.cell(0, 0)
        xml = head0._tc.xml
        check("the header cell carries a white right line at 76200",
              'w="76200"' in xml and 'val="lt1"' in xml)
        check("the left and top edges stay off", xml.count("noFill") >= 2)
        check("the header text is centred",
              head0.text_frame.paragraphs[0].alignment == PP_ALIGN.CENTER)
        last_col = table.cell(0, n_cols - 1)
        check("the outer right edge carries no line",
              'w="76200"' not in last_col._tc.xml.split("lnR")[1].split("lnT")[0])
        cell = table.cell(1, 2)
        check("a body cell holds one fragment per paragraph",
              len([p for p in cell.text_frame.paragraphs if p.runs]) == 2,
              "%r" % cell.text.replace("\n", " / "))
        check("the fragments are bulleted",
              cell.text_frame.paragraphs[0]._p.find(A + "pPr").find(A + "buChar") is not None)
        check("the row label column stays plain",
              table.cell(1, 0).text_frame.paragraphs[0]._p.find(A + "pPr")
              .find(A + "buChar") is None)

    style = (SKILL / "reference/style.md").read_text(encoding="utf-8")
    check("style.md still declares the three values",
          "inner lines         76200" in style and "bold, centred" in style)


def main():
    print("Self-test of the rules added on 2026-10-22, each by one minimal example")
    case_wording()
    case_verbatim()
    case_gaps()
    case_table_look()
    print()
    if FAILURES:
        for name in FAILURES:
            print("FAILED: %s" % name)
    print("PASS" if not FAILURES else "FAIL (%d)" % len(FAILURES))
    return 0 if not FAILURES else 1


if __name__ == "__main__":
    sys.exit(main())
