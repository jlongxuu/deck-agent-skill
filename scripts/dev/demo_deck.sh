#!/bin/bash
#
# The workflow demo entry (CH3): three questions in, a multi-page deck out.
#
#   ./scripts/dev/demo_deck.sh
#
# Five acts, following scripts/dev/demo_full.sh's shape: each act stops for Enter so a
# person can talk over it. The three questions are the whole interface a
# consultant sees (CH4 design s8); page count is DERIVED from the skeleton
# plus the available claims and printed for confirmation, never asked.
#
# Confirmation points, all of them (design s9): frame lock (act 3), B-page
# draft confirmation (act 4, not skippable), and the manual finish list
# printed at the end (gantt content and chapter naming in the think-cell
# UI, image assets).
#
# Not part of the pipeline. Deleting this file changes nothing about how a
# page or a deck is built.

set -euo pipefail
cd "$(dirname "$0")/../.."   # the repository root: every path below is relative to it

die() { echo; echo "STOPPED: $*" >&2; exit 1; }

[ -t 0 ] || die "run this from a terminal, not from a pipe."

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
    read -r _ || die "no input received."
    echo
}

ask() { # ask "prompt" "default" -> $REPLY
    local prompt="$1" default="${2-}"
    if [ -n "$default" ]; then
        printf "  %s [%s]: " "$prompt" "$default"
    else
        printf "  %s: " "$prompt"
    fi
    read -r REPLY || die "no input received."
    [ -n "$REPLY" ] || REPLY="$default"
    [ -n "$REPLY" ] || die "this one has no default."
}

echo
echo "  DWDG deck agent - full workflow demo"
echo "  Three questions, then a deck."
echo

ask "Where is the research file" "research/research_master.md"
RESEARCH="$REPLY"
[ -f "$RESEARCH" ] || die "no file at $RESEARCH"

ask "Deck type (rfp_response is the one built)" "rfp_response"
DECK_TYPE="$REPLY"
[ "$DECK_TYPE" = "rfp_response" ] || die "deck type '$DECK_TYPE' is not built yet. rfp_response is."

ask "Client and goal, one sentence (e.g. 'BCM: RFP response, strategic continuity of PIR')" ""
GOAL="$REPLY"
CLIENT="$(printf '%s' "$GOAL" | cut -d: -f1 | tr '[:upper:] ' '[:lower:]_' | tr -cd 'a-z0-9_')"
[ -n "$CLIENT" ] || CLIENT=client
DECK_DIR="build/decks/${CLIENT}_${DECK_TYPE%%_*}"
CLAIMS_DIR="claims/${CLIENT}"
[ -d "$CLAIMS_DIR" ] || die "no registry at $CLAIMS_DIR - extract this project's claims first (engine/extract.py), or check the client name in your answer"
BRIEF="$DECK_DIR/brief.yaml"
STORYLINE="$DECK_DIR/storyline.yaml"
mkdir -p "$DECK_DIR"
# per-role API timing log, same instrument as the technical rehearsal
export DWDG_LLM_LOG="$DECK_DIR/llm_calls.log"

# ---- brief: reuse if present, otherwise collect the declared fields ------
if [ -f "$BRIEF" ]; then
    echo
    echo "  Using the existing brief: $BRIEF"
else
    echo
    echo "  The rfp_response skeleton needs a few facts only you have."
    echo "  They go to $BRIEF; every figure on a structural page must come"
    echo "  from there (gate: number-without-brief)."
    echo
    ask "Deck title for the cover" "$GOAL"
    TITLE="$REPLY"
    ask "Cover date" "$(date '+%B %Y')"
    DDATE="$REPLY"
    ask "Workstreams, SEMICOLON separated (paste from the RFP; the texts contain commas)" ""
    WORKSTREAMS="$REPLY"
    ask "Timeline, one line (weeks, kick-off, final SteerCo)" ""
    TIMELINE="$REPLY"
    ask "Document status (draft / preliminary / final)" "preliminary"
    STATUS="$REPLY"
    ask "Core team, 'Name|Role' comma separated (3 max in the demo)" ""
    TEAM="$REPLY"
    GOAL_ESC="$GOAL" TITLE_ESC="$TITLE" DDATE_ESC="$DDATE" \
    WS_ESC="$WORKSTREAMS" TEAM_ESC="$TEAM" TL_ESC="$TIMELINE" ST_ESC="$STATUS" \
    CLIENT_RAW="$(printf '%s' "$GOAL" | cut -d: -f1)" \
    python3 - "$BRIEF" <<'PY'
import os, sys, yaml
brief = {
    "client": os.environ["CLIENT_RAW"].strip(),
    "goal": os.environ["GOAL_ESC"].strip(),
    "title": os.environ["TITLE_ESC"].strip(),
    "date": os.environ["DDATE_ESC"].strip(),
    "workstreams": [w.strip() for w in os.environ["WS_ESC"].split(";") if w.strip()],
    "timeline": os.environ["TL_ESC"].strip(),
    "status": os.environ["ST_ESC"].strip(),
    "team": [{"name": t.split("|")[0].strip(),
              "role": (t.split("|") + [""])[1].strip()}
             for t in os.environ["TEAM_ESC"].split(",") if t.strip()],
}
open(sys.argv[1], "w").write(yaml.safe_dump(brief, sort_keys=False, allow_unicode=True))
print("  wrote", sys.argv[1])
PY
fi

# ---- act 1 ----------------------------------------------------------------
act 1 "Is the claim registry current?" \
      "the deck is built from registered claims, and the registry knows when the research moved under it"
python3 engine/extract.py "$RESEARCH" --claims "$CLAIMS_DIR" --digest-check | sed 's/^/  /'
echo
echo "  STALE lines are the designed signal (revision_01 s20): the digest"
echo "  mismatch IS the re-review reminder. A demo on the current registry"
echo "  proceeds; extraction of missing chapters is its own reviewed flow."
pause

# ---- act 2 ----------------------------------------------------------------
act 2 "The storyline: skeleton from the deck type, claims allocated by the model" \
      "the skeleton is a lookup, the allocation is checked code, and the page count is derived, not asked"
if [ -f "$STORYLINE" ]; then
    echo "  Storyline already exists: $STORYLINE (delete it to regenerate)"
else
    python3 engine/storyline.py --deck-type "$DECK_TYPE" --brief "$BRIEF" \
        --claims "$CLAIMS_DIR" -o "$STORYLINE" | sed 's/^/  /'
fi
pause

# ---- act 3 ----------------------------------------------------------------
act 3 "Frame lock" \
      "nothing is generated before a person locks the frame (ROADMAP Phase 6, the original mechanism)"
echo "  Read the table above. To change anything, edit $STORYLINE now"
echo "  (pages, order, theses, claim allocation), then come back."
printf "  ---- Enter locks the frame as it stands ---- "
read -r _ || die "no input received."
python3 engine/storyline.py --lock "$STORYLINE" | sed 's/^/  /'

# ---- act 4 ----------------------------------------------------------------
act 4 "Every page, one engine each" \
      "A pages run the untouched single-page pipeline; B pages are template copies, brief fills, or confirmed drafts; failures are recorded and the run continues"
python3 engine/build_deck.py --deck "$DECK_DIR" | sed 's/^/  /'

if grep -q "draft_pending" "$DECK_DIR/state.yaml" 2>/dev/null; then
    echo
    echo "  B-page drafts are waiting. This confirmation is NOT skippable:"
    echo "  drafts have no claim lineage, so a person is the defence."
    for f in "$DECK_DIR"/pages/*/spec.yaml; do
        grep -q "content: draft" "$f" 2>/dev/null || continue
        echo; echo "  ---- $f"; sed 's/^/  |  /' "$f"
    done
    echo
    printf "  ---- Enter confirms these drafts as they stand (edit the files first if needed) ---- "
    read -r _ || die "no input received."
    python3 engine/build_deck.py --deck "$DECK_DIR" --confirm-drafts | sed 's/^/  /'
    python3 engine/build_deck.py --deck "$DECK_DIR" --resume | sed 's/^/  /'
fi
pause

# ---- act 5 ----------------------------------------------------------------
act 5 "The deck, and what stays human" \
      "assembly is a pure last step over per-page finals, and the manual finish list was known before the run, not discovered during it"
if [ -f "$DECK_DIR/deck.final.pptx" ]; then
    echo "  deck: $DECK_DIR/deck.final.pptx"
    echo
    echo "  Manual finish (design s9, budgeted up front):"
    echo "    - gantt activities and dates: think-cell UI, ~30-60 min"
    echo "    - chapter naming on the agenda pages: think-cell UI, ~5-10 min"
    echo "    - image assets where the storyline lists them (demo ships"
    echo "      template placeholders)"
    echo
    echo "  open '$DECK_DIR/deck.final.pptx'"
else
    echo "  Not every page is green yet. The state table above lists the"
    echo "  failed pages and the exact rerun commands; --resume continues"
    echo "  from the first non-green page and assembly runs when all pass."
fi
echo
echo "  Done."
