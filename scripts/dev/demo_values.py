#!/usr/bin/env python3
"""The three registry values scripts/dev/demo_full.sh act 5 changes, and puts back.

    python3 scripts/dev/demo_values.py --show
    python3 scripts/dev/demo_values.py --set demo
    python3 scripts/dev/demo_values.py --set true
    python3 scripts/dev/demo_values.py --verify true
    python3 scripts/dev/demo_values.py --chart-diff

Act 5 changes a number and shows every reference following it. Changing only
c215, the Germany share, made the headline read 28 percent while the chart
beside it still read 30, because the chart is c213 and nothing had told c213.
A page contradicting itself is the exact failure this system exists to prevent,
so the demo has to move the series too.

Three values move together and the column total does not:

    c215                     0.30 -> 0.28
    c213 Germany  2025       1.92 -> 1.81
    c213 Other EU 2025       1.04 -> 1.15

1.81 / 6.48 is 27.93 percent, which think-cell prints as 28. The nine countries
still sum to exactly 6.48, so c201 is untouched and the fourth insight and the
footnote stay as they are. Other EU absorbs the difference and goes from 16 to
18 percent, which is what a revised country split looks like.

Note that c215 and c213 are the same fact twice: c215 should always equal the
Germany row over the column total. The registry holds them as two independent
claims and nothing checks the relationship, which is why this had to be found
by eye. Recorded as N7 in docs/ROADMAP_v2_revision_01.md.

Not part of the pipeline. It exists so act 5, its exit trap and scripts/dev/demo_reset.sh
all read one definition of these values instead of three copies that can drift.
"""

import argparse
import re
import sys
from pathlib import Path

REGISTRY = Path("claims/02_stream1.yaml")
COLUMN = 2025
TOTAL = 6.48

TRUE = {"c215": 0.30, "Germany": 1.92, "Other EU": 1.04}
DEMO = {"c215": 0.28, "Germany": 1.81, "Other EU": 1.15}

SETS = {"true": TRUE, "demo": DEMO}


class RegistryEditError(Exception):
    pass


def _c213_block(text):
    """Start and end offsets of the c213 claim in the registry text.

    Scoped rather than global on purpose. Four claims in this file carry a
    `Germany:` row, so a substitution across the whole file would silently
    rewrite the vehicle production series as well.
    """
    start = text.find("- id: c213")
    if start < 0:
        raise RegistryEditError("could not find claim c213 in %s" % REGISTRY)
    match = re.search(r"\n      - ", text[start:])
    return start, start + match.start() if match else len(text)


def _row_pattern(country):
    # Last value in the row is the 2025 column.
    return re.compile(r"(%s:\s*\[[^\]]*,\s*)([0-9.]+)(\])" % re.escape(country))


C215 = re.compile(r"(\{id: c215,.*?value: )([0-9.]+)(,)")


def read_current():
    """The three values as the registry holds them right now."""
    text = REGISTRY.read_text(encoding="utf-8")
    out = {}

    match = C215.search(text)
    if match is None:
        raise RegistryEditError("could not find the c215 value in %s" % REGISTRY)
    out["c215"] = float(match.group(2))

    start, end = _c213_block(text)
    block = text[start:end]
    for country in ("Germany", "Other EU"):
        match = _row_pattern(country).search(block)
        if match is None:
            raise RegistryEditError("could not find the %s row of c213" % country)
        out[country] = float(match.group(2))
    return out


def column_total():
    """The 2025 column of c213, summed from the loaded registry."""
    sys.path.insert(0, ".")
    from engine.research import load_registry

    claim = load_registry("claims").require("c213")
    index = claim.columns.index(COLUMN)
    return round(sum(row[index] for row in claim.rows.values()), 10)


def apply(target):
    values = SETS[target]
    text = REGISTRY.read_text(encoding="utf-8")

    text = C215.sub(r"\g<1>%s\g<3>" % ("%.2f" % values["c215"]), text, count=1)

    start, end = _c213_block(text)
    block = text[start:end]
    for country in ("Germany", "Other EU"):
        block = _row_pattern(country).sub(
            r"\g<1>%s\g<3>" % ("%.2f" % values[country]), block, count=1
        )
    REGISTRY.write_text(text[:start] + block + text[end:], encoding="utf-8")


def show(prefix="  "):
    current = read_current()
    total = column_total()
    print("%sc215                 %.2f" % (prefix, current["c215"]))
    print("%sc213 Germany  2025   %.2f" % (prefix, current["Germany"]))
    print("%sc213 Other EU 2025   %.2f" % (prefix, current["Other EU"]))
    print("%snine country total   %.2f" % (prefix, total))


def verify(target, prefix="  "):
    """Return a list of problems. Empty means the registry is where it should be."""
    expected = SETS[target]
    current = read_current()
    problems = []
    for key, want in expected.items():
        got = current[key]
        if abs(got - want) > 1e-9:
            problems.append("%s is %.2f, expected %.2f" % (key, got, want))

    total = column_total()
    if abs(total - TOTAL) > 1e-9:
        problems.append(
            "the nine countries sum to %.4f, expected %.2f. The chart and c201 "
            "no longer agree" % (total, TOTAL)
        )
    return problems


def chart_diff(prefix="    "):
    """What the chart does, which a text diff cannot show."""
    total = column_total()
    print("%schart c213, 2025 column" % prefix)
    for country in ("Germany", "Other EU"):
        before, after = TRUE[country], DEMO[country]
        print(
            "%s  %-9s %5.2f  ->  %5.2f   (%d percent -> %d percent)"
            % (prefix, country, before, after,
               round(before / TOTAL * 100), round(after / TOTAL * 100))
        )
    print(
        "%s  %-9s %5.2f  ->  %5.2f   unchanged, so c201 still holds"
        % (prefix, "total", TOTAL, total)
    )


def main():
    parser = argparse.ArgumentParser()
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--show", action="store_true")
    group.add_argument("--set", choices=sorted(SETS))
    group.add_argument("--verify", choices=sorted(SETS))
    group.add_argument("--chart-diff", action="store_true")
    parser.add_argument("--quiet", action="store_true")
    args = parser.parse_args()

    if not REGISTRY.exists():
        print("STOPPED: %s not found" % REGISTRY, file=sys.stderr)
        return 1

    try:
        if args.show:
            show()
        elif args.set:
            apply(args.set)
            if not args.quiet:
                show()
        elif args.verify:
            problems = verify(args.verify)
            if problems:
                print("STOPPED: the registry is not at its %s values:" % args.verify,
                      file=sys.stderr)
                for problem in problems:
                    print("  %s" % problem, file=sys.stderr)
                return 1
            if not args.quiet:
                want = SETS[args.verify]
                print("  Checked: c215 %.2f, c213 Germany %.2f, Other EU %.2f, total %.2f."
                      % (want["c215"], want["Germany"], want["Other EU"], TOTAL))
        else:
            chart_diff()
    except RegistryEditError as exc:
        print("STOPPED: %s" % exc, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
