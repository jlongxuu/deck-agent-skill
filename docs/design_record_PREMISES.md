# record claim type - standing premises (collected before design starts)

Owner-set premises the design document MUST carry in its premises
section. Collected 2026-09-01; the design itself has not started.

1. **Adoption-cost ceiling (revision_01 s37).** The pipeline's structural
   demands on research.md must never exceed what handing the same
   document to a general-purpose model requires. Consequence for record:
   if record extraction only supports table-shaped source text, a prose
   competitive section still yields scalars and statements - it just
   yields no record, and the rest of the document still builds pages.

2. **The classification layer is a record special case, not a second
   system.** c403's three axes (feedstock origin / processing depth /
   acquisition mode) valued per company have exactly record's entity x
   attribute structure: axes are columns, entities are rows. If record
   is designed right, the classification framework needs no separate
   machinery. (Owner ruling with the section-6 review.)

3. **Motivation on record (owner review of section 6, 2026-09-01).**
   All four series in section 6 are two_point comparisons, which BQ3
   bars from charts; every other numeric claim is a scalar. Section 6
   therefore contains NOT ONE chartable series: a competitive page can
   only be a table page. This is the direct case for the record type
   (binding one company's six attributes into one row - nothing does
   that today) and for table capacity beyond table_block's grid
   with no group-header rows. [CORRECTED 2026-09-04 against the master
   p10 as built: the VISUAL grid is 5 columns (a shared rail + 4 cell
   columns) x 5 data rows, but the rail is one shape spanning all rows,
   not per-row cells - the FILLABLE grid is 5x4. The "5x5" this premise
   originally stated counted the rail as a fillable column, which it is
   not; design_table_type s1's 5x4 is the correct fillable count.]

4. **Sequencing (owner).** The section-6 human review (99 draft claims)
   comes first; record second. The loader's unknown-type quarantine
   (N30, shipped 2026-09-01) precedes record's landing so two
   registries never need a cannot-fail upgrade order.

5. **Columns declare their basis; claims match the demand** (owner
   revision M3, 2026-09-01). Direction reversed from the first draft of
   this premise: comparability_basis is not only a property of the
   value - it is a property of the COLUMN. A record table's column
   declares which basis it wants, and a claim that does not satisfy it
   cannot enter - demand declared first, supply matched to it, the same
   division of labour as chart_picker matching data shapes to layouts.
   The claim-level field (shipped 2026-09-01, M1 grades: two known
   bases in a column BLOCK, a null WARNS for the frame-locker) plus the
   table_block after-the-fact gate are the PATCH layer; record is the
   native layer where the constraint is a type invariant checked at
   construction.

6. **The strongest motivation on file** (owner, 2026-09-01, verbatim
   ruling): the prose-cell blind spot is unfixable in the patch layer -
   a table_block cell without a {{reference}} contributes nothing to
   any column check, so the comparability gate can only see what cells
   cite. A structure whose cells ARE claims (record) has no such blind
   spot by construction. Owner's ruling (translated): "the blind spot -
   prose cells invisible to claim references - cannot be fixed, and is
   itself the argument for record." The single most concrete motivation
   so far.
