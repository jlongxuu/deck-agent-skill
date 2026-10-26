# Page geometry

Every number here is EMU (English Metric Units) unless it says otherwise.
914400 EMU is one inch, 12700 EMU is one point. Every number was read off
the brand master and is carried by `template.pptx`, so you can always check
one by opening the template with python-pptx and reading the shape.

    python3 -c "from pptx import Presentation; p=Presentation('template.pptx');
    print([(s.name, s.left, s.top, s.width, s.height) for s in p.slides[0].shapes])"

## The page

    slide width          12192000   (13.333 in, 16:9)
    slide height          6858000   (7.5 in)

## Fixed brand furniture: never move it, never cover it

These live on the slide master and on the slide layouts, so they appear on
every page without being drawn. They are the brand.

    title box            550800, 349199, 11125200 x 631875   (bottom 981074)
    footer rule (line)   550863, 6453188, 11125200 wide
    dwdg logo            558030, 6525344, 494233 x 204817
    copyright line       9912424, 6570000, 1234480 x 123111
    page number field   11316836, 6570000, 323476 x 109870
    brand mark, left      -64731, 246322 to 447419, 669587   (on the master)
    status chip           4947555, 44366, 2296886 x 228600   ("Preliminary")

The status chip is on every slide layout. A page that goes to a consultant
carries no chip, so remove it from every layout of your working file once,
at the start (see `recipes.md`). The brand pack is never touched.

## The body band

The body of a page lives inside this frame. Everything you draw goes here.

    content left          550800
    content right       11676000      (width 11125200, the title box's width)
    body top             1436085      (455011 under the title box)
    body bottom          5998177      (455011 above the footer rule)

455011 is the house gap, used above and below the body so the margins are
symmetric. The footnote band under the footer rule is for the footnote, the
logo, the copyright and the page number only.

The subhead, when a page has one, sits between the title and the body:

    subhead              564148, 1133385, 11122409 x 208053, 14 pt bold Arial

A page with a subhead starts its body at 1436085. A page without one may
start at 1197864, which is where the chart pages put their chart header.

## The footnote

Two widths are in use. Use the wide frame for a page with a chart or a
table, and for any page whose footnote runs to two lines; use the narrow one
for a short text page. Both clear the copyright line.

    wide    1162638, 6544931, 9687304 x 295938   (two lines at 8 pt)
    narrow  1234696, 6570000, 8605719 x 252569

The footnote placeholder a new page inherits from the layout (index 18) is
at the NARROW frame. To use the wide one, move the placeholder:

    fn.left, fn.top, fn.width, fn.height = 1162638, 6544931, 9687304, 295938

Set its four text insets to 0 as well: the layout leaves 45720 top and
bottom, and a two line footnote in a 252569 box then hangs below the page.

The box has no autofit, so text that does not fit runs off the bottom of the
page and never shrinks to meet it. Two lines is the ceiling: roughly 200
characters a line, 400 in the box. A page whose sources and notes do not fit
in 400 characters is two pages.

## Element frames on the example pages

The frames below are where the brand master puts each element on its own
example pages. They are measurements of ELEMENTS, and reading them is how you
place the same element on a page of your own. They are not a list of page
layouts to choose from: `elements.md` is the library, and what goes on a page
comes from the content.

Inside the body band you may put a text block, a table, a card, a chart or a
group of them wherever the argument needs them. What you may not do is move
the title, the footer rule, the logo, the copyright or the page number, or
cover them.

### chart and reading rail (example pages 1, 6, 9, 10)

What the master draws, with a one line chart header:

    chart header   564148, 1197864, 5758115 x 208053     14 pt bold
    chart area     about 550863, 1782763, 6115050 x 4541838
    rail header    6910386, 1197864, 4011614 x 208053    14 pt bold
    rail body      6910386, 1782564, 4011614 x 3600986   12 pt

The chart header is TWO lines on a built page (the chart's title, then the
unit's full name) and 208053 holds one, so draw your own header box and move
the two bodies down to clear it:

    chart header   564148, 1197864, 5758115 x 486000, insets 0
    chart area     550863, 1890000, 6115050 x 4100000
    rail body      6910386, 1890000, 4011614 x 3600986

The rail holds about 20 lines of 45 characters: three entries of a bold head
and two to four bullets.

### chart header, chart and cards (example page 12)

    chart header   565200, 1404000, 11113200 x 486000
    chart area     482600, 1903413, 11241088 x 2622550
    card heads     565200 / 3416400 / 6271200 / 9126000, y 4723200, 2552400 x 453600
    card bodies    same x, y 5176800, 2552400 x 824400

Four cards is what the master draws. Two or three take the same frame
(left 565200, total width 11113200) with a gutter of 301200.

### chart and a table beside it (example page 11)

    chart header   564147, 1197864, 7405200 x 208053
    chart area     about 398463, 1941513, 6764337 x 4232275
    table region   7640638, 1527681, 3912025 x 4554825

### a table across the body (example page 7)

    table region   550862, 1100000, 11089450 x 5253000
    table top      1436085 when the page has a subhead
    side margin    91440 inside the region
    cell margin    36000
    minimum column width  900000
    the row label column takes at most 35 percent of the table width

### column heads and their rules (example page 3)

The master draws three. The frame is 548640 to 11640312; the master's own
columns sit at

    col1 head 873493, col2 head 4640286, col3 head 8405408, y 2234977, 2911428 wide
    col1 body 951329, col2 body 4718122, col3 body 8483244, y 3278954, 2833592 wide
    divider line under each head at y 3002154

For two or three columns of your own, divide the frame evenly with a gutter
of 301440 and put head and body at the same left edge.

### row label blocks (example page 8)

    label column   605873, 1403400 wide
    body column    2146075, running to at most 11676000
    first row top  the body band top: 1436085 with a subhead, 1197864 without
                   (the master's own page starts at 1496975 and an engine
                   built page at 1799610, both with their subhead lower than
                   the layout puts one; the band is the rule)
    gap between rows  167679

Rows differ in height because their content differs. Size each row to its own
text, then share the leftover height out over the rows so the stack ends on
5998177; the remainder goes to the last row. Never shrink the font to fit.

### sidebar block (example page 5)

    body      550863, 1513305, 8314842 x 4723984
    sidebar   9281786, 976477, 2585080 x 5260811, filled, 12 pt

### section statement and cover (example pages 4 and 2)

These two hang on their own slide layouts ("Contrast 4" and "Cover"), which
carry the art. Take the layout and fill the placeholders; draw nothing else.

    divider: title 555594, 2639112 (the part name); statement 3555249, 908725
    cover:   title 548509, 1368996; subtitle 548509, 2690637; date 548509, 3525183

## The series locator strip

A page that belongs to a numbered set of pages may carry a strip above the
title showing the whole set with this page's entry filled. The geometry
belongs to the page, the same on every arrangement:

    top        60564
    height    178200
    left and width   the title box's: 550800, 11125200
    cells      the width divided by the number of entries, the remainder to the last
    fill       the current entry tx2, the others no fill
    text       Arial 12 bold, centred, lt1 on the filled cell and dk1 on the others
    margins    45720 left and right, 0 top and bottom, no wrap, middle anchored

## Filling the body band

A page fills its body band. White space at the foot of a page reads as a
page that ran out, and the house arrangement spreads the blocks over the
whole band and never piles them at the top.

### The fill ratio, and the threshold

**FILL_MIN = 0.55.** Calibrated 2026-10-26, and tunable: it is a judgement
about how much white a DWDG page carries, so move it here and in
`scripts/check_deck.py` together when the judgement changes.

How the number was reached. The sample is the FULL brand master,
`brand/dwdg/master_all_layouts.pptx`, which carries 22 example pages. Every
one of them was measured under the rule below, and six were left out with
the reason on the record: two whose body is a live think-cell object with
no shapes in the file to measure (the Gantt and the agenda), three that are
air by design (the cover, the section divider, the logo wall), and one whose
body is the table region rectangle the builder deletes. The skill's own
`template.pptx` carries 12 of those 22 pages, so the figures below come from
the brand master and never from the template alone. The remaining 16, the
pages the brand drew and meant to be full, came out:

    min 57%   p25 82%   median 89%   max 99%

The threshold sits just under the lowest of them, process_chain at 57
percent, which is a boxes and arrows page carrying deliberate air. Two
points of margin cover the difference between this wrap model and the one
PowerPoint uses. A threshold ABOVE the brand's own lowest full page would
mean a page DWDG drew fails DWDG's own check, which is the one thing the
number may not do.

A median DWDG page is 89 percent, so 0.55 is a floor and never a target.
The first value was 0.75, set the same day under the earlier rule, which
counted the BOX. Counting the text instead moved every page down, and 0.75
then fired on nearly every page of a real deck, which turns a warning into
noise.

The fill ratio is how much of the body band the page's content covers,
vertically:

    band height        5998177 - 1436085 = 4562092 EMU
    content            every shape of the page's argument: text blocks,
                       row labels, columns, charts, tables, cards, rails
    NOT content        the title, the subhead, the footnote, the page
                       number, the locator strip, and the brand furniture
    what a shape       the height its TEXT needs at its size and width, plus
    contributes        the insets the element declares, capped at the box.
                       A chart or a picture contributes its box. A table
                       contributes the sum of the heights its rows need.
    fill ratio         the EMU of the band so covered, over 4562092

Two rules make the number mean something, and both were put there because
the number was gamed without them:

**Covered, never spanned.** Two blocks with a hole between them cover their
own heights and nothing in the hole.

**A box counts for its text, never for its air.** Making a box taller than
its words moves nothing: the extra height is not content. Before 2026-10-26
the ratio counted the box, and a page of three short strands reached 93
percent by stretching three row blocks to a third of the page each. Measured
again under this rule the same page is 42 percent, which is the truth about
it.

At plan time the estimate is the same sum done on paper: the heights the
blocks NEED at the size you will set them in, over 4562092.

Two numbers describe a page, and both are reported when it is handed over:

    fill ratio         the figure above, as a percentage
    bottom gap         5998177 minus the lowest bottom edge of any content
                       shape, in EMU and in inches

A page under FILL_MIN is a page whose content did not ask for the shape it
was given. `SKILL.md` says what to do about it at plan time, and
`scripts/check_deck.py` reports it as a warning on a built page.

    a stack of rows   size each row to its own text, then share the leftover
                      height out over the rows, the remainder to the last, so
                      the stack ends exactly on 5998177
    a table           the same: size each row to its text, then share the
                      leftover height out over the BODY rows (the header row
                      keeps its height) so the table ends on 5998177. A table
                      of two or three rows is the exception: let it stand at
                      content height and put the page's other block beside it.
    free composition  work out the height each block needs, add them up, and
                      spread the slack as the gaps BETWEEN the blocks, never
                      inside one. A gap has a ceiling: see below.

### The gap between two blocks has a ceiling of 455011 EMU

455011 EMU (0.50 in) is the house gap, and it is the widest gap the brand
itself shows. Measured twice on the master: the title box ends at 981074 and
the body band starts at 1436085, and the body band ends at 5998177 with the
footer rule at 6453188. Both distances are 455011.

So, in a free composition:

    1  size every block to its own content
    2  stack them from 1436085 down, with a gap of 167679 between blocks
       that belong together (the gap the master uses between the rows of its
       own row stack, read off template.pptx page 8) and up to 455011
       between blocks that argue separate points
    3  if slack is still left over, LEAVE IT at the foot of the band. Do not
       push the gaps past 455011 and do not stretch a block from inside.
    4  say it in the answer that delivers the page: this page's content fills
       N of the band's 4562092 EMU and the rest is white at the foot.

A gap wider than 455011 reads as a hole in the page, and a block stretched
from inside (extra space between its own paragraphs) reads as text that has
come apart. Both are worse than white at the foot, which reads as a page
with room to grow.

If one block needs less than half the band and nothing sits beside it, the
page carries one idea. That is a question for the plan, and the geometry
cannot answer it.

## Measuring whether text fits

`assets/glyph_widths.json` carries the advance width of every character in
the brand faces, in thousandths of an em. The width of a string at size S
points is `sum(advance) / 1000 * S` points.

    line pitch                1.2 times the font size (measured over 53 samples)
    footnote box line pitch   147969 EMU, whatever the size
    title                     22 pt bold Trebuchet MS, 90 percent line spacing

Greedy word wrap at the box's text width (shape width minus the left and
right insets, default 91440 each) reproduces what PowerPoint draws: on a
real page a title of 82 characters filled line one exactly, and the measured
wrap put the break in the same place.

`scripts/check_deck.py` does this for every box on every page. Run it before
you hand anything over.
