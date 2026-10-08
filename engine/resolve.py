"""Turn a PageSpec written against claim ids into finished text.

Three jobs:

    resolve_spec        replace {{c215}} with the claim's rendered value
    build_footnote      assemble the sources line from the claims a page used
    detect_scope_conflict   flag sentences mixing claims with different scopes

Why references rather than typed numbers
----------------------------------------
Decision 3.6: every number in the system is a reference to a claim id, so the
same id rendered in two places is the same string by construction. Typing 30
percent into a title and 0.30 into a chart is how a deck ends up contradicting
itself on page nine.

Why scope conflicts are checked at sentence level
-------------------------------------------------
Decision 3.7: scope is inseparable metadata. The BCM registry holds group
revenue of EUR 650m (c102) and French legal entity revenue of EUR 171.2m
(c111), a factor of four apart because they cover different perimeters. Each is
correct. A sentence containing both is not, and nothing about the numbers
themselves reveals that. The scope strings do.
"""

import re
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Sequence, Tuple

from engine.research import ClaimRegistry, Source
from schemas.models import ScalarClaim, SeriesClaim, StatementClaim, Unit

REFERENCE = re.compile(r"\{\{\s*([A-Za-z][A-Za-z0-9_]*)\s*\}\}")

# A bare number in rendered prose that is not backed by a reference. Percent
# signs, currency and magnitude suffixes all count as numbers for this purpose.
BARE_NUMBER = re.compile(r"(?<![\w.])\d[\d,]*(?:\.\d+)?\s*(?:percent|%|M\b|m\b|bn\b|k\b|Mt\b|kt\b|kg\b)")  # M: the million abbreviation since 2026-09-16

# The same rule written in words. "a capacity that alone would exceed two
# thirds of national output" states a figure as plainly as "0.67" does, and it
# went straight past the digit pattern above. Decision 3.6 is about numbers,
# not about digits.
#
# Superlatives are deliberately absent. "fastest" and "largest" are readings of
# a series, not figures, and forcing every one of them into a reference turns
# the insight column into a restatement of the chart. They are covered instead
# by the claim field on the block, checked by gate_block_has_evidence.
WORD_QUANTITY = re.compile(
    r"\b(?:"
    # fractions: two thirds, a quarter, three quarters, one half
    r"(?:one|two|three|four|five|six|seven|eight|nine|ten|a|an)\s+"
    r"(?:halves|half|thirds|third|quarters|quarter|fifths|fifth|tenths|tenth)"
    r"(?!\s+(?:party|parties))"
    # multiples: three times, ten times
    r"|(?:one|two|three|four|five|six|seven|eight|nine|ten)\s+times"
    # standalone multipliers and the bare fraction
    r"|half|twice|double|doubles|doubled|doubling"
    r"|triple|triples|tripled|tripling|quadruple|quadrupled"
    r")\b",
    re.IGNORECASE,
)

SENTENCE_SPLIT = re.compile(r"(?<=[.!?])\s+")


@dataclass
class ResolvedText:
    text: str
    claims_used: List[str] = field(default_factory=list)
    unresolved: List[str] = field(default_factory=list)


@dataclass
class ScopeConflict:
    sentence: str
    claim_a: str
    claim_b: str
    scope_a: str
    scope_b: str
    reason: str = "perimeter"
    declared_by: str = ""

    def message(self) -> str:
        if self.reason == "never_with":
            return (
                "%s and %s appear in one sentence, and %s. The registry says "
                "these two must not be stated together, whatever their "
                "perimeters say" % (self.claim_a, self.claim_b, self.declared_by)
            )
        return (
            "%s and %s appear in one sentence with different perimeters.\n"
            "    %s: %s\n"
            "    %s: %s"
            % (self.claim_a, self.claim_b, self.claim_a, self.scope_a,
               self.claim_b, self.scope_b)
        )


# ---------------------------------------------------------------------------
# rendering a claim value
# ---------------------------------------------------------------------------


# Units print as abbreviations (owner order 2026-09-16, after Esther's
# review): %, GWh, Mt, M, bn, the currency sign before the figure and the
# magnitude after it. The word forms (percent, gigawatt hours, million euro)
# are blocked on the page by the unit-spelled-out style rule.
CURRENCY_SIGN = {Unit.EUR: "\u20ac", Unit.USD: "$", Unit.GBP: "\u00a3", Unit.MAD: "MAD "}
FIXED_MAGNITUDE = {Unit.EUR_M: ("\u20ac", "M"), Unit.EUR_BN: ("\u20ac", "bn"), Unit.USD_M: ("$", "M"), Unit.USD_BN: ("$", "bn"),
                   Unit.MAD_M: ("MAD ", "M"), Unit.MAD_BN: ("MAD ", "bn")}


def format_value(value: float, unit: Unit) -> str:
    if unit is Unit.SHARE:
        pct = value * 100
        return "%s%%" % _trim(pct)
    if unit in FIXED_MAGNITUDE:
        sign, mag = FIXED_MAGNITUDE[unit]
        return "%s%s%s" % (sign, _trim(value), mag)
    if unit in CURRENCY_SIGN:
        sign = CURRENCY_SIGN[unit]
        if abs(value) >= 1_000_000_000:
            return "%s%sbn" % (sign, _trim(value / 1_000_000_000))
        if abs(value) >= 1_000_000:
            return "%s%sM" % (sign, _trim(value / 1_000_000))
        return "%s%s" % (sign, _trim(value))
    if unit in (Unit.UNITS, Unit.SETS):
        suffix = "" if unit is Unit.UNITS else " sets"
        if abs(value) >= 1_000_000:
            return "%sM%s" % (_trim(value / 1_000_000), suffix)
        if abs(value) >= 1_000:
            return "%sk%s" % (_trim(value / 1_000), suffix)
        return "%s%s" % (_trim(value), suffix)
    if unit in (Unit.MT, Unit.KT, Unit.KG, Unit.V, Unit.W,
                Unit.KW, Unit.KWH, Unit.MWH, Unit.GWH, Unit.TWH, Unit.WH_PER_KG, Unit.S,
                Unit.H, Unit.C_RATE, Unit.A, Unit.BPS,
                Unit.KW_PER_L, Unit.DAYS,
                # carbon intensity and vehicle counts (2026-09-17)
                Unit.GCO2E_PER_KWH, Unit.GCO2_PER_KWH, Unit.KGCO2E_PER_T, Unit.TCO2E,
                Unit.VEHICLES, Unit.K_VEHICLES, Unit.M_VEHICLES):
        return "%s %s" % (_trim(value), unit.value)
    return _trim(value)


def _group_thousands(digits: str) -> str:
    """House rule (dwdg_house_style p5, gate A4 2026-09-04): spaces
    between thousands. Applied from FOUR digits up since 2026-09-07
    (owner finding #7): the standard text carries no four-digit
    exemption - "4300" renders "4 300". Years never pass through here
    (they are column labels or prose, not formatted claim values)."""
    if len(digits) < 4:
        return digits
    out = []
    for i, ch in enumerate(reversed(digits)):
        if i and i % 3 == 0:
            out.append(" ")
        out.append(ch)
    return "".join(reversed(out))


def _trim(v: float) -> str:
    if abs(v - round(v)) < 1e-9:
        sign = "-" if v < 0 else ""
        return sign + _group_thousands(str(abs(int(round(v)))))
    body = ("%.2f" % abs(v)).rstrip("0").rstrip(".")
    ip, _, fp = body.partition(".")
    sign = "-" if v < 0 else ""
    return sign + _group_thousands(ip) + ("." + fp if fp else "")


def resolve_series_point(claim, selector):
    """Pick ONE point out of a series (owner ruling 2026-09-02, the c465
    case). selector: "latest" (last column - series columns are ordered),
    "earliest" (first), or an explicit column literal ("FY2025").
    Returns (period_label, value). Blocks rather than guesses: a
    multi-row series has no single point, and an unknown literal is a
    wrong reference, not an empty."""
    if len(claim.rows) != 1:
        raise ValueError(
            "claim %s: series has %d rows; a point reference needs a "
            "single-row series (name the row is a future need, not a "
            "default)" % (claim.id, len(claim.rows)))
    values = next(iter(claim.rows.values()))
    if selector == "latest":
        idx = len(claim.columns) - 1
    elif selector == "earliest":
        idx = 0
    else:
        if selector not in claim.columns:
            raise ValueError(
                "claim %s: no column %r (columns: %s)"
                % (claim.id, selector, claim.columns))
        idx = claim.columns.index(selector)
    return str(claim.columns[idx]), values[idx]


def render_series_point(claim, selector) -> str:
    """"EUR 2.37bn (FY2025)" - the point's value through the same
    formatter as any scalar, with the period named in the cell (owner
    ruling 2026-09-02: the reader must see WHICH year the number is)."""
    label, value = resolve_series_point(claim, selector)
    return "%s (%s)" % (format_value(value, claim.unit), label)


def render_claim(claim) -> str:
    if isinstance(claim, ScalarClaim):
        low = format_value(claim.value, claim.unit)
        # N32: an approximation never prints as a precise point
        if getattr(claim, "approx", False):
            low = "~" + low
        # N27: a one-sided bound never prints as a point value
        if getattr(claim, "bound", None) == "floor":
            return "more than %s" % low
        if getattr(claim, "bound", None) == "ceiling":
            return "up to %s" % low
        if claim.value_high is None:
            return low
        high = format_value(claim.value_high, claim.unit)
        # "1.6 to 1.8 Mt" reads better than "1.6 Mt to 1.8 Mt"
        suffix = " " + claim.unit.value
        if low.endswith(suffix) and high.endswith(suffix):
            return "%s to %s" % (low[: -len(suffix)], high)
        if low.endswith("%") and high.endswith("%"):
            return "%s to %s" % (low[:-1], high)
        for sign, mag in FIXED_MAGNITUDE.values():
            if low.startswith(sign) and low.endswith(mag) and high.startswith(sign) and high.endswith(mag):
                return "%s to %s" % (low[: -len(mag)], high)  # "MAD 72.1 to 157.6bn"
        return "%s to %s" % (low, high)
    if isinstance(claim, SeriesClaim):
        raise ValueError(
            "claim %s is a series and cannot be inlined into prose. "
            "Reference it from a chart slot instead" % claim.id
        )
    if isinstance(claim, StatementClaim):
        return claim.text
    raise ValueError("claim %s has no renderable value" % claim.id)


# ---------------------------------------------------------------------------
# reference resolution
# ---------------------------------------------------------------------------


def resolve_text(text: str, registry: ClaimRegistry) -> ResolvedText:
    used: List[str] = []
    unresolved: List[str] = []

    def repl(match):
        claim_id = match.group(1)
        claim = registry.get(claim_id)
        if claim is None:
            unresolved.append(claim_id)
            return match.group(0)
        used.append(claim_id)
        try:
            return render_claim(claim)
        except ValueError:
            unresolved.append(claim_id)
            return match.group(0)

    return ResolvedText(REFERENCE.sub(repl, text), used, unresolved)


def unreferenced_numbers(text: str) -> List[str]:
    """Bare figures left in prose after resolution, in digits or in words.

    Run this on the text as authored, before substitution, so that numbers
    produced by resolving a reference are not reported.
    """
    without_refs = REFERENCE.sub("", text)
    out = [m.group(0).strip() for m in BARE_NUMBER.finditer(without_refs)]
    out.extend(m.group(0).strip() for m in WORD_QUANTITY.finditer(without_refs))
    return out


# ---------------------------------------------------------------------------
# duplicated units
# ---------------------------------------------------------------------------

# A reference renders with its own unit for some units and without for others:
# format_value gives "6.48 Mt" for Mt but "535k" for units, and "30 percent"
# for a share. A writer who cannot see the rendered string guesses, and the
# guess shows up as "6.48 Mt Mt" on a finished slide.
#
# Only unit words are candidates. Checking every following word against the
# rendered string would fire on a range: "{{c220}} to 2030" renders as
# "1.6 to 1.8 Mt", which contains "to" without duplicating anything.
UNIT_WORDS = {u.value.lower() for u in Unit} | {"percent", "percentage", "%"}
PERCENT_WORDS = {"percent", "percentage", "%"}

REFERENCE_THEN_WORD = re.compile(
    r"\{\{\s*([A-Za-z][A-Za-z0-9_]*)\s*\}\}\s*([A-Za-z]+|%)"
)


def duplicated_units(text: str, rendered: Dict[str, str]) -> List[Tuple[str, str, str]]:
    """Unit words written after a reference that already renders that unit.

        {{c201}} Mt      -> hit, "6.48 Mt" already carries Mt
        {{c218}} units   -> no hit, "535k" carries no unit
        {{c215}} of the  -> no hit, "of" is not a unit word

    `rendered` maps claim id to what the reference prints, so this works from
    a registry (gates) or from the payload sent to the model (retry loop)
    without either side reimplementing format_value.
    """
    out: List[Tuple[str, str, str]] = []
    for match in REFERENCE_THEN_WORD.finditer(text):
        claim_id, word = match.group(1), match.group(2)
        value = rendered.get(claim_id)
        if not value:
            continue
        lowered = word.lower()
        if lowered not in UNIT_WORDS:
            continue
        if lowered in PERCENT_WORDS:
            # "%" and "percent" are the same unit written two ways; the
            # value prints "%" (2026-09-16), the word is the duplicate
            duplicate = "percent" in value.lower() or "%" in value
        else:
            duplicate = re.search(r"\b%s\b" % re.escape(word), value, re.IGNORECASE) is not None
        if duplicate:
            out.append((claim_id, word, value))
    return out


# ---------------------------------------------------------------------------
# scope conflicts
# ---------------------------------------------------------------------------


def _normalise_scope(scope: str) -> str:
    return " ".join(scope.lower().split())


def detect_conflicts(
    text: str,
    perimeters: Dict[str, str],
    never_with: Optional[Dict[str, Sequence[str]]] = None,
) -> List[Tuple[str, str, str, str]]:
    """Conflicting reference pairs, from plain maps rather than a registry.

    Returns (claim_a, claim_b, reason, declared_by) per offending pair. This is
    the form the model retry loop needs: write_spec already builds a payload
    per claim, so it can hand over perimeters the same way it hands over
    rendered values, and neither side reimplements the rule.
    """
    never_with = never_with or {}
    out: List[Tuple[str, str, str, str]] = []
    for sentence in SENTENCE_SPLIT.split(text):
        ids = [i for i in REFERENCE.findall(sentence) if i in perimeters]
        for index, first in enumerate(ids):
            for second in ids[index + 1:]:
                declared = []
                if second in (never_with.get(first) or []):
                    declared.append("%s declares never_with %s" % (first, second))
                if first in (never_with.get(second) or []):
                    declared.append("%s declares never_with %s" % (second, first))
                if declared:
                    out.append((first, second, "never_with", " and ".join(declared)))
                elif _normalise_scope(perimeters[first]) != _normalise_scope(perimeters[second]):
                    out.append((first, second, "perimeter", ""))
    return out


def conflicting_pair(claim_a, claim_b) -> Tuple[Optional[str], str]:
    """Why these two claims cannot share a sentence, or (None, "") if they can.

    Two tests, in order.

    `never_with` is explicit and wins. It exists for the case the perimeter
    test cannot see: two figures covering the same thing that still must not be
    stated together.

    Otherwise the perimeters must match. Not the scopes. c213's 2025 column
    sums to exactly c201, and c215 is c213's Germany row over that sum, so the
    three are facets of one model and belong in one sentence. Comparing full
    scope strings refused that sentence, because c215 carries a methodology
    caveat the other two do not. A caveat says what not to conclude from a
    figure; it does not change what the figure covers.
    """
    declared = []
    if claim_b.id in (claim_a.never_with or []):
        declared.append("%s declares never_with %s" % (claim_a.id, claim_b.id))
    if claim_a.id in (claim_b.never_with or []):
        declared.append("%s declares never_with %s" % (claim_b.id, claim_a.id))
    if declared:
        return "never_with", " and ".join(declared)
    if _normalise_scope(claim_a.perimeter) != _normalise_scope(claim_b.perimeter):
        return "perimeter", ""
    return None, ""


def perimeter_map(registry: ClaimRegistry) -> Dict[str, str]:
    return {cid: c.perimeter for cid, c in registry.claims.items()}


def never_with_map(registry: ClaimRegistry) -> Dict[str, List[str]]:
    return {
        cid: list(c.never_with) for cid, c in registry.claims.items() if c.never_with
    }


def detect_scope_conflict(text: str, registry: ClaimRegistry) -> List[ScopeConflict]:
    """The registry-backed form. Same rule, richer message."""
    perimeters = perimeter_map(registry)
    never_with = never_with_map(registry)
    conflicts: List[ScopeConflict] = []
    for sentence in SENTENCE_SPLIT.split(text):
        for first, second, reason, declared_by in detect_conflicts(
            sentence, perimeters, never_with
        ):
            conflicts.append(
                ScopeConflict(
                    sentence=sentence.strip(),
                    claim_a=first,
                    claim_b=second,
                    scope_a=perimeters[first],
                    scope_b=perimeters[second],
                    reason=reason,
                    declared_by=declared_by,
                )
            )
    return conflicts


# ---------------------------------------------------------------------------
# footnotes
# ---------------------------------------------------------------------------


def notes_in_use(claims_used: Sequence[str], registry: ClaimRegistry,
                 suppress: Sequence[str] = ()) -> List[str]:
    """The printed qualifications this page owes its reader, deduplicated.

    A `note` is the half of a claim's qualification that has to reach the page.
    Three claims cut from one section share one note and print it once, in the
    order a reader meets them.
    """
    out: List[str] = []
    for claim_id in claims_used:
        if claim_id in set(suppress):
            # page-level exception (owner (c) 2026-09-03); the caller
            # prints the suppression line on EVERY build - the judgement
            # never goes silent
            continue
        claim = registry.get(claim_id)
        if claim is None or not claim.note:
            continue
        text = " ".join(claim.note.split())
        if text not in out:
            out.append(text)
    return out


def build_footnote(
    claims_used: Sequence[str],
    registry: ClaimRegistry,
    notes: Optional[str] = None,
    suppress: Sequence[str] = (),
) -> List[dict]:
    """Assemble the sources line, and the notes line under it.

    DWDG format: a "Sources: " lead-in, then each distinct source's label
    separated by semicolons, with only the label carrying the hyperlink. A
    source with no URL still appears, just not as a link, which is correct for
    audited accounts and filings that have no web address.

    The notes line carries every `note` the page's claims declare. BCM slide 7
    already has that line by hand; before this it was the one part of the
    footnote the system did not generate, which meant a mandatory qualification
    could be dropped and nothing would say so. gate mandatory-note-missing
    checks the result.
    """
    seen: List[Tuple[str, Source]] = []
    keys = set()
    for claim_id in claims_used:
        claim = registry.get(claim_id)
        if claim is None:
            continue
        source = registry.sources.get(claim.source) if claim.source else None
        if source is None or source.key in keys:
            continue
        keys.add(source.key)
        seen.append((claim_id, source))

    if not seen:
        return []

    runs = [{"text": "Sources: "}]
    for index, (_, source) in enumerate(seen):
        if index:
            runs.append({"text": ";  "})
        runs.append({"text": "%d. " % (index + 1)})
        run = {"text": source.label}
        if source.url:
            run["href"] = source.url
        runs.append(run)

    blocks = [{"style": "body", "runs": runs}]

    lines = notes_in_use(claims_used, registry, suppress=suppress)
    if notes:
        lines.append(notes)
    if lines:
        # SENTENCE-level verbatim dedup (owner order 2026-09-07, the p05
        # triple-print: three claims' notes shared a boilerplate sentence
        # with different tails, so the existing whole-string dedup in
        # notes_in_use kept all three. Unit of dedup = the sentence,
        # exact match after whitespace normalization, first occurrence
        # kept in reading order. Claim notes stay self-contained (a note
        # must carry its whole qualification wherever the claim is cited
        # alone); the PAGE prints each distinct sentence once. The
        # mandatory-note gate checks sentence-wise containment to match.
        import re as _re
        seen_sents, ordered = set(), []
        for line in lines:
            for sent in _re.split(r"(?<=[.!?])\s+", line.strip()):
                sent = " ".join(sent.split())
                if not sent:
                    continue
                key = sent.rstrip(".")
                if key in seen_sents:
                    continue
                seen_sents.add(key)
                ordered.append(sent if sent.endswith((".", "!", "?"))
                               else sent + ".")
        blocks.append({"style": "body",
                       "text": "Notes: " + "  ".join(ordered)})
    return blocks


# Footnote-zone capacity (owner 2026-09-03, geometry LOCKED): the
# slot_footnote box does not widen and the table region does not rise.
# The box ships TWO lines on the p16-family pages (295938 EMU high) -
# that is the empirical per-line footprint (~147969 EMU at the 8pt
# source standard). The Sources line grows with source registration, so
# overflow is absorbed by DELETING content, priority fixed: Sources
# always stays (a human may shorten labels in sources.yaml); Notes go
# first, the whole line; the markers legend (table-side) last.
from engine.text_metrics import FOOTNOTE_LINE_EMU  # single source (H3)

FOOTNOTE_SIZE_PT = 8.0


def _block_chars(block):
    if block.get("runs"):
        return sum(len(r.get("text", "")) for r in block["runs"])
    return len(block.get("text", ""))


def fit_footnote(blocks, box_w_emu, box_h_emu, required_notes=(), typeface=None):
    """(blocks, needed_lines, verdict). verdict: "fits" | "extend".

    Revised order (owner 2026-09-03): ABBREVIATE (source labels are
    capped at two words in sources.yaml) -> EXTEND the box downward,
    loudly, past the slide edge if needed -> deletion is a HUMAN act in
    the finish pass, never the machine's. Font stays 8pt; Sources and
    mandatory notes always stay; the claim layer is untouched by any of
    this. Nothing is dropped here any more - the caller resizes the box
    to needed_lines and reports the overflow (silent overflow is a
    machine-checkable failure turned human-only, which is why the
    WARNING + finish-list + QA triplet exists)."""
    if not blocks:
        return blocks, 0, "fits"
    budget = max(1, int(box_h_emu // FOOTNOTE_LINE_EMU))
    usable_emu = max(box_w_emu - 182880, 457200)

    def block_text(b):
        return b.get("text") or "".join(
            r.get("text", "") for r in (b.get("runs") or []))

    if typeface:
        # Measured on the font the page actually prints in (owner order
        # 2026-10-09), the way the title and the table cells are already
        # measured. Measured the same day, the character model and the font
        # AGREE on every footnote tried (two to twelve sources, three-word
        # labels, all-capital labels, a notes line): the model is well
        # calibrated here. What the font buys is that the answer no longer
        # rests on an average character staying true as labels change.
        from engine.text_metrics import measured_lines as _ml
        needed = sum(max(1, _ml(block_text(b), usable_emu, FOOTNOTE_SIZE_PT, typeface=typeface))
                     for b in blocks)
    else:
        from engine.text_metrics import cpl_inch as _cpl
        cpl = max(int((usable_emu / 914400.0) * _cpl(FOOTNOTE_SIZE_PT)), 10)
        needed = sum(max(1, -(-len(block_text(b)) // cpl)) for b in blocks)
    return blocks, needed, "fits" if needed <= budget else "extend"


def shrink_footnote_notes(blocks, box_w_emu, max_lines, typeface=None):
    """Standalone rule (owner ruling 2026-09-10): when the footnote,
    already extended, still runs past the slide edge, the machine CUTS THE
    NOTES TEXT until it fits - whole sentences from the end first, then
    words - and reports the original. The Sources line and its links are
    never touched. Returns (blocks, lines, original_notes, kept_notes), or
    None when there is no Notes block or the Sources line alone does not
    fit (nothing this rule may cut). Only the --standalone path calls it."""
    notes_idx = next((i for i, b in enumerate(blocks)
                      if (b.get("text") or "").startswith("Notes: ")), None)
    if notes_idx is None:
        return None
    original = blocks[notes_idx]["text"]
    others = [b for i, b in enumerate(blocks) if i != notes_idx]
    work = [s for s in SENTENCE_SPLIT.split(original[len("Notes: "):].strip()) if s]

    def trial_for(sentences):
        if not sentences:
            return list(others)
        return others + [{"style": "body", "text": "Notes: " + "  ".join(sentences)}]

    while True:
        trial = trial_for(work)
        n = fit_footnote(trial, box_w_emu, max_lines * FOOTNOTE_LINE_EMU, typeface=typeface)[1]
        if n <= max_lines:
            break
        if not work:
            return None
        if len(work) > 1:
            work.pop()
            continue
        words = work[0].rstrip(".").split()
        if len(words) <= 4:
            work = []
            continue
        work = [" ".join(words[:-3]).rstrip(",;:") + "."]
    kept = ("Notes: " + "  ".join(work)) if work else ""
    return trial, n, original, kept


_LABEL_NOISE = re.compile(r"\b(press release|press|release|updated|article|newsroom|page)\b[ ,]*", re.I)


def shorten_source_labels(registry, claims_used, box_w_emu, max_lines, suppress=(), notes=None, typeface=None):
    """Standalone rule (owner ruling 2026-09-10): a sources-only footnote
    that still runs past the slide edge is fitted by shortening the SOURCE
    LABELS - never by dropping a source or a link. Level 1: the short form
    (first segment before ';', generic words such as 'press release' removed).
    Level 2: the organisation alone (text before the first comma). Labels
    are changed on the registry's source objects so the assembled footnote
    and the hyperlinks stay one thing. Returns (blocks, lines, changes) with
    changes = [(key, original, kept)], or None when level 2 still overflows."""
    keys = []
    for cid in claims_used:
        c = registry.get(cid)
        if c is not None and c.source in registry.sources and c.source not in keys:
            keys.append(c.source)
    originals = {k: registry.sources[k].label for k in keys}

    def level1(label):
        first = label.split(";")[0]
        return " ".join(_LABEL_NOISE.sub("", first).split()).strip(" ,") or label

    def level2(label):
        return label.split(",")[0].split(" - ")[0].strip() or label

    for fn in (level1, level2):
        for k in keys:
            src = registry.sources[k]
            registry.sources[k] = src.model_copy(update={"label": fn(originals[k])})
        blocks = build_footnote(claims_used, registry, notes=notes, suppress=suppress)
        _, lines, verdict = fit_footnote(blocks, box_w_emu, max_lines * FOOTNOTE_LINE_EMU, typeface=typeface)
        if verdict == "fits":
            changes = [(k, originals[k], registry.sources[k].label) for k in keys
                       if registry.sources[k].label != originals[k]]
            return blocks, lines, changes
    return None


def qualifications_in_use(
    claims_used: Sequence[str], registry: ClaimRegistry
) -> List[Tuple[str, str, bool]]:
    """What limits the figures on this page, per claim, for the operator.

    Returns (claim_id, text, printed). `printed` says whether the reader will
    see it in the footnote or whether it stops at the reviewer. The build has
    both facts and nothing was showing either, so the consultant carrying the
    page into a meeting had no way to know what its numbers do not mean.

    Replaces scopes_in_use, which returned whole scope strings, was written for
    a notes line that did not exist yet, and was called from nowhere.
    """
    out: List[Tuple[str, str, bool]] = []
    for claim_id in claims_used:
        claim = registry.get(claim_id)
        if claim is None:
            continue
        for text, printed in ((claim.note, True), (claim.caveats, False)):
            if not text:
                continue
            entry = (claim_id, " ".join(text.split()), printed)
            if entry not in out:
                out.append(entry)
    return out


def blocked_claims(claims_used: Sequence[str], registry: ClaimRegistry) -> Dict[str, str]:
    """Claims a page uses that are marked do_not_cite, with the reason."""
    out: Dict[str, str] = {}
    for claim_id in claims_used:
        claim = registry.get(claim_id)
        if claim is not None and claim.do_not_cite:
            out[claim_id] = claim.scope
    return out

# ---------------------------------------------------------------------------
# footnote markers
# ---------------------------------------------------------------------------


def assign_source_numbers(
    claims_used: Sequence[str], registry: ClaimRegistry
) -> Dict[str, int]:
    """Map a source key to its footnote number.

    Numbering is per source, not per claim: three figures from ACEA all carry
    marker 1, because the footnote lists sources. Order follows first use in
    reading order, so a reader meeting marker 2 has already met marker 1.
    """
    numbers: Dict[str, int] = {}
    for claim_id in claims_used:
        claim = registry.get(claim_id)
        if claim is None or not claim.source:
            continue
        if claim.source not in registry.sources:
            continue
        if claim.source not in numbers:
            numbers[claim.source] = len(numbers) + 1
    return numbers


def source_number_for(claim_id: str, registry: ClaimRegistry, numbers: Dict[str, int]):
    claim = registry.get(claim_id)
    if claim is None or not claim.source:
        return None
    return numbers.get(claim.source)


def resolve_to_runs(
    text: str,
    registry: ClaimRegistry,
    numbers: Optional[Dict[str, int]] = None,
) -> List[dict]:
    """Resolve references into a run list, with a superscript marker per citation.

    A plain string cannot carry a marker, because baseline is a run-level
    property. So a slot that cites anything becomes runs: literal text, the
    resolved value, then a raised marker run.

    Citations of the same source collapse to ONE marker per text block,
    printed at the first reference (owner ruling 2026-09-07: a repeated
    marker carries no new information, only visual noise - "170 yards(2)
    ... 13 countries(2) ... 4 300 staff(2)" marks once, on yards). The
    earlier rule collapsed only ADJACENT repeats; intervening text
    re-issued the marker.
    """
    runs: List[dict] = []
    cursor = 0
    seen_markers = set()

    def push_text(chunk: str):
        if not chunk:
            return
        if runs and not runs[-1].get("superscript") and not runs[-1].get("href"):
            runs[-1]["text"] += chunk
        else:
            runs.append({"text": chunk})

    for match in REFERENCE.finditer(text):
        push_text(text[cursor:match.start()])
        cursor = match.end()
        claim_id = match.group(1)
        claim = registry.get(claim_id)
        if claim is None:
            push_text(match.group(0))
            continue
        try:
            push_text(render_claim(claim))
        except ValueError:
            push_text(match.group(0))
            continue
        if numbers:
            marker = source_number_for(claim_id, registry, numbers)
            if marker is not None and marker not in seen_markers:
                runs.append({"text": str(marker), "superscript": True})
                seen_markers.add(marker)

    push_text(text[cursor:])
    runs = [r for r in runs if r["text"]]
    return defer_digit_adjacent_markers(runs)


def defer_digit_adjacent_markers(runs):
    """A citation superscript directly after a DIGIT reads as an exponent
    ("28 squared") - owner hard rule, mechanized 2026-09-07 and archived in
    revision_01 ("two defects in the finished page"): when the rendered value ends in a digit the
    marker moves to the next CONTENT word - two or more letters, not one of
    the stopwords of/the/an/to/in/on/at/and/or/by/for/per/vs - within four
    tokens and never across a sentence end ([.!?] + space). A number with
    nothing to land on keeps the adjacent marker and the qa digit-adjacency
    check refuses the page for a rewrite; the machine never drops a
    citation. (A 2026-09-10 rewrite let the marker sit on function words,
    "4 to[1] 20", and was reverted the same day.)"""
    import re as _re
    STOP = {"of", "the", "an", "to", "in", "on", "at", "and", "or", "by", "for", "per", "vs"}
    out = list(runs)
    i = 0
    while i < len(out):
        run = out[i]
        if not run.get("superscript"):
            i += 1
            continue
        prev = out[i - 1] if i > 0 else None
        if not prev or prev.get("superscript") or not prev.get("text") \
                or not prev["text"].rstrip()[-1:].isdigit():
            i += 1
            continue
        nxt = out[i + 1] if i + 1 < len(out) else None
        if nxt is None or nxt.get("superscript") or nxt.get("href"):
            i += 1
            continue
        text = nxt["text"]
        bound = _re.search(r"[.!?](\s|$)", text)
        limit = bound.start() + 1 if bound else len(text)
        cut, count = None, 0
        for m in _re.finditer(r"\S+", text):
            if m.end() > limit:
                break
            count += 1
            if count > 4:
                break
            tok = m.group(0)
            core = tok.rstrip(".,;:!?)")
            if _re.search(r"[A-Za-z]{2,}", tok) and core.lower() not in STOP:
                cut = m.start() + len(core)
                break
        if cut is None:
            i += 1
            continue
        taken, rest = text[:cut], text[cut:]
        out[i:i + 2] = [{"text": taken}] + [dict(run)] + ([{"text": rest}] if rest else [])
        i += 3
    return out
