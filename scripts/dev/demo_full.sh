#!/bin/bash
#
# The whole pipeline in five acts, for one page: BCM slide 7.
#
#   ./scripts/dev/demo_reset.sh      once, before you start
#   ./scripts/dev/demo_full.sh
#
# Each act stops and waits for Enter, so you can talk over it. Nothing needs
# you in PowerPoint: acts 4 and 5 drive it themselves, per finding F14.
#
# Set DEMO_MANUAL_FILL=1 to go back to saving by hand, which is the fallback
# when automation permission has not been granted on the machine.
#
# Runs about two to three minutes of screen time.

set -euo pipefail
cd "$(dirname "$0")/../.."   # the repository root: every path below is relative to it

RESEARCH="research/research_master.md"
REGISTRY="claims/bcm/02_stream1.yaml"
SPEC="build/spec.yaml"
PPTTC="build/out.ppttc"
SLOTS="build/out.slots.json"
FILLED="build/filled.pptx"
FINAL="build/final.pptx"
FINAL_V2="build/final_v2.pptx"
REVIEW="build/review.html"
BEFORE="build/.demo_before.txt"
WAIT_SECONDS=300

die() { echo; echo "STOPPED: $*" >&2; exit 1; }

act() {
    echo
    echo "==============================================================================="
    echo "  ACT $1 of 5   $2"
    echo "==============================================================================="
    echo "  What this proves: $3"
    echo
}

pause() {
    echo
    printf "  ---- Press Enter to continue ---- "
    read -r _ || die "no input received. Run this from a terminal, not from a pipe."
    echo
}

# Run the PowerPoint step. F14: the open and the save both script, so nobody
# has to be at the keyboard. The manual path stays reachable through
# DEMO_MANUAL_FILL=1, for a machine where automation permission has not been
# granted, or for showing an audience what the step used to cost.
fill_chart() {
    if [ "${DEMO_MANUAL_FILL:-0}" = "1" ]; then
        manual_fill
        return
    fi
    echo "  Opening $PPTTC and saving the result. No hands needed."
    echo
    if python3 engine/fill_chart.py "$PPTTC" -o "$FILLED" | sed 's/^/    /'; then
        return
    fi
    echo
    echo "  Automation did not complete. Falling back to the manual step."
    echo "  Rerun with DEMO_MANUAL_FILL=1 to skip straight to it next time."
    echo
    manual_fill
}

# What every run used to do, kept as the fallback.
manual_fill() {
    local stamp=0 waited=0 now
    [ -f "$FILLED" ] && stamp=$(stat -f %m "$FILLED")
    echo "    1. Press Enter. PowerPoint opens a deck with the chart filled and"
    echo "       the text still showing the template's placeholder copy."
    echo "    2. Save that deck as:  $FILLED"
    echo
    printf "  Press Enter to open it... "
    read -r _ || die "no input received. Run this from a terminal, not from a pipe."
    echo
    open "$PPTTC"
    echo "  Waiting for $FILLED to be saved (up to $((WAIT_SECONDS / 60)) minutes)."
    printf "  "
    while :; do
        now=0
        [ -f "$FILLED" ] && now=$(stat -f %m "$FILLED")
        if [ "$now" -gt "$stamp" ]; then
            echo
            echo "  Found it."
            break
        fi
        [ "$waited" -ge "$WAIT_SECONDS" ] && { echo; die "timed out waiting for $FILLED"; }
        sleep 2
        waited=$((waited + 2))
        printf "."
    done
    sleep 2   # PowerPoint returns before it has finished flushing the file
}

[ -f "$RESEARCH" ] || die "$RESEARCH not found. Copy your research file in first."
[ -f brand/dwdg/master_all_layouts.pptx ] \
    || die "brand/dwdg/master_all_layouts.pptx not found. See docs/INSTALL.md section 2."
[ -f brand/dwdg/layouts/stacked_column_with_insights.pptx ] \
    || die "layout files missing. Run: python3 engine/split_layouts.py"
mkdir -p build

# Act 5 edits three registry values. Put them all back whatever happens, check
# the arithmetic still holds, and leave the build directory consistent with the
# registry rather than with the demo.
RESTORE_NEEDED=0
restore() {
    [ "$RESTORE_NEEDED" -eq 1 ] || return 0
    echo
    echo "==============================================================================="
    python3 scripts/dev/demo_values.py --set true --quiet

    # Putting the values back is not enough on its own. Verify, because a
    # half-restored registry is worse than an obviously broken one: the next
    # demo would run on a Germany row that no longer sums to the pool total.
    if python3 scripts/dev/demo_values.py --verify true; then
        echo "  All three values put back. The registry is exactly as it was."
    else
        echo
        echo "  THE REGISTRY IS NOT BACK WHERE IT STARTED. Fix it before the next run:"
        echo "    c215 0.30,  c213 Germany 2025 1.92,  c213 Other EU 2025 1.04"
        echo "==============================================================================="
        return 1
    fi

    if [ -f "$SPEC" ] && python3 engine/build_page.py "$SPEC" --claims claims/bcm \
            --mapping brand/dwdg/mapping.yaml -o "$PPTTC" > /dev/null 2>&1; then
        echo "  $PPTTC and $SLOTS rebuilt, so nothing downstream carries the demo values."
    fi
    echo "  $FINAL_V2 keeps the 28 percent version, for comparison with $FINAL."
    echo "==============================================================================="
    echo
}


trap restore EXIT INT TERM


# =============================================================================
act 1 "The research file" \
      "the input is a document, not a database"
# =============================================================================

python3 - "$RESEARCH" <<'PY'
import re
import sys
from pathlib import Path

lines = Path(sys.argv[1]).read_text(encoding="utf-8").splitlines()
headings = [line for line in lines if re.match(r"^#{1,6}\s", line)]
tables = sum(1 for line in lines if re.match(r"^\s*\|[\s:|-]+\|\s*$", line))

print("  %s" % sys.argv[1])
print("    %4d lines" % len(lines))
print("    %4d sections" % len(headings))
print("    %4d tables" % tables)
print()
print("  Slide 7 draws on one of those sections. Here it is, in full:")
print("  " + "-" * 74)

start = next(i for i, line in enumerate(lines) if line.startswith("### 4.3"))
end = next(
    (i for i in range(start + 1, len(lines)) if re.match(r"^#{1,3}\s", lines[i])),
    len(lines),
)
# Table rows must not be wrapped or they stop lining up. Prose must be, or a
# single long paragraph runs off the side of a projector.
import textwrap

for line in lines[start:end]:
    if not line.strip():
        print()
    elif line.lstrip().startswith("|"):
        print("  " + line)
    else:
        for wrapped in textwrap.wrap(line, 74):
            print("  " + wrapped)
PY

pause


# =============================================================================
act 2 "The claim registry" \
      "extracted once, with the rules for using it attached"
# =============================================================================

echo "  review.py puts the research text beside what was extracted from it, and"
echo "  marks every number in the source: green where a claim captured it,"
echo "  orange where none did. The orange marks are what a claim list cannot"
echo "  tell you, because reading the list shows what was taken, not what was"
echo "  left behind."
echo

python3 engine/review.py "$RESEARCH" --claims claims/bcm --out "$REVIEW" | sed 's/^/  /'
echo
echo "  Opening $REVIEW"
open "$REVIEW"

echo
echo "  One claim in full, the one slide 7's headline reads:"
echo "  --------------------------------------------------------------------------"

python3 - <<'PY'
import sys
sys.path.insert(0, ".")

from engine.research import load_registry
from engine.resolve import render_claim

registry = load_registry("claims")
claim = registry.require("c215")
source = registry.sources[claim.source]

rows = [
    ("id", claim.id),
    ("text", claim.text),
    ("value", "%s  (a share is stored as a fraction)" % claim.value),
    ("renders as", render_claim(claim)),
    ("unit", claim.unit.value),
    ("tier", "%s   evidence grade" % claim.tier.value),
    ("source", "%s   %s" % (claim.source, source.label)),
    ("date", claim.date),
    ("", ""),
    ("perimeter", claim.perimeter),
    ("", "   what the figure covers. Two claims with different"),
    ("", "   perimeters may not share a sentence"),
    ("note", claim.note),
    ("", "   printed on the page, for the client"),
    ("caveats", claim.caveats),
    ("", "   not printed, for the reviewer and the model"),
    ("", ""),
    ("section", registry.section_of[claim.id]),
    ("digest", "%s   hash of that section as it stood at extraction."
               % registry.digest_of[claim.id]),
    ("", "   Change the research file and the digest stops matching,"),
    ("", "   so review effort tracks the size of the edit"),
]

import textwrap

for key, value in rows:
    text = "" if value is None else str(value)
    if not key and not text:
        print()
        continue
    if not key:
        print("    %-12s %s" % ("", text))
        continue
    wrapped = textwrap.wrap(text, 58) or [""]
    for index, line in enumerate(wrapped):
        print("    %-12s %s" % (key if index == 0 else "", line))
PY

pause


# =============================================================================
act 3 "The model writes the copy" \
      "the model picks the words. It cannot pick the numbers"
# =============================================================================

echo "  Two roles run. The filler writes the body from four claims and the slot"
echo "  capacities. The title writer then reads that body and writes the"
echo "  headline. Neither may type a figure: every number must be a {{claim id}}"
echo "  reference, and a gate rejects any that is not."
echo

python3 engine/write_spec.py \
    --claims claims/bcm \
    --layout stacked_column_with_insights \
    --genre proposal \
    --use c213,c215,c218,c201 \
    -o "$SPEC" | sed 's/^/  /'

echo
echo "  The spec it wrote, as written, references and all:"
echo "  --------------------------------------------------------------------------"

python3 - "$SPEC" <<'PY'
import sys
import textwrap
from pathlib import Path

import yaml

spec = yaml.safe_load(Path(sys.argv[1]).read_text(encoding="utf-8"))

print("    TITLE")
for line in textwrap.wrap(" ".join(spec["title"].split()), 68):
    print("      " + line)
print()
for block in spec["slots"]["insights"]:
    style = block.get("style")
    if style == "gap":
        print()
    elif style == "head":
        tag = "   [claim %s]" % block["claim"] if block.get("claim") else ""
        print("    * %s%s" % (" ".join(block["text"].split()), tag))
    else:
        for line in textwrap.wrap(" ".join(block["text"].split()), 64):
            print("      " + line)
PY

echo
echo "  The NOTE lines above are the model reporting its own trade-offs: what it"
echo "  left out, and why. That is the part a human cannot recover from the"
echo "  finished slide."

pause


# =============================================================================
act 4 "Render" \
      "the gates run before anything is written"
# =============================================================================

python3 engine/build_page.py "$SPEC" \
    --claims claims/bcm \
    --mapping brand/dwdg/mapping.yaml \
    -o "$PPTTC" | sed 's/^/  /'

echo
echo "  Every reference resolved. This is the exact text that goes into the shapes:"
echo "  --------------------------------------------------------------------------"
python3 scripts/dev/demo_render.py "$SLOTS"
python3 scripts/dev/demo_render.py "$SLOTS" --plain > "$BEFORE"

pause

echo "  think-cell has no command line on macOS, so the chart is filled by"
echo "  opening the .ppttc. Both halves of that are scripted: the open is what"
echo "  a double-click does, and the save is an AppleScript call."
echo
echo "  Nothing to close first. The .ppttc points at a copy of the template,"
echo "  so the brand pack is not a file anything can write into."
echo

# Check the .ppttc can load before handing it to PowerPoint. This is the gate
# that a deleted template copy once slipped past.
python3 qa/qa_ppttc.py "$PPTTC" | grep -E "template loads|FAIL|result" | sed 's/^/  /'
echo

fill_chart

echo
python3 engine/postprocess.py "$FILLED" --slots "$SLOTS" -o "$FINAL" | sed 's/^/  /'
echo
python3 qa/qa_pptx.py "$FINAL" --reference "$FILLED" \
    --expect-shapes "slot_title,slot_left_header,slot_right_header,slot_right_body,slot_footnote" \
    | sed 's/^/  /'
echo
echo "  Opening $FINAL"
open "$FINAL"

pause


# =============================================================================
act 5 "Change one number" \
      "figures and chart move together, the words do not"
# =============================================================================

echo "  Suppose the research is revised and the country split moves: Germany a"
echo "  little lower, the Other EU bucket a little higher. Three values change"
echo "  in the registry, one share and two rows of one table. write_spec does"
echo "  not run again. The spec from act 3 is reused exactly as it is."
echo

RESTORE_NEEDED=1
python3 scripts/dev/demo_values.py --set demo

echo
python3 engine/build_page.py "$SPEC" \
    --claims claims/bcm \
    --mapping brand/dwdg/mapping.yaml \
    -o "$PPTTC" | grep -E "gates:|claims used" | sed 's/^/  /'

echo
echo "  The chart moves too, which the words alone cannot show:"
echo "  --------------------------------------------------------------------------"
python3 scripts/dev/demo_values.py --chart-diff
echo
echo "  Headline and chart move together. They have to: the headline reads c215"
echo "  and the chart reads c213. If only one of them had been changed, the page"
echo "  would contradict itself in front of the client."
echo
echo "  Before and after, in the words. Lines that changed are marked:"
echo "  --------------------------------------------------------------------------"
python3 scripts/dev/demo_render.py "$SLOTS" --compare "$BEFORE"

pause

echo "  Same step as before, to put the new number on the page."
echo

fill_chart

echo
python3 engine/postprocess.py "$FILLED" --slots "$SLOTS" -o "$FINAL_V2" | sed 's/^/  /'
echo
echo "  Opening $FINAL_V2"
open "$FINAL_V2"

echo
echo "==============================================================================="
echo "  Done."
echo
echo "    $FINAL      30 percent"
echo "    $FINAL_V2   28 percent"
echo
echo "  Same spec, same sentences, one edited line of research. Nobody proofread"
echo "  the page for a second copy of the number, because there is only one."
echo "==============================================================================="
