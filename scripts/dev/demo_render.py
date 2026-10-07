#!/usr/bin/env python3
"""Print the text payload build_page wrote, for the demo scripts.

    python3 scripts/dev/demo_render.py build/out.slots.json
    python3 scripts/dev/demo_render.py build/out.slots.json --plain
    python3 scripts/dev/demo_render.py build/out.slots.json --compare before.txt

Reads what build_page produced rather than resolving the spec again, so what
appears on screen is the payload postprocess will place into the shapes, not a
second rendering that could differ from it.

Not part of the pipeline. It exists so the demo scripts do not each carry their
own copy of this formatting.

    (default)   laid out for a projector
    --plain     one block per line, for diffing between runs
    --compare   this run against a --plain file, changed lines marked
"""

import argparse
import json
import sys
import textwrap
from pathlib import Path

SHAPES = [
    ("slot_title", "TITLE"),
    ("slot_left_header", None),
    ("slot_right_header", None),
    ("slot_right_body", None),
    ("slot_footnote", None),
]


def flatten(block):
    """Runs into one string.

    A raised footnote marker prints as (1), the way README writes it, so this
    file and everything it prints stay pure ASCII.
    """
    if block.get("runs") is None:
        return block.get("text", "") or ""
    out = ""
    for run in block["runs"]:
        text = run.get("text", "")
        out += "(%s)" % text.strip() if run.get("superscript") else text
    return out


def lines_of(shapes):
    """(shape, style, text) per non-empty block, in reading order."""
    out = []
    for name, _ in SHAPES:
        for block in shapes.get(name, []):
            style = block.get("style", "body")
            if style == "gap":
                out.append((name, "gap", ""))
                continue
            text = " ".join(flatten(block).split())
            if text:
                out.append((name, style, text))
    return out


def render(shapes):
    print("    TITLE")
    for name, style, text in lines_of(shapes):
        if name != "slot_title":
            continue
        for line in textwrap.wrap(text, 68):
            print("      " + line)

    left = [t for n, _, t in lines_of(shapes) if n == "slot_left_header"]
    right = [t for n, _, t in lines_of(shapes) if n == "slot_right_header"]
    if left and right:
        print()
        print("    %s   |   %s" % (left[0], right[0]))
    print()

    for name, style, text in lines_of(shapes):
        if name != "slot_right_body":
            continue
        if style == "gap":
            print()
        elif style == "head":
            print("    * " + text)
        else:
            for line in textwrap.wrap(text, 64):
                print("      " + line)

    print()
    print("    " + "-" * 70)
    for name, _, text in lines_of(shapes):
        if name != "slot_footnote":
            continue
        for index, line in enumerate(textwrap.wrap(text, 70)):
            print(("    " if index == 0 else "      ") + line)


def plain(shapes):
    return ["%s|%s|%s" % (n, s, t) for n, s, t in lines_of(shapes) if s != "gap"]


def compare(shapes, before_path):
    before = [
        line for line in Path(before_path).read_text(encoding="utf-8").splitlines() if line
    ]
    after = plain(shapes)

    if len(before) != len(after):
        print("    The two runs produced a different number of blocks (%d then %d),"
              % (len(before), len(after)))
        print("    so this is more than a value change. Showing the new text only.")
        print()
        render(shapes)
        return

    changed = 0
    for old, new in zip(before, after):
        _, _, old_text = old.split("|", 2)
        name, style, new_text = new.split("|", 2)
        lead = "* " if style == "head" else "  "
        if old_text == new_text:
            for index, line in enumerate(textwrap.wrap(new_text, 66)):
                print("       " + (lead if index == 0 else "  ") + line)
            continue
        changed += 1
        for index, line in enumerate(textwrap.wrap(old_text, 66)):
            print("    -  " + (lead if index == 0 else "  ") + line)
        for index, line in enumerate(textwrap.wrap(new_text, 66)):
            print("    >  " + (lead if index == 0 else "  ") + line)
        print()

    print()
    print("    %d of %d blocks changed. Every one of them changed because the"
          % (changed, len(after)))
    print("    registry changed, not because anyone edited the words.")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("slots", help="build/out.slots.json")
    parser.add_argument("--plain", action="store_true", help="one block per line")
    parser.add_argument("--compare", metavar="FILE", help="a --plain file from an earlier run")
    args = parser.parse_args()

    payload = json.loads(Path(args.slots).read_text(encoding="utf-8"))
    shapes = payload.get("shapes", payload)

    if args.plain:
        for line in plain(shapes):
            print(line)
    elif args.compare:
        compare(shapes, args.compare)
    else:
        render(shapes)
    return 0


if __name__ == "__main__":
    sys.exit(main())
