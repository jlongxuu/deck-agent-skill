# The DWDG elements

A page is built from these. There is no menu of whole page layouts to pick
from: you read what the content is, choose the elements that carry it, and
place them in the body band so they fill it. `geometry.md` has the frames and
the fill rule, `style.md` the colours and the type, `recipes.md` the code.

Each element below says what it is, when it carries the argument, and the
geometry and style that make it DWDG. Every number was read off the brand
master and is repeated from `geometry.md` and `style.md`; nothing here is new.

**"The content size"** below means the page's one content size: the largest
in 11 to 14 pt at which every content block on the page still fits its box
(`style.md`). A few sizes are declared and never move: the title at 22, the
subhead and the column head and the rail header and the card head at 14, the
chart header's second line and the sidebar at 12, the footnote and a rating
legend at 8.

## The elements

### Title

Every body page has one. One sentence, the page's conclusion.

    frame    550800, 349199, 11125200 x 631875, bottom 981074
    type     22 pt bold Trebuchet MS, tx2, 90 percent line spacing
    limits   at most 160 characters, measured at most two lines

The title is a placeholder on the layout. Fill it, never move it.

### Subhead

A short phrase under the title naming what the body holds: the object and
its dimension. Use it whenever the title alone leaves a reader unsure what
they are looking at. A chart page usually skips it, because the chart header
does that job.

    frame    564148, 1133385, 11122409 x 208053
    type     14 pt bold Arial, dk1, insets 0
    rule     no comma, no judgement; brackets for units, years, regions

With a subhead the body starts at 1436085. Without one the body may start at
1197864.

### Headed text block

A bold head on one line and two to four bulleted fragments under it. The
workhorse: it carries one strand of an argument, and several of them side by
side or stacked carry a parallel argument.

    head     the content size, bold Arial, dk1, no bullet
    body     the content size, Arial, dk1, bulleted in tx2,
             marL 171450, indent -171450
    gap      167679 between blocks that belong together, up to 455011
             between blocks that argue separate points

The block has no frame and no fill. Size it to its own text and place it.

### Column head with its rule

A head over a column of body text, with a thin line under it running the
width of the column. Use when two or three strands sit side by side and each
one reads top to bottom on its own.

    head         304800 tall, 14 pt bold, tx2 (a declared size)
    rule         a LINE under the head, the column's width less its inset,
                 about 261910 under the head's bottom edge
    body         starts about 276800 under the rule
    frame        548640 to 11640312, columns divided evenly, gutter 301440
    master       head y 2234977 h 505267, rule y 3002154, body y 3278954

Three columns of this element is the arrangement that most often leaves a
page half empty: three heads and three short bodies reach about halfway down
the band and stop. Measure the fill before you choose it (`geometry.md`).
Two columns with more in each, or one wide stack of rows, carries the same
content and fills the page.

### Row label block

A filled rectangle on the left naming the row, with the row's content beside
it. Use when the same set of labels repeats down a page, or across a series
of pages: the labels become the spine a reader navigates by.

    label    605873, 1403400 wide, fill tx2, text lt1, the content size,
             bold, LEFT aligned, middle anchored, 90 percent line spacing,
             insets 91425 / 45700
    body     2146075, running to at most 11676000, bulleted, the content
             size, middle anchored, insets 91425 / 45700
    first    the body band top, 1436085 with a subhead and 1197864 without
    gap      167679 between rows

Rows differ in height because their content differs. Size each row to its own
text, then share the leftover height out over the rows so the stack ends on
5998177, the remainder to the last row. The font is never shrunk to fit.

The master's own example page starts its first row at 1496975 and a page
the engine built started at 1799610, both because their subheads sat lower
than the layout puts one. Those are their own drawings. The rule is the body
band: start at 1436085 when the page has a subhead at 1133385.

A row label is also the element to reach for when a three column page comes
out half empty: the same three strands as three full width rows fill the
band.

### Reading rail

A column on the right of a chart carrying what the chart cannot say: why the
figures move, what they mean for the client, the scope and how firm they are.
Two to four entries, each a headed text block.

    header   6910386, 1197864, 4011614 x 208053, 14 pt bold
    body     6910386, 1890000, 4011614 x 3600986, the content size
    holds    about 20 lines of 45 characters, three entries in practice
    rule     never repeats a figure or a category name the chart prints

### Chart header

Two lines above a chart. The first names the chart, the second names the
unit in full. The element exists because a chart with its title inside it
reads as a picture; with the header above it, the chart reads as evidence.

    frame    564148, 1197864, 5758115 x 486000, insets 0
             (565200, 1404000, 11113200 x 486000 across the full width)
    line 1   14 pt bold, the object and its dimension, describing
    line 2   12 pt regular, the unit's full name: Mt prints "Million tonnes"

208053 is the master's own one line height. Two lines need 486000, and the
chart and the rail then start at 1890000.

### Chart

A native PowerPoint chart carrying its own data. `charts.md` has which shape
for which argument, the colour order and the label rules.

    with a rail    550863, 1890000, 6115050 x 4100000
    full width     482600, 1903413, 11241088 x 2622550
    with a table   about 398463, 1941513, 6764337 x 4232275

### Table

A native PowerPoint table. Use when N objects are compared on the same M
attributes: that shape IS a table whatever the brief drew, and saying so is
part of the plan.

    region       550862, 1436085, 11089450, down to 5998177
    beside a chart   7640638, 1527681, 3912025 x 4554825
    header row   fill tx2, text lt1, bold, CENTRED, the content size
    body cell    dk1 on lt1, the content size, row label column bold
    dividers     76200 EMU in lt1 on the right and bottom edges only, and
                 only where the cell has a neighbour, so the outer frame
                 stays open and the cells read as blocks
    cell margin  36000, middle anchored
    fragments    one to four telegraphic fragments per cell, one per line.
                 A cell with ONE fragment carries no bullet; a cell with two
                 or more carries one per fragment. The row label column
                 never carries a bullet
    alignment    header row centred; a column whose body cells are all
                 figures centred with it; every other column left
    widths       minimum column 900000, row label column at most 35 percent
    ratings      strong / partial / none as a colour block with a legend

Size each row to its tallest cell, then share the leftover height out over
the body rows so the table ends on 5998177. A table of two or three rows is
the exception: it stands at content height and another element sits beside it.

### Card

A filled head block with a short body under it, in a row of two to four. Use
for separate readings of one chart above them.

    heads    565200 / 3416400 / 6271200 / 9126000, 2552400 x 453600
    bodies   same x, 2552400 x 824400
    head     fill tx2, 14 pt bold lt1, CENTRED, middle anchored
    body     the content size, dk1, left aligned
    frame    left 565200, total width 11113200, gutter 301200

### Sidebar block

A filled block down the right of a text page, holding a short list beside the
main argument.

    frame    9281786, 976477, 2585080 x 5260811
    style    fill lt2, text dk1, 12 pt (a declared size)

### Series locator strip

A band above the title showing a numbered set of pages with this page's entry
filled. Use on every page of a series so a reader knows where they are.

    top      60564, height 178200
    left     the title box's: 550800, width 11125200
    cells    the width divided by the entries, the remainder to the last
    fill     the current entry tx2, the others no fill
    text     Arial 12 bold centred, lt1 on the filled cell, dk1 on the rest
    frame    margins 45720 left and right, 0 top and bottom, no wrap,
             middle anchored

The strip sits above the title and counts as brand furniture, so it is left
out of the fill ratio.

### Footnote and notes

One box under the footer rule. The sources line first, then the notes line.

    wide     1162638, 6544931, 9687304 x 295938   chart and table pages
    narrow   1234696, 6570000, 8605719 x 252569   short text pages
    type     8 pt Arial, insets 0, two lines and 400 characters is the ceiling
    sources  separated by "; ", in reading order, NEVER numbered, each label
             a hyperlink in hlink when the record carries a url
    notes    numbered 1. 2. 3. under the sources, and the page raises the
             matching number at the spot the note is about

A raised number on a DWDG page means a note. Sources are never raised.

A marker never sits straight after a digit: it reads as an exponent. Move it
to the next content word within four tokens, never past a sentence end
(`writing_rules.md`).

### Section statement and cover

These two hang on their own slide layouts, which carry the art. Fill the
placeholders and draw nothing else.

    divider  "Contrast 4": part name 555594, 2639112; statement 3555249, 908725
    cover    "Cover": title 548509, 1368996; subtitle 548509, 2690637;
             date 548509, 3525183

## The twelve example pages

`template.pptx` carries twelve example pages and `layouts/` a PNG of each.
They are pictures of how these elements sit together on a finished DWDG page,
and they are there so you can see the spacing and the weight. **They are not
a menu of page layouts to choose from.** A page that reproduces one of them
because it appeared on the list is the failure this file exists to prevent;
the content is what decides.

    01  chart with a reading rail            chart header, chart, rail
    02  cover                                 cover placeholders
    03  three headed columns                  column head with rule, body
    04  section divider                       statement
    05  body with a sidebar                   text block, sidebar block
    06  plain column chart with a rail        chart header, chart, rail
    07  one table across the body             table
    08  stacked rows with coloured labels     row label block
    09  waterfall with a rail                 chart header, chart, rail
    10  columns and a line with a rail        chart header, chart, rail
    11  chart with a table beside it          chart, table
    12  chart over four cards                 chart header, chart, cards

Read a PNG to see what an element looks like. Read `template.pptx` with
python-pptx to read an element's exact frame.

## What there is no element for

Say which of these a request needs BEFORE you start the page, never half way
through. Name it, offer the nearest thing the house does carry, and give the
trade-off in one line.

**Pictures.** No photographs, no maps or locator insets, no logos, flags,
icons, screenshots or QR codes. Nothing pasted in from another file. You have
no image assets and the brand pack ships none you may place.
Offer instead: the locations become a column of a table; the logos become a
list of names; the screenshot becomes a described row.

**Diagrams with their own connectors.** No process chain, org chart,
timeline, Gantt or value chain drawn as boxes and arrows. Drawing one by hand
produces a page that looks off the brand within a week.
Offer instead: a table with one column per step and one row per attribute, or
row label blocks with the steps as the labels.

**think-cell.** The master's chart objects are think-cell objects and nothing
here can drive them. Every chart you make is a native PowerPoint chart. That
is a different look from the think-cell pages in older decks: no segment
labels inside the columns unless you turn data labels on, no automatic
totals, no leader lines. Say so when a consultant asks for a page that
matches an old one exactly.

**A total over a stacked column.** Native stacked columns have no total
label. Offer instead: put the total in the chart header, or add a text box
above the column only when the page really needs it.

**Live links to a spreadsheet.** A native chart carries its own embedded
data. There is no link to an outside workbook.

What a native chart CAN do that think-cell could not, worth saying when it
helps: a horizontal bar, a line, an area, a scatter, a pie, and a second
value axis. The house still has opinions about which to use, and `charts.md`
carries them. A pie chart stays out of a DWDG deck.
