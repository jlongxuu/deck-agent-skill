#!/bin/bash
# Can the save after think-cell be automated?
#
#     ./scripts/dev/test_applescript_save.sh build/out.ppttc build/auto_filled.pptx
#
# The open is already scriptable: `open file.ppttc` is what a double-click
# does. What has never been tested is the step after it. think-cell hands
# PowerPoint an unsaved presentation, and until something saves that to disk
# the pipeline stops. This checks whether AppleScript can be that something.
#
# Three ways it can fail, and the script distinguishes them, because they lead
# to different conclusions:
#
#   no automation permission   fixable, grant it and rerun
#   PowerPoint refuses `save`  its AppleScript dictionary is thin on macOS
#   think-cell not finished    a timing problem, raise the wait and retry
#
# Only the middle one is fatal. The other two are settings.

set -u

PPTTC="${1:-build/out.ppttc}"
TARGET="${2:-build/auto_filled.pptx}"
WAIT_SECONDS="${3:-25}"

if [ ! -f "$PPTTC" ]; then
  echo "not found: $PPTTC"
  exit 1
fi

ABS_TARGET="$(cd "$(dirname "$TARGET")" 2>/dev/null && pwd)/$(basename "$TARGET")"
rm -f "$ABS_TARGET"

echo "target      $ABS_TARGET"
echo

# --------------------------------------------------------------------------
echo "step 1  can AppleScript talk to PowerPoint at all"

BEFORE=$(osascript <<'APPLESCRIPT' 2>&1
tell application id "com.microsoft.Powerpoint"
    count of presentations
end tell
APPLESCRIPT
)

case "$BEFORE" in
  ''|*[!0-9]*)
    echo "        FAILED: $BEFORE"
    echo
    echo "        If this mentions permission, open"
    echo "          System Settings > Privacy and Security > Automation"
    echo "        and allow Terminal to control Microsoft PowerPoint, then rerun."
    echo "        If it mentions the application not running, open PowerPoint first."
    exit 2
    ;;
esac
echo "        ok, $BEFORE presentation(s) open"
echo

# --------------------------------------------------------------------------
echo "step 2  open the ppttc and wait for think-cell"

open "$PPTTC"

ELAPSED=0
NEW_COUNT="$BEFORE"
while [ "$ELAPSED" -lt "$WAIT_SECONDS" ]; do
  sleep 1
  ELAPSED=$((ELAPSED + 1))
  NEW_COUNT=$(osascript -e 'tell application id "com.microsoft.Powerpoint" to count of presentations' 2>/dev/null)
  case "$NEW_COUNT" in
    ''|*[!0-9]*) continue ;;
  esac
  if [ "$NEW_COUNT" -gt "$BEFORE" ]; then
    echo "        a new presentation appeared after ${ELAPSED}s"
    break
  fi
done

if [ "$NEW_COUNT" -le "$BEFORE" ]; then
  echo "        FAILED: nothing new after ${WAIT_SECONDS}s"
  echo "        Either think-cell is slower than that, or it wrote into an"
  echo "        already open document. Check whether the template was open."
  exit 3
fi

# think-cell may still be laying the chart out when the window appears.
# Give it a moment before asking PowerPoint to write the file.
sleep 3
echo

# --------------------------------------------------------------------------
echo "step 3  ask PowerPoint to save it"

RESULT=$(osascript 2>&1 <<APPLESCRIPT
tell application id "com.microsoft.Powerpoint"
    try
        set theDoc to active presentation
        save theDoc in POSIX file "$ABS_TARGET"
        return "saved"
    on error errMsg number errNum
        return "error " & errNum & ": " & errMsg
    end try
end tell
APPLESCRIPT
)
echo "        $RESULT"
echo

# --------------------------------------------------------------------------
echo "step 4  did a file actually land"

if [ -f "$ABS_TARGET" ]; then
  SIZE=$(stat -f %z "$ABS_TARGET")
  echo "        yes, $SIZE bytes"
  echo
  echo "RESULT  the save can be automated. The pipeline can run end to end"
  echo "        with think-cell and no human step."
  exit 0
fi

echo "        no file was written"
echo
echo "        Trying the keystroke fallback. This drives the Save As dialog"
echo "        rather than the scripting interface, so it is uglier and it"
echo "        breaks when the dialog changes, but it is worth knowing whether"
echo "        it works before giving up on automation."
echo

osascript 2>&1 <<APPLESCRIPT
tell application id "com.microsoft.Powerpoint" to activate
delay 1
tell application "System Events"
    tell process (name of first process whose bundle identifier is "com.microsoft.Powerpoint")
        keystroke "s" using {command down, shift down}
        delay 2
        keystroke "g" using {command down, shift down}
        delay 1
        keystroke "$(dirname "$ABS_TARGET")"
        delay 1
        keystroke return
        delay 1
        keystroke "$(basename "$ABS_TARGET" .pptx)"
        delay 1
        keystroke return
    end tell
end tell
APPLESCRIPT

sleep 4
if [ -f "$ABS_TARGET" ]; then
  echo
  echo "RESULT  scripting refused, keystrokes worked. Automatable, but on a"
  echo "        fragile path that a PowerPoint update can break."
  exit 0
fi

echo
echo "RESULT  neither route saved the file. With think-cell the save stays"
echo "        manual on macOS. That is the cost to weigh against native charts."
exit 4
