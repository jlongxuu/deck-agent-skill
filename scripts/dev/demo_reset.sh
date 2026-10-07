#!/bin/bash
#
# Put the working tree back to a clean starting state, before a demo.
#
#   ./scripts/dev/demo_reset.sh
#
# Two things happen. The three values scripts/dev/demo_full.sh act 5 moves go back to what
# the research says, in case a demo was interrupted between changing them and
# putting them back. Everything generated under build/ is deleted, so nothing
# on screen is left over from a previous run.
#
# Nothing outside build/ is touched, and nothing that is not generated is
# deleted: the research file, the claim registry, the brand pack and the
# prompts are all inputs and all stay.
#
# Note that this removes build/spec.yaml. scripts/dev/demo_full.sh writes a new one in act
# 3. scripts/dev/demo.sh and scripts/dev/demo_change.sh both need one to already exist, so run
# scripts/dev/demo_full.sh, or engine/write_spec.py, before either of those.

set -euo pipefail
cd "$(dirname "$0")/../.."   # the repository root: every path below is relative to it

REGISTRY="claims/bcm/02_stream1.yaml"

die() { echo; echo "STOPPED: $*" >&2; exit 1; }

[ -f "$REGISTRY" ] || die "$REGISTRY not found. Are you in the right directory?"

echo
echo "==============================================================================="
echo "  Resetting to a clean demo state"
echo "==============================================================================="
echo

# -----------------------------------------------------------------------------
echo "  1. The claim registry"
echo

# scripts/dev/demo_full.sh act 5 moves three values together: the Germany share and the two
# rows of c213 that carry the difference. Checking only c215 would call a
# registry clean while the chart behind it still held the demo split.
if python3 scripts/dev/demo_values.py --verify true --quiet 2>/dev/null; then
    echo "     Already at the real values. Nothing to put back."
    python3 scripts/dev/demo_values.py --show | sed 's/^/  /'
else
    echo "     A demo was interrupted before it could put these back:"
    python3 scripts/dev/demo_values.py --show | sed 's/^/  /'
    echo
    python3 scripts/dev/demo_values.py --set true --quiet
    echo "     Put back to:"
    python3 scripts/dev/demo_values.py --show | sed 's/^/  /'
fi

echo
if ! python3 scripts/dev/demo_values.py --verify true; then
    die "could not restore the registry values. Check $REGISTRY by hand."
fi

# -----------------------------------------------------------------------------
echo
echo "  2. Generated output"
echo

# Reports generated from client material are kept. They take minutes of
# analysis to rebuild, they are not demo state, and deleting one because it
# happens to live under build/ would be a surprise rather than a reset.
KEEP="layout_report.html"

if [ -d build ]; then
    FOUND=0
    for path in build/* build/.[!.]*; do
        [ -e "$path" ] || continue
        case " $KEEP " in
            *" $(basename "$path") "*)
                printf "     keeping   %-28s not demo output\n" "$(basename "$path")"
                continue ;;
        esac
        FOUND=1
        printf "     removing  %-28s %s\n" "$(basename "$path")" \
            "$(du -h "$path" 2>/dev/null | cut -f1)"
        rm -rf "$path"
    done
    [ "$FOUND" -eq 0 ] && echo "     build/ is already empty."
else
    echo "     build/ does not exist yet."
fi
mkdir -p build

# -----------------------------------------------------------------------------
echo
echo "  3. What the demo needs"
echo

STATUS=0
check() {
    if [ -f "$2" ]; then
        printf "     %-22s %s\n" "$1" "found"
    else
        printf "     %-22s %s\n" "$1" "MISSING  $3"
        STATUS=1
    fi
}

check "research/research_master.md" "research/research_master.md" "act 1 and act 2 need it"
check "brand pack master" "brand/dwdg/master_all_layouts.pptx" "see docs/INSTALL.md section 2"
check "split layout file" "brand/dwdg/layouts/stacked_column_with_insights.pptx" \
      "run: python3 engine/split_layouts.py"
check "brand pack mapping"  "brand/dwdg/mapping.yaml" ""

if python3 -c "
import sys; sys.path.insert(0,'.')
from engine.llm import load_api_key
load_api_key()
" > /dev/null 2>&1; then
    printf "     %-22s %s\n" "API key" "found"
else
    printf "     %-22s %s\n" "API key" "MISSING  act 3 needs it: copy .env.example to .env"
    STATUS=1
fi

echo
echo "==============================================================================="
if [ "$STATUS" -eq 0 ]; then
    echo "  Ready. Run ./scripts/dev/demo_full.sh"
    echo
    echo "  Before you start: scripts/dev/demo_full.sh needs you in PowerPoint twice."
    echo
    echo "    Act 4   it opens build/out.ppttc. Save the deck PowerPoint makes"
    echo "            as build/filled.pptx, and the script carries on."
    echo "    Act 5   the same again, after one number in the registry changes."
    echo
    echo "  Acts 4 and 5 drive PowerPoint themselves, so filled.pptx is rebuilt"
    echo "  without anyone at the keyboard. Set DEMO_MANUAL_FILL=1 to go back to"
    echo "  saving by hand, which is the fallback if this machine has not"
    echo "  granted the terminal permission to control PowerPoint."
    echo
    echo "  No need to close master.pptx. The .ppttc points at a copy of the"
    echo "  template, so the brand pack is not a file anything writes into."
else
    echo "  Not ready. Fix the lines marked MISSING above, then run this again."
fi
echo "==============================================================================="
echo

exit "$STATUS"
