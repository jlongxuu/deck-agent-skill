# Axis headers on the native table: what the reference pages hold

Owner order 2026-09-15. Source: build/reference/"23032026 - DWDG - Robotisation-
VF copy.pptx", pages 13, 27, 28 and 47, read shape by shape (python-pptx, EMU).
All four pages are a table whose header row is an axis. Section 1 is what was
built (`axis: dots | arrows | gradient` on a table unit, engine/build_table
draw_axis); sections 2 and 3 were built the same day on the owner's ruling, section 4 is withdrawn. Not learned from
the pages: the WIP and Preliminary tags, the Illustrative grey tags, the numbered
circles at the top of page 13 and the industry label bands.

## 1. The three axis styles as measured, and as built

Common to all three: the column names print above the axis in the first
emphasis colour (mapping emphasis_order, tx2), bold, centred over their data
column, at the page's content size; the axis graphic spans the data columns
(the row-label column is left free); the axis top is the table's default top
(title bottom + 455011 EMU = 1436085), the table starts under the axis and its
bottom stays 455011 above the footer rule; the table has no header row.

| style | reference | names block | graphic | gaps (EMU) |
|---|---|---|---|---|
| dots | p28 | 12pt bold, first line tx2, following lines 27251E, centred; box 486756 high | grey bar (bg1 at 85 percent luminance) 199270 thick; one dot per column, ellipse 286719 x 262460, fill tx2, centred on the bar; short grey ticks 177665 above and below each dot | names bottom to dot centre 560933; dot bottom to first row 277078 |
| arrows | p47 | 12pt bold accent1, centred; box 461665 high, bottom on the axis line | a thin line under the names (theme line colour, oval head at the left end); one homePlate block per column, 205563 high, 1755290 of 1799005 wide (97.6 percent), adj 36074, gradient tx2 to accent2 (linear 6000000, scaled 0), text 12pt bg1 centred; the last block solid accent1 to mark the current wave | line to block 76612; block bottom to first row 203848 |
| gradient | p13 | 14pt bold accent1, centred; box 379856 high | one right triangle rotated 180 degrees, 344076 high, spanning every column; gradient stops bg2 at 22 percent, bg2 at 75 percent luminance at 58, accent1 at 86, linear 10800000 scaled | names to wedge 14160 (built as 20000); wedge bottom to first row 177798 |

Built as measured with these departures, each a house rule over the reference:

- names at the content size (12 to 14pt, one size per page) in tx2; page 13
  prints 14pt accent1 and page 28 prints a two-tone name (green first line,
  dark continuation), which the single-string col_labels cannot express;
- the reference ticks above and below each dot (dots) and the oval line head
  (arrows) are not drawn;
- every arrow block takes the gradient; the reference's solid last block is a
  per-column emphasis with no field;
- the row labels are bold dk1 at the content size, right of the reference's
  right-aligned 12pt labels; the cells keep the house bullet (bullets: false
  turns it off);
- the reference pages separate columns with dotted vertical lines (9A9A9A,
  sysDot) and rows with dotted horizontal lines, and shade the last row with a
  vertical gradient (bg1 to bg2, alpha 57621); the native table keeps the house
  style: no borders, shade_row for one light-green row.

Dots table, three differences closed on 2026-09-16 (owner order, read off VF
p28): the row-label column is fixed at 1114750 EMU (9.1 percent of the page)
in regular weight and the freed width goes to the data columns (the dots are
recomputed from the column centres: offset 0 on the rendered page); a
col_labels entry may be `{label, sub}`, the stage name bold over a second
regular dk1 line (axis: dots only); `band_last_row: true` draws the
reference's gradient band behind the last row (176020 EMU above it, 244731
below, bg1 at 92 percent with alpha 57621 to bg2 to bg1, linear 5400000),
default off. Arrows and gradient axes are unchanged.

Top rule (owner ruling 2026-09-15): a table without an axis may raise its
top to the floor (1012067, reference page 24) before the size drops, because
a higher table only costs white space; a table WITH an axis never rises,
because the axis is the first body element right under the title and a
raised top would push it into the title. The axis top stays at 1436085 and
the content size drops (14 to 13 to 12 to 11) until the table fits.

Fields: `axis: dots | arrows | gradient`; `axis_labels` (arrows only, one short
text per data column, printed inside the blocks); `axis` excludes
`highlight_col` (both draw above the table) and two-layer col_labels. The plan
(engine/build_table.plan_content_table) subtracts the axis height from the
region, so a page that does not fit under the axis is refused with the same
text as any other table that does not fit.

## 2. Cross-column dashed bars (page 13): BUILT 2026-09-15

Owner ruling 2026-09-15: cost medium, worth doing. Built as `spans:
[{label, from, to}]` on the table unit (engine/build_table draw_spans, plan
rows of kind "span"). As built: each span is a table row of its own, one line
high under the data-row rule and sharing the leftover height like any row,
placed after the last data row or after the data row named by an optional
`after` (page 13 puts its four bars between the first and the second row:
after: 1); the bar is a rounded rectangle from the left edge of column `from`
to the right edge of column `to`, 344076 EMU high (or the row minus the cell
margins when the row is lower), fill accent1 (008F43, the reference's own
hex) at alpha 23137, dashed accent1 outline, insets 36000, bold centred label
in accent1 at the content size; mapping data_table.table_style.content.span
declares the values. `from` and `to` outside the columns or reversed refuse
at load. Spans and an axis combine (page 13 is gradient plus spans). The
research reading follows.

What the page holds: four rounded rectangles ("Rectangle : coins arrondis"),
fill 008F43 at low opacity (reads as light green), dashed accent1 outline
(prstDash dash), 344076 high, bold 12pt accent1 text centred: Humanoids spans
columns 1 to 2 (left 548421, width 7369506), Quadruped and Drones span columns
2 to 3, AMR sits on column 3. They stack under the first row in their own band
(tops 3193775, 3728707, 4263639, 4798570, pitch 534932), each one a row of its
own with no row label.

What it would take:

- field on the table unit: `spans: [{label, from, to, row}]`, `from` and `to`
  1-based data columns, `row` the data row the band follows (or a dedicated
  band row inserted at that position);
- geometry: a rounded rectangle from the left of column `from` to the right
  of column `to`, 344076 high, centred in a band row whose height the plan
  reserves (one band row per span, pitch 534932); the label an axis-style text
  in emphasis colour; fill emphasis colour at 20 percent luminance tint, dashed
  emphasis outline;
- plan: each span adds a row to the table (an empty row with no label) so the
  bands consume table height like any row, and the leftover share-out keeps the
  bottom on the footer rule;
- gates: the bands are named shapes (table_<id>_span_N) with their text in
  the payload, like the highlight tag;
- cost: a plan change (band rows in plan_content_table), a draw block of about
  60 lines, intent validation (from <= to, within the columns), one selftest
  block, PAGE_INTENT.md; the risk is the empty rows reading as gaps when the
  page has few spans, which the reference avoids by giving each span a row of
  its own.

## 3. The side comment box (page 47): BUILT 2026-09-15

Owner ruling 2026-09-15: cost medium, worth doing. Built as a text unit with
`aside: right` (engine/build_table draw_aside; plan_content_table narrows the
region). As built: one aside per page, head and words required, form
paragraph (sentences joined) or bullets (house bullet); the table region
gives up the card width 1850554 EMU plus a gutter of 496620 (measured: card
left 9836003, last column right 9339383); the card runs from the axis top
(the table top when there is no axis) to the table bottom, fill bg1, the
reference's outer shadow (blur 50800, distance 59227, direction 5400000,
black at alpha 43137) declared in mapping data_table.table_style.content.aside
so the brand gate reads it as a declaration; insets 36000; the head bold in
the first emphasis colour (the reference prints it italic accent1, house
style has no italics), the body in dk1 at the content size. The chevron is
not drawn. The card text is plain (no markers); the unit's source still
enters the page's claim set. The research reading follows.

What the page holds: a white card right of the table (Rectangle 70, left
9836003, top 1501946, 1850554 x 4681099, fill bg1, outer shadow blur 50800
dist 59227 alpha 43137), a header text box on top ("This time may differ",
12pt bold italic accent1, 1896533 x 276999), a chevron pointing at it
(accent1, 248068 x 497414) and a bullet text box (Rectangle 41, 12pt, 1839997
x 1636296) holding three bullets. The table gives up the width: its data
columns end at 9339383 instead of 11676000.

What it would take:

- a text unit beside the table unit, with `head` and `words`, placed by a
  page-level field `aside: right` (or a table-unit field `comment: <text unit
  id>`), so the writer keeps the rail vocabulary already in use on chart pages;
- geometry: the table region narrows to (content right minus card width
  1850554 minus a gutter 496620, as measured: 9836003 minus 9339383), the card
  takes the right strip from the axis top to the table bottom; the head at the
  content size bold in emphasis colour, the body as the rail body (bullets);
- the chevron is decoration and is not drawn;
- gates: a named shape group (table_<id>_aside_card / _head / _body) in the
  payload; the typography gate reads the body at the content size; the plan
  narrows cx before it computes the columns, so a table that no longer fits
  refuses with the usual text;
- cost: page_intent (a second unit kind allowed on data_table, the narrowing
  in plan_at), build_table (draw the card, a shadow needs one effectLst write,
  which the brand gate must accept: today the gate reads fills and lines,
  so a shadow is neither blocked nor declared), one selftest block, docs; the
  open question is whether the card is a rail (chart pages) or a table aside,
  which decides where the words live in the intent.

## 4. WITHDRAWN: card columns (page 27)

Owner ruling 2026-09-15: withdrawn, not to be built. The cost is the highest
of the three and the design breaks the single-table assumption that the
address grammar, the handfill resolver and the manifest rest on (gutters
between data columns are either empty native columns the resolver must skip
or one table per card). The reading below is kept as the record of what the
page holds.

What the page holds: one white rectangle per data column behind the cells
(Rectangles 60 to 63, 1696999 x 2890656, fill bg1, outer shadow blur 50800
dist 70870 dir 5400000 alpha 43137), a header block per column on top
(Rectangles 21 to 24, 1697002 x 413996, gradient bg1 to bg2 vertical, 12pt
bold tx1 centred), row labels right-aligned bold 12pt in a label column
outside the cards, plain 11pt centred cells, and the last row on every card
filled accent3. The columns are separated by gutters of 512577 EMU; the cards
overhang the header by 25016 on two of the four columns (hand placement).

What it would take:

- field `cards: true` on the table unit;
- geometry: the plan reserves a gutter between data columns (512577), the
  header row takes the card header style (gradient bg1 to bg2, tx1 bold) in
  place of the green header, and one rectangle per data column is drawn behind
  the table from the header top to the last row's bottom with the reference's
  shadow; the label column stays outside the cards;
- the native table cannot hold gutters between columns, so the gutters would be
  empty white columns of 512577 with no fill and no text, which the address
  grammar (c1..cN) must skip; alternatively one native table per card, which
  breaks the single-table assumption of the handfill resolver and the
  manifest;
- gates: the brand gate does not read shadows (see section 3), the typography
  gate reads cells as today, gate 0 is unaffected;
- cost: the highest of the three: the plan gains gutter columns and a card
  header style, the resolver gains skip columns, the builder gains the shadowed
  rectangles behind the table (z-order: add before the table or move the
  table's element after them), docs and selftests; the reference also mixes
  11pt cells with 12pt headers, which the one-size-per-page rule refuses.
