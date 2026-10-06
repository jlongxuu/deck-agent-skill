"""The two B-page rules (N23, CH4 design s4.3), with their positive tests.

B-class pages carry no claim lineage, so the A-side gates have no defined
domain on them. Two replacements keep the zero-fabrication property:

  b-page-no-claims     BLOCK. A B spec containing a {{cNNN}} reference or a
                       claim: field is a misclassified A page; the error
                       surfaces here instead of the page silently running
                       without lineage checks.
  number-without-brief BLOCK. Every figure on a B page must appear verbatim
                       in brief.yaml (or the shipped template copy, which is
                       not written by us). Week counts, dates and team years
                       are numbers too; their source of truth is the brief,
                       the way claims are the source for A pages.

Section 21 discipline: a rule ships with sentences it MUST catch. Run
    python3 engine/b_gates.py --selftest
after editing either rule; the should-catch and must-pass sentences below
are the record.
"""

import re
import sys
from pathlib import Path
from typing import List

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from engine.resolve import REFERENCE

NUMBER = re.compile(r"\d[\d,]*(?:\.\d+)?")


def _strings(value, path=""):
    if isinstance(value, str):
        yield path, value
    elif isinstance(value, dict):
        for k, v in value.items():
            yield from _strings(v, "%s.%s" % (path, k) if path else str(k))
    elif isinstance(value, list):
        for i, v in enumerate(value):
            yield from _strings(v, "%s[%d]" % (path, i))


def _claim_fields(value):
    if isinstance(value, dict):
        for k, v in value.items():
            if k == "claim":
                yield v
            else:
                yield from _claim_fields(v)
    elif isinstance(value, list):
        for v in value:
            yield from _claim_fields(v)


def b_page_no_claims(spec: dict) -> List[str]:
    problems = []
    for cid in _claim_fields(spec):
        problems.append("b-page-no-claims: claim field %r on a B page - if "
                        "this page cites evidence it is an A page" % cid)
    for path, text in _strings(spec):
        for m in REFERENCE.finditer(text):
            problems.append("b-page-no-claims: reference {{%s}} at %s"
                            % (m.group(1), path))
    return problems


def brief_numbers(brief: dict) -> set:
    nums = set()
    for _, text in _strings(brief):
        for m in NUMBER.finditer(text):
            nums.add(m.group(0).replace(",", ""))
    # numeric YAML values (a year typed as int) serialize through str()
    def add_raw(v):
        if isinstance(v, (int, float)):
            nums.add(str(v))
        elif isinstance(v, dict):
            for x in v.values():
                add_raw(x)
        elif isinstance(v, list):
            for x in v:
                add_raw(x)
    add_raw(brief)
    return nums


def number_without_brief(slots: dict, brief: dict) -> List[str]:
    """Every figure in drafted/brief-filled slot text must come from the
    brief. Slot text is what WE write; template fixed copy never passes
    through here."""
    allowed = brief_numbers(brief)
    problems = []
    for path, text in _strings(slots):
        for m in NUMBER.finditer(text):
            tok = m.group(0).replace(",", "")
            if tok not in allowed:
                problems.append(
                    "number-without-brief: %r at %s is not in brief.yaml - "
                    "a B-page figure needs a brief entry the way an A-page "
                    "figure needs a claim" % (m.group(0), path))
    return problems


# ---------------------------------------------------------------------------
# positive tests (s21: a rule goes live with sentences it must catch)
# ---------------------------------------------------------------------------

SHOULD_CATCH_CLAIMS = [
    {"slots": {"body": "Germany holds {{c215}} of the pool"}},
    {"slots": {"chart": {"claim": "c213"}}},
    {"slots": {"insights": [{"claim": "c218", "text": "Kenitra grows"}]}},
]
MUST_PASS_CLAIMS = [
    {"slots": {"body": "Three workstreams over five weeks"}},  # words, not refs
]

BRIEF = {"client": "BCM", "date": "September 2026",
         "workstreams": ["Stream 1", "Stream 2", "Stream 3"],
         "kickoff": "27 August", "duration_weeks": 5}
SHOULD_CATCH_NUMBERS = [
    {"m": "The market grew 12 percent last year"},       # research-shaped figure
    {"m": "We deliver in 6 weeks"},                       # contradicts brief's 5
    {"m": "Workstream 4 covers logistics"},               # invented workstream
]
MUST_PASS_NUMBERS = [
    {"m": "Kick-off on 27 August, final SteerCo after 5 weeks"},
    {"m": "Three workstreams: Stream 1, Stream 2, Stream 3"},
    {"m": "Proposal for BCM, September 2026"},
]



# ---------------------------------------------------------------------------
# B1/B2 (owner 2026-08-31): the b_drafter output contract.
#
# Free text had no paragraph contract and produced three pathologies in one
# deck (p12 markdown dashes on top of the slot's own bullets, p13 soft
# newlines becoming one bullet per line, p14 one unbroken paragraph per
# column). The contract is structural - same idea as the filler's block
# sequence: body slots are LISTS of entries, validation rejects free text,
# and nothing ever guesses what a newline meant.
# ---------------------------------------------------------------------------

# Slot roles that take an entry list. Enumerated on purpose: a new B-draft
# body role must be added here consciously, not absorbed by a heuristic.
# Completed by the full-census sweep (owner order 2026-08-31) - every
# multi-line body-class role is in, whether or not today's decks draft it:
# row_body / case_intro / person_card / experience_entries /
# profile_relevance_bullets joined column_body / deliverable_outline /
# priorities_sidebar. Left out with reasons: insights_body (A-chain filler,
# native block structure), row_label (a wrapped phrase, not paragraphs),
# row_cell + step_objective + step_how (single-thought grid cells; the
# prose-cell warning polices multi-sentence cells), name_and_link (one
# line). The census lives in the 2026-08-31 report.
LIST_ROLES = {"column_body", "deliverable_outline", "priorities_sidebar",
              "row_body", "case_intro", "person_card",
              "experience_entries", "profile_relevance_bullets"}

# Roles whose slots the ARTIFACT-level structure QA inspects
# (qa_pptx --require-structure). INCLUSION CRITERION, on record (owner
# ruling 2026-08-31): a role enters when its content is FREE TEXT that
# can legitimately run to several paragraphs; FIELD-TYPE roles (fixed
# fields - a name plus a title) and single-phrase roles stay out, because
# field content is structured by what its fields ARE and needs no bullet
# to show it. Ruled out under that criterion: person_card (name + role,
# fixed fields). Slots with one paragraph skip automatically either way.
STRUCTURE_ROLES = (LIST_ROLES | {"insights_body"}) - {"person_card"}

_BULLET_GLYPHS = ("-", "*", "\u2022", "\u2013", "\u2014")
_STATUS_WORDS = re.compile(r"\b(preliminary|draft)\b", re.IGNORECASE)


def _entry_texts(value):
    """(style, text) rows from one list-slot value; None if malformed."""
    if not isinstance(value, list) or not value:
        return None
    rows = []
    for e in value:
        if isinstance(e, str):
            rows.append(("body", e))
        elif isinstance(e, dict) and isinstance(e.get("text"), str) \
                and e.get("style", "body") in ("head", "body", "gap"):
            rows.append((e.get("style", "body"), e["text"]))
        elif isinstance(e, dict) and e.get("style") == "gap" \
                and not e.get("text"):
            rows.append(("gap", ""))
        else:
            return None
    return rows


def check_b_slots(slots: dict, caps: dict) -> List[str]:
    """Structural contract for b_drafter output. caps is the per-slot
    element dict (role / max_chars / max_lines / chars_per_line)."""
    problems = []
    for key, cap in caps.items():
        role = (cap or {}).get("role")
        if role == "sources_and_notes":
            continue  # b_footnote_contract owns it
        value = slots.get(key)
        if value is None:
            continue  # required_slots handling is the caller's business
        if role in LIST_ROLES:
            rows = _entry_texts(value)
            if rows is None:
                problems.append(
                    "slot %r must be a LIST of entries ({style: head|body, "
                    "text: ...} or plain strings), not free text - the "
                    "slot's shape draws its own bullets and paragraphs"
                    % key)
                continue
            cpl = cap.get("chars_per_line") or 45
            max_words = max(8, (2 * cpl) // 6)
            lines = 0
            for style, text in rows:
                if style == "gap":
                    lines += 1
                    continue
                if "\n" in text:
                    problems.append(
                        "slot %r entry contains a newline (%r) - one entry "
                        "is one paragraph, split it into two entries"
                        % (key, text[:40]))
                if text.strip().startswith(_BULLET_GLYPHS):
                    problems.append(
                        "slot %r entry starts with a bullet glyph (%r) - "
                        "the slot draws its own bullets, write the text "
                        "bare" % (key, text[:40]))
                words = len(text.split())
                if words > max_words:
                    problems.append(
                        "slot %r entry runs %d words, cap %d (about two "
                        "rendered lines at %d chars/line): %r"
                        % (key, words, max_words, cpl, text[:40]))
                lines += max(1, -(-len(text) // cpl))
            if cap.get("max_lines") and lines > cap["max_lines"]:
                problems.append(
                    "slot %r: about %d rendered lines exceeds max_lines %d "
                    "- cut entries, do not squeeze" % (key, lines,
                                                       cap["max_lines"]))
        else:
            if not isinstance(value, str):
                problems.append("slot %r takes a plain string" % key)
                continue
            if "\n" in value:
                problems.append(
                    "slot %r is single-line and contains a newline" % key)
            if cap.get("max_lines") and cap.get("chars_per_line"):
                est = max(1, -(-len(value) // cap["chars_per_line"]))
                if est > cap["max_lines"]:
                    problems.append(
                        "slot %r: about %d rendered lines exceeds "
                        "max_lines %d" % (key, est, cap["max_lines"]))
    return problems


def b_footnote_contract(slots: dict) -> List[str]:
    """B2 (owner 2026-08-31): a B page's footnote is not the drafter's to
    write freely. Allowed: absent, empty, or the house Notes form. Status
    words never - status lives in the deck status field."""
    v = slots.get("footnote")
    if v is None or (isinstance(v, str) and not v.strip()):
        return []
    problems = []
    if not isinstance(v, str):
        problems.append("footnote takes a plain string or stays empty")
        return problems
    if not v.startswith("Notes: "):
        problems.append(
            "footnote %r is free text - a B footnote is either empty or "
            "the house form 'Notes: ...' (sources lines are A-page "
            "machinery, and the drafter may not imitate them)" % v[:50])
    m = _STATUS_WORDS.search(v)
    if m:
        problems.append(
            "footnote carries the status word %r - status belongs to the "
            "deck status field, never a footnote" % m.group(0))
    return problems


def selftest() -> int:
    failed = 0
    for case in SHOULD_CATCH_CLAIMS:
        if not b_page_no_claims(case):
            print("MISS b-page-no-claims:", case); failed += 1
    for case in MUST_PASS_CLAIMS:
        if b_page_no_claims(case):
            print("FALSE-POSITIVE b-page-no-claims:", case); failed += 1
    for case in SHOULD_CATCH_NUMBERS:
        if not number_without_brief(case, BRIEF):
            print("MISS number-without-brief:", case); failed += 1
    for case in MUST_PASS_NUMBERS:
        hits = number_without_brief(case, BRIEF)
        if hits:
            print("FALSE-POSITIVE number-without-brief:", case, hits); failed += 1
    print("b_gates selftest:", "PASS" if not failed else "%d FAILURE(S)" % failed)
    return failed


if __name__ == "__main__":
    if "--selftest" in sys.argv:
        sys.exit(selftest())
    print(__doc__)


def slot_reconcile(els, blocks):
    """N37 (owner 2026-09-03): mapping-declared text shapes missing from
    the payload, as a sorted list. Denominator = the MAPPING's text
    elements - a brand file the build never writes, so the payload
    cannot shrink it (the A-path footnote splice was the live example
    of exactly that silent shrink)."""
    declared = {e["shape_name"] for e in (els or {}).values()
                if isinstance(e, dict) and e.get("kind") == "text"
                and e.get("shape_name")}
    return sorted(declared - set(blocks or {})), len(declared)

