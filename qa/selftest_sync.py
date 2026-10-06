#!/usr/bin/env python3
"""mapping<->template<->master sync must be clean (2026-09-04, after a
stale 'Rectangle 3' in remove_on_build outlived a master-session rename
by two days with nothing checking)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from qa.qa_mapping_sync import check_sync

problems, refs, lays = check_sync("brand/dwdg/mapping.yaml")
for p in problems:
    print("MISS %s" % p)
if refs < 100 or lays < 15:
    print("MISS denominator collapsed: %d refs / %d layouts" % (refs, lays))
    problems.append("denominator")
if problems:
    print("selftest_sync: %d MISS" % len(problems)); raise SystemExit(1)
print("selftest_sync: PASS (%d refs / %d layouts)" % (refs, lays))
