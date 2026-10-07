#!/bin/bash
# What does PowerPoint for Mac's AppleScript dictionary actually contain?
#
#     ./scripts/dev/probe_applescript.sh
#
# The first attempt used `presentations`, which came back as an undefined
# variable. That is a vocabulary error, not a permission one: the term does
# not exist in this build's dictionary. Office for Mac has been trimming its
# AppleScript surface for years, so the only reliable way to know what is
# left is to ask the application.
#
# This prints the dictionary's own terms, then tries the handful of phrasings
# that could reach a save. Run it with PowerPoint open and a deck in front.

set -u

# Addressed by bundle id everywhere below, per F14. The bundle path is
# still needed to read the dictionary, and it is found rather than
# assumed: this machine carries the app as "Microsoft PowerPoint 2".
BUNDLE_ID="com.microsoft.Powerpoint"
APP=$(mdfind "kMDItemCFBundleIdentifier == '$BUNDLE_ID'" 2>/dev/null | head -1)
[ -n "$APP" ] || APP="/Applications/Microsoft PowerPoint.app"

echo "=================================================================="
echo " 1  is PowerPoint where it is expected"
echo "=================================================================="
if [ -d "$APP" ]; then
  echo "    found: $APP"
  /usr/bin/mdls -name kMDItemVersion "$APP" 2>/dev/null | sed 's/^/    /'
else
  echo "    not found by bundle id $BUNDLE_ID"
  ls -d /Applications/Microsoft* 2>/dev/null | sed 's/^/    /'
fi
echo

echo "=================================================================="
echo " 2  does it ship a scripting dictionary at all"
echo "=================================================================="
SDEF=$(sdef "$APP" 2>&1)
if echo "$SDEF" | grep -q "<dictionary"; then
  echo "    yes, $(echo "$SDEF" | wc -l | tr -d ' ') lines"
  echo
  echo "    suites:"
  echo "$SDEF" | grep -o '<suite name="[^"]*"' | sed 's/<suite name="/      /;s/"$//'
  echo
  echo "    terms mentioning presentation, document or save:"
  echo "$SDEF" | grep -oE '<(class|command|element|property) [^>]*name="[^"]*"' \
    | grep -iE 'presentation|document|save|window' \
    | sed 's/^/      /' | sort -u | head -30
else
  echo "    no dictionary returned:"
  echo "$SDEF" | head -5 | sed 's/^/    /'
fi
echo

echo "=================================================================="
echo " 3  which phrasing actually answers"
echo "=================================================================="

probe () {
  local label="$1"; shift
  local script="$1"
  local out
  out=$(osascript -e "$script" 2>&1)
  if [ $? -eq 0 ]; then
    printf "    OK    %-34s -> %s\n" "$label" "$out"
  else
    printf "    FAIL  %-34s -> %s\n" "$label" "$(echo "$out" | head -1 | cut -c1-70)"
  fi
}

probe "count of documents" \
  'tell application id "com.microsoft.Powerpoint" to count of documents'
probe "count of presentations" \
  'tell application id "com.microsoft.Powerpoint" to count of presentations'
probe "count of windows" \
  'tell application id "com.microsoft.Powerpoint" to count of windows'
probe "name of active presentation" \
  'tell application id "com.microsoft.Powerpoint" to name of active presentation'
probe "name of front document" \
  'tell application id "com.microsoft.Powerpoint" to name of front document'
probe "name of document 1" \
  'tell application id "com.microsoft.Powerpoint" to name of document 1'
probe "full name of active presentation" \
  'tell application id "com.microsoft.Powerpoint" to full name of active presentation'
probe "System Events window count" \
  'tell application "System Events" to tell process (name of first process whose bundle identifier is "com.microsoft.Powerpoint") to count of windows'
echo

echo "=================================================================="
echo " 4  which save phrasing is accepted"
echo "=================================================================="
echo "    A deck must be open and in front. Nothing here overwrites it:"
echo "    the target is /tmp/probe_save.pptx."
echo

rm -f /tmp/probe_save.pptx

probe "save front document as" \
  'tell application id "com.microsoft.Powerpoint" to save front document in POSIX file "/tmp/probe_save.pptx"'
if [ -f /tmp/probe_save.pptx ]; then echo "    -> file written by the line above"; rm -f /tmp/probe_save.pptx; fi

probe "save active presentation in" \
  'tell application id "com.microsoft.Powerpoint" to save active presentation in POSIX file "/tmp/probe_save.pptx"'
if [ -f /tmp/probe_save.pptx ]; then echo "    -> file written by the line above"; rm -f /tmp/probe_save.pptx; fi

probe "save document 1 in" \
  'tell application id "com.microsoft.Powerpoint" to save document 1 in "/tmp/probe_save.pptx"'
if [ -f /tmp/probe_save.pptx ]; then echo "    -> file written by the line above"; rm -f /tmp/probe_save.pptx; fi

echo
echo "=================================================================="
echo " what the result means"
echo "=================================================================="
echo "    Any OK in section 4 that wrote a file  ->  the save automates,"
echo "        think-cell keeps its place and Pierre does nothing by hand."
echo "    Section 3 answers but section 4 refuses  ->  the dictionary can"
echo "        read but not write. Keystroke driving is the only route left,"
echo "        and that breaks on PowerPoint updates."
echo "    Nothing answers anywhere  ->  AppleScript is closed on this build."
echo "        The save stays manual with think-cell, which is the argument"
echo "        for native charts."
