# Master session: click-level steps

Expands docs/MASTER_SESSION_TODO.md for the hand session in PowerPoint.
Every shape name, page number and coordinate below was READ FROM THE
CURRENT FILES on 2026-09-03 - nothing from memory.

STANDING RULE for every steps document of this genre (owner, 2026-09-04,
after a layout-name column in the B-series doc was filled by association
and caught by hand): every LAYOUT NAME in a steps table must be read
from the same live source as its slide number (sldIdLst order +
layouts.yaml), in the same pass. A name filled from memory or by
adjacency counts as unread. Slide-number columns alone are not enough -
the name is the operator's cross-check. All 14 shapes touched
were machine-certified NOT think-cell-tagged (no p:tags / custData on
their XML); the UI cross-check per shape is: click it once - if the
think-cell frame highlight or the tc context toolbar appears, STOP, that
shape is not the one described here.

File: brand/dwdg/master_all_layouts.pptx (17 slides). Slide numbers
below are PowerPoint sorter positions. Selection Pane: Home > Arrange >
Selection Pane (or Alt+F10 on Windows keyboards); rename by double-
clicking the name in the pane, type exactly - CASE AND SPACES MATTER.
Position/size edits on ORDINARY shapes go through Shape Format >
Size & Position pane (never mouse-drag where a number is given);
think-cell objects are the exception - they expose no numeric
fields and are hand-dragged only (see Item 9).

## Before anything: backup by hand

Automatic backups DO NOT trigger for your hand edits - this copy is the
only rollback. In Terminal, from the repo root:

    cp brand/dwdg/master_all_layouts.pptx \
       brand/dwdg/master_all_layouts.pptx.bak_$(date +%Y%m%d)
    shasum -a 256 brand/dwdg/master_all_layouts.pptx.bak_$(date +%Y%m%d)

Paste the sha into the session log. Do not skip.

## Item 1 - rename five footnote placeholders to slot_footnote

Why: A-class pages cite sources through this slot; the pipeline
addresses shapes BY NAME, and these five templates still carry their
factory names (revision_01 s26). All five sit at the same footer
position: X 3.43 cm / Y 18.25 cm, ~8.6 cm wide strip.

| slide | layout | current name (type EXACTLY as shown) | rename to |
|---|---|---|---|
| 12 | chart_full | `Content Placeholder 322` | `slot_footnote` |
| 8 | headed_columns | `Espace réservé du contenu 5` | `slot_footnote` |
| 10 | table_block | `Espace réservé du contenu 24` | `slot_footnote` |
| 7 | labeled_row_stack | `Google Shape;763;g3d6336215f1_0_0` | `slot_footnote` |
| 13 | process_chain | `Espace réservé du contenu 5` | `slot_footnote` |

Note the trap: slides 8 and 13 EACH have a shape named "Espace réservé
du contenu 5" - rename it on BOTH slides. Confirm the slide number in
the status bar before each rename. `slot_footnote` is all lower case,
one underscore, no spaces.

## Item 3 - delete five empty placeholder frames

Why: stray empty frames from the source decks; currently blanked with a
U+200B every build (a transition the counter guards). Deleting them
retires the transition. Same-position warning: four of these sit at the
SAME footer position as Item 1's renames but on DIFFERENT slides -
check the slide number twice before deleting.

| slide | layout | shape to DELETE | where it sits |
|---|---|---|---|
| 8 | headed_columns | `Sous-titre 3` | subtitle strip, X 1.57 / Y 3.15 cm |
| 3 | bio_profile | `Content Placeholder 14` | footer strip, X 3.43 / Y 18.25 cm |
| 11 | main_with_sidebar | `Content Placeholder 25` | footer strip, X 3.43 / Y 18.25 cm |
| 15 | person_grid | `Content Placeholder 1028` | footer strip, X 3.43 / Y 18.25 cm |
| 9 | single_text_block | `Espace réservé du contenu 11` | footer strip, X 9.85 / Y 18.25 cm |

Per shape: select it IN THE SELECTION PANE (clicking on the canvas can
grab a neighbour), confirm the tc check (no tc highlight on click),
press Delete. All five are machine-certified untagged.

## Item 4 - chart_full: delete the two source-project content shapes

Why: mapping.yaml carries a DANGER note (currently line 971): these two
ship ANOTHER PROJECT'S content on every page built from this template,
and Oval 511 carries a figure no zero-fabrication gate can see.

On slide 12 (chart_full):
- `Subtitle 323` - text box at X 1.57 / Y 14.20 cm between the two
  charts; reads "Minerals used in electric...". Delete it.
- `Oval 511` - oval at X 18.90 / Y 9.09 cm, right side; reads "On
  average ~5X more mineral-intensive...". Delete it.
Both machine-certified untagged; still do the click check - this slide
DOES contain live tc charts. If the selection lights up a chart frame,
you have the wrong object: cancel with Esc and reselect in the pane.

## Item 5 - process_chain zero circle: judge, then act (or skip)

Slide 13. `Ellipse 96` is a small circle (0.69 x 0.73 cm) at X 3.08 /
Y 4.35 cm, upper-left content area, carrying the text "0". The five
step circles (Ellipse 91-95) sit in one row much lower, at Y 7.20 cm,
paired with the five green step headers (Y 7.52 cm).

What to look at: does anything AT THE ZERO CIRCLE'S OWN HEIGHT (within
~0.5 cm of Y 4.35) read as a "step 0" / starting-state block - a label,
a lead-in text, a hairline connecting it to step 1?
- YES (it pairs with a visible precursor block): it is a step-0 marker.
  KEEP it. Note "step-0 marker, keep" in the session log; I will update
  mapping `static` and withdraw the select_warning (line 1024).
- NO (nothing at its height references it; it floats alone): it is a
  leftover. DELETE it (untagged, certified) and note "leftover,
  deleted"; same mapping follow-up on my side.
- CANNOT TELL: skip, change nothing; the select_warning stays as is.

## Item 2 - chart_full attribution look (INSPECT ONLY, stays suspended)

Status stands: "known broken, cause unproven, suspended, no schedule".
This visit is a LOOK, not a fix. Everything here happens inside the
think-cell UI only (s22) - no shape edits, no renames, no programmatic
touch, and CLOSE WITHOUT SAVING when done.

On slide 12: right-click the upper chart (tc name chart_main) > Open
Datasheet. Look at ROW STRUCTURE: count data rows against visible
segments in the chart. The suspicion (revision_01 s31) is a HIDDEN
FIRST SERIES (a floating-bar base construction): a first data row that
carries values but paints no visible segment.
- The sentinel method, for reference, is a PIPELINE act (fill a payload
  whose first row is a sentinel value and see where it lands) - NOT
  today's act. Today you only record what the datasheet shows.
- Repeat for the lower chart (chart_lower).
- Write down: rows counted, segments counted, anything that looks like
  a base row. Close the datasheet, close the file WITHOUT saving if
  PowerPoint asks about this inspection.
- SKIP the whole item if either datasheet fails to open cleanly or a
  dialog you did not expect appears - suspended means suspended.

## Item 6 - main_with_sidebar status chip becomes slot_status

Why: p15 once shipped two "Preliminary" chips - the slide copy and the
layout copy (P2-5). The build currently DELETES the slide copy every
run. The fix is the opposite: the slide copy becomes the controllable
status slot, positioned to exactly cover the layout chip.

On slide 11 (main_with_sidebar):
1. In the Selection Pane, rename `Rectangle 3` -> `slot_status`.
2. With it selected, open Size & Position and type EXACTLY:
   Position X **13.74 cm**, Y **0.12 cm**; Width **6.38 cm**,
   Height **0.64 cm**. (This is the layout chip 'Rectangle 4's own
   geometry, read from the file - the slide chip must cover it fully,
   otherwise both peek out and the double chip returns.)
3. Do NOT touch the layout-level 'Rectangle 4' (View > Slide Master):
   it stays the static Preliminary carrier for the OTHER pages on the
   'Title and subtitle' layout (10, 16, 17).
My follow-ups afterwards: map slot_status (brief.status-driven),
withdraw the Rectangle 3 remove_on_build entry (line 900 area).

## Item 8 - page-number placeholders: NOTHING TO DO BY HAND

Already completed programmatically on 2026-09-02 (slides 1, 11, 16, 17
got the placeholder cloned from their layouts; verified by PowerPoint
open). Current state, re-read today: only slide 6 (cover) lacks one -
by design, exempt. The remaining action is MINE, post-session:
withdraw the transitional --ensure-slidenum injection (with the
qa --require-slidenum guard kept).

## Item 9 - gantt frame: shrink off the footer band (tc UI, hand-drag)

Slide 4 (gantt_timeline). s22: the Gantt is tc-managed. CORRECTION
(2026-09-02, owner report): a think-cell object exposes NO Size &
Position numeric fields in PowerPoint - the ONLY way to resize it is
dragging the tc frame handles by hand, which is exactly the s22-
sanctioned path. Never try to type numbers into it.

For a precise boundary, use a TEMPORARY GUIDE RECTANGLE: Insert >
Shapes > Rectangle anywhere on the slide, then in ITS Size & Position
pane (ordinary shapes do have one) set Position Y **18.1 cm**, Height
0.1 cm, full slide width. Drag the tc Gantt's bottom frame handle up
until the frame edge sits on the rectangle's top edge. Delete the
guide rectangle. Reference numbers: the 8pt footer boxes start at Y
**18.25 cm** and the dwdg mark at Y **18.13 cm** on sibling layouts -
18.1 cm clears both.

Honest note from the file scan: this slide's own layout ('Title and
Content') carries ONLY the page number in the footer zone - no dwdg
mark, no copyright box. If the band still looks empty after the
shrink, that is the layout, not your mistake; log it and move on.
Afterwards tell me the final Position Y / Height you set: I record the
as-built geometry into the mapping comment and withdraw the
warn_on_build entry (line 338 area).

## Item 7 - client wall / credentials: NOT THIS SESSION

Reminder only. Per-project content act (logo selection, 'République du
Togo'-class labels, client-name exclusions, p22 wording vs bio pages),
done per deck, not on the master. Skip today.

## After the session: regenerate, verify, and my programmatic half

1. Regenerate the 17 per-layout files:

       python3 engine/split_layouts.py

2. Verification is ON THE FILES, never the script output (standing
   rule): split_layouts.verify already re-reads every output and
   compares slot inventories, tc counts and dangling relationship ids
   against the master - it must print 17 ok lines. Then the PowerPoint
   check, one file at a time, ALL 17 under brand/dwdg/layouts/:
   open -> NO repair prompt, NO dialog of any kind -> close without
   saving. A file that provokes any dialog fails the session; stop and
   tell me which one.
3. Tell me the session is done. The following are MY programmatic
   steps, not yours (I run them, then the regression suite + r5/eaf
   rebuilds + per-layout QA with --expect-zwsp 0 to confirm zero U+200B
   residue after the blank_on_build withdrawals):

   mapping.yaml edits queued on your renames/deletes (line numbers as
   of 2026-09-03, they shift as edits land):

   | line | entry | action |
   |---|---|---|
   | 611 | labeled_row_stack footnote shape_name `Google Shape;763;g3d6336215f1_0_0` | -> `slot_footnote` |
   | 748 | headed_columns footnote shape_name `Espace réservé du contenu 5` | -> `slot_footnote` |
   | 870 | table_block footnote shape_name `Espace réservé du contenu 24` | -> `slot_footnote` |
   | 1009 | chart_full footnote shape_name `Content Placeholder 322` | -> `slot_footnote` |
   | 1064 | process_chain footnote shape_name `Espace réservé du contenu 5` | -> `slot_footnote` |
   | 309 | bio_profile blank_on_build `Content Placeholder 14` | withdraw (deleted) |
   | 772 | headed_columns blank_on_build `Sous-titre 3` | withdraw (deleted) |
   | 793 | single_text_block blank_on_build `Espace réservé du contenu 11` | withdraw (deleted) |
   | 909 | main_with_sidebar blank_on_build `Content Placeholder 25` | withdraw (deleted) |
   | 1153 | person_grid blank_on_build `Content Placeholder 1028` | withdraw (deleted) |
   | 900 | main_with_sidebar remove_on_build `Rectangle 3` | withdraw; map `slot_status` |
   | 971-979 | chart_full DANGER block (Subtitle 323 / Oval 511) | rewrite to "cleared <date>" |
   | 1024 | process_chain select_warning (Ellipse 96) | per your item-5 verdict |
   | 338 | gantt warn_on_build (footer occlusion) | withdraw + as-built geometry note |
   | - | postprocess --ensure-slidenum transitional injection | withdraw (item 8), keep the qa guard |

## Backlog for the NEXT master session (started 2026-09-04)

| # | page | action | why |
|---|------|--------|-----|
| B1 | main_with_sidebar (master p11) | delete the slide-level Preliminary chip (`slot_status` slide copy) outright | remove_on_build deletes it on every build today; the layout-level tag is the status carrier. Deleting it in the master retires the per-build deletion (render.py banked this 2026-08-31). |
| B2 | template run drift colors (owner ruling 2026-09-04) | recolor to theme values: near-black herd 27251E (~52 runs) + 1A1A1A (~44) -> dk1 262626; the hand-picked green 00C782 (master p3 employer names, ~42 runs) -> dk2 00C259 | none is brand canon: 27251E/1A1A1A are the drift herd house style Part II rejected; 00C782 appears NOWHERE in reference material, and the vector logo's own green is 00C25A = theme dk2 00C259 (verified from the potx image9.svg 2026-09-04) - the theme is right, the runs are wrong. |
| B3 | bio_profile title typeface | slot_title literal "Trebuchet MS" (~7 runs) -> theme major font reference | A3 ruling: typeface QA verifies against the theme (Futura Medium), Trebuchet is the standard-text typo carried into the template. |
| -- | table_block FF4335 rating red | KEEP - formal identity granted 2026-09-04 | Declared in mapping as role_colors.row_cell (rating-severity semantic color, scope = rating row cells); the brand check allows it there and warns anywhere else. No master action needed. |

Post-session, run BOTH before anything rebuilds:
1. `python3 engine/split_layouts.py` (regenerate layouts/)
2. `python3 qa/qa_mapping_sync.py` - reconciles every mapping shape_name
   against the split templates AND the split files against master pages
   (added 2026-09-04 after the line-900 mapping edit above sat unexecuted
   for two days with nothing checking).

---

## Session: profile_row_stack page (owner ruling 2026-09-07, shim path A)

Add page 18 to master_all_layouts.pptx BY HAND - PowerPoint's native
duplicate handles the tags/oleObject single-owner cloning that the
programmatic zip clone got wrong (corruption incident 2026-09-07 on
record; page 16 = PowerPoint's own duplicate of page 1 is the behaviour
model). All shape names and page numbers below were read live from the
current master (sha 95ebb106..., 17 pages).

**Step 0 - backup FIRST.**
Copy brand/dwdg/master_all_layouts.pptx aside before opening it
(Finder duplicate is enough; keep the copy until the post-session gates
and the new stamp are green).

**Step 1 - duplicate page 7.**
Open master_all_layouts.pptx. View > Slide Sorter. Right-click page 7
(the labeled_row_stack case page: "BP deploys Spot quadruped...") >
Duplicate Slide. The copy lands as page 8; drag it to the END so it
becomes page 18 of 18. Verify in the sorter: 18 pages, the last one is
the row-stack copy.

**Step 2 - delete 8 shapes on the new page 18.**
Double-click page 18. Home > Arrange > Selection Pane. Delete exactly
these (names as they read in the pane today):
  1. slot_eyebrow_num          (page-number chip, top left, 0.51x0.50 cm)
  2. slot_eyebrow_label        (sector strip, top left, 9.39x0.49 cm)
  3. Google Shape;384;g3d558e488a3_3_28   ("USE CASE EXAMPLE" tag, top
     right, 4.69x0.52 cm)
  4. Google Shape;772;g3d6336215f1_0_0    (logo divider, X 27.15 / Y 3.12)
  5. Google Shape;773;g3d6336215f1_0_0    (zero-width divider line,
     X 27.59 / Y 3.12 - select via the pane, it is invisible on canvas)
  6. slot_logo_1               (X 24.67 / Y 2.74, 1.39x1.40 cm)
  7. slot_logo_2               (X 27.73 / Y 2.72, 5.40x1.52 cm)
  8. slot_photo                (X 27.97 / Y 4.19, 5.05x3.36 cm)
Do NOT touch: "think-cell data - do not delete", slot_title,
slot_subhead, slot_footnote, slot_label_1-4, slot_body_1-4, and the
slide-number chip "Google Shape;762;g3d6336215f1_0_0" (bottom right).
Expected remainder: 13 shapes.

**Step 3 - save and close.** Save (keep .pptx format), close the file,
quit PowerPoint. No other page touched.

**Step 4 - re-open to verify (this IS gate 4).** Re-open the saved master:
no repair prompt, no dialog of any kind, 18 pages, page 18 shows the
row stack without eyebrow strip / tag / logos / photo. Close without
saving. Report what you saw (page count, dialogs) - that sentence
becomes the stamp's note.

**Post-session (machine side, in order):**
1. New stamp row in brand/dwdg/verified.yaml (new sha256, verified_by
   owner, the note from step 4 - the old stamp dies with the old sha).
2. Manifest row page 18 = profile_row_stack (stashed copy:
   scratchpad/rollback_manifest_row.yaml).
3. mapping.yaml entry (stashed copy: rollback_mapping_entry.yaml) +
   deck_types competition allowed_layouts.
4. `python3 engine/split_layouts.py` (now gated: stamp + gate 0 + sidecar).
5. `python3 qa/qa_mapping_sync.py`.
6. Rebuild the two profile acceptance pages; owner eyeballs them.

---

## Session: template neutralization (owner ruling 2026-09-08 - third-class residue)

Purpose: the gantt (master page 4) carries the Critical Materials
project's content and the process_chain (master page 13) carries the
ee4p robot steps - every new deck starts from someone else's project,
and every curly quote / en dash in the last full-deck scan came from
here. After this session both pages are NEUTRAL frames. Timing: owner's
call, but BEFORE the next deck starts. All shape names, texts and
positions below were read live from the master on 2026-09-08 (sha
b0dfe36e..., 18 pages).

**Step 0 - backup FIRST.**
Finder-duplicate brand/dwdg/master_all_layouts.pptx. Keep the copy until
the four gates and the new stamp are green.

**Step 1 - gantt, master page 4. ALL edits inside the think-cell Gantt
UI** (the ~60 text shapes named "Espace réservé du texte 2" are
tc-RENDERED - never delete or edit them in the Selection Pane; s22).
Open the master, go to page 4, click into the Gantt (tc frame):
  1a. Lane labels (left rail, x=1.70 cm, y 4.46-16.36): delete the five
      numbered deliverables ("1 - Value chain & dependencies" /
      "2 - Europe's technological gap" / "3 - The cost of rebuilding
      capacity" / "4 - Priority investments" / "5 - Recommendations for
      companies") and their sub-activity rows ("Location of mines",
      "Mapping of key players and trade flows", "Review of refining and
      recycling processes", "Analysis of European dependencies",
      "Gap analysis across materials & processes", "Nature of the gap",
      "Key cost drivers", "Feasibility assessment", "Prioritization
      matrix", "Policy levers", "Strategic positioning", "Supply chain
      risk management"). Create three empty lanes labelled
      "Workstream 1" / "Workstream 2" / "Workstream 3", each with ONE
      unlabelled sample bar (or none - your call in the UI).
  1b. Bottom band (y 17.16-17.62): delete "Meetings" lane content -
      "Kick-off", "Steering committee #1", "Steering committee #2",
      the four "Experts' weekly" texts and the two "Potential
      iterations" texts. Leave one generic milestone diamond if the UI
      needs an anchor, unlabelled.
  1c. Timescale (top rows: "April" @10.77/3.07, "Mai" @22.17/3.07, week
      numbers 15-30 y=3.69): set the scale so it reads W1-W5 with NO
      month names - in the tc calendar control pick any 5-week span and set
      the label format to week numbers only. If tc insists on calendar
      labels, narrow the span and note what it shows - report back
      rather than fighting the UI.
  1d. slot_title on this page is a pipeline slot (fill overwrites) -
      LEAVE IT.

**Step 2 - process_chain, master page 13. tc UI only for the headers.**
The five step headers are tc-tagged, all named "ee4pHeader1" (x = 3.43 /
9.09 / 14.76 / 20.43 / 26.09, y = 7.52). NEVER rename the shapes; edit
their TEXT through the think-cell UI:
  "Task selection" -> "Step 1"
  "Site assessment" -> "Step 2"
  "Task adaptation" -> "Step 3"
  "Safety & supervised go-live" -> "Step 4"
  "Ramp-up & scaling" -> "Step 5"
Leave everything else: the numbered ellipses (1-5) and the "Objective" /
"Who/ how" rail labels are design furniture; every slot_* shape is
pipeline-filled sample text.

**Step 3 - save and close.** Keep .pptx, close, quit PowerPoint.

**The four gates (in order, after the session):**
  gate 1  machine scans on the saved master: dangling r:ids AND gate 0
       part-ownership cardinality (engine/verify_stamp).
  gate 2  `python3 engine/split_layouts.py` - NOTE it will REFUSE until
       gate 4's new stamp lands (the old stamp dies with the old sha);
       run it after gate 4, all 18 layouts must verify.
  gate 3  content spot-check on the re-split gantt_timeline.pptx and
       process_chain.pptx: no "April/Mai", no numbered deliverables, no
       "Experts' weekly"; headers read Step 1-5 (machine text scan).
  gate 4  HUMAN PowerPoint open-verify of the saved master: no repair
       prompt, no dialogs, 18 pages, page 4 neutral gantt, page 13
       Step 1-5. Close without saving. Your sentence of what you saw
       becomes the new stamp's note in brand/dwdg/verified.yaml.
Gate order note: gate 4 (human verify + stamp) must precede gate 2's split -
the split gate refuses an unstamped master by design.

**Post-session:** machine re-runs qa_mapping_sync; the CURRENT deck's
assembled deliverable is untouched (it is hand-finished and stamped;
the neutral templates take effect from the next page build onward).


## Pending (owner list 2026-09-15; NOT done in this round, master untouched)

Three edits for the next hand session on brand/dwdg/master_all_layouts.pptx
(then split into brand/dwdg/layouts/*.pptx with the four-gate procedure
above: backup, edit, PowerPoint open and close with no prompt, regenerate
and verify).

1. WITHDRAWN 2026-09-15 (owner ruling: a per-page judgement, the master is
   global; the BCM scrap page needs 2.1 / 0.9 / 0.2. Research note:
   docs/THINK_CELL_LABEL_SETTINGS.md; done per page since 2026-09-15 by the series
   unit field decimals and the edit_page op chart_labels). Chart value labels: one decimal to integer. Master slide 1 (layout
   stacked_column_with_insights, object "Chart 7") and master slide 16
   (layout column_simple_with_insights, object "Chart 12"). In PowerPoint
   select the chart, think-cell context menu on a segment label, Number
   format, choose the integer format ("0") so 800.0 prints 800; apply to all
   labels of the chart (think-cell applies the format per label set: click
   one label, the format field in the floating toolbar, pick "0").

2. WITHDRAWN 2026-09-15 (same ruling: shares of one pool are meaningful on a
   decomposition page; per page since 2026-09-15: field percentages). Stacked column: switch the percentage off. Master slide 1, object
   "Chart 7": the segment labels print "value (percent)". Select a segment
   label, think-cell floating toolbar, label content, uncheck the percentage
   so only the value prints. Cheaper than a second template: a template
   without the percentage would double the layout count in the mapping, the
   gate scopes and the row of selftests; one label setting on the one
   master object is the smaller change.

3. profile_row_stack: hard-coded black to theme colour. Master slide 18
   (layout profile_row_stack; slide 7 is the older profile with logos, not
   the one the pipeline uses). Objects slot_subhead (run colour srgbClr
   000000) and slot_body_3 (the subhead paragraphs "Use case" /
   "Capabilities" and their bullets carry srgbClr 000000; slot_body_4 has
   the same on its subheads). In PowerPoint select all text in each shape,
   Home, Font Color, Theme Colors, pick "Text 1" (dk1) so the run carries
   schemeClr tx1/dk1. Until then postprocess rewrites every literal run
   colour to dk1 on build (2026-09-15), so built pages already pass the
   deck brand gate; the master edit removes the source of the drift.

4. WITHDRAWN 2026-09-15 (same ruling: a decomposition with no empty segment
   labels well on the left; per page since 2026-09-15: field series_names, legend
   included). Stacked column: series labels beside the first column. Master slide 1
   (stacked_column_with_insights, object "Chart 7"): think-cell prints
   the series names next to the FIRST column; a series with no value in
   that column (a null segment, the Morocco battery page after sorting)
   gets its name printed on an empty spot. The .ppttc contract has no
   label position, so this is a template setting: select the series
   labels, think-cell floating toolbar, label position, and judge whether
   "last column" or a legend serves the sorted charts better. Until then
   the generator prints a warning line naming the series and the page is
   corrected by dragging the label in PowerPoint.

5. WITHDRAWN 2026-09-15 after the hand session (owner ruling): the
   collision comes from the header's second line and only pages whose
   tallest column reaches the top of the frame collide, so every chart
   page would lose height for the few that need it. The frame top moves
   per page in postprocess instead, through the existing write-geometry
   plus read-back verification, in a round of its own. Original text kept
   for the measurements. Chart frame top: move down so the unit line clears the tallest value
   label. Master slide 1 ("Chart 7") and slide 16 ("Chart 12"). The chart
   header is two lines since 2026-09-15 (title 14pt bold, unit name 12pt);
   its bottom sits at 1832324 EMU, and think-cell prints the value label of
   the tallest column ABOVE the frame top: measured on five built chart
   pages, label top 1782763 EMU, label box height 182563 EMU, so the label
   rises 125412 EMU above the frame top 1908175 and overlaps the unit line
   by 49561 EMU. Shift = 1832324 + 91440 (one 7.2pt clearance) - 1782763 =
   141001 EMU (0.39 cm). Frame bottoms stay where they are (the chart
   shrinks from the top). Details in the session sheet below.

## Hand session sheet 2026-09-15: two items in one open

OUTCOME (2026-09-15): item A done by the owner in PowerPoint and saved;
item B withdrawn (see Pending 5), the two chart frames stay at top
1908175 EMU. gate 1 on the saved file (sha256 fced1a28ed5ddbe9beda77a21e2e
72fb2490ec1ab29c72b4d6233223bc8d374c): 18 slides, gate 0 PASS, dangling
PASS, slide 18 literal 000000 runs 0, tags parts 211, OLE parts 23, both
frames unchanged; all 18 slides identical to the backup in shape names,
geometry and text (PowerPoint re-serialised 51 parts on save, think-cell
re-wrote oleObject7.bin with the same model: chart_main, 18 series-label
objects, decimals 1, 276 variable sources). gate 4 by the owner: no repair
prompt, 18 pages, page 18 text through the theme. The sheet below is the
plan as prepared; item B's rows no longer apply.

Prepared 2026-09-15 from a read of the master (sha256 b039d48e...,
18 slides). Reduced from five items to two by owner ruling: items 1, 2 and 4
of the Pending list are per-page judgements and moved to research
(docs/THINK_CELL_LABEL_SETTINGS.md); items 3 and 5 hold for every page.
Backup taken per protocol before anything else:

    brand/dwdg/master_all_layouts.pptx.bak_20260915
    sha256 b039d48e87b573fc781bd691906373a45c8c3edbe87ef6c41c685804b6c92135
    (byte-identical to the master, 3167447 bytes)

Manifest (brand/dwdg/layouts.yaml): page 1 = stacked_column_with_insights,
page 16 = column_simple_with_insights, page 18 = profile_row_stack. Page 7
is labeled_row_stack (the older profile with logos): leave it alone. Do not
touch any think-cell label setting on this visit.

Where to click (PowerPoint for Mac; Selection Pane: Home > Arrange >
Selection Pane):

| # | slide | object | click path | target |
|---|---|---|---|---|
| A (Pending 3) | 18 | slot_subhead, slot_body_3, slot_body_4 | Selection Pane, select the shape, click into the text, Cmd+A, Home > Font Color > Theme Colors > Text 1 (second swatch, top row); repeat for each of the three shapes | zero `srgbClr 000000` runs on slide 18 (today 1 + 3 + 3 literal runs; the other runs are dk1 or inherited; bullet colour dk2 is a paragraph property and is untouched by Font Color) |
| B (Pending 5) | 1, 16 | Chart 7, Chart 12 | think-cell frames have no numeric fields (Item 9 rule): Insert > Shapes > Rectangle, in ITS Size & Position pane set Horizontal 0 cm, Vertical **5.69 cm**, Width 33.87 cm, Height 0.1 cm; drag the chart's TOP frame handle down until the frame's top edge sits on the rectangle's top edge; do not touch the bottom handle; delete the rectangle; repeat on slide 16 | Chart 7: top 5.30 -> **5.69 cm** (2049176 EMU), height 11.85 -> 11.46 cm, bottom stays 17.15 cm. Chart 12: top 5.30 -> **5.69 cm**, height 11.70 -> 11.31 cm, bottom stays 17.00 cm. PowerPoint shows 0.01 cm = 3600 EMU, so gate 1 accepts tops within 3600 EMU of 2049176 and bottoms unchanged within 3600 |

Basis for B, measured on five built chart pages: highest value label top
1782763 EMU, label box height 182563, so the label rises 125412 above the
frame top 1908175; the two-line chart header's unit line ends at 1832324 and
overlaps the label by 49561. Shift = 1832324 + 91440 (7.2pt clearance) -
1782763 = 141001 EMU.

Then File > Save (keep .pptx), close the document, quit PowerPoint.

Gate commands after the session, in EXECUTION order (gate 4 precedes gate 2
because split refuses an unstamped master). All from the repo root.

gate 1 (machine, on the saved master):

    cd ~/dwdg-deck && shasum -a 256 brand/dwdg/master_all_layouts.pptx
    python3 -c "
    from engine.verify_stamp import package_structure_violations
    from engine.split_layouts import dangling_rids, slide_count
    p='brand/dwdg/master_all_layouts.pptx'
    print('slides', slide_count(p))
    print('gate0', package_structure_violations(p) or 'PASS')
    print('dangling', dangling_rids(p) or 'PASS')"

Success: `slides 18`, `gate0 PASS`, `dangling PASS`. The sha printed is
the one the stamp row must carry. Item readback (A and B), plus a check
that the think-cell parts were not touched:

    python3 - <<'PY'
    import re, zipfile
    z = zipfile.ZipFile('brand/dwdg/master_all_layouts.pptx')
    for s, n, top, bottom in [(1, 'Chart 7', 2049176, 6173788), (16, 'Chart 12', 2049176, 6119813)]:
        x = z.read('ppt/slides/slide%d.xml' % s).decode()
        g = [m.group(0) for m in re.finditer(r'<p:graphicFrame>.*?</p:graphicFrame>', x, re.S) if 'name="%s"' % n in m.group(0)][0]
        t = int(re.search(r'<a:off x="\d+" y="(\d+)"', g).group(1)); h = int(re.search(r'<a:ext cx="\d+" cy="(\d+)"', g).group(1))
        print(s, n, 'top', t, 'OK' if abs(t - top) <= 3600 else 'OFF by %d' % (t - top), 'bottom', t + h, 'OK' if abs(t + h - bottom) <= 3600 else 'MOVED by %d' % (t + h - bottom))
    print('slide 18 literal 000000 runs', len(re.findall(r'srgbClr val="000000"', z.read('ppt/slides/slide18.xml').decode())), '(expect 0)')
    print('tags parts', len([n for n in z.namelist() if n.startswith('ppt/tags/')]), '(expect 211, the count before the session)')
    PY

Success: both tops OK, both bottoms OK, `0 (expect 0)`, tags parts 211. Note: think-cell
re-serialises its model on save, so the OLE parts may change bytes even
without a label edit; that is expected and not a finding.

gate 4 (human): open brand/dwdg/master_all_layouts.pptx in PowerPoint. No
repair prompt, no dialog of any kind, 18 pages, both chart frames start
below the header's second line with labels still one decimal and percent
still on (unchanged on purpose), page 18 text black through the theme.
Close WITHOUT saving. Append the stamp row to brand/dwdg/verified.yaml
(sha from gate 1, note in your words):

      - file: master_all_layouts.pptx
        sha256: <sha256 from gate 1>
        verified_by: Jialong Xu (owner)
        date: 2026-09-15
        note: "<what you saw>"

Stamp check:

    python3 -c "from engine.verify_stamp import require_stamp; print(require_stamp('brand/dwdg/master_all_layouts.pptx'))"

Success: prints the digest and the row. Failure text starts `carries NO
valid human-verification stamp` (sha mismatch or empty note).

gate 2 (machine, re-split):

    python3 engine/split_layouts.py
    python3 engine/split_layouts.py --check

Success, first command: a `stamp ... verified_by Jialong Xu (owner) on
2026-09-15` line, `gate 0 part-ownership cardinality clean`, 18 `ok` lines,
`18 layout(s) written and verified against the master.`, `provenance
sidecar written (18 file sha(s), master sha bound)`. Second command:
`18 layout(s) checked and verified against the master.` Any `FAIL` line
or `REFUSED` stops the session; report it as printed.

gate 3 (machine content spot-check on the re-split templates):

    python3 - <<'PY'
    import re, zipfile
    L = 'brand/dwdg/layouts/'
    print('profile 000000 runs', len(re.findall(r'srgbClr val="000000"', zipfile.ZipFile(L + 'profile_row_stack.pptx').read('ppt/slides/slide1.xml').decode())), '(expect 0)')
    for f, n in [('stacked_column_with_insights.pptx', 'Chart 7'), ('column_simple_with_insights.pptx', 'Chart 12')]:
        x = zipfile.ZipFile(L + f).read('ppt/slides/slide1.xml').decode()
        g = [m.group(0) for m in re.finditer(r'<p:graphicFrame>.*?</p:graphicFrame>', x, re.S) if 'name="%s"' % n in m.group(0)][0]
        print(f, 'top', re.search(r'<a:off x="\d+" y="(\d+)"', g).group(1), '(expect 2049176 within 3600)')
    PY
    python3 qa/qa_mapping_sync.py
    for f in qa/selftest_*.py; do echo "== $f"; python3 "$f" 2>&1 | tail -1; done

Success: `0 (expect 0)`, both tops within 3600 of 2049176, mapping-sync
`result PASS`, 13 selftest PASS lines. Then the pipeline side: rebuild one
stacked chart page and one profile page under a scratch live-deck state
(DWDG_LIVE_DECK_STATE, never the consultant's active deck), gate 0 on the
outputs, export the chart page to PNG and confirm the unit line clears the
tallest label; masters sha record r33 (before) against r34 (after):
master.pptx unchanged, the master and the 18 layouts changed, nothing else.

## Hand session 2026-09-15 (evening): pages 19, 20, 21 built by the owner

Backup taken before the session: brand/dwdg/master_all_layouts.pptx.bak_20260915b,
sha256 fced1a28ed5ddbe9beda77a21e2e72fb2490ec1ab29c72b4d6233223bc8d374c (the
pre-session master). Specification: docs/NEW_CHART_LAYOUTS_RESEARCH.md section
4; the owner placed the frames by eye, so the numbers below (read from the
saved file) supersede the specification and feed the mapping entries.

gate 1 on the saved file (3306517 bytes):

    sha256 9719056439a76db5747182577db0e68f247bbc241358bca12b832be616b788d9
    slides 21, gate 0 PASS (part ownership, slide list, XML schema), dangling r:ids PASS

Readback, page 19 (waterfall_with_insights, layout "Title and subtitle"):
slots slot_title 550800/349199/11125200/631875, slot_left_header
564148/1197864/5758115/208053, slot_right_header 6910386/1197864/5758115/208053,
slot_right_body 6910386/1782564/4011614/3600986, slot_footnote
1162638/6544931/9687304/295938 (all as page 1); think-cell frame "Chart 128"
l 857250 t 1620838 w 5449888 h 4529137 (right 6307138, bottom 6149975);
think-cell model: name chart_main, CWaterfallConnector x3 (a waterfall), 4
categories 2024 / Additions / Closures / 2030, datasheet 100 / 30 / -20 / e
with the total printing 110 (owner's observation: the `e` marker is
recognised as a computed total).

Readback, page 20 (combo_column_line_with_insights): the five slots as page 16
(slot_left_header 564148/1197864/5758115/208053, rail slots as above);
think-cell frame "Chart 119" l 1687513 t 1516063 w 4459287 h 4441825 (right
6146800, bottom 5957888); native chart parts barChart stacked plus lineChart
standard, one value axis; think-cell model: 2 series (Annual additions,
Cumulative; the second carries a line style with its own theme colour index
9), category labels 2024 / 2025 / 2026. TWO FINDINGS AGAINST THE OWNER'S
REPORT, from the file: (a) the model carries NO automation name (m_strName
empty in both documents, the string chart_main absent from the OLE part), so
the .ppttc cannot address this chart; (b) the model holds two axes only
(category 18 and primary value 19, m_daxisSecondaryValue idref 0, identical to
page 16), so no secondary value axis is recorded; the line is on the primary
axis. Both need a second visit to the page before the stamp, or the stamp
binds a chart the pipeline cannot fill.

Readback, page 21 (chart_with_table): slots slot_title, slot_left_header
564147/1197864/7405200/208053 (right 7969347), slot_footnote, slot_table_region
7640638/1527681/3912025/4554825 (right 11552663, bottom 6082506); think-cell
frame "Chart 25" l 1079500 t 2066925 w 6083300 h 3956050 (right 7162800,
bottom 6022975), model name chart_main, 9 sample series (page 1's chart);
the rail slots are gone. The table region's own top and bottom are not used
by the builder (top from the style default 1436085, bottom from the footer
rule), its left and right are: a table 3912025 wide holds a label column plus
three data columns at the 900000 EMU minimum.

Geometry note for the owner (not a gate failure): the pipeline places the
chart header at top 1436085 with two lines (title and unit), bottom 1832324,
and think-cell's tallest value label rises about 125000 above the frame top.
Frame tops of 1620838 (page 19) and 1516063 (page 20) sit inside that header
band, where page 1's frame starts at 1908175. Expect the unit line to collide
with the chart on those two pages unless the frames move down.

Second pass (owner fixed page 20's name and axis and lowered the frames of
pages 19 and 20; saved and quit). gate 1 on the saved file (3308788 bytes):

    sha256 e9fe35b399e57734bdbb561b092542c99269fb170e86fc8e30c552d35e8e6a00
    slides 21, gate 0 PASS, dangling r:ids PASS

Readback: page 19 frame "Chart 6" l 857250 t 1641475 w 5449888 h 4529138
(bottom 6170613), model name chart_main, CWaterfallConnector x3, categories
2024 / Additions / Closures / 2030 (waterfall build-up confirmed); page 20
frame "Chart 55" l 1687513 t 1733550 w 4459287 h 4349750 (bottom 6083300),
model name chart_main (present now), two series (Annual additions column,
Cumulative as a line with colour index 9), ONE value axis by the owner's
decision (category axis 18, value axis 19, no secondary), native parts
barChart stacked + lineChart; page 21 unchanged from the first pass
(slot_left_header 564147/1197864/7405200, Chart 25 1079500/2066925/6083300/3956050,
slot_table_region 7640638/1527681/3912025/4554825). Slots on 19 and 20 as
pages 1 and 16. The frame tops read 1641475 and 1733550 in the file, above
page 1's 1908175 by 266700 and 174625; the graphic frame in the XML is what
the pipeline measures, whatever the dragged edge showed on screen.

gate 4 by the owner (stamp e9fe35b3..., note in verified.yaml). gate 2: split of 21
layouts, every one ok (waterfall_with_insights slots 5 tc_tagged 9 series 2;
combo_column_line_with_insights slots 5 tc_tagged 7 series 2; chart_with_table
slots 4 tc_tagged 46 series 9), provenance sidecar written, --check 21. gate 3:
the three templates read back (one slide each, slot inventories as the
master, frames as above, think-cell name chart_main in every model);
brand/dwdg/layouts.yaml rows 19-21; mapping.yaml entries
waterfall_with_insights / combo_column_line_with_insights / chart_with_table
(shapes: [] so no argument shape picks them before the renderer knows their
datasheets); qa_mapping_sync PASS (152 references, 21 layouts); the selftest
suite PASS with two count expectations moved from 18 to 21 layouts.

Fill experiments on scratch copies of the two new templates (gate 0 before
PowerPoint, closed saving no, pptx deleted, PNGs kept in the session
scratchpad r43):

- waterfall: table `2024 / Additions / Closures / 2030`, row Capacity
  `100 / 30 / -20 / {"string": "e"}`: filled; the native series read back
  as 100, 100, 110, 110 and null, 30, 20, null, the page shows a start
  column 100, +30, -20 (drawn downward, label 20 without a sign) and a
  total column 110 to the baseline. The `e` cell reaches think-cell through
  the JSON as the equals marker. Item A: fillable.
- combination: two series rows Annual additions and Cumulative: filled; the
  columns took 10 to 30, the line 10 to 100 on the same axis, both axes
  hidden, labels on the marks. Item B: fillable (single axis, as ruled).
- label form: on these two charts think-cell prints most value labels as
  the chart's own data labels (c:dLbls showVal) and only a few as tagged
  text shapes (combo: 45 and 70; waterfall: none of the values). The
  post-fill label rewrite (engine/chart_labels: decimals, percentages)
  reaches text shapes only; for these layouts it will not reach the native
  labels. Recorded; not built.
- header band check (the geometry deviation): the pipeline's two-line header
  ends at 1832324. Topmost chart ink measured on the PNGs: waterfall
  1912620 (margin 80296 EMU, 0.22 cm), combination 1950720 (margin 118396,
  0.33 cm) with the sample datasheets. No collision at these values; the
  frame tops (1641475 and 1733550) lie 190849 and 98774 above the header
  bottom, so a series peaking at the frame top would put its label in the
  header band. Latent, not visible on these pages.

## 2026-09-17  sha256 03ece0d0a3542b908c663d03c4827508642ea42aa004cf42fe3f3d02baf9f498
Previous stamp e9fe35b3. This session drew slide 22, chart_over_cards; the
owner opened it and passed it.

Geometry (centimetres, height / width / left / top):
- slot_left_header  1.35 / 30.87 / 1.57 / 3.90   the FINISHED-page coordinate, not the template's 3.33
- chart_main        dragged out against a rectangle, read back 7.28 / 31.23 / 1.34 / 5.29
- slot_cardN_head   0.80 / 7.09 / 2.29 / 13.58
- slot_cardN_body   2.29 / 7.09 / same as above / 14.38
- card body marL 399600 hanging indent, zero inset on all four sides, line spacing 1.2
- card head anchor MIDDLE, algn CENTER, 14pt bold bg1, fill tx2
- slide-level OLE oleObject27.bin, CSequenceChartSE object name chart_main

Two lessons:
- A master page may NOT be started by duplicating a slide. The copy shares
  the source slide's oleObject, and the "think-cell data - do not delete"
  shape is locked: the selection pane cannot hit it and Tab never reaches it,
  so it cannot be deleted through the interface. A new page carrying
  think-cell is always started from a blank slide (Title and subtitle layout).
- A think-cell chart takes no typed coordinates: drag it out against a
  temporary rectangle. The chart's geometry is whatever reads back, and the
  header and the cards are derived from that reading.

One more lesson (2026-09-17):
- The sha for the stamp must be taken AFTER PowerPoint is closed. Closing
  PowerPoint at the end of a gate 4 verification saves the file, the bytes
  change, and a sha taken before the verification is void the moment it is
  read. This session's 04ab657b died that way; the real stamp is 03ece0d0.
- The engine forces the chart header's height to 396239 on every page it
  builds, whatever height the master draws (page_intent.py:1146). Making the
  header taller on the master only changes the frame in the editing view; it
  does not change the finished page. A PowerPoint text box does not clip its
  text, so the frame is not a cutting edge.
