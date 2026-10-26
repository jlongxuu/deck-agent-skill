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
                    a number format. Never literal text
    value axis      off: the labels carry the numbers
    category axis   on, the content size, dk1
    gridlines       off
    legend          off
    chart title     off inside the chart; the page's chart header carries it

### The labels are native, and they follow the data

A native data label is drawn by PowerPoint from the series value. Edit the
data and the label moves with it. That is the whole reason a chart carries
its own data: the consultant can change a number and the page stays true.

Set the brand look on the label collection, which carries all of it:

    face, size, weight, colour   data_labels.font
    where it sits                data_labels.position
    how the figure prints        data_labels.number_format, with
                                 number_format_is_linked = False

**Never write label text yourself.** A label whose text is typed in is
frozen: the column moves on the next edit and the number under it does not,
and nothing warns the reader. Until 2026-10-26 this skill told you to type
the text, for a reason that turned out to be wrong, and a real page went out
with "3.3" typed over a value of 3.31.

That reason was the decimal separator. On a machine whose region is France,
PowerPoint prints 3.3 as "3,3", and the format code cannot override it: the
locale prefixes `[$-409]` and `[$-en-US]` were both tried on 2026-10-26 and
PowerPoint for Mac rendered a comma for all of them. The separator belongs
to the READER's PowerPoint. A reader in London opens the same file and sees
"3.3". Typing the text forces a point on a
reader whose own region uses a comma, and breaks on the next data edit as
well. The file carries the number; each reader's PowerPoint prints it their
way, and that is correct.

**The one case where a label is still typed in:** when the label has to say
something the number is not. A think-cell page's "0.4(5%)" is a value and a
share in one label, and a native column chart has no number format that
produces it. When a page needs that, type the label, and say in the answer
that delivers the page that those labels are frozen and will not follow an
edit. Rounding is NOT such a case: `0.0` rounds, and so does `0`.

Number formats worth knowing:

    0        a whole number, which is what the house prints most often
    0.0      one decimal
    0%       a share already stored as a fraction
    #,##0    a thousands separator, which also follows the reader's region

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
