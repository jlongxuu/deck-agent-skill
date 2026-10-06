# Design: data_table layout (native table, code-built)

Design only (owner order 2026-09-02) - no code until reviewed. Follows
the ruling recorded in revision_01 s45: native PowerPoint table via
python-pptx; probe evidence in docs/probe_table_paths.md.

## 1. Layout identity: a decorated shell page + a build-time table

The layout is BOTH, split cleanly: the master page carries everything
that is brand and geometry; the table graphicFrame does not exist until
build time.

**Master side (hand, one-time).** Page 17 of master_all_layouts.pptx,
name `data_table`. It carries: the usual title band / footer /
Preliminary tag (from the slide layout, as on every page), `slot_title`,
`slot_footnote`, and ONE rectangle named `slot_table_region` whose only
job is to declare the table's area. Geometry thus lives in the master
where a hand can tune it, not in code. This is a small hand act (a title
slot and one rectangle), not the 150-shape hand layout the probe was
commissioned to avoid.

**Build side.** The builder reads slot_table_region's xfrm, deletes the
rectangle (existing remove_on_build precedent), and constructs the
native table inside that area from the page's TableClaim. Nothing else
on the page is new mechanics: title and footnote fill as on every
chartless page.

**How it differs from the existing 16 and why that is declared, not
hidden:** every current layout fills PRE-EXISTING shapes; this is the
first layout where the pipeline constructs a shape. The nearest
precedent is the chart family, where think-cell constructs the chart at
fill time - the master carries a prototype, the object is born at build.
Here code plays think-cell's role, with s22 safety established
empirically (probe, revision_01 s22 exemplar).

**Registration.**
- layouts.yaml: `- page: 17 / name: data_table / note: ...` as usual;
  split_layouts.py produces layouts/data_table.pptx.
- mapping.yaml entry:

      data_table:
        template_file: layouts/data_table.pptx
        requires_table: true          # M4: storyline already refuses a
                                      # requires_table layout without a
                                      # `table:` binding on the page line
        relations: [board]
        preconditions: []             # not an ordered-sequence member
        table_style: {...}            # section 2
        elements:
          title:    {kind: text, order: 0, shape_name: slot_title, role: page_title}
          footnote: {kind: text, order: 90, shape_name: slot_footnote, role: footnote}
          table_region: {kind: table_region, shape_name: slot_table_region}

  `table_region` is a new element kind: postprocess treats it as
  remove_on_build; the table builder treats it as the geometry source.
- **relation `board` (new CJ6 member, needs owner sign-off):** entity
  rows judged against shared typed columns; the table IS the page's
  argument. None of the existing eight relations fits: not parallel
  (rows are not independent aspects of a thesis - they are peers on one
  comparison grid, and the parallel_rationale exclusions cannot be
  written), not single_subject_profile (many subjects), not reading (no
  chart as subject). If the owner prefers not to extend CJ6, the
  fallback is parallel + mandatory rationale, but the rationale would be
  boilerplate on every table page - the signal CJ6 exists to prevent.
- when_to_use draft: "Use when the page's evidence is one confirmed
  table claim: entities as rows, typed attributes as columns, grouping
  bands from the spec's grouping column. The table is the argument; the
  thesis states what the board shows. Requires a `table:` binding to a
  confirmed spec (M4). Avoid for rating grids against a fixed scale
  (table_block), prose panels (headed_columns), or anything whose rows
  are not registry entities."

## 2. Per-cell style: brand config in mapping.yaml, not code

Owner's lean confirmed: fonts, sizes, fills are brand assets, so they go
in the brand layer next to the layout entry that uses them:

      table_style:
        band: {fill: E2F0D9, color: 007A33, font: Arial, size: 9, bold: true,
               row_height_emu: 200000}
        data: {color: "000000", font: Arial, size: 8.5,
               row_height_emu: 360000, first_col_bold: true}
        borders: none                 # reference has zero explicit borders
        banding_flags: off            # tblPr firstRow=0 bandRow=0
        col_weights: {prose: 3, entity_set: 1.5, default: 1}

Values are the reference-deck facts from the probe (s3 of
probe_table_paths.md). Code carries logic only; a brand change is a
mapping edit, reviewable in diff.

Rejected alternative, recorded: sampling formatting from a hand-built
prototype table in the master. It keeps brand in the master but adds an
XML sampling parser and a second hand act, and the sampled values would
be invisible to review. Config is explicit and diffable.

Column widths are NOT hardcoded per table: region width is fixed by
slot_table_region; widths distribute by col_weights per column DOMAIN
(prose wide, entity_set medium, scale/unit narrow), overridable per page
line with an optional `col_weights:` field if a table ever needs it
(NOT IMPLEMENTED - no page has needed it; audit 2026-09-03 #6).

## 3. Capacity and degradation: block with numbers, never silently adapt

All limits derive from slot_table_region at build time - no magic
constants in code:

- **Row capacity**: max_rows = floor((region_cy - n_bands *
  band_height) / data_row_height). Overflow -> the page REFUSES to
  build, naming the numbers: "table needs 12 data rows + 2 bands =
  4.72M EMU, region holds 4.2M EMU (10 data rows)". No font shrinking
  (silent unreadability), no automatic page split (page composition is
  an architect/owner act, not a builder side effect). The named refusal
  hands the human exactly three options: split the page in the
  storyline, drop columns via table_columns, or enlarge the region in
  the master.
- **Column capacity**: min column width 900000 EMU (narrowest reference
  column is 1.28M); if n_cols * min_width > region_cx -> refuse with
  both numbers. c710's 9 columns in the reference-sized region (11.09M
  EMU wide) gives 1.23M average - above minimum, fits.
- **Cell text overflow**: estimated lines = ceil(chars /
  chars_per_line(col_width, 8.5pt)) as in the existing max_lines slot
  discipline; a cell whose estimate exceeds the row height -> refuse
  naming the cell address and the two counts. Prose cells are the only
  realistic hitters; the fix is a shorter rewrite (a review act on the
  claim, per the prose-cell rules), never auto-truncation.

## 4. Rendering rules for the eight value structures

All value-bearing renders go through render_claim / the same formatting
helpers, so tier, bound, approx and unit behavior stay single-sourced.
Live examples from c710 as it stands today:

| structure | rule | live c710 example |
|---|---|---|
| atom, ordered scale (1a) | scale label verbatim | Galloo.processing_depth -> "trading plus shredding" |
| atom, categorical (1b) | label verbatim | Toyota Tsusho.acquisition_mode -> "merchant purchase" |
| interval | "low-high unit" (en dash, one unit) | none in c710 today (rule stated for the schema, honestly unexercised) |
| bound | render_claim: "more than X" / "up to X" | via reference: Scholz.volume -> c423 -> "more than 3 Mt" |
| approximation (N32) | render_claim: "~X unit" | no c710 cell reaches one since the CMC re-key removed c475; registry-side render verified (c475 -> "~5 Mt") |
| set | members comma-joined, spec order | Derichebourg.acquisition_mode -> "in-plant, container collection, OEM-appointed channel" |
| prose | wrapped text, line-estimate capacity check (s3) | Stena.business_model |
| reference | render_claim(target) + superscript source marker; footnote via build_footnote | TSR.volume -> c438 -> "6.5 Mt" + marker |
| empty: unknown | "n.d." | TSR.footprint_overlap |
| empty: to_be_verified | "tbv" | EMR.volume |
| empty: not_applicable | "n/a" | Kuusakoski.footprint_overlap |

Plus the legend row (owner-ruled markers): a table-foot line "n.d. = no
data; tbv = to be verified; n/a = not applicable", rendered only for the
marker kinds actually present.

**Pre-render validation (live defect found while drafting this):**
Cronimet.revenue_eur references c465, which is a SERIES claim -
render_claim correctly refuses to inline it ("cannot be inlined into
prose"). The extraction-time reference check validated unit and entity
but not TYPE. Rule (SUPERSEDED 2026-09-02: a series target is legal WITH a point
declaration - cell @period or column series_point; no default): the
builder validates every cell BEFORE touching the pptx and refuses the
page listing all invalid cells at once. c465 must be re-pointed or the
cell emptied (reviewer's call) before the acceptance build.

## 5. Per-cell addressing: the honest expansion of "no mechanism change"

SUPERSEDED (owner amendment 2026-09-02): addresses hang on STABLE
names, never grid positions - `table:<spec>:<entity>:<colkey>`,
`band:<value>` - so inserting a band shifts nothing. Original text kept
below for the record.

Address form: `table:<spec_name>:r<row>c<col>` (0-based, row indices
over the BUILT grid, bands included), e.g. `table:competitors:r2c4`.

What genuinely needs NO change, with the reason:
- **Manifest schema and diff logic** (handfill.check_hand_edits,
  harvest, the identity mechanism): they operate on {slot_name: text}
  pairs and never inspect what a name denotes. A cell address is just a
  longer name.
- **Guard placement** (guard_hand_edits at build entry): unchanged.
- **tc/manual-zone exclusion**: still by construction - the manifest
  records only payload keys, and the payload only carries what the
  pipeline rendered.
- **qa text-level checks** (CJK, number-without-claim, fingerprints):
  qa_pptx.iter_text walks every a:t in slide XML, table cells included -
  verified on the probe file, before and after the PowerPoint
  round-trip.

What DOES change - one function, correcting my earlier "zero mechanism
change" claim:
- **handfill._slot_texts_from_pptx** resolves names via shape.name +
  text_frame. It gains a second address form: `table:<frame>:rNcM` ->
  find the graphicFrame by name, read cell(N,M).text (~10 lines). Diff,
  harvest, guard and schema stay untouched; the selftest gains a
  cell-address case (hand-edited cell detected; non-rendered cell
  ignored).
- **Builder payload**: the table builder emits one payload entry per
  rendered cell under these keys, so cells become first-class slots in
  the as-built manifest automatically.

**Footnote numbering across cells**: resolve.py already assigns
superscript markers in slot reading order and build_footnote dedups
sources by key. Table cells join the reading order row-major (title
first, then bands/rows top-to-bottom left-to-right, footnote last), so
markers stay continuous across cells and the sources line dedups as on
any page: 13 reference cells today, far fewer distinct sources.

## 6. Acceptance: one real page from c710, judged on mechanism

Build the page with layout data_table, table: competitors, and check the
s7 items (design_table_type.md):

1. **The three reference errors cannot reproduce**: EMR's figures render
   as "tbv" typed empties (the reference printed unverified numbers);
   Scholz volume renders "more than 3 Mt" via c423's floor (the
   reference asserted "~5 Mt est."); TSR revenue renders c439's current
   EUR 5.1bn (the reference carried 2.8bn from 2017). Each is checked by
   reading the built cells back and comparing against the registry
   render - not by eye.
2. **No c402-condemned classification**: no Player-type column exists in
   the spec; the axis columns are c403's declared scales; the axis
   DECISION stays thesis-carried (s38). Checked: built column heads ==
   spec labels, none of the condemned mixed labels anywhere in cell
   text.
3. **Grouping bands from the research's own sections**: bands render
   from source_section ("Verified players" / "Challengers outside the
   industry"), gridSpan across all columns, band style from
   table_style. Checked against the spec's grouping column, not against
   any threat-tier reading.

**Honest statement for the report, agreed up front**: feedstock_origin,
processing_depth and acquisition_mode are mostly typed-empty today
(46 unknown cells across the table), so the page will show large n.d.
areas. Acceptance verifies the MECHANISM - correct renders, correct
blocks, correct bands, footnote integrity, handfill coverage of cells -
not visual density. The known pre-build blocker is c465 (section 4);
the page must also carry the s40 evidence-boundary scope note as on the
data-product rebuild. [MARKING CORRECTED 2026-09-04: this was CLOSED on
2026-09-03 - the owner ruled the carrier is the table-foot notes row;
scope_note is digest-covered and live on the acceptance page (audit #15
records the closure). The stale "NOT IMPLEMENTED" here outlived the
ruling by a day and was caught by the rules inventory.]

## Heatmap, second kind: diverging discrete scale (RECORDED, NOT IMPLEMENTED)

Owner ruling 2026-09-03, design on record only. The live heatmap is
monotone (one hue, continuous light-to-dark). The second kind is a
DIVERGING DISCRETE scale: two hues each running light-to-dark from a
grey middle; the number of steps comes from the SPEC (never hardcoded);
each column declares WHICH END IS VIABLE; the number always stays
printed in the cell; the legend is GENERATED by the build, never
hand-drawn; and the grey middle band must be visually distinguishable
from the n.d. blank. Hue pair and step anchors are an OWNER pick at the
first live example. NOT IMPLEMENTED, and deliberately so: a branch with
no live example is an untested branch (the atom_ordered None lesson,
s27-variant rule 2026-09-03) - the mechanism gets built when the first
diverging column actually exists. mapping table_style reserves the
field position (heatmap_diverging, commented NOT IMPLEMENTED).

## Out of scope, stated

No automatic page splitting, no font shrinking, no column dropping by
code (all three are named refusals handed to a human); no changes to
s22 (tc frames stay hand-only); no architect-proposed specs (that flow
stays deferred); the overlap research and the page's actual storyline
placement wait on the owner as already ruled.
