#!/usr/bin/env python3
"""Fixture: a line carries a label at each end, and nowhere it need not.

Owner's ruling of 2026-10-26 (`charts.md`): a column, bar or waterfall
labels every point, and a line labels the first point, the last point and
any point the page talks about in words. The check knows the chart's own
type, so these two decks are the same eight point line twice:

  ends     the first and last points labelled, the six between bare.
           Nothing is reported.
  start    only the first point labelled. One chart-label-missing, on the
           last point, saying a line carries a label at each end.

A middle label is never reported, because the words that asked for it sit
in the page's text and the check cannot read an argument.

The same three cases run again over a second series whose values never
coincide with a point number and whose high and low both sit AWAY from the
ends (12.5, 9.8, 15.2, 11.0, 13.7, 10.4, 14.1, 16.3: the low is point 2 and
the high is point 8). It holds the check to reading the ENDS of the line,
which are its first and last point, and never the smallest and largest
value. Its high happens to sit ON the last point, so labelling the high
and the low leaves only the first end reported; a fourth case labels two
genuine middle points and both ends are reported. A check that sorted the
values would read points 2 and 8 as the ends and report nothing at all.

    python3 scripts/dev/fixture_line_labels.py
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
C = "{http://schemas.openxmlformats.org/drawingml/2006/chart}"
P = "{http://schemas.openxmlformats.org/presentationml/2006/main}"
RID = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"

SIZE = 14
CATS = ["2017", "2018", "2019", "2020", "2021", "2022", "2023", "2024"]
VALUES = (4.1, 4.4, 4.9, 5.2, 4.8, 6.1, 6.6, 7.0)
# A second series on purpose unlike the first: no value equals its own point
# number, and the low (point 2) and the high (point 8) are both away from
# the ends. A check that sorted the VALUES instead of the point numbers
# would call points 2 and 8 the ends and pass the wrong page.
SPREAD = (12.5, 9.8, 15.2, 11.0, 13.7, 10.4, 14.1, 16.3)
FMT = "%.1f"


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
    return slide


def _line(slide, marked, values=VALUES):
    """The recipe of `recipes.md` section 6c: a label on the points named
    in `marked` and nothing turned on anywhere else."""
    from lxml import etree
    from pptx.chart.data import CategoryChartData
    from pptx.enum.chart import XL_CHART_TYPE, XL_LABEL_POSITION, XL_TICK_MARK
    from pptx.util import Emu, Pt
    data = CategoryChartData()
    data.categories = CATS
    data.add_series("Installed base", values)
    frame = slide.shapes.add_chart(XL_CHART_TYPE.LINE, Emu(550863),
                                   Emu(1890000), Emu(8000000), Emu(3200000),
                                   data)
    frame.name = "chart_main"
    chart = frame.chart
    chart.has_legend = False
    chart.has_title = False
    chart.font.name = "Arial"
    chart.font.size = Pt(SIZE)
    chart.font.color.theme_color = _role("dk1")
    chart.value_axis.visible = False
    chart.value_axis.has_major_gridlines = False
    axis = chart.category_axis
    axis.has_major_gridlines = False
    axis.major_tick_mark = XL_TICK_MARK.NONE
    axis.minor_tick_mark = XL_TICK_MARK.NONE

    series = chart.plots[0].series[0]
    for idx in marked:
        label = series.points[idx].data_label
        label.position = XL_LABEL_POSITION.ABOVE
        tf = label.text_frame
        tf.text = FMT % values[idx]
        run = tf.paragraphs[0].runs[0]
        run.font.name = "Arial"
        run.font.size = Pt(SIZE)
        run.font.bold = True
        run.font.color.theme_color = _role("dk1")

    ser = series._element
    for old in ser.findall(C + "spPr"):
        ser.remove(old)
    spPr = etree.Element(C + "spPr")
    ln = etree.SubElement(spPr, A + "ln")
    ln.set("w", "28575")
    fill = etree.SubElement(ln, A + "solidFill")
    etree.SubElement(fill, A + "schemeClr").set("val", "tx2")
    ser.find(C + "tx").addnext(spPr)
    return chart


def build(path, marked, title, values=VALUES):
    from pptx import Presentation
    shutil.copyfile(SKILL / "template.pptx", path)
    prs = Presentation(str(path))
    lst = prs.slides._sldIdLst
    for el in list(lst):
        prs.part.drop_rel(el.get(RID))
        lst.remove(el)
    _line(_page(prs, title), marked, values)
    cp = prs.core_properties
    cp.title = "Line label fixture"
    cp.author = "DoWellDoGood"
    cp.last_modified_by = ""
    prs.save(str(path))


def run_check(path):
    out = subprocess.run([sys.executable, str(CHECK), str(path)],
                         capture_output=True, text=True, cwd=str(REPO))
    print(out.stdout.rstrip())
    if (out.stderr or "").strip():
        print(out.stderr.rstrip(), file=sys.stderr)
    return [l for l in out.stdout.splitlines() if l.startswith("p")]


def main():
    fails = []
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)

        print("-- ends: eight points, the first and the last labelled")
        deck = tmp / "ends.pptx"
        build(deck, [0, len(VALUES) - 1],
              "An eight point line carries a label at each end")
        lines = run_check(deck)
        hits = [l for l in lines if "chart-" in l]
        if hits:
            fails.append("the two ended line was reported: %r" % hits[0][:80])

        print()
        print("-- start: only the first point labelled")
        deck = tmp / "start.pptx"
        build(deck, [0], "This line labels its first point and stops there")
        lines = run_check(deck)
        missing = [l for l in lines if "chart-label-missing" in l]
        if len(missing) != 1:
            fails.append("expected 1 chart-label-missing for the last point, "
                         "got %d" % len(missing))
        else:
            line = missing[0]
            if "2024" not in line:
                fails.append("the problem does not name the last point")
            if "each end" not in line:
                fails.append("the problem does not say a line carries a "
                             "label at each end")
        if any("chart-number-localised" in l for l in lines):
            fails.append("a bare middle point was called a rendered figure")

        low = min(range(len(SPREAD)), key=lambda i: SPREAD[i])
        high = max(range(len(SPREAD)), key=lambda i: SPREAD[i])

        print()
        print("-- spread ends: values away from the ends, the two ends "
              "labelled")
        deck = tmp / "spread_ends.pptx"
        build(deck, [0, len(SPREAD) - 1],
              "A line whose high and low sit away from its ends",
              values=SPREAD)
        lines = run_check(deck)
        hits = [l for l in lines if "chart-" in l]
        if hits:
            fails.append("the two ended spread line was reported: %r"
                         % hits[0][:80])

        print()
        print("-- spread start: only the first point labelled")
        deck = tmp / "spread_start.pptx"
        build(deck, [0], "A spread line labelling its first point only",
              values=SPREAD)
        lines = run_check(deck)
        missing = [l for l in lines if "chart-label-missing" in l]
        if len(missing) != 1:
            fails.append("spread start: expected 1 chart-label-missing, got "
                         "%d" % len(missing))
        elif CATS[-1] not in missing[0]:
            fails.append("spread start: the problem does not name %s"
                         % CATS[-1])

        print()
        print("-- spread extremes: only the high and the low labelled, which "
              "are points %d and %d" % (low + 1, high + 1))
        deck = tmp / "spread_extremes.pptx"
        build(deck, sorted({low, high}),
              "A spread line labelling its high and its low", values=SPREAD)
        lines = run_check(deck)
        missing = [l for l in lines if "chart-label-missing" in l]
        want = [CATS[i] for i in (0, len(SPREAD) - 1) if i not in (low, high)]
        if len(missing) != len(want):
            fails.append("spread extremes: expected %d chart-label-missing "
                         "(%s), got %d" % (len(want), ", ".join(want),
                                           len(missing)))
        else:
            for cat in want:
                if not any(cat in l for l in missing):
                    fails.append("spread extremes: %s was not reported" % cat)
        for i in (low, high):
            if i not in (0, len(SPREAD) - 1) and any(CATS[i] in l for l in missing):
                fails.append("spread extremes: %s is a labelled middle point "
                             "and was reported" % CATS[i])

        print()
        print("-- spread middles: two middle points labelled and neither end")
        deck = tmp / "spread_middles.pptx"
        build(deck, [low, 4],
              "A spread line labelling two middle points and neither end",
              values=SPREAD)
        lines = run_check(deck)
        missing = [l for l in lines if "chart-label-missing" in l]
        if len(missing) != 2:
            fails.append("spread middles: expected both ends reported, got "
                         "%d" % len(missing))
        else:
            for cat in (CATS[0], CATS[-1]):
                if not any(cat in l for l in missing):
                    fails.append("spread middles: %s was not reported" % cat)

    print()
    for line in fails:
        print("FIXTURE FAILED: %s" % line)
    print("fixture PASS" if not fails else "fixture FAIL (%d)" % len(fails))
    return 0 if not fails else 1


if __name__ == "__main__":
    sys.exit(main())
