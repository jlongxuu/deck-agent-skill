#!/usr/bin/env python3
"""Block-evidence selftest (owner ruling 2026-09-09): every failed-status
site in engine/build_deck.py must leave the intercept text in a FILE the
MCP layer can recover and match to the state row by run id. Evidence that
lives only in stdout is not evidence.

Two parts:
  A. live: scratch copy of build/decks/bcm_full, each scenario forces one
     in-process gate on one page, runs build_deck --page, then asserts
     (1) block.txt's last record carries the same run id as the state row,
     (2) the record text names the intercept, (3) mcp/server.py's
     last_block_reason returns that text as THIS run's.
     No scenario reaches PowerPoint or an LLM: every page fails before the
     build/fill stage (belt: A-page specs also lose their snapshot so a
     guard that unexpectedly passes still stops at no-snapshot).
  B. static: every `set_status(pid, "failed", ...)` in build_deck.py is
     either the block() helper or sits within 30 lines after a
     run(..., log_to=...) call - i.e. its evidence is in a file either way.
Denominator printed at the end.
"""
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import yaml

REPO = Path(__file__).resolve().parents[1]
SRC = REPO / "build" / "decks" / "bcm_full"

# A fresh clone carries no build/ directory (it is generated, and .gitignore
# keeps it out), so this suite has nothing to run against. Say so plainly and
# pass: a consultant following docs/INSTALL.md must be able to tell "not
# installed" from "nothing built yet" (owner order 2026-10-07).
_NEEDS = SRC
if not _NEEDS.exists():
    print("%s: SKIPPED, needs %s which a fresh clone does not carry "
          "(build one page first, then rerun)" % ('selftest_block_evidence', _NEEDS))
    raise SystemExit(0)
PYTHON = sys.executable
fails, live_ok, live_n = [], 0, 0
live_inproc, live_sub = 0, 0


def check(name, ok, detail=""):
    print("%s %s%s" % ("ok  " if ok else "MISS", name, (" - " + detail) if (detail and not ok) else ""))
    if not ok:
        fails.append(name)
    return ok


tmp = Path(tempfile.mkdtemp(prefix="block_evidence_"))
deck = tmp / "deck"
shutil.copytree(SRC, deck, ignore=shutil.ignore_patterns("_work", "*.filled.pptx"))
os.environ["DWDG_DECK"] = str(deck)
spec = importlib.util.spec_from_file_location("srv", REPO / "mcp" / "server.py")
srv = importlib.util.module_from_spec(spec); spec.loader.exec_module(srv)

P05 = "p05_stacked_column_with_insights"
P03 = "p03_headed_columns"
P19 = "p19_bio_profile"
HANDFILL_Q = REPO / "build" / "hand_fills" / ("%s.yaml" % P05)
if HANDFILL_Q.exists():
    sys.exit("refusing: %s already exists (a real unruled queue) - rule it first" % HANDFILL_Q)


def state_row(pid):
    return (yaml.safe_load((deck / "state.yaml").read_text()) or {})["pages"][pid]


def build(pid, env=None):
    proc = subprocess.run([PYTHON, "engine/build_deck.py", "--deck", str(deck),
                           "--page", pid], cwd=str(REPO), capture_output=True,
                          text=True, timeout=600, env=env)
    return proc.stdout + proc.stderr


def spec_edit(pid, fn):
    sp = deck / "pages" / pid / "spec.yaml"
    d = yaml.safe_load(sp.read_text(encoding="utf-8"))
    fn(d)
    sp.write_text(yaml.safe_dump(d, sort_keys=False, allow_unicode=True), encoding="utf-8")


def restore(pid):
    """Reset one page of the scratch deck to the pristine copy."""
    shutil.rmtree(deck / "pages" / pid, ignore_errors=True)
    shutil.copytree(SRC / "pages" / pid, deck / "pages" / pid,
                    ignore=shutil.ignore_patterns("_work", "*.filled.pptx"))
    st = yaml.safe_load((deck / "state.yaml").read_text())
    st["pages"][pid] = yaml.safe_load((SRC / "state.yaml").read_text())["pages"][pid]
    (deck / "state.yaml").write_text(yaml.safe_dump(st, sort_keys=False))


def scenario(name, pid, code, needle, setup, env=None):
    """One forced failure. In-process codes are read back from block.txt,
    subprocess codes from the stage's log file - in both cases the record
    must carry the run id the state row carries (identity, not time)."""
    global live_ok, live_n
    live_n += 1
    restore(pid)
    setup()
    out = build(pid, env)
    row = state_row(pid)
    logf = srv.CODE_LOG.get(code)
    if logf:
        f = deck / "pages" / pid / logf
        hdr = srv.log_header(f) if f.exists() else None
        text = f.read_text(encoding="utf-8", errors="replace") if f.exists() else ""
        where = "%s first-line header run==row.run" % logf
        matched = bool(hdr) and hdr[0] == row.get("run")
    else:
        recs = srv.block_records(deck / "pages" / pid)
        last = recs[-1] if recs else {}
        text = "\n".join(last.get("lines") or [])
        where = "block.txt last record run==row.run, code matches"
        matched = bool(recs) and last.get("run") == row.get("run") and last.get("code") == code
    got = srv.last_block_reason(pid, row)
    ok = check("[%s] state row failed/%s" % (name, code),
               row.get("status") == "failed" and row.get("code") == code,
               "row=%s tail=%r" % (row, out.strip().splitlines()[-3:]))
    ok &= check("[%s] %s" % (name, where), matched, "row.run=%s" % row.get("run"))
    ok &= check("[%s] record text names the intercept (%r)" % (name, needle),
                needle in text, text[:200])
    ok &= check("[%s] MCP last_block_reason returns it as THIS run's" % name,
                "this run" in got and needle in got, got[:200])
    if ok:
        live_ok += 1
        global live_inproc, live_sub
        if logf:
            live_sub += 1
        else:
            live_inproc += 1


try:
    # 1. slot-reconcile: p19 as it stands (brief content lacks the two body shapes)
    scenario("slot-reconcile", P19, "slot-reconcile", "slot_profile_body", lambda: None)

    # 2. no-snapshot: A page spec without its snapshot
    scenario("no-snapshot", P05, "no-snapshot", "spec has no snapshot",
             lambda: spec_edit(P05, lambda d: d.pop("snapshot", None)))

    # 3. drift: snapshot value no longer matches the registry
    def _drift(d):
        d["snapshot"]["c201"] = "9.99 Mt"
    scenario("drift", P05, "drift", "DRIFT c201", lambda: spec_edit(P05, _drift))

    # 4. pptx-identity: manifest claims another build id (sha changed so the
    #    clean short-circuit does not fire); snapshot removed as the belt
    def _identity():
        spec_edit(P05, lambda d: d.pop("snapshot", None))
        m = deck / "pages" / P05 / "final.as_built.json"
        d = json.loads(m.read_text()); d["build_id"] = "deadbeef0000"; d["pptx_sha256"] = "0" * 16
        m.write_text(json.dumps(d))
    scenario("pptx-identity", P05, "pptx-identity", "not the one this manifest describes", _identity)

    # 5. hand-fill (harvest): a slot's text edited in the final pptx
    def _hand_edit():
        spec_edit(P05, lambda d: d.pop("snapshot", None))
        from pptx import Presentation
        f = deck / "pages" / P05 / "final.pptx"
        prs = Presentation(str(f))
        for sh in prs.slides[0].shapes:
            if sh.name == "slot_right_header" and sh.has_text_frame:
                sh.text_frame.paragraphs[0].runs[0].text = "HAND EDITED HEADER"
        prs.save(str(f))
    scenario("hand-fill/harvest", P05, "hand-fill", "hand-edited slot(s) harvested", _hand_edit)
    check("harvest wrote the review queue the next scenario needs", HANDFILL_Q.exists())

    # 6. hand-fill (unruled queue present): the queue from scenario 5 blocks
    #    the rebuild before anything else
    scenario("hand-fill/queue", P05, "hand-fill", "unruled hand-fill queue exists",
             lambda: spec_edit(P05, lambda d: d.pop("snapshot", None)))
    HANDFILL_Q.unlink(missing_ok=True)

    # 7. b-gates: a confirmed draft carrying a figure the brief does not have
    def _bgates():
        st = yaml.safe_load((deck / "state.yaml").read_text())
        st["pages"][P03]["status"] = "draft_confirmed"
        (deck / "state.yaml").write_text(yaml.safe_dump(st, sort_keys=False))
        def ed(d):
            d["slots"]["col1_body"][1]["text"] = "BCM asks whether 4711 tonnes hold."
        spec_edit(P03, ed)
    scenario("b-gates", P03, "b-gates", "number-without-brief", _bgates)

    # 8. finish stack (internal-language gate): a confirmed draft that speaks
    #    the pipeline's own vocabulary; postprocess (python-pptx) runs, then
    #    finish_stack blocks in-process
    def _finish():
        st = yaml.safe_load((deck / "state.yaml").read_text())
        st["pages"][P03]["status"] = "draft_confirmed"
        (deck / "state.yaml").write_text(yaml.safe_dump(st, sort_keys=False))
        def ed(d):
            d["slots"]["col1_body"][1]["text"] = "BCM asks the claim registry whether it holds."
        spec_edit(P03, ed)
    scenario("finish11", P03, "finish11", "internal-language gate BLOCK", _finish)
    hdr = srv.log_header(deck / "pages" / P03 / "build.log")
    check("subprocess log header: build.log written by the SAME run as the row",
          bool(hdr) and hdr[0] == state_row(P03).get("run") and hdr[1] == "postprocess",
          "hdr=%s" % (hdr,))

    # 9. spec (subprocess stage): spec.yaml gone, write_spec must call the
    #    model and is handed an invalid key - it fails before any page is
    #    built and write_spec.log must carry this run's header. (Network
    #    down fails the same stage the same way.)
    def _spec():
        (deck / "pages" / P05 / "spec.yaml").unlink()
    env = dict(os.environ, ANTHROPIC_API_KEY="invalid-key-for-selftest")
    scenario("spec", P05, "spec", "model layer failed", _spec, env=env)
finally:
    HANDFILL_Q.unlink(missing_ok=True)
    shutil.rmtree(tmp, ignore_errors=True)

# B. static audit of every failed-status site
src = (REPO / "engine" / "build_deck.py").read_text(encoding="utf-8").splitlines()
sites = [i for i, ln in enumerate(src) if re.search(r'set_status\(pid, "failed"', ln)]
in_block_helper, after_log, uncovered = 0, 0, []
for i in sites:
    # inside def block(): the helper itself
    j = i
    while j >= 0 and not src[j].startswith("def "):
        j -= 1
    if src[j].startswith("def block("):
        in_block_helper += 1
        continue
    window = "\n".join(src[max(0, i - 30):i])
    if "log_to=" in window:
        after_log += 1
    else:
        uncovered.append(i + 1)
block_calls = sum(1 for ln in src if re.search(r"^\s+block\(deck, pid, ", ln))
check("static: run() writes the LOG_HEADER first line",
      any("LOG_HEADER %" in ln for ln in src) and any("head + " in ln for ln in src))
check("static: no failed-status site without a file behind it", not uncovered,
      "lines %s" % uncovered)
print()
print("denominator: %d original failed-status sites in build_deck.py = "
      "%d in-process (block() -> block.txt; %d exercised live, %d static) + "
      "%d subprocess (run(log_to=) -> first-line run header; %d exercised live, "
      "header verified live on a passing stage, %d static - DEBT: static proves "
      "the call is written, not that it runs on the failure path)"
      % (block_calls + after_log, block_calls, live_inproc, block_calls - live_inproc,
         after_log, live_sub, after_log - live_sub))
print("live scenarios: %d/%d fully green" % (live_ok, live_n))
print("selftest_block_evidence: %s" % ("PASS" if not fails else "FAIL (%d)" % len(fails)))
sys.exit(1 if fails else 0)
