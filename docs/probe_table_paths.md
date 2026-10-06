# Probe: two machine paths for the competitor table page

Investigation only (owner order 2026-09-02): no layout built, no
production code. Probe artifacts: build/pp_io/table_probe.pptx (built by
python-pptx from a template copy) and build/pp_io/table_probe.rt.pptx
(the same file after a PowerPoint save-as round-trip with the think-cell
add-in loaded). Probe scripts were session scratch; the decisive calls
and outputs are quoted here.

## 1. think-cell HAS a table object - but it is not what the reference used

- Installed: think-cell 14.0.38743 (tcaddin.plugin Info.plist).
- The bundled manual (en-table.html) documents a think-cell Table
  element: "tables consist of grouped text boxes that resize
  automatically based on their contents". It is a tc element group, NOT
  a native PowerPoint table.
- en-tables-with-datasheets.html: "All tables in think-cell are
  data-driven ... Whenever you change or add data, your think-cell table
  will reflect this. You do not need to manually add additional columns
  or rows." Dynamic rows/cols are native to the object (documented, not
  live-verified here).
- ppttc CAN fill tables: en-jsondataautomation.html says "For a chart
  **or table**, the `table` array contains sub-arrays that represent the
  element's datasheet." The installed ppttc-schema.json is
  element-agnostic ({template, data:[{name, table:[[cells]]}]}); the
  element must carry an AddRangeData name assigned in the tc UI.
- NO documented cell merge: zero occurrences of "merge" in either table
  manual page. A grouping band spanning all columns has no direct tc
  equivalent (closest: a styled full row, or a rectangle laid over).
- Reference deck evidence: BCM_-_DWDG_Proposal_v2.pptx slide 9 "Table
  15" is a NATIVE a:tbl graphicFrame. Its nvGraphicFramePr carries no tc
  tags and no tc extension; the slide's think-cell markers all sit on
  the separate "think-cell data - do not delete" bookkeeping shapes.
  DWDG built this table native while having tc (the deck is full of tc
  elements elsewhere). Whether that was "tc has no fitting object" or
  house habit is not decidable from the file; note that tc's OWN
  template library ships native a:tbl tables on 3 of the 5 slides of
  Tables.potx - even think-cell reaches for native tables for this kind
  of layout.
- BLOCKER for the tc path: none of our three _template pptx files
  contains a tc table element, and tc's sample template has charts only.
  Creating one and naming it (AddRangeData) is a one-time HAND act in
  the tc UI - same class as the existing named chart elements - and the
  ppttc-table path cannot be round-trip-tested until someone does it.

## 2. python-pptx native tables: every needed operation works (probe PASS)

python-pptx 1.0.2, all verified by running code against a copy of
column_simple_with_insights.pptx:

| operation | API | result |
|---|---|---|
| create table | slide.shapes.add_table(rows, cols, x, y, cx, cy) | PASS |
| row/col count | arguments to add_table | PASS (12 and 15) |
| cell text | table.cell(r,c).text / text_frame runs | PASS |
| column widths | table.columns[i].width = Emu(...) | PASS |
| row heights | table.rows[i].height = Emu(...) | PASS |
| merge cells | table.cell(0,0).merge(table.cell(0,3)) | PASS (gridSpan=4 in XML) |
| per-cell fill | cell.fill.solid(); fill.fore_color.rgb | PASS (E2F0D9 verified in XML) |
| fonts per run | run.font.name/size/bold/color | PASS |
| banding flags | table.first_row / table.horz_banding = False | PASS (matches reference tblPr) |

## 3. Style comes from per-cell formatting, not a table style

Slide-9 Table 15 facts (extracted from XML):
- tblPr: firstRow="0" bandRow="0", NO tableStyleId - the look does not
  depend on a table style. ppt/tableStyles.xml is byte-identical between
  the reference deck and our template (same default part), so nothing
  style-side blocks a native table in our template.
- Band rows (3x): gridSpan=6 merged cell, fill E2F0D9, text 007A33 bold
  Arial 9pt (sz=900).
- Data rows: no cell fill, black Arial 8.5pt (sz=850), first column
  bold-run once per row; zero explicit border elements.
- Explicit gridCol widths (6) and per-row heights (band 200000 EMU,
  data 360000 EMU).
Everything in that list is in the python-pptx PASS table above: the DWDG
look is reproducible per-cell.

## 4. s22 relation - EMPIRICAL: native tables are not tc-managed

- Static evidence: Table 15 carries no tc tags/extensions (see 1).
- Round-trip experiment: built table_probe.pptx (two native tables, 12
  and 15 rows, merged band, fills, fonts) from a template copy; opened
  it in PowerPoint with the tc add-in active; no modal dialog; save-as
  through PowerPoint's own serializer; closed BY NAME; verified closed.
  Result: both tables IDENTICAL on rows/cols/spans/texts/fills;
  qa_pptx.iter_text reads every cell including the 15-row tail (r14c3);
  think-cell marker count on the slide unchanged (4 before, 4 after -
  all four are the template's own bookkeeping). No silent rollback.
- Note: a plain in-place `save` of the UNMODIFIED file did not rewrite
  bytes (sha unchanged, save reported ok) - a no-op save, not a denial;
  the save-as run is the serializer proof.
- Verdict: the native table object is OUTSIDE the s22 tc-frame
  prohibition. s22 stays untouched for tc frames.
- The tc-table half of this experiment is BLOCKED on the hand act in 1.

## 5. Dynamic row/col cost - the core advantage holds (native path)

The probe builds the 12-row and the 15-row table from the SAME function
with the row count as an argument. No hidden shapes, no prebuilt maximum
grid, no manual width redistribution: column widths are set per column
in code and rows exist exactly as many as the data has. The 150-shape
hide-and-reflow cost that killed the hand-layout path does not exist on
this path.

## 6. Chain fit (analysis, not built)

- Page chain: the chartless A path (clone template, write content,
  postprocess) gains one step: build the native table from the
  TableClaim's rows (reference cells rendered via render_claim, so tier/
  approx/basis ride along). storyline already has requires_table (M4).
- Addressing: per-cell payload keys (e.g. table:competitors:r2c4) make
  cells first-class slots. The as-built manifest stores rendered slot
  names+texts from the payload, so hand-fill protection covers table
  cells with NO mechanism change; tc zones stay excluded by
  construction.
- qa: qa_pptx.iter_text walks all a:t in slide XML - table cell text is
  already inside the QA net (verified on the probe, before and after the
  round-trip).

## Verdict

RULED (owner 2026-09-02): native path chosen; the tc half of the s22
experiment is NOT built (three recorded reasons: no grouping-band
equivalent in tc tables - decisive on its own; reference deck and tc's
own library both use native; the tc path's hand-act prerequisite
contradicts the purpose of this probe). tc facts in section 1 stay on
file for the future, marked not live-verified.


The native-table path (python-pptx) is VIABLE on every count checked:
creation, styling to the DWDG look, dynamic size, s22 safety
(empirical), qa coverage, manifest coverage. The tc-table path is real
but second: ppttc can fill it and rows are dynamic by design, yet it has
no documented cell merge for grouping bands, needs a one-time hand act
(insert + AddRangeData name) before it can even be tested, and the
reference deck itself - and tc's own template library - use native
tables for this job. Hand-building a parameterized layout is not needed.
