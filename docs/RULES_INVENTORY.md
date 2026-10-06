# Standing-rules inventory (owner order 2026-09-04)

Purpose: one-time back-scan of ALL written constraints, because s34 only
ever policed the current change - nothing had swept the stock. Every gap
here goes to the owner, who rules per line: build / mark NOT IMPLEMENTED /
confirm not-machine-decidable. Nothing in this file creates a rule.

Sections:
  I   document-side inventory (every written constraint, gate status)
  II  numeric-side inventory (measured features; phenomena are NOT rules)
  III gap list ranked by cost-of-violation x build difficulty

## I. Document-side inventory

Corpora and per-corpus denominators (four extraction passes 2026-09-04;
cross-corpus duplication exists - revision_01 restates house rules, the
design-doc audit restates revision rulings - so the per-corpus counts do
NOT sum to distinct rules; the deduplicated actionable register is I.E):

| corpus | extracted | machine yes | partial | no | notes |
|---|---|---|---|---|---|
| dwdg_house_style.md + _gap.md (+data.json) | 76 | 42 | 21 | 13 | data.json is measured data, zero normative content |
| design docs x10 (table_type, table_layout, audit, RESEARCH_FORMAT, CI3, CH4, checklist, PREMISES, roadmap v2, unsupported-ledger) | 155 | 106 | 34 | 15 | prior audit statuses carried verbatim |
| ROADMAP_v2_revision_01.md (standing rules in force) | 130 | 78 | 33 | 19 | 86 state a named enforcement mechanism |
| config/style_rules.md | 10 | 10 | - | - | ALL implemented (prompt+gate dual-feed by design) |
| raw total | 371 | 236 | 88 | 47 | duplication across corpora, see I.E for the deduplicated gaps |

Reconciliation baseline: 123 distinct implemented checks (Appendix A).
Full per-constraint extraction lists: held in the inventory work record
(four subagent reports, this round); the actionable product is I.E.

### I.E Consolidated gap register (deduplicated; every entry verified against the implemented-check roster)

Category A - machine-decidable, NO gate today, buildable as-is:

| # | constraint (source) | verified state today |
|---|---|---|
| A1 | title size 22 fixed except title-only slides (house p4; A3) | qa_typography exempts the title band entirely - no size check anywhere. BLOCKED ON A RULING: standard says 22, measured decks show 20 (Robotisation 20x49, SMR 20x47) |
| A2 | typeface conformance: body Arial, titles = theme major font (house p4; A3; gap 1.9) | no typeface check anywhere in the roster |
| A3 | text/fill color conformance to the theme palette (house swatches; A5; Part II drift-rejected) | palette.yaml authority exists; NO check reads built-page run colors |
| A4 | thousands separated by spaces - rendered-text scan for 5+ unbroken digits (house p5; gap proposal) | formatter is single-sourced but nothing scans rendered output |
| A5 | American English - wordlist rule (-ise/-our/programme/whilst...) (house p3; gap 1.4 proposal) | config/style_rules.md has NO such rule (verified) |
| A6 | en-US language attribute on generated runs (gap 2.1 proposal) | postprocess.TEXT_LANG = "en-GB" TODAY, build_page default en-GB - contradicts the written American-English standard (verified live) |
| A7 | banned decorative subtitle strip - refuse full-width text shape in the strip band (house p3 + A7 ruling; gap geometry given: x0.62 y1.24 w12.16 h0.23) | no geometry check exists |
| A8 | labelled bar charts horizontal - warn on a spec/mapping declaring vertical+labels (house p5; A6; revision s15 reaffirms) | no check; practice splits ~half, standard kept by ruling |
| A9 | bullet depth <= 2 preferably (house p4) | no check; warn-level candidate |
| A10 | direct build_page runs bypass ALL storyline-layer gates (audit process note; revision #124 requires bypass ANNOTATION) | known hole, recorded, unfixed; annotation is convention only |
| A11 | native chart head format: title 12 bold centered, unit 12 italic 6C6C6C below (house p4/p5) | no check; applicability limited - most charts are tc-managed (out of typography jurisdiction by owner ruling) |
| A12 | body bounds: house says default 12, bounds 10-16; pipeline band is 11-14 (owner standard) | NOT a missing gate - a STANDARDS CONFLICT for the owner to reconcile (house-wins meta-rule vs owner's later 11-14 ruling) |

Category B - machine-decidable but blocked on a prerequisite:

| # | constraint | prerequisite |
|---|---|---|
| B1 | same number of decimals per page, precision-appropriate (house p5) | needs a precision/decimals field on claims |
| B2 | half-page chart body 10/title 12, full-page 12/14 (A2) | needs per-layout chart-fraction declaration; tc-internal labels out of jurisdiction anyway |
| B3 | two same-unit charts at the same scale (house p5) | no multi-chart layout exists yet; tc computes own scales (template-pin needed) |
| B4 | total/average series highlighted in a different color (house p5) | needs is_total flag + .ppttc per-series fill support (unverified) |

Category C - already explicitly DEFERRED / NOT IMPLEMENTED by prior ruling (listed for completeness; no action without a new ruling): composite column keys (C1 TODO); N34 absence-of-evidence cell marking; per-cell tier gate on categorical cells (RULED 2026-09-06: harvested cells stay out of the tier system - evidence+review is their mechanism; TableClaim tier is derived read-only from reference targets); per-page col_weights override (first need); diverging discrete heatmap (no live example); N31 pipeline-vs-direct comparison run; P2-no-source fatal flip (3 forvia claims pending); forvia section-8 source back-linking pass; Phase 7 eval calibration.

Category D - stale documentation found by the sweep (fixes, not gates): (1) audit_design_doc_constraints tally says 50 rows/4 open gaps but its tables hold 63 rows and all 4 gaps carry CLOSED/RESERVED statuses; (2) design_table_layout s6 still marks the s40 scope note NOT IMPLEMENTED though it closed 2026-09-03; (3) PREMISES says table_block is a 5x5 grid, design_table_type says 5x4 - one is wrong; (4) CI3 s2.1 wording superseded by the 2026-09-01 degrade-not-reject ruling.

Category E - numeric PHENOMENA (section II) awaiting the owner's promote-or-not ruling: title 20 vs 22 drift; bullets-no-trailing-period (92-98%, n=667); sentence case (>=88%, n~500); title band top 0.375in (49/54); line spacing never overridden per-slide (0/1,137).

## II. Numeric-side inventory

Corpus: 4 DWDG decks measured 2026-08-26 (docs/dwdg_house_style_data.json:
Critical Materials 18 slides, Robotisation VF 211, SMR study 6, house
presentation Oct 2023 25) + measured today 2026-09-04: BCM_-_DWDG_Proposal_v3
(project reference deck, 189 paragraphs), Robotisation exec sum (948
paragraphs), official template potx (5 slides, raw XML). Full outputs:
scratchpad numeric_sweep_20260904.txt.

| feature | observation | sample | status |
|---|---|---|---|
| body font size | 12pt dominates everywhere (potx 1284 chars vs 384 at 14pt; all four decks 12-heavy); 14/16 on statement-ish pages | 7 files | ALREADY RULE (house: default 12, bounds 10-16; standalone pipeline since 2026-09-14: 12 by default, 11 when 12 does not fit, 13/14 only when the body whitespace exceeds 40 percent, one shared whitespace definition in engine/page_intent.py; a consultant may set any size on a page or a part of it through edit_page content_size + scope, the page is then marked hand-sized and the one-size census no longer binds it; the footer stays 8 pt) |
| title font size | house standard says 22; measured decks show title runs at 20pt (Robotisation 20.0 x49, SMR 20.0 x47); potx titles inherit (no sz) | 3 decks | DRIFT PHENOMENON - standard 22 vs practice 20; NOT reconciled, owner to rule |
| source/footnote size | 8pt (Robotisation source 8.0 x1628 chars) | 1 deck strong + house standard | ALREADY RULE (footer_pt 8 explicit) |
| line spacing | ZERO explicit lnSpc overrides in BCM ref deck (0/189 paras) and exec sum (0/948); potx has 2 (100%) | 1,139 paras | PHENOMENON: spacing is always inherited from the master, never overridden per-slide. Not a rule today. Candidate: "no per-slide lnSpc overrides" |
| text colors | 262626 (dk1) herd dominates every deck; drift herd exists (4C4C4C, 27251E, 000000...) and is recorded NOT adopted | 4 decks | ALREADY RULE (palette from theme, A5; drift colors rejected) |
| chart series colors | accent1 008F43 leading, 00C259, CFFFE2 secondary, 2683C6/FFC000 4th+ | 4 decks | ALREADY RULE (house palette roles) |
| title band geometry | title-ish shapes sit at top=342,900 EMU (0.375 in) in 49/54 title-band shapes (BCM 11/13, exec sum 38/39) | 2 decks | PHENOMENON. Candidate: title top anchor fixed at 0.375in |
| source band geometry | bottom text shapes at top=6,565,900 EMU (7.18 in) in 75/85 (BCM 13/16, exec sum 62/69) | 2 decks | PHENOMENON (pipeline already locks footnote geometry per own ruling; the 6,565,900 value matches) |
| bullet-final punctuation | paragraphs of >=4 words carry NO trailing period: BCM 127 vs 18, exec sum 464 vs 9 (+7 colon), potx 42 vs 2 => 92-98% no period | 667 paras | PHENOMENON, consistent and strong. Not a rule today |
| case habit | sentence case dominates short lines: BCM 95 vs 3 Title Case, exec sum 319 vs 42, potx 36 vs 3 | ~500 lines | PHENOMENON. Not a rule today (no written rule on title case) |
| text-box insets | exec sum: 36000 EMU x4 (307 shapes) or 0 x4 (228) or inherit (207); BCM: inherit dominant | 2 decks | PHENOMENON, bimodal - NOT stable enough to be a candidate without owner interpretation |
| number format | period decimal + space thousands | house standard text | ALREADY RULE (A4; formatter + proposed \d{5,} scan) |

Phenomena are listed as observed distributions with sample sizes. None is
promoted to a rule here - that is the owner's call (their explicit order).

## III. Gap priority ranking (owner rules per line; NOTHING built yet)

Axes: cost of a violation (CLIENT = visible on a client page; INTERNAL =
rework only) x build difficulty (LOW = one check + tests in a day-slice;
MED = new config or geometry logic; HIGH = new claim fields / capability
work). Order = proposed build order.

| rank | gap | cost | difficulty | note |
|---|---|---|---|---|
| 1 | A3 color conformance (built-page runs vs theme palette) | CLIENT | LOW | off-brand color is instantly visible; palette authority already exists |
| 2 | A2 typeface conformance | CLIENT | LOW | same scan pass as rank 1 |
| 3 | A4 thousands-separator scan (5+ unbroken digits) | CLIENT | LOW | trivial regex on rendered text; number format is contractual house style |
| 4 | A5 American-English wordlist | CLIENT | LOW | one style_rules.md entry (phrase match), zero code |
| 5 | A6 en-US lang attribute | CLIENT (weak: spellcheck redlines on the client's machine) | LOW | flip TEXT_LANG + assert in qa_pptx; needs owner confirm because it retags every future build |
| 6 | A1 title-size gate | CLIENT | LOW once ruled | BLOCKED: owner must first rule 22 (standard) vs 20 (measured practice) |
| 7 | A7 subtitle-strip refusal | CLIENT | MED | geometry band check; banned object has recorded coordinates |
| 8 | A8 vertical labelled-bar warn | CLIENT | LOW (spec-level) | warn, not block - practice is split, standard kept by ruling |
| 9 | A9 bullet-depth warn | weak CLIENT | LOW | warn-level, "preferably" in the standard |
| 10 | A10 direct-run bypass closure | INTERNAL | MED | make build_page outside a deck context REQUIRE an explicit flag that stamps the bypass annotation (mechanize revision #124's convention) |
| 11 | A11 native chart head format | CLIENT | MED | applicability low today (tc-managed charts out of jurisdiction) |
| 12 | B1-B4 | - | HIGH | each blocked on a named prerequisite; build only when the prerequisite lands |

Not ranked: A12 (standards conflict - a ruling, not a build); Category C
(deferred by prior ruling - reopen only by new ruling); Category D (doc
fixes - DONE 2026-09-04, all four applied with measured evidence).

DISPOSITIONS 2026-09-04 (owner queue ruling - the queue is no longer
worked down; gates from here on are built when a REAL page hits them):
- built: A10 (run-context guard), A3+A2 (qa_brand, warn-first), A4
  (numfmt gate), A6 (en-US). A1 read-only investigation done (template
  authority 22pt; drift carriers = master slides 1/16/17 explicit 20pt),
  owner to rule.
- DEFERRED-UNTIL-LIVE (reason: no live instance yet AND not high-cost;
  this is a deferral, NOT a veto - first real hit builds it): A5
  American-English wordlist (highest false-block risk, lowest yield,
  never once hit); A7 subtitle-strip geometry (no live instance); A8
  vertical labelled-bar warn (no live instance); E bullet-no-period
  warn; E line-spacing-zero-override check.
- E title-size drift: merged into A1 (template ruling pending).
- Next phase: roadmap phase 3 - the full BCM deck. Gates earned on real
  pages outrank gates ordered off a list.

## Appendix A. Implemented-check roster (reconciliation baseline, 2026-09-04)

123 distinct machine-enforced checks, by stage (full per-check roster held
in the inventory work record; each refuses or flags loudly, bypass only by
explicit human act: --ignore-gates, --accept-drift, --confirm-drafts,
suppress_notes with verbatim revalidation, hand-fill confirm/discard):

- spec-time gates (engine/gates.py): 28 - references, number-without-claim,
  duplicate-unit, scope/basis/never_with_page, do-not-cite, tier gates,
  footnote family (6), suppress/mandatory notes (4), style_rules engine,
  title family (3: terminal punctuation, carries-status, restated)
- build chain (build_page): 22 - table binding/projection, tbv-on-client,
  validate_table, layout_params + verify_geometry, slot-set reconciliation,
  fill/text failures, footnote extension + write-back, table refusal +
  write-back, typography gate, internal-language gate, promote_staged
- native table internals (build_table): 12 - grouping, heatmap anchors +
  clamp, direct-numerics barred, region/reserved keys, rendered-height +
  capacity + min-width refusals, basis census
- deck level (build_deck): 19 - frame-lock family, hand-fill queue +
  identity, b-gates + drafter validation loop, ordered_member labels,
  snapshot + drift, per-page QA required, R3 circuit breaker, stale
  artefact voiding, assembly page numbers
- B rules (b_gates): 4; postprocess: 7 (strict shape existence x3, style
  prototypes x2, text frame, verify_written); handfill: 3
- qa-time: 37 - qa_pptx (16), qa_ppttc (7), qa_heatmap (5),
  qa_typography (6 incl. zero-denominator), qa_language (2),
  qa_mapping_sync (3), check_isolation (1 family)
- claim-load/extraction/render: intersection len==value + ISO, bounds,
  series shape, cell-kind fields, column coherence, table validity,
  sum_to_parent, ordered_by, strict registry loading, duplicate ids,
  basis enum, magnitude mismatch, source resolution, cross-claim
  reference contract, derived-claim lineage (parents_snapshot),
  P2-without-source flag, table-spec validity, extraction validation,
  render series/stacking/capacity rules

## Standing process rule: renderer text-position changes (owner, 2026-09-07)

The marker-deferral fix of 2026-09-07 introduced a NEW silent defect
(citation markers crossing sentence boundaries and re-attaching to the
next sentence's subject) - the first fix-A-introduces-B incident on
record. Rule: **any change to a renderer mechanism that moves text
position (marker placement, run splitting, deferral, wrapping) is not
done until the whole EXISTING deliverable has been rebuilt and diffed
against its pre-change state** - every changed run inspected, not just
the pages the fix targeted. A fix verified only on its target pages is
verified on the cases the author already imagined, which is exactly
where the c437 class hides.

## Standing process rule: dates come from the system clock (owner, 2026-09-07)

Round records and code comments dated by EXTRAPOLATION shipped a full set
of invented dates (+7 days per round; 31 stamps across 13 files corrected
2026-09-07). Rule: any date written into records, comments or configs is
read from the system clock at write time, never inferred from cadence.
Deliverable-facing dates are the consultant's to fill at finish and are
unaffected.

## §34 look-back extension (owner, 2026-09-07): guards verified by EXECUTOR

The master-corruption incident's real hole was not the bad clone - it was
"the verification gate had a stand-in": the standing gate gate 4 (human
PowerPoint open-verify, owner-executed, TODO-11 protocol 2026-09-02) was
silently replaced by an AppleScript open that reported 21/21 clean on a
file a human open flagged corrupt. Same family as the six phantom
mechanisms and §34's original look-only-at-current-change gap: **a guard
recorded in the archive was being executed, at the moment it mattered, by
something that looked equivalent and was not.** From the next §34
execution on, the look-back verifies for each standing guard not only
that it exists and fires, but WHAT CURRENTLY EXECUTES IT - and whether
that executor is the one the record names.

## Standing process rule: capability rulings reconcile against the locked storyline (owner, 2026-09-07)

The profile_row_stack variant was approved in the same round as the
23-page skeleton whose casualty list cut both profile pages - each
ruling sound alone, contradictory together, and nothing could notice
(one master session, one corruption + rollback spent on a layout with
no page to carry it; the owner claimed the contradiction). Rule: before
implementing any ruling that adds a layout or capability, reconcile it
against the CURRENTLY LOCKED storyline and confirm a page exists to use
it; if none does, surface the contradiction before building.

Owner's addition (same day): the general form is that ANY new ruling is
reconciled against the existing ruling set for mutual exclusion before
implementation. That cannot be fully mechanized, but the layout slice
can: a registered layout that sits in some deck_type's allowed_layouts
yet appears on no page of the current locked storyline gets ONE info
line at build time (report-only; implemented in build_deck summary,
2026-09-07).

## Standing process rule: every .pptx write, scratch scripts included, runs gate 0 before PowerPoint opens it (owner, 2026-09-14)

Two repair prompts on one day. The first (toc_demo) came from a pipeline
path whose refresh step reused a slide part name; the second
(measure_method) came from a throwaway measurement script that wrote a
text box with two spAutoFit elements and handed the file to PowerPoint.
Neither was covered by "every pipeline path runs the structure check",
the second because it was not a pipeline path at all.

Rule: a .pptx written by ANY code in this project - build, live deck,
assembly, edit, diagnosis, measurement, one-off session scripts - runs
engine.verify_stamp.package_structure_violations (gate 0: part
ownership, slide list, part-level XML schema) after the write and before
PowerPoint is asked to open it. A miss keeps the file, copies it to
build/experiments as evidence (verify_stamp.keep_evidence) and refuses;
nothing is repaired in place. Old-path modules (engine/assemble.py,
build_deck.py, extract.py, verify_layout_params.py) are not wired this
round: they are frozen with the deck path and the owner ruled the
standalone path is the active one; they are listed as the remaining gap.

The same rule has a second half (owner, 2026-09-14): **a PowerPoint
document the tool opens for itself is closed by the tool, changes
discarded, no save prompt left for a person.** Two classes: (a) the
tool's own - measurement copies, probes, diagnosis drafts, a page final
opened to copy its slide, a preview export - are closed as soon as they
are used with `close presentation "<name>" saving no` (never by index,
never `quit`), then polled until the name has left the list (up to two
minutes); (b) the consultant's - the active deck, a file the consultant
asked to open - stay open. Every opened document is recorded in
build/pp_io/tool_opened.json with its class (engine/pp_session.py:
remember, temp_document, close_no_save); every PowerPoint-touching tool
round ends with finish_round, which closes class (a) documents still
open and prunes the record, and reports the documents left open (only
class (b) should remain). Session scripts that open a .pptx in
PowerPoint use `with engine.pp_session.temp_document(path, "measure")`,
or run `python3 -m engine.pp_session close-temp` before they end; the
scratch-script clause above (gate 0 before opening) and this one are the
same rule: a temporary script is a write path AND an open path. The
live-deck record is validated on use: an active deck whose file is gone
from disk clears itself and says so, instead of pointing at a missing
path.

The same rule has a third half (owner, 2026-09-15): **a .ppttc is checked
against the think-cell contract on our side before think-cell sees it.**
Every data cell is null (the empty cell: think-cell draws no segment and no
legend entry, measured 2026-09-15 on the Morocco page) or an object with
exactly one of string / number / percentage / date and an optional fill;
rows equal in width. engine.render.validate_ppttc runs on the document at
write time (build_page) and again when engine.fill_chart.fill loads a file,
so a bad cell is refused in our own words and never reaches think-cell's
dialog ("The object must contain one of these keys ...", seen 2026-09-15
when an empty object was written for a zero segment). Writing a .pptx has
gate 0, opening a document has the close rule, and handing think-cell a
.ppttc has this check: the same discipline at each boundary.

A verification run never occupies the consultant's active deck (owner,
2026-09-14): a session script that starts or opens a deck for testing
points `DWDG_LIVE_DECK_STATE` at a scratch state file (the live-deck
module reads the record from that path), so build/pp_io/live_deck.json is
untouched and the test deck never becomes the active one; the test deck
is closed (`saving no`) and its directory removed when the run ends.
Render staging copies (build/pp_io/standalone__<page>.*) are deleted as
soon as the page directory holds the final; a refused page keeps its
staged file under build/pp_io/_work as the evidence its refusal names.


## Standing rule: think-cell chart labels are decided per page and rewritten after the fill (owner, 2026-09-15)

The number format, the percentage in a segment label and the series names
are settings of the think-cell object on the master, the .ppttc contract has
no field for them, and they are per-page judgements (the BCM scrap page needs
2.1 / 0.9 / 0.2 and its shares; the Morocco capacity page needs neither the
decimal nor the percentage). So the master keeps its settings for every page
and the page decides: a series unit carries `decimals` (auto | 0 | 1),
`percentages` (true | false) and `series_names` (true | false | legend), the
defaults are decided from the data (engine/page_intent, spelled out in the
tool return), and engine/chart_labels rewrites the label text shapes after
the fill in build_page and on a finished page through edit_page. Every label
is matched to a value of the intent before it is rewritten; an unmatched
label refuses the page, and the file is read back against the plan. Measured
basis and limits: docs/THINK_CELL_LABEL_SETTINGS.md section 5 (the text
survives selection and a frame move; think-cell's model keeps the template
form, so only a re-fill would print it again, and the pipeline never re-fills
a finished page). The master items 1, 2 and 4 of the 2026-09-15 hand session
list are closed by this rule.

## Unmeasured constants (owner order 2026-09-15: record, do not tune until the trigger fires)

A constant that stands in for a measurement is listed here with the
measurement that would replace it and the moment to take it. The precedent
is characters per inch: the planner ran on 10.32 until PowerPoint line counts
were measured (14.2 at 11pt, 2026-09-15); the drift showed up as over-counted
lines. The per-slot chars_per_line declarations went the same way on
2026-09-16: the standalone fit now derives chars per line from each slot's
text width and wraps by words (engine/text_metrics.cpl_for_width, block_lines;
WRAP_FACTOR 1.0 by measurement on the four battery_wp rails). The list is the
inventory of such stand-ins.

| constant | where | stands for | measure when |
|---|---|---|---|
| CHAR_EMU_11PT = 72000 EMU per character, plus 45720 EMU padding each side | engine/chart_labels.py (legend item width) | the printed width of a series name at 11pt Arial | the legend has been used on three or more delivered pages, or a legend is refused for lack of room on a page where it visibly fits (a false refusal) |

## Standing finding: a think-cell chart object keeps its kind; the .ppttc fill changes data only (measured 2026-09-16)

Controlled experiment, not an inference. The masters' think-cell data
(the CSequenceChartSE records in the embedded oleObject parts) carry the
object kind in `m_ect`: page 19 (waterfall_with_insights) reads 4, page 21
(chart_with_table) and page 5 (stacked_column_with_insights) read 0. The
layout fit was forced open in one process and a waterfall datasheet (start
200, steps +1800, -700, -300, end `e`) was sent to page 21's object named
chart_main. think-cell drew ONE series [200, 1800, -700, -300, 1000] with the
negative values as columns below the axis and no floating base; the real
waterfall on page 19 is two series, a no-fill base [200, 200, 1300, 1000,
1000] and the steps [none, 1800, 700, 300, none], with the end column
computed by think-cell. The chart-label gate then refused the page
("-700.0(100%)" matches no value of the intent). Picture:
docs/evidence/thinkcell_object_kind_2026-09-16.png (staged page, gate 0
PASS; the experiment files were removed afterwards).

Rule that follows: a layout draws only the chart kind its master object
carries. Before asking any layout for a chart type its object does not
support, read `m_ect` of that layout's oleObject; a different kind needs a
master page with an object of that kind (a human think-cell act), never a
fill trick. The chart_with_table waterfall path opened on 2026-09-16 was
withdrawn the same day on this evidence.


## Standing findings from wiring master page 22, chart_over_cards (2026-09-17)

Read off the master (sha256 03ece0d0...), not inferred.

1. The accent1 boxes inside a chart area named "Espace reserve du texte 2"
   (nine on page 22, fifteen on the stacked page) are think-cell's own label
   shapes of the sample chart: each carries a `p:tags` relationship and an
   a14:hiddenFill, and the fill rebuilds them. The r53 inventory called them
   hand-drawn chips with a solid accent1 fill; that was the hidden fill
   matched by a regex. They are never listed for removal (owner ruling
   2026-08-31: no tc-managed shape).
2. Two placeholders on page 22 ship EMPTY, slot_title and slot_footnote
   (no run, text only through the placeholder's inherited style). The other
   21 layouts ship sample text there. The text pass now takes an empty
   placeholder's first paragraph as its body prototype and the paragraph
   mark's properties as the run style (engine/postprocess.StylePalette);
   the placeholder's inherited formatting does the rest. Next master
   session: either leave them empty (handled) or type sample text as on
   the other pages.
3. Three constants of the standalone fit became reads of the template
   (engine/page_intent): the bullet indent subtracted from a paragraph's
   width is the shape's own marL where its paragraphs set one (the rail
   171450, a card body 399600; 171450 for a bullet block on a shape that sets
   none, 400050 at level 2); the vertical text insets that bound a growing
   body are the shape's tIns + bIns (the rail bodies 45720 each, a card body
   0, a headed_columns column body 12700 + 0; 45720 each when unset) where
   one constant of 91400 stood before. Effect on the 629 standalone intents
   on disk, generator only: content size unchanged on every page; body
   heights that follow the content move +40 EMU on the rail layouts and
   -78700 EMU on headed_columns (267 column bodies), which is the box
   ending closer to its last line, nothing else.
4. The column machinery (engine/layout_params) takes the slot stem from the
   params block (`slot_prefix`, default col): chart_over_cards uses card.
   The 4-card width reproduces the master's 2552400 EMU exactly with a
   machine gutter of 301200 (the hand-drawn gutters are 298800, 302400,
   302400); at four cards the template passes through untouched.
