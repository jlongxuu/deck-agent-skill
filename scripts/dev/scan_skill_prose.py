#!/usr/bin/env python3
"""Run the house writing rules over the skill's OWN prose.

The skill teaches rules it should keep in its own text. Not all of them
apply: `meta-text` bans "this page" on a SLIDE, and the skill's prose talks
about pages for a living. So this scans the rules that govern readable
English anywhere, and names the ones it deliberately leaves out.

    python3 scripts/dev/scan_skill_prose.py [--all]

Code blocks in the markdown are skipped: a snippet is code, and the rules
are about prose. --all adds the rules that are scoped to slide copy, for a
look at what they would catch.
"""
import argparse
import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
SKILL = REPO / "skill/dwdg-slides"

# Rules that govern readable English wherever it is written. Patterns are
# the ones in config/style_rules.md, copied so this script stays standalone.
PROSE_RULES = {
    "no-dashes": r"[–—]",
    "negation-contrast": (r"(?:^|[\s(\"'])[\w\-']+(?:\s+[\w\-']+){0,8},\s*not\s+"
                          r"(?!least\b|only\b|just\b|yet\b|even\b)\w|\brather than\b|\binstead of\b"),
    "summary-opener": (r"(?:^|(?<=[.!?]\s))\s*(?:in summary|in short|overall|ultimately|"
                       r"broadly|at its core|it is (?:worth|important) (?:noting|to note)|"
                       r"this (?:highlights|underscores|suggests that)|the key takeaway)\b"),
    "hedge-stack": r"\b(?:may|might|could|can)\s+(?:potentially|possibly|perhaps|arguably)\b",
    "nominalisation": r"\b(?:the|a|an)\s+\w+(?:tion|ment|ance|ence|ity)\s+of\b",
    "vague-quantifier": (r"(?<!\w)(?:significantly|significant|substantially|substantial|"
                         r"considerably|considerable|robust|meaningful growth|strong performance|"
                         r"a number of|various|far exceeds|far exceed|far above|far below|"
                         r"well above|well below|vastly|dramatically|markedly|large majority|"
                         r"vast majority|overwhelming majority)(?!\w)"),
    "dangling-quantifier": (r"\b(?:as|of|at)\s+(?:roughly|about|around)\s*"
                            r"(?=[,.;:)]|(?:and|or|but|with|which)\b)"),
    "unit-spelled-out": (r"(?<!\w)(?:per cent|gigawatt hours?|gigawatt-hours?|megawatt hours?|"
                         r"kilowatt hours?|terawatt hours?|million tonnes|thousand tonnes|"
                         r"kilotonnes|million euros?|billion euros?|million dollars|"
                         r"billion dollars|kilometres|kilometers|square metres|square meters)(?!\w)"),
}

# Rules that are about what goes ON a slide. The skill's prose is a manual,
# and applying these to it would be a category error; listed so the choice
# is on the record rather than implied.
SLIDE_ONLY = {
    "meta-text": (r"(?<!\w)(?:read each|read the|what we compare|this page|this slide|"
                  r"the table shows|the chart shows|as shown|overview of|summary of)(?!\w)"),
    "subhead-asserts": (r"(?<!\w)(?:already|proven|strong|leading|best|ready|built for|"
                        r"in place|why|therefore|shows that|means that)(?!\w)"),
    "noun-chain": (r"(?<![\w,])(?-i:(?!(?:the|a|an|its|our|their|this|these)\s)[a-z]{4,}"
                   r"(?:\s+(?!(?:of|in|for|to|and|or|is|are|was|were|with|from|by|at|on|that|"
                   r"which|than|then|when|while|will|would|have|has|had|been|but|not|the|its|"
                   r"this|these|those|their|our|your)\b)[a-z]{4,}){4,})(?=\s+(?:is|are|was|were|"
                   r"will|has|have))"),
}

# The brand master's own XML carries three en dashes: the editor prompt
# "Contents/Agenda - click to edit" on two Agenda layouts, and the Office
# table style name "Medium Style 2 - Accent 1". None is page copy, none can
# reach a built page, and removing them would mean editing the brand pack.
KNOWN_DASH_EXCEPTIONS = 3


def prose_lines(path):
    """(line number, text) for the prose of a markdown file.

    Fenced blocks are code. Indented blocks are NOT: the skill writes its
    tables of frames, sizes and checks as indented text, and those are
    prose a reader reads.
    """
    out, fenced = [], False
    for i, raw in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if raw.lstrip().startswith("```"):
            fenced = not fenced
            continue
        if fenced:
            continue
        out.append((i, raw))
    return out


# A rule has to name the thing it bans, and an example of the bad form has
# to show it. Two ways a line says "this is a quotation, not my own voice":
BAD_EXAMPLE = re.compile(r"^\s*(?:avoid|bad)\b[:\s]", re.I)


def excused(line, start, end):
    """Is the matched span a quotation, or the skill's own voice?"""
    if BAD_EXAMPLE.match(line):
        return True
    # some patterns swallow the delimiter in front of the phrase, so walk
    # the start forward to the first real character before counting quotes
    while start < end and not line[start].isalnum():
        start += 1
    before = line[:start].count('"')
    after = line[end:].count('"')
    return before % 2 == 1 and after >= 1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--all", action="store_true",
                    help="also run the rules that are scoped to slide copy")
    args = ap.parse_args()

    rules = dict(PROSE_RULES)
    if args.all:
        rules.update(SLIDE_ONLY)

    targets = sorted(SKILL.glob("*.md")) + sorted(SKILL.glob("reference/*.md"))
    hits = 0
    for path in targets:
        for number, text in prose_lines(path):
            for rule, pattern in rules.items():
                for m in re.finditer(pattern, text, re.I):
                    if excused(text, m.start(), m.end()):
                        continue
                    hits += 1
                    print("%s:%d  %-20s %r"
                          % (path.relative_to(REPO), number, rule,
                             text[max(0, m.start() - 30):m.end() + 30].strip()))

    print()
    print("rules run: %s" % ", ".join(sorted(rules)))
    if not args.all:
        print("left out, because they govern slide copy and this is a manual: %s"
              % ", ".join(sorted(SLIDE_ONLY)))
    print("prose hits in the skill's own text: %d" % hits)
    print("PASS" if not hits else "FAIL")
    return 0 if not hits else 1


if __name__ == "__main__":
    sys.exit(main())
