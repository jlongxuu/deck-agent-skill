# Master session B: click-level steps

Expands the B-series backlog (MASTER_SESSION_STEPS.md) for the second
hand session in PowerPoint. Every shape name, slide number and count
below was READ FROM THE CURRENT FILE on 2026-09-04 - nothing from
memory. None of the shapes touched here is think-cell-tagged; the UI
cross-check per shape stays: click it once - if the think-cell frame
highlight or tc toolbar appears, STOP, wrong shape.

File: brand/dwdg/master_all_layouts.pptx (17 slides, sorter positions).
Selection Pane: Home > Arrange > Selection Pane.

## Before anything: backup by hand

    cp brand/dwdg/master_all_layouts.pptx \
       brand/dwdg/master_all_layouts.pptx.bak_$(date +%Y%m%d)b
    shasum -a 256 brand/dwdg/master_all_layouts.pptx.bak_$(date +%Y%m%d)b

Paste the sha into the session log. Do not skip.

## B1 - delete the slide-level Preliminary chip (1 shape)

Why: remove_on_build deletes it on every build; the layout-level tag is
the status carrier. Deleting it in the master retires the per-build
deletion (banked 2026-08-31).

| slide | layout | shape | action |
|---|---|---|---|
| 11 | main_with_sidebar | `slot_status` (chip at X 13.74 cm / Y 0.12 cm, 6.38 x 0.64 cm) | click once in Selection Pane, Delete |

## B2 - recolor the drift runs to theme values (5 slides)

Why: none of these colors is brand canon (owner ruling 2026-09-04):
27251E/1A1A1A are the near-black herd house style Part II rejected;
00C782 appears nowhere in reference material and the vector logo's own
green is 00C25A = theme 00C259.

How to pick the color: Font Color dropdown > THEME COLORS row (the top
row). Hover to confirm the name; never use Standard/Recent colors.
"Theme dark text" below = the near-black swatch in the top row (dk1,
262626); "theme green" = the bright green swatch (00C259).

WHOLE-BOX recolors (select all text in the shape, one color set each -
these boxes are uniformly body text):

| slide | layout | shape(s) | from | set to |
|---|---|---|---|---|
| 8 | headed_columns | `slot_col1_body`, `slot_col2_body`, `slot_col3_body` | 27251E | theme dark text |
| 10 | table_block | `slot_r5_ex` | 27251E | theme dark text |
| 11 | main_with_sidebar | `slot_main` | 1A1A1A | theme dark text |
| 13 | process_chain | `slot_step1_obj` `slot_step1_how` `slot_step2_obj` `slot_step2_how` `slot_step3_obj` `slot_step3_how` `slot_step4_obj` `slot_step4_how` `slot_step5_obj` `slot_step5_how` `slot_premise` (11 boxes) | 27251E | theme dark text |

SELECTIVE recolor (this box is deliberately two-tone - recolor ONLY the
green words, leave the dark text alone):

| slide | layout | shape | what to select | set to |
|---|---|---|---|---|
| 3 | bio_profile | `slot_exp_body` | ONLY the 7 green employer names (DWDG, Tony Blair Institute, Boston Consulting Group, Independent consultant, Altran, Harvard, Telecom Paris) | theme green (00C259) |

## B3 - retire the Trebuchet residue (2 shapes)

Why: A3 ruling - the typeface authority is the theme (Futura Medium
headings / Arial body); Trebuchet is the standard-text typo carried in.

Pick fonts from the TOP of the font list where PowerPoint shows the
theme pair as "(Headings)" and "(Body)" - never type a font name.

| slide | layout | shape | action |
|---|---|---|---|
| 3 | bio_profile | `slot_title` | select ALL text, set font to the "(Headings)" theme entry |
| 9 | single_text_block | `slot_statement` | select ALL text, set font to the "(Body)" theme entry |

## SESSION STATE (re-verified from the live file 2026-09-04, after the pause)

B1 DONE (slot_status gone from every part). B2 DONE at the text-run
level (27251E / 1A1A1A / visible 00C782 all zero); one INVISIBLE
residue remains - an endParaRPr paragraph-end mark in slot_exp_body
(pos 3) still carries 00C782; the UI cannot reach it, it renders
nothing. B3 DONE for the two named shapes; residues live in layers the
UI cannot click: complex-script (cs) font tags on the pos-8 column
heads, a bullet-font tag on the pos-7 title - all inert for Latin
rendering. Owner decides whether the machine strips the inert residues
under the programmatic-master-edit gates, or they stay documented.

WARNING - NO BACKUP EXISTS FOR TODAY'S EDITS (newest .bak is
2026-09-02 footerfix). Before B4, run the step-0 backup NOW so the
B1-B3 state has a rollback.

## B4 - strip the explicit 20pt off three titles (CORRECTED 2026-09-04)

Correction on record: the first issue of this table labeled pos 16
"gantt_timeline" and pos 1 "cover_title". The SLIDE NUMBERS and the
sz=2000 readings were real reads and are correct; the LAYOUT-NAME
column was filled by association instead of being read from
layouts.yaml - the error the owner caught. Every cell below is now a
live read (slide position from sldIdLst order, name from layouts.yaml,
sz re-verified on the post-B1-B3 file).

Why: template authority is titleStyle 22pt (verified in the official
potx AND our master, both sz=2200), inherited by every content layout;
these three pages carry the only hand-typed sz=2000 overrides.

Machine-verified: the three titles carry NO slide-level geometry and NO
run formatting beyond size + en-GB - "Clear All Formatting" loses
nothing deliberate. Do NOT use Home > Reset.

| slide pos | layout (layouts.yaml) | shape | verified now | action |
|---|---|---|---|---|
| 1 | stacked_column_with_insights | `slot_title` | sz=2000 x1 | select ALL text > Home > Clear All Formatting > size box must read 22 |
| 16 | column_simple_with_insights | `slot_title` | sz=2000 x1 | same |
| 17 | data_table | `slot_title` | sz=2000 x1 | same |

(For orientation: gantt_timeline is pos 4, cover_title is pos 6 -
neither is touched by B4.)

If the size box shows anything other than 22 after clearing, stop and
report.

## B3-REVERT - pos 3 bio title back to titleStyle inheritance (RULED 2026-09-04: titles are Trebuchet, per titleStyle)

The owner ruled the fork: titles verify against titleStyle (Trebuchet
MS 22 - the official potx writes it there explicitly, agreeing with the
house-style sentence; two independent sources). The earlier B3 step
moved this one title to Futura - revert it:

| slide pos | layout | shape | action |
|---|---|---|---|
| 3 | bio_profile | `slot_title` | select ALL text > Home > Clear All Formatting > the font box must now read Trebuchet MS, size 22 (titleStyle inheritance) |

(slide 9 slot_statement stays as done - it is a BODY shape, Arial is
correct there.)

## Inert residues - RULED 2026-09-04: leave them, on record

The endParaRPr 00C782 (pos 3), the cs font tags (pos 8 heads), the
buFont Trebuchet (pos 7 title): not rendered, not reachable by the UI,
template-inherent (outside pipeline jurisdiction). No action. If
qa_brand's future block-mode ever false-hits on them, that is the day
to revisit.

## SUPERSEDED SECTION - kept for the session log
### (was) OPEN RULING surfaced by the re-verification - title typeface

The official potx's OWN slideMaster sets titleStyle lvl1 latin =
"Trebuchet MS" (so does ours - copied faithfully). The house standard
sentence "Titles: Trebuchet MS, size 22" is literally implemented
there: titles that inherit render TREBUCHET 22, not the theme major
font (Futura). The A3 ruling read the theme as the typeface authority
without seeing this override layer - and the B3 edit on pos 3 has
already moved the bio title from official-design Trebuchet to Futura.
The owner must rule: titles = Trebuchet (per titleStyle, official) or
Futura (per theme major)? The ruling decides whether the B3 pos-3 edit
stands or reverts, and how qa_brand judges title faces.

## Session checkpoint - the 22pt clearance eyeball (2 minutes, in-session)

The Arial-calibrated estimator cannot price Futura titles honestly, and
it claims existing 3-line 20pt titles already crowd the header line at
1.31in while those pages shipped fine - so the model over-warns on
titles. The honest check is your eye, while you are already in
PowerPoint: on slide 8 (headed_columns - column heads sit right below
the title band), temporarily paste this 150-char title into slot_title
at the now-inherited 22pt:

    BCM handles X Mt of scrap across N countries for EUR Xbn in
    revenue. We will test what the exclusive position inside customer
    plants is worth

Look at the gap to the column headers below. Then Undo (Cmd+Z). If it
crowds, say so in the session log - the fix would be title-length
discipline at write_spec, not a font ruling.

## After the session, in order (the four gates + follow-ups)

1. PowerPoint: close the file properly (no dialogs, no save prompt on
   reopen) - the hard acceptance gate for master edits.
2. Terminal: `python3 engine/split_layouts.py` (regenerate layouts/).
3. `python3 qa/qa_mapping_sync.py` - MUST FAIL exactly once: the
   main_with_sidebar `remove_on_build: slot_status` entry now names a
   deleted shape. That failure is the prompt for step 4.
4. Mapping edit (machine does it on your word): withdraw the
   slot_status remove_on_build entry (B1 retired it), comment the
   withdrawal like the five 2026-09-02 precedents. Re-run
   qa_mapping_sync - PASS.
5. Full selftest suite + one acceptance-page rebuild (title should now
   ship at 22pt inherited; typography gate is indifferent - titles are
   their own band).
6. Session log: backup sha, per-item done marks, the checkpoint verdict.
