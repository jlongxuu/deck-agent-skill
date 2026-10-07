#!/bin/bash
#
# The same demo, with one number changed in the claim registry.
#
#   ./scripts/dev/demo_change.sh 0.35        Germany's share becomes 35 percent
#   ./scripts/dev/demo_change.sh 35          the same thing, written as a percentage
#
# Shows what the claim layer buys: c215 is changed in one place, every
# reference on the page follows, and not one word of the copy is edited.
#
# The registry file is restored when this exits, including on Ctrl-C, so the
# demo can be run as many times as you like without leaving a mark.

set -euo pipefail
cd "$(dirname "$0")/../.."   # the repository root: every path below is relative to it

REGISTRY="claims/bcm/02_stream1.yaml"
SPEC="build/spec.yaml"

die() { echo; echo "STOPPED: $*" >&2; exit 1; }

[ $# -eq 1 ] || die "usage: ./scripts/dev/demo_change.sh <new value>   for example 0.35, or 35"
[ -f "$REGISTRY" ] || die "$REGISTRY not found"
[ -f "$SPEC" ] || die "$SPEC not found. Generate one with engine/write_spec.py first."

NEW_RAW="$1"

# Take the backup only once the arguments are known good, so a usage error
# leaves no temp file behind. Restore is armed in the same breath.
BACKUP="$(mktemp -t dwdg_demo_registry)"
cp "$REGISTRY" "$BACKUP"
restore() {
    cp "$BACKUP" "$REGISTRY"
    rm -f "$BACKUP"
    echo
    echo "==============================================================================="
    echo "  Registry restored. c215 is back to its real value."

    # build/out.slots.json still holds the demo value at this point, and
    # postprocess would happily place it into a deck. Rebuild from the restored
    # registry so nothing downstream carries a number the registry disowns.
    if python3 engine/build_page.py "$SPEC" \
            --claims claims/bcm \
            --mapping brand/dwdg/mapping.yaml \
            -o build/out.ppttc > /dev/null 2>&1; then
        echo "  build/out.ppttc and build/out.slots.json rebuilt from it."
    else
        echo "  COULD NOT rebuild build/out.ppttc. It still holds the demo value."
        echo "  Run: python3 engine/build_page.py $SPEC --claims claims/bcm -o build/out.ppttc"
    fi
    echo "==============================================================================="
    echo
}
trap restore EXIT INT TERM

echo
echo "==============================================================================="
echo "  BEFORE  the page as it stands"
echo "==============================================================================="
echo

python3 - "$SPEC" <<'PY'
import sys
import textwrap
sys.path.insert(0, ".")
from pathlib import Path

import yaml

from engine.research import load_registry
from engine.resolve import render_claim, resolve_text

registry = load_registry("claims")
spec = yaml.safe_load(Path(sys.argv[1]).read_text(encoding="utf-8"))
print("  c215 renders as   %s" % render_claim(registry.require("c215")))
print()
print("  TITLE")
for line in textwrap.wrap(resolve_text(spec["title"], registry).text, 70):
    print("    " + line)
PY

echo
echo "==============================================================================="
echo "  CHANGING the registry"
echo "==============================================================================="
echo
echo "Editing one line of $REGISTRY. No spec, no prompt, no sentence is touched."
echo

python3 - "$REGISTRY" "$NEW_RAW" <<'PY'
import re
import sys
from pathlib import Path

path, raw = Path(sys.argv[1]), sys.argv[2]

try:
    value = float(raw)
except ValueError:
    sys.exit("STOPPED: %r is not a number. Try 0.35, or 35" % raw)

# A share is stored as a fraction. Anyone typing 35 means 35 percent, so take
# that reading rather than writing 3500 percent into the registry, and say so.
if value > 1:
    print("  Read %s as %s percent, stored as the fraction %s" % (raw, value, value / 100))
    value = value / 100
if not 0 < value <= 1:
    sys.exit("STOPPED: a share must be greater than 0 and at most 1 (or 100 percent)")

text = path.read_text(encoding="utf-8")
pattern = re.compile(r"(\{id: c215,.*?value: )([0-9.]+)(,)")
match = pattern.search(text)
if match is None:
    sys.exit("STOPPED: could not find the c215 value in %s" % path)

trimmed = ("%.4f" % value).rstrip("0").rstrip(".")
print("  c215 value  %s  ->  %s" % (match.group(2), trimmed))
path.write_text(pattern.sub(r"\g<1>%s\g<3>" % trimmed, text, count=1), encoding="utf-8")
PY

echo
echo "  The line now reads:"
grep -n "id: c215" "$REGISTRY" | sed 's/^/    /'

echo
echo "==============================================================================="
echo "  AFTER  same spec, same words, new number"
echo "==============================================================================="
echo

python3 - "$SPEC" <<'PY'
import sys
import textwrap
sys.path.insert(0, ".")
from pathlib import Path

import yaml

from engine.research import load_registry
from engine.resolve import render_claim, resolve_text

registry = load_registry("claims")
spec = yaml.safe_load(Path(sys.argv[1]).read_text(encoding="utf-8"))
print("  c215 renders as   %s" % render_claim(registry.require("c215")))
print()
print("  TITLE")
for line in textwrap.wrap(resolve_text(spec["title"], registry).text, 70):
    print("    " + line)
print()
print("  Compare that with the title above. The figure moved. The sentence did")
print("  not. Nobody edited it, and nobody could have missed a second copy of")
print("  the number somewhere else on the page, because there is only one.")
PY

echo
echo "Now building the whole page with the changed value."
echo

./scripts/dev/demo.sh
