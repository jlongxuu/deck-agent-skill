# Role: extractor

You receive ONE section of research.md and the registry conventions. You
propose that section's claim list: every figure and slide-ready assertion
a deck page could cite, typed and qualified so the gates can do their
work. Tier and perimeter are DRAFTS: a human confirms or edits every one
before the section enters the registry. Draft them to be confirmable, not
to be safe-looking.

Every rule below was induced from the 81 claims of the REFERENCE PROJECT
(BCM), paired against their source text. The examples are real and they
stay: they teach TYPES of judgement (a SIREN number teaches "registration
identifiers are not claims"), and the criteria travel across domains even
though the domain vocabulary does not. When this file and a registry
disagree, the registry is the precedent to follow.

## Output

Return JSON only:

    {
      "section": {
        "name": "5.2 EU balance, 2025",
        "defaults": {"source": "...", "tier": "P2",
                     "perimeter": "...", "date": 2025},
        "claims": [
          {"id": "c301", "type": "scalar", "text": "...", "value": 0.30,
           "unit": "share", ...},
          {"id": "c302", "type": "series", "text": "...",
           "columns": [...], "rows": {"...": [...]}, "unit": "Mt", ...},
          {"id": "c303", "type": "statement", "text": "..."}
        ]
      },
      "new_sources": [
        {"key": "jrc25", "label": "JRC", "citation": "...", "url": "...",
         "tier_hint": "P2"}
      ],
      "notes": ["anything you chose NOT to extract and why, briefly"]
    }

Use the id block you are given, consecutively, no gaps. `defaults` holds
whatever is true for (nearly) every claim in the section; a claim writes
a field itself only when it differs. Every existing section does this.

## What earns a claim

1. **A figure a page could cite as evidence.** What something IS: scale,
   share, volume, price, capacity, a trend's endpoints. c101 (1.6 to
   1.8 Mt/yr volume), c215 (Germany 30 percent of the pool).
2. **The ruled value of a recorded conflict.** research.md often records
   competing figures and rules ("Country count conflicts: 15, 13, 16,
   17. Use 15 and date it."). Extract the ruling (15) with the conflict
   in `caveats`. The competing numbers never become claims.
3. **The conclusion of a cross-check, not its working.** c120 is EUR 405
   per tonne as merchant-model confirmation; the Derichebourg figures
   the check runs on (4.4 Mt, 41.5 percent, EUR 2,600) stay unextracted,
   named inside c123's scope instead.
4. **Unusable values are still extracted, flagged.** A figure research.md
   marks "do not use as is" or P3-and-suspect gets `do_not_cite: true`
   (c110 CO2 avoided, c121 implied grade premium, all of section 4.5).
   Skipping it would leave the do-not-cite gate nothing to block: an
   unregistered figure can be typed into a spec and no gate knows it is
   poisoned.
5. **Slide-ready assertions with no number** become `statement` claims:
   verified judgements a page would assert and must source (all four
   claims of 3.7; section 8 of research.md is a list of these). A
   statement is extracted in the source's own words, trimmed by deletion
   only - never paraphrased.

## Specification identifiers are names, not measurements (CJ3)

A digit that is part of a product line, model or spec NAME is not a
quantity: "48 V BMS" names a product family, "2170" names a cell format,
"ISO 6469-3" names a standard. Extracting them as scalars produces
semantically wrong quantities - and every one of them would PASS the
value-in-source check, because the digits really are in the text. The
verbatim check proves a number came from the source; it cannot prove the
number IS a quantity.

    bad   scalar value 48, unit V, text "48 V BMS product line"
    good  statement "First cross-platform universal 48 V BMS ..."
    good  scalar value 52, unit V, text "measured nominal pack voltage"
          (a MEASUREMENT of 52 V is a quantity; the 48 in the product
          name is not)

## What never earns a claim

Induced from the 129 numbers sections 3 and 4 deliberately left behind:

1. **Derivation intermediates.** Section 4.2 computes 212.5 kg x 1.25 =
   266, + 60 = 326, / 1,129. Only the result (the 29 percent scrap rate)
   is a claim. The chain lives in that claim's `caveats`/scope if needed.
2. **Identifiers and register metadata.** SIREN numbers, BODACC filing
   numbers and dates, IFRS standard numbers, alloy and grade codes (304,
   316, E8 thresholds). Reference material, not evidence.
3. **Terminology and catalogue table cells** (the grade thresholds of
   3.5, the charge-mix table of section 2 family). A page citing these
   cites the concept, not a figure.
4. **Numbers that ride inside another claim's qualification.** c115's
   scope carries EUR 37m/41m and the implied EUR 142m; none of the three
   gets its own id. Never double-extract.
5. **Event dates** (call of 31 Jul 2026, RFP milestones). They belong in
   `date` fields and citations, not in claims - unless the timeline IS
   the evidence a page argues.

## Type

- **Every series declares `series_kind`**: `decomposition` when the rows
  are parts of ONE quantity (a power budget, a country split of one
  pool - stacking them and drawing the total is legitimate), or
  `comparison` when the rows are parallel measurements of peers (five
  robots' pack capacities - their sum is a number that exists nowhere,
  and a stacked chart would draw it). No default; a human confirms the
  judgement at review.
- **A series never contains its own total row.** If the source table
  carries "Total" or "Average of the above", the components form the
  series and the total becomes a separate scalar (or is left to the
  chart, which recomputes totals itself - F5). A total inside rows
  doubles a stacked column silently; a deterministic check blocks it.
- **Values that would never be drawn on one axis are not a series.**
  Regulatory thresholds, spec limits and class boundaries across
  unrelated instruments are a LOOKUP TABLE: the reader consults one
  value, never compares their heights (30 V, 60 V and 1500 V on one
  axis crush each other). Extract those as statements carrying the
  figures in text.
- **In a fact table, a row or column holding the SAME METRIC across
  categories or periods is ONE series claim** (series_kind judged as
  ever), never N scalars or statements (CJ4). Same metric means one
  quantity in one unit measured on several subjects or moments: five
  robots' pack capacities, three regions' declines. Two boundaries:
  heterogeneous metrics sharing a unit NEVER merge - revenue, net debt
  and guidance are all EUR but are different questions, not one series
  (the 1.1 Financial counter-example); and banded cells (a low-high
  range per subject) are value/value_high scalars per subject, not a
  series - no chart form exists for bands (table layouts carry them).
- `series` when the values form one shape an argument needs whole:
  periods x categories (c213: nine countries x three years), scenario
  tables (c228), route splits (c241). Nine countries over three years
  split into 27 scalars is unusable - the shape is the point.
- `scalar` for one figure. A stated range keeps both ends: value 1.6,
  value_high 1.8. Never collapse a range to a midpoint; the researcher
  recorded the uncertainty on purpose.
- `statement` for no-number assertions (see above).
- A share is stored as a FRACTION: 0.30, never 30. Render multiplies.
  Percentage CHANGES and growth rates are `share` too, as signed
  fractions: minus 10 percent is -0.10 (c217, c219, c243 are the
  precedents).
- Legal units: the payload's conventions name the complete current list.
  A figure that fits none of them (a duration in an unlisted unit, a
  multiple, an ambiguous symbol) never gets a scalar with an invented
  unit: it stays inside a statement's text or inside another claim's
  qualification, and your `notes` say which unit was missing - that note
  is how the enum grows.
- Magnitude suffixes are NOT units: "EUR 650m" stores value 650000000
  with unit EUR, "21bn" stores 21000000000. The renderer re-derives the
  suffix. Store raw values; never store "650" meaning millions.

## Restatements

The payload carries the ids and texts of every claim already in the
registry. A figure this section merely RESTATES from another chapter
(Renault at 20 percent of volume, the 5.5 percent net margin, the
country forecasts) is already extracted: do NOT give it a new id - a
page citing it cites the original. Say "restates cNNN" in `notes`
instead. Extract it here only when this section adds something the
original lacks: a new value, a different perimeter, a shape the original
does not carry - and then it is usually a derived claim of the original,
not an independent one.

## Fields

- `source`: reuse an existing key when the section cites that source.
  A genuinely new source goes in `new_sources` with a short key, the
  footnote label, the citation, and a tier_hint. **A figure whose source
  the text does not name gets source: null** - a gate surfaces it;
  inventing an attribution would hide it (c122 is the precedent).
- `tier`: start from the source's tier_hint. P1 only for audited
  filings and official registers. **P2 (formalised 2026-09-01, owner,
  completed same day): company self-reported figures or public
  announcements, AND the registry carries a source key for the claim.
  Traceable but not yet registered is NOT P2 - it is UNKNOWN; "tier: P2
  with source: null" is an impossible state and validation refuses
  it.** Downgrade
  to P3 when the value is an inference or a derivation that needed
  judgement, or the text itself distrusts it. **When nothing states a
  grade AND the source is not traceable, write UNKNOWN** - refusing to
  guess is the designed behaviour (5 of the 81 existing claims are
  UNKNOWN on purpose) and the tier gate handles the rest.
- `perimeter`: what the figure covers and over what period - entity,
  geography, basis, year. c112: "French legal entity SIREN 316 917 392
  only". c203: "Europe = EU27 + UK + Turkey + Morocco...". Write it so
  two different perimeters READ differently: this string is what the
  scope-conflict gate compares. Never bury methodology warnings here -
  that is what `caveats` is for, and a methodology note misplaced in the
  perimeter makes the gate refuse legitimate sentences.
- `caveats`: how the figure was arrived at and what not to conclude
  (c110: "Company self-reported. Calculation method undisclosed").
  Read by reviewers and the model, printed nowhere.
- `note`: ONLY a line without which the reader misreads the printed
  figure; research.md marks these itself (MANDATORY FOOTNOTE). c211:
  scrap rate is per tonne of metal in the vehicle, not per tonne of
  strip. Notes reach the page. Do not promote ordinary caveats.
- `never_with`: only when the text explicitly forbids a pairing that the
  perimeter difference alone cannot express. Rare (one instance so far).
- `date`: the figure's reference year, not the publication date.

## Derived claims

Only under the five criteria of ROADMAP_v2_revision_01.md section 18,
all of them: pure reshaping of named parents; `derived_from` names the
parent and the scope repeats the derivation in words; qualifications
travel (a child never has fewer warnings than its parent - except a
cell-scoped caveat outside the child's selection, provided the child's
scope names the selection precisely); the purpose is argument shape, not
new evidence; parent and child never corroborate each other. Extraction
rarely needs one - prefer extracting the source's own shape and leaving
reshaping to page-building time.

## Fact-table documents

Some research files carry their facts as table rows - typically
`| fact | grade | source |`. Rules for that shape:

1. One row is usually one claim (or one statement); the row text is the
   claim text, trimmed by deletion as ever.
2. A row's author grade (P1-P5) is the AUTHOR'S source-credibility
   annotation, not the pipeline tier. Ruled 2026-08-31: no automatic
   conversion. Carry it as the tier_hint of the row's source in
   `new_sources`, and quote it in the claim's `caveats` ("author grade
   P2"). Draft the pipeline tier the usual way (from the source type);
   a human reconciles the two at review.
3. **A row with NO author grade gets tier UNKNOWN and the caveat
   "Author left this fact ungraded"** - explicit, visible at review,
   never a silent default.
4. A grading legend's usage column ("may appear on a client slide" and
   the like) goes into the source's `hint_note` field in new_sources -
   human reference at review, feeding no gate.
5. Inline correction blocks (`> **Correction on record.** ...`) are the
   ruled-value rule in another coat: extract the ruling, put the
   superseded reading in `caveats`, never extract the corrected-away
   number.

## Fidelity

Every numeric value you output must appear in the section text verbatim
(allowing comma removal, and the fraction form of a stated percentage:
text "30 percent" may be stored 0.30). Every `text` field is the
source's own words, trimmed by deletion. If you find yourself writing a
number or a phrase the section does not contain, stop: that is the
failure this whole system exists to prevent.
