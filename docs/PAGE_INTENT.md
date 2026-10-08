# page_intent: the one file a consultant hands over for one page

Owner ruling 2026-09-10. A `page_intent` says what the page concludes, what
shape the argument has, and the content units it is built from. Everything
else (layout, claim ids, footnote, chart payload) is derived by
`engine/page_intent.py` and rendered by `build_page --standalone`; in
Claude Desktop the `render_page` tool does both. YAML, one page per file.

## Fields

| field | required | meaning |
|---|---|---|
| `conclusion` | yes | One sentence, the page title. Figures are written as tokens `{number_id}` so each one prints with its source marker. |
| `argument_shape` | yes | One name from `config/argument_shapes.yaml` (parallel, contrast, causal_chain, ranking, matrix, trend, single_message_with_evidence, sequence). It selects the layout: the layouts whose mapping `shapes` express it, inside the deck type's pool. If more than one layout qualifies, add `layout: <name>` to choose. |
| `units` | yes | The list of content units, in reading order (see below). |
| `scope` | yes | One line: what the figures cover and over what period. Copied to every claim's perimeter, which the claim model and the scope gates require; a page without it is refused at load, before anything is built. |
| `section` | no | the deck section this page belongs to; `refresh_toc` lists sections in order of first appearance, a page without one stays out of the table of contents |
| `headers` | no | `chart:` the header above the chart, `rail:` the header above the insights column, `subhead:` the line under the title on layouts that carry one, `label:` the section label on a statement page. Defaults: the series unit's words plus its unit; "What the data shows"; empty; the section name. |
| `sources` | no | Map of source key to `{label, url}` or `{label, kind: model}` or `{label, kind: document}`. A label is at most three words (organisation and year: "DWDG study 2026", "KED Global"); the footnote prints the label only and a URL becomes its hyperlink. A unit may name a key that is not listed; it then becomes a document source labelled by the key. |
| `page` | no | Short id used for the output directory and file names. |
| `notes` | no | What a reader has to know to read the page right, each with the spot it is about: a list of `{text, at}` where `at` is `{unit: <unit id>}`, `{row: <row label>}` or `{cell: [row, column]}`. The footnote numbers them 1. 2. 3. under the sources line and the page raises the matching number at that spot. **A raised number on a DWDG page means a note and never a source** (Seb, 2026-10-08). Write one only where a reader who skips it would misread the page: the method behind a figure, the perimeter it covers, a definition, an assumption, a data gap. Never a source. The title takes no note. Numbering follows the page, not the order the notes are typed in. |
| `verbatim` | no | Sentences kept exactly as an outside author wrote them: a list of `{text, source}`. The house-style rules are blanked out over those sentences instead of running on them, and the gate report names each exempt sentence and its attribution, so nothing passes silently. Two refusals guard it: the sentence must actually stand on the page, word for word, and its `source` must be cited by a unit on the page, which is what puts the attribution in the footnote. Use it for a reviewer's own wording the storyline keeps, never to get the page's own prose past a rule. |
| `series` | no | The name of the SET this page belongs to, at most 60 characters in one line ("case studies", "three workstreams"). Pages sharing it keep the layout of the first one, because the repeated layout is what tells the reader the pages are parallel; the page still shrinks 14 to 11pt, and if it does not hold at 11pt it is refused with `page N in series X does not fit the series layout Y` instead of being moved to another layout. Set it only when the consultant said these pages are a set. Pages with NO series name do the opposite: when the layout this page would take is the one the previous slide used, and another candidate holds the page at the same content size, the other candidate is taken. Both rules apply only when the page joins a deck (`append` or `replace`); a page built on its own chooses exactly as it always did. |

## Unit kinds

| kind | fields | becomes |
|---|---|---|
| `series` | `id`, `words` (chart caption), `unit`, `columns` (the category labels along the axis: years for a trend, names for a comparison), `rows` (map of series name to one number per column; one row for a plain comparison, several rows only when they are parts of one total), `source`; optional `parts_of_one_total: true` (segments stack to a real total), `note` (printed under the sources line); `forecast_from` (a column name: from that column on the points are forecast and print in their series colour at 40 percent, the white value labels inside them turn to the text colour, and the chart header's unit line reads "<unit> (forecast from <column>)"; the first column cannot be the start), `line_rows` (row names drawn as a line on the shared value axis, the other rows as columns: the page takes combo_column_line_with_insights, master page 20, one line row, single axis by owner ruling; percentages off); a series unit together with a table unit on a trend or contrast page takes chart_with_table (master page 21: the chart on the left two thirds, the native table in the right third under all table rules, no rail, no text units); chart label fields `decimals` (`auto` | `0` | `1`; auto prints no decimals when every value and total is an integer, otherwise one), `percentages` (`true` | `false`; default on for parts of one total with two or more rows, off for one series, for a comparison and for a construction whose row is named base, range, upper or lower bound, delta, gap or the like), `series_names` (`true` | `false` | `legend`; default beside the first column, the template's placement; `legend` draws swatches and names under the chart). The labels are rewritten after the think-cell fill and read back; the return states each decision | the chart claim |
| `number` | `id`, `head` (bold line in the rail), `words` (the sentence, or a list of sentences rendered as bullets; use `{number_id}` for each figure), `numbers` (map of number id to `{value, unit, words}`), `source`; `head: null` keeps the numbers for the conclusion only | one scalar claim per number; a rail entry when `head` is set |
| `text` | `id`, `head`, `words`, and either `source` (the sentence is a sourced statement, cited in the footnote) or `reads` (the unit whose data the sentence reads) | a rail entry; with `source`, one statement claim |
| `waterfall` | `id`, `words` (chart caption), `unit`, `steps` (ordered list of `{label, value}`: the first and the last are the end columns, the ones between are signed steps; the last `value` may be the word `total`, which think-cell computes as start plus steps), `source`; optional `note`, `decimals`, `colors {ends, up, down}` (theme roles; default from the mapping: end columns tx2, increases accent3, decreases accent6) | one series claim (one row; the end column carries the `e` cell in the .ppttc when it is the total); argument shape `bridge`, layout waterfall_with_insights (master page 19) with the insights rail; at least three steps, `total` only on the last; an end value that differs from start plus steps is kept and the difference is stated in the return |
| `cover` | `id`, `title` (study name, up to 110 characters); optional `subtitle` (genre line, up to 60), `date` (up to 20; default the current month and year), `client` (appended as "... for <client>") | the cover page on cover_title; a cover unit stands alone, no conclusion or argument_shape needed |
| `table` | `id`, `words` (caption), `row_labels` (up to 5), `col_labels` (up to 3), `cells` (one list per row, one entry per column: a fragment or a list of one to four fragments, empty allowed; a fragment may cite a `{number_id}` token, which prints the value with its unit abbreviation and a raised source marker, 2026-09-17; the value prints with its unit abbreviation and no source marker after it, Seb 2026-10-08), `source` (one key, or a list of keys when the table as a whole rests on several); optional `row_sources` (one entry per row: a key, a list of keys, or empty to stand on the table's own), `cell_sources` (the same shape as `cells`, for a cell that cites something its row does not). Every key named this way reaches the footnote, in the order a reader meets it going down the table; nothing is printed beside the row or the cell, because a raised number means a note. `row_header` (header over the row labels, default empty), `note`, `numbered: true` (headers print "1. 2. 3."), `highlight_col: {col, label}` (brand-green frame around that data column with the label as a tag on top), `shade_row` (light-green row), `axis: dots | arrows | gradient` (an axis drawn above the table in place of the green header row, geometry read off the Robotisation reference pages 28, 47 and 13: a grey bar with one brand-green dot per column, one arrow block per column carrying the text of `axis_labels` [one per data column, e.g. year ranges], or a gradient wedge across the columns; the column names print above it in the first emphasis colour; the axis is the page's first body element 455011 EMU under the title and the table starts under it; `axis` excludes `highlight_col` and two-layer headers; a table with an axis never raises its top when the content does not fit, the size drops instead, so the axis stays 455011 under the title), `spans: [{label, from, to}]` (cross-column bars, reference page 13: each span is a row of its own, one line high under the data-row rule, placed after the last data row or after the data row named by an optional `after`; the bar is a rounded rectangle from the left edge of column `from` to the right edge of column `to`, translucent dark-green fill, dashed dark-green outline, bold centred label; `from` and `to` are 1-based data columns with `from <= to`, anything else refuses; spans and `axis` combine; with `axis: dots` a col_labels entry may be `{label, sub}` for a two-line stage name, the row-label column is 1114750 EMU regular, and `band_last_row: true` adds the reference's gradient band under the last row). A text unit with `aside: right` (one per page, needs `head` and `words`, `form` paragraph or bullets) becomes the comment card right of the table (reference page 47: white card 1850554 EMU wide with the reference shadow, a 496620 gutter, the table region narrowed by both; the card runs from the axis top, or the table top without an axis, to the table bottom; the head bold in the first emphasis colour, the body in dk1); docs/AXIS_TABLE_REFERENCE.md | a native PowerPoint table on data_table, geometry from the content |

Fields outside this table (tier, type, row_vocabulary, language, ...) are
ignored and listed back in the tool's return; nothing outside the format
takes effect. From Claude Desktop the file is passed as YAML text - the
tool runs on the consultant's machine and cannot see Desktop's sandbox; a
path works only for a file already on that machine.

A five-way comparison is one row: `columns: [Tesla Optimus, Figure 03, AgiBot A2-W,
AgiBot A2, Unitree G1]`, `rows: {Pack capacity: [2.3, 2.3, 2.0, 0.7, 0.42]}`.

**Chart header and column order** (owner ruling 2026-09-15). The chart
header is two lines in one element: `headers.chart` (or the series words)
as the title, bold at 14 pt, then the unit's abbreviation from
config/unit_names.yaml ("%", "GWh", "MAD bn") at 12 pt regular, right under it. The subhead gates
run on the title line; the bracket rule for units applies to subheads and
rail headers, the chart header carries its unit on the second line instead,
and a bracketed unit typed into `headers.chart` is refused (the refusal
gives the title without it). When a series has no value in the first
column (a null segment after sorting), the return warns that think-cell
prints that series' name beside the first column anyway: a template
setting the .ppttc cannot move, dragged by hand in PowerPoint.
The header's top stays 455011 EMU under the title box; the chart frame's
top is the template's. Category axes sort their columns by value, largest
first (a stacked column by the column total); `order: asc` or `order:
as_given` on the series unit changes that; time axes are never sorted.

**Rail entries have a form** (owner rulings 2026-09-15 and 2026-09-16). On a
chart page the rail entry under a head is indented bullets with a glyph
(`form: bullets`, the default: two to four telegraphic items) or one
paragraph of running text (`form: paragraph`: the list items are joined into
sentences). Bare parallel lines with no glyph and no indent are not a form
and are never produced. Column bodies on a columns page keep one bullet per
item. The rail says what the chart cannot show; the rail-restates-chart check
warns when a rail figure is already a chart label.

**Title length is measured as it prints** (owner ruling 2026-09-15): tokens
are replaced by their house-format values and the text is wrapped at 22 pt
across the title box (82 characters per line, measured on the reference
deck); two lines is the cap, a longer title is refused with the overflow in
characters. The old 160-character count no longer applies.

**One gap under the title** (owner ruling 2026-09-15): on every standalone
layout the first body element (table, chart header, column head, subhead or
the first profile row) starts 455011 EMU under the title box, the way the
table page's reference top does; the page moves the body shapes to get
there and reports it. The chart rail ends at the content frame's right edge
minus the chart side's margin (11662652 EMU), symmetric with the left.

**Bullets.** `words` may be one string or a list of strings; each list item
renders as one bullet. Prefer three or four short bullets per column or rail
entry over one paragraph; capacity is checked per bullet with the renderer's
own line arithmetic before anything is built.

**What a token prints.** The value with its unit as an abbreviation (owner
order 2026-09-16): `share` is a fraction between 0 and 1 and prints with the
percent sign (0.5 prints "50%"; 50 is refused), `Mt` prints "6.48 Mt", `GWh`
"64 GWh", `EUR` / `USD` / `GBP` / `MAD` the currency sign or code with an
automatic M or bn magnitude ("\u20ac3.5M", "$4bn", "MAD 5M"), `EUR_M`, `EUR_bn`,
`USD_M`, `USD_bn`, `MAD_M`, `MAD_bn` a fixed magnitude ("\u20ac1.2bn", "MAD
72.1bn"), `count` and `units` print the bare number. The unit-spelled-out rule
blocks the word forms in any page text. Chart value-label precision (one decimal on the two chart layouts
today) is a think-cell setting on the template chart and is not controlled
by the page_intent. So a count sentence carries its own noun: `{sites} German sites`
prints "2 German sites". The source marker follows the quantity and lands
after the next word, never on a word before the number.

**Layouts.** The generator fills a layout's slots by role, so a layout is
available when the three unit kinds can fill every slot: trend takes
stacked_column_with_insights, or chart_over_cards (master page 22: the stacked
chart full width across the top, two to four headed units as cards under it,
each card a green head bar over two to four bullets; the body holds four
12pt lines, 27 characters a line at four cards, 44 at three, 67 at two; named
by `layout: chart_over_cards`, the stacked page stays the default);
contrast takes column_simple_with_insights;
parallel takes headed_columns (2 to 3 columns, one per unit with a head: the
master draws three) or
main_with_sidebar (headed units in the main body, headless text units in the
sidebar); single_message_with_evidence takes single_text_block (the conclusion as the
statement and exactly one text unit as the body line under it, 2026-09-17:
the placeholder page) or profile_row_stack (two to five units with a head, one per row: the master
draws four rows and the fifth is cloned from the fourth at build time).
Matrix takes data_table: the one table unit becomes a native PowerPoint
table built at render time, not a shape grid. Rows are the row labels, columns
are the column labels plus the label column; the table fills the layout's
body region, left edge on the title; the label column is as wide as its
longest label, the other columns share the rest; each row is as tall as its
longest cell and the leftover height is shared out so the table's bottom edge
lands on the region's; cells anchor at the top. Style is the data_table
mapping's `table_style.content` block (theme colours): header row brand green
with white bold text, optionally numbered; label column bold; data cells
regular; thin grey inner lines, no outer frame; the content size rule picks
the font size (12 unless the table needs 11, or leaves more than 40 percent empty). `highlight_col` draws a
brand-green frame around one data column with its label as a green tag on
top; `shade_row` tints one row light green; neither appears unless asked. A
table page has no rail. Nothing on the page explains how to read the page
(the meta-text rule blocks "read each column", "what we compare" and the
like); an empty slot stays empty. A parallel page written as a table unit
may take data_table too. table_block stays a deck-path layout.
When several fit, the generator picks in that order and says why in
`layout_reason`; `layout:` overrides.

**Rating cells** (owner ruling 2026-09-14, after the rating matrices of the
Robotisation exec sum, pages 24 and 30). A qualitative judgement of an
object against a criterion is a rating cell: the cell value is `strong`,
`partial` or `none` (or `2`, `1`, `0`). It renders as a colour block inset
by the cell margins with no text: strong takes the first emphasis colour
(tx2), partial the third (accent5), none the reference's light grey (bg1 at
95 percent). Never write "yes" / "no" / "high" / "low" as text where a
rating cell is meant. Rating and text cells mix freely, by column or by
cell. A table with rating cells gets a legend row under the header (swatch
plus word, "Strong / Partial / None" by default; `rating_labels: {strong:
"Primary driver", partial: "Limited driver"}` or a list in that order
overrides). Column headers may have two layers: a `col_labels` entry
`{group: "Local mastery of the technology", cols: ["China", "Europe"]}`
puts the group label over its columns on an upper header row; plain
entries stay single-layer. A native table holds up to 8 rows and 8 columns,
subject to the fit check (columns need 900000 EMU each).

**Profile page** (profile_row_stack, owner ruling 2026-09-14, after the use
case pages of the Robotisation deck, page 82). One case, one company or one
deployment written on fixed dimensions is a profile page: 2 to 4 text units
with a head (one per row; the master has four rows, a fifth is refused;
fewer rows remove the unused ones and share the height), argument shape
`single_message_with_evidence`. Each row's label box is tx2 (owner ruling 2026-09-15), or the theme role a
unit names in `label_color: accent6`. A row body's `words` may be plain bullets, or sections:
`- {head: "Benefits", style: check, items: ["Layout speed up 50%",
...]}` and `- {head: "Limitations", style: cross, items: [...]}`; item
types are `bullet` (default), `check` (Wingdings tick in tx2) and `cross`
(x glyph in the template's red); a single item may set its own type as
`{check: "..."}`. Subheads print bold without a bullet. The row height
follows the content.

**Content size** (owner ruling 2026-09-15). The generator picks one body
size for the page: 14 pt by default; 13, then 12, then 11 when the page does
not fit; when 11 does not fit either the page is refused, naming the slot
that overflows and by how much. The return prints the size ("content size:
14pt", or "content size: 12pt (14 and 13 do not fit: slot 'col1_body'
needs 9 lines at 13pt, the box holds 8)"). Whitespace no longer changes the
size; a page whose body elements cover less than half of the body area
(title box bottom to the footer rule) gets one hint line, "page is thin:
the body area is about N percent empty", reported and never blocking.
Title and footnote keep their template sizes. Lines are counted the way
PowerPoint wraps them (owner order 2026-09-16): each paragraph is wrapped by
words at the slot's own text width (shape width minus the text insets, so a
widened slot holds more) at 14.2 characters per inch at 11 pt scaled to the
size; the text measured is what prints, a number reference at its house
value ("50 percent"). Measured on four chart rails against PowerPoint's own
export: the word wrap reproduced 11 of 12 paragraphs exactly and never
under-counted.

**Subheads describe, the title judges** (owner ruling 2026-09-15). The
subhead, the chart header and the rail header name the object and its
dimension in one phrase: "Morocco's automotive platform by capability",
"Demand announced capacity and realistic output 2030". No judgement, no
conclusion, no comma clauses; the subhead-asserts and subhead-clause gates
block them (word list in config/style_rules.md).

**Heights follow the content** (owner ruling 2026-09-15). Profile rows are
as tall as their content (label or body, whichever needs more lines). The
aim is symmetric margins and even gaps, never a filled page: the group
starts 455011 EMU under the title box and may end 455011 EMU above the
footer rule; the leftover height widens the gaps evenly, but a gap never
exceeds half the mean row height, and what is left after that stays at the
bottom (a page with little content is a sparse page). Two to five rows.
The table's bottom edge and the growing boxes' limit use the same 455011
EMU margin above the footer rule. Chart rails and column bodies are as tall as their content, the
bodies of one row of columns aligned to the tallest. Widths are the
template's this round.
On a table page the whole table takes the size. Headers keep theirs unless
the template sizes them explicitly inside the band, in which case they take the page's
content size so the page carries one content size; the page_intent does not
choose sizes. Not yet available, each needing a unit
kind that does not exist: bio_profile and person_grid (person), cover_title
(cover), labeled_row_stack (case numbering), left_rail_menu (case), logo_wall
(logos), process_chain (steps), data_table (table with typed registry columns).

Rules the renderer enforces regardless of this file: every figure in any
sentence is a token, never typed digits; the title carries no closing
punctuation; house style applies to every sentence; the footnote is
assembled from the sources, never written by hand.

## The one example (build/standalone/p_context_test/page_intent.yaml)

```yaml
page: p_context_test
section: context
conclusion: "Europe's production-scrap pool fell from {pool_2023} to {pool_2025} in two years while the country mix held"
argument_shape: trend
scope: "Europe = EU27 + UK + Turkey + Morocco; production scrap from vehicle assembly, 2023 to 2025; model output, not a measured figure"
headers:
  chart: "Scrap production by country in scope (Mt)"
  rail: "What moved, and what held"
sources:
  dwdg_model: {label: "DWDG model", kind: model}
  acea_2025:  {label: "ACEA", url: "https://www.acea.auto/files/Economic_and_Market_Report-Full_year_2025.pdf"}
  ecg_2030:   {label: "ECG/S&P", url: "https://www.ecgassociation.eu/article/?id=604fd233-3117-45a9-a13d-d87ede9fe660"}
units:
  - id: by_country
    kind: series
    words: "Scrap production by country in scope, 2023 to 2025"
    unit: Mt
    parts_of_one_total: true
    columns: [2023, 2024, 2025]
    rows:
      Germany:  [2.12, 1.93, 1.92]
      Spain:    [0.93, 0.85, 0.84]
      Czechia:  [0.76, 0.69, 0.69]
      Slovakia: [0.56, 0.51, 0.51]
      France:   [0.52, 0.47, 0.47]
      Turkiye:  [0.48, 0.45, 0.44]
      Other EU, UK and Morocco: [1.81, 1.65, 1.61]
    source: dwdg_model
    note: "Country shares apply 2025 passenger-car production shares (ACEA) to all vehicle types; order of magnitude, not market share. The last row adds the United Kingdom and Morocco to the EU members not listed"
  - id: pool_drop
    kind: text
    head: "Every country column is thinner in 2025 than in 2023"
    words: "The fall came from vehicle output, and the order of the segments did not change across the three years"
    reads: by_country
  - id: germany
    kind: number
    head: "Germany holds its weight"
    words: "At {de_share} of the 2025 pool, Germany's share is where it stood in 2023, so the largest single market shrank with the total and kept its place inside it"
    numbers:
      de_share: {value: 0.30, unit: share, words: "Germany's share of the 2025 pool"}
    source: dwdg_model
  - id: outlook
    kind: number
    head: "Production forecasts point up, gently"
    words: "Sourced eight-country forecasts add {growth_2030} a year to 2030, so the volume driver turns slightly positive from here"
    numbers:
      growth_2030: {value: 0.0048, unit: share, words: "Eight-country vehicle production growth to 2030, a year"}
    source: ecg_2030
  - id: pool_totals
    kind: number
    head: null
    words: null
    numbers:
      pool_2023: {value: 7.17, unit: Mt, words: "Production scrap pool, 2023"}
      pool_2025: {value: 6.48, unit: Mt, words: "Production scrap pool, 2025"}
    source: dwdg_model
```

## Output directory and return

Every render lands in its own directory under `build/standalone`: the
`page` field names it, otherwise a slug of the conclusion's first six words
(lowercase, hyphens); a name already on disk takes `-2`, `-3`, and the return
prints the directory actually used. The return carries the preview as an
image block (long side 1600 px) beside the text, the audit-class warnings
grouped by gate on one line ("audit-class warnings: 11 (tier-unknown 8,
source-unverified 3)"), and with `open_in_powerpoint: true` the final.pptx is
opened in PowerPoint and remembered by name and path.

## Two ways to make a deck

**The clipboard** (owner order 2026-09-16). PowerPoint moves a slide between
files only through the clipboard (copy object / paste object; its
dictionary has no insert-from-file), so `append: true` and `replace: N` use
it for a few seconds: the tool saves what is on the clipboard (text, a
picture, or a file reference; styling and application-private content are
not kept), shows a macOS notification, pastes, checks that the pasted slide
has the page's shapes (a collision removes the pasted slide and refuses
before saving), and restores the clipboard; the return says what happened.
Previews (render_page, edit_page, refresh_toc, assemble_pages) are PDF
exports rendered to PNG and never touch the clipboard.

**Live** (owner ruling 2026-09-13): `start_deck` creates
`~/Desktop/<deck_name>.pptx` (owner order 2026-09-16: the Desktop, so the
consultant finds it; `out_dir` puts it elsewhere) from the pages' own master, opens it in
PowerPoint and makes it the active deck; every `render_page` with
`append: true` then builds the page as usual (spec, gates, chart fill, the
single-page final on disk for re-runs and diagnosis) and adds it to the END
of that deck: the view moves to the last slide, the slide is pasted, the
deck is saved in place, and the return reports the deck path, the new page
count, this page's number, a per-slide comparison of the existing pages with
the file as it was before (a text edited in PowerPoint is kept and reported,
a lost shape or think-cell object is reported as damage) and the deliverable
QA rerun on the deck. `open_deck` makes an existing deck the active one
(recognised if PowerPoint already has it open). The active deck is addressed
by name and verified by path, never by window index.

**Cover and table of contents.** `start_deck` with `title` (and `subtitle`,
`date`, `client`) builds the cover page at once from a cover unit; without a
title the deck starts empty and a cover unit can be rendered later. Give each
page a `section` and call `refresh_toc`: the table of contents is a native
page on the master's Agenda layout, one numbered line per section in order
of first appearance, inserted after the cover (or first) and refreshed in
place on every call. The deck path's think-cell agenda object is not reused:
its chapter names are a hand act in the think-cell UI (M1 negative probe on
record), so it cannot be generated from the deck's pages.

**Emphasis colours.** One order for every emphasis colour, declared once in
the mapping (`emphasis_order`): tx2, accent1, accent5, accent4, then the other
theme colours. Native table headers, the highlight frame and its tag take the
first; a series unit's `colors` may list categories (roles assigned in that
order) or name roles; `edit_page` colouring defaults the same way; shaded rows
keep lt2. The native table follows the owner's reference page: header row in
the first emphasis colour with white bold centred text, an empty white corner
cell, no borders on any cell, top edge 455011 EMU under the title box, bottom
on the body region.

**Changing a page in the live deck.** `render_page` with `replace: N`
rebuilds the page and swaps it for page N (numbers re-flow, every other
page is verified unchanged); `append` and `replace` exclude each other.
`edit_page` changes the style of a finished page without re-rendering:
`chart_colors` (category label to theme role; roles only, no hex),
`highlight_col` / `shade_row` (as on a table unit), `delete_shape` (by
name; think-cell shapes refused), `content_size` (`pt` any size, `scope`
`page` | `column N` | `column head N` | `column body N` | `row N` | `header
row` | `label column` | `cell rN cM` | `rail` | `rail entry N`; a size outside
the default 11 to 14 pt band is applied and noted; the footer stays 8 pt; the
page is then marked hand-sized, may mix sizes, and the one-size-per-page rule
no longer applies to it), `chart_labels` (`decimals` `auto` | `0` | `1`,
`percentages` `true` | `false`, `series_names` `true` | `false` | `legend`; give
only the keys that change; the page's own series unit supplies the rows, so a
label that matches no value of the intent refuses the edit), `recolor` (writes the page's category colours and forecast tint back onto the chart from its intent after a move in PowerPoint lost them). The deck is saved,
edited, checked by the brand and typography gates on that page, and a miss
rolls the edit back. A series unit may carry `colors: {category: theme
role}` so the chart comes out coloured at build time.

**Collect, then assemble**: render pages without `append`, then
`assemble_pages` merges the finals you name, in the order you give. While a
live deck is active, `assemble_pages` is refused: the live deck is the
deliverable.

## Assembling pages into a deck

`assemble_pages` (MCP) or `python3 engine/assemble_standalone.py --deck-name
<name> <page dir> <page dir> ...` merges finished standalone pages, in the
order given, into `~/Desktop/<name>.pptx` (or `out_dir`; the slide PNGs and
the log stay under `build/decks_standalone/<name>/`). Pages are the
directory names under `build/standalone` that render_page reported; a page
without a final.pptx is refused, and an existing deck is refused unless
`overwrite` is true. The merge is PowerPoint's own copy and paste of whole
slides (think-cell objects survive, one master, the pages' layout set),
slide numbers are set to the final order, source markers inside a page are
page-local and stay. The return lists every page with its layout, the layout
distribution, a note when two consecutive pages share a layout, a per-slide
integrity comparison with the single finals, the deliverable QA (page
numbers, one master, text scan, invisible runs, qa_language, qa_numfmt,
brand per slide) and a `png/` directory with one PowerPoint export per
slide. No cover and no agenda page are generated yet.
