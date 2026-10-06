# Layout selection in bcm_full: diagnostic read (2026-09-09)

Scope: the 23-page skeleton of build/decks/bcm_full (21 assembled + 2 held bio pages). Diagnostic only; nothing in the repo was changed. Every cell names the file it was read from. Nothing below is inferred from memory or from category intuition; where a file does not carry the fact, the cell says so and lists the files checked.

**Classification field used for claim types.** The bcm registry (claims/bcm/*.yaml, `sections[].claims[]`) carries one type field per claim: `type`, with exactly four values across the 207 claims: `scalar` 118, `statement` 65, `series` 23, `table` 1. Series claims carry a second field `series_kind` with two values: `comparison` 17, `decomposition` 6. The registry has NO field named prose / atom / set / numeric; the requested buckets therefore cannot be counted from the registry as named. This report counts by `type` (and `series_kind` in brackets). Reading aid only, not a registry fact: `statement` is the prose-like class, `scalar` the single numeric atom, `series` the set/array class, `table` the table class.

**Final slide numbers** derive from build/decks/bcm_full/state.yaml `assembled: 'partial (skipped: p19_bio_profile, p20_bio_profile)'`: pages 1-18 keep their number, the two bio pages are held, pages 21-23 shift to 19-21.

**Storyline lock** (build/decks/bcm_full/storyline.yaml `lock:`): hash 8ffb8f021185 at 2026-09-07.

## 1. Per-page table

Sources per column: pid and section from storyline.yaml page rows; final slide no from state.yaml `assembled`; layout from pages/<pid>/spec.yaml `layout:` where the file exists (otherwise storyline.yaml, marked); claim types from spec.yaml `claims:` resolved against claims/bcm/*.yaml `type` / `series_kind`; status from state.yaml.

| pid | final slide | section | class/content or relation | layout (source) | claim types (`type`, [`series_kind`]) | state |
|---|---|---|---|---|---|---|
| p01_cover_title | 1 | cover | B/brief | `cover_title` (storyline.yaml only; page has no spec.yaml) | no claims (class B, content brief) | qa_pass |
| p02_divider | 2 | toc | B/derived | `tc_agenda_object` (storyline.yaml only; page has no spec.yaml) | no claims (class B, content derived) | qa_pass |
| p03_headed_columns | 3 | understanding | B/draft | `headed_columns` (spec.yaml) | no claims (class B, content draft) | qa_pass |
| p04_divider | 4 | context | B/derived | `tc_agenda_object` (storyline.yaml only; page has no spec.yaml) | no claims (class B, content derived) | qa_pass |
| p05_stacked_column_with_insights | 5 | context | A/reading | `stacked_column_with_insights` (spec.yaml) | scalar 2, series 1 - c213=series(decomposition); c201=scalar; c215=scalar | qa_pass |
| p06_column_simple_with_insights | 6 | context | A/reading | `column_simple_with_insights` (spec.yaml) | scalar 2, series 1 - c203=series(comparison); c219=scalar; c218=scalar | qa_pass |
| p07_headed_columns | 7 | context | A/single_subject_profile | `headed_columns` (spec.yaml) | scalar 6, statement 2 - c101=scalar; c102=scalar; c104=scalar; c107=scalar; c116=scalar; c118=statement; c119=statement; c120=scalar | qa_pass |
| p08_divider | 8 | competition | B/derived | `tc_agenda_object` (storyline.yaml only; page has no spec.yaml) | no claims (class B, content derived) | qa_pass |
| p09_data_table | 9 | competition | A/board | `data_table` (spec.yaml) | table 1 - c710=table | qa_pass |
| p10_column_simple_with_insights | 10 | competition | A/reading | `column_simple_with_insights` (spec.yaml) | scalar 2, series 1, statement 2 - c428=series(comparison); c420=statement; c427=scalar; c707=statement; c717=scalar | qa_pass |
| p11_divider | 11 | approach | B/derived | `tc_agenda_object` (storyline.yaml only; page has no spec.yaml) | no claims (class B, content derived) | qa_pass |
| p12_headed_columns | 12 | approach | B/draft | `headed_columns` (spec.yaml) | no claims (class B, content draft) | qa_pass |
| p13_headed_columns | 13 | approach | B/draft | `headed_columns` (spec.yaml) | no claims (class B, content draft) | qa_pass |
| p14_process_chain | 14 | approach | B/draft | `process_chain` (spec.yaml) | no claims (class B, content draft) | qa_pass |
| p15_main_with_sidebar | 15 | approach | B/draft | `main_with_sidebar` (spec.yaml) | no claims (class B, content draft) | qa_pass |
| p16_gantt_timeline | 16 | workplan | B/tc_manual | `gantt_timeline` (storyline.yaml only; page has no spec.yaml) | no claims (class B, content tc_manual) | qa_pass |
| p17_divider | 17 | team | B/derived | `tc_agenda_object` (storyline.yaml only; page has no spec.yaml) | no claims (class B, content derived) | qa_pass |
| p18_person_grid | 18 | team | B/brief | `person_grid` (storyline.yaml only; page has no spec.yaml) | no claims (class B, content brief) | qa_pass |
| p19_bio_profile | held (not assembled) | team | B/brief | `bio_profile` (storyline.yaml only; page has no spec.yaml) | no claims (class B, content brief) | failed |
| p20_bio_profile | held (not assembled) | team | B/brief | `bio_profile` (storyline.yaml only; page has no spec.yaml) | no claims (class B, content brief) | failed |
| p21_divider | 19 | credentials | B/derived | `tc_agenda_object` (storyline.yaml only; page has no spec.yaml) | no claims (class B, content derived) | qa_pass |
| p22_left_rail_menu | 20 | credentials | B/fixed | `left_rail_menu` (storyline.yaml only; page has no spec.yaml) | no claims (class B, content fixed) | qa_pass |
| p23_logo_wall | 21 | credentials | B/fixed | `logo_wall` (storyline.yaml only; page has no spec.yaml) | no claims (class B, content fixed) | qa_pass |

Spec-versus-storyline layout check: for all 10 pages that have a spec.yaml (p03, p05, p06, p07, p09, p10, p12, p13, p14, p15) the `layout` field equals the storyline row; the other 13 pages have no spec.yaml, so only the storyline value exists for them. No mismatch found. Storyline `claims` lists equal spec `claims` lists on all five A pages (checked programmatically).

### 1.1 Layout rationale per page (verbatim where recorded)

**p01_cover_title**
- Fixed by config/deck_types.yaml:39-42 (`- {layout: cover_title, class: B, content: brief}`). No rationale prose in that file for this row.
- Files checked: build/decks/bcm_full/storyline.yaml (page row); build/decks/bcm_full/pages/p01_cover_title/spec.yaml (absent); build/decks/bcm_full/pages/p01_cover_title/build.log; build/decks/bcm_full/pages/p01_cover_title/write_spec.log (absent); build/decks/bcm_full/pages/p01_cover_title/qa.txt; build/decks/bcm_full/pages/p01_cover_title/block.txt (absent)

**p02_divider**
- Skeleton rule, not a choice per page: engine/storyline.py:94-109 inserts `tc_agenda_object` for the TOC and every section with `divider: true` (config/deck_types.yaml). No per-page rationale exists or is expected.
- Files checked: build/decks/bcm_full/storyline.yaml (page row); build/decks/bcm_full/pages/p02_divider/spec.yaml (absent); build/decks/bcm_full/pages/p02_divider/build.log; build/decks/bcm_full/pages/p02_divider/write_spec.log (absent); build/decks/bcm_full/pages/p02_divider/qa.txt; build/decks/bcm_full/pages/p02_divider/block.txt (absent)

**p03_headed_columns**
- Verbatim comment, config/deck_types.yaml:50-59: see Section 1.2 quote block 'understanding'.
- Drafter notes in spec.yaml (`notes:`, verbatim) mention layout capacity, not layout choice: "Column 1 drops 'and on what terms' from the framing of the decision, 'steel and' from the Stream 1 market scope, and 'strategy' from the Stream 2 title, all for the word cap. The Stream 1 line now reads 'European scrap flows', which is narrower than the brief's 'European steel and scrap market'." | "Stream 3's endpoint, 'narrowed to one or two', is omitted from column 1 for space; it is the natural place for a process-chain graphic on the Stream 3 page." | "Column 2 states each question as an open test. 'Certified' is cut from the TSR line and 'and their procurement arms' from the competitive screen line, both for the word cap; the full framing belongs on the Stream 1 and Stream 3 approach pages." | "The specific evidence for the TSR cleanliness question (mill specifications versus buyer testimony) is left to the Stream 1 approach page rather than compressed here." | "Column 3's evidence line is a placeholder at the level the brief supports; the source list should be confirmed at kick-off before this page is issued." | "No caveat is written on the page. If the reviewer wants one, the point to make is that the five-week window fixes the depth of primary interviewing in Morocco and Turkey."
- Files checked: build/decks/bcm_full/storyline.yaml (page row); build/decks/bcm_full/pages/p03_headed_columns/spec.yaml; build/decks/bcm_full/pages/p03_headed_columns/build.log; build/decks/bcm_full/pages/p03_headed_columns/write_spec.log (absent); build/decks/bcm_full/pages/p03_headed_columns/qa.txt; build/decks/bcm_full/pages/p03_headed_columns/block.txt (absent)

**p04_divider**
- Skeleton rule, not a choice per page: engine/storyline.py:94-109 inserts `tc_agenda_object` for the TOC and every section with `divider: true` (config/deck_types.yaml). No per-page rationale exists or is expected.
- Files checked: build/decks/bcm_full/storyline.yaml (page row); build/decks/bcm_full/pages/p04_divider/spec.yaml (absent); build/decks/bcm_full/pages/p04_divider/build.log; build/decks/bcm_full/pages/p04_divider/write_spec.log (absent); build/decks/bcm_full/pages/p04_divider/qa.txt; build/decks/bcm_full/pages/p04_divider/block.txt (absent)

**p05_stacked_column_with_insights**
- Layout rationale: **no rationale recorded**. The architect's JSON carried only `layout` (schema: prompts/architect.md:19-27); storyline.py assemble() copies layout/thesis/claims/why_here/relation (engine/storyline.py:476-487) and no raw architect output is kept for this deck (no `.storyline.out` under build/decks/bcm_full/; find over build/ and docs/ for `why_here` outside storyline copies: only docs/ROADMAP_v2_revision_01.md prose). chart_picker's `layout_ok`/`layout_reason` is printed only when false (engine/write_spec.py:431-434); the page's write_spec.log carries no such WARNING line, so the verdict was true and its text was not written.
- Position rationale (storyline.yaml `why_here`, verbatim, NOT a layout rationale): "Opens the section on the feedstock pool the whole PIR model draws from, before any assertion about BCM's position inside it."
- Relation judged (storyline.yaml `relation`): `reading`; the layout presumes ['reading'] (brand/dwdg/mapping.yaml, layout `stacked_column_with_insights` `relations:`).
- Files checked: build/decks/bcm_full/storyline.yaml (page row); build/decks/bcm_full/pages/p05_stacked_column_with_insights/spec.yaml; build/decks/bcm_full/pages/p05_stacked_column_with_insights/build.log; build/decks/bcm_full/pages/p05_stacked_column_with_insights/write_spec.log; build/decks/bcm_full/pages/p05_stacked_column_with_insights/qa.txt; build/decks/bcm_full/pages/p05_stacked_column_with_insights/block.txt (absent)

**p06_column_simple_with_insights**
- Layout rationale: **no rationale recorded**. The architect's JSON carried only `layout` (schema: prompts/architect.md:19-27); storyline.py assemble() copies layout/thesis/claims/why_here/relation (engine/storyline.py:476-487) and no raw architect output is kept for this deck (no `.storyline.out` under build/decks/bcm_full/; find over build/ and docs/ for `why_here` outside storyline copies: only docs/ROADMAP_v2_revision_01.md prose). chart_picker's `layout_ok`/`layout_reason` is printed only when false (engine/write_spec.py:431-434); the page's write_spec.log carries no such WARNING line, so the verdict was true and its text was not written.
- Position rationale (storyline.yaml `why_here`, verbatim, NOT a layout rationale): "Follows today's pool with its trajectory, so the section moves from situation to what could move it, and the scenario chart is read by the sourced production data rather than by opinion."
- Relation judged (storyline.yaml `relation`): `reading`; the layout presumes ['reading'] (brand/dwdg/mapping.yaml, layout `column_simple_with_insights` `relations:`).
- Files checked: build/decks/bcm_full/storyline.yaml (page row); build/decks/bcm_full/pages/p06_column_simple_with_insights/spec.yaml; build/decks/bcm_full/pages/p06_column_simple_with_insights/build.log; build/decks/bcm_full/pages/p06_column_simple_with_insights/write_spec.log; build/decks/bcm_full/pages/p06_column_simple_with_insights/qa.txt; build/decks/bcm_full/pages/p06_column_simple_with_insights/block.txt (absent)

**p07_headed_columns**
- Layout rationale: **no rationale recorded**. The architect's JSON carried only `layout` (schema: prompts/architect.md:19-27); storyline.py assemble() copies layout/thesis/claims/why_here/relation (engine/storyline.py:476-487) and no raw architect output is kept for this deck (no `.storyline.out` under build/decks/bcm_full/; find over build/ and docs/ for `why_here` outside storyline copies: only docs/ROADMAP_v2_revision_01.md prose). chart_picker's `layout_ok`/`layout_reason` is printed only when false (engine/write_spec.py:431-434); the page's write_spec.log carries no such WARNING line, so the verdict was true and its text was not written.
- Position rationale (storyline.yaml `why_here`, verbatim, NOT a layout rationale): "Closes context on the player once the market has been established, and hands the competitor section the definition of what a rival would have to replicate."
- Relation judged (storyline.yaml `relation`): `single_subject_profile`; the layout presumes ['parallel', 'single_subject_profile'] (brand/dwdg/mapping.yaml, layout `headed_columns` `relations:`).
- Files checked: build/decks/bcm_full/storyline.yaml (page row); build/decks/bcm_full/pages/p07_headed_columns/spec.yaml; build/decks/bcm_full/pages/p07_headed_columns/build.log; build/decks/bcm_full/pages/p07_headed_columns/write_spec.log; build/decks/bcm_full/pages/p07_headed_columns/qa.txt; build/decks/bcm_full/pages/p07_headed_columns/block.txt (absent)

**p08_divider**
- Skeleton rule, not a choice per page: engine/storyline.py:94-109 inserts `tc_agenda_object` for the TOC and every section with `divider: true` (config/deck_types.yaml). No per-page rationale exists or is expected.
- Files checked: build/decks/bcm_full/storyline.yaml (page row); build/decks/bcm_full/pages/p08_divider/spec.yaml (absent); build/decks/bcm_full/pages/p08_divider/build.log; build/decks/bcm_full/pages/p08_divider/write_spec.log (absent); build/decks/bcm_full/pages/p08_divider/qa.txt; build/decks/bcm_full/pages/p08_divider/block.txt (absent)

**p09_data_table**
- Layout rationale: **no rationale recorded**. The architect's JSON carried only `layout` (schema: prompts/architect.md:19-27); storyline.py assemble() copies layout/thesis/claims/why_here/relation (engine/storyline.py:476-487) and no raw architect output is kept for this deck (no `.storyline.out` under build/decks/bcm_full/; find over build/ and docs/ for `why_here` outside storyline copies: only docs/ROADMAP_v2_revision_01.md prose). chart_picker's `layout_ok`/`layout_reason` is printed only when false (engine/write_spec.py:431-434); the page's write_spec.log carries no such WARNING line, so the verdict was true and its text was not written.
- Position rationale (storyline.yaml `why_here`, verbatim, NOT a layout rationale): "Opens the section with the whole field judged on one set of typed columns, so the next page's single transaction is read against a known map."
- Relation judged (storyline.yaml `relation`): `board`; the layout presumes ['board'] (brand/dwdg/mapping.yaml, layout `data_table` `relations:`).
- Table binding (storyline.yaml): `table: competitors`, `table_columns: ['feedstock_origin', 'volume', 'acquisition_mode', 'overlap_n']`, `table_rows: ['TSR', 'Derichebourg', 'Scholz', 'Stena', 'Paprec', 'Galloo', 'Kuusakoski', 'CMC Poland', 'Toyota Tsusho']`.
- Files checked: build/decks/bcm_full/storyline.yaml (page row); build/decks/bcm_full/pages/p09_data_table/spec.yaml; build/decks/bcm_full/pages/p09_data_table/build.log; build/decks/bcm_full/pages/p09_data_table/write_spec.log; build/decks/bcm_full/pages/p09_data_table/qa.txt; build/decks/bcm_full/pages/p09_data_table/block.txt (absent)

**p10_column_simple_with_insights**
- Layout rationale: **no rationale recorded**. The architect's JSON carried only `layout` (schema: prompts/architect.md:19-27); storyline.py assemble() copies layout/thesis/claims/why_here/relation (engine/storyline.py:476-487) and no raw architect output is kept for this deck (no `.storyline.out` under build/decks/bcm_full/; find over build/ and docs/ for `why_here` outside storyline copies: only docs/ROADMAP_v2_revision_01.md prose). chart_picker's `layout_ok`/`layout_reason` is printed only when false (engine/write_spec.py:431-434); the page's write_spec.log carries no such WARNING line, so the verdict was true and its text was not written.
- Position rationale (storyline.yaml `why_here`, verbatim, NOT a layout rationale): "Follows the static board with the one completed transaction that redraws it, ending the section on the live change rather than on the inventory."
- Relation judged (storyline.yaml `relation`): `reading`; the layout presumes ['reading'] (brand/dwdg/mapping.yaml, layout `column_simple_with_insights` `relations:`).
- Files checked: build/decks/bcm_full/storyline.yaml (page row); build/decks/bcm_full/pages/p10_column_simple_with_insights/spec.yaml; build/decks/bcm_full/pages/p10_column_simple_with_insights/build.log; build/decks/bcm_full/pages/p10_column_simple_with_insights/write_spec.log; build/decks/bcm_full/pages/p10_column_simple_with_insights/qa.txt; build/decks/bcm_full/pages/p10_column_simple_with_insights/block.txt (absent)

**p11_divider**
- Skeleton rule, not a choice per page: engine/storyline.py:94-109 inserts `tc_agenda_object` for the TOC and every section with `divider: true` (config/deck_types.yaml). No per-page rationale exists or is expected.
- Files checked: build/decks/bcm_full/storyline.yaml (page row); build/decks/bcm_full/pages/p11_divider/spec.yaml (absent); build/decks/bcm_full/pages/p11_divider/build.log; build/decks/bcm_full/pages/p11_divider/write_spec.log (absent); build/decks/bcm_full/pages/p11_divider/qa.txt; build/decks/bcm_full/pages/p11_divider/block.txt (absent)

**p12_headed_columns**
- Deck-type default for `repeat: per_workstream` rows (config/deck_types.yaml:142-143) plus verbatim brief comment (build/decks/bcm_full/brief.yaml:6-10): see Section 1.2 quote block 'approach / brief'.
- Drafter notes in spec.yaml (`notes:`, verbatim) mention layout capacity, not layout choice: "Entries were split and shortened to hold the 10 word cap; the column 1 approach now runs as two steps, sizing then reconciling." | "The post-consumer fork (own the shredding capex versus partner with an owner of the equipment) is not covered here; it belongs to the Stream 3 options page, and this page only feeds it the grade and volume evidence." | "PIR and TSR are written as they appear in the brief; no expansion was invented for either." | "Dropped for capacity from column 1: the price and spread history under the balance, and the split between production scrap and end-of-life scrap in the forecast. Both can move to a second Stream 1 page." | "Dropped for capacity from column 3: the named counterparty long list per country, and whether a mill procurement arm would contract directly. Suggest a back-up page." | "No timeline or team detail on this page; the 5 weeks from kick-off 27 August to final SteerCo end September 2026 sits on the plan page." | "Caveat for the reviewer, not written into any slot: the cleanliness comparison depends on mills sharing grade specifications, so the evidence base may end up narrower than the interview list."
- Files checked: build/decks/bcm_full/storyline.yaml (page row); build/decks/bcm_full/pages/p12_headed_columns/spec.yaml; build/decks/bcm_full/pages/p12_headed_columns/build.log; build/decks/bcm_full/pages/p12_headed_columns/write_spec.log (absent); build/decks/bcm_full/pages/p12_headed_columns/qa.txt; build/decks/bcm_full/pages/p12_headed_columns/block.txt (absent)

**p13_headed_columns**
- Deck-type default for `repeat: per_workstream` rows (config/deck_types.yaml:142-143) plus verbatim brief comment (build/decks/bcm_full/brief.yaml:6-10): see Section 1.2 quote block 'approach / brief'.
- Drafter notes in spec.yaml (`notes:`, verbatim) mention layout capacity, not layout choice: "Interview coverage (commercial leads, plant managers, a sample of counterparties) was cut for space; it sits behind the customer and supplier mapping and can be added as a fourth group if the layout gains a column." | "The cleanliness comparison against TSR's certified post-consumer grade is written up under Stream 1, since the evidence is market-side; Stream 2 only supplies BCM's own quality and yield data as an input." | "The competitive screen in Poland, Morocco and Turkey and the post-consumer capex fork belong to Streams 1 and 3 respectively and are not restated here." | "No financial figures appear on this page: the brief carries none, so the bridge is described by method only."
- Files checked: build/decks/bcm_full/storyline.yaml (page row); build/decks/bcm_full/pages/p13_headed_columns/spec.yaml; build/decks/bcm_full/pages/p13_headed_columns/build.log; build/decks/bcm_full/pages/p13_headed_columns/write_spec.log (absent); build/decks/bcm_full/pages/p13_headed_columns/qa.txt; build/decks/bcm_full/pages/p13_headed_columns/block.txt (absent)

**p14_process_chain**
- Per-item layout override in the brief (build/decks/bcm_full/brief.yaml:11-12: `{text: "Stream 3: ...", layout: process_chain}`), mechanism engine/storyline.py:127-136. Verbatim comment brief.yaml:6-10: see Section 1.2 quote block 'approach / brief'.
- Drafter notes in spec.yaml (`notes:`, verbatim) mention layout capacity, not layout choice: "Step durations are written as phase labels rather than week numbers: the brief gives only the kick-off date of 27 August, the five-week span and the final SteerCo at end September 2026, so numbered weeks would be invented." | "The test of whether TSR's certified post-consumer grade closes the cleanliness gap is not placed here; it is evidence work for Stream 1 and Stream 2 that feeds the Stream 3 criteria at step 2. Flagging in case the reviewer wants a cross-reference line on this page." | "The competitive screen in Poland, Morocco and Turkey is shown here only as the counterparty interview step. If the reviewer wants the screen described as market work as well, it needs a line on the Stream 1 page." | "Cut from step 5 for capacity: the intended output form (terms, next steps and an owner for each of the one or two options). Available if a sixth step or a deliverables page carries it."
- Files checked: build/decks/bcm_full/storyline.yaml (page row); build/decks/bcm_full/pages/p14_process_chain/spec.yaml; build/decks/bcm_full/pages/p14_process_chain/build.log; build/decks/bcm_full/pages/p14_process_chain/write_spec.log (absent); build/decks/bcm_full/pages/p14_process_chain/qa.txt; build/decks/bcm_full/pages/p14_process_chain/block.txt (absent)

**p15_main_with_sidebar**
- Fixed by config/deck_types.yaml:144; verbatim anchor comment deck_types.yaml:136-140: see Section 1.2 quote block 'approach'.
- Drafter notes in spec.yaml (`notes:`, verbatim) mention layout capacity, not layout choice: "Sidebar entries cut to the 9-word cap; each question is now split across short lines, so the full phrasing of the three focus questions sits in the main column and in the brief." | "PIR, TSR and SteerCo are carried as they appear in the brief; no expansion is written because the brief does not supply one. Confirm the expansions before the deck goes out." | "Only the figures in the brief are used: 2035, 2021 to 2025, six archetypes, one or two, 5 weeks, 27 August, end September 2026. No week-by-week milestone schedule is shown, since the brief carries no dates between kick-off and the final SteerCo." | "Left out for space: the interim readout structure (number and audience of checkpoints) and the criteria list for the six archetypes. Both would need a second page or a client decision." | "If a caveat is wanted on the cleanliness test, that trial data may be limited to what mills will release, it belongs in a caveat line the reviewer adds, not in these slots."
- Files checked: build/decks/bcm_full/storyline.yaml (page row); build/decks/bcm_full/pages/p15_main_with_sidebar/spec.yaml; build/decks/bcm_full/pages/p15_main_with_sidebar/build.log; build/decks/bcm_full/pages/p15_main_with_sidebar/write_spec.log (absent); build/decks/bcm_full/pages/p15_main_with_sidebar/qa.txt; build/decks/bcm_full/pages/p15_main_with_sidebar/block.txt (absent)

**p16_gantt_timeline**
- Fixed by config/deck_types.yaml:149; verbatim anchor comment deck_types.yaml:147-148: see Section 1.2 quote block 'workplan'.
- Files checked: build/decks/bcm_full/storyline.yaml (page row); build/decks/bcm_full/pages/p16_gantt_timeline/spec.yaml (absent); build/decks/bcm_full/pages/p16_gantt_timeline/build.log; build/decks/bcm_full/pages/p16_gantt_timeline/write_spec.log (absent); build/decks/bcm_full/pages/p16_gantt_timeline/qa.txt; build/decks/bcm_full/pages/p16_gantt_timeline/block.txt (absent)

**p17_divider**
- Skeleton rule, not a choice per page: engine/storyline.py:94-109 inserts `tc_agenda_object` for the TOC and every section with `divider: true` (config/deck_types.yaml). No per-page rationale exists or is expected.
- Files checked: build/decks/bcm_full/storyline.yaml (page row); build/decks/bcm_full/pages/p17_divider/spec.yaml (absent); build/decks/bcm_full/pages/p17_divider/build.log; build/decks/bcm_full/pages/p17_divider/write_spec.log (absent); build/decks/bcm_full/pages/p17_divider/qa.txt; build/decks/bcm_full/pages/p17_divider/block.txt (absent)

**p18_person_grid**
- Fixed by config/deck_types.yaml:158-160 (`per_member`, `max: 3`); verbatim anchor comment deck_types.yaml:152-157: see Section 1.2 quote block 'team'.
- Files checked: build/decks/bcm_full/storyline.yaml (page row); build/decks/bcm_full/pages/p18_person_grid/spec.yaml (absent); build/decks/bcm_full/pages/p18_person_grid/build.log; build/decks/bcm_full/pages/p18_person_grid/write_spec.log (absent); build/decks/bcm_full/pages/p18_person_grid/qa.txt; build/decks/bcm_full/pages/p18_person_grid/block.txt (absent)

**p19_bio_profile**
- Fixed by config/deck_types.yaml:158-160 (`per_member`, `max: 3`); verbatim anchor comment deck_types.yaml:152-157: see Section 1.2 quote block 'team'.
- Held: block.txt last record (verbatim): p19_bio_profile BLOCKED (N37 slot-set reconciliation): mapping declares text shape(s) ['slot_exp_body', 'slot_profile_body'] and the payload does not fill them; denominator = mapping text elements (4), filled 2
- Files checked: build/decks/bcm_full/storyline.yaml (page row); build/decks/bcm_full/pages/p19_bio_profile/spec.yaml (absent); build/decks/bcm_full/pages/p19_bio_profile/build.log (absent); build/decks/bcm_full/pages/p19_bio_profile/write_spec.log (absent); build/decks/bcm_full/pages/p19_bio_profile/qa.txt (absent); build/decks/bcm_full/pages/p19_bio_profile/block.txt

**p20_bio_profile**
- Fixed by config/deck_types.yaml:158-160 (`per_member`, `max: 3`); verbatim anchor comment deck_types.yaml:152-157: see Section 1.2 quote block 'team'.
- Held: block.txt last record (verbatim): p20_bio_profile BLOCKED (N37 slot-set reconciliation): mapping declares text shape(s) ['slot_exp_body', 'slot_profile_body'] and the payload does not fill them; denominator = mapping text elements (4), filled 2
- Files checked: build/decks/bcm_full/storyline.yaml (page row); build/decks/bcm_full/pages/p20_bio_profile/spec.yaml (absent); build/decks/bcm_full/pages/p20_bio_profile/build.log (absent); build/decks/bcm_full/pages/p20_bio_profile/write_spec.log (absent); build/decks/bcm_full/pages/p20_bio_profile/qa.txt (absent); build/decks/bcm_full/pages/p20_bio_profile/block.txt

**p21_divider**
- Skeleton rule, not a choice per page: engine/storyline.py:94-109 inserts `tc_agenda_object` for the TOC and every section with `divider: true` (config/deck_types.yaml). No per-page rationale exists or is expected.
- Files checked: build/decks/bcm_full/storyline.yaml (page row); build/decks/bcm_full/pages/p21_divider/spec.yaml (absent); build/decks/bcm_full/pages/p21_divider/build.log; build/decks/bcm_full/pages/p21_divider/write_spec.log (absent); build/decks/bcm_full/pages/p21_divider/qa.txt; build/decks/bcm_full/pages/p21_divider/block.txt (absent)

**p22_left_rail_menu**
- Fixed by config/deck_types.yaml:170-171; verbatim anchor comment deck_types.yaml:163-169: see Section 1.2 quote block 'credentials'.
- Files checked: build/decks/bcm_full/storyline.yaml (page row); build/decks/bcm_full/pages/p22_left_rail_menu/spec.yaml (absent); build/decks/bcm_full/pages/p22_left_rail_menu/build.log; build/decks/bcm_full/pages/p22_left_rail_menu/write_spec.log (absent); build/decks/bcm_full/pages/p22_left_rail_menu/qa.txt; build/decks/bcm_full/pages/p22_left_rail_menu/block.txt (absent)

**p23_logo_wall**
- Fixed by config/deck_types.yaml:170-171; verbatim anchor comment deck_types.yaml:163-169: see Section 1.2 quote block 'credentials'.
- Files checked: build/decks/bcm_full/storyline.yaml (page row); build/decks/bcm_full/pages/p23_logo_wall/spec.yaml (absent); build/decks/bcm_full/pages/p23_logo_wall/build.log; build/decks/bcm_full/pages/p23_logo_wall/write_spec.log (absent); build/decks/bcm_full/pages/p23_logo_wall/qa.txt; build/decks/bcm_full/pages/p23_logo_wall/block.txt (absent)

### 1.2 Verbatim rationale blocks referenced above

**understanding (p03)** - config/deck_types.yaml:47-60

```
  47      - key: understanding
  48        required: true
  49        # Anchor (owner ruling 2026-09-07, storyline revision (a)): RFP
  50        # "Slide 1 Context" = understanding of the issues and REFORMULATION
  51        # of the decision questions (EN summary line 106). The one page
  52        # where the bidder says what it heard; the old skeleton jumped
  53        # straight into analysis - a missing page, not a saved one.
  54        # B draft on headed_columns: the reformulated decision questions
  55        # read as co-equal columns. single_text_block was considered and
  56        # set aside - its ONE-assertion rule (blocking since 2026-09-07)
  57        # cannot carry several reformulated questions. Owner reviews the
  58        # draft raw, layout swappable at that review.
  59        pages:
  60          - {layout: headed_columns, class: B, content: draft}
```

**context section budget and allowed_layouts (A pages p05-p07)** - config/deck_types.yaml:61-98

```
  61      - key: context            # understanding of the situation and market
  62        required: true
  63        divider: true
  64        class: A
  65        # Budget re-derived 2026-09-07 (owner order): anchored to the RFP's
  66        # own oral-pitch structure - "Slide 6-10 First analysis" gives FIVE
  67        # analysis pages TOTAL for this section plus competition combined
  68        # Provenance of the per-slide structure: Sebastien's brief email.
  69        # The owner checked the quotation against the original on 2026-09-07:
  70        # VERIFIED VERBATIM (Slide 1 Context / Slide 2 Approach / Slide 3-4-5
  71        # Detailed approach / Slide 6-10 First analysis / Slide 11 Calendar /
  72        # Slide 12 Team). The RFP PDF's text layer remains glyph-encoded and
  73        # machine-unreadable; verification was human, against the original.
  74        # Split 3/2: the RFP's Stream 1 bullets weight market mapping over
  75        # the competitor screen ("Position BCM against its main European
  76        # competitors" is one bullet among several). The former 3-7 was the
  77        # CH4 demo skeleton's number carried in unanchored
  78        # (design_CH4_workflow_demo.md:177-178) - withdrawn.
  79        # NOTE the RFP also has "Slide 1 Context" = understanding of the
  80        # issues and REFORMULATION of the decision questions (proposal-
  81        # content bullet 1). The current skeleton has no reformulation
  82        # page; flagged to the owner 2026-09-07, not silently added.
  83        min_pages: 2
  84        max_pages: 3
  85        # single_text_block has no footnote slot, so it cannot carry an
  86        # A page (ruled 2026-08-31); it stays available as a B statement
  87        # page if a deck type ever declares one.
  88        # chart_full removed 2026-08-31: fill-broken (swallows the first
  89        # payload row on both charts, mapping comment has the evidence);
  90        # returns after a human tc-UI investigation.
  91        # labeled_row_stack: A5 shim (owner 2026-08-31) - the library
  92        # has no ranked-list layout (N29), so an ordered_member page
  93        # falls back to labeled_row_stack with explicit rank labels.
  94        # Remove alongside the mapping shim when a ranked layout lands.
  95        allowed_layouts: [stacked_column_with_insights,
  96                          column_simple_with_insights,
  97                          headed_columns, table_block,
  98                          labeled_row_stack]
```

**competition section budget and allowed_layouts (A pages p09-p10)** - config/deck_types.yaml:99-133

```
  99      - key: competition         # owner ruling 2026-09-06: the RFP's own
 100        required: true           # Stream 1 reads "Position BCM against its
 101        divider: true            # main European competitors in PIR/PCR
 102        class: A                 # scrap" - the skeleton lacking this
 103        min_pages: 2             # section was the skeleton being
 104        max_pages: 2             # incomplete, not content in the wrong
 105                                 # Budget re-derived 2026-09-07: shares the
 106                                 # RFP's five "First analysis" slides with
 107                                 # context (3/2 split, see context note) -
 108                                 # the section was ADDED without shrinking
 109                                 # the rest (owner: my omission); now it is
 110                                 # inside the total pot, not on top of it.
 111                                 # The former 2-7 ceiling (6 -> 7 on
 112                                 # 2026-09-06 for the board page) was
 113                                 # unanchored - withdrawn.
 114                                 # place. Sits AFTER context (the reader
 115                                 # first learns the market and the asset,
 116                                 # then who else stands in it and where
 117                                 # BCM sits) and BEFORE approach (the
 118                                 # pitch of what we will do follows from
 119                                 # what is known, never precedes it).
 120        # labeled_row_stack deliberately absent: it is the ranked-list
 121        # shim (A5) and carries sequence decoration the P1(b) rule makes
 122        # mandatory; competitor profiles are not an ordered sequence, and
 123        # the architect kept allocating it without sequence: i/N (three
 124        # retries, 2026-09-06). Profile pages take headed_columns or the
 125        # insights families; the board takes data_table.
 126        # profile_row_stack (owner ruling 2026-09-07, shim path A):
 127        # competitor PROFILE pages take the profile variant - one entity
 128        # against the question rail. Re-registered after the hand-made
 129        # master page 18 passed the owner's open-verify (stamp b0dfe36e).
 130        allowed_layouts: [data_table, headed_columns,
 131                          stacked_column_with_insights,
 132                          column_simple_with_insights,
 133                          table_block, profile_row_stack]
```

**approach (p12-p15)** - config/deck_types.yaml:134-144

```
 134      - key: approach
 135        required: true
 136        divider: true
 137        # Anchor (2026-09-07): RFP "Slide 2 Approach" = the overview page
 138        # (main_with_sidebar) and "Slide 3-4-5 Detailed approach" = one page
 139        # per workstream x3 (per_workstream). Counts already match the RFP;
 140        # unchanged.
 141        pages:
 142          - {layout: headed_columns, class: B, content: draft,
 143             repeat: per_workstream}
 144          - {layout: main_with_sidebar, class: B, content: draft}
```

**workplan (p16)** - config/deck_types.yaml:145-149

```
 145      - key: workplan
 146        required: true
 147        # Anchor (2026-09-07): RFP "Slide 11 Calendar". One page; unchanged.
 148        pages:
 149          - {layout: gantt_timeline, class: B, content: tc_manual}
```

**team (p18-p20)** - config/deck_types.yaml:150-160

```
 150      - key: team
 151        required: true
 152        divider: true
 153        # Anchor (2026-09-07): RFP "Slide 12 Team" = the grid page; the bio
 154        # pages anchor to the proposal-content bullet "Proposed team:
 155        # responsible partner, seniority commitment, PROFILES, location,
 156        # and availability" (RFP EN summary line 109). Unchanged.
 157        pages:
 158          - {layout: person_grid, class: B, content: brief}
 159          - {layout: bio_profile, class: B, content: brief,
 160             repeat: per_member, max: 3}
```

**credentials (p22-p23)** - config/deck_types.yaml:161-171

```
 161      - key: credentials
 162        required: true
 163        divider: true
 164        # Anchor (2026-09-07): RFP proposal-content bullets "Relevant
 165        # experience: steel/scrap, automotive, circularity ..." and
 166        # "Comparable client references" (EN summary lines 110, 114). Not in
 167        # the RFP's 12-slide pitch structure; carried as proposal content.
 168        # Cover and toc are house deck overhead, likewise outside the 12.
 169        pages:
 170          - {layout: left_rail_menu, class: B, content: fixed}
 171          - {layout: logo_wall, class: B, content: fixed}
```

**approach / brief: Stream 3 layout override (p14) and Streams 1-2 default (p12-p13)** - build/decks/bcm_full/brief.yaml:5-13

```
   5  workstreams:
   6    - "Stream 1: European steel and scrap market to 2035, priority on PIR flows"
   7    - "Stream 2: BCM standalone performance and strategy, 2021 to 2025 bridge"
   8    # Stream 3 is a linear funnel (frame -> screen -> narrow) - reading
   9    # order IS the process order, so it takes process_chain (owner ruling
  10    # 2026-09-21). Streams 1-2 are parallel workpackages and keep the
  11    # deck-type default headed_columns (p20 ruled headed_columns:
  12    # parallel workpackages, not a sequence).
  13    - {text: "Stream 3: partnership options, six archetypes narrowed to one or two",
```

**divider insertion rule (p02, p04, p08, p11, p17, p21)** - engine/storyline.py:88-114

```
  88  def instantiate_skeleton(deck_type, brief):
  89      """(fixed B pages in order, open A sections). Pure lookup, no model."""
  90      fixed, open_sections = [], []
  91      for sec in deck_type["sections"]:
  92          if not sec.get("required", False) and not sec.get("pages"):
  93              continue
  94          if sec.get("divider"):
  95              # Owner ruling 2026-08-31 (p02/p03): a divider immediately
  96              # after the TOC page is skipped - the transition into the
  97              # first chapter IS the table of contents, and the reader
  98              # otherwise turns past two near-identical agenda pages with
  99              # no content between them. Later chapters keep their
 100              # dividers (those mark real transitions). The TOC page is
 101              # the tc_agenda row WITHOUT role: divider; a preceding
 102              # chapter divider never suppresses the next one.
 103              after_toc = (fixed
 104                           and fixed[-1].get("layout") == "tc_agenda_object"
 105                           and fixed[-1].get("role") != "divider")
 106              if not after_toc:
 107                  fixed.append({"section": sec["key"], "class": "B",
 108                                "layout": "tc_agenda_object",
 109                                "content": "derived", "role": "divider"})
 110          if sec.get("class") == "A":
 111              open_sections.append(sec)
 112              fixed.append({"section": sec["key"], "class": "A",
 113                            "role": "open"})  # placeholder, replaced in step 2
 114              continue
```

**per-item layout override mechanism (p14)** - engine/storyline.py:115-141

```
 115          for page in sec.get("pages") or []:
 116              repeat = page.get("repeat")
 117              if repeat:
 118                  key = REPEAT_LISTS[repeat]
 119                  items = brief.get(key) or []
 120                  if page.get("max"):
 121                      items = items[: page["max"]]
 122                  for item in items:
 123                      row = {k: v for k, v in page.items()
 124                             if k not in ("repeat", "max")}
 125                      row.update({"section": sec["key"], "class": page["class"],
 126                                  "repeat_item": item})
 127                      # Per-item layout override lives in the BRIEF (project
 128                      # side), never in deck_types (generic): a repeat item
 129                      # given as {text, layout} swaps the page's layout
 130                      # (owner ruling 2026-09-07 - Stream 3 "frame, screen,
 131                      # narrow" is a linear process and takes process_chain;
 132                      # the deck-type default stays headed_columns).
 133                      if isinstance(item, dict):
 134                          row["repeat_item"] = item.get("text", "")
 135                          if item.get("layout"):
 136                              row["layout"] = item["layout"]
 137                      fixed.append(row)
 138              else:
 139                  row = dict(page)
 140                  row["section"] = sec["key"]
 141                  fixed.append(row)
```

### 1.3 Storyline-level warnings and critic notes about layouts (build/decks/bcm_full/storyline.yaml `warnings:` / `critic:`, verbatim)

- warning: pages 12-13 run the same layout 'headed_columns' (length 2)
- warning: pages 19-20 run the same layout 'bio_profile' (length 2)
- warning: layout 'headed_columns' carries both A and B pages - page-class boundary unclear: the reader cannot tell a finding from a plan by the page's look
- warning: section 'team': 2 of 3 content pages use 'bio_profile'
- critic (contradiction, pages [9, 10]): Page 9 asserts no rival's footprint covers BCM's countries and that each competitor overlaps only a different part of the map; page 10 then says the Scholz acquisition puts Derichebourg into Germany and into countries where BCM already operates. As worded, page 10 supplies the overlap page 9 denies — one of the two theses needs a scope qualifier (e.g. 'no single rival covers the whole footprint').
- critic (order, pages [7, 9, 10]): Page 7 states the conclusion of the competitive argument (BCM's defensible position is the resident plant slot, not owned processing assets) inside the context section, before the competition evidence on pages 9-10 that would justify it. The reader meets the rebuttal to the Derichebourg threat before the threat is introduced.

Note: the third warning string contains six Chinese characters; it is quoted verbatim from engine/storyline.py:550 (and once more in the code block 3.16) and is the only non-English text in this report.

## 2. Layout vocabulary

### 2.1 `when_to_use` of the 18 layouts (brand/dwdg/mapping.yaml, verbatim; line numbers of the layout key and of the field)

**bio_profile** (mapping.yaml:243; when_to_use at :249)  
relations=['single_subject_profile'] requires_table=None preconditions=None pack=None pipeline_status=None footnote slot=False chart slots=0

> Use for one team member's profile page in a proposal: who this person is and why they are relevant to this engagement, followed by their track record. One person per page; D31-D35 ship five geometrically identical pages in a row. Avoid for client-side people (use person_grid for galleries of many people) and for firm-level credentials (that is left_rail_menu or the track-record layouts). Signals: the page title is a person's name and role; content divides into "profile and relevance" plus "experiences"; a portrait photo anchors the top left.

**chart_full** (mapping.yaml:1092; when_to_use at :1106)  
relations=None requires_table=None preconditions=None pack=None pipeline_status=None footnote slot=True chart slots=2

> Use when one quantified comparison IS the page: full-width think-cell chart(s), title stating the conclusion, no side commentary. C3 pairs a main chart with a smaller lower panel comparing a second cut of the same data. Argument shape (BL2): this layout argues levels and composition - what things amount to, side by side. Avoid when the reader needs prose interpretation beside the chart - that is chart_side_text (stacked_column_with_insights) - and when the point is change over time with commentary, which wants period columns and an insights rail, not a single wide snapshot.

**column_simple_with_insights** (mapping.yaml:1336; when_to_use at :1342)  
relations=['reading'] requires_table=None preconditions=None pack=None pipeline_status=None footnote slot=True chart slots=1

> Use when the argument is the level DIFFERENCE between a handful of options, scenarios or peers at one moment: one column each, values on the columns, the reading on the right. Argument shape first (BL2): if the point is how a composition moves across periods, that is stacked_column_with_insights; if the categories need long labels that cannot sit under columns, that is the backlog bar variant. Signals: the title compares alternatives ("every scenario lifts", "X exceeds Y"); columns are peers, not periods; one series.

**cover_title** (mapping.yaml:412; when_to_use at :414)  
relations=None requires_table=None preconditions=None pack=None pipeline_status=None footnote slot=False chart slots=0

> Use as page 1 of every deliverable: study name, genre line, date. This is the art variant (brand watermark canvas from the "Cover" slide layout); a photo-cover variant exists in the source decks but is not built yet. Avoid for section openers inside the deck - those are tc_agenda_object chapters or section layouts. Signals: it is literally the first page; nothing on it argues anything.

**data_table** (mapping.yaml:1440; when_to_use at :1450)  
relations=['board'] requires_table=True preconditions=None pack=None pipeline_status=None footnote slot=True chart slots=0

> Use when the page's evidence is one confirmed table claim: entities as rows, typed attributes as columns, grouping bands from the spec's grouping column. The table is the argument; the thesis states what the board shows. Requires a table binding to a confirmed spec (M4). Avoid for rating grids against a fixed scale (table_block), prose panels (headed_columns), or anything whose rows are not registry entities.

**gantt_timeline** (mapping.yaml:320; when_to_use at :323)  
relations=None requires_table=None preconditions=None pack=None pipeline_status=tc_managed footnote slot=False chart slots=0

> Use for the project-plan page of a proposal: activities against a calendar, phase groups, milestone markers, a meetings summary row. Exactly one per proposal, in the offer/approach section. Avoid for conceptual (undated) sequences - that is process_chain - and for historical timelines of events, which are usually a labeled row or matrix layout. Signals: real calendar dates matter; bars and milestones would need repositioning when dates shift; the source pages (C9, D47, R2, S4) all sit in proposals.

**headed_columns** (mapping.yaml:797; when_to_use at :809)  
relations=['parallel', 'single_subject_profile'] requires_table=None preconditions=None pack=None pipeline_status=None footnote slot=True chart slots=0

> Use when the page's point splits into 2-4 co-equal, mutually independent aspects, each openable by a short column header and each readable top-to-bottom on its own; cross-column comparison must be optional, not required. Exclusions, checked one by one: aspects with an order or causal chain belong to process_chain; a single argument typeset in columns belongs to single_text_block; self-contained bordered boxes with no opening header are card_array (the boundary is content organisation: a header opening a top-down read vs a headerless card); the moment a shared row dimension appears - the same criteria rated per column - it is matrix_grid or table_block; labels running down a left rail with content extending rightwards per row are labeled_row_stack. If two or more exclusions feel partly true, pick the more specific skeleton, not this one.

**labeled_row_stack** (mapping.yaml:460; when_to_use at :483)  
relations=['single_subject_profile', 'ordered_member'] requires_table=None preconditions=['ordered_sequence_member'] pack=True pipeline_status=None footnote slot=True chart slots=0

> Use for one named deployment, company or product instance presented against a fixed question grid: who deployed what and where, who supplied it, what the use case is, what it delivered. The house case-study page - 69 pages across the four decks, always recurring as a pack with identical row labels. Avoid for aggregate evidence across many instances (state_of_play layouts), for comparing instances side by side (matrix_grid or table_block), and for anything whose left column is not a label rail. Signals: page title names one company or deployment; an eyebrow strip carries a running number and sector label; logos and a product photo sit top right.

**left_rail_menu** (mapping.yaml:150; when_to_use at :161)  
relations=['main_aside'] requires_table=None preconditions=None pack=True pipeline_status=None footnote slot=False chart slots=0

> Use for a credentials case page: one past engagement presented against the firm's fixed service menu, the relevant service dimmed-out rail showing where this case sits. Avoid for anything that is not the firm presenting its own track record - client-facing analysis never uses the rail, and a single case study inside a study body belongs to labeled_row_stack or case-study layouts instead. Signals: the deck section is "who we are / what we have done"; pages come as a pack (D16-D27 run twelve in a row); the rail text itself never changes between pages, only the dim masks move and the right half swaps.

**logo_wall** (mapping.yaml:1247; when_to_use at :1253)  
relations=['parallel'] requires_table=None preconditions=None pack=None pipeline_status=None footnote slot=False chart slots=0

> Use for the client-reference wall in credentials sections: two labelled halves of logos. Avoid for anything needing per-logo commentary - that is a labeled row or card layout. Signals: the page's entire argument is "look who we have worked for".

**main_with_sidebar** (mapping.yaml:1026; when_to_use at :1038)  
relations=['main_aside'] requires_table=None preconditions=None pack=None pipeline_status=None footnote slot=False chart slots=0

> Use for a proposal's deliverable-focus page: the numbered outline of what the study will produce in the main area, discussion priorities in the sidebar. Built from D44 alone - a deliberate canonical choice, not a family template (see disclaimer above) - so treat fit beyond that use as unproven. Avoid when the sidebar would just repeat the main content, and when the main body is evidence rather than plan.

**person_grid** (mapping.yaml:1274; when_to_use at :1280)  
relations=['parallel'] requires_table=None preconditions=None pack=None pipeline_status=None footnote slot=False chart slots=0

> Use for the team gallery in credentials sections: a grid of core-team cards plus a rail of network experts. One page shows many people shallowly; one person presented deeply is bio_profile. Avoid for client-side stakeholder maps (ecosystem layouts).

**process_chain** (mapping.yaml:1163; when_to_use at :1175)  
relations=['chain'] requires_table=None preconditions=None pack=None pipeline_status=None footnote slot=True chart slots=0

> Use for a linear left-to-right process: numbered steps, each with a duration tag, an objective and a who/how row. Reading order IS the process order. Avoid for undated conceptual groupings (headed_columns), calendar plans (gantt_timeline) and network diagrams (architecture_diagram - not templated, drawn by hand).

**profile_row_stack** (mapping.yaml:665; when_to_use at :699)  
relations=['single_subject_profile'] requires_table=None preconditions=None pack=True pipeline_status=None footnote slot=True chart slots=0

> Use for ONE named company, deployment or product profiled against a question grid: identity and footprint, assets and supply, what it does, what that means for us. The left rail carries the questions, rows read rightward. Pack semantics (owner ruling 2026-09-07): profile pages in the SAME section share the first three row labels verbatim - the fact rows (Origin / Footprint / Scale class) that must line up when the pages are read side by side; the FOURTH row is per-entity, carrying what is singular about this one (an open question, a downstream position). Comparability comes from the same questions being answered, not from forcing the same label onto unlike facts. The SUBHEAD describes the company, never the page ("French scrap recycler: industrial feedstock, owned yards, metal casting" - yes; "competitor profile and the questions still open" - no; owner ruling 2026-09-07). A profile page speaks about one entity only: cross-company comparison belongs to the mode page or the board, never to a profile row. Avoid for members of an ordered sequence (labeled_row_stack, whose eyebrow numbering is mandatory there), for comparing several instances side by side (table_block or the board), and for co-equal openable aspects without a shared question rail (headed_columns).

**single_text_block** (mapping.yaml:918; when_to_use at :924)  
relations=['single_assertion'] requires_table=None preconditions=None pack=None pipeline_status=None footnote slot=False chart slots=0

> Use for a section-opening statement: one assertion the coming section will substantiate, on the near-empty band page. Avoid for anything with structure - two sentences arguing with each other already want a different layout. Signals: the deck is moving between parts; the text is a claim, not evidence.

**stacked_column_with_insights** (mapping.yaml:23; when_to_use at :36)  
relations=['reading'] requires_table=None preconditions=None pack=None pipeline_status=None footnote slot=True chart slots=1

> Use when the argument is how a composition MOVES over time: stacked columns per period on the left, the reading of that movement on the right. The argument shape matters more than the data shape (BL2): a claim with categories and periods only belongs here if the page's point is the change across those periods. When the point is a cross-sectional comparison at one moment - who is biggest today, how levels differ - do not use it, even if the data technically stacks: that page wants a bar layout or chart_full. Signals: the title speaks of rising, falling, shifting or converging; the columns are periods, not peers. Family (BP3): column_simple_with_insights is this layout's single-series sibling - same five slots, same insights rail - arguing levels across options at one moment instead. Segment cap (CA2-B): think-cell floats a segment's label outside the column once the segment drops below label height (~0.17in, ~4 percent of the plot). A few floated labels are house-tolerated (C3 does it); a series with more than ~8 segments, or several under 4 percent of the column, gets aggregated into an Other row first - a derived claim under BN2, with the Other membership stated in its note (revision_01 section 18).

**table_block** (mapping.yaml:951; when_to_use at :962)  
relations=['parallel_same_metric'] requires_table=None preconditions=['ordered_sequence_member'] pack=None pipeline_status=None footnote slot=True chart slots=0

> Use for rating parallel items against fixed criteria in a shape-built table: one rail category, one row per item, one column per criterion. The R79 family rates value-chain tasks against deployment maturity. Avoid when cells are prose paragraphs (headed_columns) or when there is no shared column dimension (labeled_row_stack). Signals: a header row of criteria; rows that read left-to-right; a legend defining the rating scale.

**tc_agenda_object** (mapping.yaml:368; when_to_use at :371)  
relations=None requires_table=None preconditions=None pack=None pipeline_status=tc_managed footnote slot=False chart slots=0

> Use for the deck's table of contents and for every chapter divider: in this house style the same think-cell agenda page recurs, with the current chapter highlighted (20 instances across all four decks). Avoid hand-built content lists - the whole point of the object is that rows derive from chapter slides automatically. Signals: the page lists the deck's sections; the deck has more than ~10 pages; a section is opening.

### 2.2 `allowed_layouts` (config/deck_types.yaml, verbatim)

```
  95        allowed_layouts: [stacked_column_with_insights,
  96                          column_simple_with_insights,
  97                          headed_columns, table_block,
  98                          labeled_row_stack]
 130        allowed_layouts: [data_table, headed_columns,
 131                          stacked_column_with_insights,
 132                          column_simple_with_insights,
 133                          table_block, profile_row_stack]
```

Only the two A-class sections carry `allowed_layouts`; every B page's layout is a literal in its section's `pages:` list (deck_types.yaml:42, 46, 60, 142-144, 149, 158-160, 170-171) or a brief override (brief.yaml:11-12).

### 2.3 Usage of the 18 layouts across the 23 pages

| layout | pages using it | count | in allowed_layouts (context / competition) | template on disk (brand/dwdg/layouts/) |
|---|---|---|---|---|
| bio_profile | p19_bio_profile, p20_bio_profile | 2 | no / no | yes |
| chart_full | - | 0 | no / no | yes |
| column_simple_with_insights | p06_column_simple_with_insights, p10_column_simple_with_insights | 2 | yes / yes | yes |
| cover_title | p01_cover_title | 1 | no / no | yes |
| data_table | p09_data_table | 1 | no / yes | yes |
| gantt_timeline | p16_gantt_timeline | 1 | no / no | yes |
| headed_columns | p03_headed_columns, p07_headed_columns, p12_headed_columns, p13_headed_columns | 4 | yes / yes | yes |
| labeled_row_stack | - | 0 | yes / no | yes |
| left_rail_menu | p22_left_rail_menu | 1 | no / no | yes |
| logo_wall | p23_logo_wall | 1 | no / no | yes |
| main_with_sidebar | p15_main_with_sidebar | 1 | no / no | yes |
| person_grid | p18_person_grid | 1 | no / no | yes |
| process_chain | p14_process_chain | 1 | no / no | yes |
| profile_row_stack | - | 0 | no / yes | yes |
| single_text_block | - | 0 | no / no | yes |
| stacked_column_with_insights | p05_stacked_column_with_insights | 1 | yes / yes | yes |
| table_block | - | 0 | yes / yes | yes |
| tc_agenda_object | p02_divider, p04_divider, p08_divider, p11_divider, p17_divider, p21_divider | 6 | no / no | yes |

Allowed for an A section but used on zero pages: **labeled_row_stack, profile_row_stack, table_block**. Layouts in the mapping used on zero pages of this deck: **chart_full, labeled_row_stack, profile_row_stack, single_text_block, table_block**.

A-page allocation actually made (storyline.yaml): context 3 pages of budget 2-3 (`stacked_column_with_insights`, `column_simple_with_insights`, `headed_columns`); competition 2 pages of budget 2-2 (`data_table`, `column_simple_with_insights`).

### 2.4 Series claims available to the architect (claims/bcm, `type: series`, verbatim `series_kind`; allocation from storyline.yaml)

| claim | series_kind | columns x rows | file | allocated on |
|---|---|---|---|---|
| c202 | decomposition | 3 x 1 | 02_stream1.yaml | - |
| c203 | comparison | 4 x 1 | 02_stream1.yaml | p06 |
| c204 | comparison | 4 x 1 | 02_stream1.yaml | - |
| c205 | comparison | 4 x 1 | 02_stream1.yaml | - |
| c206 | comparison | 4 x 2 | 02_stream1.yaml | - |
| c207 | comparison | 3 x 5 | 02_stream1.yaml | - |
| c213 | decomposition | 3 x 9 | 02_stream1.yaml | p05 |
| c214 | decomposition | 1 x 9 | 02_stream1.yaml | - |
| c216 | comparison | 2 x 8 | 02_stream1.yaml | - |
| c217 | comparison | 1 x 8 | 02_stream1.yaml | - |
| c221 | comparison | 3 x 1 | 02_stream1.yaml | - |
| c226 | decomposition | 2 x 4 | 02_stream1.yaml | - |
| c228 | comparison | 2 x 4 | 02_stream1.yaml | - |
| c240 | comparison | 4 x 1 | 02_stream1.yaml | - |
| c241 | decomposition | 10 x 3 | 02_stream1.yaml | - |
| c242 | decomposition | 10 x 2 | 02_stream1.yaml | - |
| c232 | comparison | 2 x 1 | 02_stream1.yaml | - |
| c233 | comparison | 1 x 3 | 02_stream1.yaml | - |
| c234 | comparison | 2 x 1 | 02_stream1.yaml | - |
| c413 | comparison | 2 x 1 | 04_competition.yaml | - |
| c428 | comparison | 2 x 1 | 04_competition.yaml | p10 |
| c465 | comparison | 2 x 1 | 04_competition.yaml | - |
| c472 | comparison | 2 x 1 | 04_competition.yaml | - |

Code facts bearing on these: a `comparison` series with more than one row AND more than one column is refused as a chart at storyline time (engine/storyline.py:277-289, 377-384); a two_point series never carries a chart (prompts/architect.md:44-46; prompts/chart_picker.md:25-27). Chart-slot layouts (`stacked_column_with_insights`, `column_simple_with_insights`, 1 slot each; `chart_full`, 2 slots) need one series claim per slot (engine/storyline.py:369-376).

### 2.5 Architect's `unused` reasons that name a page, budget, chart, board or layout constraint (storyline.yaml `unused:`, verbatim; 95 of 175 entries match; the other 80 are tier or duplication reasons without such language)

- c103: material mix; no open page argues product composition. Clusters with c124-c127 into a 'what BCM actually sells' appendix.
- c105: scale detail; c101/c102/c104 carry the scale column on the profile page.
- c106: scale detail; same column already carried by c101/c102/c104.
- c111: French legal entity perimeter (20 employees), not the group; unusable next to group figures. Cluster c111-c114 would carry a disclosure appendix.
- c117: client-stated offcut share, an input to the scrap-rate derivation; belongs to the methodology appendix with c209-c212.
- c122: UNKNOWN tier, not allocatable.
- c123: UNKNOWN tier, not allocatable.
- c124: grade catalogue count; product-mix page not opened. Cluster c103, c124-c127.
- c125: grade catalogue detail; same unopened product-mix page.
- c126: grade catalogue detail; same unopened product-mix page.
- c130: Tangier site throughput; clusters with c131, c132 and c218 into a growth-geographies page the 3-page context budget refuses.
- c131: Turkey current throughput; same unopened growth-geographies page.
- c133: the 'footprint yields no downstream synergy' argument is a page of its own; on the profile page it would split the thesis in two.
- c135: customer roster cluster (c134-c138); no page argues the customer list.
- c202: aggregate of the same movement c213 charts; using both would argue one idea twice.
- c204: assumption series behind c203, split for units; a second series on p02 would fight c203 for the chart. Methodology appendix with c205-c207.
- c207: the single-driver swing is an ORDERING of levers (production first, scrap rate next, metal share held constant), not a reading of c203; it wants its own sensitivity page, which the two-section skeleton does not open.
- c208: UNKNOWN tier, not allocatable.
- c209: scrap-rate derivation input; methodology appendix cluster c117, c209-c212.
- c216: country production forecast series; a second series on p02 would compete with c203 for the chart. Cluster c216, c217, c219 is a country-production page.
- c217: percentage-change view of c216; same unopened country-production page.
- c226: EAF demand baseline; part of the demand-side pack (c226-c235, c240-c244), the largest unused cluster and the strongest candidate for its own section or appendix - nothing in the open skeleton argues demand.
- c228: pipeline scenario table; demand-side pack. Would be the chart of a demand page.
- c230: UNKNOWN tier, not allocatable.
- c231: the three-discount argument that turns announced capacity into real scrap demand; the thesis of the unopened demand page.
- c232: two_point series, so it never carries a chart (BQ3), and its page (demand history) is not open.
- c234: EAF share endpoints, two_point shape; chartless by BQ3 and no page open for it.
- c236: UNKNOWN tier, not allocatable.
- c237: UNKNOWN tier, not allocatable.
- c241: full annual output history by route; the chart of the unopened demand-history page.
- c403: P3; the recommended segmentation informs the board's columns but cannot be cited on a client page.
- c405: UNKNOWN tier; this is the acquisition-mode attribution the board needs - see gaps.
- c408: Derichebourg standalone profile (mode breadth); the obvious third competition page, refused by the 2-page budget. Cluster c408-c419, c706.
- c412: processed volume; would anchor the Derichebourg profile page, which the budget refuses.
- c413: EBITDA margin series (P1); the chart of the unopened Derichebourg profile page.
- c415: site count; reaches the deck as a board attribute through c710.
- c417: country count on basis A; the board carries footprint through c710.
- c424: Scholz sites; reaches the deck as a board attribute if the spec carries it.
- c431: UNKNOWN tier, not allocatable.
- c432: P3, blocked by the tier gate; the shareholder-adjacency argument would need its own page anyway.
- c434: TSR service mode; the strongest unused competitor page is TSR (c434, c443, c444, with the P3 read c445 riding as its thesis), refused by the 2-page budget.
- c435: TSR sites; board attribute via c710.
- c436: TSR countries; board attribute via c710.
- c442: historical ownership; no page argues TSR's cap table.
- c443: TSR's PIR offer, the direct competitive fact against BCM; wants the unopened TSR page.
- c444: Duisburg TSR40 capability, the evidence under the PCR-upgrading argument; needs the TSR page that the budget refuses.
- c446: Stena service mode; Stena profile page not opened.
- c447: Stena plants; board attribute via c710.
- c449: UNKNOWN tier, not allocatable.
- c450: UNKNOWN tier, not allocatable.
- c452: Halmstad Volvo volume; site-level detail with no page.
- c453: UNKNOWN tier, not allocatable.
- c457: UNKNOWN tier, not allocatable.
- c458: UNKNOWN tier, not allocatable.
- c459: UNKNOWN tier, not allocatable.
- c460: UNKNOWN tier, not allocatable.
- c461: UNKNOWN tier, not allocatable.
- c464: UNKNOWN tier, not allocatable.
- c465: Cronimet revenue; adjacent player carried by the board rather than a page.
- c466: Paprec revenue; adjacent player, board attribute territory.
- c468: Veolia revenue; adjacent player with no page, and the competitive read on it (c469) is P3.
- c470: Kuusakoski volume; adjacent player, board attribute territory.
- c472: UNKNOWN tier, not allocatable.
- c477: UNKNOWN tier, not allocatable.
- c478: UNKNOWN tier, not allocatable.
- c479: Moroccan rebar concentration; regional mill-capacity pack (c479-c486) belongs to a geography or demand section that is not open.
- c487: UNKNOWN tier, not allocatable.
- c488: UNKNOWN tier, not allocatable.
- c489: UNKNOWN tier, not allocatable.
- c490: UNKNOWN tier, not allocatable.
- c491: UNKNOWN tier, not allocatable.
- c492: UNKNOWN tier, not allocatable; the same partnership fact is on the board through c714.
- c493: UNKNOWN tier, not allocatable.
- c494: UNKNOWN tier, not allocatable.
- c495: UNKNOWN tier, not allocatable.
- c497: P3, blocked by the tier gate; PIR-versus-PCR asset shape has no open section.
- c705: TSR country count; reaches the deck as a board attribute through c710.
- c706: Derichebourg country count (P1); board attribute through c710, not a separate citation.
- c708: board attribute reaching the page through the confirmed spec c710; citing it again would double-count.
- c709: board attribute via c710.
- c711: board attribute via c710.
- c712: board attribute via c710.
- c713: board attribute via c710.
- c714: board attribute via c710; the trading-house risk argument around it is UNKNOWN tier (c491-c493).
- c716: UNKNOWN tier, not allocatable; the TSR overlap column on the board is therefore unsourced - see gaps.
- c718: overlap attribute carried by the board c710.
- c719: overlap attribute carried by the board c710.
- c720: overlap attribute carried by the board c710.
- c721: EMR footprint; board attribute via c710.
- c722: overlap attribute carried by the board c710.
- c723: overlap attribute carried by the board c710.
- c724: Stena roster; board attribute via c710.
- c725: Paprec roster; board attribute via c710.
- c726: overlap attribute carried by the board c710.
- c727: overlap attribute carried by the board c710.

## 3. Where layout choice is instructed: prompt text and code strings (verbatim, with line numbers)

The architect is the only model role that chooses a layout for this deck's A pages. thesis_proposer (which can emit `layout_hint`) did not run for any bcm_full page: build_deck.py passes `--thesis` (engine/build_deck.py:523-526) and write_spec.py runs the proposer only without one (engine/write_spec.py:285-286); no write_spec.log under bcm_full contains 'running thesis_proposer'. chart_picker checks the given layout after the fact and can only warn (engine/write_spec.py:431-434).

**3.1 prompts/architect.md - role and unit of work** - prompts/architect.md:1-12

```
   1  # Role: architect
   2  
   3  You receive a deck skeleton with open A-class sections, the deck's goal,
   4  and the claim index. You allocate claims into pages: for each A-class
   5  section, propose its pages - one line each - so that the section argues
   6  something and every page carries evidence.
   7  
   8  You do NOT invent sections (the skeleton is fixed by the deck type), do
   9  NOT write body copy (the filler does that later, page by page), and do
  10  NOT pick the chart (chart_picker re-derives it per page from the claims
  11  you allocate). Your unit of work is the LINE: section, layout, thesis,
  12  claims.
```

**3.2 prompts/architect.md - output schema (the only place `layout` is named as an output)** - prompts/architect.md:14-37

```
  14  ## Output
  15  
  16  Return JSON only:
  17  
  18      {
  19        "pages": [
  20          {
  21            "section": "context",
  22            "layout": "stacked_column_with_insights",
  23            "thesis": "one declarative sentence, the page's single idea",
  24            "relation": "reading",
  25            "claims": ["c213", "c215", "c218"],
  26            "why_here": "one clause on why this page sits at this position"
  27          }
  28        ],
  29        "unused": [
  30          {"id": "c241", "why": "superseded on this deck by c242's shape"}
  31        ],
  32        "gaps": [
  33          {"section": "context",
  34           "worth_saying": "a thesis this section wants that no claim can back",
  35           "missing": "what data shape would back it"}
  36        ]
  37      }
```

**3.3 prompts/architect.md - rule 1: allowed layouts, budget, chart-family series requirement, two_point** - prompts/architect.md:39-46

```
  39  ## Rules
  40  
  41  1. **Stay inside the section's allowed layouts and page budget** (min
  42     and max are given per section). A chart-family layout needs at least
  43     one series claim among the page's claims, or chart_picker will
  44     dead-end downstream. **A two_point series (the index marks shapes)
  45     never carries a chart** (BQ3): a page whose only series is two_point
  46     takes a chartless layout, or a different thesis, or does not exist.
```

**3.4 prompts/architect.md - rule 3: relation judgement, layout presumption, parallel cost, adjudicated examples** - prompts/architect.md:60-103

```
  60  3. **Judge the RELATION among each page's claims** (CJ6) and say it in
  61     `relation`, one of: parallel (co-equal independent aspects) /
  62     contrast_pair (two readings of one thing) / chain (derivation or
  63     progression: inputs then a product) / two_plus_one (a contrast pair
  64     plus a turning conclusion) / single_subject_profile / reading (one
  65     chart as the subject, prose readings around it) / main_aside /
  66     single_assertion / board (entity rows judged against shared typed
  67     columns - the table is the argument; requires a `table:` binding to
  68     a confirmed table spec, and only layouts marked requires_table can
  69     carry it). Each layout presumes a relation and code refuses a
  70     mismatch: two counts of the same shipment year plus a "the difference
  71     matters" column is two_plus_one, NOT parallel, and does not belong on
  72     a co-equal-columns layout. No default - a page without a judged
  73     relation is refused.
  74  
  75     **parallel costs extra** (A1, owner 2026-08-31): parallel is the
  76     loosest relation and the observed failure mode is defaulting to it
  77     (adjudicated BCM round: both wrong calls were something else judged
  78     parallel). A parallel judgement MUST carry a `parallel_rationale`
  79     object with two written exclusions, and is refused without them:
  80  
  81         "relation": "parallel",
  82         "parallel_rationale": {
  83           "not_ordered": "why the members are peers, not a ranking",
  84           "not_profile": "why they are not aspects of one single subject"
  85         }
  86  
  87     Ordered counter-example (adjudicated, BCM p08): "production volume
  88     swings the result MOST / scrap rate is the NEXT lever / metal share
  89     holds as a constant" is an ORDERING - biggest, second, held constant
  90     - not co-equal columns. Rank-word rule (A2): superlatives and rank
  91     words (most / next / least / first / smallest) are an ordering signal
  92     ONLY when they sit in the ORGANISING LOGIC of the page's structural
  93     units - what the columns, rows or cells each ARE. Inside an insight
  94     text that reads a chart they are not: the chart already draws the
  95     ranking, and reading it back is what a reading page does. Adjudicated
  96     pair: BCM p08 column heads ("...swings MOST" / "...NEXT lever") =
  97     ordered; BCM p10 insight line "projects under construction lift it
  98     most" on a reading page = still reading.
  99  
 100     Profile counter-example (adjudicated, BCM p04): "volume, revenue and
 101     country reach / customers behind the volume / merchant flow, no
 102     processing assets" are three ASPECTS OF ONE BUSINESS - a
 103     single_subject_profile, not parallel members.
```

**3.5 prompts/architect.md - rules 5-7: order, route-never-drop, gaps (govern what pages exist)** - prompts/architect.md:130-140

```
 130  5. **Order argues.** Within a section, order pages so the section reads
 131     as an argument (situation before implication, market before player).
 132     Say why in `why_here`.
 133  6. **Route, never drop** (decision 3.11). Every claim you do not
 134     allocate goes to `unused` with a reason. If several unused claims
 135     cluster into a page worth having, say so in the reason - the human
 136     decides at frame lock whether an appendix carries it.
 137  7. **Gaps are output, not failure.** A section that wants a page no
 138     claim can back gets a `gaps` entry (it lands in data_gaps.md, the
 139     next research round's shopping list). Never stretch a claim to cover
 140     a thesis it does not state.
```

The architect prompt contains no other layout-selection text: lines 47-59 (thesis style), 105-129 (thesis vs claims, reading definition, tiers, reuse) and 141-143 (genre stance) do not mention layouts. The `when_to_use` texts reach the architect not through the prompt file but through the payload built in code (3.10 below).

**3.6 prompts/chart_picker.md - layout fit check (post-hoc, warn-only)** - prompts/chart_picker.md:1-5

```
   1  # Role: chart picker
   2  
   3  You receive a thesis, the layout it will be set on, and the series claims
   4  available with their data-shape classes. Pick the ONE claim the chart
   5  should render, and check the layout fits the thesis.
```

**3.7 prompts/chart_picker.md - output fields layout_ok / layout_reason** - prompts/chart_picker.md:9-17

```
   9  Return JSON only:
  10  
  11      {
  12        "thesis_shape": "change_over_time | levels_at_moment | composition_snapshot | single_statement",
  13        "chart_claim": "cNNN",
  14        "reason": "one sentence: what the chart will show and why that carries the thesis",
  15        "layout_ok": true,
  16        "layout_reason": "one sentence against the layout's when_to_use"
  17      }
```

**3.8 prompts/chart_picker.md - rule for layout_ok** - prompts/chart_picker.md:30-32

```
  30  - `layout_ok` judges the given layout against its when_to_use text and the
  31    thesis shape. false is a legitimate answer; say what would fit better in
  32    layout_reason.
```

**3.9 prompts/thesis_proposer.md - layout_hint (role not run on this deck)** - prompts/thesis_proposer.md:44-46

```
  44  `layout_hint` must name a layout from `layouts_available` in the payload,
  45  chosen by argument shape against its when_to_use text - or null. Never
  46  invent a layout name.
```

**3.9b prompts/deck_critic.md - receives layout per line, judges none of it** - prompts/deck_critic.md:3-11

```
   3  You receive a locked-candidate storyline: the full page table of a deck,
   4  one line per page (section, class, layout, thesis, claims), plus the
   5  deck's goal. You are the last reader before a human locks the frame.
   6  Everything you emit is a WARNING for that human - you block nothing and
   7  you rewrite nothing.
   8  
   9  Deterministic checks have already run (duplicate theses, section
  10  budgets, layout legality, claim-set legality). Your job is the part no
  11  pattern can see:
```

**3.10 engine/storyline.py - what the architect is sent: allowed layouts with their when_to_use** - engine/storyline.py:420-437

```
 420      profile = load_profile("architect", profiles)
 421      api_key = load_api_key()
 422      system = profile.prompt_path.read_text(encoding="utf-8")
 423      sections_desc = []
 424      for s in open_sections:
 425          lay = {name: (mapping_doc["layouts"][name].get("when_to_use") or "").strip()
 426                 for name in s.get("allowed_layouts") or []}
 427          sections_desc.append({"key": s["key"], "min_pages": s.get("min_pages", 1),
 428                                "max_pages": s.get("max_pages", 99),
 429                                "allowed_layouts": lay})
 430      payload = {
 431          "deck_type": deck_type_name,
 432          "client": brief.get("client"),
 433          "goal": brief.get("goal"),
 434          "open_sections": sections_desc,
 435          "claim_index": claim_index(registry),
 436      }
 437      messages = [{"role": "user", "content": json.dumps(payload, ensure_ascii=False)}]
```

**3.11 engine/storyline.py - chart slot counts and footnote capability (A-page eligibility)** - engine/storyline.py:178-190

```
 178  def chart_slot_counts(mapping_doc):
 179      return {name: sum(1 for e in (m.get("elements") or {}).values()
 180                        if e.get("kind") == "chart")
 181              for name, m in mapping_doc["layouts"].items()}
 182  
 183  
 184  def footnote_capable(mapping_doc):
 185      """Layouts whose mapping binds a sources line. Ruled 2026-08-31: an
 186      A-class page's evidence reaches the reader through the footnote, so a
 187      layout with no footnote slot must not carry an A page - judged here,
 188      at storyline time, not at build time."""
 189      return {name for name, m in mapping_doc["layouts"].items()
 190              if "footnote" in (m.get("elements") or {})}
```

**3.12 engine/storyline.py - allocation legality: allowed_layouts, footnote slot** - engine/storyline.py:205-224

```
 205      charts = chart_slot_counts(mapping_doc)
 206      with_footnote = footnote_capable(mapping_doc)
 207  
 208      counts = {}
 209      seen_theses = {}
 210      for i, p in enumerate(pages):
 211          where = "pages[%d]" % i
 212          sec = by_key.get(p.get("section"))
 213          if sec is None:
 214              problems.append("%s: section %r is not an open A section"
 215                              % (where, p.get("section")))
 216              continue
 217          counts[sec["key"]] = counts.get(sec["key"], 0) + 1
 218          if p.get("layout") not in (sec.get("allowed_layouts") or []):
 219              problems.append("%s: layout %r not allowed in section %r"
 220                              % (where, p.get("layout"), sec["key"]))
 221          if p.get("layout") and p["layout"] not in with_footnote:
 222              problems.append("%s: layout %r has no footnote slot and cannot "
 223                              "carry an A page (ruled 2026-08-31: evidence "
 224                              "needs a sources line)" % (where, p.get("layout")))
```

**3.13 engine/storyline.py - series chartability judged per page** - engine/storyline.py:245-289

```
 245          cids = p.get("claims") or []
 246          n_series = 0
 247          n_chartable = 0
 248          unchartable = []
 249          for cid in cids:
 250              c = registry.claims.get(cid)
 251              if c is None:
 252                  problems.append("%s: claim %r does not exist" % (where, cid))
 253                  continue
 254              if getattr(c, "do_not_cite", False):
 255                  problems.append("%s: %s is do_not_cite" % (where, cid))
 256              if c.tier.value not in ALLOCATABLE_TIERS:
 257                  problems.append("%s: %s is tier %s - not allocatable to "
 258                                  "client material" % (where, cid, c.tier.value))
 259              # Verification-depth gate at the allocation point (owner ruling
 260              # 2026-09-07, twin of the page-level gate): a research-text
 261              # source cannot back a client page - verify the URL in a
 262              # browser and upgrade the registry entry, then allocate.
 263              _src = registry.sources.get(c.source) if c.source else None
 264              if _src is not None                     and getattr(_src, "verification", None) == "research-text":
 265                  problems.append(
 266                      "%s: %s cites source %r with verification: research-text "
 267                      "(URL never independently verified) - not allocatable to "
 268                      "client material until the source is verified and "
 269                      "upgraded" % (where, cid, c.source))
 270              hits_nwp = set(cids) & set(getattr(c, "never_with_page", []) or [])
 271              if hits_nwp:
 272                  problems.append(
 273                      "%s: %s and %s share this page but %s declares "
 274                      "never_with_page (mixed measurement bases; owner ruling "
 275                      "2026-09-01) - allocate them to different pages"
 276                      % (where, cid, ", ".join(sorted(hits_nwp)), cid))
 277              if getattr(c, "type", "") == "series":
 278                  n_series += 1
 279                  # mirror of render.series_to_table's hard refusal (the p08
 280                  # live case, 2026-08-31): a multi-column comparison has no
 281                  # clustered form in the library and stacking would add the
 282                  # columns, so it satisfies the slot COUNT and then dies at
 283                  # render. Judged here so the architect can re-allocate.
 284                  if getattr(c, "series_kind", None) == "comparison" \
 285                          and len(getattr(c, "rows", {}) or {}) > 1 \
 286                          and len(getattr(c, "columns", []) or []) > 1:
 287                      unchartable.append(cid)
 288                  else:
 289                      n_chartable += 1
```

**3.14 engine/storyline.py - relation vs layout presumption, sequence decoration, table binding, chart slots** - engine/storyline.py:290-387

```
 290          lay_m = mapping_doc["layouts"].get(p.get("layout") or "", {})
 291          # CJ6: the architect judges the relation among the page's claims;
 292          # code matches it against the layout's presumption. No default -
 293          # the series_kind placement (a missing judgement blocks, it never
 294          # silently passes).
 295          rel = p.get("relation")
 296          lay_rels = lay_m.get("relations") or []
 297          if rel not in RELATION_VOCAB:
 298              problems.append(
 299                  "%s: relation missing or unknown (%r) - judge the relation "
 300                  "among this page's claims (one of: %s), no default"
 301                  % (where, rel, ", ".join(sorted(RELATION_VOCAB))))
 302          elif rel == "parallel" and fresh:
 303              # A1 (owner 2026-08-31): parallel is the loosest option and the
 304              # judge's observed failure mode is defaulting to it (BCM round:
 305              # both errors were something-else judged parallel). Before
 306              # calling parallel the judge must explicitly rule out the two
 307              # relations it was wrongly chosen over, in writing. A parallel
 308              # without both exclusions is treated as a missing judgement.
 309              pr = p.get("parallel_rationale") or {}
 310              if not (isinstance(pr, dict)
 311                      and str(pr.get("not_ordered") or "").strip()
 312                      and str(pr.get("not_profile") or "").strip()):
 313                  problems.append(
 314                      "%s: relation 'parallel' without exclusions - parallel "
 315                      "is the loosest call, so it must carry "
 316                      "parallel_rationale: {not_ordered: why the members are "
 317                      "not ranked, not_profile: why they are not aspects of "
 318                      "one subject}. Without both it is a missing judgement."
 319                      % where)
 320          if rel in RELATION_VOCAB and lay_rels and rel not in lay_rels:
 321              problems.append(
 322                  "%s: judged relation %r but layout %r presumes %s - decide "
 323                  "whether the relation call or the layout choice is wrong"
 324                  % (where, rel, p.get("layout"), lay_rels))
 325          if "ordered_sequence_member" in (lay_m.get("preconditions") or []) \
 326                  and rel != "ordered_member":
 327              # A5 (owner 2026-08-31): an in-page ordering (relation
 328              # ordered_member, rank labels on the rows) satisfies the
 329              # ordered-set precondition without a cross-page sequence -
 330              # the ordered set lives on the page itself.
 331              seq = str(p.get("sequence") or "")
 332              import re as _re
 333              m2 = _re.fullmatch(r"(\d+)/(\d+)", seq)
 334              if not m2 or int(m2.group(1)) > int(m2.group(2)):
 335                  problems.append(
 336                      "%s: layout %r carries sequence decoration (numbered "
 337                      "member of an ordered set) - the line needs "
 338                      "sequence: i/N stating which member of what ordered "
 339                      "sequence this page is, or a different layout. Page "
 340                      "counts do not decide this (P1(b) ruling)."
 341                      % (where, p.get("layout")))
 342          # M4 (owner 2026-09-02): table-spec binding, the relation-field
 343          # treatment applied to tables - a page that uses a table names its
 344          # spec; a layout that requires one blocks without it; declared
 345          # columns must exist in the spec, differences reported by name.
 346          tref = p.get("table")
 347          if (lay_m.get("requires_table")) and not tref:
 348              problems.append(
 349                  "%s: layout %r requires a table-spec binding (table: "
 350                  "<spec name>) and the line carries none - the same "
 351                  "no-default rule as relation" % (where, p.get("layout")))
 352          if tref is not None:
 353              spec = (table_specs or {}).get(tref)
 354              if spec is None:
 355                  problems.append(
 356                      "%s: table %r is not a confirmed spec (known: %s)"
 357                      % (where, tref, sorted(table_specs or {})))
 358              else:
 359                  want = [c["key"] for c in spec["columns"]]
 360                  cols = p.get("table_columns")
 361                  if cols:
 362                      extra = sorted(set(cols) - set(want))
 363                      if extra:
 364                          problems.append(
 365                              "%s: table_columns %s not in spec %r (spec has "
 366                              "%s) - change the page or change the spec, "
 367                              "never silently diverge"
 368                              % (where, extra, tref, want))
 369          need = charts.get(p.get("layout"), 0)
 370          if n_series < need:
 371              # every chart slot needs its own series: an unfed slot keeps
 372              # the template's placeholder data SILENTLY (s22 family), so
 373              # this is caught at storyline time, not discovered on a page
 374              problems.append("%s: layout %r carries %d chart slot(s) but "
 375                              "only %d series claim(s) are allocated"
 376                              % (where, p.get("layout"), need, n_series))
 377          elif n_chartable < need:
 378              problems.append(
 379                  "%s: layout %r needs %d chartable series but the allocated "
 380                  "series (%s) are multi-column comparisons that render "
 381                  "refuses to chart (no clustered form in the library; "
 382                  "stacking would add the columns) - pick a chartable series "
 383                  "or a chartless layout for this thesis"
 384                  % (where, p.get("layout"), need, ", ".join(unchartable)))
 385          if not cids:
 386              problems.append("%s: an A page with no claims is a gap entry, "
 387                              "not a page" % where)
```

**3.15 engine/storyline.py - retry loop on problems (the architect corrects its own allocation)** - engine/storyline.py:438-460

```
 438      result, problems = None, ["no attempt"]
 439      for attempt in range(1, profile.max_retries + 1):
 440          text = _post(profile, system, messages, api_key, timeout=600)
 441          try:
 442              result = parse_json_response(text)
 443              from engine.table_spec import load_table_specs as _lts
 444              problems = check_allocation(result, open_sections, registry,
 445                                          mapping_doc,
 446                                          table_specs=_lts(claims_dir) if claims_dir
 447                          else {})
 448          except LLMError as exc:
 449              result, problems = None, [str(exc)]
 450          if not problems:
 451              return result
 452          print("   architect attempt %d: %d problem(s)" % (attempt, len(problems)))
 453          for pr in problems:
 454              print("     - %s" % pr)
 455          messages.append({"role": "assistant", "content": text})
 456          messages.append({"role": "user", "content":
 457                           "Problems:\n- " + "\n- ".join(problems)
 458                           + "\nReturn the corrected JSON only."})
 459      raise SystemExit("architect failed after %d attempts:\n- %s"
 460                       % (profile.max_retries, "\n- ".join(problems)))
```

**3.16 engine/storyline.py - cross-page layout warnings (diversity, A/B sharing, section dominance)** - engine/storyline.py:496-566

```
 496  def cross_page_warnings(pages, mapping_doc=None):
 497      warnings = []
 498      for p in pages:
 499          lay = (mapping_doc or {}).get("layouts", {}).get(p.get("layout") or "", {})
 500          if lay.get("select_warning"):
 501              warnings.append("page %s (%s): %s"
 502                              % (p.get("no"), p.get("layout"),
 503                                 " ".join(str(lay["select_warning"]).split())))
 504      seen_series = {}
 505      for p in pages:
 506          for cid in p.get("claims") or []:
 507              seen_series.setdefault(cid, []).append(p["no"])
 508      for cid, nos in seen_series.items():
 509          if len(nos) > 1:
 510              warnings.append("claim %s appears on pages %s - legitimate for "
 511                              "citations, a smell for charts" % (cid, nos))
 512      # deck-level layout diversity (owner, 2026-08-31): adjacent same-layout
 513      # pages warn with the run length; a layout holding more than half of a
 514      # section's content pages warns too. Warn, never block - deliberate
 515      # parallel structures exist, but the frame-locker must SEE them.
 516      def _pack(lay):
 517          return bool((mapping_doc or {}).get("layouts", {})
 518                      .get(lay or "", {}).get("pack"))
 519      run_layout, run_start = None, 0
 520      for i, p in enumerate(pages):
 521          lay = p.get("layout")
 522          if lay == run_layout and lay != "tc_agenda_object":
 523              if i == run_start + 1:
 524                  pass  # report once per run, at its end
 525          else:
 526              if run_layout and run_layout != "tc_agenda_object" \
 527                      and not _pack(run_layout) and i - run_start >= 2:
 528                  warnings.append("pages %d-%d run the same layout %r "
 529                                  "(length %d)" % (pages[run_start]["no"],
 530                                  pages[i - 1]["no"], run_layout, i - run_start))
 531              run_layout, run_start = lay, i
 532      if run_layout and run_layout != "tc_agenda_object" \
 533              and not _pack(run_layout) and len(pages) - run_start >= 2:
 534          warnings.append("pages %d-%d run the same layout %r (length %d)"
 535                          % (pages[run_start]["no"], pages[-1]["no"],
 536                             run_layout, len(pages) - run_start))
 537      # Owner ruling 2026-08-31 (BCM checks round): a layout serving BOTH
 538      # A pages (findings) and B pages (method/plan) blurs the one visual
 539      # cue a reader has for telling the two apart. Warn, never block -
 540      # the library is small and sharing may be the right call, but the
 541      # frame-locker must see it.
 542      by_class = {}
 543      for p in pages:
 544          lay, cls = p.get("layout"), p.get("class")
 545          if lay and lay != "tc_agenda_object" and cls in ("A", "B"):
 546              by_class.setdefault(lay, set()).add(cls)
 547      for lay in sorted(by_class):
 548          if by_class[lay] == {"A", "B"}:
 549              warnings.append(
 550                  "layout %r carries both A and B pages - page-class boundary unclear: the "
 551                  "reader cannot tell a finding from a plan by the page's "
 552                  "look" % lay)
 553      from collections import Counter as _C
 554      by_sec = {}
 555      for p in pages:
 556          if p.get("layout") and p.get("layout") != "tc_agenda_object":
 557              by_sec.setdefault(p.get("section"), []).append(p["layout"])
 558      for sec, lays in by_sec.items():
 559          if len(lays) >= 2:
 560              lay, n = _C(lays).most_common(1)[0]
 561              if _pack(lay):
 562                  continue
 563              if n * 2 > len(lays):
 564                  warnings.append("section %r: %d of %d content pages use "
 565                                  "%r" % (sec, n, len(lays), lay))
 566      return warnings
```

**3.17 engine/storyline.py - when_to_use counting preconditions with a consumer** - engine/storyline.py:589-601

```
 589  def deck_shape_findings(pages, mapping_doc):
 590      """A-table batch 1 (owner 2026-08-31): counting preconditions that sat
 591      in when_to_use prose with no consumer. Returns (problems, warnings)."""
 592      problems, warnings = [], []
 593      gantts = [p["no"] for p in pages if p.get("layout") == "gantt_timeline"]
 594      if len(gantts) > 1:
 595          problems.append("gantt_timeline appears on pages %s - its "
 596                          "when_to_use says exactly ONE per proposal" % gantts)
 597      agendas = [p for p in pages if p.get("layout") == "tc_agenda_object"]
 598      if agendas and len(pages) < 10:
 599          warnings.append("tc_agenda_object used in a %d-page deck - its "
 600                          "when_to_use wants ~10+ pages" % len(pages))
 601      return problems, warnings
```

**3.18 engine/write_spec.py - thesis_proposer payload carries layouts_available (first 200 chars of each when_to_use)** - engine/write_spec.py:285-299

```
 285      if not args.thesis:
 286          print("no --thesis given; running thesis_proposer ...")
 287          try:
 288              proposed = call(
 289                  "thesis_proposer",
 290                  {"claims": claims, "genre": args.genre,
 291                   "series_shapes": shape_table,
 292                   "shape_rules": SHAPES_FOR_THESIS,
 293                   # Real library names, so layout_hint cannot be an invention
 294                   "layouts_available": {
 295                       name: (lm.get("when_to_use", "") or "").strip()[:200]
 296                       for name, lm in yaml.safe_load(
 297                           Path(args.mapping).read_text(encoding="utf-8")
 298                       )["layouts"].items()
 299                   }},
```

**3.19 engine/write_spec.py - chart_picker layout_ok handling** - engine/write_spec.py:430-434

```
 430          print("  chart: %s -- %s" % (picked, pick.data.get("reason", "")))
 431          if not pick.data.get("layout_ok", True):
 432              reason = pick.data.get("layout_reason", "")
 433              print("WARNING  layout %s may not fit this thesis: %s" % (args.layout, reason))
 434              log_layout_warning(args.layout, args.thesis, reason)
```

**3.20 config/profiles.yaml - architect profile** - config/profiles.yaml:96-104

```
  96    architect:
  97      model: opus
  98      prompt: prompts/architect.md
  99      temperature: 0.3
 100      # 5 retries (2026-09-06): the two-open-section allocation converged
 101      # 1->5->1 problems and then 9->2 across two runs but the cap of 3
 102      # cut it one round short both times; the retry loop is the designed
 103      # correction mechanism, so the budget follows the problem size.
 104      max_retries: 5
```

**3.21 brand/dwdg/mapping.yaml - header: relation vocabulary and chart_full retirement** - brand/dwdg/mapping.yaml:13-19

```
  13  # CJ6 relation vocabulary (machine tokens): parallel (co-equal independent
  14  # aspects) / contrast_pair / chain (derivation or progression) /
  15  # two_plus_one (a contrast pair plus a turning conclusion) /
  16  # ordered_member / single_subject_profile / reading (one chart as the
  17  # subject, readings as satellites) / main_aside / single_assertion.
  18  # chart_full declares none: its two-chart relation is UNKNOWN and the
  19  # layout is retired (s31).
```

## 4. Observations (facts seen in sections 1-3; no remedies)

1. Of the 23 pages, 5 are A pages and only those 5 had a layout chosen by a model. The other 18 pages take their layout from a literal in config/deck_types.yaml (11 pages: p01, p03, p12, p13, p15, p16, p18, p19, p20, p22, p23), from the divider rule in engine/storyline.py:94-109 (6 pages), or from a brief.yaml override (1 page, p14). (Section 1, 1.2)
2. For the 5 A pages no layout rationale exists in any file. The architect schema has a `why_here` field (position) and no field for the layout choice (prompts/architect.md:19-27); the raw architect JSON is not kept for this deck; chart_picker's layout verdict text is written only when negative (engine/write_spec.py:431-434) and no negative was written. (1.1)
3. The architect chose from 5 allowed layouts in context and 6 in competition (deck_types.yaml:95-98, 130-133). It used 3 distinct layouts in context (one each) and 2 in competition. Allowed but unused: `table_block` and `labeled_row_stack` in context; `table_block` and `profile_row_stack` in competition. Of the 18 mapping layouts, 5 appear on no page of this deck. (2.3)
4. Of the three allowed-but-unused layouts, two carry a `preconditions: [ordered_sequence_member]` entry in the mapping (`table_block`, `labeled_row_stack`), which engine/storyline.py:325-341 turns into a block unless the line carries `sequence: i/N` or relation `ordered_member`; no bcm_full page carries either. `profile_row_stack` (allowed in competition) presumes `single_subject_profile`; the two competition pages were judged `board` and `reading`. (2.1, 2.3, 3.14)
5. Budgets were filled to the ceiling: context 3 of max 3, competition 2 of max 2 (deck_types.yaml:93-94, 104-105; storyline.yaml). Counting the 175 `unused` reasons by the language they use (regular-expression match over the `why` strings, one entry may match several groups): 30 name a page or section that is not open or that a budget refused (c103, c124, c125, c126, c130, c131, c134, c135, c207, c212, c217, c227, c231, c232, c234, c240, c241, c408, c412, c413, c434, c442, c443, c444, c446, c452, c468, c479, c497, c706); 8 name a chart-slot conflict or the two_point rule (c202, c204, c216, c228, c232, c234, c241, c413); 27 say the fact reaches the deck as a board attribute through c710; 54 cite tier (UNKNOWN or P3). (2.5)
6. Of the 23 series claims, 3 are allocated (c213 decomposition on p05, c203 comparison on p06, c428 comparison on p10). 17 are `comparison`, 6 `decomposition`. Exactly 4 comparison series have more than one row and more than one column and are therefore refused as charts by engine/storyline.py:284-287: c206 (4x2), c207 (3x5), c216 (2x8), c228 (2x4). Six series have exactly 2 columns x 1 row: c232, c234, c413, c428, c465, c472. Of these, c232 and c234 are recorded in `unused` as "two_point ... never carries a chart (BQ3)", while c428 with the same 2x1 shape is the chart of p10, where chart_picker recorded its shape as `category_levels` (pages/p10_column_simple_with_insights/write_spec.log:8). (2.4, 2.5, 3.13)
7. The `when_to_use` texts of the two chart layouts and of `headed_columns` describe the argument shape (movement over time / level difference / co-equal aspects); the architect payload delivers these texts in full (engine/storyline.py:425-426), while the thesis_proposer payload truncates them to 200 characters (engine/write_spec.py:295) - a role that did not run here. (2.1, 3.10, 3.18)
8. `headed_columns` is the only layout on this deck carrying both A and B pages (p07 A; p03, p12, p13 B), which storyline.yaml records as a warning generated by engine/storyline.py:537-552. The same layout is the deck-type default for the per-workstream pages and the understanding page (deck_types.yaml:60, 142). (1.3, 2.3)
9. The previous lock (build/decks/bcm_full/archive_lock6707/storyline.yaml, 30 pages, lock hash 6707010ae0ac at 2026-09-06) allocated 14 A pages using 4 distinct layouts: headed_columns x7, column_simple_with_insights x5, stacked_column_with_insights x1, data_table x1. The current lock (5 A pages) uses the same 4 distinct layouts: column_simple_with_insights x2, headed_columns x1, stacked_column_with_insights x1, data_table x1. The relock is recorded in docs/ROADMAP_v2_revision_01.md:4621-4627 as a budget re-derivation, not as a layout decision.
10. The drafter notes on the B spec pages (p03, p12, p13, p14, p15 `notes:`) speak of word caps and columns gained or lost, i.e. capacity of the given layout; none records a layout alternative considered, except p13's 'can be added as a fourth group if the layout gains a column' and p03's 'natural place for a process-chain graphic on the Stream 3 page'. (1.1)
