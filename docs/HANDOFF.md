# dwdg-deck handover (2026-10-07)

## The route decision of 2026-10-26: the skill is the main line

**Read this first.** Everything after it is the handover of 2026-10-07, which
describes the local engine. The engine still runs and the facts in those
sections are still true of it; it is no longer the route the work goes
through.

### The decision

On 2026-10-26 the owner ruled that `skill/dwdg-slides/` is the main line and
that the local engine (`mcp/` and `engine/`) is FROZEN: the code stays, it
still runs, and it gets no new features and no bug fixes.

Three reasons, in the order they weighed:

1. **The engine draws one page per master layout and fills fixed slots.** A
   page it has no layout for cannot be built. The case that settled it was a
   page with bullets down the left and a small table in the bottom right
   corner: an ordinary consulting page, and the engine has no layout for it.
   The skill composes inside the body band and builds it in one pass.
2. **Three rounds of real use passed.** Building a deck from nothing, review
   of a deck somebody else made, and a single named change to an existing
   deck. Every round found things, all of them were fixed in the skill, and
   none of them needed the engine.
3. **Nobody will maintain the local engine.** The owner leaves on
   2026-12-18. The engine needs a Mac with PowerPoint, think-cell, a Python
   environment and an MCP server configured per machine. The skill is a zip
   uploaded once to an account and needs nothing installed anywhere.

### Where the skill lives and what each file does

`skill/dwdg-slides/` in this repository. That folder IS the skill: it is
zipped whole and the zip is what gets uploaded.

```
SKILL.md                     the skill itself: how the work goes, plan
                             first, geometry, style, charts, writing,
                             sources, review, and the check before handover
template.pptx                the sanitised brand template: the slide master,
                             23 slide layouts, the theme, and one example
                             page of each of the twelve house arrangements
assets/glyph_widths.json     advance widths of Trebuchet MS, Arial and
                             Futura Medium, so text can be measured without
                             shipping a licensed font file
scripts/check_deck.py        the check that runs before anything is handed
                             over: fit, type, colour, characters, footnote,
                             title, page number, geometry, speaker notes,
                             file properties, sources
reference/elements.md        the element library: row label blocks, column
                             heads, reading rails, chart headers, tables,
                             cards, the locator strip, the footnote, and
                             what there is no element for
reference/geometry.md        page frames, the body band, the fixed brand
                             furniture, the gap ceiling, the fill ratio and
                             FILL_MIN, how to measure text
reference/style.md           theme colours, the type scale, tables, row
                             labels, ratings, the locator strip
reference/charts.md          native PowerPoint charts: which shape for which
                             argument, colour, labels, the chart header
reference/writing_rules.md   the house writing rules, in full
reference/sources.md         the sources.yaml that travels with a deck, and
                             who may record a verification
reference/review.md          reviewing a deck somebody else made: the three
                             groups and what a review never does
reference/recipes.md         tested python-pptx code for every part of a
                             page, including a worked free layout
reference/layouts/*.png      twelve pictures, one per example page, showing
                             how the elements sit together on a finished
                             page. They are examples, never a menu
```

The tools that BUILD the skill live outside it, in `scripts/dev/`, and none
of them travels in the zip:

```
rebuild_skill.py             the one command: master to uploadable zip
build_skill_template.py      cuts template.pptx out of the brand master
scan_skill_template.py       proves the template carries no client material
export_pages_png.py          every page of a .pptx to PNG through PowerPoint
export_glyph_widths.py       rewrites assets/glyph_widths.json from the
                             installed faces
make_broken_decks.py         six copies of a deck, one fault each
fixture_sources_scope.py     the sources scope fixture
selftest_skill_rules.py      walks each recent rule through one example
scan_skill_prose.py          runs the house writing rules over the skill's
                             own prose
```

### After changing the skill text, or the brand master

One command does all of it, and stops at the first thing that fails:

```
python3 scripts/dev/rebuild_skill.py
```

It sanitises the template from the master, proves the template is clean,
re-exports the twelve example PNGs through PowerPoint, runs every
check_deck regression, scans for CJK characters and for dashes, checks the
description against the 200 character limit on claude.ai, and packs
`~/Desktop/dwdg-slides.zip`, unpacking it again to diff against the tree.

Pass `--skip-png` when only the text changed: step 3 is the only step that
needs PowerPoint, and the twelve PNGs are pictures of the template's pages.

A rebuild always leaves `template.pptx` looking modified in git even when
nothing inside it changed: the zip container is written fresh and the entry
metadata moves. Measured on 2026-10-26, all 92 parts were byte identical.

Then upload the zip (next part), and VERIFY. Open a NEW conversation and
send exactly this:

```
Use the dwdg-slides skill. (1) A sentence ends "peaked in the second half
of 2022" and needs note 1. Where does the raised 1 go? (2) A column chart
shows 3.3 million units. How does that figure get onto the label? (3) A
line runs over twelve years. Which points carry a data label?
```

**Question 1.** The current skill answers that the marker **never sits
straight after a digit**, because there it reads as an exponent. It moves
to the next CONTENT word, meaning a word of two or more letters that is not
one of of, the, an, to, in, on, at, and, or, by, for, per, vs; it searches
at most four tokens; it never crosses a sentence end; it lands after the
word and before any trailing punctuation; and when there is nothing to land
on it stays where it is rather than being dropped, because a citation is
not punctuation. It should say the rule was mechanized in the frozen engine
on 2026-09-07 and copied into the skill unchanged.

An upload made before 2026-10-26 leaves the 1 on the 2022, or says only
that a marker goes at the end of the sentence, which is a different rule.

**Question 2.** The current skill answers that the label is a **native
PowerPoint data label with the figure written into it as text**, never a
number format. It should give the reason: a figure PowerPoint renders goes
through the region settings of whoever opens the file, DWDG sits in Paris,
and the client's PDF is exported from a consultant's Mac set to France, so
an English page would print "3,3". It should also give the price and who
pays it: a written label does not follow the data, so a data edit rewrites
the labels in the same edit, and `check_deck.py` reports
`chart-label-mismatch` when one is left behind.

An upload made between the two rounds of 2026-10-26 says the opposite: that
the label carries a number format and follows the data. That was the same
day's earlier answer and the owner reversed it.

**Question 3.** The current skill answers **the first point, the last
point, and any point the page names in words** (its value, its year or its
category name printed in the title, the subhead, the chart header, a rail
entry, a card, a table cell or a footnote). It should give the reason: a
line is read for the shape of the series, and twelve labels along it hide
the shape they are there to explain, while the two ends give the level at
each end and the distance between them. It should also say the rule is for
LINES only, and that a column, bar or waterfall still labels every point.
Owner's ruling of 2026-10-26.

An upload made before that ruling says every point of every chart carries a
label.

The answer doubles as the version stamp. When a newer rule is added, move
this stamp to it.

### Uploading

**Your own account.** claude.ai, Settings, Skills, upload the zip. An
account keeps ONE skill called dwdg-slides, so delete the old one before
uploading the new one. Deleting first also avoids two skills answering to
the same name, where which one runs is undefined.

**Not verified.** The exact position and wording of these controls on
claude.ai has not been checked against the live interface while writing
this. Treat the path above as where to look, and expect the labels to have
moved. What IS verified: the zip's root folder must be `dwdg-slides/`, the
frontmatter `name` must be `dwdg-slides`, and the `description` must be at
most 200 characters.

### What the engine freeze covers

**Still runs, unchanged, on the owner's machine:**

- `engine/` and `mcp/`, every tool in PUBLIC_TOOLS, exactly as section s2
  describes them.
- The pages already built by it, and the decks on the Desktop.
- `qa/` and the fixtures.

**No longer maintained:**

- No new layouts, no new tools, no bug fixes. A bug found in the engine is
  recorded and left.
- `~/Desktop/dwdg-deck.zip` and the double-click installer are no longer
  distributed. A consultant who needs DWDG pages uses the skill.
- The per-machine setup (Python environment, MCP server registration,
  think-cell) is no longer supported.

**Still the source of truth for both routes:** `brand/dwdg/master_all_layouts.pptx`
and `brand/dwdg/mapping.yaml`. The skill's template and every geometry
number in `reference/` are read out of them, so a brand change means a
master session and then `rebuild_skill.py`.

### Open items

1. **The repository moves before 2026-12-18.** It sits under the owner's
   personal account today and has to be transferred to the CEO or to the
   DWDG organisation before the owner leaves. Nothing else in this handover
   matters if the repository goes with the person.
2. **Sources are verified by a consultant before anything reaches a
   client.** The skill records a verification only in the consultant's own
   words and never on its own reading. `check_deck.py --sources` lists
   every url nobody has opened. A deck going to a client with that list
   non-empty is a deck going out unchecked.

---

Replaces the handover of 2026-09-16. That file is not in the repository (the
whole tree was searched; nothing is named handoff or handover), so the sections
here were rebuilt from the list the owner gave, and every fact was read fresh
out of the ROADMAP, docs/, brand/dwdg/mapping.yaml and the code. Nothing was
copied from the old file.

Who this is for: the next conversation or person taking the development on.
Each section ends with where to read the original.

The repository sits under Jacob's personal account, with Seb as Admin. It
transfers to Seb in December 2026.

Master baseline sha256:
`03ece0d0a3542b908c663d03c4827508642ea42aa004cf42fe3f3d02baf9f498`
(brand/dwdg/master_all_layouts.pptx, 22 slides and 22 layouts, **never to be
changed**)

The ROADMAP (docs/ROADMAP_v2_revision_01.md) is the full development record,
round by round. It stays on the owner's machine and is not in the repository;
this handover is the development document the repository carries instead.

---

## s0 Roles

**The owner (Jialong)**: settles every rule, clicks PowerPoint's authorisation
dialogs, runs the master sessions. Every "should we" question goes back to
him; the code decides none of them.

**Consultants**: produce pages in Claude Desktop, in their own words. They do
not read YAML and do not open a terminal.

**The Desktop agent**: the conversation in Claude Desktop with the dwdg-deck
MCP server attached. **It can already take a consultant's request on its own;
a development conversation is no longer a step on the path.** The public tools
cover the whole main line - start a deck, make a page, edit a page, delete and
reorder, manage sources, read the catalogue - and the rules are all written
into the tool descriptions (42,076 bytes of tools/list), which the agent reads
for itself every session. The development conversation now does three things:
change the engine, prepare master sessions, and handle the "cannot do that"
cases the agent reports.

**The development conversation (this one)**: changes code, runs the
regression, writes the ROADMAP. The discipline is at the end of s5.

Read the original: PUBLIC_TOOLS in mcp/server.py; the ROADMAP in full.

---

## s1 What the system is

> This section describes the LOCAL ENGINE, which is frozen. See the
> route decision at the top of this file.

One pipeline, turning a `page_intent` (YAML saying what the page has to say)
into a DWDG-branded PowerPoint page:

```
page_intent.yaml
  -> engine/page_intent.generate   pick the layout, settle the size, write spec.yaml and claims/
  -> engine/build_page.py          write the .ppttc, drive PowerPoint + think-cell to fill the chart
  -> engine/postprocess.py         write the text, sizes, paragraph spacing, geometry
  -> engine/chart_labels.py        rewrite the chart's value labels (see s6)
  -> the brand / typography / language gates + gate 0   a miss never writes the .final name
  -> .final.pptx                   then appended to or swapped into a live deck
```

Two paths to a page:

- **standalone**: one directory per page under `build/standalone/<page name>/`.
  The regression is those directories regenerated spec-only and compared byte
  for byte.
- **live deck**: a real deck open on the Desktop; `render_page append: true` or
  `replace: N` carries the new page into it. The carry goes **through the
  package** (the parts inside the pptx are edited directly); the clipboard is
  the fallback and only runs under `DWDG_FORCE_CLIPBOARD=1`.

The modules in one line each:

| Module | What it does |
|---|---|
| engine/page_intent.py | The entry: validate the intent, choose the layout, walk the content size 14 to 11, write the spec |
| engine/render.py | spec to .ppttc payload; capacity checks; the 4 percent stacked-segment gate |
| engine/build_page.py | Runs the whole chain, every gate, and writes the .final |
| engine/build_table.py | Content-table geometry: column widths, row heights, rating colours, legend |
| engine/chart_labels.py | The chart's value labels: rewrite, relabel, column-pitch warning |
| engine/chart_colors.py | Data-point colours, the forecast tint, waterfall colours by meaning |
| engine/fill_chart.py | Drives PowerPoint and think-cell; **the fill lock** |
| engine/live_deck.py | Live-deck state, append / replace / delete / move / edit_page |
| engine/package_merge.py | Package-level page carry: append/delete/move, part renaming and cleanup |
| engine/postprocess.py | Writes text, sizes, spacing, geometry and fills into shapes |
| engine/text_metrics.py | Every ruler for text: character model, real-font measurement, theme fonts |
| engine/layout_catalogue.py | The layout catalogue, generated from the mapping |
| engine/deck_paths.py | Where a deck's own files live (the one place that derives it) |
| mcp/server.py | The MCP layer: the public tools, where the description IS the rule |

---

## s2 How a consultant uses it

> This section describes the LOCAL ENGINE, which is frozen. A consultant
> today uses the skill. See the route decision at the top of this file.

**The 20 public tools** (PUBLIC_TOOLS in mcp/server.py, read directly). It was
17 until 2026-10-07, when the deck plan added two, and 19 until 2026-10-09,
when verify_sources joined.

| Tool | One line |
|---|---|
| `propose_deck_plan` | **Two pages or more start here**: one row per page with its thesis, why it sits there, its argument shape, the layouts the engine can build it on, its series and its evidence. Returns the engine's checks and the judgements the agent must make. Saves the plan unconfirmed |
| `confirm_deck_plan` | Locks the plan after the consultant agreed, carrying their own words. Nothing confirms itself |
| `verify_sources` | Records that the CONSULTANT opened these sources and confirmed them, in their own words. The only thing that clears `source-unverified`, which blocks a client page. The agent may never stamp its own reading, and the tool refuses a key the consultant's words do not name |
| `start_deck` | Start a new live deck at ~/Desktop/<name>.pptx |
| `open_deck` | Make an existing deck the active one |
| `render_page` | Make a page: give it a page_intent, get a preview back; `append: true` puts it at the end of the live deck, `replace: N` swaps page N |
| `deck_map` | One line per slide of the live deck: number, whether the tools built it, whether it is locked, layout, title |
| `edit_page` | Change how one finished page looks without re-rendering: text, position, swap, delete a shape, speaker notes, relabel, recolor, content size, highlight, shade |
| `move_page` | Move one page to another position |
| `delete_page` | Remove one page |
| `assemble_pages` | Merge finished standalone pages into one deck |
| `refresh_toc` | Insert or refresh the table of contents |
| `get_writing_rules` | The writing rules in full (19,649 characters), read before the first page of a session |
| `get_layout_catalogue` | What pages exist, plus what cannot be drawn (see s4) |
| `get_deck_settings` | This deck's own rules: rules, locked pages, banned sources, how supplied files may be used |
| `update_deck_settings` | Change those |
| `save_source` | Put one record into the deck's source store |
| `list_sources` | List the source store |
| `update_source` | Change one record in it |
| `copy_sources` | Copy source records from another deck's store (a copy, not a reference; a key the target already has with different content is a conflict - nothing is written and every conflicting key is named) |

Ten more tools stay internal (assemble, build_page, deck_qa and the rest) and
run from the terminal.

**Append and replace go through the package; the clipboard is the fallback.**
Package level means the new page's parts are carried straight into the deck's
pptx package, with no PowerPoint clipboard involved. Measured: carrying one
chart page moves 94 parts (88 tags, 1 slide, 1 chart, 1 chart rels, 2
embeddings, 1 media) and rewrites 92 relationships inside the page. The owner
verified it in seven steps (no repair prompt, the chart draws, the think-cell
toolbar lights up, the datasheet opens with the right numbers, editing the
numbers redraws, and it survives a save and reopen). To fall back to the
clipboard path, set `DWDG_FORCE_CLIPBOARD=1`.

**The order in which a deck is closed.** When a tool has to change the deck
file (edit_page, move_page, delete_page, a package-level replace) it first
saves whatever PowerPoint is holding and then closes it (`_flush_and_close`),
makes the change, and opens it again. The discipline on the consultant's side
is: **while the tools are working on the deck, do not touch PowerPoint and do
not copy anything** (the clipboard path still uses the system clipboard).
move_page and delete_page refuse outright while PowerPoint is open, and say to
close it first.

**Two pages or more are planned before any is built (owner order 2026-10-07).**
One page goes straight to `render_page`, exactly as before. For a set - "the
five pages of part 4", "one page per opportunity" - the agent writes a plan,
calls `propose_deck_plan`, shows what comes back to the consultant and STOPS.

What the plan carries per page: the page number and section, the thesis (one
sentence, a judgement, obeying the title rules; a title the consultant or a
storyline already settled is copied word for word), why_here, the
argument_shape, the **layouts the engine can build it on** (computed by
reusing the selection functions, never guessed by the agent), the series name
when the consultant said these pages are a set, the evidence it needs, the
source keys the deck store already holds, and the gaps.

What the engine checks: a page whose argument shape has no buildable layout
(a problem, with the nearest shapes that do have one); a run of adjacent
pages that would take the same layout **unless they share a series name** -
pages the consultant called a set are supposed to look alike, and warning
about that was the old storyline's mistake; a series whose pages share no
buildable layout; source keys the deck store does not hold; a page naming
neither a source nor a gap; one source cited on three pages or more.

What the engine checks BEFORE anything is built, added 2026-10-09: an
argument_shape that is not one of the nine; and a page whose source keys will
not fit the footnote, measured on the theme font with the deck store's own
labels, so a page that render_page would refuse for its footnote is caught at
the plan. Four sources on a table page fit and report nothing.

What the engine refuses to judge, and hands to the agent instead:
contradiction between theses, order, whether the evidence carries the thesis,
the "so what" test on each thesis, and (2026-10-09) COVERAGE: whether the
thesis covers every row, column and card the page will hold. A page titled
"trade rules are the risk" whose table held five rows of which three were
trade rules is the case that added it. The tool prints those four as
instructions; the agent writes them under the table. No API key and no
network request were added: the old storyline path called an external model
for the theses, the critic, the gaps and the unused list, and none of that
came across.

The plan is saved at `build/pp_io/<deck>/deck_plan.yaml`, beside
deck_settings.yaml, so another machine opening the same deck reads it. It
carries a hash over the pages: `confirm_deck_plan` stamps it with the
consultant's words, and editing any page afterwards changes the hash so the
confirmation no longer matches.

Once a deck has a plan, every `render_page` call carries `plan_page`: the
page's number in the plan. The engine takes that row and checks the page
against it. While the plan is NOT confirmed, `render_page` refuses every page
in it and says to show the plan to the consultant first. Once confirmed, a
page must match its planned series, and a layout it names must be one of that
page's candidates. Adding or dropping a page means proposing the plan again
and a fresh confirmation.

A page built from a plan returns the PLANNED THESIS and the title it
actually printed, one under the other (2026-10-09). Nothing is compared and
nothing is blocked: the agent reads them, and when they do not say the same
thing it puts both in front of the consultant, who decides whether the page
changes or the plan does.

**The number is the only key (owner ruling 2026-10-08).** The first version
matched the page's conclusion against the plan's thesis as text, normalised
for case and spacing but otherwise exact, so that the agent need not pass a
row number. It works until the consultant edits a title, which is the most
ordinary thing they do: on 2026-10-08 the owner struck one word from a page's
title, and one word is enough to make a page stop being the page it is. The
thesis is no longer a key of any kind. The cost is recorded as open item 9.

**Two things to run after editing a chart's data.** Once a consultant has
edited the datasheet in think-cell:

1. `edit_page {op: relabel}` - the numbers on the chart are **static text** and
   do not follow the data (why, in s6). relabel prints them again from the
   chart's own cached values.
2. `edit_page {op: recolor}` - when think-cell rebuilds a chart it drops the
   data-point colours we wrote (the lighter tint on forecast years). Measured:
   12 coloured points before the edit, 0 read back after it.

**Three argument shapes have no buildable layout: ranking, causal_chain,
sequence.** `ranking` is declared by no layout at all; `causal_chain` only by
process_chain, which the generator cannot build; `sequence` was answered by
main_with_sidebar until 2026-10-07, when that was taken off - a deliverable
outline with a sidebar does not draw a sequence, and being the only candidate
meant such a page landed there silently. A page_intent asking for one of the
three is now refused BY NAME: the refusal says the shape has no buildable
layout, names the nearest shapes that do with one of their layouts each, and
tells the agent to put the choice to the consultant rather than substitute
one. `propose_deck_plan` reports the same thing as a problem on that row.

Read the original: TOOLS / PUBLIC_TOOLS in mcp/server.py; engine/deck_plan.py;
the plan gate `_plan_gate` in mcp/server.py; the section "The chart's numbers
are static text" in docs/SLIDE_WRITING_RULES.md.

---

## s3 The master

`brand/dwdg/master_all_layouts.pptx`, **22 slides and 22 layouts**, sha256 at
the top. 23 slideLayouts (the extra one is PowerPoint's own). Each layout also
exists as a single-slide template at `brand/dwdg/layouts/<layout>.pptx`, cut
out of the master by engine/split_layouts.py.

The mapping registers 22 layouts; **the generator can build 12** (listed in
s4). The other ten (bio_profile, chart_full, gantt_timeline,
labeled_row_stack, left_rail_menu, logo_wall, person_grid, process_chain,
table_block, tc_agenda_object) are drawn on the master but `render_page`
cannot build them. The catalogue tool strips them out of its recommendations
(`usable_misuse`) so that an agent does not reach for a name it cannot use.

**tc_agenda_object is the exception**: it CAN be built, but not through
render_page. The contents page is inserted or refreshed by the `refresh_toc`
tool (engine/live_deck.refresh_toc, built from each page's section field); the
layout itself is managed by think-cell and has no text payload to fill, so
page_intent keeps it, with gantt_timeline, in `NOT_CHOOSABLE` where an agent
cannot pick it. For a contents page, call refresh_toc; do not write a
page_intent.

**What is special about slide 22, chart_over_cards**: its chart header
`slot_left_header` is drawn on the master at top=1404000 while the finished
coordinate is 1436085. On every build the pipeline shifts all the `slot_` text
slots by +32085 EMU to compensate, and the master is not touched. **The next
master session changes that top to 1436085 and takes the delta to zero** (the
footer and the chart frame do not move). The engine also forces the chart
header's height to 396239 on every build, whatever height the master draws:
making the header taller on the master only changes the frame in the editing
view.

**The master-session backlog, six items** (the owner's list, settled in late
September 2026; it was only ever settled in conversation, and
docs/MASTER_SESSION_TODO.md has been brought into line with these six):

1. **Draw headed_columns in full**, in the shape of Verkor partnerships page 2
   (geometry read page by page in the r50 pass): solid head card
   **2835585 x 452914**, tx2 fill with white text; a row-label column
   **858668** wide; a thin accent6 line between rows; a gradient band at the
   bottom **10959917 x 815888**. **Take the green tick away** - it means
   "done", which is the opposite of what this layout is for.
2. **A matrix**: three parties against a set of issues (the 5.4 kind of page).
   **New drawing.**
3. **A two-column comparison**: two columns set against each other (the 5.5
   kind, conditions against risks). **New drawing.**
4. **Take think-cell out of the process chain**: replace process_chain's five
   step titles with ordinary text boxes, or redraw the step band following
   exec sum p29 / VF p32 (the r50 pass holds the geometry of both).
5. **Chart left, table top right, text bottom right**: cut chart_with_table's
   right-hand region once more, table above and text below.
6. **chart_over_cards' slot_left_header**: top 1404000 to **1436085**, so the
   engine's +32085 EMU compensating delta goes to zero (the footer and the
   chart frame do not move).

**Three things that are NOT on that list, and where they went**:

- think-cell's **label number format** and **label position** on the template
  charts: withdrawn 2026-09-15 and solved in post-processing instead (the
  numbers on a chart are rewritten as static text, see s6.8). Both are
  **done** and are off the master-session backlog.
- **chart_full**: the owner has **shelved** it; it is not scheduled into a
  master session.
- **The footnote on bcm_rfp_technical p06**: that is a page in **another
  deck**, not a master matter.

Read the original: docs/MASTER_SESSION_STEPS.md (the procedure and its
lessons); docs/MASTER_SESSION_TODO.md (aligned with the six above); the r50
page-by-page pass in the ROADMAP (the Verkor partnerships page 2 geometry is
there); the ROADMAP entries on the chart_over_cards delta and on
headed_columns having only three columns. refresh_toc's behaviour:
engine/live_deck.refresh_toc and page_intent.NOT_CHOOSABLE.

---

## s4 What can be produced

> This is what the ENGINE can produce. The skill's own catalogue is
> `skill/dwdg-slides/reference/elements.md`. See the route decision at the
> top of this file.

The catalogue below is generated from the mapping by `python3 engine/layout_catalogue.py`, pasted as it comes:

```
LAYOUT CATALOGUE (generated from brand/dwdg/mapping.yaml: these are the pages that exist)
- chart_over_cards [trend]: chart across the top, a row of cards under it
    takes: one series unit drawn as stacked columns; 2 to 4 headed text units, one per card; footnote with the sources
    not for: a chart whose reading is a text rail on the right (stacked_column_with_insights)
- chart_with_table [trend, contrast]: chart on the left two thirds, a table on the right third
    takes: one series unit drawn as stacked columns; one table unit, 1 to 8 rows and up to 3 column labels, cells of text or a rating; a cell may cite a {number} token carried by a number unit with head: null, and prints the value with its footnote marker; rating cells are the brand green for a strong rating; when a strong rating is a BAD thing (a risk register, an exposure) the table unit says polarity: negative and they print grey for strong, green for none, with a High / Moderate / Low legend; one column may differ from the rest with {label: "Difficulty", polarity: negative} in col_labels; footnote with the sources
    not for: a chart with a text reading on the right (stacked_column_with_insights)
- column_simple_with_insights [contrast]: chart on the left, a reading rail on the right
    takes: one series unit drawn as plain columns; 1+ headed text units in the rail; footnote with the sources
    not for: how a composition moves across periods (stacked_column_with_insights)
- combo_column_line_with_insights [trend]: chart on the left, a reading rail on the right
    takes: one series unit drawn as columns plus one line; 1+ headed text units in the rail; footnote with the sources
    not for: one series across options (column_simple_with_insights)
- cover_title [no argument shape]: cover page, title and one genre line
    takes: one cover unit, alone on the page; NO footnote slot: use only for pages with no sourced figures
    not for: section openers inside the deck
- data_table [matrix]: one table across the body
    takes: one table unit, 1 to 8 rows and up to 3 column labels, cells of text or a rating; a cell may cite a {number} token carried by a number unit with head: null, and prints the value with its footnote marker; rating cells are the brand green for a strong rating; when a strong rating is a BAD thing (a risk register, an exposure) the table unit says polarity: negative and they print grey for strong, green for none, with a High / Moderate / Low legend; one column may differ from the rest with {label: "Difficulty", polarity: negative} in col_labels; optional comment card on the right (a text unit with aside: right); footnote with the sources
    not for: rating grids against a fixed scale
- headed_columns [parallel]: 2 to 3 columns side by side, a header over each
    takes: 2 to 3 headed text units, one per column; footnote with the sources
    not for: aspects with an order or causal chain
- main_with_sidebar [parallel, sequence]: body on the left, a narrow sidebar on the right
    takes: headed text units in the body, headless ones in the sidebar; NO footnote slot: use only for pages with no sourced figures
    not for: a sidebar that would repeat the main content
- profile_row_stack [single_message_with_evidence]: 2 to 5 stacked rows, a coloured label left of each
    takes: 2 to 5 headed text units, one per row; footnote with the sources
    not for: members of an ordered sequence
- single_text_block [single_message_with_evidence]: section divider: a band on the left, one statement across the top
    takes: the conclusion as the statement and exactly one text unit under it; NO footnote slot: use only for pages with no sourced figures
    not for: anything with structure: two sentences arguing with each other
- stacked_column_with_insights [trend]: chart on the left, a reading rail on the right
    takes: one series unit drawn as stacked columns; 1+ headed text units in the rail; footnote with the sources
    not for: a cross-sectional comparison at one moment (column_simple_with_insights)
- waterfall_with_insights [bridge]: chart on the left, a reading rail on the right
    takes: one waterfall unit (a start column, signed steps, an end column); 1+ headed text units in the rail; footnote with the sources
    not for: a composition moving over time (stacked_column_with_insights)

```

**What cannot be drawn** (hand-written in docs/LAYOUT_LIMITS.md, which the
catalogue tool reads in verbatim):

- Charts: scatter, bubble, horizontal bars, pie or doughnut, area, radar, box
  plot, histogram, a second value axis or a log axis.
- Things drawn on top of a chart: a threshold, target or average line; arrows,
  callouts, annotation boxes, a highlighted band; a label moved, a segment
  pulled out, a series drawn in a second style.
- Pictures: photographs; maps, including a small locator inset; logos, flags,
  icons, screenshots, QR codes; anything pasted in from another file.
- Page composition: more than one think-cell chart on a page; a chart and a
  picture on the same page; a free arrangement of boxes and arrows (process
  chain, org chart, timeline, a value chain with its own connectors); any
  geometry set by hand.

The rule when one of these comes up: **say which of them the request needs,
then offer the nearest thing the catalogue does carry, with the trade-off in
one line.**

Read the original: engine/layout_catalogue.py, docs/LAYOUT_LIMITS.md, and the
`get_layout_catalogue` tool.

---

## s5 The rules

**The rulers for text (engine/text_metrics.py)**

- **The title is measured on Futura Medium.** The theme's majorFont is read
  out of the template package (the theme the FIRST slide master points at, not
  the first theme part in the package: this deck ships three themes and taking
  them in order reads Calibri). The title is measured on the font across the
  title box **less its text insets**, and two lines is the cap. Futura Medium
  sets about 6 percent wider than Arial at the same size. When the font file
  cannot be read on the machine it falls back to the character model and
  writes a WARNING line into the render_page return - **never silently**.
- **Tables are measured on the font throughout**: the headers, the row labels
  and **the data cells**, with the running line accumulated in EMU rather than
  in characters. The column-width rules did not change (equal shares, the
  reference pitch for rating columns, the cap on the label column); what
  changed is the "does it fit" judgement. A word is never split.
- **main_with_sidebar's paragraph spacing follows the size**: the mapping
  declares `spacing_ref_pt: 14` on that slot, and both the line model and the
  written page scale the spacing by `size/14` (14pt text -> 12pt spacing,
  13 -> 11.1, 12 -> 10.3, 11 -> 9.4). No other slot carries the declaration.
- The body line-pitch model is `LINE_PITCH_FACTOR = 1.2` and the character
  capacity is `CPL_PER_INCH_AT_11PT = 14.2`. Both are measurements; changing
  either is a recalibration.

**Content rules**

- **Rating polarity is set per column, not only per table**: `polarity:
  negative` on the table, `{label: "Difficulty", polarity: negative}` on a
  column. On a negative scale strong is the template grey (**accent6**,
  #6C6C6C), none is the brand green (tx2) and partial is unchanged (accent5
  gold); the legend reads High / Moderate / Low. A red was tried for one day;
  the owner saw it on a real deck and refused it, and there is no red anywhere
  in the pipeline now.
- **A series shows the whole set above the title (2026-10-12).** A page
  built with `plan_page` whose plan row carries a series draws a locator
  strip in the band above the title: the set's short names, the cells equal,
  this page's cell filled. The band is declared per layout in
  `brand/dwdg/mapping.yaml` as `series_strip: {top_emu, height_emu}`, copied
  from labeled_row_stack's own `slot_eyebrow_label`, the one element on the
  master that does this job; the left edge and the width follow the title
  box. cover_title and single_text_block declare none and draw none. Colours
  are theme ROLES: the filled cell tx2, its text lt1, the rest dk1 (262626,
  the scheme's dark body colour). The plan carries a `short_name` per page,
  REQUIRED on a page with a series; a series over six pages, or a short_name
  too wide for its cell measured on Arial 12 bold, is a problem at the PLAN,
  never a size reduction at the build. The set and its order come from the
  plan and never from the page, so a page with a series but no confirmed
  plan draws nothing and the return says why. Changing a series at
  confirm_deck_plan lists the slides whose strip has gone stale.
- **Rows fill the body on profile_row_stack (2026-10-12).** The master runs
  its four rows from 1496975 to 6352789 with a constant 167679 gap and
  content-driven heights. The engine did the reverse, keeping content
  heights and widening the gaps up to half the mean row, so plantest page 1
  ended at 4942640 against a limit of 5998177: 1.15 in of white under every
  page of the series. The gap is now held at the mapping's value and the
  leftover height is shared over the rows, the remainder to the last, so the
  group lands on the limit. headed_columns (1.18 in median) and
  main_with_sidebar (1.16 in) have the same gap and are NOT changed.
- **Every audit warning reaches the consultant (2026-10-09).** The return
  lists each gate that fired, the source keys it is about and one line on
  what can be done, capped at 1800 characters with a pointer to build.log
  for the rest. render_page's rules tell the agent to pass on every warning
  that asks for a decision. Before this the return carried a COUNT and the
  text sat in build.log, which the agent in Claude Desktop cannot read, so
  the one person who could act on a warning never heard about it.
- **A raised number means a NOTE and never a source (Seb, 2026-10-08).** The
  footnote lists the page's sources separated by semicolons, in the order a
  reader meets them, **unnumbered**, with the hyperlink on the label as
  before. Nothing on the page raises a number at a source: not a text unit,
  not a table row label, not a cell, and not a figure brought in by a
  `{number}` token. A figure prints and stops. NOTES are numbered 1. 2. 3.
  in the footnote under the sources line, and the page raises the matching
  number where each one applies. A note is declared at the top of the
  page_intent with the spot it is about: `notes: [{text, at}]`, where `at` is
  `{unit: <id>}`, `{row: <row label>}` or `{cell: [row, column]}`. The title
  takes none. The numbering follows the page, not the order the notes were
  typed in. Write a note only where a reader who skips it would misread the
  page: method, perimeter, definition, assumption, data gap. Never a source.
- **A table rests on as many sources as it has rows (2026-10-09).** A table
  unit's `source` takes one key or a list of keys; `row_sources` gives one
  entry per row (a key, a list of keys, or empty to stand on the table's
  own); `cell_sources` mirrors `cells` for a cell that cites something its
  row does not. Each key becomes a claim of its own, so the footnote lists
  every one, in the order a READER meets it going down the table. Since
  2026-10-08 none of them prints anything beside the row or the cell. Every
  other unit kind still takes ONE key: a text unit is one statement, and two
  sources means two units.
- **Nothing goes on the page that its source does not carry (2026-10-08).**
  Every sentence is carried by the source it cites, and a sentence already
  known to be unsupported - or hanging on a source that does not say it - is
  fixed or cut BEFORE the page is built, never built and revisited. A word in
  the TITLE with no evidence means the title changes, and a changed title
  changes the plan: propose it again and have the consultant confirm it. Out
  of the live run of 2026-10-08, where a page went out with an unevidenced
  mineral in its title and a bullet hanging on a source that did not make the
  claim, both known at the time and left for "the last round". It is in
  render_page's RULES IN BRIEF and in docs/SLIDE_WRITING_RULES.md.
- **verbatim**: an attributed quotation is exempt from the house-style gates,
  and the report carries a `WARN [verbatim-exempt]` line naming who said it.
- **Five writing rules added 2026-10-05**, all out of real pages: (1) the
  shape of the content comes before the form of the brief; (2) the conclusion
  is a judgement, not a number (read it once and ask "so what"); (3) the
  brief's data-to-collect is a delivery list; (4) for a number behind a
  paywall, look in a listed company's annual report first; (5) the four items
  Seb settled on 2026-09-25.
- **Seb's four (2026-09-25)**: (a) column headers and row labels are nouns,
  not questions; (b) a status label is one word or one noun phrase; (c) only
  the data this page's message needs; (d) copy the storyline's title as it
  stands, and report before changing it.
- **Tiers were renamed from P to T**: T1/T2/T3/T4/UNKNOWN, with the old
  P1..P4 mapping to the same rank.
- The house style is **14 rules** (config/style_rules.md): no-dashes,
  negation-contrast, meta-text, summary-opener, hedge-stack, noun-chain,
  invented-acronym, nominalisation, vague-quantifier, mystification,
  dangling-quantifier, subhead-asserts, subhead-clause, unit-spelled-out. The
  ones marked `!notes` do not apply inside speaker notes.

**Development discipline (the owner restates these every round)**

- Report the master sha on its own line every round; never change the master.
- Never produce a list from memory: every conclusion is either read from the
  artefact or marked as an inference (the s22 rule).
- Run gate 0 (`engine.verify_stamp.package_structure_violations`) immediately
  after anything is written to disk.
- Report a failure in the three evidence forms.
- Page text and code carry **no Chinese**; since 2026-10-07 neither does
  anything in the repository.
- Add no audit mechanisms.
- Append one entry per round to the ROADMAP and list the changed files one by
  one.
- After the engine or the server changes, the Desktop MCP process needs a
  Cmd+Q restart.
- PowerPoint: never close a document by index, never quit, never print out;
  documents the tools opened are closed `saving no`; previews use no
  clipboard; the owner clicks every authorisation dialog.

Read the original: docs/SLIDE_WRITING_RULES.md, config/style_rules.md,
engine/text_metrics.py, brand/dwdg/mapping.yaml.

---

## s6 The traps (every one of them measured)

> These traps are the ENGINE's, and the engine is frozen. Several of them
> (shared tags, the think-cell rebuild) have no counterpart on the skill
> route. See the route decision at the top of this file.

1. **What actually corrupted the file on 2026-09-07 was SHARED TAGS, not
   "tags plus oleObject".** The early judgement named both. Read directly: the
   parts a think-cell chart page owns alone are its slide.xml, its chart.xml,
   the embedded xlsb, the oleObject.bin and **its own run of tag parts**.
   Deleting one chart page measurably takes 66 parts with it and leaves the
   531 shared ones, with a clean orphan scan. So the risk in a package-level
   carry is the numbering and ownership of the tags, not the oleObject.
2. **A master page may not be started by duplicating a slide.** The copy
   shares the source slide's oleObject, and the "think-cell data - do not
   delete" shape is locked: the selection pane cannot hit it, Tab never
   reaches it, and it cannot be deleted through the interface. A new page
   carrying think-cell always starts from a blank slide (Title and subtitle).
3. **A think-cell chart takes no typed coordinates: drag it out against a
   temporary rectangle.** The chart's geometry is whatever reads back, and the
   header and the cards are derived from that reading.
4. **The clipboard path lands in the active window.** Before any paste,
   `focus_deck` makes the target deck the active window and verifies it, and
   the open documents are enumerated before and after as a landing guard. That
   is where the consultant's rule "do not copy anything while the tools are
   adding a page" comes from.
5. **`chars_per_line` in the mapping cannot be deleted; live code reads it.**
   80 element declarations across 14 layouts. The readers: engine/render.py:333
   (the capacity warning, which every standalone page passes through),
   engine/render.py:436-439 (**something that is written into the page**: the
   `space_pts` of a gap paragraph is computed from it),
   engine/layout_params.py:130, engine/write_spec.py:127, engine/b_gates.py,
   engine/build_deck.py:556. Of the 698 payloads built so far, **352 shapes
   carry spacing computed from it**. The old handover said it was read only by
   a frozen path; that does not match what is there.
6. **The French-comma premise has one counter-example.** The slide-level OLE
   really does hold a comma in `m_chDecimalSymbol` (direct evidence), so the
   worry about a French install printing 41,0 has a basis. But in the
   measurement of 2026-10-06, after a .ppttc recalculation all 30 numeric
   fields came back with **a full stop and not one comma**, although every run
   carries lang fr-FR. The conclusion: the comma risk lives in think-cell's
   settings but does not fire on every recalculation. Do not treat "it will
   turn into a comma" as settled fact.
7. **Fills cannot run in parallel.** PowerPoint is a single desktop
   application, and `fill` counts the open documents, opens a .ppttc and saves
   "the active one". Two fills at once therefore save each other's work:
   measured 2026-10-06, a probe fill came back holding the page a parallel
   build was making, and that build's own page was refused by the label gate
   ("value label '7(3%)' matches no value of the intent"). **A file lock was
   added 2026-10-07** (`build/pp_io/.fill.lock`, an flock, 120-second wait),
   in the ENGINE and not in the server, because the Desktop agent and a
   terminal session are two processes. **`export_slide_png` took the same lock
   the same day** - it opens a document and saves it as a PDF, competing for
   the same PowerPoint; measured with one fill and one export in parallel, the
   second to arrive waits for the first (tested in both orders). The lock is
   safe to take twice inside one process (it counts, so it cannot deadlock
   itself). **Still unlocked**: `engine/live_deck.export_slide_of_deck` and the
   `export_pdf` call in `engine/assemble_standalone`, which also drive
   PowerPoint.
8. **The numbers on a chart are dead text.** The pipeline deletes think-cell's
   live `<a:fld>` and writes plain text instead, to control the precision (the
   live field prints at think-cell's own precision, "41.0", where the house
   prints "41"). The cost is exact: **when a consultant edits the data in
   think-cell the bars move and the numbers do not.**
   - The repair is `edit_page {op: relabel}`, which prints them again from the
     chart's own cached values. relabel matches the chart part's series back to
     the page's own data **by value** (think-cell reorders the series when it
     rebuilds: measured, a four-series stack came back exactly reversed), uses
     position within a column, and cross-checks against what each label still
     says; anything that does not line up refuses the whole page.
   - **relabel cannot repair the drawing**: it changes text only and moves
     nothing (measured, all 87 shapes identical in position). A chart
     think-cell has rebuilt can come back with its stacking order and its
     colours reset, and such a page has to be re-rendered.
   - A third route was tried - keep the `<a:fld>` and change only the `<a:t>`
     it caches. The field survived and the label followed the data, **but the
     precision did not hold**: the recalculation wrote 45.0 back. So that
     route was not adopted.
9. **Labels float out of the bars because of the COLUMN PITCH, not the number
   of segments.** The 18-page experiment of 2026-10-06: 3/4/5 segments by a
   smallest segment of 3/4/5/7/10, fifteen pages at six columns, and **not one
   of them floated**; varying the column count instead, 8 columns is clean,
   **9 columns floats**, and so do 10 and 12. Converted into a layout-free
   quantity, the **column pitch** (the distance between adjacent category
   label centres) was 0.87 / 0.65 / 0.61 in where the labels stayed in their
   segments and 0.55 / 0.53 / 0.49 / 0.40 in where they floated, so **the line
   is between 0.55 and 0.61**. The premise of the 4 percent gate (a segment
   too small to hold its label) does hold at 3 percent - the smallest label's
   centre sits 9486 EMU above its band and think-cell draws it as a filled
   chip - but it is **not** why the probe page floated, so the gate was **not**
   split by segment count. A column-pitch warning was added 2026-10-07
   (threshold `chart_rules.column_pitch_warn_in: 0.6`, declared in the
   mapping); it warns and never blocks.
10. **A table crossing the body bottom - the class that reached client pages.**
    Four numbers had to meet:
    - **The master draws the table region 354,823 EMU BELOW the body bottom**
      (data_table's `slot_table_region` bottom 6,353,000, body bottom
      5,998,177, footer rule 6,453,188). The mapping's comment says this is
      **deliberate** (the region bottom only has to clear the footer rule); it
      is not a drawing error.
    - The engine pins the table's bottom at **5,998,177**, the body bottom,
      not the region bottom the master draws.
    - **PowerPoint grows the table when it saves**: up to **15,240 EMU**
      (1.2pt) per grid row. Measured on three delivered pages: the 4-row table
      grew **60,960**, the 8-row ones **106,680**, every one an exact multiple
      of 15,240.
    - `footer_clearance_emu: 100000` in the mapping **was read by no code at
      all**, so nothing was checking how far the region sat from the footer.
    The planner used to share every leftover EMU out so the table's bottom
    edge landed exactly on the body bottom, leaving nothing for that growth;
    three pages therefore crossed the line by 60,960 to 106,680 EMU after the
    save, **and all three went out**: wp_part2 slide 16, battery_wp_part4_5
    slides 9 and 10. Two fixes, both in place: (a) the plan keeps **rows x
    15,240** free and takes the same allowance off the height the fit test may
    use, so a table that needs it drops a size or raises its top instead of
    crossing; (b) after the save the **real frame bottom is read back** against
    the body bottom, and a table past it **never gets the .final name**.
    The general lesson: **the frame the master draws is not the frame of the
    finished page** - PowerPoint moves it. Any geometry that sits exactly on a
    line needs a render allowance, and needs reading back after the write.
11. **A layout template carries the speaker notes of the deck it was cut
    from, and that cost a consultant a whole append (2026-10-08).** Measured:
    **11 of the 22** files in brand/dwdg/layouts link a notes slide, and four
    of them are layouts the generator can build - cover_title,
    headed_columns, main_with_sidebar, profile_row_stack. profile_row_stack's
    holds **2,352 characters** of French notes about offshore robot
    inspections. Every page built on those four inherited it. The package
    append walks the page's relationships and had no branch for
    `ppt/notesSlides/`, so it fell to `raise MergeRefused("the page
    references %s, which this path does not know how to move")`, the deck was
    restored from its backup, and nothing landed. Two things kept it hidden
    until a consultant hit it: the package route's two fixtures use a
    data_table page and a chart page, and **neither of those templates
    carries a notes slide**. Fixed at both ends - `build_page` drops the
    inherited notes slide from every page it builds, and `plan_append` drops
    the relationship rather than refusing, so pages built before the fix
    still go in. The general lesson: **a template cut out of a real deck
    brings the real deck's furniture with it**, and a fixture set that
    happens to avoid that furniture proves nothing about the pages that
    carry it.
14. **The master carries another project's identity in its file properties
    (2026-10-12, read only, NOT changed).** Every one of the 22 layout
    templates and the master itself says `dc:creator = Pierre Supau` and
    `dc:title = ShARE template & sample slides`, and carries nine
    `customXml/` parts of SharePoint content-type metadata from the library
    it came out of. Both travel into EVERY page the tool builds and into
    every deck: the page file is a copy of brand/dwdg/layouts/<layout>.pptx
    (build_page.resolve_template) and the deck file is a copy of
    data_table.pptx (live_deck.TEMPLATE, make_empty_deck), and nothing
    anywhere writes docProps or drops customXml. Measured on a page built
    today: creator Pierre Supau, title ShARE, nine customXml parts. What
    does NOT travel: comments (there are none anywhere), notes slides
    (dropped since 2026-10-08), alt text (none on any slide the generator
    builds and none on the layouts), hidden slides (none), shapes outside
    the canvas (none), and the templates' own sample text (replaced slot by
    slot, and unmapped shapes blanked). Alt text DOES carry real names on
    four templates the generator cannot build - person_grid ("Photo de
    profil de Pierre Supau", "Laurent Billes Garabedian"), logo_wall
    (PANDROL, BPI France, Agence francaise de developpement, Invest India),
    labeled_row_stack (Boston Dynamics) and bio_profile - so it is one
    master session away from mattering.
13. **A claim that reaches the footnote through a path nothing collects
    skips every gate (2026-10-09).** The r94 change gave a multi-source
    table one claim per source. They reach the footnote through
    `spec.claims`, and `gates.collect_claims_used` walks `spec.claims` only
    for TABLE claims, so the second and later sources of such a table were
    invisible to the tier gate, the do-not-cite gate and the verification
    gate. Measured on plantest page 6: four research-text sources, ONE
    source-unverified warning. The content table now carries
    `source_claims` and collect_claims_used picks them up; the same page
    then reported four. The general lesson: **a new way for evidence to
    reach the page needs a matching way for the gates to see it**, and the
    count of warnings is the thing to look at, not whether a warning
    appeared.
12. **A field of the wrong SHAPE used to crash five hundred lines away from
    the field (2026-10-09).** Two page_intents in build/standalone carry a
    unit whose `source` is a list of keys; both died on `TypeError:
    unhashable type: 'list'` in the source-map build, and a Desktop run on
    2026-10-08 hit the same thing on a table, where the tool call came back
    FAILED rather than refused. A failed tool call tells the agent nothing
    it can act on, so it guesses. `page_intent.type_problems` now declares
    the shape of every top-level and unit field and checks them at the
    entrance, before anything reads them: the answer names the field, what
    it takes and what came. The table is deliberately narrow: a text field
    refuses a list or a mapping but accepts a number, because YAML reads
    `date: 2026` as an int. Two declarations were wrong on the first pass
    (a series `rows` is a mapping, `colors` may be a list) and the 885-page
    spec regression found both; it is the only thing that could have.

---

## s7 The live examples

> These decks were built by the ENGINE, which is frozen. See the route
> decision at the top of this file.

### wp_part2 (~/Desktop/wp_part2.pptx)

- **33 slides**, of which **18 were built by the tools** (8 to 18, 20, 21, 23,
  25, 26, 30, 33); the rest were made by hand.
- **Slides 1 to 7 are locked** (`locked_pages: [1..7]`): both `render_page
  replace` and `edit_page` refuse them.
- Source store: **80 records** (T1 27, T2 39, T3 14).
- Five deck rules: one source per chart where possible; sources go in the
  footnote as clickable links; where no published figure exists, mark it n/a
  and never estimate; internal figures are labelled DWDG analysis with no link
  and no file named; the same year across all series in one chart.
- Four banned sources: BNEF, Benchmark Mineral Intelligence, SMM, Fastmarkets.
- One file rule: in the costing workbook the consultant supplied, use the
  "Costing - vDWDG" tab only, take percentages only, and let no absolute cost
  figure leave the file.

### battery_wp_part4_5 (~/Desktop/battery_wp_part4_5.pptx)

- **11 slides, all built by the tools**, no locked pages.
- Source store: **20 records** (T1 3, T2 16, T3 1).
- Nine deck rules: every slide ends with a "What this means" statement of at
  most two lines; the country in scope appears on every slide; every figure
  carries a clickable link; figures from our own models are labelled DWDG
  analysis; assumptions are labelled scenario; where a figure cannot be
  sourced, write n.d. and never estimate; **never decide which slides to cut**;
  **never decide which title to use**; the working language is English.
- Six banned sources: BNEF, Bloomberg New Energy Finance, Benchmark Mineral
  Intelligence, SMM, Shanghai Metals Market, Fastmarkets.
- Traces of hand work: slide 10 (the risk table) and slide 5 (the waterfall)
  were both re-rendered; slides 2, 3 and 6 had sources and values changed
  after the client review (see s8).

### battery_wp (build/pp_io/battery_wp/battery_wp.pptx)

- **Seven slides, all built by the tools**: cover, p1 exports, p2 European
  powertrains, p3 demand by segment, p4 the supply waterfall, p5 chemistry,
  p6 storage.
- Source store: **10 records** (T1 2, T2 7, T3 1).
- No deck_settings.yaml (this deck never declared rules of its own).
- **Those seven pages have already been copied by hand into wp_part2 as slides
  1 to 7 and locked there.** So: **do not re-render them.** Changing their
  content is a question for the owner first; wp_part2's `locked_pages: [1..7]`
  will refuse both replace and edit_page, and that lock exists for exactly
  this reason. The deck is kept to preserve their page_intents and sources,
  not as a live deliverable.

Read the original: build/pp_io/live_deck.json,
build/pp_io/<deck>/deck_settings.yaml, build/pp_io/<deck>/research/sources.yaml.

---

## s8 The client's feedback, and the partner review

### The client's ten = seven small changes (2026-09-16) + three awaiting confirmation (2026-09-17)

| # | Item | State |
|---|---|---|
| 1 | Units as abbreviations (MAD bn, EUR, GWh) | **Done**: 7 currency magnitudes added to Unit, 32 entries in unit_names, format_value prints the abbreviation; plus a house-style rule `unit-spelled-out` to catch the spelled form |
| 2 | A single series prints no series name | **Done**: series_names now defaults to on only when there is more than one row |
| 3 | The abbreviation rule written into the rule files | **Done**: style_rules, FORMAT_SUMMARY, SLIDE_WRITING_RULES and PAGE_INTENT all aligned |
| 4 | Second-level bullets by default in the right rail | **Done** |
| 5 | Waterfall coloured by meaning | **Done**: end columns tx2, increases accent3, decreases accent6; the label colour on an increase changed to dk1 (white on light green measures 1.10 contrast, which fails) |
| 6 | White separator lines in tables | **Done** |
| 7 | The rail must not restate the chart | **Done**: a rail-restates-chart soft check reports on every build |
| 8 | On the demand chart, two of the source file's series carry no names | **Awaiting the client**: drawn on the page as one combined segment |
| 9 | The chemistry chart's totals do not match the demand chart (2025: 174 against 280; 2030: 680 against 751), and its own printed percentages do not follow from its values | **Awaiting the client** |
| 10 | The export series for 2020-2023 replaced with the revised values from the 2024 annual report (72.1/84.0/111.3/141.8 to 75.1/87.1/115.4/148.2) | **Changed, awaiting the client**: if the white paper quotes the old values anywhere else they need updating too |

### The partner review of 2026-09-25 (twenty-odd changes)

- **(1) The shape of the content comes before the form of the brief** ->
  RULES IN BRIEF item 6, plus a new section in the writing rules, "What the
  page IS, before what it looks like". **Done**
- **(2) The conclusion is a judgement, not a number** -> folded into the
  existing title item, with the "read it once and ask so what" check. **Done**
- **(3) The brief's data-to-collect is a delivery list** -> RULES IN BRIEF
  item 10, plus a new section. **Done**
- **(4) For a paywalled number, look in a listed company's annual report
  first** -> item 11, plus a new section, "When a number sits behind a
  paywall". **Done**
- **(5) The four items settled on 2026-09-25** -> a and b combined into item
  17, c as item 18, d as item 13; the prose went into two new sections of the
  writing rules. **Done**
- **On the tool side**: that review is what produced `edit_page`'s six ops
  (set_text, set_cell, move, swap, delete, set_notes), `move_page`,
  `delete_page` and `copy_sources`. **Done**
- The red: `brand_exceptions: {warning: "C00000"}` sat at the top of the
  mapping for one day. The owner saw the red on a real deck and **refused it**;
  a negative scale's strong became the template grey and the block was deleted.

---

## s9 Open items

> These are the ENGINE's open items, carried for the record. The live open
> items are in the route decision at the top of this file.

1. **The six master-session items** (listed in s3).
2. **The probe page's labels** (r68_ctl): column pitch 0.53 in, labels floated
   out of the bars on leader lines. It is warned about now; **the page itself
   is not fixed.** Fixing it means fewer columns or two pages.
3. **The tool descriptions are 46,899 bytes** (render_page alone is 22,543;
   measured 2026-10-12).
   The two largest blocks inside are FORMAT_SUMMARY (12,189 characters) and
   LAYOUT_CATALOGUE (6,018). The catalogue has already been split out into the
   `get_layout_catalogue` tool and render_page's description keeps only
   LAYOUT_LIMITS. Whether it can be trimmed further is for the owner to say.
4. **T4 has no definition.** The source store accepts T1 to T4 and UNKNOWN,
   but what T4 means, and whether it may go on a client page, is written down
   nowhere. In practice it is used for our own models and analysis.
5. **Route (c) is recorded as a dead end**: keeping the `<a:fld>` and changing
   only the cached `<a:t>` stays live but cannot hold the decimals (s6.8). Do
   not try it again unless think-cell's template setting is changed in a
   master session first.
6. **Two more paths that drive PowerPoint are still unlocked**:
   `live_deck.export_slide_of_deck` and `assemble_standalone`'s `export_pdf`
   (s6.7).
7. **The chart_full layout is broken** (the other face of master-session item
   1): the pipeline registers it but cannot build it.
8. CLOSED 2026-10-09. The page-number check read the slide number cached in
   the placeholder's `<a:t>`, which every layout template carries from the
   deck it was cut out of and which the package route never recalculates. It
   now reads the FIELD: a slide carrying a `slidenum` field is right by
   construction, because PowerPoint computes it from the position; a
   placeholder that is missing, or that prints a literal with no field
   behind it, still fails. Verified on a six-page copy of plantest.
10. CLOSED 2026-10-09. The deck source store now records a verification:
   `verified_at` and `verified_by_words`, written only by the new
   `verify_sources` tool, which refuses without the consultant's own words
   and refuses a key those words do not name. A verified url source is
   `url-verified` to the gate, so the warning goes and a client page is no
   longer blocked by it. Nothing was migrated: every existing record starts
   unchecked, which is the truth about it. `list_sources` shows the state
   per record and `deck_qa` lists the unchecked ones for the whole deck.
9. **A thesis that drifts from the plan is no longer noticed.** The plan gate
   matches by page number now (s2), which is what makes an edited title
   workable; the cost is that a page whose conclusion has nothing to do with
   its planned thesis builds without a word. The series and the layout are
   still checked. Whether the drift is worth a line of output is for the
   owner to say.

---

## s10 Where things live

> This map predates the skill. `skill/dwdg-slides/` is listed in the route
> decision at the top of this file.

```
brand/dwdg/
  master_all_layouts.pptx        the master, 22 slides, never to be changed
  mapping.yaml                   layout registry + typography + chart_rules + params
  layouts/<layout>.pptx          single-slide templates cut out of the master
                                 (generated; not in the repository)

engine/                          the pipeline (the table in s1)
mcp/server.py                    the MCP layer, 20 public tools (s2 names them)
qa/selftest_*.py                 14 self-tests; all must pass every round
engine/deck_plan.py              the deck plan: storage, checks, shape verdicts
engine/package_merge.py          the clipboard-free append; drops the inherited notes slide
scripts/dev/regress_specs.py     every page_intent re-specced and compared with a baseline
build/regress/specs_rNN.json     those baselines (generated; not in the repository)
qa/fixtures/claims_demo/         the de-identified claim registry the tests read
qa/fixtures/research_demo.md     the de-identified research file the tests read
config/style_rules.md            the 14 house-style rules (feeds the prompts and the gates)
schemas/models.py                every data model (Unit, Claim, TextElement, ...)

docs/
  HANDOFF.md                     this file: the development document in the repository
  SLIDE_WRITING_RULES.md         the writing rules in full (what get_writing_rules returns)
  LAYOUT_LIMITS.md               what cannot be drawn (hand-written; the catalogue reads it verbatim)
  MASTER_SESSION_STEPS.md        the master-session procedure and its lessons
  MASTER_SESSION_TODO.md         the master-session backlog
  RESEARCH_FORMAT.md             what research.md has to look like, and the standing constraint above it
  INSTALL.md                     how to install it on your own machine
  FIRST_DAY.md                   one page for a consultant using it for the first time
  PROJECT_INSTRUCTIONS.md        the block to paste into a Claude Project
  (ROADMAP_v2_revision_01.md     every round's decisions and evidence. Kept on the
                                 owner's machine, not in the repository)

build/                           generated; not in the repository
  standalone/<page>/             each page's intent, spec, claims, final, PNG, build.log
  regress/specs_rNN.json         the regression baseline, one per round
  pp_io/                         the one directory PowerPoint is granted
    .fill.lock                   the one-fill-at-a-time lock (since 2026-10-07)
    live_deck.json               live-deck state: the page table, fingerprints, which page the tools built
    <deck name>/
      deck_settings.yaml         that deck's rules (rules / locked pages / banned sources / file rules)
      deck_plan.yaml             the deck plan: the pages, the hash, whether the consultant confirmed it
      research/sources.yaml      that deck's source store
      backups/                   the copy taken before the deck is changed
      previews/                  the PNG kept after a page is built (3 per slide)
```

`engine/deck_paths.py` is the **one** place that derives those per-deck paths.
Each module used to derive them for itself, and the source store and the
settings file then pointed at different directories: the banned-source check
read a settings file that was not there, refused nothing, and two forbidden
sources went into the store.

Two modules worth a line of their own:

- `engine/layout_catalogue.py`: the layout catalogue is generated from the
  mapping, never written by hand (it was hand-written twice, and drifted from
  the master both times).
- `engine/package_merge.py`: package-level page carry (append/delete/move),
  with the part renaming, the relationship rewriting, the content-type
  additions and the orphan scan all in one place.

---

## A note on the fixtures

The repository carries no client material. Two things the self-tests need are
de-identified copies:

- `qa/fixtures/claims_demo/` from a real project's claim registry
- `qa/fixtures/research_demo.md` from that project's research file

Organisations became Alpha, Bravo, Charlie and so on (the spelled letter: a
shared "Company " prefix would have made two engine heuristics stop
discriminating, the five-letter stem locator and the entity-boundary rule),
people were removed, and the traceable deal detail was neutralised. Every
field, level, entry count and line count is identical to the original, so the
suites check exactly what they checked before: 14 suites, and every one of
them makes the same number of assertions as it did against the real files.

The originals stay on the owner's machine under `claims/` and `research/`,
which the repository ignores. A real project points `--claims` at its own
registry directory.
