#!/bin/bash
# dwdg-deck installer, for a consultant who has never opened a terminal.
# Everything on screen is plain English; everything technical goes to the
# install.log beside this file. Running it twice is safe.

set -u
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd -P)"
LOG="$HERE/install.log"
HOME_DECK="$HOME/dwdg-deck"
TOTAL=12
STAMP="$(date '+%Y%m%d-%H%M%S')"
CONFIG_DIR="$HOME/Library/Application Support/Claude"
CONFIG="$CONFIG_DIR/claude_desktop_config.json"

# a continuation after the update move keeps the same log, so the whole story
# stays in one file
if [ "${DWDG_INSTALL_CONTINUED:-0}" != "1" ]; then : > "$LOG"; fi
exec 3>>"$LOG"
log()  { printf '%s %s\n' "$(date '+%H:%M:%S')" "$*" >&3; }
run()  { log "RUN $*"; "$@" >&3 2>&1; local rc=$?; log "RC $rc"; return $rc; }

say()  { printf '%s\n' "$*"; }
step() { printf 'Step %d of %d: %-48s' "$1" "$TOTAL" "$2"; }
ok()   { printf 'done\n'; }
warn() { printf 'warning\n'; say ""; say "  $1"; say ""; }

finish() {
  say ""
  say "If you are stuck, send the file install.log in the dwdg-deck folder to Jacob."
  say ""
  printf 'Press Return to close this window. '
  read -r _ || true
  exit "${1:-0}"
}

stop() {
  say ""
  say "Installation stopped."
  say ""
  say "  $1"
  say ""
  log "STOP $1"
  finish 1
}

say "Installing dwdg-deck. This takes about ten minutes."
say ""
log "installer start, HERE=$HERE"

# ---------------------------------------------------------------- Step 0
step 0 "Checking where this folder is"
if [ "$HERE" != "$HOME_DECK" ]; then
  if [ ! -d "$HOME_DECK" ]; then
    printf '\n'
    say ""
    say "This folder is not in your Home folder yet."
    say ""
    say "  Drag the dwdg-deck folder into your Home folder, then open it"
    say "  and run Install again."
    say ""
    say "Your Home folder is opening now."
    run open "$HOME"
    log "not in home, no existing install"
    finish 1
  fi
  say ""
  say "An older dwdg-deck is installed. Update it? Your decks and sources are kept."
  printf '[Y/n] '
  read -r answer || answer="Y"
  case "${answer:-Y}" in
    [Nn]*) say ""; say "Nothing was changed."; finish 0 ;;
  esac
  OLD="$HOME/dwdg-deck-old-$STAMP"
  log "updating: moving $HOME_DECK -> $OLD, then $HERE -> $HOME_DECK"
  if ! run mv "$HOME_DECK" "$OLD"; then
    stop "The older dwdg-deck could not be renamed. Nothing was deleted."
  fi
  if ! run mv "$HERE" "$HOME_DECK"; then
    run mv "$OLD" "$HOME_DECK"
    stop "The new dwdg-deck could not be moved into your Home folder. Nothing was deleted."
  fi
  # the log lived in the folder that just moved, so it has to be reopened at
  # the new path before anything else writes to it: a redirection into a
  # directory that no longer exists fails silently and takes the command with it
  cp "$LOG" "$HOME_DECK/install.log" 2>/dev/null || true
  LOG="$HOME_DECK/install.log"
  exec 3>>"$LOG"
  log "moved $HOME_DECK -> $OLD and $HERE -> $HOME_DECK; log reopened here"
  CARRIED=0
  if [ -d "$OLD/build" ]; then
    run mkdir -p "$HOME_DECK/build"
    log "carrying the old build directory across"
    ( cd "$OLD/build" && tar cf - . ) 2>>"$LOG" | ( cd "$HOME_DECK/build" && tar xf - ) 2>>"$LOG"
    CARRIED="$(find "$HOME_DECK/build" -type f 2>/dev/null | wc -l | tr -d ' ')"
    log "files now under the new build directory: $CARRIED"
  fi
  say ""
  say "  The older copy is kept at $OLD - nothing was deleted."
  if [ "$CARRIED" -gt 0 ]; then
    say "  Your decks and sources have been carried across ($CARRIED files)."
  else
    say "  The older copy had nothing to carry across."
  fi
  say ""
  say "Continuing from the new location."
  say ""
  DWDG_INSTALL_CONTINUED=1 exec "$HOME_DECK/Install dwdg-deck.command"
fi
ok

# ---------------------------------------------------------------- Step 1
step 1 "Checking Python"
PYV="$(python3 --version 2>>"$LOG")"
log "python3 --version -> ${PYV:-(nothing)}"
case "$PYV" in
  Python\ 3.*) ok ;;
  *)
    printf '\n'
    stop "A window may have asked to install developer tools. Click Install, wait until it finishes (5 to 15 minutes), then run Install again."
    ;;
esac

# ---------------------------------------------------------------- Step 2
step 2 "Checking PowerPoint"
PP=""
for app in /Applications/*.app; do
  [ -e "$app/Contents/Info.plist" ] || continue
  bid="$(/usr/libexec/PlistBuddy -c 'Print :CFBundleIdentifier' "$app/Contents/Info.plist" 2>/dev/null)"
  if [ "$bid" = "com.microsoft.Powerpoint" ]; then PP="$app"; break; fi
done
log "powerpoint bundle search -> ${PP:-(none)}"
[ -n "$PP" ] || { printf '\n'; stop "PowerPoint for Mac is not installed."; }
ok

# ---------------------------------------------------------------- Step 3
step 3 "Checking think-cell"
TC_VER=""
if [ -d /Applications/think-cell ]; then
  TC_VER="$(/usr/libexec/PlistBuddy -c 'Print :CFBundleShortVersionString' \
            /Applications/think-cell/ppttchdl.app/Contents/Info.plist 2>/dev/null)"
fi
log "think-cell -> ${TC_VER:-(none)}"
[ -d /Applications/think-cell ] || { printf '\n'; stop "think-cell is not installed in PowerPoint. Ask IT to install it."; }
ok

# ---------------------------------------------------------------- Step 4
step 4 "Checking fonts"
MISSING_FONTS=""
[ -f "/System/Library/Fonts/Supplemental/Futura.ttc" ] || MISSING_FONTS="Futura"
[ -f "/System/Library/Fonts/Supplemental/Arial.ttf" ] || MISSING_FONTS="$MISSING_FONTS Arial"
[ -f "/System/Library/Fonts/Supplemental/Arial Bold.ttf" ] || MISSING_FONTS="$MISSING_FONTS Arial-Bold"
log "missing fonts -> ${MISSING_FONTS:-(none)}"
if [ -n "$MISSING_FONTS" ]; then
  warn "These fonts are missing:$MISSING_FONTS. Pages will still build, but titles may run long. Installing Microsoft Office usually brings them."
else
  ok
fi

# ---------------------------------------------------------------- Step 5
step 5 "Installing the Python packages"
cd "$HOME_DECK" || stop "The dwdg-deck folder could not be opened."
run python3 -m pip install --user --disable-pip-version-check -r requirements.txt
if ! run python3 -c "import yaml, pydantic, pptx, jsonschema, PIL"; then
  printf '\n'
  stop "The Python packages could not be installed. Your Mac may be blocking downloads; ask IT whether pip may reach the internet."
fi
ok

# ---------------------------------------------------------------- Step 6
step 6 "Preparing the page templates"
if ! run python3 engine/split_layouts.py; then
  printf '\n'; stop "The page templates could not be prepared."
fi
N_LAYOUTS="$(ls -1 brand/dwdg/layouts 2>/dev/null | grep -c '\.pptx$')"
log "layouts written -> $N_LAYOUTS"
[ "$N_LAYOUTS" -ge 22 ] || { printf '\n'; stop "Only $N_LAYOUTS of 22 page templates were prepared."; }
ok

# ---------------------------------------------------------------- Step 7
step 7 "Running the checks"
PASSED=0; SKIPPED=0; FAILED=0; FAILNAMES=""
for f in qa/selftest_*.py; do
  out="$(python3 "$f" 2>&1 | tail -1)"
  log "CHECK $f -> $out"
  case "$out" in
    *SKIPPED*) SKIPPED=$((SKIPPED+1)) ;;
    *PASS*)    PASSED=$((PASSED+1)) ;;
    *)         FAILED=$((FAILED+1)); FAILNAMES="$FAILNAMES $(basename "$f")" ;;
  esac
done
printf '%d checks: %d passed, %d skipped, %d failed\n' \
  "$((PASSED+SKIPPED+FAILED))" "$PASSED" "$SKIPPED" "$FAILED"
if [ "$FAILED" -ne 0 ]; then
  stop "Some checks did not pass:$FAILNAMES. The install.log says why."
fi

# ---------------------------------------------------------------- Step 8
step 8 "Checking the deck tools"
# What is checked here is that the tools a consultant uses answered BY NAME,
# not how many there are. This step used to read `= "17"`; two tools were
# added on 2026-10-07 and from then on every install stopped here, on a
# server that was working perfectly. A count is wrong twice over: it fails
# when nothing is broken, and it passes on nineteen tools that are the wrong
# nineteen. The exact list has one home, qa/selftest_mcp.py, which is
# changed in the same commit as the tools themselves.
TOOLS="$(printf '%s\n%s\n' \
  '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2024-11-05","capabilities":{},"clientInfo":{"name":"i","version":"0"}}}' \
  '{"jsonrpc":"2.0","id":2,"method":"tools/list","params":{}}' \
  | python3 mcp/server.py 2>>"$LOG" \
  | python3 -c 'import sys,json
NEEDED=("render_page","start_deck","open_deck","deck_map","get_writing_rules",
        "get_layout_catalogue","save_source","propose_deck_plan","confirm_deck_plan")
for line in sys.stdin:
    line=line.strip()
    if not line.startswith("{"): continue
    d=json.loads(line)
    if d.get("id")!=2: continue
    names={t["name"] for t in d["result"]["tools"]}
    missing=[n for n in NEEDED if n not in names]
    print("MISSING %s" % ",".join(missing) if missing else len(names))' 2>>"$LOG")"
log "tools/list -> ${TOOLS:-(nothing)}"
case "${TOOLS:-}" in
  MISSING*) printf '\n'; stop "The deck tools answered, but some are not there (${TOOLS})." ;;
  ""|*[!0-9]*) printf '\n'; stop "The deck tools did not answer correctly (got ${TOOLS:-nothing})." ;;
esac
log "tools present: $TOOLS"
ok

# ---------------------------------------------------------------- Step 9
step 9 "Setting up the Claude app"
CLAUDE_APP=""
for app in "$HOME/Applications/Claude.app" /Applications/Claude.app; do
  [ -d "$app" ] && CLAUDE_APP="$app" && break
done
log "claude app -> ${CLAUDE_APP:-(none)}"
[ -n "$CLAUDE_APP" ] || { printf '\n'; stop "Install the Claude app from claude.ai/download first, then run Install again."; }
run mkdir -p "$CONFIG_DIR"
if [ -f "$CONFIG" ]; then
  run cp "$CONFIG" "$CONFIG.bak-$STAMP"
  log "backed up config to $CONFIG.bak-$STAMP"
else
  printf '{\n  "mcpServers": {}\n}\n' > "$CONFIG"
  log "created a new config"
fi
CONFIG_PATH="$CONFIG" SERVER_PATH="$HOME_DECK/mcp/server.py" python3 - >>"$LOG" 2>&1 <<'PYEDIT'
import json, os, sys
cfg = os.environ["CONFIG_PATH"]
with open(cfg, encoding="utf-8") as fh:
    raw = fh.read()
try:
    doc = json.loads(raw) if raw.strip() else {}
except Exception as exc:
    print("BROKEN_JSON %s" % exc)
    sys.exit(3)
if not isinstance(doc, dict):
    print("BROKEN_JSON top level is not an object")
    sys.exit(3)
servers = doc.setdefault("mcpServers", {})
if not isinstance(servers, dict):
    print("BROKEN_JSON mcpServers is not an object")
    sys.exit(3)
servers["dwdg-deck"] = {"command": "python3", "args": [os.environ["SERVER_PATH"]]}
with open(cfg, "w", encoding="utf-8") as fh:
    json.dump(doc, fh, indent=2)
    fh.write("\n")
with open(cfg, encoding="utf-8") as fh:
    back = json.load(fh)
assert back["mcpServers"]["dwdg-deck"]["args"][0] == os.environ["SERVER_PATH"]
print("config written and read back, %d server(s)" % len(back["mcpServers"]))
PYEDIT
rc=$?
if [ "$rc" -eq 3 ]; then
  printf '\n'
  stop "The Claude app's settings file could not be read, so it was not changed. Ask Jacob to look at it: $CONFIG"
elif [ "$rc" -ne 0 ]; then
  printf '\n'
  stop "The Claude app's settings could not be updated."
fi
ok

# ---------------------------------------------------------------- Step 10
say ""
say "Step 10 of $TOTAL: the one part that needs you."
say ""
say "  PowerPoint will now open and build a test page. A window titled"
say "  Grant File Access will appear (it may be behind other windows)."
say "  Click Select, then choose the folder pp_io and click Grant."
say ""
printf '  Press Return when you are ready. '
read -r _ || true
say ""
step 10 "Building a test page"
TESTDIR="$HOME_DECK/build/standalone/_install_test"
run mkdir -p "$TESTDIR"
cat > "$TESTDIR/page_intent.yaml" <<'YAML'
page: install_test
conclusion: European demand divides into four segments between 2025 and 2030
argument_shape: trend
scope: the installation test perimeter
headers:
  chart: Demand by segment
  rail: What the columns show
sources:
  dwdg: {label: DWDG analysis, kind: model, tier: T4}
units:
  - id: sr
    kind: series
    words: European demand by segment 2025 to 2030
    unit: GWh
    columns: [2025, 2026, 2027, 2028, 2029, 2030]
    rows:
      Passenger vehicles: [5, 5, 5, 5, 5, 5]
      Trucks: [30, 31, 32, 33, 34, 35]
      Buses: [32, 32, 32, 32, 32, 32]
      Vans: [33, 32, 31, 30, 29, 28]
    order: as_given
    parts_of_one_total: true
    percentages: false
    source: dwdg
  - id: e1
    kind: text
    head: The smallest segment holds 5 units
    words: ["The smallest segment holds 5 units in every year from 2025 to 2030."]
    source: dwdg
  - id: e2
    kind: text
    head: Demand splits four ways
    words: ["Every year totals one hundred units, so each value also reads as a share."]
    source: dwdg
YAML
rm -rf "$TESTDIR/out"
if ! run python3 -c "
import sys; sys.path.insert(0, '$HOME_DECK')
from pathlib import Path
from engine.page_intent import generate
generate(Path('$TESTDIR/page_intent.yaml'), Path('$TESTDIR/out'))
"; then
  printf '\n'; stop "The test page could not be prepared."
fi
TESTFINAL="$TESTDIR/install_test.final.pptx"
rm -f "$TESTFINAL"
( python3 engine/build_page.py "$TESTDIR/out/spec.yaml" \
    --claims "$TESTDIR/out/claims" --mapping brand/dwdg/mapping.yaml \
    -o "$HOME_DECK/build/pp_io/_install_test.ppttc" --fill --fill-timeout 600 \
    --filled "$HOME_DECK/build/pp_io/_install_test.filled.pptx" \
    --final "$TESTFINAL" --standalone >>"$LOG" 2>&1 ) &
BUILD_PID=$!
NUDGED=0
for i in $(seq 1 120); do
  kill -0 "$BUILD_PID" 2>/dev/null || break
  sleep 5
  if [ "$i" -eq 60 ] && [ "$NUDGED" -eq 0 ]; then
    NUDGED=1
    printf '\n'
    say ""
    say "  PowerPoint is waiting for you: look for the Grant File Access window."
    say "  It can be behind other windows."
    say ""
    printf 'Step 10 of %d: %-48s' "$TOTAL" "Building a test page"
  fi
done
wait "$BUILD_PID" 2>/dev/null
BUILD_RC=$?
log "build rc $BUILD_RC, final exists: $([ -f "$TESTFINAL" ] && echo yes || echo no)"
if [ ! -f "$TESTFINAL" ]; then
  printf '\n'
  stop "PowerPoint did not finish the test page. If a Grant File Access window is open, answer it and run Install again."
fi
printf 'Test page built\n'

# ---------------------------------------------------------------- Step 11
step 11 "Restarting the Claude app"
run osascript -e 'tell application id "com.anthropic.claudefordesktop" to quit'
for i in $(seq 1 20); do
  pgrep -x "Claude" >/dev/null 2>&1 || break
  sleep 1
done
pgrep -x "Claude" >/dev/null 2>&1 && run pkill -x Claude
sleep 1
run open -a "$CLAUDE_APP"
ok

# ---------------------------------------------------------------- Step 12
say ""
say "dwdg-deck is installed."
say ""
say "In Claude, start a new chat and type:"
say ""
say "  Start a deck called test and make one page about anything."
say ""
say "Your deck will appear on your Desktop."
log "installer finished cleanly"
finish 0
