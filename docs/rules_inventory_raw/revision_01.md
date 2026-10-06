# Extraction pass: ROADMAP_v2_revision_01.md standing rules (130 rows)

Rules still in force; supersessions applied (retracted forms noted at the
end). Format: rule | source | machine? | enforced-how.

## Content / claim layer
1. Every figure = rendered claim reference; prose free, numbers via claims | D5/3.6 | yes | number-without-claim gate
2. Claim layer maintained by owner+CEO only; consultants never see spec/registry | D5, s28 | no | -
3. Derived labels (percentages, totals) never in the .ppttc | F5 | yes | - (structurally absent from render; no explicit check)
4. Derived claims: 5 criteria (pure reshaping, machine lineage, qualifications travel, argument shape, never co-cited as corroboration) | s18 BN2 | partial | derived_inheritance_problems + write_spec
5. Derived inherit basis (mismatch/conflict blocks); never_with union materialized | s41 | yes | load check + 4 tests
6. Derived tier = recomputation, never inherited from best parent | s41 | partial | -
7. parents_snapshot fingerprint (sha8 text|value|value_high), mismatch BLOCKS load | 2026-09-03 | yes | load check + synthetic test; 10 legacy claims unguarded [VERIFIED 2026-09-04: load check real+wired; THE SYNTHETIC TEST DOES NOT EXIST - HIT] [CLOSED 2026-09-04: 3 synthetic cases in selftest_extract - correct stamp loads, changed parent blocks, half-stamp blocks]
8. Notes hang on claims not pages | s18 BO1 | yes | footnote design
9. Other-row aggregation: membership in note, generated from members; large lists = largest + rule-and-count | s22 CB1-3 | partial | footnote capacity
10. total_in_components blocks at extract + chart-pick (>=3 rows, rel 1e-3) | s30 | yes | research.total_in_components + tests
11. series_kind required to chart; NxM comparison uncharted | s32 | yes | check_section + render
12. Unit-domain table columns: reference/empty only | GAP1+2 | yes | schema + build_table raise
13. Magnitude words require value floors (currency claims) | s36 | yes | magnitude_mismatch + tests
14. bound floor/ceiling excl. value_high; renders more-than/up-to | N27 | yes | validator + must-catch
15. approx carrier, "~" render; NEVER bound-for-approx | N32 | yes | carrier + 3 tests
16. Author P-grades never auto-convert; ungraded marked by code | s29-1 | yes | mark_ungraded + gate
17. Canonical markers written by code, never prompted | s30 | yes | mark_ungraded
18. Series candidacy: code judges shape only; semantics = human/architect | s29-2/s33-2 | yes(shape) | extract shape rules
19. A series = ONE metric | s33-2 | no | prompt + review sweep
20. Lookup tables are not series; retype to statements | s30 | no | prompt
21. two_point never carries a change argument | s30 | yes | architect recheck (CH4)
22. Perimeter conflict binary (allowed/never), no middle | N7 | yes | scope-conflict gate
23. never_with absolute; conditional_with only at 3rd instance | N9 | partial | perimeter-year block
24. Tier gates per audience; do-not-cite withheld by write_spec | s7/s38 | yes | gates.py
25. Thesis carries judgement, claims carry evidence (P3 point via thesis, never cited) | s38 | partial | tier gate reads claims_used; prompts
26. P2 requires registry source key; P2+null impossible | s40 | yes | extract/confirm hard-reject; load report (N33 legacy)
27. Origin offsets at extract-time, never build-time value search; ambiguity marked | s39 | yes | locate_source_line confidence-gated
28. Entity boundaries: HARD for value/categorical, SOFT for prose (attribution word) | s44 | yes | _prose_attribution_problems + 3 tests
29. Multi-value scale cells = sets; verbatim evidence quote is the traceability carrier | s42 | yes | extraction checks (L507 must-catch)
30. rows_expected in spec digest; orphans reported never auto-deleted | s44 | yes | digest + report
31. Backfill = new columns x entities only; reviewed cells immovable | s41 | partial | -
32. Values SIGNED; direction via whitelist config/direction_words.txt; ambiguity blocks | CJ4 | yes | direction reader + tests
33. Bulk registry edits carry checksum baseline + reload diff | s32 | yes | - (procedure)
34. N30: unknown TYPES quarantine loudly; known-type errors fail whole registry | N30 | yes | research.py loader
35. Corrective claims wait for supersedes field | N26 | yes | extraction skip [VERIFIED 2026-09-04: no supersedes field, no skip code - prompt prose only - HIT] [DISPOSITION 2026-09-04, owner: re-marked NOT MECHANIZED (prompt-only); the field lands at the first live corrective-claim instance]
36. series_point mandatory for series-target cells; render appends period | s45 (c465) | yes | schema block
37. intersection_members: ISO alpha-2, len==value validator; >2-line list reverts to number+superscript together | ISO ruling | yes | validator + overflow path

## Style / text
38. Style rules live ONLY in config/style_rules.md (prompt+gate dual-feed) | s7 | partial | engine/style.py
39. Block: no-dashes, negation-contrast, summary-opener, invented-acronym, vague-quantifier, mystification; warn: hedge-stack, noun-chain, nominalisation | s7+s21 | yes | checker + retry + gates
40. Assertion rules scope !notes; readability rules run on notes | s7 | yes | llm.py scope
41. Every block rule at prompt+retry+gate (gate-only needs in-file reason) | s7 | partial | gates table
42. Footnote assembled by code; model forbidden to write one | s7 | yes | gate
43. Style scans have no jurisdiction over tc-managed text | s27-5 | yes | --tc-managed-text
44. Titles never carry status metalanguage (10-phrase family) | title metalanguage | yes | title-carries-status + tests
45. Internal-process language never on any page, any audience | internal language | yes | qa_language + return 11 + 6 tests
46. Zero Chinese in artifacts reaching CEO/consultants; owner chat Chinese | 2026-09-01 | yes | qa no-cjk (pptx/ppttc); md deliverables by process only
47. GAP 3: interval en-dash vs no-dashes - owner rules at first live instance | GAP ordering | no | direct intervals unreachable in unit columns

## Chart / think-cell
48. think-cell standard for charts | D1/D6 | partial | -
49. PROHIBITION: no programmatic change to tc chart frames, ever | s22 | partial | chart-data-applied catches consequence
50. tc frame xfrm = human-maintained as-built record (both edges measured) | s22 CD3 | partial | as-built records
51. chart-data-applied: every payload number in deck values; zero = FAIL | s22/s27-6 | yes | qa_pptx
52. Reverse check: every fld number explained by payload; sldNum exempt by TYPE | s32 | yes | chart-label-unexplained
53. chart_full RETIRED pending human tc session; sentinel verification to un-retire | s31 | yes | removed from allowed_layouts
54. Chart templates built on same-shape placeholder data | s19 | partial | -
55. A6 labelled bars horizontal (standing though practice splits) | s15 | yes | NO gate (gap A8)
56. Assembly = E2 final-page merge; E1 shelved | s25 | partial | assemble read-back
57. tc_agenda_object: no fillable elements; chapter naming is human tc-UI | s25 | yes | mapping manual
58. Python-rendered images NOT a general route (4 conditions, Phase 5) | 2026-09-02 | partial | -
59. Banded competitor boards = native tables, not tc tables | s45 | yes | -

## Template / pipeline files
60. Shapes resolved only by slot_ names, never tc auto-names | F11 | yes | postprocess + qa_mapping_sync
61. Postprocess adds/removes no shape; fingerprint compares with NO allowance | F13/D7 | yes | qa_pptx fingerprint
62. tc elements removed only through tc UI | F13 | partial | fingerprint counts
63. .ppttc targets kept template copy in _template/, absolute path | s8 Q4 | yes | qa_ppttc template check
64. AppleScript: bundle id only | F14 | yes | repo-wide
65. AppleScript: name-diff detection; close by new name; never bare quit; delete target pre-save | s24 | yes | fill_chart five failure codes
66. brand/dwdg/layouts/ generated, never hand-edited | s9 | yes | comments + SETUP
67. Split outputs verified vs source page (FAIL not warn) | s9 | yes | split_layouts.verify
68. Never delete tc data OLEs; cleanups whitelist them | s14 | yes | - (fingerprint catches after the fact)
69. Changed OLE size = recalc, missing parts = loss - ask first | s14 | partial | -
70. Templates normalize family intent; normalizations recorded in mapping comments | s15 | no | comments
71. HARD: programmatic master edits require PowerPoint-open verification + 4 gates | s22/TODO11 | partial | dangling_rids + procedure
72. Quarantine stripped from template copies | s20 | yes | build_page xattr
73. Slide-number placeholders on content pages; cover exempt (also footer) | s45 | yes | --require-slidenum
74. Staging + promote_staged sole final-writer; refusals never touch finals | font size (4) | yes | promote + tests
75. mapping names sync with templates; splits sync with master | five orders (3) | yes | qa_mapping_sync + selftest
76. Manifest auto-stamped post-promote, full union; manual stamping abolished | five orders, later note | yes | build_page/deck stamping

## Layout / presentation
77. Model never decides per-page geometry | D7 | no | fingerprint visibility
78. Non-library layouts cannot make client pages | D9/N13 | partial | brand.require refuses unknown layouts (structural)
79. when_to_use = question/trigger/exclude, no adjectives | D10 | partial | -
80. Auto-select upgrade at 8/10 correct warnings | s20 BQ2-2 | yes | layout_warnings.log
81. Param fill replaces text only, never geometry | s6.1 | yes | verify_geometry
82. Insights-rail spacing deterministic (same estimator as capacity) | s23 CE2 | yes | render space_pts
83. Estimator constants: 1.5x line pitch, 10.32 cpl/in@11pt, single-sourced; reports numbers on success too | GAP measurement + five orders | yes | estimator [VERIFIED 2026-09-04: estimator real; SINGLE-SOURCING FALSE - HIT] [CLOSED 2026-09-04: engine/text_metrics.py single source (incl. FOOTNOTE_LINE_EMU 147969 documented as a DIFFERENT measured pitch); all sites rewritten; baseline captured before, digit-identical after; mapping cpl_per_inch coupled by selftest]
84. Footer lock: 8pt never lowered, box never widened, region never moved | locked | yes | mapping + qa_typography
85. Footnote priority: keeps always; abbreviate -> extend+triple-alarm -> manual delete; machine never deletes | third ruling (2) | yes | fit_footnote + --expect-footnote-overflow
86. Source labels 2 words, 4 rules; URLs preserved + hyperlinked | 2a + two sources | yes | sources.yaml + rels verified
87. Consultant deletions honored via review flow; deletion detectable | 2 addendum | yes | hand-edit detection + tests
88. suppress_notes: full audit fields; stale-text blocks; every build prints SUPPRESSED; >=2 pages -> claim review | ruling c | yes | gates + 4 tests
89. A-page layouts must map a footnote slot; declared claims join footnote | s26 | yes | storyline gate + build_page
90. Slot reconcile: mapping-side denominator; standing interception line | N37 | yes | both paths + tests
91. Typography: mapping typography config; explicit stamping; band 11-14; footer 8; one content size; jurisdiction = pipeline slots; declared sizes exit census | font size | yes | qa_typography + return 10 (19 tests)
92. In-table legend/notes = footer class 8pt; footer_roles config; note row = merged last row | five orders (2) | yes | qa_typography + 4 tests
93. Grid final C: dk1 0.5pt inner only | final ruling C | yes | read-back [VERIFIED 2026-09-04: grid WRITE real; read-back was one-off manual - HIT] [CLOSED 2026-09-04: qa_heatmap.check_grid standing (inner lnR/lnB only, declared w+color, empty outer edges, s27 denominator); live 99 borders PASS + tamper/zero-border must-catch]
94. Empty cells fully blank; tbv invisible -> CLIENT gate sole defense | all-white space | yes | audience gate
95. Cells centered; entity column left | four items (3) | yes | build_table
96. Heatmap: spec domain + brand anchors (refuse unset); blue E9F1F9-2683C6, domain 0-8; white text on dark; clamp with NOTICE | colour ramp | yes | qa_heatmap recompute
97. Non-value cells explicit white | third revision a | yes | qa_heatmap
98. Marker reconcile subset semantics, object layer | third revision b | yes | check_markers
99. Header = label minus parenthetical; display_note carries reader-needed text; "" = deliberate; missing = WARNING | s45 appendix 2 | yes | build WARNING
100. Internal declarations never on page; only reader-needed notes | s40 + internal language | partial | qa_language wordlist portion
101. Row projection KEEP list; claim untouched; two-way reconcile | five orders (1) | yes | qa_heatmap + 3 tests
102. Shared axis values: one class one name; abbreviation edits the axis | five orders (1) | partial | - (no mechanism)
103. Stable cell addressing (entity/column names, never grid) | s45 appendix | yes | resolver
104. headed_columns icons deleted every build until icon library + criteria | N28 | yes | remove_on_build
105. pack: true declared exemptions; checkers never guess | s34 | yes | mapping flag
106. Acceptance artifacts state use at top; filename carries "acceptance" | s45 appendix | yes | - (convention)

## Verification meta-rules
107. Denominator rule: report set size; empty set = FAIL or explicit statement | s27 | yes | selftest_vacuous (6 fixes)
108. New rules ship positive tests; widenings ship negative guards same change | s21 BX2/BZ2 | partial | suites
109. Would this check catch my own current change? Disambiguate against owner text | s27 variant | no | -
110. New branch with no live example ships synthetic case | s27 variant | partial | -
111. Checker and checked share representation (sentence units, consumer units) | s35 | partial | selftest_gates
112. File edits verified against the file (read-back/checksum), never output | general rule | yes | verify_written/_cells_written (6 tests)
113. s34: doc constraints implemented same-change or marked, reconciled line-by-line | s34 + widened remit | partial | audit doc
114. Failure triage: implementation -> ground truth -> tolerance (evidence each) | s17 | no | -
115. No external ground truth -> verify family invariants + state limits | s16 | no | -
116. Experiments count only with confirmed manipulation | s21 | no | -
117. Fix the class, not the instance (sweep + statuses) | s21 addendum | no | -
118. Class-check complete form: found-none AND mechanically-impossible | rule set | no | -
119. Instruction vs evidence conflict: present evidence first | s21 addendum | no | -
120. False positives worse than no mechanism (3 questions per interceptor) | general rule | no | standing interception lines
121. Carrier-layer equivalence over downstream checks | general rule | partial | intersection/parents_snapshot paradigms
122. Declaration over whitelist | 2026-09-04 | no | font_size pattern
123. No design depends on regeneration reproducibility; drift = snapshot | s7/N11 | partial | deck drift
124. Direct-run reports must state storyline-gate bypass | standing 2026-09-03 | yes | convention only (gap A10)
125. Multi-parameter estimators: single-parameter control before recalibration | method | no | -
126. Adoption-cost ceiling: degrade never reject; [hard / bonus] tagging; N31 rerun | s37+N31 | partial | RESEARCH_FORMAT tags; N31 NOT RUN
127. Layout diversity never an acceptance target | s33-1 | yes | -
128. Mining rules: relative tolerance, geometry not container type, furniture >=15 pages, delivered pages only, no pooling without baseline | s10 | partial | detectors [VERIFIED 2026-09-04: no detector code in repo - one-off survey scripts never checked in - HIT] [DISPOSITION 2026-09-04, owner: re-marked METHODOLOGY ON RECORD, NO STANDING CODE]
129. Purpose labels name the analytical act | s10 | no | purposes file [VERIFIED 2026-09-04: NO purposes file exists - palette.yaml-class phantom - HIT] [DISPOSITION 2026-09-04: function verified covered elsewhere - taxonomy text lives in revision_01 s10, operative form is the per-layout when_to_use entries (D10); re-marked, no file needed]
130. profiles.yaml aliases; filler temp 0.0, title 0.3 | s7 | yes | config + llm.py

Counts: 130 total; yes 78 / partial 33 / no 19; 86 with named mechanisms.
Supersessions applied: close-template-first withdrawn; fingerprint allowance
removed; --keep-template-copy removed; E1 shelved; 1.2->1.5 pitch; 0.75-cpl
retracted; footer 7.5/7pt retracted (8 locked); empty-cell n.d./slash/legend
forms -> blank; grid B -> C; warm hues -> blue 0-8; on-page evidence boundary
-> archive; machine note-deletion -> extend+alarm+manual.
