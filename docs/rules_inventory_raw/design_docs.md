# Extraction pass: ten design/standards docs (155 rows, C001-C155)

Statuses carried verbatim from docs/audit_design_doc_constraints.md where
it rules (cited audit:doc#N). Compact form: id | rule | machine? | status.

## design_table_type.md (C001-C027)
C001 | composite column keys (metric x period) typed | partial | DEFERRED (owner 2026-09-02; C1 TODO)
C002 | tuple row keys, duplicates refused | yes | IMPL (models + selftest)
C003 | row vocabulary named; rows vs rows_expected at extraction | yes | IMPL (validate_spec r3 + check_cells + M5)
C004 | bands = grouping column, never special rows; non-contiguous refused | yes | IMPL
C005 | table invariants checked at construction | yes | IMPL arithmetic / DEFERRED build-over-references (N35, trigger = first invariant table)
C006 | column comparability = constructor invariant | yes | IMPL(partial: unit@extract, type/point@build, reference+basis@load)
C007 | basis in project enum (M2) | yes | IMPL
C008 | cell value-structure axis CLOSED at 8 kinds; fields match kind | yes | IMPL
C009 | value_structures_allowed per column (1a vs 1b explicit) | yes | IMPL
C010 | compounds are two cells, never one | yes | folded into C006/C008
C011 | N34a scale cells carry verified verbatim evidence quote | yes | IMPL (shipped 2026-09-02)
C012 | N34 absence-of-evidence marking on real values | partial | NOT IMPLEMENTED (carrier = table caveats)
C013 | metadata axis open but governed (unit enum by ruling only) | partial | unstated
C014 | extraction demand-driven only (M3); unknown keys refused | yes | IMPL
C015 | statement-to-attribute promotion is a reviewer act | no | PROCESS
C016 | atom-in-source verbatim, entity-confirmed | yes | IMPL
C017 | typed-empty reasons need textual support | yes | IMPL
C018 | tier rules unchanged in tables (P2 needs source) | yes | inherited
C019 | table spec standalone artifact; human confirms (.proposed rename) | yes | IMPL
C020 | proposal validation; enum extension is human | yes | IMPL
C021 | scope sequencing (schema first) | no | done
C022 | construction-time validation set | yes | CLOSED by 2026-09-03 ruling (direct numerics barred)
C023 | per-cell tier/source on categorical cells | yes | PARTIALLY CLOSED; consuming gate waits first live case (owner order)
C024 | pipeline never estimates; empty stays empty | partial | standing stance
C025 | three empty reasons render distinctly + legend | yes | IMPL (superseded display: now fully blank + CLIENT tbv gate)
C026 | s7 acceptance: reference errors cannot reproduce | yes | IMPL (verified by read-back)
C027 | classification acceptance: no condemned scheme; axis decision thesis-carried | partial | IMPL

## design_table_layout.md (C028-C054)
C028 | master p17 data_table with slot_table_region | yes | IMPL
C029 | builder reads region xfrm, deletes rectangle | yes | IMPL(deviation: deleted in build_table not postprocess)
C030 | registration entries complete | yes | IMPL
C031 | M4 storyline refuses table layout without binding | yes | IMPL
C032 | relation `board` owner sign-off | no | IMPL (approved)
C033 | when_to_use conditions for data_table | partial | unstated
C034 | table_style = brand config in mapping | yes | IMPL (values since re-ruled: 11pt band, legend 8pt)
C035 | col_weights by domain; per-page override | yes | distribution IMPL; override NOT IMPLEMENTED (first need)
C036 | row-capacity refusal, no shrink/split, three human options | yes | IMPL (fired live)
C037 | min column width refusal | yes | IMPL, no dedicated test
C038 | wrap-aware cell overflow refusal | yes | FIXED-NOW (audit trigger case; implemented 2026-09-03)
C039 | all value renders through render_claim | partial | unstated
C040 | render rules per kind | yes | IMPL
C041 | bound/approx renders | yes | FIXED-NOW (atom_ordered None bug caught by added tests)
C042 | interval "low-high" en dash | yes | MOOT on unit columns; en-dash conflict RESERVED for owner
C043 | legend row only for kinds present | yes | IMPL (superseded by blank-empties ruling)
C044 | pre-render validation lists ALL invalid cells; series needs point declaration | yes | IMPL (c465 was the live defect)
C045 | stable cell addresses | yes | IMPL
C046 | manifest/diff unchanged; cells become manifest slots | yes | IMPL
C047 | footnote numbering row-major with dedup | yes | IMPL
C048 | acceptance: 3 reference errors blocked/corrected, read back | yes | IMPL
C049 | acceptance: no Player-type column, heads == labels | yes | IMPL
C050 | acceptance: bands from source_section | yes | IMPL
C051 | s40 scope note on page | yes | doc says NOT IMPLEMENTED, audit says CLOSED (foot-row carrier) - DOC MARKING STALE
C052 | display_note mechanism | yes | IMPL
C053 | diverging discrete heatmap (7 requirements) | partial | NOT IMPLEMENTED deliberately (no live example; mapping comment)
C054 | out of scope: no auto-split/shrink/column-drop; s22 untouched | partial | IMPL (refusals live)

## audit_design_doc_constraints.md (C055-C057)
C055 | s34 extends to design docs (implement or mark, same change) | partial | IMPL (the audit)
C056 | direct build_page runs bypass storyline gates | yes | RECORDED, UNFIXED (gap A10)
C057 | audit tally text | yes | STALE: says 50 rows/4 open; tables hold 63 rows, all 4 gaps closed/reserved

## RESEARCH_FORMAT.md (C058-C069)
C058 | adoption-cost ceiling governs everything | no | governing principle
C059 | new format requirements optional; degrade never reject | partial | unstated
C060 | every requirement tagged [hard / bonus] with failure form | yes | IMPL in doc
C061 | N31 pipeline-vs-direct comparison after each new requirement | partial | NOT IMPLEMENTED (recorded todo)
C062 | [bonus] h2/h3 only; degrade paths defined | yes | IMPL
C063 | [bonus] chapter <= 2500 words | yes | IMPL (diagnose WORD_LIMIT)
C064 | [bonus] numerals in body text; image numbers not extracted | yes | IMPL
C065 | [bonus] sources named; unnamed -> source null + gate at use | yes | IMPL
C066 | [bonus] fact table tiers -> tier_hint, human review only | yes | unstated
C067 | [bonus] tier legend -> hint_note | yes | unstated
C068 | [bonus] correction blocks extracted corrected | yes | unstated
C069 | [HARD] diagnose -> propose -> human sets every skip; null refuses | yes | IMPL (M4 selftests)

## design_CI3_generalisation.md (C070-C085)
C070 | per-project registries, no project field, no cross-refs | yes | IMPL
C071 | claims_dir explicit everywhere; missing = ERROR never fallback | yes | IMPL
C072 | per-project sources; duplicate external sources = human judgement | yes | IMPL
C073 | chapters.yaml manifest + human-confirmed allocation | yes | IMPL
C074 | migration regression (r5 + 2 eaf pages) | yes | IMPL (ran)
C075 | h2-ordinal addressing; MOVED list; never guess headings | yes | IMPL
C076 | extractor prompt: criteria travel, vocabulary does not; units payload-injected | yes | IMPL
C077 | series-grouping review item | partial | FIXED-NOW (now in checklist)
C078 | new_sources: model drafts, human confirms | partial | IMPL
C079 | a0 pure structural diagnosis before code changes | yes | IMPL
C080 | acceptance on never-seen doc (numbers) | yes | MILESTONE
C081 | extract quality numbers (95%/25%) | yes | MILESTONE
C082 | M2 reviewer-competence guard (>10% -> no percentage) | yes | MILESTONE
C083 | BCM regression line | yes | IMPL
C084 | min_pages stop at storyline = acceptance failure | yes | IMPL(deviation: wording differs)
C085 | M3 isolation assertion with two denominators | yes | IMPL (check_isolation), executes at first cross-project page
## design_CH4_workflow_demo.md (C086-C117)
C086 | deck typology is data (deck_types.yaml) | yes | IMPL
C087 | A pages run the unchanged single-page pipeline | partial | IMPL
C088 | footnote from declared claims list | yes | IMPL (s26)
C089 | A-page layout must map footnote slot | yes | IMPL (storyline gate; direct-run bypass noted)
C090 | every B slot declares content source (5 kinds) | yes | IMPL
C091 | B pages never run filler; b_drafter no research conclusions | partial | IMPL
C092 | B gates = style rules + title + capacity + qa | yes | IMPL
C093 | number-without-brief | yes | IMPL
C094 | draft B pages need human confirmation (not skippable) | no | process
C095 | claim-citing B spec blocks (b-page-no-claims) | yes | IMPL
C096 | skeleton deterministic; repeat sources = brief lists only (R1) | yes | IMPL
C097 | architect allocations code-rechecked; two_point no change thesis; one main chart per claim | yes | IMPL
C098 | unallocated claims routed to unused_claims.md, never dropped/auto-appendix | yes | IMPL
C099 | gap rows -> data_gaps.md; human cut-or-keep; below min_pages stops run | yes | IMPL
C100 | storyline lock hash; changed = refuse | yes | IMPL
C101 | cross-page checks (thesis dupes block, layout repeats warn, etc.) | yes | IMPL
C102 | deck_critic warns only, never blocks | yes | IMPL
C103 | drift: snapshot vs registry; --accept-drift or rewrite only | yes | IMPL
C104 | frame-lock freeze list; relock semantics | yes | IMPL
C105 | assembly never touches tc frames; post-merge number-by-number QA | yes | IMPL
C106 | experiment discipline (confirm manipulation; quarantine; AXModal) | partial | practiced
C107 | pp_io FLAT for everything PowerPoint touches | yes | IMPL
C108 | state monotonic; cross-validated against artifacts | yes | IMPL
C109 | failed pages recorded, run continues; assembly waits for all green | yes | IMPL
C110 | R3 circuit breaker (2 consecutive same-code fill failures) | yes | IMPL
C111 | --resume/--page semantics; completed pages never redone | yes | IMPL
C112 | entry script five acts; page count derived never asked | yes | IMPL
C113 | s9 manual-step list exhaustive | partial | process
C114 | demo acceptance numbers (interrupt drill) | yes | MILESTONE
C115 | extract validation numbers (95/25/80, gold standard) | yes | MILESTONE (partly run in CH1)
C116 | new gates ship positive tests (N23) | yes | IMPL
C117 | digests stay stale; refresh only inside real re-extraction | yes | IMPL

## forvia_review_checklist.md (C118-C121)
C118 | P2+null impossible; load report; fatal flip after 3 forvia claims ruled | yes | PARTIAL (flip pending owner)
C119 | absence-of-evidence claims (c230) - can they be claims at all | no | deferred to review
C120 | source back-linking pass over forvia section 8 (29 null-source claims) | yes | NOT IMPLEMENTED (queued behind BCM round)
C121 | series-grouping sweep standing item | partial | IMPL as checklist

## design_record_PREMISES.md (C122-C127)
C122 | premise: adoption-cost ceiling | no | mirrors C058
C123 | premise: classification = table special case, never second system | no | honored
C124 | premise: BQ3 bars two_point; table_block grid 5x4 | yes | IMPL; DISCREPANCY: PREMISES says 5x5, table_type says 5x4
C125 | premise: sequencing (review first, N30 first) | partial | IMPL
C126 | premise: basis is a COLUMN property; patch layer vs native | yes | IMPL
C127 | premise: prose-cell blind spot unfixable in patch layer | no | carried

## ROADMAP_dwdg_deck_agent_v2.md (C128-C153)
C128-C140 | locked decisions D3.1-3.12 + ppttc capability boundary | mixed | unstated (locked)
C141 | Phase 2 gates all BLOCK | yes | IMPL
C142 | footnote format (label-only hyperlink, semicolons) | yes | IMPL
C143 | Phase 3 language gates | yes | IMPL (merged into style_rules)
C144 | llm retry loop max 3 | yes | IMPL
C145 | filler deletion-only contract | partial | IMPL
C146 | title_writer genre stance | partial | IMPL
C147 | Phase 5 reports + archive | yes | IMPL
C148 | Phase 6 cross-page gates + frame lock | yes | IMPL (superseded in detail by CH4)
C149 | misses.md discipline (3 entries before new layout) | yes | unstated
C150 | Phase 7 eval threshold calibration | yes | NOT IMPLEMENTED (phase not reached)
C151 | build-session standing rules (read before rebuild; deliverable QA; full replacements) | partial | process
C152 | series claims precondition; registry in claims/ YAML | yes | IMPL
C153 | revision_01 governs on conflict | no | precedence rule

## reference_deck_unsupported.md (C154-C155)
C154 | ledger discipline: acceptance runs append unsupported-assertion rows | partial | IMPL (5 rows)
C155 | certified blocking behavior of rows 1-5 must be preserved by regressions | yes | IMPL (acceptance-verified)

Counts: 155 total; yes 106 / partial 34 / no 15. Cross-doc findings: stale
audit tally (50 vs 63 rows); stale s6 marking (s40 note actually closed);
5x4-vs-5x5 grid discrepancy; direct-run bypass hole recorded unfixed; CI3
wording superseded by degrade-not-reject ruling.
