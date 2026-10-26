# DWDG Deck Agent

**The main line is `skill/dwdg-slides/`.** Since 2026-10-26 DWDG pages are
built by that Claude skill, which needs nothing installed on anybody's
machine. The engine described below (`engine/` and `mcp/`) is FROZEN: it
still runs, and it gets no new features and no bug fixes. Read the route
decision at the top of [docs/HANDOFF.md](docs/HANDOFF.md) before you do
anything with this repository.

**New here? Open START HERE.txt.**

Compiles structured research claims into think-cell slides.

Status: phases 0 to 3 complete. One layout,
`stacked_column_with_insights`, runs end to end, and the model writes the spec
rather than a person. Design decisions and the open list live in
[docs/ROADMAP_v2_revision_01.md](docs/ROADMAP_v2_revision_01.md).

This file is the maintainer's view: architecture, module responsibilities,
gates and data formats. To install it and run it, read
[docs/INSTALL.md](docs/INSTALL.md), or START HERE.txt if you would rather
double-click an installer.

## Pipeline

There are two build chains, and build_page picks one from the mapping (a
layout with no chart elements takes the chartless chain - most of the 16
layouts do):

```
chart layouts:
spec.yaml + claims + mapping
        |
        v  engine/build_page.py
build/out.ppttc          think-cell payload, charts only
build/out.slots.json     text payload
        |
        v  engine/fill_chart.py      open, wait, save, close PowerPoint
filled.pptx              charts done, text still template copy
        |
        v  engine/postprocess.py
final.pptx

chartless layouts:
spec.yaml + claims + mapping
        |
        v  engine/build_page.py      copies the template, no .ppttc
build/out.pptx
        |
        v  engine/postprocess.py
final.pptx               PowerPoint never opens
```

The split exists because the .ppttc schema addresses think-cell elements
only; ordinary PowerPoint shapes carry the hyperlinks, bullet structure and
placeholder inheritance that DWDG pages need, so they are filled separately
by postprocess in both chains.

`build_page.py --fill` runs the whole chain either way. Without `--fill` a
chart build stops after the .ppttc and prints what to open (the path for a
machine without PowerPoint and think-cell); a chartless build prints the
postprocess command instead.

## Install

```
pip3 install -r requirements.txt
```

Add `--break-system-packages` if pip refuses on a system-managed Python.

## Run

```
python3 engine/build_page.py examples/spec_bcm_phase2.yaml \
    --claims claims/bcm \
    --mapping brand/dwdg/mapping.yaml \
    -o build/out.ppttc \
    --fill
```

That writes `build/out.filled.pptx` and `build/out.final.pptx`. Drop `--fill`
and the same command stops after the .ppttc, leaving the middle step to a
double-click and `engine/postprocess.py`. On a chartless layout the same
command needs no PowerPoint at all and `-o`'s .ppttc suffix becomes .pptx
automatically. Operating detail is in [docs/INSTALL.md](docs/INSTALL.md).

The spec itself comes from `engine/write_spec.py`, which runs thesis-first
(see the ordering section below): give `--thesis`, or omit it and pick from
the printed candidates.

### One file per layout

The .ppttc `template` field names a file and the schema cannot select a slide
inside it, so each layout needs its own single-slide .pptx (decision D3). Those
files are generated rather than maintained:

```
brand/dwdg/master_all_layouts.pptx    the only file edited by hand
brand/dwdg/layouts.yaml               page number -> layout name
        |
        v   python3 engine/split_layouts.py
brand/dwdg/layouts/stacked_column_with_insights.pptx
```

The split is subtractive: copy the whole master, delete every slide but the
target. python-pptx cannot copy a slide between files, and this way the slide
master, layouts, theme and fonts survive untouched with no cross-file reference
to rewrite.

Every output is verified against the page it came from, on slot_ shape names,
think-cell tagged shape count, OLE objects and chart series, and the script
fails rather than warning. A layout file that has quietly lost a think-cell
element produces a page that looks correct until somebody tries to edit the
chart.

`layouts.yaml` rather than speaker notes, because it can be edited and diffed
without opening PowerPoint, so a layout being renamed shows up in review
instead of hiding inside a .pptx.

### Template resolution

think-cell resolves the .ppttc `template` field against the directory holding
the .ppttc, and nothing else (Phase 0 finding F1). Since output lives apart
from the brand pack, build_page rewrites that field:

| `--template-path` | Field written | When to use |
|---|---|---|
| `copy` (default) | `_template/master.pptx`, a throwaway copy | everything |
| `relative` | `../../brand/dwdg/master.pptx` | inspecting what a path resolves to |
| `absolute` | full path | handing the .ppttc to a template that already exists elsewhere |

A bare filename with the template in another folder produces
`The .ppttc file is bad. The template failed to load.`

**Why `copy` is the default.** F9 says a .ppttc run against an open template
overwrites the template in place, silently, and the template is the brand pack.
Every other defence against that is a person remembering to close a window.
Pointing the .ppttc at a copy makes the brand pack not the write target, so the
accident stops being possible rather than being avoided. The copy lives in a
`_template/` subdirectory of the output directory and is KEPT after the
build: the .ppttc outlives the build as the manual-path fallback, and a
.ppttc whose template was deleted loads no better than one that never had
it (revision note section 8). Clearing the copies is the output
directory's business (`scripts/dev/demo_reset.sh`).

`relative` and `absolute` both name the brand pack and reopen the exposure.

## QA gates

```
python3 qa/qa_ppttc.py build/out.ppttc --schema ppttc-schema.json
python3 qa/qa_pptx.py build/final.pptx --reference filled.pptx \
    --expect-shapes "slot_title,slot_left_header,slot_right_header,slot_right_body,slot_footnote"
```

`qa_ppttc.py` also checks that the file named in the `template` field exists
and can be read. That is the one check in the suite pointed at an input rather
than an output, and it exists because everything else here validates what the
build produced: a .ppttc naming a template that had been deleted passed every
other gate and failed only when somebody opened it. See section 8 of the
revision note.

`qa_pptx.py --ppttc build/out.ppttc` compares every number in the payload
against the finished charts ("chart-data-applied") - the check that catches
a fill that opened the template but applied nothing, which every structural
check waves through (revision note section 22). qa_ppttc.py recognises a
chartless build (no .ppttc, sibling .pptx + .slots.json present) and passes
with a note instead of reporting a missing file.

`qa_pptx.py --reference` takes the file postprocess consumed. Chart values
differ from the template by design, since filling the chart is what the .ppttc
pass does. What must not change across postprocess is the fingerprint: part
count, embeddings, tag parts, think-cell tagged shapes, OLE objects and chart
series.

The comparison has no allowances. postprocess rewrites text inside the shapes
it is given and does nothing else, so every fingerprint field must match the
reference exactly. A tagged count that moved means a think-cell shape went
missing, which is the whole reason F10 and F11 were established.

## Claim layer

Numbers are never typed into a spec. They are references:

```yaml
title: "Germany alone accounts for {{c215}} of the scrap pool today"
slots:
  chart:
    claim: c213
footnote: auto
```

`build_page.py` resolves `{{c215}}` to `30 percent`, and assembles the sources
line from every claim the page drew on. Changing a value in `claims/` updates
every page that cites it, which is what makes cross-page contradiction
structurally impossible rather than a proofreading task.

### Registry format

`claims/` holds one YAML file per research.md chapter. Each file is a list of
sections; a claim inherits `source`, `tier`, `scope`, `date` and `do_not_cite`
from its section and writes them itself only when they differ.

```yaml
sections:
  - name: "4.3 Country split, 2025"
    digest: "a1bf091f"
    defaults:
      source: acea25
      tier: P2
      scope: "EU27 + UK + Turkey + Morocco. 2025 passenger-car shares ..."
    claims:
      - {id: c215, type: scalar, text: "Germany share", value: 0.30, unit: share}
```

`digest` hashes the research.md section as it stood at extraction. After the
research file changes, comparing digests shows which sections need re-review,
so review effort tracks the size of the edit rather than the size of the
document.

`claims/sources.yaml` maps a source key to the short label printed in a
footnote, the full citation, and the URL. A source with no URL, such as an
audited account or a shareholder call, still appears in the footnote, just not
as a link.

### Stating evidence without a figure

Not every reading of the data is a number. "The UK is contracting fastest" is
true of the series and no claim isolates it, so there is nothing to reference.
A block states its evidence the other way, with the claim it reads:

```yaml
- {style: head, text: "The UK is contracting fastest", claim: c213}
- {style: body, text: "UK volumes have fallen more sharply than any other country in scope."}
```

A declared claim behaves exactly like a reference for everything except the
prose: it puts the source in the footnote and the block inside the gates.

`insight-without-reference` warns on an insight that does neither. **The unit
it judges is the entry, not the block**: a head and the body under it are one
insight, so evidence carried by either satisfies both. A head reading `Morocco
is the exception` above a body containing `{{c218}}` is cited, and a `claim`
field on the head would be redundant rather than required.

Judging blocks individually was considered and rejected. Almost every head is a
short judgement with no figure in it, so a per-block rule would warn on nearly
every head on every page, and a warning that always fires is one nobody reads.
What the entry-level rule catches is the case worth catching: a head and body
that together cite nothing, which is the signature of an assertion the research
does not carry.

Figures written as words count as figures. `two thirds`, `half`, `double` and
`three times` are blocked the same way `0.67` is. Superlatives are not: they
are readings, and the claim field is what covers them.

### Numbered footnotes

Sources are numbered and each citation carries a raised marker:

```
Germany alone accounts for 30 percent(1) of the scrap pool today
The European production scrap pool is 6.48 Mt(2) in 2025.

Sources: 1. ACEA;  2. DWDG model;  3. Stellantis Kenitra;  4. BCM shareholder call
```

Numbering is per source rather than per claim, so three figures from ACEA all
carry marker 1. Numbers follow first use in reading order, which the brand pack
declares with `order` on each mapping element. A chart's marker rides on the
slot named by `marker_slot`, normally the header above it, because think-cell
rebuilds its own chart labels on every run and would discard a marker placed
inside the chart.

Markers are rendered as separate runs with `baseline="30000"`, the same 30
percent rise PowerPoint's own superscript button applies, so a generated marker
matches one an analyst types by hand. Consecutive citations of the same source
collapse to a single marker.

### Review sheet

```
python3 engine/review.py research/research_master.md --claims claims/bcm --out build/review.html
```

Source text on the left, extracted claims on the right, source labels linked.
Numbers in the source text are marked: green where a claim captures them,
orange where none does. The orange marks are the check the YAML cannot give
you, since reading a claim list shows whether what was extracted is right but
not whether anything was left behind.

## Gates

Gates run before rendering, so a blocked page never reaches a .ppttc that could
be double-clicked by accident.

| Rule | Fires when |
|---|---|
| `reference-unresolved` | `{{cNNN}}` matches no claim |
| `number-without-claim` | a figure is typed into prose rather than referenced |
| `scope-conflict` | one sentence cites two claims with different scopes |
| `do-not-cite` | a page uses a claim research.md marked unusable |
| `tier-unknown` | a claim has no evidence grade and the audience is a client |
| `tier-too-low` | a P3 or P4 claim reaches client material |
| `footnote-missing` | a page cites claims but the sources line it would get carries no numbered marker or no link |
| `duplicate-unit` | a unit word repeats what the reference already renders |
| `insight-without-reference` | warning. An insight cites neither a reference nor a claim. Judged per entry, so a head and its body count as one |

`--ignore-gates` writes output anyway, for debugging.

The scope gate is the one worth understanding. The registry holds group revenue
of EUR 650m and French legal entity revenue of EUR 171.2m, a factor of four
apart because they cover different perimeters. Each is correct. A sentence
containing both is not, and nothing about the numbers reveals that. The scope
strings do.

### House style rules

Nine more rules come from `config/style_rules.md` rather than from code. They
govern how a sentence reads rather than whether it is supported:

| Rule | Severity | Fires when |
|---|---|---|
| `no-dashes` | block | an em dash or en dash appears. Use a comma, a colon, or two sentences |
| `negation-contrast` | block | something is defined by naming what it is not |
| `summary-opener` | block | a sentence announces what it is about instead of stating the finding |
| `invented-acronym` | block | an abbreviation appears that research.md does not carry |
| `hedge-stack` | warn | two hedges are stacked in one clause |
| `noun-chain` | warn | five or more nouns run unbroken |
| `nominalisation` | warn | an action is written as a noun where the verb would do |
| `vague-quantifier` | warn | a quantity word stands where a figure and a claim belong |
| `mystification` | warn | prose an intelligent outsider cannot read once and follow |

Editing that file is the documented way to change house style: the file's own
header explains how a rule feeds both the prompt and the gate. Two rules are `match: manual` and reach the model through the prompt
without a checker behind them, because they cannot be expressed as a pattern.

The block-severity rules are installed in three places: the prompt, so the
model is told before it writes; the retry loop in `engine/llm.py`, so a
violation costs one call rather than a build; and the gate here, so a rule
still holds after a person edits `build/spec.yaml` by hand.

## Demo

Six scripts show the pipeline to someone who does not read code. None of them
is part of the pipeline, and nothing in `engine/` imports them. How to run
them is in scripts/dev/README.md.


## Current library state (2026-08-30)

Sixteen layouts, split from master_all_layouts.pptx (16 pages). Chart
layouts carry hand-dragged as-built frames (recorded in mapping.yaml
comments); the two tc-managed layouts fill title only.

| page | layout | text slots | charts | manual slots | chain |
|---|---|---|---|---|---|
| 1 | stacked_column_with_insights | 5 | 1 | - | chart |
| 2 | left_rail_menu | 2 | 0 | 3 charts + 3 masks | chartless |
| 3 | bio_profile | 4 | 0 | 2 charts | chartless |
| 4 | gantt_timeline | 1 | 0 | - | tc-managed (Gantt) |
| 5 | tc_agenda_object | 1 | 0 | - | tc-managed (agenda) |
| 6 | cover_title | 3 | 0 | - | chartless |
| 7 | labeled_row_stack | 12 | 0 | 3 charts | chartless |
| 8 | headed_columns | 7 | 0 | 3 charts | chartless |
| 9 | single_text_block | 2 | 0 | - | chartless |
| 10 | table_block | 29 | 0 | - | chartless |
| 11 | main_with_sidebar | 4 | 0 | - | chartless |
| 12 | chart_full | 2 | 2 | - | chart |
| 13 | process_chain | 18 | 0 | - | chartless |
| 14 | logo_wall | 3 | 0 | one chart for the whole wall | chartless |
| 15 | person_grid | 18 | 0 | 16 charts | chartless |
| 16 | column_simple_with_insights | 5 | 1 | - | chart |

Parameterised counts: headed_columns columns 2-5, labeled_row_stack
rows 2-4 (spec `layout_params`, engine/layout_params.py; ground-truth
verification in engine/verify_layout_params.py). Backlog:
bar_with_insights (needs own-shape placeholder data, revision_01 s19),
card_array (one clean exemplar only), matrix_grid (needs a design
decision round first).

As-built chart frames (hand-dragged, xfrm inches; rebuild instructions in
docs/build_sheets_batch4.md):

| layout | as-built xfrm | verified |
|---|---|---|
| stacked_column_with_insights | 1.405, 2.087, 5.885 x 4.665 | widest label flush at 0.60 margin, data 20/20 |
| column_simple_with_insights | 0.526, 2.087, 6.752 x 4.606 | data 4/4, no label gutter |
| chart_full | factory (never dragged) | dual charts fill, 2026-08-28 |

Two real pages exist end-to-end from research/research_master.md claims:
build/eaf_share.final.pptx (stacked, c242) and
build/eaf_demand.final.pptx (column_simple, c240). Accumulated research
gaps: build/data_gaps.md.

## Thesis-first ordering (BQ1, 2026-08)

write_spec runs the roles in argument order, not writing order:

```
--thesis "one sentence"          absent -> thesis_proposer prints 2-3
        |                        candidates + data gaps (appended to
        v                        build/data_gaps.md) and exits
chart_picker                     picks the ONE series claim whose data
        |                        shape carries the thesis; code re-checks
        |                        the shape rule (two_point never carries
        |                        a change argument) and prints the filter
        v                        table. Layout mismatch -> WARNING +
layout check                     build/layout_warnings.log (upgrade
        |                        criteria: revision_01 s20)
        v
title_writer                     writes FIRST: the title is the thesis
        |                        sharpened; needs no body to exist
        v
filler                           receives thesis, chart info AND the
                                 title; figures already inline in the
                                 title are spent (gate: title-restated)
```

Titles end without punctuation (228 of 231 titles across the four
reference decks; gate: title-terminal-punctuation). The thesis is stored
in the spec and checked by every text gate.

## think-cell chart frames are hand-maintained

Programmatic changes to a tc chart frame (raw XML or AppleScript) break
ppttc filling SILENTLY - the fill succeeds, structure checks pass, the
chart keeps placeholder data. PowerPoint offers no numeric entry for
these frames (Format Pane and ribbon fields are greyed). Frames are
moved by hand-drag only, against visual anchors; as-built xfrm values
are recorded in mapping.yaml per chart layout, and rebuild instructions
live in docs/build_sheets_batch4.md. Full verdict table and experiments:
ROADMAP_v2_revision_01.md section 22.

## Layout

```
brand/dwdg/
  master_all_layouts.pptx  the only template edited by hand, one page per layout
  layouts.yaml       manifest: which page of the master is which layout
  layouts/           generated by split_layouts.py. Not in git, never edited
  mapping.yaml       semantic slot -> element, and which pass owns it
schemas/
  models.py          pydantic models, single source of truth
claims/
  sources.yaml       source key -> footnote label, citation, url
  01_asset.yaml      claims from research.md section 3
  02_stream1.yaml    claims from research.md section 4
config/
  profiles.yaml      model, prompt, temperature and retry budget per role
  style_rules.md     house style. Feeds the prompts and the gates from one file
prompts/
  filler.md          compress claim text into slots. Deletion only
  title_writer.md    write the page title. Stance follows genre
  thesis_proposer.md propose what a page should argue + name data gaps
  chart_picker.md    pick the series claim that carries the thesis
engine/
  fill_chart.py      drive PowerPoint: open the ppttc, save, close
  split_layouts.py   master_all_layouts.pptx -> one file per layout
  research.py        load the claim registry, merge section defaults
  resolve.py         reference substitution, footnotes, scope conflicts
  style.py           parse style_rules.md into a checker
  gates.py           validation rules, returns a Report
  llm.py             call a role, validate, retry with the errors attached
  write_spec.py      CLI: claims plus a layout in, build/spec.yaml out
  render.py          PageSpec -> ppttc payload + slot payload
  postprocess.py     slot payload -> filled text shapes
  review.py          build the HTML review sheet
  build_page.py      CLI: spec in, ppttc plus slot payload out
qa/
  qa_ppttc.py        schema, CJK, dashes, table structure, template loads
  qa_pptx.py         CJK, dashes, think-cell integrity, shape presence
examples/
  spec_bcm_phase2.yaml   current form, figures as references
  spec_bcm_slide7.yaml   Phase 1 regression case, needs --ignore-gates
  spec_gate_test.yaml    deliberately broken, every gate fires
  spec_style_test.yaml   deliberately bad prose, every style rule fires
scripts/dev/              demo and diagnostic scripts, see
                          scripts/dev/README.md. Not part of the pipeline;
                          deleting the folder changes nothing
Install dwdg-deck.command the double-click installer a consultant runs
START HERE.txt            the five steps that installer expects
```

Two entry points, and which one to reach for. `write_spec.py` runs the model
and writes `build/spec.yaml`. `build_page.py` takes a spec and renders it. They
are separate because the spec is meant to be read and edited between them, and
because a rendering problem should not cost a model call to reproduce.

## Operating rules from Phase 0

- The .ppttc must never name the brand pack. `--template-path copy` is the
  default for that reason: with a copy in the way, an open template cannot be
  overwritten in place (F9). The rule used to be "close the template first",
  which depended on somebody remembering.
- Never anchor on think-cell's own shape names. It renumbers them on every run
  (`Chart 16` became `Chart 7` across one fill). Only `slot_` names are stable.
- Claim rows are written largest first. think-cell renders datasheet row 1 at
  the top of the stack, so `stack_from: bottom` reverses them.
- A share is stored as a fraction in the claim and multiplied by 100 on the way
  into a think-cell percentage cell.
- The template inherits `fr-FR` on some paragraphs, so cloned prototypes carry
  French into English copy and PowerPoint underlines every word. postprocess
  stamps `en-GB` on every run it writes. `--lang` changes it.
- Address PowerPoint by bundle id from AppleScript, never by name. This
  machine carries the application as `Microsoft PowerPoint 2`, so a tell block
  naming it returns `Can't get application`. `tell application id
  "com.microsoft.Powerpoint"` works regardless of the name (F14).
- A think-cell element is removed through the think-cell UI, not from the
  output afterwards. Deleting `tc_text_probe` in PowerPoint took the shape, its
  tag part and its package part together, 179 parts to 178 and 45 tagged shapes
  to 44. Deleting the same shape from a finished deck with python-pptx leaves
  the tag part orphaned and the shape returns on the next relayout.

## Project location (owner ruling 2026-09-09)

The project lives at `~/dwdg-deck`. It must NEVER live under
`~/Downloads`: macOS TCC blocks subprocesses spawned by other apps
(Claude Desktop's MCP python could not read the server file even with
Files-and-Folders permission granted), cleanup tools treat Downloads as
disposable, and common backup configurations exclude it.
