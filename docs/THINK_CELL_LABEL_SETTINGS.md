# Where think-cell keeps the chart label settings, and what the pipeline can do per page

Research note, 2026-09-15 (owner order). Read-only: no code changed, master
untouched (sha256 b039d48e...). Three settings were on the master hand-session
list and were withdrawn because they are per-page judgements while the master
is global (the BCM scrap page prints 2.1 / 0.9 / 0.2, its percentages are
shares of one pool, and its series labels sit well because the stack has no
empty segment). This note answers three questions: where the settings live,
whether a build can change them per page, and what rule would decide per page.

## 1. Where the settings live

Read from brand/dwdg/master_all_layouts.pptx (slide 1 "Chart 7", slide 16
"Chart 12"), the split template brand/dwdg/layouts/stacked_column_with_insights.pptx
and one built page (european-battery-demand-could-reach-demand-10.final.pptx).

A think-cell chart is three kinds of part:

| part | what it holds | label settings? |
|---|---|---|
| ppt/embeddings/oleObjectN.bin (OLE compound file, 423 KB on slide 1, 274 KB on slide 16) | think-cell's own data model, serialised as XML inside the stream: root / CSmartGrid / CContainerSE / CSequenceChartSE with m_strName chart_main | YES, all of them |
| ppt/tags/tagN.xml, one per think-cell shape (45 on slide 1, 35 on slide 16) | a single tag THINKCELLSHAPEDONOTDELETE with a shape id | no |
| ppt/charts/chart1.xml (OOXML chart, 8.7 KB) | a placeholder chart, numFmt General sourceLinked | no |

Inside the data model:

- Number format (decimals): `m_precAbsoluteScalar` (segment value labels),
  `m_precAbsoluteSum` (total labels) and `m_precRelativeScalar` (percentage
  labels), each with `m_nDecimalDigits17909`. Today: 1, 1 and 0 (suffix `%`)
  on both master charts, and the same three values in the built page.
- Percentage in the segment label: the label text is a list of text
  variables (CVariableSource / CTextVariable). Slide 1 carries a relative
  (percent) variable per segment beside the absolute one (275 variable
  sources, formats such as `5%`, `29%`), slide 16 carries none (212 sources,
  no percent format). The read did not isolate one boolean that switches it;
  it shows up as the presence of the percent variables. Pinning the element
  needs a controlled experiment: toggle the setting in PowerPoint on a scratch
  copy, save, diff the two models.
- Series labels: one `CSequenceChartDataSeriesLabel` object per series,
  referenced from `CSequenceChartDataSeries.m_scdserlabel` (slide 1: 9 series,
  9 labels; slide 16: `m_scdserlabel idref="0"`, no label objects). Each label
  carries its own `m_rectPosition`, `m_elabelplace` and `m_bAutoPlaced`.
  The position choice (first column / last column / legend) is therefore a
  per-object setting; its enum values were not decoded in this read.

## 2. Is there one copy per page?

Yes. The split keeps the master's OLE part byte for byte
(layouts/stacked_column_with_insights.pptx oleObject7.bin == master
oleObject7.bin). At fill time think-cell reads that template copy, writes a
NEW model into the page (the built page's part is 102 KB, model 72 KB, 2
series, 2 series labels) and keeps the template's settings: decimals 1 / 1 /
0 and percent variables present on the built stacked page. After the fill
every page has its own model, and PowerPoint's own duplicate (slide 16 from
slide 1) also got its own copy. A change on the master therefore reaches only
pages built after the next split; it never reaches pages already built.

## 3. Can a build change them per page?

Four paths, judged:

| path | works? | cost | risk |
|---|---|---|---|
| A. .ppttc field | no | none | none. The contract is string / number / percentage / date per cell plus `fill` (which think-cell ignores, measured 2026-09-13). There is no number format, label content or label position field. |
| B. Patch the per-build template copy before the fill (build/pp_io/<page>/_template/<layout>.pptx, the file the .ppttc `template` field names) with a SAME-LENGTH byte substitution inside the OLE stream, e.g. `m_nDecimalDigits17909 val="1"` to `val="0"` in m_precAbsoluteScalar and m_precAbsoluteSum | plausible, unmeasured | small: one patch function, one intent flag, one selftest | the OLE is a compound file whose streams appear to carry length prefixes; a same-length edit keeps the container valid, a different-length edit does not (no compound-file writer is installed). think-cell's tolerance for a patched model is unknown until one fill and one human open-verify prove it. Gate 0 cannot see inside the OLE, so think-cell's parser is the only machine check; a bad patch surfaces as a dialog or a silently ignored setting. The provenance gate checks the layout before the copy, so a patched copy is not refused; that is a gap to close before this path is used, or the patch must be recorded next to the page (as_built). |
| C. Remove the percent variables or the series labels by patching | not by bytes | | changes the stream length; needs a compound-file rewrite. Not recommended. |
| D. Edit the model after the fill | no | | labels are rendered shapes; think-cell re-renders only when it touches the chart. Model and shapes would diverge. |
| E. Layout variants (the supported way) | yes, proven: slide 16 IS slide 1 with series labels removed and percent dropped | one master page per variant, one row in layouts.yaml and mapping.yaml, gate scopes and selftests grow by one layout | none beyond the hand-session cost; the architect picks the variant at write_spec (layout selection is role based). |

Recommendation: decimals per page through path B after one measured
experiment (patch a scratch copy, fill a scratch page under
DWDG_LIVE_DECK_STATE, gate 0, human open-verify); percent and series labels
through path E (one more stacked variant, "stacked_column_plain", percent off
and series labels off, or with a legend), chosen per page by the rule below.
Until either lands, the generator's warning line stays and the consultant
corrects in PowerPoint.

## 4. Decision rule per page (implemented 2026-09-15 as the defaults in engine/chart_labels.plan_from_series)

Inputs already in the intent: `series.rows` (values), `series.columns`,
`parts_of_one_total`, and the column order after `order_series_columns`.

1. Decimals. Print none when every plotted value (all segments and, for a
   stack, all column totals) is an integer; otherwise print one. A chart is
   one label set, so the rule is per chart, never per label. 800 / 1100 /
   1300 prints 800; 2.1 / 0.9 / 0.2 prints as it is; 2.5 / 3 / 4 prints
   2.5 / 3.0 / 4.0.
2. Percentage. Print it only when the stack is a decomposition:
   `parts_of_one_total: true`, more than one series, every row a
   non-negative share of the same total (the BCM pool by country). Do not
   print it for a construction (a base row plus a range or delta row, the
   Morocco announced-capacity page), for a single series (always 100
   percent) or for a comparison of unrelated series.
3. Series labels on an empty segment. After ordering, if every series has a
   value in the first column, labels beside the first column stand (the BCM
   case). If any series is null or zero in the first column: a decomposition
   takes the legend variant; a construction, whose rows are present in every
   column by definition, keeps the labels, and a null there is a data error
   the generator should refuse with the row and column named. "Last column"
   is not an option: after descending order it has the same hole as often as
   the first.

## 5. Controlled experiment (2026-09-15) and the path taken

Owner order: before any of the above, test the postprocess route, since the
labels are text shapes after the fill and postprocess already edits text
shapes. Done on a scratch copy of the built page
european-battery-demand-could-reach-demand-10.final.pptx; the deck and the
master were not touched.

What a label is on the page: a think-cell tagged text box whose paragraph
holds PowerPoint FIELDS (`a:fld type="datetime'...'"`, the type string
carrying think-cell's format), one field for the value, a line break, a
bracket run, a field for the percentage, a bracket run. The rewrite replaced
the paragraph content by plain runs ("800.0" + "(62%)" became "800").

| step | result |
|---|---|
| rewrite eight labels, save | gate 0 PASS; python-pptx reopens; PowerPoint's own render (clipboard PNG export) shows 800 / 500 / 300 / 2,000 / 1,300 / 1,100 with no decimals and no percentages |
| open in PowerPoint, read the labels without touching the chart | the edited text stands; `saved` flag true; no dialog |
| select the think-cell frame (AppleScript `select`) | the edited text stands; no dialog |
| move the frame (AppleScript, top + 10 pt) | think-cell reacted: the frame came back to its position under a new name (Chart 9 became Chart 7), the label boxes were re-centred on the shorter text (offsets moved by 52387 / 76200 EMU), the TEXT stayed "800"; `saved` flag false; no dialog |
| save-as a copy and read it | labels are plain runs, positions re-laid by think-cell, think-cell's model still holds the template formats (800.0, 62%, decimals 1 / 1 / 0), gate 0 PASS |

Reading: think-cell treats the label text as the user's text once it is no
longer a field and keeps it through selection and re-layout. The model and
the page disagree, which matters only if think-cell regenerates the label
text: a data refresh, a number-format change in the think-cell UI, or a fresh
fill. The pipeline never re-fills a finished page; render_page and edit_page
rebuild from the intent and run the rewrite again. A mouse drag in the
PowerPoint UI was not part of the experiment (AppleScript selection and move
only); the owner's own drag on a page is the remaining check.

Path taken (owner ruling 2026-09-15): engine/chart_labels.py rewrites the
labels after the fill (build_page finishing flow, standalone) and on a
finished deck page (live_deck.edit_page op chart_labels); the plan is decided
in engine/page_intent from the series unit fields decimals / percentages /
series_names with the defaults of section 4, and every label is matched to a
value of the intent before it is rewritten (an unmatched label refuses the
page). Paths B and E of section 3 are not pursued.
