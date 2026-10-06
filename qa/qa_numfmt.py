#!/usr/bin/env python3
"""Thousands-separator scan on the FINAL file (inventory gap A4, owner
batch order 2026-09-04): a run of FIVE or more unbroken digits in
reader-facing text violates the house number format ("use a space to
separate the 1000s", dwdg_house_style p5). format_value groups its own
output since 2026-09-04; this scan catches what bypasses the formatter
(hand text, template residue, drafter output).

Exemptions (owner requirement: false blocks are worse than none; the
list was reported before this went live):
  - three digits or fewer: never matched - exempt by construction.
    Threshold moved 5 -> 4 (owner finding #7, 2026-09-07): the house
    standard text ("we use spaces between thousands", p5 "use a space
    to separate the 1000s") carries NO four-digit exemption; the old
    5+ floor was gate-author simplification, not standard;
  - years (owner ruling 2026-09-15, replacing the bare-token rule that
    let "2025)" through and stopped "(2023"): a run of EXACTLY four
    digits whose value lies in 1900..2100, with no decimal part, is a
    date wherever it sits in the token - "(2023 to 2025)", "2023,",
    "Q1 2025", "2025Q1" - and no style groups year digits. It stays a
    QUANTITY, and is flagged, when a unit follows ("2025 kt", "2025
    percent", "2025 units") or a currency precedes ("EUR 2025"): the
    former blind spot is now a catch. Every other four-digit run
    (1850, 2500, 12345) is flagged as before;
  - decimal fractions: digits after "<digit>." (3.14159);
  - identifier-embedded runs: digit run touching a letter, ".", "_",
    "-", "/", "#", "+" or "@" on either side (claim-id-like tokens,
    case ids "M.12491", version strings, phone-like "+49123456",
    URL path segments);
  - URL-ish tokens: any whitespace-delimited token containing "://",
    "www." or "@" is skipped whole.
ISO codes and claim ids contain letters and never match \\d{5,} anyway.

Jurisdiction mirrors the typography gate: pipeline-written slots only.
"""
import argparse
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from pptx import Presentation

_A = "{http://schemas.openxmlformats.org/drawingml/2006/main}"


def _visible_number_text(holder):
    """Paragraph texts with SUPERSCRIPT runs removed. Lesson on record
    (2026-09-06, twice): text-level concatenation fuses footnote markers
    into adjacent digits - '4300' + marker '2' reads '43002'. Markers
    are baseline-raised runs; they are citations, not digits."""
    out = []
    for para in holder.text_frame.paragraphs:
        parts = []
        for run in para.runs:
            rPr = run._r.find(_A + "rPr")
            base = rPr.get("baseline") if rPr is not None else None
            if base and int(base) > 0:
                parts.append(" ")  # marker boundary, never a digit
            else:
                parts.append(run.text)
        out.append("".join(parts))
    return "\n".join(out)

_DIGITS = re.compile(r"\d{4,}")
_IDENT_BEFORE = set("._-/#+@")
_IDENT_AFTER = set("_-/#+@")  # no dot: "12491.5" and "10000." must flag
YEAR_MIN, YEAR_MAX = 1900, 2100
# a four-digit run followed by one of these words is a quantity, never a year
# (config/unit_names.yaml keys plus the spelled-out forms the writers use)
_UNIT_WORDS = {"share", "Mt", "kt", "units", "EUR", "kg", "count", "V", "W", "kW", "kWh", "MWh", "GWh", "TWh", "s", "h",
               "C", "A", "bps", "USD", "GBP", "days", "sets", "t", "tonnes", "tons", "percent", "million", "billion",
               "thousand", "vehicles", "cars", "robots", "plants", "jobs", "people", "employees", "cells", "packs",
               "MW", "GW", "km", "m", "litres", "liters", "hours", "units", "pieces", "MAD", "%", "M", "bn", "m2"}
_CURRENCY_BEFORE = {"EUR", "USD", "GBP", "CHF", "JPY", "CNY", "MAD", "\u20ac", "$", "\u00a3"}
# A number that follows one of these words is an IDENTIFIER, not a quantity
# (owner order 2026-09-17): a standard number, a regulation number or a UN
# dangerous-goods number is a name written in digits, and grouping it
# ("IATF 16 949") makes it wrong. The exemption is the narrowest form that
# works: the digits must START the token and the word immediately before it
# must be one of these. Everything else still has to carry its separators.
# The "Regulation (EU) 2023/1542" form needs no entry here: the year is a
# year and the part after the slash is already exempt as an identifier
# segment. Article / Regulation / Directive / Annex are in the set so the
# bare "Article 16949" form of a citation reads the same way.
_IDENT_PREFIX = {"IATF", "ISO", "IEC", "UN", "EN", "DIN", "ASTM", "SAE", "GB",
                 "ARTICLE", "REGULATION", "DIRECTIVE", "ANNEX"}
_STRIP = ".,;:!?()[]\u2019\u201d\u2018\u201c'\""


def _is_year(tok, a, b, prev_tok, next_tok):
    """Exactly four digits, 1900..2100, no decimal part, no unit after,
    no currency before (owner ruling 2026-09-15)."""
    run = tok[a:b]
    if len(run) != 4 or not YEAR_MIN <= int(run) <= YEAR_MAX:
        return False
    before = tok[a - 1] if a > 0 else ""
    after = tok[b] if b < len(tok) else ""
    if before == "." and a > 1 and tok[a - 2].isdigit():
        return False  # the fraction of 3.2025
    if after == "." and b + 1 < len(tok) and tok[b + 1].isdigit():
        return False  # 2025.5 is a quantity
    # a unit or currency binds only to a BARE year token: "2025 kt" is a
    # quantity, "2025, million tonnes" is a year followed by a new phrase
    if b == len(tok) and next_tok.strip(_STRIP) in _UNIT_WORDS:
        return False
    if a == 0 and prev_tok.strip(_STRIP) in _CURRENCY_BEFORE:
        return False
    return True


def _violations_in(text):
    """Line by line: a unit word binds a bare year only on the same line
    (2026-09-16: the chart header's unit line "GWh" under a title ending in
    2030 is not "2030 GWh")."""
    out = []
    for line in str(text).splitlines() or [""]:
        out += _violations_in_line(line)
    return out


def _violations_in_line(text):
    out = []
    toks = text.split()
    for i, tok in enumerate(toks):
        if "://" in tok or "www." in tok or "@" in tok:
            continue
        prev_tok = toks[i - 1] if i > 0 else ""
        next_tok = toks[i + 1] if i + 1 < len(toks) else ""
        for m in _DIGITS.finditer(tok):
            a, b = m.start(), m.end()
            if _is_year(tok, a, b, prev_tok, next_tok):
                continue
            if a == 0 and prev_tok.strip(_STRIP).upper() in _IDENT_PREFIX:
                continue  # a standard, regulation or UN number, not a quantity
            before = tok[a - 1] if a > 0 else ""
            after = tok[b] if b < len(tok) else ""
            # "." BEFORE always exempts: a decimal fraction (3.14159)
            # or an identifier segment (M.12491, v2.10000) - both fine.
            # "." AFTER never exempts: "12491.5" is an ungrouped integer
            # part and "10000." is just a sentence period.
            if before.isalpha() or before in _IDENT_BEFORE:
                continue
            if after.isalpha() or after in _IDENT_AFTER:
                continue
            out.append(m.group(0))
    return out


def _digit_adjacent_markers(holder):
    """Superscript citation directly after a digit reads as an exponent
    (owner hard rule, mechanized 2026-09-07). Returns offending contexts."""
    out = []
    prev_tail = ""
    for para in holder.text_frame.paragraphs:
        prev_tail = ""
        for run in para.runs:
            rPr = run._r.find(_A + "rPr")
            base = rPr.get("baseline") if rPr is not None else None
            if base and int(base) > 0 and prev_tail[-1:].isdigit():
                out.append("%s^%s" % (prev_tail[-12:], run.text))
            if run.text:
                prev_tail = run.text
    return out


def check_numfmt(final, scope=None):
    prs = Presentation(str(final))
    problems, checked = [], 0
    for sh in prs.slides[0].shapes:
        if scope is not None and sh.name not in scope:
            continue
        holders = []
        if getattr(sh, "has_table", False) and sh.has_table:
            tbl = sh.table
            for r in range(len(tbl.rows)):
                for c in range(len(tbl.columns)):
                    cell = tbl.cell(r, c)
                    if not cell.is_spanned and cell.text_frame.text.strip():
                        holders.append(("%s!r%dc%d" % (sh.name, r, c),
                                        _visible_number_text(cell)))
        elif getattr(sh, "has_text_frame", False):
            t = sh.text_frame.text
            if t.replace("​", "").strip():
                holders.append((sh.name, _visible_number_text(sh)))
        for label, text in holders:
            checked += 1
            for run in _violations_in(text):
                problems.append(
                    "%s: %r carries no thousands separators - the house "
                    "format is a space every three digits (in %r)"
                    % (label, run, text[:50]))
        # digit-adjacent citation markers (exponent misread)
        marker_holders = []
        if getattr(sh, "has_table", False) and sh.has_table:
            tbl = sh.table
            marker_holders = [tbl.cell(r, c)
                              for r in range(len(tbl.rows))
                              for c in range(len(tbl.columns))
                              if not tbl.cell(r, c).is_spanned]
        elif getattr(sh, "has_text_frame", False):
            marker_holders = [sh]
        for holder in marker_holders:
            for ctx in _digit_adjacent_markers(holder):
                problems.append(
                    "%s: citation marker sits directly after a digit and "
                    "reads as an exponent (%r) - defer it past a word or "
                    "rewrite the sentence" % (sh.name, ctx))
    if checked == 0:
        problems.append("zero text blocks checked - nothing verified (s27)")
    return problems, checked


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("final")
    ap.add_argument("--scope", default="")
    a = ap.parse_args()
    scope = set(x for x in a.scope.split(",") if x) or None
    problems, checked = check_numfmt(a.final, scope)
    for pr in problems[:20]:
        print("  FAIL   [numfmt] %s" % pr)
    print("  note   numfmt: %d text block(s) scanned" % checked)
    print("  result %s" % ("FAIL" if problems else "PASS"))
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())
