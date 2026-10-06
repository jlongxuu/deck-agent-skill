# Design: the `table` claim type (full matrix)

Status: DESIGN ONLY, 2026-09-01. No code until the owner approves.
Supersedes the never-started `record` design; the owner ruled (with the
shape-closure answer and the page-9 manual exercise) to skip the row
special case and build the full matrix once.

## 1. Motivation

1. Section 6 contains not one chartable series (all four series are
   two_point comparisons, barred from charts by BQ3; everything else is
   scalar). Competitive pages are table pages, and the house table_block
   is a 5x4 grid with no group bands (measured 2026-09-01; re-measured
   2026-09-04: 5x4 is the FILLABLE grid - task/mat1/mat2/ex per row; the
   visual grid adds a shared rail column, which PREMISES p3 once counted
   as a fifth fillable column in error).
2. The manual rebuild of proposal-v2 page 9 from 184 confirmed claims
   (build/exercise_competitor_table.md) showed: ~7 of 10 data rows have
   their core figures, and the blockers are STRUCTURAL - three group
   band rows with no carrier, one row compressing four entities, five
   figures living inside other claims' caveats, a whole column whose
   values are country sets.
3. **The most direct value evidence on file** (owner, 2026-09-01): three
   cells of the hand-made reference table are WRONG, and the pipeline
   already blocks all three - EMR's row (figures the research itself
   marks unverified; do_not_cite), Scholz "~5 Mt est." (no source
   anywhere; conflicts with the claimed floor of 3 Mt), TSR "EUR 2.8bn
   (2017)" (stale; the registry carries 5.1bn 2022). A hand table
   silently ships these; the claim pipeline refuses them. The table
   type exists to extend exactly that protection to every cell.
4. The prose-cell blind spot is unfixable in the patch layer (premise 6):
   a table_block cell without a reference is invisible to every column
   check. A structure whose cells ARE claims has no such blind spot.

## 2. Constraints (owner-ruled, NOT optional)

The shape axis (cell / column / row / matrix) is closed ONLY under these
three conditions - they are what makes the closure real rather than
nominal, and they are requirements of this type:

- C1 **Typed, structured column keys.** A column key may be compound
  (metric x period). Flattening time into columns must not lose the
  time semantics chartability needs.
- C2 **Composite and entity-referencing row keys.** Row keys may be
  tuples (edges, plant-of-company) and may reference a shared entity
  vocabulary. Group bands are a grouping key column rendered as bands -
  never a special row kind.
- C3 **Declared invariants.** sum-to-parent (trees, waterfalls),
  ordering, endpoint reconciliation - stated on the table, checked at
  construction. A tree or a bridge is a matrix plus invariants, and
  without declared invariants they would return disguised as "new
  types".

Column comparability is a constructor invariant here, not a bolt-on
gate: each column declares unit and comparability_basis (M3: demand
first); a claim that does not satisfy the column cannot enter. The
table_block after-the-fact gate remains the patch layer for legacy
layouts only.

## 3. Shape axis: closed (recap of the owner-accepted argument)

Consulting page evidence is either a prose assertion (statement - outside
this family) or a set of values indexed by finitely many typed keys; any
k-ary indexed value set is a 2D relation under C1/C2/C3. Tested and
absorbed: time x entity x metric (compound columns), hierarchies
(self-referencing key + sum invariant), graphs/ecosystem maps (edge
rows), Sankey (OD matrix), bridges (ordered signed column + endpoint
invariant), 2x2 positioning (two attribute columns), gantt rows, n-ary
supply relations (composite keys). scalar = 1x1, series = N x 1,
record = 1 x M: degenerate cases, not separate types.

## 4. Cell value-structure axis: enumerated and closed (owner order, 2026-09-01)

The shape axis says how cells are indexed; this axis says what one cell
may hold. Everything added in recent weeks lives here, collected now so
it stops accreting piecemeal. Real page scenario per case:

| # | Structure | Real scenario | Today's carrier |
|---|---|---|---|
| 1a | **Ordered-domain atom**: numeric (with unit) or date | "5.11 Mt"; "Jul 2025" (Radius close) | scalar value + unit; ppttc date cells |
| 1b | **Unordered-domain atom**: categorical value from a DECLARED scale | Harvey-ball maturity "high/medium/low" on the R79 grid | scale = M2-style declared enum, per column |
| 2 | **Interval** (two-sided) | "1.6 to 1.8 Mt/yr" group volume | value / value_high |
| 3 | **One-sided bound** (floor/ceiling) | "more than 3 Mt" (c423); "up to 800 kt" | bound (N27) - ABSORBED HERE |
| 4 | **Approximation** | "roughly 10 Mt" (c454); "~4,300 staff" | N32's third category - ABSORBED HERE (no carrier yet; this design is where it lands) |
| 5 | **Set** of atoms over a shared vocabulary | "DE, CZ, UK; PL" footprint cells; Origin/Overlap columns of page 9 (the exercise's newly hit gap) | NONE today - new |
| 6 | **Prose** | Business-model cells ("Yard network + closed-loop offer...") | free text; on shape-built layouts, the known blind spot |
| 7 | **Reference** (the cell IS another claim's value) | A summary table quoting c412's 5.11 Mt; cross-table reuse without copy drift | {{cNNN}} inline refs; drift/snapshot machinery |
| 8 | **Empty, with a declared reason**: unknown / not-applicable / to-be-verified | OEM revenue "n/a" (not-applicable); reference's per-cell "tbv" marks (to-be-verified); plain unknown | NONE today as a typed cell - new (the reference deck hand-writes "tbv"; the pipeline's equivalent must be a typed empty, not prose) |

**Live confirmation of the closed value domain (owner, 2026-09-02).**
The first demand-driven run (c710, section 6, 12 entities) produced
seven feedstock_origin unknowns and ZERO cases of "evidence exists but
does not fit the four values" - c403's four-value domain held under
live fire. Four of the seven unknowns carried evidence for the OTHER
two c403 axes, which the spec had omitted (fixed by adding the columns,
an M5 spec change) - the gap was missing COLUMNS, never missing VALUES.

**N34a (owner 2026-09-02): the traceability asymmetry.** The three
axis columns (feedstock_origin / processing_depth / acquisition_mode)
are analytically the most valuable columns of the board - and they are
all categorical, where the LABEL is a framework word that never appears
in the source, so nothing machine-checkable tied them to a line while
the numeric cells all carried origins. Interim fix SHIPPED (2026-09-02):
scale-domain cells carry an `evidence` verbatim quote at extraction,
verified character-for-character against the entity's own lines, then
converted to origin_line and dropped - the quote is the traceability
carrier. The full fix (persistent per-cell evidence text, and the
absence-of-evidence marking below) is N34.

**N34 (todo, owner 2026-09-02): absence-of-evidence as a cell-level
marking.** The typed empty has three reasons (unknown / not_applicable /
to_be_verified); a FOURTH situation exists - a REAL value whose
judgement rests on absence of evidence (Galloo feedstock_origin=PCR-led:
"both" was excluded because the block names no PIR operation, not
because the text denies one - the forvia-c230 family). It is not an
empty; it is a weaker-evidence value. No carrier yet: table-level
caveats name the cell for now; a cell-level evidence marking is the
todo. Do not fold it into the empty reasons - the cell HAS a value.

**Metadata is a third, deliberately open axis** - unit, tier, source,
comparability_basis, origin, never_with_page qualify a value; they are
not value structures. Their openness is GOVERNED (unit enum grows by
ruling; bases are per-project human enums, never copied - M2/s37), so
"how many more times will we add" has the answer: shape axis - never;
value-structure axis - closed below; metadata axis - by governed enum
addition only, which is a review act, not a schema act.

**Closure argument for the value-structure axis.** A cell holds nothing
(case 8, with its reason typed), unstructured text (6), a pointer (7),
or structured data. Structured data over an ORDERED domain specifies a
region with at most two endpoints: point = atom (1a), both endpoints =
interval (2), one endpoint = bound (3), point-with-neighbourhood =
approximation (4) - order theory admits no fifth region form with <=2
endpoints. Over an UNORDERED domain: one element = atom (1b), several =
set (5). The two argument halves and the two atom cases now correspond
one-to-one (M1): a column declaring value_structures_allowed says 1a or
1b explicitly, so "does this column admit Harvey balls" is never
ambiguous.
Candidate ninths tested and rejected: a dated event ("acquired X, Jul
2025") = atomic date + prose; a distribution fan = interval or several
cells; "P10-P90" = interval; a compound like "~6.5 Mt steel; EUR 2.8bn
(2017)" is NOT a cell type - it is two cells forced into one box by
rendering, exactly what the column-comparability rule already forbids
(the exercise forces the Revenue column split); a nested mini-table in
a cell = a set or prose, or a second table; a formula/derivation mark =
lineage metadata (derived_from), not a value. No ninth found; declared
closed with the two-domain argument above.

## 5. Entity-attribute extraction (owner order: the bottleneck moves here)

Finding: four of page 9's six columns are non-numeric, and Origin sits
at 0/10 claimed while "Germany / France / Sweden" are all over the
source - the extractor's criteria have no slot for "a non-numeric
attribute of an entity"; value-in-source verifies numbers.

- **Criteria.** An entity-attribute claim is (entity, attribute key,
  value) where value is an atom or set from a declared domain (cases
  1/5) or a typed empty (8). DEMAND-DRIVEN (M3, same division as
  chart_picker): extraction receives the declared columns of a target
  table and harvests those attributes per entity - bounded, verifiable,
  and it never invents attribute keys. Free-range attribute harvesting
  is explicitly out: unbounded key invention is how mislabelling
  returns.
- **Statement vs attribute** ("Germany as TSR's origin attribute" vs
  the sentence "TSR is German"): the same underlying fact in two
  carriers. Rule: the attribute form is used when (a) the key is a
  declared column concept, (b) the value is an atom/set over a declared
  domain, (c) the atom is verbatim-traceable. A statement remains the
  carrier for assertions that do not decompose into (entity, key,
  atom). Never both silently: where a demand column exists, extraction
  proposes the attribute form and the REVIEWER rules (the nine
  statement-promotion precedent). Existing statements that are
  disguised attribute rows get promoted at review, not by machine.
- **Verification.** value-in-source generalises to atom-in-source:
  every atom (and every member of a set) must appear verbatim in the
  section body, entity-confirmed via the same block-head context
  machinery as locate_source_line (a bullet inherits its company).
  Typed empties: to-be-verified only from explicit source markers
  (research's "NOT VERIFIED"/"tbv"); not-applicable only from explicit
  statements ("n/a"); plain unknown otherwise. Tier rules unchanged
  (P2 requires a registered source; UNKNOWN refuses to guess).

## 5b. The table spec: a standalone artifact BEFORE extraction (M2 - proposal, owner to rule)

The demand-driven loop in s5 has an unstated origin: extraction
harvests "the declared columns of a target table", but the competitor
table's six columns are in no research file - an analyst chose them.
The first table's columns must be given before any extraction, and
nothing carries them today.

Proposal (for ruling):

- **Artifact.** A table spec is its own file, prior to and independent
  of extraction: row-key vocabulary, column keys with per-column
  domain / unit / comparability_basis / value_structures_allowed,
  optional grouping key, declared invariants. Lives in the project
  registry (claims/<project>/tables/<name>.yaml), hand-editable,
  diffable - registry material, human-owned like chapters.yaml.
- **Who writes it.** Same family as the R1 workstream question, with
  the sign flipped: R1 chose human-supplied (option b) because a model
  proposing a FACT fails by fabrication. Columns are not facts - they
  are analytical judgement - so the architect MAY propose: it drafts a
  spec (columns + per-column domain and basis suggestions drawn from
  the project's own bases enum, never invented), and A HUMAN CONFIRMS
  before extraction consumes it - M4 style, the proposal file is
  .proposed and the rename is the human act. No confirmed spec, no
  attribute extraction.
- **Validation on the proposal itself**: every suggested basis must be
  in the project enum; every domain in the closed value-structure
  vocabulary; row vocabulary named. The architect suggesting a basis
  that does not exist is a prompt for the human to extend the enum
  (a review act), never an auto-add.

**Schema scope consequence (owner instruction).** Until this ruling,
the table spec is NOT treated as an existing input: the schema below is
self-contained (a table claim carries its own columns), and only the
TYPE AND VALIDATION are implemented now - the extraction path waits for
the table-spec ruling.

## 6. Type sketch (structure only - schema approved 2026-09-01: types and validation first, extraction path held)

    table:
      id, tier-per-cell inherit rules, source, perimeter, caveats (as today)
      row_key: {vocabulary: <entity vocab>, arity: 1..n}  # C2
      grouping: optional grouping key column                # bands
      columns:
        - {key, label, domain: unit|date|scale|entity-set|prose,
           comparability_basis, value_structures_allowed}   # C1 + M3
      rows: {row_key_tuple: {column_key: cell}}
      cell: one of the eight value structures (s4), each carrying its
            own origin line and, where applicable, per-cell source/tier
      invariants: [sum_to_parent(...), ordered_by(...), ...]  # C3

  Construction-time validation: column basis/unit conformance (native
  form of the column gate), invariants, atom-in-source hooks, N30
  quarantine already protects old readers; magnitude, bound, and
  approximation rules apply per cell by construction.

## 6b. Standing stance: the pipeline never estimates (owner, 2026-09-02)

An empty cell STAYS empty. Estimates are the analyst's judgement and the
analyst's responsibility; a pipeline that fills gaps with estimates
smears that responsibility away. Same root as "rather empty than mixed"
(the comparability rule): a table full of typed empties tells the reader
"here is what we know we do not know" - a table padded with estimates
tells them nothing they can trust. The three empty reasons render
DISTINCTLY on the page (RULED 2026-09-02): to_be_verified renders
"tbv" and not_applicable renders "n/a" (both carried over from the
reference deck's own usage), unknown renders "n.d." (new; a dash is
barred by the house dash rule); a legend row at the table foot explains
all three. A blank cell reads as an oversight; a marked cell reads as
an honest boundary.

## 7. Acceptance

Rebuild proposal-v2 page 9 from the registry as the acceptance test:
10 entity rows + 3 group bands + scope note, 6 typed columns; the three
wrong cells (EMR row, Scholz 5 Mt, TSR 2.8bn-2017) must come out
BLOCKED or corrected, exactly as the pipeline already rules - the deck
must be unable to reproduce the reference's errors.

**Classification acceptance (M3, owner 2026-09-01).** The reference's
error is not only in three figures - c402 adjudicated that the table's
CLASSIFICATION mixes four non-exclusive standards. The rebuilt table
must not use that condemned scheme: the Player-type column is either
rebuilt on c403's three axes (feedstock origin / processing depth /
acquisition mode) or explicitly EMPTY with a stated reason - never the
old labels. The boundary that will be hit again, stated once here:
c403 is P3, so under s38 (the c445 pattern) **the DECISION to classify
by those three axes is thesis-carried and c403 is never a cited claim
on a client page - while each CELL VALUE on those axes ("PIR-led",
"pure trading", "in-plant") is an ENTITY ATTRIBUTE: extractable,
verbatim-traceable, tier-graded on its own evidence, citable like any
claim.** The framework is judgement; the placements are facts. A
rebuilt Player-type column therefore cites attribute claims per cell
and says "classified along feedstock origin, processing depth and
acquisition mode" in the thesis.
