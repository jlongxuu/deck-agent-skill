# Plan: footer backfill on the 'Title and Content' layout (TODO 11)

Owner-ruled 2026-09-02 (backfill); THIS IS A PLAN - nothing executed
until the owner has read it. All coordinates read from the current
master on 2026-09-02.

## Sweep result (by class, all 7 distinct layouts under the 17 pages)

| layout | dwdg mark | copyright | page number | used by |
|---|---|---|---|---|
| Title and subtitle | yes | yes | yes | 10 pages (1,7,8,10,11,12,13,15,16,17) |
| Title only | yes | yes | yes | bio_profile (3), logo_wall (14) |
| Title | yes | yes | yes | left_rail_menu (2) |
| Contrast 4 | yes | yes | yes | single_text_block (9) |
| Agenda | yes | yes | yes | tc_agenda_object (5) |
| **Title and Content** | **NO** | **NO** | yes | **gantt_timeline (4)** |
| Cover | no | no | no | cover_title (6) - BY DESIGN (the cover exemption family; confirm) |

One deficient layout: 'Title and Content'. The Cover row is flagged for
the owner's confirmation, not proposed for change - the cover carries no
footer anywhere in the source decks (same family as its page-number
exemption).

## Source elements (from the 'Title and subtitle' layout)

- `Graphic 14` - the dwdg mark, a PICTURE. X 1.55 cm / Y 18.13 cm,
  1.37 x 0.57 cm.
- `ZoneTexte 30` - the copyright line, text box, reads
  "(c)2026 Do Well Do Good", 8pt family. X 27.53 cm / Y 18.25 cm,
  3.43 x 0.34 cm.

## Method: HAND copy-paste in Slide Master view (recommended), not code

Reason: the dwdg mark is a PICTURE - copying it programmatically means
cloning an image relationship across layout parts, which is exactly the
dangling-r:id class that corrupted the master on 2026-09-02 (the
footnote-hyperlink incident). PowerPoint's own copy-paste manages the
relationship correctly and costs under a minute.

VERIFIED 2026-09-02 (post-execution): the hand paste carried the image
relationship intact - gate 1's extended dangling-r:id scan (slide,
slideLayout AND slideMaster parts) returned master CLEAN. "Let
PowerPoint manage the rels by pasting by hand" is now a verified
conclusion, not a hypothesis; reuse it for any future cross-part
picture move. Known harmless effect: PowerPoint renamed the pasted
picture (Graphic 14 -> Graphic 6); layout furniture is located by
position and type, never by name, so nothing consumes the name.

Click steps:

1. Backup first (the standing rule):
   cp brand/dwdg/master_all_layouts.pptx \
      brand/dwdg/master_all_layouts.pptx.bak_footerfix
   shasum -a 256 brand/dwdg/master_all_layouts.pptx.bak_footerfix
2. Open the master file. View > Slide Master. In the left rail, click
   the layout named 'Title and subtitle' (the one under which most
   content pages hang).
3. Home > Arrange > Selection Pane. Ctrl/Cmd-click `Graphic 14` and
   `ZoneTexte 30`. Copy.
4. In the left rail, click the layout named 'Title and Content' (the
   gantt page's layout). Paste. PowerPoint pastes at the source
   coordinates on same-size layouts - verify in Size & Position:
   mark X 1.55 / Y 18.13 cm, copyright X 27.53 / Y 18.25 cm. If they
   landed elsewhere, type those numbers (ordinary shapes, numeric
   fields legal).
5. Close Master view, save, close.

## The four gates after the edit

1. Backup + sha: step 1 above (done before the edit).
2. Machine scans (mine): dangling-r:id sweep over every slide AND
   layout part; zero is the pass line.
3. Full re-split: python3 engine/split_layouts.py - 17 ok lines,
   verified against the master (file-level, not output-level).
4. PowerPoint open verification: the master itself, then all 17
   layouts/*.pptx - open, NO dialog of any kind, close without saving.
   (This round is a structural layout change, so the full 17-file walk
   applies.)

No mapping change rides with this: both elements are layout furniture,
not slots; no pipeline pass touches them.
