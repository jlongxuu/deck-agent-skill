# DWDG house style, official

Transcribed verbatim from `Do Well Do Good - presentation Oct 2023 v5.pptx`,
pages 3 to 5 (25-page template and sample deck, canvas 13.33 x 7.5 in), on
2026-08-26. Extraction was mechanical, from the slide XML with run formatting
preserved; nothing is paraphrased, summarised or added. Where the source is
ambiguous, the ambiguity is marked `AMBIGUITY` and left unresolved.

This file quotes its source, so it keeps the source's own characters (curly
apostrophes, the arrow in "text boxes > they are not formatted"). It is exempt
from the repository's ASCII scan for exactly that reason: normalising the
quotes would break the "verbatim" contract.

Status: this is the company's official standard. Where it conflicts with rules
this project derived on its own, the standard wins (owner ruling, 2026-08-26).
The gap analysis lives in `docs/dwdg_house_style_gap.md`.

The file has three parts. Part I is the verbatim transcription and is never
edited except to attach resolution pointers to its ambiguity notes. Part II
compares the standard against measured practice in four DWDG decks. Part III
holds the rulings adopted for this project, each marked as ruling or as
data-derived, never as standard text.

# Part I. The standard, verbatim

---

## 1. Writing (page 3)

The page title is itself the first rule:

> 1 slide = 1 idea, the idea is written into the title. Write short sentences,
> easy to understand. Data should appear clearly to support the idea

Body, right column, headed **Go straight to the main idea:**

> - Write short sentences, easy to understand (subject + verb + subject
>   complement)
> - On the slide, put facts that support the title
> - Data should appear clearly to support the idea
> - Sources are into the footnote¹
> - Avoid using subtitles
> - Don’t hesitate to use font size 14 or even 16
> - We use American English
>   - We write program and not programme
>   - For numbers, we use the “.” for decimals, and we use spaces between
>     thousands

Left column, above the example chart:

> Facts that support the idea
> Unit in light grey

(The first line is bold #00251D, the second is the accent light grey. The
example chart's own annotation pattern: title bold, unit in light grey under
it.)

Bottom-right note:

> You can also display the guides to help you

Footnote of the page itself, demonstrating the sources format:

> Source : 1. ShARE template

AMBIGUITY (a): "Don’t hesitate to use font size 14 or even 16" sits against
page 4's "Default text size is 12". Both are transcribed as written; the
source does not say when 12 yields to 14 or 16. RESOLVED by practice data,
Part II item 2 and Part III rule A1.

AMBIGUITY (b): "Avoid using subtitles" sits against page 4 defining a format
for "Subtitles and secondary titles". The source both discourages subtitles
and specifies how to format them. RESOLVED by owner ruling, Part III rule A7.

---

## 2. Text, bullets, colors (page 4)

### Fonts

> - Core text: Arial, strong grey #262626
> - Titles: Trebuchet MS - size 22, green #00C259
> - Subtitles and secondary titles: Arial, strong grey #262626
> - Graph titles: Arial - strong grey #262626, bold and italic, centered
> - Graph units: Arial - light grey #6C6C6C, below title, centered
> - Quotes: Arial - light grey #6C6C6C, italic, right-align

### Text size

> - Default text size is 12. It cannot be less than 10 and can not be more
>   than 16.
> - Title size is 22 and it cannot change, except for title-only slides
> - Source size should be 8
> - Core text size must be the same within a slide

### Bullets

> - Use 2 levels of bullets preferably
>   - This one being the second
> - Respect the bulleting format
> - Respect the indent (space organization of the bullets) and use the ruler

### To carry on format

> - Don’t insert text boxes > they are not formatted
> - Copy/paste a template text box from a new slide
> - Please note that you cannot group an original template text box, hence we
>   recommend copy/pasting them if you want to group them

### Color palette

Swatches with their descriptions, in the source's own layout order (swatch
hex, then the description text placed beside it):

| Swatch | Description as written |
|---|---|
| #00C259 | Boxes background / Main chart colours (bar and lines) / Colour of the bullet points |
| #008F43 | (see AMBIGUITY c) |
| #D3F2E1 | For call-out boxes, tertiary background boxes (comment boxes), charts / Secondary boxes background / Secondary chart colors (bar and lines) |
| #CFFFE2 | (see AMBIGUITY c) |
| #262626 | For most text (message, content, source,..) |
| #6C6C6C | (no description of its own beside it; page 4 fonts section calls it light grey for graph units and quotes) |
| #2683C6 | Other chart colors when you have more than three series |
| #75B6E5 | (grouped under the same description, see AMBIGUITY d) |
| #FFC000 | (see AMBIGUITY e) |
| #FFC000 | (duplicate, see AMBIGUITY e) |

AMBIGUITY (c): the description block beside #00C259/#008F43 is one text shape
holding three lines (boxes background, main chart colours, bullet colour), and
the block beside #D3F2E1/#CFFFE2 is one shape holding three lines. The source
does not say which line belongs to which of the two swatches in each pair.
RESOLVED by template geometry: the page's brace shapes bind descriptions to
swatches. The brace at y=2.46-3.83 binds the second block to #D3F2E1 and
#CFFFE2; the first block, sitting at y=1.65 above any brace, belongs to
#00C259 and #008F43. Part II item 6.

AMBIGUITY (d): "Other chart colors when you have more than three series" is
one description sitting beside four swatches (#2683C6, #75B6E5, and the two
#FFC000). Whether it governs two of them or all four is not stated. RESOLVED
by template geometry: the brace at y=5.13-6.68 covers all four swatches, so
the description governs all four. Not a typo.

AMBIGUITY (e): #FFC000 appears twice, as two separate swatches with identical
values. Either a duplicate or a placeholder for a colour that was never
filled in. Transcribed as found. RESOLVED as a template typo, not a standard
ambiguity: the two swatches carry different actual fills. The upper one fills
FFC000 as labelled; the lower one fills BF9000, a dark gold, so its label is
wrong. The #75B6E5 label is also off by a shade: its swatch fills 73B5E4.
Part II item 6 records what practice does with these colours.

---

## 3. Charts (page 5)

> **Preserve chart readability: it has to be lean, remove everything which is
> not necessary:**
> - Remove grid, remove axis when possible
> - Don’t put too much axis labels
> - For titles, we use Arial size 12, bold, centered
> - Chart units are below chart title, size 12, italic, light grey # 6C6C6C,
>   centered
> - Do not hesitate to use waterfall charts when appropriate
>
> **Ensure font and size are the right ones:**
> - If the chart is half page, the font should be 10 and 12 for the title, if
>   full page the font should be 12 and 14 for the title
> - If you put a total or an average on a graph, use a different color to
>   highlight it
> - Labelled bar charts should be horizontal, for better readability. Avoid
>   putting vertical labels / text
>
> **Ensure number format is correct:**
> - Add data on your bar or add markers on a line chart
> - Respect local number format: decimal point is a period (full stop) in the
>   US and the UK, and it is a comma in many non-English speaking countries
> - Please use a space to separate the 1000s, to avoid any misunderstanding
> - Put the same number of decimals, and the relevant one, depending on your
>   data accuracy
> - Rank your data (when appropriate)
> - If you compare 2 charts with same units, put them at the same scale. Or
>   even better, on the same graph

The right half of the page is a worked example, annotated:

> Cumulated result of company A
> USD M

(title bold, unit beneath it in the accent light grey; legend entries
Americas / Asia-Pacific / EMEA.)

AMBIGUITY (f): "For titles, we use Arial size 12, bold, centered" sits against
"if full page the font should be 12 and 14 for the title" on the same page.
Whether 12 is the general title size or the half-page title size, and whether
"the font should be 10 and 12 for the title" means body 10 with title 12, is
not stated in words; the parallel structure suggests body/title pairs but the
source does not say so. RESOLVED by practice data: the pairing reading holds.
Part II item 5 and Part III rule A2.

AMBIGUITY (g): "Add data on your bar or add markers on a line chart" is listed
under "Ensure number format is correct" although it concerns chart marks, not
number format. Transcribed where it appears. RESOLVED as an editorial misfiling
in the source: the rule is real and belongs with the chart-mark rules; only
its heading is wrong. It is treated as a chart rule (owner ruling).

---

# Part II. Practice, measured

Method: four decks from `~/Downloads/dwdg-slide-samples/`, 209 delivered pages
(Critical Materials 18, Robotisation 161 of 211 with 50 hidden excluded, SMR 6,
the template deck itself 24). Off-canvas elements excluded. Theme colour
references resolved through each slide's own layout-master-theme chain, because
the template file carries the stock Office theme beside the DWDG one and
resolving against the wrong one mislabels every swatch. Raw data: `docs/dwdg_house_style_data.json`.

Verdict vocabulary: **aligned** (practice follows the standard), **practice
looser** (the standard stands, hand-built pages drift from it), **standard
wrong** (the standard's text is defective and practice or geometry corrects
it).

**1. Title size 22.** All three real decks inherit `title=22, body=12` from
their slide masters, so the mass of title text with no explicit size is 22.
Explicit deviations total 96 characters of 20pt. **Aligned.**

**2. Body size.** Explicit body text is dominated by 12 (Robotisation: 112.6k
characters at 12 against 25.4k at 11 and 4.3k at 14). Split by layout, the
pattern is exact: all 53 case-study pages are 12-dominated, as are flow,
matrix, table and every chart layout; 5 of 9 statement pages are dominated by
16+, and the other 14+-dominated pages are section openers. **Aligned**, and
the split answers AMBIGUITY (a): 14 and 16 belong to sparse single-assertion
pages, which is also what the template deck's own sample pages are, which is
why its own bullets sit at 14. Below-floor sizes exist (6.9k characters at 9pt,
197 at 7pt): **practice looser**, floor stands. 11pt is legal (the floor
is 10) but off-default.

**3. Source size 8.** Robotisation explicit source text: 1 628 characters at
8pt dominant. Small deviations (49 characters at 14 in Critical Materials).
**Aligned.**

**4. Labelled bar orientation.** Native charts with data labels across the
decks: 16 horizontal against 19 vertical. Practice violates the rule about
half the time. **Practice looser**; the rule is kept; a generator has no
reason to copy hand-built drift.

**5. Chart font pairing.** Text sitting directly above chart hulls: beside
half-page charts the sizes found are 10 and 12 (five and eight instances);
beside full-page charts, 12 and 14. This supports reading the standard's
"10 and 12" / "12 and 14" as body/title pairs: half page 10 body 12 title,
full page 12 body 14 title. Full-page sample is 2 charts; flagged, adopted
anyway as the only reading with any evidence. Resolves AMBIGUITY (f).

**6. The palette.** The machine-readable authority is the DWDG theme
(`theme2.xml` in the template file), not the swatch page:

    dk1  262626   text            accent3  CFFFE2  secondary boxes/charts
    dk2  00C259   titles, boxes   accent4  2683C6  4th+ series
    lt2  D3F2E1   tertiary boxes  accent5  FFC000  4th+ series
    accent1 008F43 main charts    accent6  6C6C6C  light grey

All seven theme-bound swatches on the palette page match their labels through
this theme. The two hardcoded swatches do not (labelled #FFC000 filling
BF9000; labelled #75B6E5 filling 73B5E4), and practice settles their status:
75B6E5 is used zero times across all four decks, BF9000 zero times beyond the
swatch itself. **Standard wrong** on those two labels; the palette is taken
from the theme. Practice drift recorded in item 7.

**7. Colour drift, recorded and not adopted.** Practice contains colours the
standard does not list: 64D284 (87 fills in Robotisation, an unofficial
mid-green), 2582C6 (3.6k characters of text colour, one digit off the
standard's 2683C6), improvised series colours (C19100, 9DB1CF, C30C3E,
D6D7D9), and a herd of near-black text colours (27251E, 000000, 141413,
333333, 4C4C4C: together roughly 50k characters against 69k at the standard
262626). **Practice looser.** None of it is adopted: these are the marks of
hand work under deadline, and a generator does not need the standard's
tolerances, so it holds the standard exactly.

**8. Number format in practice.** Not measured this round; the rendered-number
formats in the decks were not extracted. The rule is adopted from the
standard's text alone (Part III, A4).

**9. Subtitles.** What the standard's word covers, measured. The dominant
subtitle object in the decks is a full-width one-line strip directly under the
title, defined in the layouts at x=0.62 y=1.24 w=12.16 h=0.23 and inherited
identically by 72 delivered Robotisation pages, with ten more explicit
same-position variants. By position and cross-page constancy that is template
decoration. Column headers are a different object: half-width, one per content
column, tracking the column's own x and width. The distinction carries rule
A7.

---

# Part III. Rulings for this project

Owner rulings of 2026-08-26, recorded here so nothing below reads as standard
text. A-numbers are citable the way F, D and N numbers are.

**A1. Body size by layout kind (data-derived rule).** Structured layouts
(anything with a repeated unit, a chart, a table, a stack) set body text at
12. Statement pages, one assertion and nothing else, may use 14 or 16. This
is the measured meaning of the standard's page 3 invitation. Bounds 10..16
and same-size-within-a-slide apply as written.

**A2. Chart font pairing (data-derived rule).** Half-page chart: body 10,
title 12. Full-page chart: body 12, title 14. Full-page evidence is two
charts; the pairing is adopted with that caveat on record.

**A3. Title 22, source 8.** As written, enforced as checks when the font-size
QA lands. Typeface QA verifies against the theme, not against the standard's
text: the standard names Trebuchet MS for titles, but all three delivered
decks carry Futura Medium as the theme major font, and the ruling for
standard-versus-practice typos (A5) applies here the same way.

[A3 TYPEFACE HALF CORRECTED 2026-09-04 (owner ruling): the official
potx slideMaster's titleStyle lvl1 sets latin "Trebuchet MS" explicitly
- an override layer the A3 analysis did not read; the theme major font
(Futura) never governs titles because titleStyle overrides it exactly
where titles inherit. The standard's sentence and the template's
titleStyle are two independent sources that AGREE, so A5's typo logic
does not apply: titles verify against titleStyle (Trebuchet 22), body
text against bodyStyle/theme minor (Arial). The correction reason is
"the titleStyle layer was unseen", not a flaw in A3's theme-first
method - for every band without a txStyles override the theme remains
the authority. The size half of A3 (22 / 8) stands unchanged.]

**A4. Number format.** Decimal point is a period; thousands are separated by
spaces; the default is the house format and a non-English deck switches the
decimal to a comma per the standard's own local-format sentence. Standard
text, adopted verbatim.

**A5. The palette comes from the theme.** `palette.yaml` is generated from
the DWDG theme part, never transcribed from the swatch page. The two
mislabelled swatch colours (73B5E4, BF9000) are excluded: their labels are
wrong and practice uses neither.

**A6. Labelled bar charts are horizontal.** Standard kept despite practice
splitting half and half; the generator follows the standard, not the drift.

**A7. Subtitles (owner ruling, not standard text).** The generator does not
produce decorative subtitles: the full-width strip under the title is never
emitted, and no layout in the library reserves a slot for it. A consultant who
wants one adds it by hand in PowerPoint. Column headers are not subtitles:
`slot_left_header` and `slot_right_header` are per-column structure, they
track their columns' geometry, and they stay. Basis: the standard's "Avoid
using subtitles" (page 3) plus the owner's judgement that a generated page
needs no decorative layer.

Provenance note, so nobody "fixes" the template: `slot_left_header` is cloned
from a placeholder PowerPoint types as `subTitle` (the BCM template's
"Subtitle 29"), and that is fine. The placeholder type is where the shape came
from; what it is on the page is a column header. Do not delete or retype it on
sight of the placeholder name.

**A8. Text boxes and the build mode.** The standard's "Don't insert text
boxes" forbids inserting unformatted boxes, and states its reason in the same
line: "they are not formatted". The pipeline's postprocess pass and any future
build mode (D7) clone formatting from template elements, which satisfies the
reason while technically creating shapes. No conflict; recorded so it is not
rediscovered as one.

**A9. Chart-mark rule reclassified (editorial).** "Add data on your bar or add
markers on a line chart" is treated as a chart-mark rule; its placement under
the number-format heading on page 5 is a misfiling in the source.
