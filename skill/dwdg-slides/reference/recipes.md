# python-pptx recipes

Every snippet here was run against `template.pptx` and the page it produced
was exported through PowerPoint and looked at. Copy them, change the
numbers, and keep the shape names: the names are how `check_deck.py` and the
next session find the parts of a page.

Imports used throughout:

```python
import copy, re, shutil
from lxml import etree
from pptx import Presentation
from pptx.chart.data import CategoryChartData
from pptx.dml.color import MSO_THEME_COLOR
from pptx.enum.chart import XL_CHART_TYPE, XL_LABEL_POSITION, XL_TICK_MARK
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Emu, Pt

A = "{http://schemas.openxmlformats.org/drawingml/2006/main}"
C = "{http://schemas.openxmlformats.org/drawingml/2006/chart}"
RID = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"

# one entry per theme role, writing the role the house writes: lt1 stays
# lt1 and dk1 stays dk1. BACKGROUND_1 and TEXT_1 resolve to the same colours
# through the master's clrMap, so a page written with them LOOKS right and
# reads differently in the file from every page the house has ever made.
ROLE = {"tx1": MSO_THEME_COLOR.TEXT_1, "tx2": MSO_THEME_COLOR.TEXT_2,
        "bg1": MSO_THEME_COLOR.BACKGROUND_1, "bg2": MSO_THEME_COLOR.BACKGROUND_2,
        "dk1": MSO_THEME_COLOR.DARK_1, "dk2": MSO_THEME_COLOR.DARK_2,
        "lt1": MSO_THEME_COLOR.LIGHT_1, "lt2": MSO_THEME_COLOR.LIGHT_2,
        "accent1": MSO_THEME_COLOR.ACCENT_1, "accent2": MSO_THEME_COLOR.ACCENT_2,
        "accent3": MSO_THEME_COLOR.ACCENT_3, "accent4": MSO_THEME_COLOR.ACCENT_4,
        "accent5": MSO_THEME_COLOR.ACCENT_5, "accent6": MSO_THEME_COLOR.ACCENT_6}

# the declared sizes, which never move (style.md)
PT_TITLE, PT_SUBHEAD, PT_HEADER, PT_UNIT_LINE = 22, 14, 14, 12
PT_FOOTNOTE, PT_LEGEND, PT_SIDEBAR, PT_STATEMENT = 8, 8, 12, 22
# the content band
PT_MIN, PT_MAX = 11, 14
```

## 0. Never rely on inheritance

Every run this skill writes sets its typeface, its size, its weight and its
colour role EXPLICITLY. A run that leaves one of them out takes it from the
layout, the master and the theme of whatever file it ends up in, and the
file it ends up in is often a consultant's own deck with its own master. A
page that looked right in the template then changes weight or face when it
is pasted somewhere else.

    run.font.name = "Arial"                       # always
    run.font.size = Pt(size)                      # always
    run.font.bold = True                          # always, True or False
    run.font.color.theme_color = ROLE["dk1"]      # always, a role

`False` is a value and `None` is not: write `run.font.bold = False` for
regular text, so the file says so.

## 1. Start a deck

Copy the template, empty it, take the status chip off every layout, and set
the file properties. Do this once per deck.

```python
def new_deck(template, out, title):
    shutil.copyfile(template, out)
    prs = Presentation(out)
    lst = prs.slides._sldIdLst
    for el in list(lst):                      # the twelve example pages go
        prs.part.drop_rel(el.get(RID))
        lst.remove(el)
    for layout in prs.slide_layouts:          # the "Preliminary" chip goes
        for shape in list(layout.shapes):
            if shape.has_text_frame and shape.text_frame.text.strip().lower() \
                    in ("preliminary", "draft", "final"):
                shape._element.getparent().remove(shape._element)
    cp = prs.core_properties
    cp.title = title
    cp.author = "DoWellDoGood"
    cp.last_modified_by = ""
    cp.keywords = ""
    cp.subject = ""
    cp.category = ""
    prs.save(out)
    return out
```

## 2. Add a page

`add_slide` leaves the slide number placeholder behind, so copy it from the
layout. Drop the big content placeholder when the page draws its own shapes.

```python
def add_page(prs, layout_name="Title and subtitle"):
    layout = next(l for l in prs.slide_layouts if l.name == layout_name)
    slide = prs.slides.add_slide(layout)
    src = next((p for p in layout.placeholders
                if "SLIDE_NUMBER" in str(p.placeholder_format.type)), None)
    if src is not None:
        el = copy.deepcopy(src._element)
        P = "{http://schemas.openxmlformats.org/presentationml/2006/main}"
        used = [int(s._element.find(".//" + P + "cNvPr").get("id")) for s in slide.shapes]
        el.find(".//" + P + "cNvPr").set("id", str(max(used + [1]) + 1))
        slide.shapes._spTree.append(el)
    return slide


def drop_placeholder(slide, idx):
    for ph in list(slide.placeholders):
        if ph.placeholder_format.idx == idx:
            ph._element.getparent().remove(ph._element)
```

The layouts you will use, and their placeholder indexes:

    Title and subtitle   0 title, 1 the full body box (usually dropped),
                         18 the footnote, 19 the subhead
    Cover                0 title, 1 subtitle, 13 the date or document type,
                         11 a picture placeholder for a client logo
    Contrast 4           0 the part name, 3 the statement across the top,
                         4 the body box, 18 the footnote

Drop every placeholder the page does not fill, including the subhead on a
page that has none: an empty placeholder stays in the file, shows its prompt
text in the editor, and counts as a shape for the overlap check.

## 3. Text

`align` matters: python-pptx centres the text of an AUTOSHAPE unless you set
it, so a row label comes out centred when the house left aligns it. Pass
`PP_ALIGN.LEFT` for a row label and a body box, `PP_ALIGN.CENTER` for a card
head and a locator strip cell.

```python
def set_text(shape, paragraphs, size, bold=False, color="dk1",
             font="Arial", bullets=False, align=PP_ALIGN.LEFT):
    """`size` has no default on purpose: every caller states it, either a
    declared size or the page's content size."""
    tf = shape.text_frame
    tf.word_wrap = True
    tf.clear()
    for i, text in enumerate(paragraphs):
        para = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        if bullets and text:          # an empty gap paragraph takes no bullet
            set_bullet(para)
        if align is not None:
            para.alignment = align
        run = para.add_run()
        run.text = text
        run.font.size = Pt(size)
        run.font.bold = bold
        run.font.name = font
        run.font.color.theme_color = ROLE[color]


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
```

Title and subhead, with the names the rest of the house uses:

```python
slide = add_page(prs)
drop_placeholder(slide, 1)
title = slide.shapes.title
title.name = "slot_title"
set_text(title, ["The conclusion of the page in one sentence"],
         size=PT_TITLE, bold=True, color="tx2", font="Trebuchet MS")

sub = next(p for p in slide.placeholders if p.placeholder_format.idx == 19)
sub.name = "slot_subhead"
set_text(sub, ["Object and its dimension (unit)"], size=PT_SUBHEAD,
         bold=True, color="tx1")
```

## 4. A row label and its body

```python
label = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE,
                               Emu(605873), Emu(top), Emu(1403400), Emu(height))
label.name = "slot_label_1"
label.line.fill.background()
label.shadow.inherit = False
label.fill.solid()
label.fill.fore_color.theme_color = ROLE["tx2"]
label.text_frame.vertical_anchor = MSO_ANCHOR.MIDDLE
label.text_frame.margin_left = label.text_frame.margin_right = Emu(91425)
label.text_frame.margin_top = label.text_frame.margin_bottom = Emu(45700)
set_text(label, ["Row label"], size=SIZE, bold=True, color="lt1",
         align=PP_ALIGN.LEFT)        # SIZE is the page's content size
for para in label.text_frame.paragraphs:
    para.line_spacing = 0.9          # style.md: the label sets 90 percent

body = slide.shapes.add_textbox(Emu(2146075), Emu(top), Emu(7786500), Emu(height))
body.name = "slot_body_1"
body.text_frame.vertical_anchor = MSO_ANCHOR.MIDDLE
body.text_frame.margin_left = body.text_frame.margin_right = Emu(91425)
body.text_frame.margin_top = body.text_frame.margin_bottom = Emu(45700)
set_text(body, ["First fragment", "Second fragment"], size=SIZE,
         bullets=True, color="dk1")
```

The insets are 91425 and 45700 on BOTH boxes, and the label carries 90
percent line spacing. python-pptx writes neither on its own, and a label
left at the defaults sits a visible step away from the body beside it.

Size each row to its own text (count the lines with the width table, section
8), then share the leftover height out so the stack ends on 5998177, the
remainder going to the last row. The gap between rows is 167679.

## 5. A native table

Turn the banding off and fill the cells yourself; the default table style
bands the rows in colours that are not the house's.

`SIZE` below is the page's content size, the same one every other content
block on the page uses. A table is NOT a small-print element: the house sets
its header and its cells at the page's size, and a table written at a fixed
11 on a page whose other blocks are at 14 reads as a footnote.

Work the heights out before you build: for each row, the tallest cell at the
column's own width decides the row, and the leftover height of the body band
is shared out over the body rows so the table ends on 5998177. A table of
two or three rows stays at content height and something else sits beside it.

```python
frame = slide.shapes.add_table(rows, cols, Emu(x), Emu(y), Emu(cx), Emu(cy))
frame.name = "table_risks"
table = frame.table
table.first_row = True
table.horz_banding = False
for i, w in enumerate(col_widths):
    table.columns[i].width = Emu(w)
for i, h in enumerate(row_heights):
    table.rows[i].height = Emu(h)

n_rows, n_cols = len(body_rows) + 1, len(headers)

for ci, text in enumerate(headers):
    cell = table.cell(0, ci)
    cell.text = text
    cell.fill.solid()
    cell.fill.fore_color.theme_color = ROLE["tx2"]
    cell.margin_left = cell.margin_right = Emu(36000)
    cell.margin_top = cell.margin_bottom = Emu(36000)
    cell.vertical_anchor = MSO_ANCHOR.MIDDLE
    para = cell.text_frame.paragraphs[0]
    para.alignment = PP_ALIGN.CENTER          # the header row is centred
    run = para.runs[0]
    # (the header of a figure column is centred like every other header)
    run.font.size, run.font.bold, run.font.name = Pt(SIZE), True, "Arial"
    run.font.color.theme_color = ROLE["lt1"]
    cell_inner_lines(cell, right=ci < n_cols - 1, bottom=True)

numeric = [is_number_column(body_rows, ci) for ci in range(n_cols)]

for ri, row in enumerate(body_rows, 1):
    for ci, fragments in enumerate(row):
        cell = table.cell(ri, ci)
        # one fragment, no bullet; two or more, one each. A column of
        # figures is centred, header and cells together
        set_cell_fragments(cell, fragments, SIZE, bold=(ci == 0),
                           centre=numeric[ci])
        cell.fill.solid()
        cell.fill.fore_color.theme_color = ROLE["lt1"]
        cell.margin_left = cell.margin_right = Emu(36000)
        cell.margin_top = cell.margin_bottom = Emu(36000)
        cell.vertical_anchor = MSO_ANCHOR.MIDDLE
        cell_inner_lines(cell, right=ci < n_cols - 1, bottom=ri < n_rows - 1)
```

**The white inner lines** are what makes the cells read as blocks. Only the
right and bottom edges carry one, and only where the cell has a neighbour,
so the outer frame of the table stays open. python-pptx has no API for
these, and the line elements have to sit at the head of `tcPr` in schema
order (`lnL`, `lnR`, `lnT`, `lnB`), before the fill:

```python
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
```

**Fragments in a cell**, bulleted, one per line. `cell.text = "..."` writes
one plain paragraph, which is right for a row label and wrong for a cell
that carries two or three fragments:

```python
FIGURE = re.compile(r"^[+-]?[\d\u00a0 ,.]*\d\s*(%|pt|bn|M|k|Mt|kt|GWh|MWh|"
                    r"kWh|TWh|km|m2)?$")


def is_number_column(body_rows, ci):
    """True when every body cell of this column is a figure."""
    cells = [row[ci] for row in body_rows if ci < len(row)]
    flat = []
    for cell in cells:
        flat += [cell] if isinstance(cell, str) else list(cell)
    return bool(flat) and all(FIGURE.match(str(x).strip()) for x in flat)


def set_cell_fragments(cell, fragments, size, bold=False, centre=False):
    """One fragment per line. A cell holding ONE fragment carries no bullet:
    a bullet in front of a single value is a list of one."""
    if isinstance(fragments, str):
        fragments = [fragments]
    fragments = [f for f in fragments if str(f).strip()]
    tf = cell.text_frame
    tf.clear()
    for i, text in enumerate(fragments):
        para = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        if len(fragments) > 1:
            set_bullet(para)
        para.alignment = PP_ALIGN.CENTER if centre else PP_ALIGN.LEFT
        run = para.add_run()
        run.text = text
        run.font.size, run.font.bold, run.font.name = Pt(size), bold, "Arial"
        run.font.color.theme_color = ROLE["dk1"]
```

Row heights are a MINIMUM: PowerPoint grows a row whose text needs more, so a
height worked out too small moves everything under it. Work the heights out
with the width table first, and check where the table ends.

A rating cell is a cell with no text and a fill: tx2 for strong, accent3 for
partial, lt1 darkened for none; grey accent6 for strong on a negative scale.
Put the legend in a text box under the table at 8 pt.

## 6. A native chart

```python
VALUES = (7.2, 6.6, 9.2)
FMT = "%.1f"                            # see the number format table below

data = CategoryChartData()
data.categories = ["2023", "2024", "2025"]   # STRINGS, see below
data.add_series("Scrap production", VALUES)
frame = slide.shapes.add_chart(XL_CHART_TYPE.COLUMN_CLUSTERED,
                               Emu(x), Emu(y), Emu(cx), Emu(cy), data)
frame.name = "chart_main"
chart = frame.chart
chart.has_legend = False
chart.has_title = False
chart.font.name = "Arial"
chart.font.size = Pt(SIZE)
chart.font.color.theme_color = ROLE["dk1"]

plot = chart.plots[0]
plot.has_data_labels = True
labels = plot.data_labels
labels.position = XL_LABEL_POSITION.OUTSIDE_END
labels.font.name = "Arial"
labels.font.size = Pt(SIZE)
labels.font.bold = True
labels.font.color.theme_color = ROLE["dk1"]

write_labels(chart.plots[0].series[0], VALUES, FMT, SIZE)

chart.value_axis.visible = False         # house: the labels carry the
chart.value_axis.has_major_gridlines = False   # numbers. Keep this line
axis = chart.category_axis
axis.has_major_gridlines = False
axis.format.line.fill.background()
axis.major_tick_mark = XL_TICK_MARK.NONE
axis.minor_tick_mark = XL_TICK_MARK.NONE
```

`write_labels` puts the TEXT on each native data label:

```python
def write_labels(series, values, fmt, size):
    """Each point's own data label, with the figure written in.

    The label is a native data label, so it sits over its own column and
    moves when the column does. Its TEXT is written here, so PowerPoint
    never renders the figure through the reader's region settings."""
    for point, value in zip(series.points, values):
        label = point.data_label
        label.position = XL_LABEL_POSITION.OUTSIDE_END
        frame = label.text_frame
        frame.text = fmt % value
        run = frame.paragraphs[0].runs[0]
        run.font.name = "Arial"
        run.font.size = Pt(size)
        run.font.bold = True
        run.font.color.theme_color = ROLE["dk1"]
```

**Why the text is written in** (house rule of 2026-10-26). A label PowerPoint
renders itself goes through the REGION of whoever opens the file. DWDG sits
in Paris, a consultant's Mac is usually set to France, and the PDF a client
receives is exported from that Mac, so an English page prints "3,3" and
`#,##0.0` prints "3 300,5". The locale prefixes `[$-409]` and `[$-en-US]`
were both tried on 2026-10-26 and neither overrides it. Measured the same
day on a France region Mac: a native label with the text written in prints
"3.3" in both the PNG and the PDF, and it still sits over its own column.

**Never do this:**

```python
# WRONG: a text box ALONGSIDE the chart, which the column walks away from
box = slide.shapes.add_textbox(Emu(x), Emu(y), Emu(cx), Emu(cy))
box.text_frame.text = "7.2"

# WRONG: the figure left to the reader's region
labels.number_format = "0.0"
labels.number_format_is_linked = False
```

The price of a written label is that it does NOT follow the data. Change a
value and the label keeps the old figure, so **rewrite the labels in the
same edit** and run `check_deck.py`, which compares every label against the
chart's own data and reports `chart-label-mismatch`.

**The format strings.** Pick one and use it for every point of the series.
The unit itself belongs in the chart header, never on the label, which is
`style.md`'s rule and is unchanged by any of this:

    "%.0f"          a whole number, what the house prints most often
    "%.1f"          one decimal
    "%.0f%%"        a share already held as a percentage
    "{:,.0f}"       a thousands separator, written with str.format
    "%+.0f%%"       a change, where the sign is the point

A thousands separator is written as a comma here because the page is in
English. Write it once, in the label text, and every reader sees the same
page.

## 6b. Changing a chart's data

A data edit and its labels are ONE edit. Doing half of it leaves a page
whose figures contradict its own columns.

```python
from pptx.chart.data import CategoryChartData

NEW = (7.2, 6.6, 9.8)                   # 2025 revised

data = CategoryChartData()
data.categories = ["2023", "2024", "2025"]
data.add_series("Scrap production", NEW)
chart.replace_data(data)                # the columns move

write_labels(chart.plots[0].series[0], NEW, FMT, SIZE)   # the labels follow
```

`replace_data` drops the per point labels, so `write_labels` runs after it,
never before. Then run `check_deck.py` on the file: a label left behind is
reported as `chart-label-mismatch`, naming the page, the series, the point,
what the label says and what the data holds.

## 6c. A line, where only some points carry a label

A line is read for its shape, so it carries a label at the FIRST point, at
the LAST point, and at any point the page talks about in words
(`charts.md`). The others carry none.

Do NOT set `plot.has_data_labels = True` on a line. That turns the figure
on at every point and PowerPoint then renders the ones you did not write.
Write a label on the points you want and leave the rest alone:

```python
CATS = ["2017", "2018", "2019", "2020", "2021", "2022", "2023", "2024"]
VALUES = (4.1, 4.4, 4.9, 5.2, 4.8, 6.1, 6.6, 7.0)
FMT = "%.1f"

data = CategoryChartData()
data.categories = CATS
data.add_series("Installed base", VALUES)
frame = slide.shapes.add_chart(XL_CHART_TYPE.LINE, Emu(x), Emu(y),
                              Emu(cx), Emu(cy), data)
chart = frame.chart
chart.has_legend = False
chart.has_title = False
chart.value_axis.visible = False
chart.value_axis.has_major_gridlines = False

# the two ends, plus any year the title or the rail names in words
spoken = [CATS.index("2021")]            # the rail says "the 2021 trough"
marked = sorted({0, len(VALUES) - 1, *spoken})

series = chart.plots[0].series[0]
for idx in marked:
    point = series.points[idx]
    label = point.data_label
    label.position = XL_LABEL_POSITION.ABOVE
    tf = label.text_frame
    tf.text = FMT % VALUES[idx]
    run = tf.paragraphs[0].runs[0]
    run.font.name = "Arial"
    run.font.size = Pt(SIZE)
    run.font.bold = True
    run.font.color.theme_color = ROLE["dk1"]
```

`ABOVE` is the position for a line, where `OUTSIDE_END` is the position for
a column. The line's own colour is a theme role on its `a:ln`:

```python
def line_theme_colour(series, role, width=28575):
    ser = series._element
    for old in ser.findall(C + "spPr"):
        ser.remove(old)
    spPr = etree.Element(C + "spPr")
    ln = etree.SubElement(spPr, A + "ln")
    ln.set("w", str(width))
    fill = etree.SubElement(ln, A + "solidFill")
    etree.SubElement(fill, A + "schemeClr").set("val", role)
    ser.find(C + "tx").addnext(spPr)
```

Measured on 2026-10-26: an eight point line written this way prints exactly
two labels, and `check_deck.py` reports nothing. Switching a middle label
off with a `c:delete` after turning the plot's labels on renders the same
page; it is more XML for the same picture, and the check accepts both.

**The series colour is a theme role**, which python-pptx does not expose:

```python
def series_theme_fill(series, role):
    ser = series._element
    for old in ser.findall(C + "spPr"):
        ser.remove(old)
    spPr = etree.Element(C + "spPr")
    fill = etree.SubElement(spPr, A + "solidFill")
    etree.SubElement(fill, A + "schemeClr").set("val", role)
    ser.find(C + "tx").addnext(spPr)


series_theme_fill(chart.plots[0].series[0], "tx2")
```

One data point in its own colour (the column the page is about):

```python
def point_theme_fill(series, index, role):
    ser = series._element
    dPt = etree.Element(C + "dPt")
    etree.SubElement(dPt, C + "idx").set("val", str(index))
    etree.SubElement(dPt, C + "invertIfNegative").set("val", "0")
    etree.SubElement(dPt, C + "bubble3D").set("val", "0")
    spPr = etree.SubElement(dPt, C + "spPr")
    fill = etree.SubElement(spPr, A + "solidFill")
    etree.SubElement(fill, A + "schemeClr").set("val", role)
    anchor = ser.findall(C + "dPt")
    (anchor[-1].addnext(dPt) if anchor else ser.find(C + "tx").addnext(dPt))
```

Chart types you will use: `COLUMN_CLUSTERED`, `COLUMN_STACKED`,
`BAR_CLUSTERED` (horizontal), `LINE`, `LINE_MARKERS`, `XY_SCATTER`. A
clustered column plus a line needs two plots; build the columns first, then
add the line series and move it to a second plot.

## 7. The footnote

The placeholder arrives at the narrow frame. A chart page, a table page and
any footnote of two lines take the wide one, so move it; and set the insets
to 0, or the layout's 45720 top and bottom push the second line off the page.

```python
fn = next(p for p in slide.placeholders if p.placeholder_format.idx == 18)
fn.name = "slot_footnote"
fn.left, fn.top, fn.width, fn.height = 1162638, 6544931, 9687304, 295938
tf = fn.text_frame
tf.clear()
tf.word_wrap = True
tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0


def plain(para, text):
    run = para.add_run()
    run.text = text
    run.font.size, run.font.bold, run.font.name = Pt(PT_FOOTNOTE), False, "Arial"
    run.font.color.theme_color = ROLE["tx1"]
    return run


def link(para, text, url):
    run = para.add_run()
    run.text = text
    run.font.size, run.font.bold, run.font.name = Pt(PT_FOOTNOTE), False, "Arial"
    run.hyperlink.address = url
    run.font.underline = True
    rPr = run._r.get_or_add_rPr()
    for old in rPr.findall(A + "solidFill"):
        rPr.remove(old)
    fill = etree.Element(A + "solidFill")
    etree.SubElement(fill, A + "schemeClr").set("val", "hlink")
    rPr.insert(0, fill)
    return run


first = tf.paragraphs[0]
plain(first, "Sources: ")
link(first, "USGS 2026", "https://example.org/a")
plain(first, "; ")
link(first, "Argus 2023", "https://example.org/b")

notes = tf.add_paragraph()
plain(notes, "Notes: 1. The figures cover the three countries in scope.")
```

A raised number on the page, pointing at note 1. Never append it blindly:
a marker straight after a digit reads as an exponent, so work out where it
lands first (`writing_rules.md`).

```python
STOPWORDS = {"of", "the", "an", "to", "in", "on", "at", "and", "or", "by",
             "for", "per", "vs"}


def marker_split(text):
    """Where a note marker goes in `text`: (before, after).

    The marker goes at the end unless the text ends in a digit, and then it
    moves to the next content word. Copied from the engine's rule of
    2026-09-07: two letters or more, not a stopword, inside four tokens,
    never past a sentence end, landing before any trailing punctuation.
    """
    if not text.rstrip() or not text.rstrip()[-1].isdigit():
        return text, ""
    # the marker would sit on a digit, so look for somewhere to defer it to
    bound = re.search(r"[.!?](\s|$)", text)
    limit = bound.start() + 1 if bound else len(text)
    for count, m in enumerate(re.finditer(r"\S+", text), 1):
        if m.end() > limit or count > 4:
            break
        token = m.group(0)
        core = token.rstrip(".,;:!?)")
        if re.search(r"[A-Za-z]{2,}", token) and core.lower() not in STOPWORDS:
            cut = m.start() + len(core)
            return text[:cut], text[cut:]
    return None, None          # nowhere to land: rewrite the sentence


def write_with_marker(para, text, number, size, role="dk1"):
    before, after = marker_split(text)
    if before is None:
        raise ValueError("note marker would sit on a digit in %r and there is "
                         "no content word to defer it to within four tokens. "
                         "Rewrite the line, or put the note somewhere else on "
                         "the page." % text)
    plain = para.add_run()
    plain.text = before
    plain.font.size, plain.font.bold, plain.font.name = Pt(size), False, "Arial"
    plain.font.color.theme_color = ROLE[role]

    mark = para.add_run()
    mark.text = str(number)
    mark.font.size, mark.font.bold, mark.font.name = Pt(size), False, "Arial"
    mark.font.color.theme_color = ROLE[role]
    mark._r.get_or_add_rPr().set("baseline", "30000")

    if after:
        tail = para.add_run()
        tail.text = after
        tail.font.size, tail.font.bold, tail.font.name = Pt(size), False, "Arial"
        tail.font.color.theme_color = ROLE[role]
```

The same split works in a table cell: a cell ending in a figure gets its
marker on the row label or on a word of the cell, never on the figure.

## 8. Measuring before you write

```python
import json
GLYPHS = json.load(open("assets/glyph_widths.json"))

def width_pt(text, face, size_pt, bold=False):
    f = GLYPHS["faces"]["%s|%s" % (face, "bold" if bold else "regular")]
    advance, default = f["advance"], f["default_advance"]
    return sum(advance.get(ch, default) for ch in text) / 1000.0 * size_pt

def lines(text, face, size_pt, box_width_emu, bold=False, inset_emu=91440):
    room = (box_width_emu - 2 * inset_emu) / 12700.0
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
```

A line of text is `lines * 1.2 * size_pt` points tall, and the title box
takes two lines at 22 pt bold Trebuchet MS.

### Choosing the page's content size

One size for the page, the largest in 11 to 14 at which every content block
still fits its box (`style.md`). Start at 14 and come down.

```python
def content_size(blocks, lo=PT_MIN, hi=PT_MAX):
    """blocks: [(paragraphs, box_width_emu, box_height_emu, indent_emu)].
    Returns the largest size at which every block fits, or None when even
    the floor does not fit, which means the copy is too long."""
    for size in range(hi, lo - 1, -1):
        if all(block_height_emu(paras, "Arial", size, w, indent_emu=ind) <= h
               for paras, w, h, ind in blocks):
            return size
    return None
```

A page whose blocks are sized to their own text (a row stack, a table) has
no fixed box height to fit into, so the question turns around: pick the size
whose total content height comes closest to the band without passing it.

```python
def content_size_for_band(blocks, band=4562092, lo=PT_MIN, hi=PT_MAX,
                          gap=167679):
    """blocks: [(paragraphs, box_width_emu, indent_emu)]. The largest size
    whose blocks plus their gaps still fit the body band."""
    for size in range(hi, lo - 1, -1):
        total = sum(block_height_emu(paras, "Arial", size, w, indent_emu=ind)
                    for paras, w, ind in blocks)
        if total + gap * (len(blocks) - 1) <= band:
            return size
    return None
```

Write the chosen size on every content run of the page. Never write 12
because 12 is in the template: 12 is where the capacity model is calibrated,
and a page that fits at 14 is set at 14.

### Estimating the fill ratio before you build

The plan quotes a fill ratio and the built page is measured again, so both
numbers have to be worked out the same way: the EMU of the body band your
blocks cover, over 4562092. Covered, never spanned, so gaps count for
nothing, and a block counts for the height its TEXT needs, never for a box
drawn taller than its words.

That is why `block_height_emu` is the right input on both sides: it is the
height the text needs. Giving a block a taller box changes the built page's
look and leaves this number exactly where it was.

```python
BODY_TOP, BODY_BOTTOM = 1436085, 5998177
BAND = BODY_BOTTOM - BODY_TOP            # 4562092

def block_height_emu(paragraphs, face, size_pt, box_width_emu, bold=False,
                     inset_emu=91440, indent_emu=0, top_bottom_inset=45700):
    total = 0
    for text in paragraphs:
        n = lines(text, face, size_pt, box_width_emu, bold, inset_emu,
                  indent_emu) if text else 1
        total += n * 1.2 * size_pt * 12700
    return int(total + 2 * top_bottom_inset)

def fill_estimate(block_heights):
    return sum(block_heights) / float(BAND)
```

Work it out for the composition you mean to use AND for the one you would
fall back to, and put both in the plan when the first comes in under
FILL_MIN. Measured on the heat pump page at 12 pt: three column heads with
rules estimated 41 percent and the built page measured 53; the same words as
three full width row label blocks estimated 42 percent of real content,
whatever height the boxes are given.

## 9. The series locator strip

```python
members, current = ["Phosphate", "Cobalt", "Materials", "Cells", "Recycling"], 1
left, wide, top, high = 550800, 11125200, 60564, 178200
cell = wide // len(members)
for i, name in enumerate(members):
    x = left + i * cell
    w = (left + wide - x) if i == len(members) - 1 else cell
    box = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Emu(x), Emu(top), Emu(w), Emu(high))
    box.name = "series_strip_%d" % (i + 1)
    box.line.fill.background()
    box.shadow.inherit = False
    if i + 1 == current:
        box.fill.solid()
        box.fill.fore_color.theme_color = ROLE["tx2"]
    else:
        box.fill.background()
    tf = box.text_frame
    tf.margin_left = tf.margin_right = Emu(45720)
    tf.margin_top = tf.margin_bottom = 0
    tf.word_wrap = False
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    para = tf.paragraphs[0]
    para.alignment = PP_ALIGN.CENTER
    run = para.add_run()
    run.text = name
    run.font.name, run.font.size, run.font.bold = "Arial", Pt(12), True   # declared
    run.font.color.theme_color = ROLE["lt1" if i + 1 == current else "dk1"]
```

## 9b. A worked free layout: headed blocks left, a small table bottom right

This is the arrangement a consultant asks for most often outside the twelve,
and the one that goes wrong most often: the table is small, the blocks do
not reach the foot of the band, and the slack ends up either as one huge gap
or as air pushed between the paragraphs of a block. Neither happens here.

Before you build it, say in the plan what it leaves empty and offer one
other arrangement (SKILL.md, "Plan first"). Then build what was asked for.

```python
BODY_TOP, BODY_BOTTOM = 1436085, 5998177
CONTENT_LEFT, CONTENT_RIGHT = 550800, 11676000
GAP_TIGHT, GAP_MAX = 167679, 455011          # geometry.md

left_w = 6400000                              # the left column
blocks = [("Resource base", ["Largest reserves in the world",
                             "Top tier producer"]),
          ("Players", ["Acid plant on the coast", "Salt lines on the site"]),
          ("Target market", ["Cathode plants in talks"]),
          ("Constraint", ["Material from own acid still in development"])]

# 1 size every block to its own content
heights = []
for head, items in blocks:
    h = block_height_emu([head], "Arial", 12, left_w, bold=True)
    h += block_height_emu(items, "Arial", 12, left_w, indent_emu=171450)
    heights.append(h)

# 2 the gap between blocks: tight, widened toward the ceiling with the slack
n_gaps = len(blocks) - 1
slack = (BODY_BOTTOM - BODY_TOP) - sum(heights) - GAP_TIGHT * n_gaps
gap = GAP_TIGHT + max(0, min(GAP_MAX - GAP_TIGHT, slack // max(1, n_gaps)))

# 3 anything still over stays at the foot of the band
used = sum(heights) + gap * n_gaps
left_over = (BODY_BOTTOM - BODY_TOP) - used

top = BODY_TOP
for (head, items), h in zip(blocks, heights):
    box = slide.shapes.add_textbox(Emu(CONTENT_LEFT), Emu(top), Emu(left_w), Emu(h))
    box.name = "block_%s" % head.lower().replace(" ", "_")
    tf = box.text_frame
    tf.clear()
    tf.word_wrap = True
    para = tf.paragraphs[0]
    para.alignment = PP_ALIGN.LEFT
    run = para.add_run()
    run.text = head
    run.font.size, run.font.bold, run.font.name = Pt(SIZE), True, "Arial"
    run.font.color.theme_color = ROLE["dk1"]
    for item in items:
        para = tf.add_paragraph()
        set_bullet(para)
        para.alignment = PP_ALIGN.LEFT
        run = para.add_run()
        run.text = item
        run.font.size, run.font.bold, run.font.name = Pt(SIZE), False, "Arial"
        run.font.color.theme_color = ROLE["dk1"]
    top += h + gap

# the table sits in the bottom right corner, its last row on the band's foot
col_w = [1700000, 2300000]
head_h = int(1.2 * 11 * 12700 + 2 * 36000)
row_h = int(1.8 * 11 * 12700 + 2 * 36000)
total = head_h + row_h * len(status_rows)
table(slide, CONTENT_RIGHT - sum(col_w), BODY_BOTTOM - total,
      sum(col_w), total, ["Link", "Status"], status_rows,
      col_widths=col_w, row_heights=[head_h] + [row_h] * len(status_rows),
      name="table_status")
```

Then say it in the answer that delivers the page:

    p3 is built as you asked, blocks left and the table in the bottom right.
    The content fills 3 180 000 EMU of the band's 4 562 092, so about
    1 380 000 EMU (1.5 in) of white sits at the foot of the left column.

## 10. Working on a deck somebody sent

Open the uploaded file itself and change it in place; never rebuild it from
the template, because the deck carries the client's own master and the
pages you were not asked to touch.

```python
prs = Presentation(uploaded)
slide = prs.slides[page_number - 1]
shape = next(s for s in slide.shapes if s.name == "slot_title")
set_text(shape, ["The new title"], size=22, bold=True, color="tx2",
         font="Trebuchet MS")
prs.save(uploaded_out)
```

To delete one page:

```python
lst = prs.slides._sldIdLst
el = list(lst)[page_number - 1]
prs.part.drop_rel(el.get(RID))
lst.remove(el)
```

To read the speaker notes of every page before you start:

```python
for i, slide in enumerate(prs.slides, 1):
    if slide.has_notes_slide:
        print(i, repr(slide.notes_slide.notes_text_frame.text[:400]))
```

To delete a notes page:

```python
for rid, rel in list(slide.part.rels.items()):
    if rel.reltype.endswith("/notesSlide"):
        slide.part.drop_rel(rid)
```

## 11. Before you hand anything over

Run it with the skill's own path: the script reads `assets/glyph_widths.json`
beside itself, and without that file nothing can be measured for fit.

```
python3 <skill>/scripts/check_deck.py out.pptx --sources sources.yaml
```

Fix what it reports, or tell the consultant why a line stands.
