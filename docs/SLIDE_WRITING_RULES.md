# Writing rules for DWDG slides

For anyone writing page text for the DWDG renderer, including a Claude that
has never seen this system. Every rule below is enforced by a gate: a
**block** means the page is refused and nothing is produced; a **warn** means
the page builds and the message is returned to you. Source of truth:
config/style_rules.md and the title gates in engine/gates.py.

## Blocks

**Every figure cites its source.** A number typed as digits or as a number
word (a third, half, double) with no source behind it is refused. Write the
figure as a token that points at a sourced number.
Bad: `The pool fell to 6.48 Mt.`  Good: `The pool fell to {pool_2025}.`

**A value is only ever a number the material states.** A quantity the
material gives in words (mid-four-digit, low hundreds, several thousand)
stays in words, unconverted; no machine can catch a plausible invented
figure, so this one is entirely on you.
Bad: `a fleet of {fleet}` with fleet = 5000 for "mid-four-digit"
Good: `a mid-four-digit fleet by 2035`

**Say what a thing is. Never "X, not Y", "rather than", "instead of".**
Bad: `Robots run for hours, not shifts.`  Good: `Robots run for hours per charge.`

**No vague quantifiers.** significant, substantial, considerable, robust,
various, a number of, far above, well below, vast majority and their kin are
refused. Give the figure or leave the comparison off the page.
Bad: `The pool has grown significantly.`  Good: `The pool fell from {a} to {b}.`

**No dashes.** No em dash, no en dash. Use a comma, a colon, or two sentences.
Bad: `Germany dominates the pool — 30 percent of the total.`
Good: `Germany dominates the pool, at 30 percent of the total.`

**Open with the finding.** No "in summary", "overall", "ultimately", "it is
worth noting", "the key takeaway", "this highlights" at the start of a sentence.
Bad: `Ultimately, the key takeaway is that Germany leads.`  Good: `Germany leads.`

**No dangling quantifier.** "as roughly", "of about", "at around" with nothing
after it is the stump of a deleted figure; rewrite the sentence.
Bad: `stated as roughly and with the volume undisclosed`
Good: `whose volume assumption is undisclosed`

**No invented acronyms.** Expand on first use; if a term is long, use fewer words.
No machine can check this one; it is on you.
Bad: `The PIR-PCR conversion ratio (PPCR) holds at 1.4.`
Good: `The ratio of production scrap to end-of-life scrap holds at 1.4.`

**Write for an intelligent reader outside the industry who reads once.** No
machine can check this one either; it is on you.
Bad: `Structural PIR scarcity underwrites the merchant spread.`
Good: `BCM sells clean scrap at a premium because mills cannot get it elsewhere.`

**Source labels are at most three words.** The organisation and a year; a
URL becomes the hyperlink. Description never reaches the page.
Bad: `DWDG Robots and Batteries study, 2026, section 3.1: power budget`
Good: `DWDG study 2026`, `KED Global`, `ACEA 2025`

**A share is a fraction.** `unit: share` takes 0 to 1 and prints with the
percent sign: 0.5 prints "50%"; 50 is refused.

**Title rules.** One sentence, the page's conclusion, at most 160 characters
including the printed figures. No closing full stop, exclamation or colon.
No status words in the title: draft, preliminary, placeholder, test page, WIP,
internal only, do not distribute, not a deliverable, acceptance page,
mechanism check.
Bad: `Preliminary: the pool fell from {a} to {b}.`  Good: `The pool fell from {a} to {b}`

**A figure printed in the title is spent.** No body sentence prints the same
figure again; a body line may still cite the same source without the number.
Bad (body, when the title already shows {pool_2025}): `The pool stands at {pool_2025}.`
Good: `Every country column is thinner in 2025 than in 2023.`

## Reported, not blocked, on a standalone page

**Every rail entry cites something.** A head-and-sentence entry either carries a
figure token or reads a named unit or source. Inside a deck this refuses a
client page; on a standalone page it comes back as a warning and the page
still builds. Write it right anyway: an uncited sentence has no footnote.

## Warnings you will see most

**Two hedges in a row** (`could potentially`): keep one.
**Chains of five or more nouns** (`production scrap pool volume forecast
accuracy`): break with a verb or a preposition.
**Nominalisations** (`the implementation of the model`): use the verb.

**Columns that repeat the same set of labels are a matrix.** When every
column reads Scope / Approach / Trade-off (or any fixed set) in the same order,
the page is a table: use `argument_shape: matrix` and one `table` unit, with
the labels written once as `row_labels` and the columns as `col_labels`.
Bad: three columns each starting "Scope: ...", "DWDG approach: ...", "Trade-off: ..."
Good: `row_labels: [Scope, DWDG approach, Trade-off]`, `col_labels: [Build, Partner, Supply]`
Each cell holds one to four telegraphic fragments (see Telegraphic style);
the table is a native PowerPoint table sized from the content, so the row
height follows the longest cell.

**No sentence on the page explains how to read the page.** The reader sees
the table, the chart and the headers. "Read each column as a route", "What we
compare", "This page shows", "As shown in the table" carry no finding and are
blocked (rule meta-text). A slot with nothing to say stays empty; a table
page has no rail, and the header over the row labels stays empty unless
`row_header` is set.

## Emphasis colours

Emphasis colours come in one fixed order, set by the brand owner: **tx2**
(the brand green), then **accent1**, **accent5**, **accent4**, then the other
theme colours. Table headers and highlight frames take the first; when you
colour a chart by category, name theme roles in that order or list the
categories and let the order assign them. Never write a hex value.

## Telegraphic style

Table cells, column bullets and row labels are fragments: drop the subject,
drop the articles, no closing punctuation, one to four fragments per cell or
entry. A full sentence belongs to the conclusion and to the right-hand rail of
a chart page only.

Good: `Automotive quality systems` / `Beat a qualified supplier` /
`Low to moderate` / `Bosch, June 2026`
Bad: `DWDG audits Google's in-house robotics assets and writes the build plan with engineers`

Write the fragment by deleting words from the sentence, never by adding a
meaning the sentence did not carry: "Google carries the hardware cost and the
schedule risk, and it keeps the margin" becomes `Hardware cost and schedule
risk` / `Keeps the margin`.

## What the page IS, before what it looks like

A brief says "five boxes, each with the same three lines". That is a shape,
and the shape is the last thing to settle. Read what the content is first:
**N objects compared on the same M attributes is a table**, whatever the
brief drew. Five trade agreements against what each one opens and what it
depends on is a table of five rows and two columns, not five boxes.

So: when the content has that shape, propose data_table first and say why in
one sentence. Then do as the brief says if the brief or the consultant still
wants boxes or rows. The rule is about the order, not about overruling
anyone: propose, then follow. Never go straight to boxes without saying what
the content is.

## A raised number means a note, never a source (Seb, 2026-10-08)

The footnote lists the page's sources, separated by semicolons, in the order
a reader meets them on the page. **They are not numbered**, and nothing on
the page carries a raised number pointing at one. That holds everywhere: a
text unit, a table row label, a table cell, and a figure brought in by a
`{number}` token. The figure prints and stops.

A raised number on a DWDG page means one thing: **a note**. Notes are
numbered 1. 2. 3. in the footnote, under the sources line, and the page
raises the matching number at the spot the note is about.

Write a note only where a reader who skips it would **misread the page**:

- the algorithm or method behind a figure,
- the perimeter a figure covers, and what it leaves out,
- a definition the reader cannot be assumed to share,
- an assumption the page rests on,
- a gap in the data and what stands in its place.

A note is never a place to put a source. "Figures from the 2026 annual
report" is a source and belongs in the sources line. If the page reads
correctly without the note, cut the note.

In the page_intent a note is a top-level entry with the spot it is about:

```yaml
notes:
  - text: Capacity is nameplate, and no plant has run a full year.
    at: {unit: cells}
  - text: The ban covers black mass only; refined salts stay tradeable.
    at: {row: Scrap access}
```

`at` names a unit, a table row label, or a table cell `[row, column]`. The
page title takes no note. The numbering follows the page, not the order the
notes were typed in.

## Nothing goes on the page that its source does not carry

Every sentence on a page is carried by the source it cites. If you already
know a sentence has no source behind it, or that the source it hangs on does
not say that, fix it or cut it **before** the page is built. Building it and
meaning to come back is not a plan; it is how an unsupported sentence reaches
a client, because the round that was going to fix it is the round that never
comes.

A word in the TITLE with no evidence behind it is the same failure, and it
costs more: the title is the page's claim. Change the title. A changed title
changes the plan, so propose the plan again and have the consultant confirm
it before the page is rebuilt.

On 2026-10-08 a page was built whose title named a mineral the page carried
no evidence for, with one bullet hanging on a source that did not make that
claim; both were known at the time and left for "the last round". That is the
case this rule closes.

## The brief's "data to collect" is a delivery list

Every item the brief lists under data to collect is reported back, one by
one, in the answer that delivers the page: found, with the source; or not
found, written n.d., with what was searched. An item that is simply absent
from the answer is the failure the brief was trying to prevent. On the
phosphate page the brief said in as many words that the page fails without
the import list; the first version skipped it and reported three n/a.

## When a number sits behind a paywall

Prices, volumes and capacities often exist only in the subscription
services, and several of those are on the deck's banned list anyway. Before
writing n.d., look at the **listed producers**: the annual report, the
exchange filing, the segment tables. Revenue divided by volume gives a price
per tonne; the capacity table gives capacity; the segment note gives the
split. An audited statement filed with an exchange is a T1 source.

That is how the cathode price per tonne was found after four paid services
had been the only apparent route: the producer's own annual report on
cninfo, revenue over tonnes sold, and the 27-times comparison that carries
the page became sayable.

## Column headers and labels are nouns (Seb, 2026-09-25)

**No question words in a header or a row label.** What, how, who, when,
which: none of them. "What it is / Who and by when" becomes
"Scope / Players and timing". A header names the thing in the column; it
does not ask the reader a question.

**A status label is one word or one noun phrase.** "In place", "To be
built", "Partly transferable" are labels. "What is in place and what must
be built" is a sentence wearing a label's clothes; it does not fit a column
head and it does not read as a category.

## Only the data this page's message needs (Seb, 2026-09-25)

A figure that is true, sourced and interesting still does not belong on this
page unless it supports this page's message. Data that a later page will
want is collected and kept; it is not parked here. A page carrying other
pages' evidence reads as a data dump and the message stops being visible.

## Subheads describe, the title judges

The subhead under the title, the chart header and the rail header name
what the block under them holds: the object and its dimension, in one
phrase, no comma clauses. They carry no judgement, no conclusion, no
praise; the judgement is the title's job. Write "Morocco's automotive
platform by capability", never "Four capabilities already in place, built
for export"; write "Demand announced capacity and realistic output 2030",
never "Why announced capacity slips". The subhead-asserts gate blocks the
judging words (already, proven, strong, leading, best, ready, built for,
in place, why, therefore, shows that, means that; list in
config/style_rules.md) and subhead-clause blocks the comma. Units, years,
year ranges, regions and scope qualifiers go in round brackets: "Pack
capacity (kilowatt hours)", "Announced routes (2025 to 2026)", "Scrap
production by country (Mt)"; aspects are joined with "and".

**The title carries the "so what", never a bare measurement.** "Europe's
entire 2030 cathode demand is 4.3% of Moroccan annual output" is the
evidence, not the conclusion; the judgement the page was written for is
"phosphate is the entry ticket, nothing more". Read the title back and ask
"so what". If the answer is already in the sentence, it stands. If the
sentence only states a figure, a share or a growth rate, it is the evidence
and the title still has to be written. A figure may stand IN the title; the
title may not be only the figure.

**The storyline's title is copied, not improved (Seb, 2026-09-25).** When the
storyline gives the page a title, that wording was settled with the client
and it goes onto the page as it stands. A better phrasing is proposed to the
person who owns the storyline and waits for their answer; it is never
silently substituted.

## Chart header: two lines, and the columns' order

The chart header is two lines. The first is the chart's title, bold, at the
subhead's size, describing and not judging (the subhead gates apply; units
go in brackets there only if the title needs one). The second line is the
unit's full name, regular, one size smaller, generated from the series
unit (config/unit_names.yaml: Mt prints "Million tonnes", GWh "Gigawatt
hours"); never type the unit into the title. `headers.chart` gives the
title; without it the series words serve.

Category axes (column names that are not years, months or quarters) print
their columns by value, largest first; ask for another order in the
page_intent (`order: asc` or `order: as_given` on the series unit). Time
axes keep time order and are never sorted. A stacked column sorts by the
column's total.

## Rail entries: a head and two to four bullets

An entry in the chart rail is a bold head on one line and, under it,
indented second-level bullets with a glyph (the default since 2026-09-16,
Esther's review): two to four telegraphic items, each one point. A
paragraph of running text stays available (`form: paragraph` on the unit)
for an argument that needs its sentences in order. Three short lines with
no glyph and no indent read as scattered fragments, so that form does not
exist.

Good: head `Why the mix moves`, bullets `LFP in 90% of quotation requests` /
`Prismatic cells 70% of the commercial priority` / `Other chemistries hold a niche`
Bad: one seven-line paragraph under the head, or three unmarked lines.

## The rail says what the chart cannot

The rail carries what the reader cannot take from the chart: why the figures
move, what they mean for the client, the scope and the confidence of the
numbers. It never repeats a figure or a category name the chart already
prints as a label. The rail-restates-chart check reports a rail figure that
is also a chart label ("the rail repeats figures already on the chart: 226,
504"); it warns and never blocks.

Good: `Passenger cars lose share as the smaller segments start low and grow faster`
Bad: `Passenger cars grow from 226 GWh to 504 GWh` (both labels are on the chart)

## Units are abbreviations

Every unit prints as its abbreviation, in the title, the subhead, the chart
header's unit line, the body, the table and the rail alike: %, GWh, MWh,
kWh, TWh, Mt, kt, M, bn, the euro sign with M or bn, $M, $bn, MAD M, MAD bn,
km, m2. A token does this on its own (`share` 0.5 prints "50%", `EUR_bn`
1.2 prints "\u20ac1.2bn", `MAD_bn` 72.1 prints "MAD 72.1bn"). The abbreviation
stands only next to a figure with a unit: a count keeps its word.

Good: `50% of passenger vehicle demand`, `a \u20ac1.2bn expansion`, `200 GWh in 2024`, `3.5 million vehicles`
Bad: `50 percent of passenger vehicle demand`, `a 1.2 billion euro expansion`, `200 gigawatt hours in 2024`

The unit-spelled-out rule blocks the word forms (percent, gigawatt hours,
million euro and the rest, listed in config/style_rules.md) and names the
abbreviation to write instead.

## Colours follow meaning

A colour on a chart stands for one meaning across the page, never one
colour per column. Three fixed pairs: increase and decrease (a waterfall's
steps: increases accent3 light green, decreases accent6 grey, the end
columns tx2 brand green), history and forecast (the forecast columns in the
series colour at 40 percent, from `forecast_from`), main and secondary (the
emphasis order, tx2 first). A waterfall unit's `colors {ends, up, down}`
changes the roles, with theme roles only.

## Ratings and profiles

A qualitative judgement of several objects against the same criteria
(sectors against drivers, value chain blocks against regions) is a rating
cell, never a word: write `strong`, `partial` or `none` in the table cell
and the page draws a colour block with a legend. "Yes", "no", "high",
"medium" and "low" as cell text are the wrong form for that judgement;
text cells are for facts (names, figures, examples). A page that presents
one case, one company or one deployment on a fixed set of dimensions
(context, robot and supplier, use case, benefits and limitations) takes
the profile page: two to five units with a head, each a row with a
coloured label; benefits are check items, limitations cross items, and a
bold subhead opens each list.

## Where each kind of sentence goes

The right-hand rail, and each column of a text page, holds a bold head and
then three or four short bullets; a `words` list renders one bullet per item.
Prefer bullets over a paragraph. The rail takes about 20 lines of 45
characters, three entries in practice. **A sentence that explains how to read
the chart belongs in the rail as a text unit**, for example why two equal
columns are not equivalent.

The footnote note (a unit's `note`) is for scope and data definitions only:
what the figures cover, how they were cut, what they are not. **When the
footnote does not fit the page, note text is shortened from the end**, so
anything the reader needs to understand the page must live in the rail, never
in a note. Sources and their links are never shortened.

## The chart's numbers are static text, and what to do about it

The value labels on a think-cell chart are written by think-cell as live
fields that follow the data. This pipeline replaces them with plain text,
because the live field prints at think-cell's own precision (one decimal:
"41.0") and the house prints "41". The cost is exact and you need to know it:

**If anyone edits the data in think-cell, the bars move and the numbers do
not.** Nothing warns the reader. A page can sit in a deck showing 41 over a
bar that now stands for 48.

So, after any edit to a chart's data in think-cell:

    edit_page page: N, ops: [{op: relabel}]

That reads the chart's own current data and rewrites every label from it,
reporting each one it changed. Run it before the deck goes anywhere.

What relabel can and cannot do, measured 2026-10-06 by sending a changed data
set back through think-cell twice on a copy of the European demand page:

- It reads the chart's own cache, which DOES follow a think-cell edit, and
  rewrites only the labels whose number or share changed. Two runs in a row
  on the same page changed five labels and then seven, touched nothing in the
  columns whose data had not moved, and invented no percentage on a page that
  prints them: a page that prints no share still prints none.
- It moves nothing. Every one of the page's 87 shapes had the same position
  and size after the run as before.
- It cannot repair a chart think-cell has REBUILT. In that measurement
  think-cell wrote the four series back in the reverse order, drew the stack
  upside down, re-laid the value labels at a fixed pitch outside the columns
  and dropped the forecast tint (12 coloured points before, none after). The
  numbers came back right on a page that was drawn wrong. relabel says so in
  its return when it sees it. The repair for that page is a re-render from
  its intent, and `{op: recolor}` for the colours.

The labels that are NOT affected are the ones think-cell draws as the chart's
own data labels (the waterfall and the combination chart): those carry a
number format instead of rewritten text and they follow the data by
themselves.

## Chart colours live in the file, and think-cell rebuilds the chart

Category colours (`colors` on a series unit) and forecast tints
(`forecast_from`) are written on the chart's data points after the fill.
Measured 2026-09-16: when the chart is moved or edited in PowerPoint,
think-cell rebuilds it and those fills are gone (16 tinted points before a
ten-point move, none after). So: a page with point colours is finished when
it leaves the pipeline. Do not drag or edit its chart in PowerPoint; change
the intent and re-render the page. If a chart was moved anyway, `edit_page`
with `{op: recolor}` writes the page's own colours back from its intent
without a re-render. The render_page return carries the reminder on every
page that has point colours.

## Share stacks print no total

A stacked column whose segments are shares of one total (parts_of_one_total
with the share unit) always totals 100; the total label carries nothing and
rises into the chart header, so the pipeline removes it. Stacks of real
quantities (GWh, Mt) keep their totals.

