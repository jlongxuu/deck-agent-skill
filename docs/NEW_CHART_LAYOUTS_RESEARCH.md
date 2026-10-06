# Waterfall, combination chart, chart-plus-table page, forecast columns: what is possible, what needs the master

Owner order 2026-09-15. Research and preparation only: no code changed, the
master untouched (sha256 fced1a28ed5ddbe9beda77a21e2e72fb2490ec1ab29c72b4d6233223bc8d374c
before and after). Sources read shape by shape: build/reference/"Battery market -
Extract Esther.pptx" page 1 (two stacked columns), "210726 - narratif Sunwoda -
vsent2 (1).pptx" page 2 (one stacked column, two categories), every think-cell
data model in the eight reference decks, think-cell's installed .ppttc schema
and sample (/Library/Application Support/Microsoft/think-cell/ppttc/), the
think-cell manual pages on JSON automation, waterfall charts and column/line
charts, and the master's 18 pages.

## 1. The .ppttc contract and which chart types it fills

What the contract is (ppttc-schema.json, draft-04, read 2026-09-15): an array
of `{template, data}`; `data` is an array of `{name, table}`; `table` is an
array of rows; a cell is `null` or an object with exactly one of `string`,
`number`, `percentage`, `date` (a restricted ISO date pattern), plus an optional
`fill` (`#RRGGBB` or `rgb(r,g,b)`). Nothing else: no chart type, no label
setting, no axis, no format. The manual (JSON data automation) says the
automation fills "charts and other elements with an AddRangeData name" and that
the table follows "the chart's specific datasheet layout"; it lists no chart
types. The chart TYPE therefore comes from the think-cell object in the
template, never from the JSON.

Two things think-cell's own sample does that our writer never does and our
validator (engine.render.validate_ppttc) refuses: a single-cell table for an
automation text field (`[[{"string": ...}]]`), and ragged rows or a series row
with a `null` name. Our contract is a strict subset of think-cell's; that is
fine for our charts and is recorded here so nobody reads a refusal of the
sample as a think-cell limit.

Measured on this machine (engine.fill_chart.fill, 2026-09-15):

| chart object in the template | think-cell class / code | filled from a table? | evidence |
|---|---|---|---|
| stacked column (page 1 of the master) | CSequenceChartSE ect 0 | yes | every built chart page |
| single-series column (page 16) | CSequenceChartSE ect 0 | yes | every column_simple page |
| stacked AREA chart (think-cell sample template, LeftChart) | CSequenceChartSE ect 13 | yes, filled today: 3 series x 3 dates, PNG exp_area_filled.png | positive control with a non-column type |
| line chart | CSequenceChartSE ect 1 (Robotisation VF pages 7, 9, 38; exec sum 6; Verkor LFP 7) | not measured: none of them carries an automation name | same datasheet format as columns per the manual ("the data sources of line charts, stacked column and bar charts, and combination charts have the same format") |
| waterfall (build-up / build-down) | none in any reference deck (scan of 8 decks, 91 think-cell chart models: stacked, clustered, line, area, scatter, bubble only) | NOT MEASURED | manual: subtotals are "created with an e (for equals)" in the datasheet; whether `{"string": "e"}` in the JSON is read as that marker is the open question |
| combination (column + line, one or two value axes) | none in any reference deck | NOT MEASURED | manual: a series becomes a line through the mini toolbar (select a segment, choose Line); a line gets its own axis with "Set to Right/Left Axis" from the line context menu or "Add Second Y Axis" from the chart context menu; the datasheet format is the columns' |

Verdict for A and B: the contract can address any think-cell chart that has an
automation name, so both are fillable IN PRINCIPLE, and the manual gives the
waterfall marker. Neither is measured, because no waterfall or combination
object exists anywhere on this machine and think-cell objects cannot be created
by script. The measurement needs a hand-built target (section 5); until it is
done, A carries one open question (the `e` cell through JSON) and B carries one
(does the fill keep the line series and its axis assignment when the row count
matches the template).

Experiment plan, once the target exists (all in scratch, gate 0 before any
PowerPoint open, documents closed `saving no`, files deleted after):

1. waterfall: table `[[null, 2024, "Additions", "Closures", 2030], ["Capacity", 100, 30, -20, {"string": "e"}]]`;
   expected: four columns, the last a total reaching the baseline, labels 100 /
   +30 / -20 / 110; if `e` is refused or printed as text, the fallback is to
   send the computed total as a number and mark the total column visually
   (section 3's mechanism), which loses think-cell's live recomputation but
   keeps the page fillable;
2. combination: table with two series rows, `Annual additions` and
   `Cumulative`; expected: the columns and the line both take the new values
   and the line keeps its right axis; if the axis assignment is lost, the
   template setting did not survive the fill and B needs a second template
   per axis mode.

Side finding, fill colours: think-cell's sample fills a `Pending` segment red
through `"fill": "#ff0000"` and the fill rendered red today. The manual: "to
apply datasheet fill colors to chart features, in the PowerPoint template,
select Use Datasheet Fill". Our 2026-09-13 measurement ("think-cell ignores the
fill key") therefore describes our templates' colour-scheme setting, not the
contract. The pipeline's colouring stays on the data points (section 3), which
needs no master setting and takes theme roles.

## 2. Item C: a left-chart, right-table page in the master

The master's 18 pages: the two chart pages (1, 16) split the body into a chart
column (frame 1284288 to 6665913, or 481013 to 6654800) and a text rail
(6910386 to 10922000); page 11 main_with_sidebar splits the body into a main
block 550863 to 8865705 (8314842 wide, 75 percent of the content width) and a
sidebar 9281786 to 11866866 (2585080 wide): that is the only left-big,
right-small body in the master, and it holds two text placeholders and no
think-cell object. No page has a chart beside a table region.

So there is a geometric base (page 11) but not a usable one: a think-cell chart
cannot be added by script, and the pipeline builds a native table only into a
`slot_table_region` rectangle (data_table). Two ways forward:

- new master page (section 4, page 21): a hand duplicate of page 1 with the
  chart frame widened to two thirds and the rail replaced by a
  slot_table_region rectangle; the pipeline then needs a small change (a table
  unit allowed beside a series unit on that layout, the table built into the
  region as on data_table);
- no master change: keep the chart pages and build a native table INTO the
  rail region (6910386 to 11662652, 4752266 wide) in place of the insights
  text. Cheaper (code only), but the chart stays at 48 percent of the content
  width, not two thirds, and the table holds two data columns at most under
  the 900000 EMU minimum column width. Recommended only if the two-thirds
  proportion is negotiable.

## 3. Item D: history versus forecast columns on one chart

Mechanism in hand: engine/chart_colors.py writes `c:dPt` elements (one per
series and category) with a theme colour into the chart's own XML after the
fill, and reads them back; PowerPoint renders them (owner-accepted since
2026-09-13). Measured today on a copy of the Germany scrap page (five series,
three years), categories 2024 and 2025 marked as forecast:

| variant | XML written per point | result (PNG in the session scratchpad) | verdict |
|---|---|---|---|
| tint | `schemeClr` of the series' own role with `lumMod 40000` + `lumOff 60000` | 10 points, gate 0 PASS; forecast columns render in the same hue at 40 percent, history columns unchanged | works; the white value labels on the pale segments lose contrast and must switch to dk1 |
| pattern | `pattFill prst="wdUpDiag"`, foreground the series role, background bg1 | 10 points, gate 0 PASS; hatched columns render | works technically, the labels over the hatching are illegible: not recommended |

Cost of the tint path: a series-unit field `forecast_from: <category>` (or
`forecast: [categories]`), about 60 lines in chart_colors (a tint variant of
set_point_fill taking the series' current role), a label-colour step in
chart_labels for the labels inside the tinted columns (they are text shapes,
matched by x range to the column), the return line, PAGE_INTENT.md, one
selftest block. No master change, no new template. Two caveats to measure
before it ships: the brand gate must read a tinted schemeClr as conformant
(lumMod/lumOff on a theme colour is the same construct the rating cells use),
and think-cell's re-layout after a frame move may rewrite the chart XML and
drop the dPt entries (the label text survived that move on 2026-09-15; the
data-point fills were not part of that experiment). The alternative through
the .ppttc `fill` key needs the master charts switched to "Use Datasheet Fill"
and takes hex values, which the brand gate refuses unless declared: not
recommended.

## 4. Build specifications for the master hand session (pages 19, 20, 21)

Common rules (from the built pages, not from the reference decks): content
frame left 550800, right 11676000; title box bottom 981074; first body element
top 1436085 (title + 455011); footer rule 6453188; body bottom 5998177 (rule
minus 455011). Every new page is a PowerPoint-native duplicate of an existing
page (slide sorter, right-click, Duplicate Slide; the 2026-09-07 incident rules
out any zip-level clone), moved to the end. Think-cell frames have no numeric
fields: position them with the guide-rectangle method of MASTER_SESSION_STEPS
Item 9 (a temporary rectangle at the target Size & Position, drag the frame
handles to its edges, delete the rectangle). Slot names in the Selection Pane
exactly as written, `slot_` lower case. Think-cell chart names through the
think-cell context menu of the chart (the automation name), exactly
`chart_main`. Sample data in every datasheet, never client figures.

### Page 19 (after page 18): waterfall_with_insights

- Duplicate page 1 (stacked_column_with_insights). Keep slot_title,
  slot_left_header, slot_right_header, slot_right_body, slot_footnote as they
  are (same names, same positions).
- Delete the stacked chart (the think-cell object named Chart 7 in the
  Selection Pane, plus its "think-cell data - do not delete" partner stays:
  think-cell manages that one, leave it).
- Insert > think-cell group > Elements > Waterfall (build-up). Frame target:
  left 1284288, top 1908175, width 5381625, height 4265613 (the same frame as
  Chart 7; 3.57 cm / 5.30 cm / 14.95 cm / 11.85 cm). Guide rectangle at those
  numbers, drag the frame to it.
- Datasheet (double-click the chart): categories row `2024 | Additions |
  Closures | 2030`; one series row `Capacity` with `100 | 30 | -20 | e` (the
  `e` makes the last column a total to the baseline). Leave the segment labels
  on (values), percentages off, one decimal as think-cell defaults; the label
  settings are page decisions handled after the fill (chart_labels).
- Name the chart `chart_main` (think-cell context menu).
- Nothing else on the page changes.

### Page 20 (after page 19): combo_column_line_with_insights

- Duplicate page 16 (column_simple_with_insights). Keep every slot as it is.
- Delete the think-cell chart named Chart 12.
- Insert > think-cell group > Elements > Stacked (column). Frame target: left
  481013, top 1908175, width 6173787, height 4211638 (the Chart 12 frame;
  1.34 cm / 5.30 cm / 17.15 cm / 11.70 cm).
- Datasheet: categories `2026 | 2027 | 2028 | 2029 | 2030`; series
  `Annual additions` = `10 | 15 | 20 | 25 | 30`; series `Cumulative` =
  `10 | 25 | 45 | 70 | 100`.
- Select one segment of the Cumulative series, mini toolbar, choose Line.
  Select the line, context menu, "Set to Right Axis" (or chart context menu,
  "Add Second Y Axis"), so the cumulative line reads on its own axis at the
  right. Keep value labels on the columns and on the line points.
- Name the chart `chart_main`.

### Page 21 (after page 20): chart_with_table

- Duplicate page 1. Delete slot_right_header and slot_right_body.
- slot_left_header: Size & Position, width 7403452 (right edge 7967600, the
  two-thirds line), position unchanged (564148 / 1197864).
- Chart 7 frame target: left 1284288, top 1908175, width 6683312 (right edge
  7967600), height 4265613 (3.57 cm / 5.30 cm / 18.56 cm / 11.85 cm). Guide
  rectangle, drag the right handle. Keep the chart's name `chart_main` and its
  sample data.
- Insert > Shapes > Rectangle: position 8422611 / 1436085, size 3253389 x
  4562092 (23.40 cm / 3.99 cm / 9.04 cm / 12.67 cm), no fill, no line; name it
  `slot_table_region` in the Selection Pane. This is the table area the
  pipeline deletes and rebuilds (as on page 17); at the 900000 EMU minimum
  column width it holds a label column plus two data columns.
- Gap between chart column and table: 455011 (7967600 to 8422611), the house
  gap.

After the session, my programmatic half: three rows in brand/dwdg/layouts.yaml
(pages 19, 20, 21 with the names above), three mapping.yaml entries copied from
the chart pages (page 21 adds a table_region element and takes data_table's
table_style.content), split, mapping-sync, selftests, then the two experiments
of section 1 against the new templates.

## 5. Backup and the four gates (re-derived from MASTER_SESSION_STEPS and the gate code)

Backup before the first click (a name that does not collide with today's
earlier backup .bak_20260915, which holds the pre-session sha b039d48e):

    cp brand/dwdg/master_all_layouts.pptx brand/dwdg/master_all_layouts.pptx.bak_$(date +%Y%m%d)b
    shasum -a 256 brand/dwdg/master_all_layouts.pptx.bak_$(date +%Y%m%d)b

Expected sha of the backup: fced1a28ed5ddbe9beda77a21e2e72fb2490ec1ab29c72b4d6233223bc8d374c.

Execution order gate 1, gate 4, gate 2, gate 3 (split refuses an unstamped master):

gate 1 (machine, on the saved master):

    cd ~/dwdg-deck && shasum -a 256 brand/dwdg/master_all_layouts.pptx
    python3 -c "
    from engine.verify_stamp import package_structure_violations
    from engine.split_layouts import dangling_rids, slide_count
    p='brand/dwdg/master_all_layouts.pptx'
    print('slides', slide_count(p))
    print('gate0', package_structure_violations(p) or 'PASS')
    print('dangling', dangling_rids(p) or 'PASS')"

Success: `slides 21`, `gate0 PASS`, `dangling PASS`; gate 0 also refuses two
slides sharing one tags part, which is exactly what a zip-level clone produces
and a PowerPoint duplicate does not. Readback of the new pages (slots present,
one think-cell chart frame each, slot_table_region on page 21 at the numbers
above) is a script I run and paste.

gate 4 (owner): open the saved master in PowerPoint, no repair prompt, no dialog,
21 pages, pages 19 to 21 as specified, close without saving, append the stamp
row to brand/dwdg/verified.yaml with the gate 1 sha and your sentence; check with
`python3 -c "from engine.verify_stamp import require_stamp; print(require_stamp('brand/dwdg/master_all_layouts.pptx'))"`.

gate 2 (machine): after I add the three manifest rows,
`python3 engine/split_layouts.py` (expect the stamp line, `gate 0 clean`, 21 `ok`
lines, `21 layout(s) written and verified`, provenance sidecar) then
`python3 engine/split_layouts.py --check` (`21 layout(s) checked`).

gate 3 (machine): readback of the three new templates (slot inventory, frame
geometry, chart name chart_main in the think-cell model), `python3
qa/qa_mapping_sync.py` PASS after the mapping entries, the selftest suite, and
the two fill experiments of section 1 with their PNGs.

## 6. Wired (2026-09-15, after the stamp): units, shapes, renderer

- waterfall unit (page_intent KINDS / KNOWN_UNIT): `steps` validated (three
  or more, `total` only last, signed numbers), the claim is one series row
  with `waterfall_total: true` when the end is the computed total; the
  renderer (engine/render.series_to_table, chart_type waterfall) sends the
  signed steps and the `e` cell. Shape `bridge` in config/argument_shapes.yaml;
  mapping shapes [bridge] on waterfall_with_insights; the deck-type pool
  (config/deck_types.yaml rfp_response allowed_layouts) lists the three pages.
- series `line_rows`: exactly one row (the template draws the last datasheet
  row as the line), written last; the fit rule sends such a unit to
  combo_column_line_with_insights (shapes [trend]) and refuses it on the
  column layouts; percentages default off.
- chart_with_table (shapes [trend, contrast]): a series unit plus a table
  unit, no text units; the table follows every native-table rule inside the
  3912025 EMU region (a label column plus two data columns at the 900000 EMU
  minimum; three data columns refuse with the minimum-width sentence).
  Reason for hanging it on trend and contrast instead of a new shape: the
  argument is still the chart's (a movement or a difference); the table
  details it. A shape named after a layout would mix the two vocabularies.
- native data labels (item 4.1): the two new charts print most values as the
  chart's own data labels; engine/chart_labels.format_native_labels writes
  `c:dLbls/c:numFmt` (0 or 0.0) per series with showVal; measured on the
  rendered pages below (section 7).
- header clearance (item 4.2): build_page's finishing stack reads the
  tallest tagged value label (or the chart frame top when the labels are
  native) against slot_left_header's bottom and prints a `header` line, which
  render_page returns; reported, never blocked.

## 7. Measured on the rendered pages (2026-09-15 / 16)

- waterfall page (europe-s-operating-cell-capacity-could-2): steps 200 / +150
  / +400 / -250 / total -> think-cell draws 500 to the baseline; labels are
  the chart's own data labels (per-point c:dLbl with showVal, series-level
  showVal 0), formatted "0" by the pipeline; the first render sent the long
  caption as the series name and think-cell reserved a wide gutter for it,
  the second sends an empty series name and the plot fills the frame; header
  check reports the frame top 1641475 rising 190849 EMU into the header band
  (the labels' positions are not in the file), reported, not blocked.
- combination page (annual-capacity-additions-in-europe-peak-5): columns
  40..30, line 240..530 on one axis, labels on the marks, 9 native labels
  formatted "0", 3 tagged labels rewritten; header check clear by 1114076.
- chart_with_table page (european-battery-demand-grows-across-three-2):
  stacked chart left, native table (3 rows x 2 data columns) in the region
  7640638..11552663; the first render aligned the table to the title's left
  edge and covered the chart (align_left_to is now off on layouts with a
  chart); header check clear by 109189.
- native label decimals: numFmt "0.0" renders 200,0 (comma) on this French
  PowerPoint; "[$-409]0.0" (en-US locale tag) renders the same comma. The
  decimal separator of native labels follows PowerPoint's locale, so
  decimals 1 on the waterfall and combination layouts prints a comma here;
  the return says so. Integers ("0") are unaffected.
- the renderer's multi-column comparison refusal does not apply to the
  combination chart (two rows are a column and a line, no stack, no band).

## 8. Item D built (2026-09-16): forecast columns

`forecast_from: <column>` on a series unit (validated: one of the columns,
not the first). After the fill, build_page tints every data point from that
column on with the series' own theme colour at lumMod 40000 / lumOff 60000
(engine/chart_colors.tint_points, read back by point_tints) and turns the
tagged value labels inside those columns to the text colour
(engine/chart_labels.recolour_labels_in_columns; the label boxes are matched
to columns by the category labels' x centres). The chart header's unit line
reads "<unit> (forecast from <column>)": one bracketed qualifier, no comma,
no judgement, and no third header line, which would push the header band
into the tallest label. The brand gate result and think-cell's behaviour on a
selection and a move are recorded in the roadmap entry of the day.

Header clearance since the same day: a chart that prints any of its values
as its own data labels (per-point c:dLbl with showVal: the waterfall and the
combination templates) is measured on the PowerPoint export, the topmost
dark pixel inside the chart frame's x range against the header's bottom
(engine/chart_labels.ink_top_in_png, build_page._header_line_from_png); the
frame top is no longer used as a stand-in. Charts whose labels are tagged
text shapes keep the exact file positions. Both report, neither blocks.

