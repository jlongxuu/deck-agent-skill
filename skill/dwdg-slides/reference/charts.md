# Charts

Every chart on a page you build is a NATIVE PowerPoint chart, added with
python-pptx. It carries its own embedded data, so a consultant can edit the
numbers in PowerPoint and the chart follows.

## Which shape for which argument

    the information                       the chart
    a composition moving over periods     stacked column, periods across
    levels across options at one moment   plain column, one series
    a quantity and its cumulative         clustered column plus a line
    a bridge from a start to an end       a stacked column built as a waterfall
    a share of one total at one moment    a single stacked column, or a table
    a series over many periods            a line
    long category names                   a horizontal bar
    two variables against each other      a table, one row per option

Time runs left to right and is never sorted. A category axis (names that are
not years, months or quarters) is sorted by value, largest first, unless the
page asks for another order.

A pie or doughnut chart does not go in a DWDG deck. A share of one total is a
single stacked column or a table; a reader compares lengths and cannot
compare angles.

## Colour

Colour stands for MEANING across the page, never one colour per column for
decoration. Theme roles only, in the emphasis order:

    tx2, accent1, accent5, accent4, accent2, accent3, accent6

Three fixed pairs:

    increase and decrease   increases accent3, decreases accent6,
                            the start and end columns tx2
    history and forecast    the forecast columns in the series colour at
                            40 percent luminance (lumMod 40000, lumOff 60000)
    main and secondary      the emphasis order, tx2 first

Set the colour on the series, or on a single data point when one column is
the point of the page. Write the theme role, never a hex value.

## Labels and the axes

    data labels     NATIVE labels, on, outside the end of the column, with
                    the figure WRITTEN IN. Never a number format. Every
                    point on a column or bar or waterfall; on a LINE, the
                    first point, the last point and the ones the page talks
                    about
    value axis      off: the labels carry the numbers
    category axis   on, the content size, dk1, categories written as text
    gridlines       off
    legend          off
    chart title     off inside the chart; the page's chart header carries it

### The label is a native label with the figure written in

Owner's ruling of 2026-10-26. A data label is a NATIVE PowerPoint data
label, so it belongs to its own column and moves when the column moves.
Its TEXT is written in. A number format is never used.

    the label object      native, point.data_label, position OUTSIDE_END
    the figure            written as text into the label
    face, size, colour    on the run, Arial, the content size, bold, dk1
    number format         none. Never data_labels.number_format

**Why the figure is written in.** A figure PowerPoint renders itself goes
through the REGION of the machine that opens the file. DWDG sits in Paris,
a consultant's Mac is usually set to France, and the PDF a client receives
is exported from that Mac. So an English page about European heat pumps
prints "3,3" where it means "3.3", and `#,##0.0` prints "3 300,5". The
locale prefixes `[$-409]` and `[$-en-US]` were both tried on 2026-10-26 and
PowerPoint for Mac honoured neither. A delivered page that prints the
wrong decimal mark is worse than a label that needs rewriting by hand, and
that is the trade the house has taken.

Measured on 2026-10-26 on a France region Mac: a native data label with its
text written in prints **3.3** in the PNG and in the PDF, and still sits
over its own column when the column's value changes.

**The price, which the consultant pays and the check catches.** A written
label does not follow the data. Change a value and the label keeps the old
figure. So a data edit and its labels are ONE edit, and `check_deck.py`
compares every label against the chart's own data cache: a label that no
longer matches its point is reported as `chart-label-mismatch`, a point
with no label as `chart-label-missing`, and a figure still left to
PowerPoint as `chart-number-localised`.

**Nothing else in the chart may be a rendered number.** The value axis is
off in this house already, which is what keeps the axis ticks out of the
reader's region. Keep the line that turns it off: an axis with no line
about it defaults to visible. Categories are written as text, so a
year prints as the string it is. A legend carries series names, never
figures, and is off. Measured the same day: a visible value axis renders
its ticks through the region as soon as the format carries a decimal or a
thousands separator.

The figure itself is still rounded and punctuated by `style.md`'s number
rules; writing the text in changes who prints the figure, never how it is
written. `recipes.md` carries the format strings.

### Which points carry a label

Owner's ruling of 2026-10-26.

    column, bar, waterfall, area, scatter   EVERY point
    line                                    the FIRST point, the LAST
                                            point, and any point the page
                                            talks about

A line exists because the shape of a series is the argument, and twenty
labels along it hide the shape they are there to explain. The two ends give
a reader the level at each end and the distance between them, which is what
a line is read for. Everything in between is the line's own job.

**A point the page talks about** means a point whose VALUE, whose YEAR or
whose CATEGORY NAME is printed in words somewhere else on the same page:
the title, the subhead, the chart header, a reading rail entry, a card, a
table cell or a footnote. A rail that says "the 2021 trough" names 2021, so
2021 carries a label. A rail that says "the trough in the middle years"
names nothing, so nothing extra is labelled.

The check knows the chart's own type, so a line with the two ends labelled
reports nothing, and a middle label is never a problem: a point the page
talks about is a label the check cannot see a reason for, and the house
would rather carry that than report a page that is right.

**Label the series directly on the chart.** A legend makes the reader look
twice. With two or three series, put the series name in a text box at the
left of its row of columns, or at the end of its line, in the series colour.
Only when direct labelling will not fit does a legend go on, at the bottom,
10 pt.

## The chart header

Two lines, above the chart area:

    line one   the chart's title: the object and its dimension,
               bold, 14 pt, describing and never judging
    line two   the unit's full name, regular, 12 pt
               Mt prints "Million tonnes", GWh "Gigawatt hours",
               % prints "Share of the total"

The header names what the chart holds. The judgement belongs to the page
title. No comma in the header; a unit, a year, a year range, a region or a
scope qualifier goes in round brackets:

    write    Scrap production by country (Mt)
    avoid    Scrap production by country, in million tonnes
    avoid    Why announced capacity slips

## When the columns get narrow

Measure the column pitch: the chart's plot width divided by the number of
category slots. Under about 0.6 in the labels start to collide and the chart
stops being readable. That is a warning, never a refusal: a page is readable
either way, and only a person decides whether to drop a period or split the
chart. Say it out loud with the measured pitch and let the consultant choose.

## Numbers on the page

Every figure on a chart comes from a source, and the source goes in the
footnote. A figure already printed in the page title is spent: the body and
the rail do not print it again.

Round the way the house prints: "41", never "41.0". A share is written with
the percent sign.

## The rail beside a chart

The rail carries what the reader cannot take from the chart: why the figures
move, what it means for the client, what the figures cover and how firm they
are. It never repeats a figure or a category name the chart already prints.

    write    Passenger cars lose share as the smaller segments grow faster
    avoid    Passenger cars grow from 226 GWh to 504 GWh

An entry is a bold head on one line and two to four bulleted items under it.
Three entries fit. A paragraph of running text is available when an argument
needs its sentences in order.

## Building one with python-pptx

See `recipes.md` for the code. The short version:

    from pptx.chart.data import CategoryChartData
    from pptx.enum.chart import XL_CHART_TYPE, XL_LABEL_POSITION
    data = CategoryChartData()
    data.categories = ["2023", "2024", "2025"]
    data.add_series("Scrap", (7.2, 6.6, 9.2))
    frame = slide.shapes.add_chart(XL_CHART_TYPE.COLUMN_CLUSTERED,
                                   x, y, cx, cy, data)
    chart = frame.chart
    chart.has_legend = False
    chart.has_title = False
    plot = chart.plots[0]
    plot.has_data_labels = True
    plot.data_labels.number_format = "0.0"
    plot.data_labels.number_format_is_linked = False
    plot.data_labels.position = XL_LABEL_POSITION.OUTSIDE_END
    chart.value_axis.visible = False
    chart.value_axis.has_major_gridlines = False

Then set the series fill to a theme role, which python-pptx does not expose
directly: write `<a:solidFill><a:schemeClr val="tx2"/></a:solidFill>` into
the series `spPr`. `recipes.md` carries the helper.
