#!/usr/bin/env python3
"""Fixture: the chart label rule of 2026-10-26, in four decks.

A data label is a NATIVE data label with the figure WRITTEN IN, so no
number on a delivered page is printed through the region settings of the
machine that opens the file. The cost is that a written label does not
follow the data, and check_deck is what carries that cost.

  right      every label written in and matching the chart's own data.
             Nothing is reported.
  stale      one data point edited and its label left behind. One
             chart-label-mismatch, naming the series, the point, what the
             label says, what the data holds and what to write.
  localised  the same chart with the figure left to a number format, which
             is what PowerPoint renders through the reader's region. One
             chart-number-localised per point.
  bare       no labels at all and the value axis shown instead. One
             chart-label-missing per point, and the axis reported too.

    python3 scripts/dev/fixture_chart_labels.py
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
CATEGORIES = ["2022", "2023", "2024"]
VALUES = (3.3, 3.2, 2.6)
LABELS = ("3.3", "3.2", "2.6")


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


def _chart(slide, values, localised, bare=False):
    """The house chart. With localised=True the figure is left to a number
    format, which is the thing the rule forbids."""
    from lxml import etree
    from pptx.chart.data import CategoryChartData
    from pptx.enum.chart import XL_CHART_TYPE, XL_LABEL_POSITION, XL_TICK_MARK
    from pptx.util import Emu, Pt
    data = CategoryChartData()
    data.categories = CATEGORIES
    data.add_series("Heat pump sales", values)
    frame = slide.shapes.add_chart(XL_CHART_TYPE.COLUMN_CLUSTERED,
                                   Emu(550863), Emu(1890000),
                                   Emu(6115050), Emu(3200000), data)
    frame.name = "chart_main"
    chart = frame.chart
    chart.has_legend = False
    chart.has_title = False
    chart.font.name = "Arial"
    chart.font.size = Pt(SIZE)
    chart.font.color.theme_color = _role("dk1")
    plot = chart.plots[0]
    if not bare:
        plot.has_data_labels = True
        labels = plot.data_labels
        labels.position = XL_LABEL_POSITION.OUTSIDE_END
        labels.font.name = "Arial"
        labels.font.size = Pt(SIZE)
        labels.font.bold = True
        labels.font.color.theme_color = _role("dk1")
    chart.value_axis.visible = bare
    chart.value_axis.has_major_gridlines = False
    axis = chart.category_axis
    axis.has_major_gridlines = False
    axis.format.line.fill.background()
    axis.major_tick_mark = XL_TICK_MARK.NONE
    axis.minor_tick_mark = XL_TICK_MARK.NONE
    ser = chart.plots[0].series[0]._element
    for old in ser.findall(C + "spPr"):
        ser.remove(old)
    spPr = etree.Element(C + "spPr")
    fill = etree.SubElement(spPr, A + "solidFill")
    etree.SubElement(fill, A + "schemeClr").set("val", "tx2")
    ser.find(C + "tx").addnext(spPr)

    if bare:
        return chart
    if localised:
        labels.number_format = "0.0"
        labels.number_format_is_linked = False
        return chart
    for point, text in zip(chart.plots[0].series[0].points, LABELS):
        label = point.data_label
        label.position = XL_LABEL_POSITION.OUTSIDE_END
        tf = label.text_frame
        tf.text = text
        run = tf.paragraphs[0].runs[0]
        run.font.name = "Arial"
        run.font.size = Pt(SIZE)
        run.font.bold = True
        run.font.color.theme_color = _role("dk1")
    return chart


def build(path, values, localised, title, bare=False):
    from pptx import Presentation
    shutil.copyfile(SKILL / "template.pptx", path)
    prs = Presentation(str(path))
    lst = prs.slides._sldIdLst
    for el in list(lst):
        prs.part.drop_rel(el.get(RID))
        lst.remove(el)
    _chart(_page(prs, title), values, localised, bare)
    cp = prs.core_properties
    cp.title = "Chart label fixture"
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

        print("-- right: every label written in and matching the data")
        deck = tmp / "right.pptx"
        build(deck, VALUES, False,
              "Every label is written in and says what the data holds")
        lines = run_check(deck)
        chart_hits = [l for l in lines if "chart-" in l]
        if chart_hits:
            fails.append("the right deck was reported: %r" % chart_hits[0][:70])

        print()
        print("-- stale: 2024 edited to 2.8, its label left at 2.6")
        deck = tmp / "stale.pptx"
        build(deck, (3.3, 3.2, 2.8), False,
              "This page had its data edited and its label left behind")
        lines = run_check(deck)
        mismatch = [l for l in lines if "chart-label-mismatch" in l]
        if len(mismatch) != 1:
            fails.append("expected 1 chart-label-mismatch, got %d" % len(mismatch))
        else:
            line = mismatch[0]
            for want in ("'2.6'", "2.8", "2024"):
                if want not in line:
                    fails.append("the mismatch line does not carry %s" % want)
        if any("chart-label-missing" in l for l in lines):
            fails.append("a written label was also called missing")

        print()
        print("-- localised: the figure left to a number format")
        deck = tmp / "localised.pptx"
        build(deck, VALUES, True,
              "This page leaves its figures to the reader's region")
        lines = run_check(deck)
        localised = [l for l in lines if "chart-number-localised" in l]
        if len(localised) != 3:
            fails.append("expected 3 chart-number-localised, one per point, "
                         "got %d" % len(localised))
        if any("chart-label-mismatch" in l for l in lines):
            fails.append("a rendered figure was called a mismatch")

        print()
        print("-- bare: no labels at all, the value axis shown instead")
        deck = tmp / "bare.pptx"
        build(deck, VALUES, False,
              "This page carries no labels and shows its value axis",
              bare=True)
        lines = run_check(deck)
        missing = [l for l in lines if "chart-label-missing" in l]
        if len(missing) != 3:
            fails.append("expected 3 chart-label-missing, one per point, "
                         "got %d" % len(missing))
        axis = [l for l in lines if "chart-number-localised" in l
                and "value axis" in l]
        if len(axis) != 1:
            fails.append("expected the shown value axis to be reported once, "
                         "got %d" % len(axis))

    print()
    for line in fails:
        print("FIXTURE FAILED: %s" % line)
    print("fixture PASS" if not fails else "fixture FAIL (%d)" % len(fails))
    return 0 if not fails else 1


if __name__ == "__main__":
    sys.exit(main())
