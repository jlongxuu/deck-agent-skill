"""Validation gates, first batch.

    report = run_gates(spec, registry, resolved)
    if not report.ok():
        for finding in report.blocks():
            print(finding.message)

Every gate returns findings into one Report rather than raising, so a single
run surfaces every problem instead of stopping at the first. Severity is
block or warning: a block means the page must not be produced, a warning means
a human should look.

The structural gates below all share a property worth stating: none of them can
be satisfied by writing better prose. They check facts about which claim a
number came from and what the page will actually render, which is exactly the
class of error that survives proofreading.

Where a block-level rule lives
------------------------------
A rule the model can obey is installed in three places, and adding one means
adding all three:

    1. the prompt, so the model is told before it writes
    2. validate_result in llm.py, so a breach costs one retry, not one draft
    3. a gate here, so nothing reaches a .ppttc on a bad day

Two of these alone are not enough. A prompt drifts and cannot be verified. A
gate alone burns a whole generation on a rule the model was never told, which
is what `scope-conflict` did until the perimeter split.

A rule that is installed only here needs a comment saying why. The legitimate
reason is that the model cannot fix it by rewriting: it never sees the input,
or the fault is in the page's configuration rather than its prose.

    rule                        prompt  retry  gate  note
    reference-unresolved           y      y      y
    number-without-claim           y      y      y   digits and number words
    duplicate-unit                 y      y      y
    scope-conflict                 y      y      y   perimeter, not scope
    house style, block severity    y      y      y   from style_rules.md
    do-not-cite                    -      -      y   write_spec refuses these
                                                     ids before the model runs,
                                                     so it never sees them
    tier-unknown, tier-too-low     -      -      y   a property of the claim and
                                                     the audience. No rewrite
                                                     changes it
    footnote-missing               y      -      y   the model is forbidden to
                                                     write a footnote at all;
                                                     code assembles it
    mandatory-note-missing         -      -      y   same reason. The note text
                                                     comes from the registry
                                                     and is placed by
                                                     build_footnote, so there is
                                                     nothing the model could
                                                     write differently
"""

import re
from typing import Dict, List, Optional, Sequence

from engine.research import ClaimRegistry
from engine.resolve import (
    REFERENCE,
    build_footnote,
    detect_scope_conflict,
    duplicated_units,
    notes_in_use,
    render_claim,
    unreferenced_numbers,
)
from engine.style import StyleRuleSet, mask_quotes
from schemas.models import Audience, PageSpec, Report, Severity, Tier

BLOCKING_TIERS = {Tier.T3, Tier.T4}

# Audit-class rules (owner ruling 2026-09-10): checks whose premise is the
# claim REGISTRY's audit apparatus - tiers, source verification depth,
# registry-declared perimeters/bases/exclusions, mandatory-note bookkeeping,
# the client-audience conditionals. Under --standalone they REPORT instead
# of blocking. Everything else (references resolve, every figure cites,
# footnote present and linked, title rules, house style) is the brand
# discipline and blocks as before. Without the flag nothing changes.
AUDIT_RULES = {
    "tier-unknown", "tier-too-low", "do-not-cite", "source-unverified",
    "insight-without-reference", "mandatory-note-missing",
    "suppress-note-invalid", "suppress-note-stale", "scope-conflict",
    "never-with-page", "column-basis-conflict", "column-basis-unknown",
    "column-unit-mix",
}
STANDALONE_TAG = "[audit-class, standalone: reported, not blocked] "


def _slot_texts(spec: PageSpec) -> Dict[str, str]:
    """Every authored string in the spec, keyed by where it came from."""
    out: Dict[str, str] = {"title": spec.title}
    # BW2: the thesis is authored text that flows into the title writer's
    # payload, so every rule about what the page asserts and how it reads
    # applies to it. It predates no gate on purpose - the field just did
    # not exist when the S1 scopes were set.
    if getattr(spec, "thesis", None):
        out["thesis"] = spec.thesis
    for slot, value in spec.slots.items():
        if isinstance(value, str):
            out[slot] = value
            continue
        if isinstance(value, list):
            parts = []
            for index, block in enumerate(value):
                block = block if isinstance(block, dict) else block.model_dump()
                # runs are inline fragments of ONE visual line: they join
                # with a space and stay one sentence, so a perimeter mix
                # inside a single line is still caught. Separate blocks are
                # separate typographic units (a head and its body are not
                # one sentence), so they join with a terminator - the p06
                # case, 2026-08-31: the writer loop, which checks per
                # string, passed a spec that a space-join here then merged
                # into one "sentence" the writer could never have seen. The
                # sentence is the ruled unit (llm.py contract line 6).
                pieces = []
                if block.get("text"):
                    pieces.append(block["text"])
                for run in block.get("runs") or []:
                    if run.get("text"):
                        pieces.append(run["text"])
                if pieces:
                    parts.append(" ".join(pieces))
            if parts:
                out[slot] = ". ".join(parts)
    # a native content table (standalone, 2026-09-11): every header, row
    # label and cell fragment is authored text under the same rules
    ct = getattr(spec, "content_table", None)
    if ct:
        if ct.get("row_header"):
            out["table.row_header"] = ct["row_header"]
        for i, h in enumerate(ct.get("col_labels") or []):
            out["table.header[%d]" % i] = h
        for i, r in enumerate(ct.get("row_labels") or []):
            out["table.row[%d]" % i] = r
        for ri, row in enumerate(ct.get("cells") or []):
            for ci, cell in enumerate(row):
                if isinstance(cell, dict):
                    continue  # a rating cell ({rating: level}, 2026-09-14) carries no text
                frags = cell if isinstance(cell, list) else [cell]
                for fi, f in enumerate(frags):
                    if f and isinstance(f, str):
                        out["table.cell[%d][%d][%d]" % (ri, ci, fi)] = f
        for g in ct.get("col_groups") or []:
            if isinstance(g, dict) and g.get("label"):
                out["table.group[%s]" % g["label"]] = g["label"]
        for k, v in (ct.get("rating_labels") or {}).items():
            out["table.legend[%s]" % k] = v
        hl = ct.get("highlight_col") or {}
        if hl.get("label"):
            out["table.highlight_label"] = hl["label"]
    return out


def gate_references_resolve(spec: PageSpec, registry: ClaimRegistry, report: Report) -> None:
    from engine.resolve import render_claim

    for where, text in _slot_texts(spec).items():
        for claim_id in REFERENCE.findall(text):
            if claim_id not in registry:
                report.add(
                    "reference-unresolved",
                    Severity.BLOCK,
                    "reference {{%s}} does not match any claim in the registry" % claim_id,
                    where,
                )
                continue
            # A reference that exists but cannot render inline would ship as
            # literal {{braces}}: resolve_text leaves it verbatim and nothing
            # downstream sees it. Found by the first real-content page (BJ2):
            # the title writer referenced two series claims.
            try:
                render_claim(registry.require(claim_id))
            except ValueError:
                report.add(
                    "reference-unresolved",
                    Severity.BLOCK,
                    "reference {{%s}} names a claim with no single inline value "
                    "(a multi-cell series). Cite it with a claim field, or "
                    "reference a scalar" % claim_id,
                    where,
                )


def gate_numbers_are_referenced(spec: PageSpec, registry: ClaimRegistry, report: Report) -> None:
    for where, text in _slot_texts(spec).items():
        stray = unreferenced_numbers(text)
        if stray:
            report.add(
                "number-without-claim",
                Severity.BLOCK,
                "figures typed directly rather than referenced: %s. "
                "Every number must cite a claim id" % ", ".join(sorted(set(stray))),
                where,
            )


def rendered_map(registry: ClaimRegistry) -> Dict[str, str]:
    """claim id -> the string a {{reference}} prints, for the unit check."""
    out: Dict[str, str] = {}
    for claim_id, claim in registry.claims.items():
        try:
            out[claim_id] = render_claim(claim)
        except ValueError:
            continue  # series claims never appear inline
    return out


def gate_duplicate_unit(spec: PageSpec, registry: ClaimRegistry, report: Report) -> None:
    """A unit word written after a reference that already prints that unit.

    format_value spells the unit out for Mt, kt and kg, and for a share, but
    not for units or a plain count. The writer cannot infer which from the
    unit field, so "{{c201}} Mt" renders as "6.48 Mt Mt" and reaches the slide
    looking like a typo nobody typed. The check compares the following word
    against the rendered string, so it cannot fire on a unit the reference
    does not already carry, which is why it blocks rather than warns.
    """
    rendered = rendered_map(registry)
    for where, text in _slot_texts(spec).items():
        for claim_id, word, value in duplicated_units(text, rendered):
            report.add(
                "duplicate-unit",
                Severity.BLOCK,
                "{{%s}} already renders as %r, so the %r after it repeats the "
                "unit. Drop the word" % (claim_id, value, word),
                where,
            )


def _entries(blocks):
    """Split a block sequence into insight entries at `gap` boundaries.

    An entry is a head and the body copy under it. Evidence is checked per
    entry rather than per block because a head is a label, not a sentence: it
    carries the reading, and the body under it carries the figure. Requiring a
    reference on every block would fire on every head ever written, and a
    warning that always fires is a warning nobody reads.
    """
    entry = []
    for block in blocks:
        block = block if isinstance(block, dict) else block.model_dump()
        if block.get("style") == "gap":
            if entry:
                yield entry
            entry = []
            continue
        entry.append(block)
    if entry:
        yield entry


def _entry_text(entry) -> str:
    parts = []
    for block in entry:
        if block.get("text"):
            parts.append(block["text"])
        for run in block.get("runs") or []:
            if run.get("text"):
                parts.append(run["text"])
    return " ".join(parts)


def gate_block_has_evidence(spec: PageSpec, registry: ClaimRegistry, report: Report) -> None:
    """An insight that cites nothing, in either of the two available ways.

    A block states its evidence by carrying a {{reference}} in the prose, or by
    naming the claim it reads in the `claim` field. The second exists because
    not every reading is a figure: "the UK is contracting fastest" is a true
    statement about c213 that has no number to reference. Declaring `claim:
    c213` puts it in the footnote and inside the gates' field of view without
    forcing the sentence to restate the chart.

    Warning rather than block: a purely explanatory bridging sentence is
    legitimate, and only a human can tell one from an unsupported assertion.
    """
    for slot, value in spec.slots.items():
        if not isinstance(value, list):
            continue
        for entry in _entries(value):
            claims = [b["claim"] for b in entry if b.get("claim")]
            for claim_id in claims:
                if claim_id not in registry:
                    report.add(
                        "reference-unresolved",
                        Severity.BLOCK,
                        "block declares claim %r, which is not in the registry. "
                        "A declared claim carries the page's citation, so a "
                        "typo here drops a source silently" % claim_id,
                        slot,
                    )
            if claims:
                continue
            if REFERENCE.search(_entry_text(entry)):
                continue
            head = next(
                (b.get("text") for b in entry if b.get("style") == "head" and b.get("text")),
                None,
            )
            label = head or _entry_text(entry)[:60]
            report.add(
                "insight-without-reference",
                # BLOCK for a client audience since 2026-09-07 (owner
                # ruling, warning-channel sweep #4), mirroring the
                # tier-unknown conditional: internal drafts may still
                # carry unreferenced insights, a client page may not.
                Severity.BLOCK if spec.audience is Audience.CLIENT
                else Severity.WARNING,
                "%r cites nothing. Add a {{reference}} if it states a figure, "
                "or a claim field naming what it reads" % label,
                slot,
            )


def gate_scope_conflict(spec: PageSpec, registry: ClaimRegistry, report: Report) -> None:
    for where, text in _slot_texts(spec).items():
        for conflict in detect_scope_conflict(text, registry):
            report.add("scope-conflict", Severity.BLOCK, conflict.message(), where)


COLUMN_CELL = re.compile(r"^r(\d+)_(\w+)$")


def gate_column_comparability(
    spec: PageSpec, registry: ClaimRegistry, report: Report
) -> None:
    """Owner plan approved 2026-09-01 (M1/M3): a shape-built table column
    that compares entities must compare like with like.

    Patch layer (M3): this is the AFTER-THE-FACT check for today's
    table_block - columns are recovered from the rN_<column> slot naming
    convention and the claims each cell references. The native form is
    record, where the COLUMN declares its basis and a non-matching claim
    cannot enter (demand first, supply matched - the chart_picker
    division of labour). Known blind spot, unfixable here: a prose cell
    with no {{reference}} contributes nothing to this check - which is
    itself a record motivation (premises doc).

    Grades (M1): two DIFFERENT known bases in one column BLOCK; a null
    basis among a column's numeric claims WARNS, naming the cell, for
    the frame-locker - basis is a new field, the stock is null, and
    "three alike plus one unknown" is a look-here, not an error. Unit
    mixing in one column BLOCKS today, no basis needed (orthogonal
    layers, owner 2026-09-01).
    """
    columns: Dict[str, List] = {}
    texts = _slot_texts(spec)
    for slot, value in spec.slots.items():
        m = COLUMN_CELL.match(slot)
        if not m:
            continue
        ids = list(REFERENCE.findall(texts.get(slot, "")))
        if isinstance(value, dict) and value.get("claim"):
            ids.append(value["claim"])
        columns.setdefault(m.group(2), []).append((slot, ids))
    for col, cells in sorted(columns.items()):
        cited = [(slot, cid) for slot, ids in cells for cid in ids]
        numeric = [(slot, registry.get(cid), cid) for slot, cid in cited
                   if registry.get(cid) is not None
                   and getattr(registry.get(cid), "unit", None) is not None]
        if len({slot for slot, _, _ in numeric}) < 2:
            continue  # one cell is not a comparison
        units = {}
        for slot, claim, cid in numeric:
            units.setdefault(claim.unit.value, []).append("%s=%s" % (slot, cid))
        if len(units) > 1:
            report.add(
                "column-unit-mix",
                Severity.BLOCK,
                "column %r compares different UNITS: %s - a column that "
                "compares entities compares one quantity"
                % (col, "; ".join("%s (%s)" % (u, ", ".join(v))
                                  for u, v in sorted(units.items()))),
                col,
            )
        bases = {}
        nulls = []
        for slot, claim, cid in numeric:
            b = getattr(claim, "comparability_basis", None)
            if b is None:
                nulls.append("%s=%s" % (slot, cid))
            else:
                bases.setdefault(b, []).append("%s=%s" % (slot, cid))
        if len(bases) > 1:
            report.add(
                "column-basis-conflict",
                Severity.BLOCK,
                "column %r mixes measurement bases: %s - not comparable "
                "(owner rule 2026-09-01)"
                % (col, "; ".join("%s (%s)" % (b, ", ".join(v))
                                  for b, v in sorted(bases.items()))),
                col,
            )
        elif nulls and bases:
            report.add(
                "column-basis-unknown",
                Severity.WARNING,
                "column %r: %d cell(s) carry a declared basis (%s) but %s "
                "have none - the frame-locker judges whether they compare"
                % (col, sum(len(v) for v in bases.values()),
                   ", ".join(sorted(bases)), ", ".join(nulls)),
                col,
            )


def gate_never_with_page(
    spec: PageSpec, registry: ClaimRegistry, claims_used: Sequence[str], report: Report
) -> None:
    """Owner ruling 2026-09-01 (Derichebourg dual-basis): claims declaring
    never_with_page must not be co-cited ON ONE PAGE - separate sentences
    do not save it, because the page assembles a mixed-basis picture no
    sentence rule sees. Defence in depth: storyline blocks the allocation
    first; this gate catches hand-built specs and drift."""
    used = set(claims_used)
    for cid in sorted(used):
        claim = registry.get(cid)
        if claim is None:
            continue
        hits = used & set(getattr(claim, "never_with_page", []) or [])
        if hits:
            report.add(
                "never-with-page",
                Severity.BLOCK,
                "%s and %s are on one page but %s declares never_with_page "
                "(mixed measurement bases assemble a false company picture "
                "even in separate sentences)" % (cid, ", ".join(sorted(hits)), cid),
                "claims",
            )


def gate_tier_for_audience(
    spec: PageSpec, registry: ClaimRegistry, claims_used: Sequence[str], report: Report
) -> None:
    for claim_id in sorted(set(claims_used)):
        claim = registry.get(claim_id)
        if claim is None:
            continue

        if claim.do_not_cite:
            report.add(
                "do-not-cite",
                Severity.BLOCK,
                "%s is marked do_not_cite. %s" % (claim_id, claim.scope),
                "claims_used",
            )
            continue

        if claim.tier is Tier.UNKNOWN:
            report.add(
                "tier-unknown",
                Severity.BLOCK if spec.audience is Audience.CLIENT else Severity.WARNING,
                "%s has no tier. Resolve it before client use" % claim_id,
                "claims_used",
            )
            continue

        if claim.tier in BLOCKING_TIERS and spec.audience is Audience.CLIENT:
            report.add(
                "tier-too-low",
                Severity.BLOCK,
                "%s is %s and this page is for a client audience"
                % (claim_id, claim.tier.value),
                "claims_used",
            )


# A footnote NOTE still prints "1. 2. 3."; a source never does (Seb,
# 2026-10-08), so this pattern no longer stands for a citation marker.
MARKER_RUN = re.compile(r"^\s*\d+\.\s*$")


def _cited_sources(registry: ClaimRegistry, claims_used: Sequence[str]):
    """The distinct Source objects this page cites, in reading order."""
    out, seen = [], set()
    for claim_id in claims_used:
        claim = registry.get(claim_id)
        if claim is None or not claim.source:
            continue
        source = registry.sources.get(claim.source)
        if source is not None and source.key not in seen:
            seen.add(source.key)
            out.append(source)
    return out


def _linkable_sources(registry: ClaimRegistry, claims_used: Sequence[str]) -> int:
    """How many distinct cited sources carry a URL."""
    keys = set()
    for claim_id in claims_used:
        claim = registry.get(claim_id)
        if claim is None or not claim.source:
            continue
        source = registry.sources.get(claim.source)
        if source is not None and source.url:
            keys.add(source.key)
    return len(keys)


def gate_source_verification(
    spec: PageSpec,
    registry: ClaimRegistry,
    claims_used: Sequence[str],
    report: Report,
) -> None:
    """Verification-depth gate (owner ruling 2026-09-07): a source whose
    registration was never verified beyond the research record
    (verification: research-text) must not carry a CLIENT page. Mirrors
    the tier gate's audience conditional. Having a URL and having
    VERIFIED the URL are two different things - that is this field's
    whole reason to exist."""
    seen = set()
    for claim_id in claims_used:
        claim = registry.get(claim_id)
        if claim is None or not claim.source or claim.source in seen:
            continue
        seen.add(claim.source)
        src = registry.sources.get(claim.source)
        if src is not None and getattr(src, "verification", None) == "research-text":
            report.add(
                "source-unverified",
                Severity.BLOCK if spec.audience is Audience.CLIENT
                else Severity.WARNING,
                "source %r is verification: research-text (registered from "
                "the research record, URL not independently verified) - "
                "verify the URL in a browser and upgrade the registry "
                "entry before client use (cited by %s)"
                % (claim.source, claim_id),
                "claims_used",
            )


def gate_footnote_present(
    spec: PageSpec, registry: ClaimRegistry, claims_used: Sequence[str], report: Report
) -> None:
    """The page carries a working sources line, not merely a sources string.

    Checking that a `footnote` slot exists is not enough. A model that writes
    its own plausible sources line satisfies that check and in doing so
    replaces the numbered markers and the per source hyperlinks with flat
    text, which is the whole citation mechanism, and nothing reports it. So on
    an `auto` page this gate builds the footnote that build_page will build and
    inspects the runs.
    """
    if not claims_used:
        report.add(
            "footnote-missing",
            # BLOCK on evidence pages since 2026-09-07 (owner ruling,
            # sweep #6): an A page with a vacuous citation apparatus is a
            # page without evidence. The evidence-page marker is a thesis
            # on the spec - structural and tc-managed pages carry none
            # and keep the warning.
            Severity.BLOCK if getattr(spec, "thesis", None)
            else Severity.WARNING,
            "page cites no claims, so every citation gate on it is vacuous. "
            "Legitimate for structural and tc-managed pages; on an evidence "
            "page this means the citation apparatus never ran",
            "footnote",
        )
        return

    if spec.footnote != "auto":
        if "footnote" in spec.slots or (
            isinstance(spec.footnote, str) and spec.footnote.strip()
        ):
            return
        report.add(
            "footnote-missing",
            Severity.BLOCK,
            "page cites %d claims but carries no footnote" % len(set(claims_used)),
            "footnote",
        )
        return

    blocks = build_footnote(claims_used, registry)
    runs = [run for block in blocks for run in (block.get("runs") or [])]
    if not runs:
        report.add(
            "footnote-missing",
            Severity.BLOCK,
            "page cites %d claims but none of them resolves to a source in "
            "claims/sources.yaml, so no sources line can be built"
            % len(set(claims_used)),
            "footnote",
        )
        return

    # Sources stopped being numbered on 2026-10-08 (Seb), so the old check
    # here - "does the assembled line carry a 1. 2. 3." - would now block
    # every page. What it was really guarding against is a model writing its
    # own flat sources string in place of the built one, and what gives that
    # away is that the built line carries one run per source label, with the
    # hyperlink on the label. So the check is: every cited source's label is
    # a run of its own.
    _labels = {s.label for s in _cited_sources(registry, claims_used)}
    _run_texts = {run.get("text", "") for run in runs}
    _absent = sorted(l for l in _labels if l not in _run_texts)
    if _absent:
        report.add(
            "footnote-missing",
            Severity.BLOCK,
            "the assembled footnote does not carry %d cited source(s) as runs of their own "
            "(%s). A sources line written as flat text loses the hyperlinks and the per source "
            "structure" % (len(_absent), ", ".join(_absent)[:160]),
            "footnote",
        )

    linkable = _linkable_sources(registry, claims_used)
    linked = sum(1 for run in runs if run.get("href"))
    if linkable and not linked:
        report.add(
            "footnote-missing",
            Severity.BLOCK,
            "%d cited sources carry a URL but the assembled footnote has no "
            "hyperlink run" % linkable,
            "footnote",
        )
    elif not linkable:
        # Audited accounts and shareholder calls have no web address. That is
        # a legitimate unlinked footnote, not a bypassed mechanism.
        report.add(
            "footnote-unlinked",
            Severity.WARNING,
            "no cited source has a URL, so the sources line carries no links",
            "footnote",
        )


def gate_mandatory_notes(
    spec: PageSpec, registry: ClaimRegistry, claims_used: Sequence[str], report: Report
) -> None:
    """Every printed qualification the page owes actually reaches the page.

    research.md marks some lines MANDATORY FOOTNOTE. c211 is the clearest: the
    model's scrap rate of 29 percent is per tonne of metal in the vehicle,
    while the figure a reader will remember from the literature, 40 to 45
    percent, is per tonne of strip entering the body shop. Printed without that
    line the number does not merely lose context, it looks wrong.

    `note` is the machine readable form of that instruction, and this gate is
    what makes it binding. It checks the assembled footnote rather than the
    spec, because the footnote is what the reader sees.
    """
    # page-level exceptions (owner ruling (c) 2026-09-03), validated
    # BEFORE they take effect: the claim must be cited on this page, and
    # note_text must match the claim's CURRENT note verbatim - a
    # rewritten qualification voids the old judgement (drift philosophy)
    suppressed_ids = []
    for sup in getattr(spec, "suppress_notes", None) or []:
        if sup.claim not in set(claims_used):
            report.add(
                "suppress-note-invalid", Severity.BLOCK,
                "suppress_notes names %s, which this page does not cite"
                % sup.claim, "footnote")
            continue
        claim = registry.get(sup.claim)
        current = " ".join((claim.note or "").split()) if claim else ""
        stored = " ".join(sup.note_text.split())
        if not current:
            report.add(
                "suppress-note-invalid", Severity.BLOCK,
                "suppress_notes names %s, which carries no printed note"
                % sup.claim, "footnote")
            continue
        if current != stored:
            report.add(
                "suppress-note-stale", Severity.BLOCK,
                "%s: the suppressed note text no longer matches the "
                "claim's current note - the judgement was made about a "
                "different sentence. Re-confirm the exception (update "
                "note_text) or remove it. Stored: %r Current: %r"
                % (sup.claim, sup.note_text, claim.note), "footnote")
            continue
        suppressed_ids.append(sup.claim)

    required = notes_in_use(claims_used, registry,
                            suppress=suppressed_ids)
    if not required:
        return

    if spec.footnote == "auto":
        blocks = build_footnote(claims_used, registry)
    else:
        blocks = spec.slots.get("footnote") or (
            [{"style": "body", "text": spec.footnote}]
            if isinstance(spec.footnote, str)
            else []
        )

    printed = " ".join(
        " ".join(
            [block.get("text") or ""]
            + [run.get("text", "") for run in (block.get("runs") or [])]
        )
        for block in (b if isinstance(b, dict) else b.model_dump() for b in blocks)
    )
    printed = " ".join(printed.split())

    for note in required:
        # sentence-wise containment (owner order 2026-09-07, aligned
        # with build_footnote's sentence-level dedup): every SENTENCE of
        # the claim's note must reach the printed footnote; the page may
        # print a shared sentence once for several claims
        import re as _re
        sents = [" ".join(x.split()).rstrip(".")
                 for x in _re.split(r"(?<=[.!?])\s+", note.strip())
                 if x.strip()]
        missing = [x for x in sents if x not in printed]
        if missing:
            carriers = sorted(
                {c for c in set(claims_used)
                 if registry.get(c) is not None and registry.get(c).note
                 and " ".join(registry.get(c).note.split()) == note}
            )
            report.add(
                "mandatory-note-missing",
                Severity.BLOCK,
                "%s carries a note that must be printed, and the footnote does "
                "not contain it: %r" % (", ".join(carriers), note),
                "footnote",
            )


def collect_claims_used(spec: PageSpec, registry: ClaimRegistry) -> List[str]:
    """Every claim the page draws on: chart references and prose references."""
    used: List[str] = []
    for value in spec.slots.values():
        if isinstance(value, dict) and "claim" in value:
            used.append(value["claim"])
        elif hasattr(value, "claim") and isinstance(getattr(value, "claim"), str):
            used.append(value.claim)
        elif isinstance(value, list):
            for block in value:
                block = block if isinstance(block, dict) else block.model_dump()
                if block.get("claim"):
                    used.append(block["claim"])
    for text in _slot_texts(spec).values():
        used.extend(REFERENCE.findall(text))
    # Table pages cite through CELLS, not slots (the c710 board): a
    # TableClaim in spec.claims counts as used, along with every claim
    # its reference cells read. Without this the footnote-missing gate -
    # blocking on evidence pages since 2026-09-07 - false-blocked the
    # board, whose citation apparatus runs through build_table later in
    # the chain.
    # a native content table (standalone, 2026-09-11) cites the same way:
    # the whole table is the evidence of the claim it names
    _ct = getattr(spec, "content_table", None) or {}
    if _ct.get("claim") and _ct["claim"] not in used:
        used.append(_ct["claim"])
    # a table resting on several sources carries one claim per source
    # (2026-10-09). They reach the footnote through spec.claims, which this
    # function only walks for TABLE claims, so until now the second and later
    # sources of such a table skipped the tier, do-not-cite and verification
    # gates. Measured on plantest page 6: four research-text sources, one
    # warning.
    for cid in _ct.get("source_claims") or []:
        if cid not in used:
            used.append(cid)
    for cid in getattr(spec, "claims", None) or []:
        claim = registry.get(cid)
        if claim is not None and getattr(claim, "type", "") == "table"                 and cid not in used:
            used.append(cid)
            for row in getattr(claim, "rows", []) or []:
                cells = getattr(row, "cells", None) or {}
                for cell in cells.values():
                    ref = getattr(cell, "ref", None)
                    if ref and ref not in used:
                        used.append(ref)
    return used



def _verbatim_quotes(spec: PageSpec) -> List[str]:
    """The sentences this page keeps in an outside author's wording."""
    return [str(q.get("text") or "") for q in (getattr(spec, "verbatim", None) or []) if isinstance(q, dict)]


def _attribution(spec: PageSpec, quote: str) -> str:
    for q in (getattr(spec, "verbatim", None) or []):
        if isinstance(q, dict) and str(q.get("text") or "") == quote:
            return str(q.get("source") or "")
    return ""


def gate_house_style(spec: PageSpec, rules: StyleRuleSet, report: Report) -> None:
    """Second batch: language discipline.

    Unlike the structural gates, these check the words themselves, which is why
    they only became relevant once a model started writing them. The rule set
    comes from config/style_rules.md, so adding a rule needs no code change.

    A sentence listed in the page's `verbatim` field is blanked out before the
    rules run and reported as exempt, never silently (owner order 2026-09-22).
    The page_intent has already refused the page unless every such sentence
    names the source that the footnote will carry, so the reader can see whose
    wording it is.
    """
    quotes = _verbatim_quotes(spec)
    for where, text in _slot_texts(spec).items():
        scrubbed, found = mask_quotes(text, quotes) if quotes else (text, [])
        for quote in found:
            report.add(
                "verbatim-exempt",
                Severity.WARNING,
                "house style not applied to a quoted sentence at %s, attributed to %r: %r"
                % (where, _attribution(spec, quote), quote),
                where,
            )
        for hit in rules.check(scrubbed, slot=where):
            report.add(
                hit.rule,
                Severity.BLOCK if hit.severity == "block" else Severity.WARNING,
                hit.message(),
                where,
            )


def style_hits(spec: PageSpec, rules: StyleRuleSet):
    """Every style hit on a spec, for the model retry loop. Quoted sentences
    are exempt here too, so the retry loop never asks a model to rewrite
    someone else's words."""
    quotes = _verbatim_quotes(spec)
    hits = []
    for where, text in _slot_texts(spec).items():
        scrubbed, _found = mask_quotes(text, quotes) if quotes else (text, [])
        hits.extend(rules.check(scrubbed, slot=where))
    return hits

def gate_title_punctuation(spec: PageSpec, registry: ClaimRegistry, report: Report) -> None:
    """CE3: house titles end without punctuation - 228 of 231 titles across
    the four reference decks carry none (the 3 exceptions are statement
    pages, not titles). Internal sentence periods are fine; the terminal
    one is not."""
    title = (spec.title or "").strip()
    if title and title[-1] in ".!;:":
        report.add(
            "title-terminal-punctuation",
            Severity.BLOCK,
            "the title ends with %r; house titles end without punctuation "
            "(drop the final full stop, keep internal ones)" % title[-1],
            "title",
        )


_TITLE_META = __import__("re").compile(
    r"(?i)\b(not a deliverable|mechanism check|acceptance page|"
    r"internal only|do not distribute|placeholder|test page|WIP|"
    r"draft|preliminary)\b")


def gate_title_no_meta(spec: PageSpec, registry: ClaimRegistry, report: Report) -> None:
    """Owner prohibition mechanized 2026-09-03 (it had been a VERBAL rule
    and a verbally-forbidden phrase survived ~15 rebuilds in a reused
    spec, which is the whole argument for gates): a reader-facing TITLE
    never carries usage/status meta-commentary. Status lives in
    slot_status, the FILENAME and the archive doc - the places the
    acceptance ruling actually named."""
    m = _TITLE_META.search(spec.title or "")
    if m:
        report.add(
            "title-carries-status",
            Severity.BLOCK,
            "the title contains %r - usage/status commentary never goes "
            "in a reader-facing title; put it in slot_status, the "
            "filename, or the archive doc" % m.group(0),
            "title",
        )


def gate_title_not_restated(spec: PageSpec, registry: ClaimRegistry, report: Report) -> None:
    """BZ1: a figure the title carries inline is spent; an insight that
    prints it again gives the reader one fact twice. Citation via a block's
    `claim` field stays legal - that is evidence attribution, not copy."""
    title_refs = set(REFERENCE.findall(spec.title or ""))
    if not title_refs:
        return
    for slot, value in spec.slots.items():
        if not isinstance(value, list):
            continue
        for block in value:
            block = block if isinstance(block, dict) else block.model_dump()
            text = block.get("text") or ""
            for run in block.get("runs") or []:
                text += " " + (run.get("text") or "")
            dup = sorted(set(REFERENCE.findall(text)) & title_refs)
            if dup:
                report.add(
                    "title-restated",
                    Severity.BLOCK,
                    "the title already prints %s inline; this block repeats "
                    "it. Drop the figure from the body (a claim field on the "
                    "block may still cite it)" % ", ".join("{{%s}}" % d for d in dup),
                    slot,
                )


def run_gates(
    spec: PageSpec,
    registry: ClaimRegistry,
    rules: Optional[StyleRuleSet] = None,
    standalone: bool = False,
) -> Report:
    report = Report()
    claims_used = collect_claims_used(spec, registry)

    gate_references_resolve(spec, registry, report)
    gate_title_punctuation(spec, registry, report)
    gate_title_no_meta(spec, registry, report)
    gate_title_not_restated(spec, registry, report)
    gate_numbers_are_referenced(spec, registry, report)
    gate_duplicate_unit(spec, registry, report)
    gate_block_has_evidence(spec, registry, report)
    gate_scope_conflict(spec, registry, report)
    gate_tier_for_audience(spec, registry, claims_used, report)
    gate_never_with_page(spec, registry, claims_used, report)
    gate_column_comparability(spec, registry, report)
    gate_source_verification(spec, registry, claims_used, report)
    gate_footnote_present(spec, registry, claims_used, report)
    gate_mandatory_notes(spec, registry, claims_used, report)
    if rules is not None:
        gate_house_style(spec, rules, report)
    if standalone:
        # owner ruling 2026-09-10: audit-class BLOCKs become tagged warnings;
        # the finding text is kept verbatim so the report still names WHY
        demoted = Report()
        for f in report.findings:
            if f.severity is Severity.BLOCK and f.rule in AUDIT_RULES:
                demoted.add(f.rule, Severity.WARNING, STANDALONE_TAG + f.message, f.where)
            else:
                demoted.add(f.rule, f.severity, f.message, f.where)
        return demoted
    return report


def format_report(report: Report) -> str:
    if not report.findings:
        return "gates: all clear"
    lines = []
    for finding in report.blocks():
        lines.append("BLOCK   [%s] %s" % (finding.rule, finding.message))
        if finding.where:
            lines.append("        in slot: %s" % finding.where)
    for finding in report.warnings():
        lines.append("WARN    [%s] %s" % (finding.rule, finding.message))
        if finding.where:
            lines.append("        in slot: %s" % finding.where)
    lines.append(
        "gates: %d blocking, %d warnings" % (len(report.blocks()), len(report.warnings()))
    )
    return "\n".join(lines)
