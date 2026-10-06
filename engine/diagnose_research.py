#!/usr/bin/env python3
"""Structure diagnostic for a research.md - reads, never extracts (a0/M1).

Run this the moment a new research document lands, BEFORE any code is
adapted to it: the correct shape of the Unit-enum extension and of the
section addressing (CI3 design s2.2/s2.3) depends on what the real
document looks like. Look first, then change code.

    python3 engine/diagnose_research.py path/to/research.md

Reports: h2/h3 section census with word counts (flagging > 2500), digit
density, the numeric-unit inventory with NOT-IN-ENUM marks, the source
naming forms it can spot (with examples, for a human read), and whether
headings carry N. / N.M numbering (decides ordinal vs numbered
addressing).
"""

import re
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from schemas.models import Unit

WORD_LIMIT = 2500
NUM = re.compile(r"(?<![\w.])\d[\d,]*(?:\.\d+)?")
# a unit token right after a number: "6.48 Mt", "30 percent", "450 kt/yr"
UNIT_AFTER = re.compile(r"(?<![\w.])\d[\d,]*(?:\.\d+)?\s*"
                        r"(%|[A-Za-z][A-Za-z0-9/]{0,11})")
# a currency-style prefix right before a number: "EUR 650m", "USD 2bn"
UNIT_BEFORE = re.compile(r"\b([A-Z]{2,4})\s*\d")
STOPWORDS = {
    "and", "or", "to", "of", "in", "by", "the", "a", "an", "for", "at",
    "on", "with", "from", "is", "was", "are", "were", "per", "vs",
    "than", "but", "as", "that", "into", "over", "out", "off", "up",
    "down", "not", "no", "it", "its", "their", "his", "her", "this",
    "while", "why", "equals", "times", "january", "february", "march",
    "april", "may", "june", "july", "august", "september", "october",
    "november", "december", "jan", "feb", "mar", "apr", "jun", "jul",
    "aug", "sep", "sept", "oct", "nov", "dec",
}
ENUM_TOKENS = {
    "share": Unit.SHARE, "percent": Unit.SHARE, "%": Unit.SHARE,
    "Mt": Unit.MT, "kt": Unit.KT, "units": Unit.UNITS,
    "EUR": Unit.EUR, "kg": Unit.KG, "count": Unit.COUNT,
}
GRADE = re.compile(r"^\*{0,2}(P[1-5])\*{0,2}$")
NOT_EXTRACT_KW = re.compile(
    r"source|index|correction|open question|log\b|inventory|glossary|"
    r"terminolog", re.I)
LINK_TARGET = re.compile(r"\]\([^)]*\)")
BARE_URL = re.compile(r"https?://\S+")


def strip_links(text):
    """Remove link-syntax character ranges: markdown link targets and bare
    URLs. Shape rule, not semantics (owner's ruling 2026-08-31): digits
    inside link syntax are address bytes, not data."""
    return BARE_URL.sub(" ", LINK_TARGET.sub("]()", text))


def flag_section(title, body):
    """Maybe-not-extractable criteria with evidence. Heuristics: they REPORT
    (a0) and mark proposal rows (b2/M4); they never decide."""
    crits = []
    m = NOT_EXTRACT_KW.search(title)
    if m:
        crits.append("heading keyword %r" % m.group(0))
    words = max(len(body.split()), 1)
    urls = len(re.findall(r"https?://", body))
    nonblank = [l for l in body.splitlines() if l.strip()]
    if 100.0 * urls / words > 8:
        crits.append("URL density %.1f/100w" % (100.0 * urls / words))
    if nonblank and sum(1 for l in nonblank if "http" in l) / len(nonblank) >= 0.4:
        crits.append("%d of %d lines carry links"
                     % (sum(1 for l in nonblank if "http" in l), len(nonblank)))
    return crits


SOURCE_PATTERNS = [
    ("parenthetical", re.compile(r"\(([^()]{0,60}(?:[Ss]ource|20\d\d)[^()]{0,60})\)")),
    ("according-to", re.compile(r"[Aa]ccording to ([^,.;]{3,50})")),
    ("agency-verb", re.compile(r"\b([A-Z][\w&. ]{1,30}?)\s+"
                               r"(?:estimates|reports|puts|says|forecasts|projects)\b")),
    ("url", re.compile(r"https?://\S+")),
    ("bracket-ref", re.compile(r"\[[^\]]{1,40}\]\(")),
]


def main():
    if len(sys.argv) != 2:
        print(__doc__)
        return 2
    path = Path(sys.argv[1])
    text = path.read_text(encoding="utf-8")
    lines = text.splitlines()

    heads = [(i, len(l) - len(l.lstrip("#")), l.lstrip("# ").strip())
             for i, l in enumerate(lines) if re.match(r"^#{1,6} ", l)]
    levels = Counter(lv for _, lv, _ in heads)

    print("== %s: %d lines, %d words" % (path.name, len(lines),
                                         len(text.split())))
    print("heading census: " + ", ".join(
        "h%d x%d" % (lv, n) for lv, n in sorted(levels.items())))
    beyond = [t for _, lv, t in heads if lv > 3]
    if beyond:
        print("  NOTE: %d heading(s) deeper than h3 - split_markdown only "
              "reads h2/h3, these fold into their parent: %s"
              % (len(beyond), [t[:40] for t in beyond[:4]]))

    numbered = sum(1 for _, lv, t in heads if lv in (2, 3)
                   and re.match(r"^\d+(\.\d+)*\.? ", t))
    h23 = levels.get(2, 0) + levels.get(3, 0)
    print("numbering: %d of %d h2/h3 headings carry N. / N.M prefixes -> %s"
          % (numbered, h23,
             "numbered addressing works" if h23 and numbered == h23 else
             "use h2 ORDINAL addressing (CI3 s2.2)"))

    # per-h2 sections with their h3 children
    print("\n== sections (word count, digit density per 100 words)")
    h2s = [(i, t) for i, lv, t in heads if lv == 2]
    over = []
    for k, (start, title) in enumerate(h2s):
        end = h2s[k + 1][0] if k + 1 < len(h2s) else len(lines)
        body = "\n".join(lines[start + 1:end])
        words = len(body.split())
        digits = len(NUM.findall(body))
        density = 100.0 * digits / max(words, 1)
        flag = "  OVER %d - SPLIT BEFORE EXTRACTING" % WORD_LIMIT \
            if words > WORD_LIMIT else ""
        h3n = sum(1 for i2, lv, _ in heads if lv == 3 and start < i2 < end)
        print("  %2d | %-52s %5dw %3dn %5.1f/100w  h3x%d%s"
              % (k + 1, title[:52], words, digits, density, h3n, flag))
        if words > WORD_LIMIT and h3n == 0:
            over.append(title)
    if over:
        print("  sections over the limit WITHOUT h3 children (author must "
              "split): %s" % [t[:40] for t in over])

    # candidate series (output 1, M-CI2): 3+ numeric values in one table
    # row/column or one prose line. Candidates, not verdicts - a human reads
    # the shapes. Years are counted separately so a bare year list does not
    # masquerade as a value series.
    print("\n== candidate series (3+ numbers in one row / column / line; "
          "digits inside link syntax do not count)")
    excluded = []
    def yearish(tok):
        return re.fullmatch(r"(19|20)\d\d", tok.replace(",", "")) is not None
    n_candidates = 0
    i = 0
    while i < len(lines):
        if lines[i].lstrip().startswith("|"):
            tstart = i
            while i < len(lines) and lines[i].lstrip().startswith("|"):
                i += 1
            rows = [[c.strip() for c in l.strip().strip("|").split("|")]
                    for l in lines[tstart:i]
                    if not re.match(r"^\s*\|[\s:|-]+\|?\s*$", l)]
            if not rows:
                continue
            width = max(len(r) for r in rows)
            for col in range(width):
                cells = [r[col] for r in rows[1:] if col < len(r)]
                raw = [m.group(0) for c in cells for m in [NUM.search(c)] if m]
                nums = [m.group(0) for c in cells
                        for m in [NUM.search(strip_links(c))] if m]
                if len(nums) >= 3:
                    yr = sum(1 for n in nums if yearish(n))
                    n_candidates += 1
                    print("  line %d  TABLE col %d: %d numeric cells "
                          "(%d yearish)  e.g. %s"
                          % (tstart + 1, col + 1, len(nums), yr, nums[:5]))
                elif len(raw) >= 3:
                    excluded.append(("line %d TABLE col %d" % (tstart + 1, col + 1),
                                     len(raw), len(nums)))
            for rno, r in enumerate(rows[1:], 2):
                raw_n = sum(1 for c in r for _ in NUM.finditer(c))
                nums = []
                for c in r:
                    nums.extend(m.group(0) for m in NUM.finditer(strip_links(c)))
                if len(nums) < 4 and raw_n >= 4:
                    excluded.append(("line %d TABLE row %d" % (tstart + 1, rno),
                                     raw_n, len(nums)))
                if len(nums) >= 4:
                    yr = sum(1 for n in nums if yearish(n))
                    n_candidates += 1
                    print("  line %d  TABLE row %d: %d numbers "
                          "(%d yearish)  %s"
                          % (tstart + 1, rno, len(nums), yr,
                             " | ".join(r)[:80]))
            continue
        raw_toks = NUM.findall(lines[i])
        toks = NUM.findall(strip_links(lines[i]))
        if len(toks) >= 3 and not lines[i].lstrip().startswith("#"):
            yr = sum(1 for n in toks if yearish(n))
            if len(toks) - yr >= 3:
                n_candidates += 1
                print("  line %d  TEXT: %d numbers (%d yearish)  %s"
                      % (i + 1, len(toks), yr,
                         strip_links(lines[i]).strip()[:84]))
        elif len(raw_toks) >= 3 and not lines[i].lstrip().startswith("#"):
            yrr = sum(1 for n in raw_toks if yearish(n))
            if len(raw_toks) - yrr >= 3:
                excluded.append(("line %d TEXT: %s" % (i + 1,
                                 lines[i].strip()[:60]),
                                 len(raw_toks), len(toks)))
        i += 1
    if excluded:
        print("  -- excluded by the link-syntax rule (M6 diff: verify these "
              "are all URL false hits):")
        for where, before, after in excluded:
            print("     %-52s %d nums -> %d after stripping link syntax"
                  % (where, before, after))
    print("  candidate series total: %d (before link stripping the "
          "candidate count would be %d)" % (n_candidates,
                                            n_candidates + len(excluded)))
    if not n_candidates:
        print("  <-- ZERO: the chart chain cannot be exercised on this "
              "document; chart-data-applied would be vacuous (s27)")

    # sections that should perhaps not be extracted (output 3): report the
    # criteria and the evidence, decide nothing
    print("\n== sections flagged as maybe-not-extractable "
          "(criteria + evidence; the owner rules)")
    flagged = set()
    section_stats = []
    for k, (start, title) in enumerate(h2s):
        end = h2s[k + 1][0] if k + 1 < len(h2s) else len(lines)
        body = "\n".join(lines[start + 1:end])
        words = max(len(body.split()), 1)
        crits = flag_section(title, body)
        section_stats.append((k, title, start, end, words))
        if crits:
            flagged.add(k)
            print("  %2d | %-46s %s" % (k + 1, title[:46], "; ".join(crits)))
    if not flagged:
        print("  none")

    # density, gross and net (output 2): net excludes the flagged sections,
    # and says so - the exclusion list is the line above, not a silent choice
    g_words = g_nums = n_words = n_nums = 0
    for k, title, start, end, words in section_stats:
        body = strip_links("\n".join(lines[start + 1:end]))
        nums = len(NUM.findall(body))
        g_words += words; g_nums += nums
        if k not in flagged:
            n_words += words; n_nums += nums
    print("\n== digit density: gross %.1f/100w (%d nums / %d words), "
          "net of flagged sections %.1f/100w (%d / %d)"
          % (100.0 * g_nums / max(g_words, 1), g_nums, g_words,
             100.0 * n_nums / max(n_words, 1), n_nums, n_words))

    # P1-P5 inline grading coverage (output: phenomenon only, no mapping)
    print("\n== author-side P1-P5 grading (phenomenon report, mapping "
          "is the owner's call)")
    legend_rows = fact_rows = graded_rows = 0
    dist = Counter()
    for l in lines:
        if not l.lstrip().startswith("|"):
            continue
        if re.match(r"^\s*\|[\s:|-]+\|?\s*$", l):
            continue
        cells = [c.strip() for c in l.strip().strip("|").split("|")]
        grades = [GRADE.match(c).group(1) for c in cells if GRADE.match(c)]
        if cells and GRADE.match(cells[0]):
            legend_rows += 1
            continue
        fact_rows += 1
        if grades:
            graded_rows += 1
            dist[grades[0]] += 1
    prose_grades = Counter(m.group(1) for l in lines
                           if not l.lstrip().startswith(("|", "#"))
                           for m in re.finditer(r"\b(P[1-5])\b", l))
    print("  table fact rows: %d, of which graded: %d (%.0f%%)  "
          "distribution: %s" % (fact_rows, graded_rows,
          100.0 * graded_rows / max(fact_rows, 1), dict(sorted(dist.items()))))
    print("  legend rows (grade-definition table): %d" % legend_rows)
    print("  P-grade tokens in prose outside tables: %s"
          % (dict(sorted(prose_grades.items())) or "none"))

    # unit inventory
    hits = Counter()
    text_stripped = strip_links(text)
    for m in UNIT_AFTER.finditer(text_stripped):
        tok = m.group(1)
        # single-char units are real in electrical domains (48 V, 500 W,
        # 5C rate, 90 s); keep the uppercase ones and %, drop other 1-chars
        if tok.lower() in STOPWORDS:
            continue
        if len(tok) == 1 and tok not in ("%", "V", "W", "C", "A", "s", "h"):
            continue
        hits[tok] += 1
    for m in UNIT_BEFORE.finditer(text_stripped):
        hits[m.group(1)] += 1
    print("\n== numeric-unit inventory (full, sorted by frequency, "
          "no truncation)")
    known = {u.value for u in Unit}
    for tok, n in hits.most_common():
        mapped = tok in known or tok in ENUM_TOKENS
        print("  %-14s x%-4d %s" % (tok, n,
              "" if mapped else "<-- NOT IN Unit ENUM"))

    # source naming forms
    print("\n== source naming forms (heuristic, read the examples yourself)")
    for name, pat in SOURCE_PATTERNS:
        found = pat.findall(text)
        if not found:
            print("  %-14s none found" % name)
            continue
        ex = found[0] if isinstance(found[0], str) else found[0][0]
        print("  %-14s x%-4d e.g. %r" % (name, len(found), str(ex)[:60]))
    print("\ndiagnostic only - nothing was extracted, nothing was written.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
