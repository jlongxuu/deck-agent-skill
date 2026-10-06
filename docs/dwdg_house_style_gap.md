# House style gap analysis

Compares `docs/dwdg_house_style.md` (the official standard, transcribed from
the October 2023 template deck, pages 3 to 5) against the implementation as of
2026-08-26. Analysis only: nothing in this round changed code or rules.

Standing rules for this comparison, per owner ruling:

- The standard is official; where it conflicts with rules this project derived
  in conversation, the standard wins.
- Existing rules that serve a goal the standard states get the standard cited
  in their `why`, so they stop looking home-grown.
- Rules we added that the standard does not mention are listed with their
  reasons, so a review can tell the CEO's rules from ours at a glance.

Sections: 1 the standard has it, we do not. 2 the standard and the
implementation disagree. 3 we have it, the standard is silent. 4 already
aligned, needs the provenance annotation only.

---

## 1. The standard has it, we do not

### 1.1 Thousands separated by spaces

> "Please use a space to separate the 1000s, to avoid any misunderstanding"
> (p5); "we use spaces between thousands" (p3)

Now: no path in `format_value` or `_trim` inserts separators
([resolve.py:103-127](../engine/resolve.py#L103-L127)). Measured:
`format_value(650000000, COUNT)` renders `650000000`; `format_value(6480, MT)`
renders `6480 Mt`. EUR and UNITS abbreviate (`EUR 650m`, `535k`), which the
standard neither requires nor forbids; the raw-digit paths are the gap.

Lands in: `engine/resolve.py` (`_trim`, `format_value`). Chart datasheet
numbers go to think-cell raw and are formatted by the template's number format,
so the chart side lands in template preparation, not code.

Note the standard also says "Respect local number format: decimal point is a
period (full stop) in the US and the UK, and it is a comma in many non-English
speaking countries" (p5). A locale switch is implied for non-English decks;
the house default (period + space-thousands) is what the code should emit
unswitched.

Auto-checkable: yes. A rendered-text scan for `\d{5,}` unbroken digits is a
one-line gate, and a unit test pins the formatter.

### 1.2 Consistent decimal places

> "Put the same number of decimals, and the relevant one, depending on your
> data accuracy" (p5)

Now: `_trim` strips trailing zeros per value independently
([resolve.py:126-127](../engine/resolve.py#L126-L127)), so `1.6` and `1.75`
can sit side by side. Nothing knows a claim's accuracy.

Lands in: `engine/resolve.py` for prose; `engine/render.py` for datasheet
rounding; "the relevant one, depending on your data accuracy" needs a
precision field on the claim, which lands in `schemas/models.py` and the
registry format.

Auto-checkable: the same-count half yes (compare decimals across one page's
rendered figures); the relevant-count half only once claims carry precision.

### 1.3 American English

> "We use American English / We write program and not programme" (p3)

Now: nothing. No style rule, no prompt line, no check. (The active en-GB
stamping is the sharper half of this and is listed as conflict 2.1.)

Lands in: `config/style_rules.md` (new rule; a phrase list of common British
forms: -ise/-isation verbs, -our nouns, programme, whilst, amongst; `match:
phrase` catches the list, full spelling coverage is out of scope for a regex),
which feeds prompts and gate together by the existing mechanism.

Auto-checkable: partially. A wordlist catches the common cases; it cannot
prove a text is American English.

### 1.4 Font size rules

> "Default text size is 12. It cannot be less than 10 and can not be more than
> 16." / "Title size is 22 and it cannot change, except for title-only slides"
> / "Source size should be 8" / "Core text size must be the same within a
> slide" (p4)

Now: sizes ride along when postprocess clones template prototypes
([postprocess.py](../engine/postprocess.py), the palette mechanism) and are
otherwise carried silently by the template. Nothing measures them, in the
template or in the output. Note the capacity estimate in revision_01 section 4
assumes 12pt lines; if 14 or 16 is used (p3 explicitly invites it), the
line-count ceiling changes, so the capacity gate and this rule are coupled.

Lands in: `qa/qa_pptx.py` (new check: read run sizes per slot, assert title 22,
source 8, body within 10..16 and uniform per slide); slot-role knowledge is
already in `mapping.yaml`. Template verification is a one-off at layout build
time (U3 acceptance).

Auto-checkable: yes, fully. Run sizes are attributes in the slide XML.

### 1.5 Chart rules (p5, the full set)

None implemented. Broken out because they land in different places:

| Rule (abridged; full text in the style doc) | Lands in | Auto-checkable |
|---|---|---|
| Remove grid, remove axis when possible; not too many axis labels | Template prep at layout build (think-cell renders from the template chart); for native charts, chart XML | Partial: native chart XML shows `majorGridlines` and axis deletion; think-cell's rendering lives in its OLE data and only the template chart part can be inspected |
| Chart title Arial 12 bold centered; units below, 12 italic #6C6C6C | Template prep; `qa_pptx.py` for the slot shapes that carry chart headers in our layouts | Yes for slot shapes |
| Half page: font 10, title 12. Full page: font 12, title 14 | `mapping.yaml` needs a per-layout chart-fraction declaration; then `qa_pptx.py` | Yes once declared. See AMBIGUITY (f) in the style doc first |
| Total or average highlighted in a different colour | `engine/render.py` plus a series flag (`is_total`) in `schemas/models.py`; whether .ppttc can set a per-series fill needs verifying against `ppttc-schema.json` before promising | Partial |
| Labelled bar charts horizontal; avoid vertical text | Layout vocabulary and `when_to_use` (D10 selection input); a gate can warn when a mapping declares a vertical bar chart with labels | Yes at spec level |
| Data labels on bars, markers on lines | Template prep checklist; native chart XML check | Partial, same split as gridlines |
| Rank your data (when appropriate) | Already done for the stacked layout (rows written largest first, F3); "when appropriate" is judgement and lands in the spec-writer prompt | No, judgement |
| Two charts with same units at the same scale, or one graph | Future multi-chart layouts; cross-slot gate comparing declared scales | Yes for native charts once two charts exist on a page; think-cell computes its own scales, so tc charts need the scale pinned in the template |
| Waterfall charts when appropriate | Layout vocabulary, Phase 4 backlog. The D6 survey found zero waterfalls in the 211-page deck, so no mined evidence exists; the standard supplies the mandate the survey could not | No, judgement |

### 1.6 Avoid subtitles

> "Avoid using subtitles" (p3)

Now: the built layout carries `slot_left_header` and `slot_right_header`,
renamed per D4 from template placeholders that PowerPoint itself names
"Subtitle 29", and `write_spec` fills them on every page. The standard also
defines formatting for "Subtitles and secondary titles" on p4 (AMBIGUITY (b)
in the style doc): it discourages them and specifies them at once.

Lands in: RESOLVED, ruling A7 in the style doc. Decorative subtitle strips are
never generated; column headers are structure and stay. Auto-checkable now: a
gate can refuse any full-width text shape in the strip band below the title.

### 1.7 One slide, one idea, written into the title

> "1 slide = 1 idea, the idea is written into the title" (p3)

Now: `title_writer` writes assertion or open titles by genre (roadmap decision
3.10) but nothing states the one-idea rule.

Lands in: `prompts/title_writer.md` and `prompts/filler.md` why-text, citing
the standard. A one-idea check is judgement, not pattern.

Auto-checkable: no.

### 1.8 The colour palette

> Ten swatches with roles (p4): #00C259, #008F43, #D3F2E1, #CFFFE2, #262626,
> #6C6C6C, #2683C6, #75B6E5, #FFC000 (twice)

Now: no palette exists anywhere in the repository. Heatmap colour bands are
already an open item (N4) waiting on exactly this kind of input; native
rendering (D8, N12) will need it too.

Lands in: a new `brand/dwdg/palette.yaml` once AMBIGUITIES (c), (d), (e) in
the style doc are answered; three of the ten swatch-to-role mappings are
ambiguous in the source, including a duplicated #FFC000.

Auto-checkable: the palette itself is data, not a check; once it exists,
colour conformance of native-rendered elements becomes checkable.

### 1.9 Fonts

> "Core text: Arial" / "Titles: Trebuchet MS - size 22, green #00C259" (p4)

Now: carried by the template, never verified. If the template drifts, nothing
notices.

Lands in: `qa/qa_pptx.py`, same mechanism as 1.4 (typeface attributes sit
beside size attributes in the run properties).

Auto-checkable: yes.

---

## 2. The standard and the implementation disagree

### 2.1 en-GB against American English

> "We use American English" (p3)

Now: every generated run is stamped `en-GB`
([postprocess.py:65](../engine/postprocess.py#L65), `TEXT_LANG = "en-GB"`;
CLI default [build_page.py:244](../engine/build_page.py#L244)). en-GB was
chosen against the template's inherited fr-FR, and American English was never
considered. British proofing marks American spellings, so the standard's own
example word `program` gets a red underline under our current stamp, which is
the exact symptom the stamp existed to remove.

Change: default becomes `en-US` in both places, SETUP/README wording follows.
`--lang` already exists for other decks.

Auto-checkable: yes, `qa_pptx` can assert the lang attribute on generated runs.

### 2.2 Raw digit runs against space-separated thousands

The same fact as 1.1, filed here too because the current output actively
violates the rule rather than merely lacking a feature: `650000000` and
`6480 Mt` are on-page renderings the standard forbids.

### 2.3 Header slots against "avoid subtitles"

The same tension as 1.6. RESOLVED, ruling A7: the discouraged element is the
full-width decorative strip, which the pipeline has never generated; the
column headers it does generate are structure and stay. No code change.

---

## 3. We have it, the standard is silent

Everything below stays unless the CEO strikes it; each entry says why it
exists so he can.

**The claim layer as a whole**: every figure a reference, unknown ids blocked,
perimeter conflicts blocked, tier gates, do-not-cite, automated numbered
footnotes. Reason: evidence integrity, roadmap decisions 3.6 and 3.7. The
standard governs how slides read, not how figures are sourced; these rules
answer a different question and no conflict is possible by construction.

**`no-dashes` (block)**: no em or en dashes. Reason: dash-spliced clauses read
better as sentences (which also serves the standard's short-sentence rule),
and dashes break the pipeline's ASCII hygiene.

**`negation-contrast` (block)**: state what something is. Ours entirely.

**`hedge-stack` (warn)**: one hedge is enough. Loosely serves "easy to
understand"; kept as ours.

**`vague-quantifier` (block)**: a word where a number belongs asserts a size
the research has not established. Serves the claim layer; also loosely serves
"Data should appear clearly to support the idea" (p3).

**`invented-acronym` (block)**: no abbreviation absent from research.md.
Serves the claim layer's no-invention discipline.

**Figures-as-words blocked** ("two thirds", "double"): part of the claim
layer.

**Shares rendered as the word "percent"**: our choice in `format_value`; the
standard is silent on percent notation.

**Capacity gates** (line estimates, section 4 of the revision note): ours, physical
necessity.

**ASCII-only and CJK-free output QA**: ours, pipeline hygiene
(`qa_ppttc.py`, `qa_pptx.py`).

---

## 4. Already aligned; annotate the provenance

These need no behaviour change. They need the standard cited where they are
defined, so they stop looking like our own inventions (owner ruling, point 3).

| Ours | Standard (page) | Where the citation lands |
|---|---|---|
| `summary-opener` rule: open with the finding | "Go straight to the main idea" is the heading of the writing rules (p3) | `config/style_rules.md` why-text |
| `noun-chain`, `nominalisation` rules | "Write short sentences, easy to understand (subject + verb + subject complement)" (p3) | same |
| `mystification` rule: one pass, no re-reading | "easy to understand" (p3) | same |
| Numbered footnote pipeline, superscript markers, sources line | "Sources are into the footnote¹" (p3), demonstrated with a superscript marker and a "Source : 1. ..." line, source size 8 (p4) | README claim-layer section |
| postprocess clones template prototypes, never inserts text boxes | "Don't insert text boxes > they are not formatted / Copy/paste a template text box" (p4) | README pipeline section; also corroborates F7/F8 |
| Two block styles, head and body | "Use 2 levels of bullets preferably" (p4) | revision_01 section 3 or README |
| Decimal point is a period | "decimal point is a period (full stop) in the US and the UK" (p5) | resolve.py comment |
| Stacked rows written largest first | "Rank your data (when appropriate)" (p5) | README operating rules (currently credited to F3 alone) |

One tension inside the aligned list: the D7 ruling allows a build mode that
creates native shapes for parameterised layouts (the TAM funnel). The standard
says not to insert text boxes because they lose formatting. These do not
strictly conflict: the standard addresses a person typing into PowerPoint, and
a build mode that clones formatting from a template element satisfies its
reason while breaking its letter. Flagged so the CEO rules once instead of it
surfacing later as a surprise.

---

## Open questions for the CEO: none

The list this section held is resolved; nothing needed the CEO. Every former
entry, with what settled it:

1. Subtitles: owner ruling A7. Decorative strips are never generated, column
   headers stay. The distinction was measured, not assumed: the discouraged
   object is the full-width strip inherited identically by 72 delivered pages;
   our headers are half-width and track their columns.
2. Swatch mappings: template geometry (the brace shapes) plus the actual fills
   plus the theme part. Two swatch labels are typos; the palette authority is
   the DWDG theme itself. Rulings A5, style doc Part II item 6.
3. Chart title size: practice data supports the body/title pairing. Rule A2.
4. When 12 yields to 14/16: practice data; statement pages only. Rule A1.
5. Locale: the standard's own local-format sentence is the rule. A4.
6. D7 build-mode tension: dissolved by the standard's own stated reason. A8.

The resolutions live in `docs/dwdg_house_style.md` Parts II and III; the
sections above stand as the record of what the gaps were before measurement.
