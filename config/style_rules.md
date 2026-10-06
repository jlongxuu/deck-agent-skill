# DWDG house style rules

The one file to edit when generated text reads wrong. It feeds two places at
once, so a rule added here needs no code change:

    prompts   the `why` text is injected into the filler and title prompts, so
              the model is told before it writes
    gates     `match` and `pattern` compile into a checker that runs after it
              writes, so nothing gets through on a bad day

Both matter. A prompt alone drifts and cannot be verified. A gate alone means
every run wastes a retry on a rule the model was never told about.

A standing principle that is not a regex rule (owner ruling 2026-09-01,
the c445 pattern): **the thesis carries judgement, the claims carry
evidence.** A P3-grade analyst conclusion is blocked as a cited claim on
client pages, but the point it makes may be stated by the thesis in its
own words and backed by the P1/P2 claims underneath. Confirmed behaviour:
the tier gate reads claims_used only (chart refs + prose {{references}} +
declared claim fields); a thesis with no reference triggers no tier gate.
Writers: never cite a P3 claim to smuggle its sentence in - say the
judgement plainly in the thesis and cite the evidence.

## Format

Each rule is a `##` heading holding the rule id, then key lines, then the
reason, then examples. Keys:

    severity   block   the page is refused and the model retries
               warn    reported, the page still builds
    match      chars   any single character in `pattern`
               regex   Python regular expression, case insensitive
               phrase  literal strings, one per line in `pattern`
               manual  cannot be detected, prompt only
    pattern    what to look for. Use \uXXXX escapes for punctuation so the file
               stays readable in any editor
    allow      optional, one line, comma separated: words the rule does not
               apply to (the common abbreviations on invented-acronym, owner
               ruling 2026-09-15); extend the line, no code change
    scope      optional. Where the rule runs, comma separated. An entry names
               a path segment, so `insights` covers every block inside it and
               `notes` covers every note. Prefix an entry with `!` to exclude
               it. Omit the key and the rule runs everywhere

### What `notes` is, and which rules bind it

`notes` is not slide copy. It is the model's message to the operator saying
what it decided and why: which claim it left out, which comparison had no id
behind it, why a figure in vehicles is kept away from a chart in Mt. Nothing in
it reaches PowerPoint.

That splits the rules in two.

Rules about **what the page asserts** must not run on notes. A note has to be
able to name a figure that no claim carries, precisely in order to explain that
it was left off the page, and it has to be able to say "this is in units, not
Mt" because that is the accurate way to state a mismatch. Enforcing the page's
evidence discipline on the explanation punishes the model for explaining
clearly, which is the only thing notes are for. These carry `scope: !notes`:

    summary-opener        a note may legitimately open by naming its subject
    negation-contrast     contrast is the natural form for explaining a mismatch
    vague-quantifier      a note describes magnitude, it does not assert it
    invented-acronym      prompt-only, listed here so the split is complete
    meta-text             a note says "this page leaves X out"; the page never does

Rules about **whether prose is readable** stay on notes, because a note nobody
can read is worthless. These carry no scope:

    no-dashes  hedge-stack  noun-chain  nominalisation  mystification

The same split governs the checks in `engine/llm.py` that are not style rules:
`number-without-claim`, `duplicate-unit` and `scope-conflict` skip notes, while
an unknown `{{claim_id}}` is still an error wherever it appears.

Measured before the split: five of six models spent a retry on a note, three of
them on the identical phrase `is in units, not Mt`. When three independent
models reach for the same construction and all three are refused, the rule is
being asked the wrong question.

Write `why` as an instruction to the model, since that is where it ends up.
Keep `bad` and `good` to one line each; they are the clearest part of a prompt.

---

## no-dashes

severity: block
match: chars
pattern: \u2014\u2013

why: Do not use em dashes or en dashes. Use a comma, a colon, or two
sentences. A dash almost always marks a clause that would read better as its
own sentence.

bad: Germany dominates the pool \u2014 30 percent of the total.
good: Germany dominates the pool, at 30 percent of the total.

---

## negation-contrast

severity: block
match: regex
pattern: (?:^|[\s(\"'])[\w\-']+(?:\s+[\w\-']+){0,8},\s*not\s+(?!least\b|only\b|just\b|yet\b|even\b)\w|\brather than\b|\binstead of\b

scope: !notes
why: State what something is. Do not define it by naming what it is not. The
construction adds a clause without adding information, and it reads as a
rhetorical tic. This covers "X, not Y" in any position, "rather than" and
"instead of".

bad: The moat is the in-plant position, not the processing technology.
bad: Robots run for hours, not shifts.
bad: A supplier case rests on field reliability rather than on cell price.
good: The moat is the in-plant position.
good: Robots run for hours per charge.

History, not part of the rule text (the parser drops paragraphs after the
examples): widened 2026-09-10 after the form came back on a page. The old
pattern needed one of a fixed list of verbs before the "X, not Y", so "run
for hours, not shifts" and a bare head "Hours, not shifts" passed, and the
softer forms "rather than" / "instead of" were never covered.

---

## meta-text

severity: block
match: phrase
pattern:
  read each
  read the
  what we compare
  this page
  this slide
  the table shows
  the chart shows
  as shown
  overview of
  summary of

scope: !notes
why: No sentence on the page explains how to read the page. The reader sees
the table, the chart and the headers; a line that tells them where to look or
what is being compared carries no finding. If a slot has nothing to say,
leave it empty.

bad: Read each column as a route.
bad: What we compare
good: Entry routes

The list is a starting vocabulary (owner ruling 2026-09-11); extend it here,
one phrase per line. It runs on every slot the reader sees; notes are the
model's message to the operator and never reach PowerPoint, and "this page
leaves out X" is the natural way to write one (the 2026-09-11 scan of the
bcm_full specs found the phrase only in notes, never on a page).

---

## summary-opener

severity: block
match: regex
pattern: (?:^|(?<=[.!?]\s))\s*(?:in summary|in short|overall|ultimately|broadly|at its core|it is (?:worth|important) (?:noting|to note)|this (?:highlights|underscores|suggests that)|the key takeaway)\b

scope: !notes
why: Open with the finding. A slide has no room for a sentence that announces
a conclusion is coming, and a reader who has to pass through one loses the
point twice. This applies at the start of a sentence; the same words mid
sentence are usually fine.

bad: Ultimately, the key takeaway is that Germany leads the pool.
good: Germany leads the pool.

---

## hedge-stack

severity: warn
match: regex
pattern: \b(?:may|might|could|can)\s+(?:potentially|possibly|perhaps|arguably)\b

why: One hedge is enough. Stacking two says nothing twice and hides whether
the claim is a finding or a guess.

bad: This could potentially reduce cost.
good: This may reduce cost.

---

## noun-chain

severity: warn
match: regex
pattern: (?<![\w,])(?-i:(?!(?:the|a|an|its|our|their|this|these)\s)[a-z]{4,}(?:\s+(?!(?:of|in|for|to|and|or|is|are|was|were|with|from|by|at|on|that|which|than|then|when|while|will|would|have|has|had|been|but|not|the|its|this|these|those|their|our|your)\b)[a-z]{4,}){4,})(?=\s+(?:is|are|was|were|will|has|have))

why: Break chains of five or more unbroken nouns into a phrase with a verb
or a preposition. A reader has to hold the whole chain before knowing which noun is
the subject.

bad: Production scrap pool volume forecast accuracy is improving.
good: The forecast for scrap pool volume is getting more accurate.

Two notes on the pattern, both from a false positive on "a signal that
Moroccan scrap volumes will grow".

Every regex rule is compiled case insensitively, so a bare [a-z] matched
capitalised words and a proper noun no longer broke a chain. The word atoms are
wrapped in (?-i: ) so they are genuinely lower case. A chain that starts with a
capital still fires, one word later, which is the same finding.

The connector list now holds subordinators and auxiliaries, not only
prepositions. "that" joined two nouns into one chain when it in fact ends the
noun phrase before it.

---

## invented-acronym

severity: block
match: manual

scope: !notes
why: Do not create an abbreviation that does not appear in research.md. Expand
any abbreviation on first use, except the common ones on the allow list below,
which are used as they are. If a term is long, use fewer words rather than
initials.

allow: EU, UK, US, USA, EV, BEV, PHEV, OEM, LFP, NMC, GWh, TWh, kWh, MW, GW, BESS, CAM, R&D, CEO, IP, ROI, CO2

bad: The PIR-PCR conversion ratio (PPCR) holds at 1.4.
good: The ratio of production scrap to end-of-life scrap holds at 1.4.

---

## nominalisation

severity: warn
match: regex
pattern: \b(?:the|a|an)\s+\w+(?:tion|ment|ance|ence|ity)\s+of\b

why: Use the verb. Turning an action into a noun adds words and moves the
actor out of the sentence.

bad: The implementation of the model was completed by the team.
good: The team built the model.

---

## vague-quantifier

severity: block
match: phrase
pattern:
  significant
  significantly
  substantial
  substantially
  considerable
  considerably
  robust
  meaningful growth
  strong performance
  a number of
  various
  far exceeds
  far exceed
  far above
  far below
  well above
  well below
  vastly
  dramatically
  markedly
  large majority
  vast majority
  overwhelming majority

scope: !notes
why: Give the figure, and cite the claim it comes from. A word standing where a
number belongs asserts a size the research has not established, and it is not
made safe by being imprecise. If no claim carries the figure, the comparison
does not go on the page.

bad: The pool has grown significantly since 2023.
good: The pool fell from 7.17 Mt to 6.48 Mt between 2023 and 2025.

---

## mystification

severity: block
match: manual

why: Write for an intelligent reader outside this industry who reads once and
does not read back. If a sentence needs a second pass, cut it or split it. Do
not compress by stacking jargon; compress by removing whole clauses.

bad: Structural PIR scarcity underwrites the merchant spread through
metallurgical grade arbitrage.
good: BCM sells clean scrap at a premium because mills cannot get it
elsewhere.

---

## dangling-quantifier

severity: block
match: regex
pattern: \b(?:as|of|at)\s+(?:roughly|about|around)\s*(?=[,.;:)]|(?:and|or|but|with|which)\b)

scope: !notes
why: A quantifier with nothing after it is the stump of a deleted figure.
When title-restated or any edit removes a number, the sentence must be
rewritten, not left holding "stated as roughly and ...". If the figure is
gone, the quantifier goes with it.

bad: The cost comes from one industry estimate, stated as roughly and with the volume undisclosed.
good: The cost comes from one industry estimate whose volume assumption is undisclosed.

---

## subhead-asserts

severity: block
match: phrase
pattern:
  already
  proven
  strong
  leading
  best
  ready
  built for
  in place
  why
  therefore
  shows that
  means that

scope: subhead, left_header, right_header
why: A subhead, a chart header or a rail header only names what the block
under it holds. It carries no judgement, no conclusion and no praise; the
judgement belongs to the title. Write the object and its dimension.

bad: Four capabilities already in place, built for export
good: Morocco's automotive platform by capability

The list is a starting vocabulary (owner ruling 2026-09-15); extend it
here, one word or phrase per line. The rule runs only on the subhead and
the two chart-page headers (mapping slots subhead, left_header,
right_header).

---

## subhead-clause

severity: block
match: chars
pattern: ,

scope: subhead, left_header, right_header
why: no comma in a subhead: put units, years or scope in brackets, for
example 'Pack capacity (kilowatt hours)'. A subhead is one phrase; a unit, a
year, a year range, a region or a scope qualifier goes in round brackets,
never after a comma, and two clauses never share a subhead.

bad: Pack capacity, kilowatt hours
good: Pack capacity (kilowatt hours)

Further forms (owner ruling 2026-09-15): "Announced routes (2025 to
2026)", "Scrap production by country (Mt)"; a list of aspects is joined with
"and", never with commas.

---

## unit-spelled-out

severity: block
match: phrase
pattern:
  percent
  per cent
  gigawatt hours
  gigawatt-hours
  megawatt hours
  megawatt-hours
  kilowatt hours
  kilowatt-hours
  terawatt hours
  terawatt-hours
  million tonnes
  million tons
  thousand tonnes
  thousand tons
  kilotonnes
  million euro
  million euros
  millions of euros
  billion euro
  billion euros
  billions of euros
  million dollars
  billion dollars
  million dirhams
  billion dirhams
  millions of dirhams
  billions of dirhams
  kilometres
  kilometers
  square metres
  square meters

why: Units print as abbreviations, the way the chart header prints them (owner
order 2026-09-16): percent -> %, gigawatt hours -> GWh, megawatt hours -> MWh,
kilowatt hours -> kWh, terawatt hours -> TWh, million tonnes -> Mt, thousand
tonnes -> kt, million euro -> EUR M written with the euro sign, billion euro ->
EUR bn with the sign, million dollars -> $M, billion dollars -> $bn, million
dirhams -> MAD M, billion dirhams -> MAD bn, kilometres -> km, square metres ->
m2. The abbreviation stands only next to a figure with a unit: "3.5 million
vehicles" is a count and keeps the word.

bad: Lithium iron phosphate takes about 50 percent of passenger vehicle demand after a 1.2 billion euro expansion.
good: Lithium iron phosphate takes about 50% of passenger vehicle demand after a EUR 1.2bn expansion (with the euro sign).

