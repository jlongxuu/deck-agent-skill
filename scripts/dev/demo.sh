#!/bin/bash
#
# Two minute demo: build one page from the spec that is already on disk.
#
#   ./scripts/dev/demo.sh
#
# Deliberately does not run write_spec.py. The point being shown is that the
# figures on a page are references, so changing a value in the claim registry
# updates every place it appears without anyone editing a sentence. Generating
# new copy at the same time would hide that.
#
# Run ./scripts/dev/demo_change.sh 0.35 to see the same page with a different value.

set -euo pipefail
cd "$(dirname "$0")/../.."   # the repository root: every path below is relative to it

PPTTC="build/out.ppttc"
SLOTS="build/out.slots.json"
FILLED="build/filled.pptx"
FINAL="build/final.pptx"
SPEC="build/spec.yaml"
WAIT_SECONDS=300

step() {
    echo
    echo "==============================================================================="
    echo "  STEP $1  $2"
    echo "==============================================================================="
    echo
}

die() { echo; echo "STOPPED: $*" >&2; exit 1; }

[ -f "$SPEC" ] || die "$SPEC not found. Generate one with engine/write_spec.py first."
[ -f brand/dwdg/master_all_layouts.pptx ] \
    || die "brand/dwdg/master_all_layouts.pptx not found. See docs/INSTALL.md section 2."
[ -f brand/dwdg/layouts/stacked_column_with_insights.pptx ] \
    || die "layout files missing. Run: python3 engine/split_layouts.py"


# -----------------------------------------------------------------------------
step 1 "What the registry says, and where the page uses it"
# -----------------------------------------------------------------------------

echo "Every figure on a DWDG page is a reference to a claim id, never a typed"
echo "number. Here is the claim this demo will change, and the two places the"
echo "page reads it."
echo

python3 - "$SPEC" <<'PY'
import sys
sys.path.insert(0, ".")
import re
from pathlib import Path

from engine.research import load_registry
from engine.resolve import render_claim

spec_path = sys.argv[1]
registry = load_registry("claims")
claim = registry.require("c215")

print("  claim      c215")
print("  text       %s" % claim.text)
print("  value      %s (stored as a fraction)" % claim.value)
print("  renders as %s" % render_claim(claim))
print("  source     %s" % registry.sources[claim.source].label)
print()
print("  Referenced at:")
for number, line in enumerate(Path(spec_path).read_text(encoding="utf-8").splitlines(), 1):
    if "{{c215}}" in line:
        shown = line.strip()
        if len(shown) > 56:
            shown = shown[:53] + "..."
        print("    %s:%-3d %s" % (spec_path, number, shown))
PY


# -----------------------------------------------------------------------------
step 2 "Build the page"
# -----------------------------------------------------------------------------

echo "build_page.py runs the gates, resolves every reference, assembles the"
echo "sources line and the notes line, and writes the think-cell payload."
echo

python3 engine/build_page.py "$SPEC" \
    --claims claims/bcm \
    --mapping brand/dwdg/mapping.yaml \
    -o "$PPTTC"

echo
echo "-------------------------------------------------------------------------------"
echo "  The finished words, with every reference resolved:"
echo "-------------------------------------------------------------------------------"
echo

# Read what build_page just wrote rather than resolving again. This is the
# exact payload postprocess will place into the shapes.
python3 - "$SLOTS" <<'PY'
import json
import sys
import textwrap
from pathlib import Path

shapes = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))["shapes"]

def flatten(block):
    """Runs into one string. A raised footnote marker prints as (1), the way
    README writes it, because this file stays pure ASCII."""
    if block.get("runs") is None:
        return block.get("text", "") or ""
    out = ""
    for run in block["runs"]:
        text = run.get("text", "")
        out += "(%s)" % text.strip() if run.get("superscript") else text
    return out


def emit(name, indent, width):
    for block in shapes.get(name, []):
        if block.get("style") == "gap":
            print()
            continue
        text = flatten(block)
        if not text.strip():
            continue
        lead = "* " if block.get("style") == "head" else "  "
        for index, line in enumerate(textwrap.wrap(text, width)):
            print(indent + (lead if index == 0 else "  ") + line)


print("  TITLE")
emit("slot_title", "    ", 70)
print()
print("  %s   |   %s" % (flatten(shapes["slot_left_header"][0]),
                         flatten(shapes["slot_right_header"][0])))
print()
emit("slot_right_body", "    ", 66)
print()
print("  " + "-" * 74)
emit("slot_footnote", "  ", 72)
PY


# -----------------------------------------------------------------------------
step 3 "Fill the chart in PowerPoint"
# -----------------------------------------------------------------------------

echo "think-cell has no command line on macOS, so the chart is filled by opening"
echo "the .ppttc. Opening it is the same as double-clicking it, and the save"
echo "afterwards is an AppleScript call, so this runs without you (finding F14)."
echo
echo "Nothing to close first: the .ppttc points at a copy of the template, so"
echo "the brand pack is not a file think-cell can write into."
echo

if [ "${DEMO_MANUAL_FILL:-0}" = "1" ]; then
    STAMP=0
    [ -f "$FILLED" ] && STAMP=$(stat -f %m "$FILLED")
    echo "  Manual mode. Save the deck PowerPoint opens as:  $FILLED"
    echo
    # Fail loudly on EOF rather than either dying silently under set -e or,
    # worse, opening PowerPoint when nobody is at the keyboard.
    printf "  Press Enter to open it... "
    read -r _ || die "no input received. Run this from a terminal, not from a pipe."
    echo
    open "$PPTTC"
    MANUAL_WAIT=1
else
    python3 engine/fill_chart.py "$PPTTC" -o "$FILLED" | sed 's/^/  /' \
        || die "could not fill the chart. Rerun with DEMO_MANUAL_FILL=1 to do it by hand."
    MANUAL_WAIT=0
fi


# -----------------------------------------------------------------------------
step 4 "Fill the text"
# -----------------------------------------------------------------------------

if [ "$MANUAL_WAIT" = "1" ]; then
echo "Waiting for $FILLED to be saved (up to $((WAIT_SECONDS / 60)) minutes)."
printf "  "

WAITED=0
while :; do
    NOW=0
    [ -f "$FILLED" ] && NOW=$(stat -f %m "$FILLED")
    if [ "$NOW" -gt "$STAMP" ]; then
        echo
        echo "  Found it."
        break
    fi
    [ "$WAITED" -ge "$WAIT_SECONDS" ] && { echo; die "timed out waiting for $FILLED"; }
    sleep 2
    WAITED=$((WAITED + 2))
    printf "."
done

# PowerPoint writes the file before it has finished flushing it.
sleep 2
fi

echo
echo "postprocess.py rewrites the five named text shapes, stamps en-GB on every"
echo "run so PowerPoint stops underlining English copy, and leaves every"
echo "think-cell object untouched."
echo

python3 engine/postprocess.py "$FILLED" --slots "$SLOTS" -o "$FINAL"


# -----------------------------------------------------------------------------
step 5 "Check it, and open it"
# -----------------------------------------------------------------------------

echo "The QA gate compares the finished deck against the one think-cell made."
echo "Part count, embeddings, tag parts, think-cell shapes, OLE objects and"
echo "chart series must all be identical: the text pass must not have touched"
echo "anything think-cell owns."
echo

python3 qa/qa_pptx.py "$FINAL" \
    --reference "$FILLED" \
    --expect-shapes "slot_title,slot_left_header,slot_right_header,slot_right_body,slot_footnote"

echo
echo "  Opening $FINAL"
open "$FINAL"

echo
echo "==============================================================================="
echo "  Done. $FINAL is the finished page."
echo "==============================================================================="
echo
