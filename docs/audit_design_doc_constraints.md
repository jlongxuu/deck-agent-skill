# Audit: machine-decidable constraints in approved design docs

Ordered by the owner 2026-09-03 after the third instance of the same
disease (when_to_use prose with no machine consumer; chart_full's false
"verified" record; the design-s3 line-estimate check written but not
implemented and discovered only on impact). Scope: the four approved
design docs. For every machine-decidable constraint: the constraint,
whether it is implemented, and the verification point (function/test) or
the reason it is not. s34 now extends to design docs (revision_01).

Legend: IMPL = implemented with named verification point; DEFERRED =
explicitly not implemented, with a ledger entry or owner ruling; GAP =
written, not implemented, no marking - the disease this audit hunts;
FIXED-NOW = gap found by this audit and closed in the same pass;
MILESTONE = awaits an event (e.g. the validation document); PROCESS =
human-process rule, not machine-decidable (listed for completeness).

## design_table_type.md

| # | Constraint | Status | Verification point / reason |
|---|---|---|---|
| 1 | C1 compound column keys (metric x period) | DEFERRED | Owner ruling 2026-09-02 (series-point round): single-value columns take a point; composite keys stay the C1 TODO |
| 2 | C2 row arity 1..n, duplicate row keys refused | IMPL | models.TableClaim._table_valid; selftest_table "row arity enforced" |
| 3 | C2 row vocabulary named | IMPL | table_spec.validate_spec rule 3; rows checked against rows_expected at extraction (check_cells) and by M5 orphan-row reporting - not re-checked at registry load (extraction+M5 are the enforcement points by design) |
| 4 | C2 grouping = a column rendered as bands, never a row kind | IMPL | models (grouping must name a column); build_table.group_rows (contiguity refused); acceptance bands |
| 5 | C3 invariants checked at construction | IMPL (arithmetic) / DEFERRED (unit-column entry, N35) | The arithmetic is implemented and tested (models._check_sum_to_parent / _check_ordered_by; selftest via direct call). Since the 2026-09-03 numeric bar, unit columns hold only references, so the LOAD-time entry is dormant for them - the check must move to BUILD over resolved references. N35 trigger: the first invariant-bearing table |
| 6 | Column comparability as constructor invariant (a claim not satisfying the column cannot enter) | IMPL(partial) | Reference-target unit checked at EXTRACTION (extract_attributes.check_cells) and reference type/point at BUILD (build_table.validate_table); registry LOAD also cross-checks reference existence and basis (research.py - selftest_table "dangling reference cell rejected" / "reference basis mismatch rejected"). Correction 2026-09-03: the load layer does more than first audited |
| 7 | comparability_basis must be in the project enum | IMPL | table_spec.validate_spec (M2) |
| 8 | Cell kinds closed; fields must match kind | IMPL | models.TableCell._fields_match_kind; selftest_table |
| 9 | M1: columns declare 1a vs 1b explicitly | IMPL | TableColumn._DOMAIN_KINDS + value_structures_allowed |
| 10 | N34 absence-of-evidence cell carrier | DEFERRED | N34 ledger entry; carrier today = table-level caveats naming the cell (c710 Galloo case) |
| 11 | N34a scale-cell evidence quote, verbatim-verified | IMPL | extract_attributes categorical-evidence rule; fabricated-quote must-catch in selftest_extract |
| 12 | Atom-in-source with entity context (sets member-verbatim) | IMPL | check_cells + _entity_lines; selftest_extract |
| 13 | Typed empties: tbv/n-a only from explicit text markers | IMPL | extract_attributes (to_be_verified / not_applicable evidence rules) |
| 14 | Demand-driven only; unknown attribute keys refused | IMPL | check_cells unknown-column refusal; --columns targeting |
| 15 | Statement-vs-attribute promotion is a reviewer act | PROCESS | prompt + review practice; not machine-decidable |
| 16 | "magnitude, bound, approximation rules apply per cell by construction" | CLOSED by ruling (2026-09-03) | Owner chose the bar: direct numeric value structures are barred on unit columns entirely - a number in a table must have a claim (tier, source, basis, magnitude, drift all ride the claim). TableColumn._DOMAIN_KINDS; must-catch in selftest_table |
| 17 | Per-cell tier/source ("an EMR-grade cell must not ride a P2 table silently") | RULED 2026-09-06: harvested cells stay OUT of the tier system | The live case arrived (the c710 board on a client deck) and the owner ruled: TableClaim tier = min over reference-cell TARGET tiers, derived read-only (hand-fill refuses at load); harvested categorical/set/prose cells do not enter the min - their credibility carrier is verbatim evidence PLUS human review, a parallel mechanism, not a low P score, and judging them by a never-filled field would punish evidenced cells and make every board UNKNOWN forever. Precondition for the exclusion: origin evidence AND review; cells lacking it are reported for a separate ruling. The cell-level tier fields stay unused. |
| 18 | s6b: empties render n.d./tbv/n/a distinctly + foot legend | IMPL | build_table EMPTY_MARK/LEGEND_TEXT; acceptance page |
| 19 | s7 acceptance (3 error cells, no condemned classification, bands) | IMPL | build/acceptance_competitors.md; checked by reading cells back |

## design_table_layout.md

| # | Constraint | Status | Verification point / reason |
|---|---|---|---|
| 1 | Registration: layouts.yaml page 17, mapping entry, split | IMPL | split_layouts run (17 ok); BrandPack loads |
| 2 | table_region removed on build | IMPL(deviation) | Implemented in build_table (region deleted in place), not via postprocess remove_on_build as written; outcome identical, verified: rectangle absent from the acceptance final |
| 3 | relation `board` | IMPL | owner-approved; storyline.RELATION_VOCAB; architect prompt |
| 4 | requires_table refusal without binding | IMPL | storyline M4 check + selftest ("requires_table layout without binding") |
| 5 | table_style as brand config | IMPL | mapping.yaml data_table.table_style; build_table merges over DEFAULT_STYLE |
| 6 | per-page col_weights override | GAP -> marked | Written in s2, never implemented; no page has needed it. Now marked NOT IMPLEMENTED in the doc; implement on first need |
| 7 | Row/column capacity refusals with numbers | IMPL | build_table (row refusal fired live 2026-09-02; column min-width check implemented, not yet exercised, no dedicated test) |
| 8 | Cell line-estimate overflow check | FIXED-NOW (the trigger case) | Written in s3, NOT implemented at ship; discovered only when the built table measured 980pt vs 405pt declared. Implemented 2026-09-03: build_table rendered-height estimate (headers included), 9-column build refused with per-cell counts. THE case that ordered this audit |
| 9 | Interval renders with an en dash | MOOT for unit domains (2026-09-03); dash question reserved | Direct intervals are barred on unit columns (see type-doc #16); an interval reaches a cell via a scalar's value/value_high and renders through render_claim ("X to Y"). The en-dash vs house-dash-rule conflict is RESERVED for the owner at the first live instance - not to be settled unilaterally (owner order) |
| 10 | bound/approx/atom_ordered/interval cell renders | FIXED-NOW | Implemented but untested until this audit added unit cases - which immediately caught a REAL bug: atom_ordered rendered None (the combined atom branch swallowed it before the dedicated branch). selftest_table now covers all four |
| 11 | Reference target must be scalar | SUPERSEDED | Owner amendment 2026-09-02: series target + point declaration (cell @period or column series_point); validate_table + selftests |
| 12 | Address form table:<spec>:rNcM | SUPERSEDED | Owner amendment 2026-09-02: stable names (entity/column), bands by value; handfill._table_texts + selftests |
| 13 | Footnote marker continuity across cells | IMPL | build_page claims_used splice; acceptance markers 1..3 + one hyperlink |
| 14 | s6 acceptance items 1-3 | IMPL | acceptance doc; cells read back |
| 15 | s40 evidence-boundary scope note on the page | CLOSED (2026-09-03) | Owner ruled the carrier: the table-foot notes row, no new mechanism. spec/claim scope_note field (digest-covered) renders as the foot row's last segment; live on the acceptance page |
| 16 | Header displays stripped label parenthetical -> foot notes | IMPL (2026-09-03 owner rule) | TableColumn.display_note: text -> foot row "Header: note"; "" = deliberately internal; absent+stripped -> build WARNING naming the column. Acceptance foot row: "n.d. = no data; tbv = to be verified; Volume: as reported; Revenue: EUR only" |

Process note (not a constraint breach): the CH4 s4.2 footnote-capability
gate (storyline 174-212) would have caught the missing footnote mapping
element on any storyline-path build; the acceptance page bypassed it by
invoking build_page directly. Direct build_page runs skip
storyline-layer gates - known property, now written down.

## design_CI3_generalisation.md

| # | Constraint | Status | Verification point / reason |
|---|---|---|---|
| 1 | Per-project registry dirs | IMPL | claims/bcm + claims/forvia_provisional live; migration regression ran (r5/eaf pages) |
| 2 | --claims default deleted; storyline claims_dir binding | IMPL | build_deck (claims_dir or explicit, error otherwise); storyline reads claims_dir |
| 3 | chapters.yaml manifest incl. addressing mode | IMPL | in daily use; M4 selftests (null-skip refusal etc.) |
| 4 | RESEARCH_FORMAT.md contract | IMPL | file exists; diagnose_research enforces reportables |
| 5 | a0 structural diagnosis (census, 2500-word flag, digit density, NOT-IN-ENUM units, source naming) | IMPL | engine/diagnose_research.py (WORD_LIMIT 2500, unit inventory) |
| 6 | h2-ordinal section addressing | IMPL | selftest_extract b1 ordinal cases (incl. out-of-range refusal) |
| 7 | Prompt: BCM-examples preface + payload-injected unit enum | IMPL | prompts/extractor.md ("criteria travel"); extract.py injects the Unit enum |
| 8 | s2.3b review-checklist series-grouping item | FIXED-NOW | Written 2026-08-31, never recorded in any standing checklist - found by this audit; now in docs/forvia_review_checklist.md |
| 9 | M3 isolation assertion with two denominators | IMPL, MILESTONE | qa/check_isolation.py exists; executes at the first cross-project verification (validation doc not yet arrived) |
| 10 | min_pages shortfall stops with plain-language message | IMPL(deviation) | storyline blocks on min_pages; message states counts rather than the doc's exact "insufficient allocatable claims" phrasing - functional match, wording differs |
| 11 | s3 acceptance metrics (95% / 25% / regression) | MILESTONE | Waits for the never-seen validation document |

## design_CH4_workflow_demo.md

| # | Constraint | Status | Verification point / reason |
|---|---|---|---|
| 1 | config/deck_types.yaml (typology as data) | IMPL | file exists; storyline consumes |
| 2 | Two-step storyline (deterministic skeleton + architect allocation) | IMPL | storyline.py; selftests |
| 3 | b_drafter role + no-research-conclusions contract | IMPL | prompts/b_drafter.md; selftest_b_drafter |
| 4 | number-without-brief BLOCK | IMPL | b_gates (verbatim-in-brief rule); selftests |
| 5 | b-page-no-claims BLOCK | IMPL | b_gates (claim field / {{ref}} refusal) |
| 6 | B footnote contract | IMPL | b_gates.b_footnote_contract |
| 7 | A-layout must map a footnote slot | IMPL | storyline.footnote_capable + s21 positive cases (see the process note above about direct build_page bypass) |
| 8 | Cross-page checks (thesis dup block, min_pages, >=3 layout repeat warn, B-with-claims / A-without-claims) | IMPL | storyline checks + selftest |
| 9 | Snapshot + drift block + --accept-drift | IMPL | write_spec snapshot; build_deck check_drift; no-snapshot block |
| 10 | state.yaml monotonic + artifact cross-check | IMPL | build_deck (file-existence cross-validation) |
| 11 | R3 breaker: two consecutive same-code failures stop the run | IMPL | build_deck.build_all last_fail |
| 12 | E2 assembly, s22 no-touch, chart-data-applied post-merge | IMPL | assemble.py; N20/N21 experiment records (revision_01 s24/s25) |
| 13 | pp_io flat layer, no subdirs | IMPL | PP_IO constant; SETUP s5.1; practiced |
| 14 | deck_critic warn-only | IMPL | storyline (deck_critic profile), output attached to frame-lock print |
| 15 | Entry script five acts | IMPL | demo_deck.sh |
| 16 | s3.2 extract validation numbers | MILESTONE(partly run) | BCM s5 gold-standard protocol ran in the CH1 era (per CI3 s3 note); numbers archived then, not re-verified by this audit; full protocol repeats on the validation doc |
| 17 | Demo acceptance incl. interrupt + --resume drill | MILESTONE | REHEARSAL_RUNBOOK; the drill is a rehearsal-day item |

## Tally

[TALLY CORRECTED 2026-09-04 by the rules inventory: the text below was
written before the 2026-09-03 rulings landed and went stale the same
day. The tables in this file actually hold 63 rows (19 type + 16 layout
+ 11 CI3 + 17 CH4), and the four "GAP still open" items all carry later
statuses in their own rows: #16 CLOSED (direct numerics barred), #17
PARTIALLY CLOSED (gate waits first live case, owner order), #9 MOOT/
RESERVED (en-dash ruling held for first live instance), #15 CLOSED
(foot-row carrier). Row statuses govern; the sentence below is kept as
the historical record of the audit day.]

50 constraints audited: 34 IMPL (2 with noted deviations, 1 partial),
4 DEFERRED/SUPERSEDED with proper markings, 3 FIXED-NOW (checklist item;
render unit tests -> caught the atom_ordered None bug; line-estimate was
already fixed on impact and is the trigger case), 4 GAP still open
(magnitude-on-direct-atoms #16, cell-tier gate #17, en-dash interval #9,
s40 scope note #15 - all four now marked in their docs and listed here
for ranking), 4 MILESTONE, 1 PROCESS.

The owner's prediction held: the sweep found gaps that impact had not
yet surfaced - including one latent None-render bug that no live data
exercised.
