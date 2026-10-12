#!/usr/bin/env python3
"""DWDG deck MCP server - the production thin layer (phase 4, wave 1).

Owner ruling 2026-09-08: 6 read + 4 write tools covering the build main
loop; everything else stays in the terminal. 2026-09-10: render_page added
- one page from a page_intent, outside any deck (standalone path). The boundary is PRODUCTION
ONLY - this server can run builds and read state, it can never edit
code, the master, the mapping or the claim layer. The boundary is not
for the owner's benefit alone: it is the ground for handing the layer
to other consultants later.

Design rules (owner, 2026-09-08):
1. Two precondition classes. Sequence-class refusals name the runnable
   next step. RULING-class refusals (draft confirmation, assembly over
   a hand-finished deliverable) explain WHY the step needs a human, in
   prose that stands alone - no claim-layer jargon assumed.
2. Status codes print BOTH ways: the human name and the raw code. The
   last block reason is recovered verbatim from the page's build.log /
   qa.txt - "it was blocked" without WHY is exactly what the terminal
   reports had and the chat layer must not lose. When it CANNOT be
   recovered (in-process gates never write a file - see CODE_LOG /
   IN_PROCESS_CODES), the status says which class it was, whether the
   logs on disk are stale, and names the runnable step that shows it.
3. The pending list is TWO lists: awaiting-your-ruling and
   awaiting-your-content. Their urgency differs; mixing them loses one.

Transport: MCP stdio, newline-delimited JSON-RPC 2.0. No dependencies
(python 3.9 stdlib), so nothing to install.
"""
import json
from datetime import datetime
import os
import re
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
from engine.page_intent import FORMAT_SUMMARY  # noqa: E402 - the format, verbatim, in the tool description
from engine.layout_catalogue import catalogue_lines, catalogue_text, limits_lines  # noqa: E402 - generated from the mapping at startup

# The catalogue is computed once, at startup, like FORMAT_SUMMARY: it is
# derived from brand/dwdg/mapping.yaml, so a mapping change reaches the agent
# on the next restart and never drifts from what the engine can build.
# The catalogue is a tool of its own (owner order 2026-10-06): it is 4340
# characters that only matter while a layout is being chosen, and it was in
# every tools/list of every session. The LIMITS stay in the description,
# because they are what stops an agent trying a layout that cannot exist -
# that has to be read before the work starts, not asked for.
LAYOUT_CATALOGUE = catalogue_text()
LAYOUT_LIMITS = "\n".join(limits_lines())

# Tools shown to Claude Desktop by default (owner ruling 2026-09-10): the
# standalone page path only. The deck tools stay in the code and come back
# with DWDG_MCP_LEGACY=1 until assembly can take standalone pages.
PUBLIC_TOOLS = {"render_page", "get_writing_rules", "assemble_pages", "start_deck", "open_deck", "edit_page", "refresh_toc",
                "save_source", "list_sources", "update_source", "verify_sources",
                "deck_map", "get_deck_settings", "update_deck_settings",
                "move_page", "delete_page", "copy_sources", "get_layout_catalogue",
                "propose_deck_plan", "confirm_deck_plan"}
RULES_DOC = REPO / "docs" / "SLIDE_WRITING_RULES.md"


def visible_tools():
    if os.environ.get("DWDG_MCP_LEGACY") == "1":
        return TOOLS
    return [t for t in TOOLS if t["name"] in PUBLIC_TOOLS]


def t_get_writing_rules(args):
    """docs/SLIDE_WRITING_RULES.md, read at call time - never a copy in code."""
    if not RULES_DOC.exists():
        return "writing rules file missing: %s" % RULES_DOC
    return RULES_DOC.read_text(encoding="utf-8")

DECK = Path(os.environ.get("DWDG_DECK", str(REPO / "build" / "decks" / "bcm_full")))
PYTHON = sys.executable or "python3"

try:
    import yaml
except ImportError:  # pragma: no cover
    yaml = None

PAGE_ID = re.compile(r"^p\d{2}_[a-z0-9_]+$")

# Raw code -> human name (owner rule: print BOTH; the raw code stays
# grep-able against the archives).
CODE_NAMES = {
    "drift": "drift gate: a cited claim now renders differently from the value snapshotted when the page was written",
    "spec": "spec-writing failed (thesis/chart/title stage)",
    "build": "build failed before the finishing stack",
    "qa": "page-level QA gate",
    "qa-heatmap": "heatmap recompute gate",
    "b-gates": "B-page gates",
    "slot-reconcile": "slot-set reconciliation: mapping declares text shapes the payload does not fill",
    "hand-fill": "hand-fill guard: the existing final carries manual edits a rebuild would overwrite",
    "pptx-identity": "pptx identity guard",
    "postprocess": "postprocess (text writing) failed",
    "rank-labels": "rank-labels gate",
    "no-snapshot": "drift check impossible: spec has no snapshot",
    "finish9": "row-stack geometry (estimate overflow or write-back mismatch)",
    "finish10": "typography gate (font sizes outside the declared bands)",
    "finish11": "internal-language gate",
    "finish12": "run-context guard",
    "finish13": "number-format gate (thousands grouping, digit-adjacent citation markers)",
    "finish14": "hand-fill guard (pre-promote)",
    "finish15": "direct-path QA layer",
    "no-app": "PowerPoint unavailable (fill layer)",
    "no-permission": "PowerPoint permission refused (fill layer)",
    "timeout": "PowerPoint fill timed out (fill layer)",
    "save-refused": "PowerPoint refused the save (fill layer)",
    "no-file": "fill produced no file (fill layer)",
}

RULING_WHY = {
    "confirm_draft": (
        "Why this step needs a human: the text of a B-class page is drafted by "
        "a model and rests on no claim registry - what the page says is vouched "
        "for entirely by this confirmation. Machine checks prove format "
        "compliance, never that this is what we want to tell the client. Read "
        "the full draft with get_draft first; confirmation is per page, there is "
        "no confirm-all (a confirm-all once approved an unread draft; the "
        "per-page form is that incident's fix)."),
    "assemble_hand_finished": (
        "Why this step needs a human: the current deliverable carries work done "
        "by hand in PowerPoint (chapter names, chart content - edits only "
        "possible on the assembled file). Reassembling rebuilds the deliverable "
        "from the per-page machine output and every manual edit disappears with "
        "no way back - only the person who did that work may decide to discard "
        "it. To reassemble anyway: pass overwrite_hand_finish=true, then redo "
        "every manual item on the finish list."),
}


# ---------------------------------------------------------------- helpers
def _load_yaml(path):
    with open(path, encoding="utf-8") as fh:
        return yaml.safe_load(fh)


def state():
    p = DECK / "state.yaml"
    return _load_yaml(p) if p.exists() else {}


def storyline():
    p = DECK / "storyline.yaml"
    return _load_yaml(p) if p.exists() else {}


def code_line(code):
    if not code:
        return None
    name = CODE_NAMES.get(code, "(unregistered code - raw text follows)")
    return "%s [code=%s]" % (name, code)


# Where each failure code leaves its verbatim text (owner probe
# 2026-09-09, the p19/p20 bio case): only gates that run as a SUBPROCESS
# through run(log_to=...) land in a file. Every other gate is in-process
# in build_deck.py and only print()s - its text exists solely in that
# run's terminal output. deck_status cannot recover what was never
# written; it must say so and name the step that will show it.
CODE_LOG = {
    "build": "build.log", "postprocess": "build.log",
    "no-app": "build.log", "no-permission": "build.log", "timeout": "build.log",
    "save-refused": "build.log", "no-file": "build.log",
    "qa": "qa.txt", "qa-heatmap": "qa.txt",
    "spec": "write_spec.log",
}
# Since 2026-09-09 these are also written to pages/<pid>/block.txt by
# build_deck.block(); the set stays as the "what if there is no record"
# explanation for rows older than that ruling.
IN_PROCESS_CODES = {
    "slot-reconcile", "b-gates", "hand-fill", "pptx-identity", "drift",
    "no-snapshot", "rank-labels", "finish9", "finish10", "finish11",
    "finish12", "finish13", "finish14", "finish15",
}
BLOCK_RE = re.compile(r"BLOCK|REFUSED|DRIFT|FAIL\b|fail(ed|ure)|gate |guard|refus|"
                      r"Traceback|Error\b")
LOG_HDR = re.compile(r"^# dwdg-run run=(\S+) stage=(\S+) at=(\S+)$")


def log_header(path):
    """(run, stage, at) from a subprocess log's first line, or None for a
    log written before the 2026-09-09 ruling (no header)."""
    with open(path, encoding="utf-8", errors="replace") as fh:
        m = LOG_HDR.match(fh.readline().rstrip("\n"))
    return m.groups() if m else None


def block_lines(text, limit=6):
    """The verbatim intercept lines out of any captured text."""
    keep = [ln for ln in text.splitlines() if BLOCK_RE.search(ln)]
    return ["  " + ln.strip() for ln in keep[-limit:]]


BLOCK_HDR = re.compile(r"^# dwdg-block run=(\S+) code=(\S+) at=(\S+) page=(\S+)$")


def block_records(pdir):
    """Parse pages/<pid>/block.txt (appended records, each under a
    '# dwdg-block run=.. code=.. at=..' header) -> list of dicts, oldest
    first. Written by engine/build_deck.py block() since 2026-09-09."""
    f = pdir / "block.txt"
    if not f.exists():
        return []
    recs = []
    for ln in f.read_text(encoding="utf-8", errors="replace").splitlines():
        m = BLOCK_HDR.match(ln)
        if m:
            recs.append({"run": m.group(1), "code": m.group(2),
                         "at": m.group(3), "lines": []})
        elif recs:
            recs[-1]["lines"].append(ln)
    return recs


def last_block_reason(pid, row=None):
    """Recover the last block/refusal text for a page, or explain
    precisely why it cannot be recovered and what will show it (owner:
    'the block text was not kept' is honest but useless - name the runnable step)."""
    if row is None:
        row = (state().get("pages") or {}).get(pid) or {}
    code, at, attempts = row.get("code"), row.get("at"), row.get("attempts", 0)
    pdir = DECK / "pages" / pid
    present = sorted(f.name for f in pdir.iterdir()) if pdir.exists() else []
    out = []

    # 0. block.txt: in-process intercepts, matched to the state row by RUN
    #    ID (identity, not timestamp - owner ruling 2026-09-09)
    recs = block_records(pdir)
    run = row.get("run")
    if recs:
        mine = [r for r in recs if run and r["run"] == run]
        if mine:
            r = mine[-1]
            out.append("block.txt (this run, run=%s, code=%s, at=%s):"
                       % (r["run"], r["code"], r["at"]))
            out.extend("  " + ln for ln in r["lines"] if ln.strip())
            return "\n".join(out)
        last = recs[-1]
        if not run:
            out.append("block.txt's last record belongs to run=%s (code=%s, at=%s), but "
                       "the state row carries no run id (built before 2026-09-09) - "
                       "cannot tell whether it is this run's."
                       % (last["run"], last["code"], last["at"]))
        elif code in CODE_LOG:
            pass  # this failure is a subprocess stage; block.txt is history
        else:
            out.append("block.txt's last record belongs to run=%s (code=%s, at=%s); the "
                       "state row is run=%s - not this run's text." % (last["run"], last["code"],
                                                    last["at"], run))
        if code not in CODE_LOG:
            out.append("Next step: run build_page %s once more; this run's record is "
                       "appended to block.txt and returned verbatim" % pid)
            return "\n".join(out)

    # 1. the file the failing stage writes, when there is one - matched to
    #    the state row by the run id in its first line (plan A, 2026-09-09)
    logf = CODE_LOG.get(code)
    if logf:
        f = pdir / logf
        hdr = log_header(f) if f.exists() else None
        if hdr and run and hdr[0] == run:
            body = f.read_text(encoding="utf-8", errors="replace").splitlines()[1:]
            hits = block_lines("\n".join(body))
            if hits:
                out.append("%s (this run, run=%s, stage=%s, at=%s, last block lines):"
                           % (logf, hdr[0], hdr[1], hdr[2]))
                out.extend(hits)
                return "\n".join(out)
            # this run's log, no keyword hit: the tail IS the intercept for
            # a subprocess stage - never come back empty-handed
            tail = [ln for ln in body if ln.strip()][-8:]
            out.append("%s (this run, run=%s, stage=%s, at=%s; no keyword hit, last %d lines verbatim):"
                       % (logf, hdr[0], hdr[1], hdr[2], len(tail)))
            out.extend("  " + ln.rstrip() for ln in tail)
            return "\n".join(out)
        elif hdr:
            out.append("%s belongs to run=%s (stage=%s, at=%s); the state row is run=%s "
                       "- not this run's text" % (logf, hdr[0], hdr[1], hdr[2], run))
        elif f.exists():
            out.append("%s is a legacy log (no run id on its first line, written before "
                       "2026-09-09) - cannot tell whether it is this run's" % logf)
        else:
            out.append("%s does not exist: that stage should have written it and did "
                       "not - the build may have died earlier" % logf)
        out.append("Next step: run build_page %s once more; the tool brings back this "
                   "run's block lines verbatim" % pid)
        return "\n".join(out)

    # 2. in-process gates: nothing was ever written for the intercept
    if code in IN_PROCESS_CODES or code:
        name = CODE_NAMES.get(code, code)
        if not present:
            out.append("This page was built %d time(s) (last %s) and was blocked before "
                       "any file was written each time - the page directory is empty."
                       % (attempts, at))
        else:
            out.append("The page directory holds %s, none of it the record of this block."
                       % ", ".join(present))
        out.append("It was blocked by an in-process gate (%s): before 2026-09-09 such "
                   "gates only printed their text into that build's output, wrote no "
                   "file, and left nothing to recover; every block now appends to "
                   "pages/%s/block.txt." % (name, pid))
        out.append("Next step: run build_page %s once more - the block text is written to "
                   "block.txt and appears verbatim in the tool's return (the outcome "
                   "does not change; this only recovers the text)." % pid)
        if code == "slot-reconcile":
            out.append("  Meaning: some text shapes the mapping declares were not filled "
                       "by the payload; the missing shape names are in that line.")
        return "\n".join(out)

    # 3. failed without a code (should not happen; say so rather than guess)
    hits = []
    for fname in ("build.log", "qa.txt"):
        f = pdir / fname
        if f.exists():
            h = block_lines(f.read_text(encoding="utf-8", errors="replace"))
            if h:
                hits.append("%s (last block lines):" % fname)
                hits.extend(h)
    return "\n".join(hits) if hits else (
        "the state row carries no code and build.log/qa.txt hold no block lines - "
        "the row itself is suspect; run build_page %s once more for the current "
        "state" % pid)


def run_cli(args, timeout=3600):
    proc = subprocess.run([PYTHON] + args, cwd=str(REPO),
                          capture_output=True, text=True, timeout=timeout)
    return proc.returncode, (proc.stdout or "") + (proc.stderr or "")


def page_rows():
    st = state()
    rows = []
    for pid, row in (st.get("pages") or {}).items():
        row = row or {}
        rows.append({"page": pid, "status": row.get("status"),
                     "code": row.get("code"), "at": row.get("at"),
                     "attempts": row.get("attempts", 0),
                     "run": row.get("run")})
    return rows, st


def validate_page(pid):
    if not PAGE_ID.match(pid or ""):
        return "page id %r is not valid (expected the form p09_data_table)" % pid
    st = state()
    if pid not in (st.get("pages") or {}):
        known = ", ".join(sorted((st.get("pages") or {}).keys()))
        return "page %r is not in this deck's state table. Known pages: %s" % (pid, known)
    return None


# ---------------------------------------------------------------- read tools
def t_deck_status(args):
    rows, st = page_rows()
    out = ["deck: %s" % DECK, ""]
    out.append("%-36s %-14s %s" % ("page", "status", "blocked at (plain name [code])"))
    for r in rows:
        cl = code_line(r["code"]) or ""
        out.append("%-36s %-14s %s" % (r["page"], r["status"] or "?", cl))
    bad = [r for r in rows if r["status"] not in ("qa_pass", None)]
    for r in bad:
        if r["status"] == "draft_pending":
            continue
        out.append("")
        out.append("== block text for %s ==" % r["page"])
        out.append(last_block_reason(r["page"], r))
    out.append("")
    out.append("assembled: %s" % st.get("assembled"))
    hf = st.get("hand_finished")
    if hf:
        out.append("hand_finished stamp: %s on %s completed %s (sha %s...)"
                   % (hf.get("by"), hf.get("date"),
                      "; ".join(hf.get("items") or []),
                      (hf.get("sha256") or "")[:12]))
        out.append("  Meaning: the deliverable carries manual work; the stamp refuses assembly (see the assemble tool).")
    return "\n".join(out)


def t_next_steps(args):
    rows, st = page_rows()
    machine, ruling, content = [], [], []
    for r in rows:
        if r["status"] == "draft_pending":
            ruling.append("%s: draft awaiting your review - read it in full with "
                          "get_draft, then confirm_draft" % r["page"])
        elif r["status"] == "failed" and r["code"] == "slot-reconcile" \
                and "bio" in r["page"]:
            content.append("%s: awaiting your bio text and real names (placeholder "
                           "content is stopped by the slot-set reconciliation gate, "
                           "by design)" % r["page"])
        elif r["status"] == "failed":
            machine.append("%s: rebuildable (build_page); last blocked at %s"
                           % (r["page"], code_line(r["code"])))
    hf = st.get("hand_finished")
    if hf:
        ruling.append("assembly: the deliverable carries a hand-finished stamp (%s); "
                      "reassembly needs your explicit overwrite_hand_finish and the "
                      "manual work redone"
                      % "; ".join(hf.get("items") or []))
    fdoc = REPO / "docs" / "DECK_FINISH_STEPS.md"
    if fdoc.exists() and "PENDING CONTENT" in fdoc.read_text(encoding="utf-8", errors="replace"):
        content.append("finish list F3-F6: gantt dates / portraits and names / case "
                       "choice / client wall - all await your content (finish_list "
                       "shows the full text)")
    out = ["=== The machine can do now (say the word) ==="]
    out += machine or ["(none)"]
    out += ["", "=== Awaiting your ruling (the tools never decide these) ==="]
    out += ruling or ["(none)"]
    out += ["", "=== Awaiting your content ==="]
    out += content or ["(none)"]
    return "\n".join(out)


def t_get_draft(args):
    pid = args.get("page", "")
    err = validate_page(pid)
    if err:
        return err
    spec = DECK / "pages" / pid / "spec.yaml"
    if not spec.exists():
        return "%s has no spec (the page has not been drafted yet)" % pid
    d = _load_yaml(spec)
    out = ["## %s (%s)" % (pid, d.get("layout"))]
    title = d.get("title") or (d.get("slots") or {}).get("title", "")
    out.append("title: %s" % title)
    for k, v in (d.get("slots") or {}).items():
        if k == "title":
            continue
        if isinstance(v, str):
            out.append("  %-12s %s" % (k, " ".join(v.split())))
        elif isinstance(v, list):
            for b in v:
                if isinstance(b, dict) and b.get("text"):
                    out.append("  %-12s [%s] %s"
                               % (k, b.get("style", ""), " ".join(b["text"].split())))
    return "\n".join(out)


def t_get_storyline_proposal(args):
    path = args.get("path") or str(DECK / "storyline.yaml")
    p = Path(path)
    if not p.is_absolute():
        p = REPO / p
    if not p.exists():
        return "file not found: %s" % p
    d = _load_yaml(p)
    out = ["storyline: %s" % p]
    lock = d.get("lock")
    out.append("lock: %s" % (("%s @ %s" % (lock.get("hash"), lock.get("at")))
                             if lock else "unlocked (proposal)"))
    out.append("")
    for pg in d.get("pages") or []:
        th = pg.get("thesis") or pg.get("content", "")
        cl = ",".join(pg.get("claims") or [])
        out.append("%2s | %-11s | %s | %-28s | %s%s"
                   % (pg.get("no"), pg.get("section"), pg.get("class"),
                      pg.get("layout"), th,
                      (" [%s]" % cl) if cl else ""))
    for w in d.get("warnings") or []:
        out.append("warn: %s" % w)
    for c in d.get("critic") or []:
        out.append("critic (%s, pages %s): %s"
                   % (c.get("kind"), c.get("pages"), c.get("note")))
    for g in d.get("gaps") or []:
        out.append("gap (%s): %s" % (g.get("section"), g.get("missing")))
    un = d.get("unused") or []
    out.append("")
    out.append("unused: %d entries (first 15 below; the full list is in the file)" % len(un))
    for x in un[:15]:
        if isinstance(x, dict):
            out.append("  %-6s %s" % (x.get("id"), (x.get("why") or "")[:100]))
    return "\n".join(out)


def _plan_context():
    """(deck path, deck type, mapping, source keys, source labels) for the
    active deck. The labels are what the footnote would print, so the plan
    can measure the footnote before anything is built."""
    import yaml as _y
    from engine.live_deck import require_active_deck
    from engine.storyline import load_deck_type
    _st, act = require_active_deck()
    deck = Path(act["path"])
    mapping = _y.safe_load((REPO / "brand/dwdg/mapping.yaml").read_text(encoding="utf-8"))
    dt = load_deck_type("rfp_response", str(REPO / "config/deck_types.yaml"))
    keys, labels = [], {}
    try:
        from engine.source_store import load_store, store_path_for_deck
        for r in load_store(store_path_for_deck(deck)):
            if r.get("key"):
                keys.append(r["key"])
                labels[r["key"]] = r.get("label") or r["key"]
    except Exception:  # noqa: BLE001 - a deck with no store yet plans fine
        keys, labels = [], {}
    return deck, dt, mapping, keys, labels


def _plan_table(pages):
    """One block per page, with nothing cut short (owner order 2026-10-08).
    The first live run showed a consultant "main_with_si": a layout name cut
    in half is a layout nobody can look up, and the candidate list is the
    column that overflows first. Column widths come from the rows themselves,
    and every long field gets a wrapped line of its own.
    """
    import textwrap
    from engine.deck_plan import as_list as _as_list
    def _w(key, head):
        return max([len(head)] + [len(str(p.get(key) or "")) for p in pages])
    w_no, w_sec, w_sh = _w("no", "#"), _w("section", "section"), _w("argument_shape", "shape")
    out = ["%-*s  %-*s  %-*s  %s" % (w_no, "#", w_sec, "section", w_sh, "shape", "series")]
    for p in pages:
        out.append("%-*s  %-*s  %-*s  %s"
                   % (w_no, p.get("no"), w_sec, p.get("section") or "",
                      w_sh, p.get("argument_shape") or "", p.get("series") or ""))
        fields = [("thesis", p.get("thesis") or "(missing)")]
        if p.get("series"):
            # the word that stands for this page in the strip above the title
            fields.append(("short_name", str(p.get("short_name") or "(none)")))
        fields += [("why_here", p.get("why_here") or "(missing)"),
                  ("layouts", ", ".join(_as_list(p.get("candidates"))) or "NONE - see the problems below"),
                  ("evidence", ", ".join(str(x) for x in _as_list(p.get("evidence"))) or "(none named)"),
                  ("sources", ", ".join(str(x) for x in _as_list(p.get("sources"))) or "(none)")]
        if _as_list(p.get("gaps")):
            fields.append(("gaps", "; ".join(str(x) for x in _as_list(p.get("gaps")))))
        for label, text in fields:
            head = "     %-10s " % (label + ":")
            out += textwrap.wrap(text, width=100, initial_indent=head,
                                 subsequent_indent=" " * len(head)) or [head.rstrip()]
    return out


def t_propose_deck_plan(args):
    """Owner order 2026-10-07: two pages or more are planned before any is
    built, and the consultant settles the plan."""
    sys.path.insert(0, str(REPO))
    from engine.deck_plan import (agent_check_text, as_list, check_plan, load_plan,
                                  plan_hash, save_plan)
    from engine.live_deck import LiveDeckRefused
    pages = args.get("pages")
    if not isinstance(pages, list) or len(pages) < 2:
        return ("REFUSED: a plan covers two pages or more; give `pages` as a list. "
                "One page needs no plan - call render_page.")
    try:
        deck, dt, mapping, keys, labels = _plan_context()
    except LiveDeckRefused as exc:
        return "REFUSED: %s" % exc
    rows = []
    for i, p in enumerate(pages, 1):
        if not isinstance(p, dict):
            return "REFUSED: every entry of `pages` is an object; entry %d is %r" % (i, type(p).__name__)
        rows.append({"no": p.get("no") or i, "section": p.get("section"),
                     "thesis": p.get("thesis"), "why_here": p.get("why_here"),
                     "argument_shape": p.get("argument_shape"), "series": p.get("series"),
                     "short_name": p.get("short_name"),
                     "evidence": as_list(p.get("evidence")),
                     "sources": as_list(p.get("sources")),
                     "gaps": as_list(p.get("gaps"))})
    verdict = check_plan(rows, dt, mapping, keys, source_labels=labels)
    doc = {"deck": str(deck), "confirmed": False, "hash": plan_hash(rows), "pages": rows}
    old = load_plan(deck)
    if old and old.get("confirmed"):
        doc["replaces_confirmed_hash"] = old.get("hash")
    save_plan(deck, doc)
    out = ["deck plan for %s: %d page(s). NOT CONFIRMED." % (deck.name, len(rows)), ""]
    out += _plan_table(rows)
    out.append("")
    if verdict["problems"]:
        out.append("PROBLEMS (the plan cannot be confirmed until these are answered):")
        out += ["  - " + x for x in verdict["problems"]]
    else:
        out.append("problems: none")
    out.append("")
    if verdict["warnings"]:
        out.append("warnings (show them to the consultant, they decide):")
        out += ["  - " + x for x in verdict["warnings"]]
    else:
        out.append("warnings: none")
    out += ["", agent_check_text(), "",
            "plan hash %s. Show this table, the problems, the warnings and your own judgement lines to "
            "the consultant AND STOP. When they say yes, call confirm_deck_plan with their words. "
            "Until then render_page refuses the pages in this plan; afterwards it builds them one "
            "at a time, each call carrying that page's number in plan_page." % doc["hash"]]
    return "\n".join(out)


def t_confirm_deck_plan(args):
    """The consultant's own words, recorded. Nothing confirms itself."""
    sys.path.insert(0, str(REPO))
    from engine.deck_plan import load_plan, plan_hash, save_plan
    from engine.live_deck import LiveDeckRefused
    said = str(args.get("consultant_said") or "").strip()
    if len(said) < 4:
        return ("REFUSED: confirm_deck_plan needs `consultant_said`: what the consultant actually "
                "wrote when they agreed, copied word for word. Do not call this tool until they "
                "have said yes in their own words.")
    try:
        deck, _dt, _m, _k, _l = _plan_context()
    except LiveDeckRefused as exc:
        return "REFUSED: %s" % exc
    doc = load_plan(deck)
    if not doc:
        return "REFUSED: %s has no plan yet; propose_deck_plan first." % deck.name
    want = args.get("plan_hash")
    now = plan_hash(doc.get("pages") or [])
    if want and str(want) != now:
        return ("REFUSED: the plan changed since you showed it (hash %s, you passed %s). "
                "Show the current plan to the consultant again." % (now, want))
    # which already-built pages the strip has gone stale on (owner order
    # 2026-10-12): a page of a series carries the whole set above its title,
    # so adding a page to that series, dropping one, or renaming a short name
    # makes every OTHER page of it wrong until it is rendered again.
    _before, _after = {}, {}
    for _p in (doc.get("confirmed_pages") or []):
        if _p.get("series"):
            _before.setdefault(str(_p["series"]), []).append(str(_p.get("short_name") or ""))
    for _p in (doc.get("pages") or []):
        if _p.get("series"):
            _after.setdefault(str(_p["series"]), []).append(str(_p.get("short_name") or ""))
    _moved = sorted(k for k in _after if k in _before and _before[k] != _after[k])
    _stale = []
    if _moved:
        try:
            from engine.live_deck import load_state
            for _i, _rec in enumerate(((load_state() or {}).get("active") or {}).get("pages") or [], 1):
                if _rec and str(_rec.get("series") or "") in _moved:
                    _stale.append(_i)
        except Exception:  # noqa: BLE001 - reporting never blocks a confirmation
            _stale = []
    _tail = ""
    if _moved:
        _tail = ("\n\nTHE SERIES STRIP HAS CHANGED on %s. Every page already in the deck that belongs to "
                 "%s carries the old set above its title and is now wrong.%s Render each of them again "
                 "with render_page (replace: N) and its own plan_page, and tell the consultant you are "
                 "doing it."
                 % (", ".join(repr(x) for x in _moved),
                    "it" if len(_moved) == 1 else "one of them",
                    (" In this deck that is slide(s) %s." % ", ".join(str(x) for x in _stale)) if _stale
                    else " No page of it is in the deck yet, so nothing needs redoing."))
    doc["confirmed"] = True
    doc["confirmed_by_words"] = said
    doc["hash"] = now
    doc["confirmed_pages"] = [dict(_p) for _p in (doc.get("pages") or [])]
    save_plan(deck, doc)
    return ("deck plan for %s CONFIRMED at hash %s.\nconsultant said: %s\n\n"
            "render_page may now build the pages in this plan, one call per page, each carrying that "
            "page's number in plan_page. Each page takes its series and its "
            "thesis from the plan, and its layout must be one of that page's candidates. To change "
            "anything - a thesis, a shape, a page added or dropped - call propose_deck_plan again "
            "and have the consultant confirm the new plan." % (deck.name, now, said)) + _tail


def t_deck_qa(args):
    """Owner order 2026-09-16: the deliverable QA on the ACTIVE deck (the
    file as it stands on disk), the same eight checks replace and append
    run; refused when no deck is active."""
    sys.path.insert(0, str(REPO))
    from engine.live_deck import load_state, prune_state, save_state
    from engine.assemble_standalone import deck_qa
    from engine.verify_stamp import package_structure_violations
    st = load_state()
    prune_state(st)
    act = st.get("active")
    if not act or not Path(act.get("path", "")).exists():
        return ("REFUSED: no active deck. deck_qa runs the deliverable checks on the active deck; start_deck creates one, "
                "open_deck makes an existing deck active (a deck name on the Desktop, a .pptx path, or a deck directory under build).")
    deck = Path(act["path"])
    recs = []
    for p in act.get("pages") or []:
        man = {}
        if p and p.get("manifest") and Path(p["manifest"]).exists():
            try:
                man = json.loads(Path(p["manifest"]).read_text(encoding="utf-8"))
            except ValueError:
                man = {}
        recs.append({"name": (p or {}).get("name") or "?", "final": Path((p or {}).get("final") or deck), "layout": (p or {}).get("layout") or "unknown",
                     "manifest": man, "note": None})
    from pptx import Presentation
    n = len(Presentation(str(deck)).slides)
    while len(recs) < n:
        recs.append({"name": "slide %d" % (len(recs) + 1), "final": deck, "layout": "unknown", "manifest": {}, "note": None})
    recs = recs[:n]
    lines, failed = deck_qa(deck, recs, lambda *a, **k: None)
    g0 = package_structure_violations(str(deck))
    out = ["deck_qa -> %s (%d slide(s), the file as saved on disk): %s" % (deck, n, "FAIL" if (failed or g0) else "PASS")]
    if g0:
        out.append("  package structure (gate 0): FAIL: " + "; ".join(g0))
    out += ["  " + ln for ln in lines]
    out.append("pages: " + ", ".join("%d. %s" % (i, r["name"]) for i, r in enumerate(recs, 1)))
    # sources nobody has opened (owner order 2026-10-09): one list for the
    # whole deck, so the consultant can check them in one sitting instead of
    # meeting them a page at a time
    try:
        from engine.source_store import is_verified as _iv, load_store, store_path_for_deck
        _recs = load_store(store_path_for_deck(deck))
        _nv = [r.get("key") for r in _recs if r.get("kind") == "url" and not _iv(r)]
        if _nv:
            out.append("")
            out.append("sources not checked yet (%d of %d url sources in this deck's store): %s"
                       % (len(_nv), sum(1 for r in _recs if r.get("kind") == "url"), ", ".join(_nv)))
            out.append("Each one warns source-unverified on every page that cites it, and BLOCKS a page meant "
                       "for a client. Ask the consultant to open them and tell you which ones they checked, "
                       "then record their answer with verify_sources.")
        elif _recs:
            out.append("")
            out.append("every url source in this deck's store has been checked by the consultant.")
    except Exception as _exc:  # noqa: BLE001 - a deck with no store still gets its QA
        out.append("")
        out.append("source store not read (%s): verification state unknown" % type(_exc).__name__)
    return "\n".join(out)

def t_finish_list(args):
    fdoc = REPO / "docs" / "DECK_FINISH_STEPS.md"
    if not fdoc.exists():
        return "no finish-list file"
    text = fdoc.read_text(encoding="utf-8", errors="replace")
    idx = text.rfind("# FINAL manual-finish pass")
    section = text[idx:] if idx >= 0 else text[-4000:]
    hf = state().get("hand_finished")
    head = ""
    if hf:
        head = ("hand_finished stamp: %s completed by %s (%s)\n\n"
                % ("; ".join(hf.get("items") or []), hf.get("by"), hf.get("date")))
    return head + section


# ---------------------------------------------------------------- write tools
def t_build_page(args):
    pid = args.get("page", "")
    err = validate_page(pid)
    if err:
        return err
    st = state()
    row = (st.get("pages") or {}).get(pid) or {}
    if row.get("status") == "draft_pending":
        return ("refused: %s is a draft awaiting confirmation. %s" % (pid, RULING_WHY["confirm_draft"]))
    rc, o = run_cli(["engine/build_deck.py", "--deck", str(DECK), "--page", pid])
    new = (state().get("pages") or {}).get(pid) or {}
    out = ["build_page %s -> status %s%s" % (pid, new.get("status"),
           (" / " + code_line(new.get("code"))) if new.get("code") else "")]
    if new.get("status") != "qa_pass":
        hits = block_lines(o, limit=12)
        if hits:
            out.append("")
            out.append("block text from this run (command output):")
            out.extend(hits)
        out.append("")
        out.append(last_block_reason(pid, new))
        tail = [ln for ln in o.splitlines() if ln.strip()][-8:]
        out.append("")
        out.append("tail of the command output:")
        out.extend("  " + ln for ln in tail)
    return "\n".join(out)


def t_build_resume(args):
    rc, o = run_cli(["engine/build_deck.py", "--deck", str(DECK), "--resume"])
    rows, st = page_rows()
    bad = [r for r in rows if r["status"] not in ("qa_pass",)]
    out = ["build_resume done; %d page(s) not green:" % len(bad)]
    for r in bad:
        out.append("  %-36s %-14s %s" % (r["page"], r["status"],
                                         code_line(r["code"]) or ""))
    hits = block_lines(o, limit=24)
    if hits:
        out.append("")
        out.append("block text from this run (command output; in-process gates appear only here):")
        out.extend(hits)
    return "\n".join(out)


def t_confirm_draft(args):
    pid = args.get("page", "")
    err = validate_page(pid)
    if err:
        return err
    row = (state().get("pages") or {}).get(pid) or {}
    if row.get("status") != "draft_pending":
        return ("refused: %s is in state %s, not a pending draft. Confirmation "
                "applies only to draft_pending pages." % (pid, row.get("status")))
    rc, o = run_cli(["engine/build_deck.py", "--deck", str(DECK),
                     "--confirm-drafts", "--page", pid], timeout=300)
    rc2, o2 = run_cli(["engine/build_deck.py", "--deck", str(DECK),
                       "--page", pid])
    new = (state().get("pages") or {}).get(pid) or {}
    out = ["confirm_draft %s: confirmed and built -> %s%s"
           % (pid, new.get("status"),
              (" / " + code_line(new.get("code"))) if new.get("code") else "")]
    if new.get("status") != "qa_pass":
        hits = block_lines(o2, limit=12)
        if hits:
            out.append("block text from this run (command output):")
            out.extend(hits)
        out.append(last_block_reason(pid, new))
    return "\n".join(out)


def t_assemble(args):
    skip = args.get("skip") or []
    if isinstance(skip, str):
        skip = [s.strip() for s in skip.split(",") if s.strip()]
    for pid in skip:
        err = validate_page(pid)
        if err:
            return err
    overwrite = bool(args.get("overwrite_hand_finish"))
    hf = state().get("hand_finished")
    if hf and not overwrite:
        return ("refused: the deliverable carries a hand-finished stamp (%s on %s: %s).\n%s"
                % (hf.get("by"), hf.get("date"),
                   "; ".join(hf.get("items") or []),
                   RULING_WHY["assemble_hand_finished"]))
    cmd = ["engine/build_deck.py", "--deck", str(DECK)]
    if skip:
        cmd += ["--assemble-skip", ",".join(skip)]
    if overwrite:
        cmd += ["--overwrite-hand-finish"]
    rc, o = run_cli(cmd)
    keep = [ln for ln in o.splitlines() if re.search(
        r"assembled|REFUSED|page-number|zwsp|deliverable|SKIPPED|note: layout|FAIL", ln)]
    out = list(keep) or o.splitlines()[-10:]
    if overwrite and hf:
        out.append("")
        out.append("reminder: the hand-finished stamp was overwritten; the manual items "
                   "on the finish list (%s) must be redone, and the terminal side "
                   "re-stamps once they are."
                   % "; ".join(hf.get("items") or []))
    return "\n".join(out)


def _slug(text, n=6):
    words = re.findall(r"[A-Za-z0-9]+", str(text or ""))[:n]
    return "-".join(w.lower() for w in words)


def page_dir_for(parsed, out_dir_arg=None, root=None):
    """Owner ruling 2026-09-13: a render never overwrites a page directory.
    Name = the page_intent's page field, else a slug of the conclusion's
    first six words; an existing name takes -2, -3, ... Returns (dir, page)
    where page is the directory's own name (the file stem follows it)."""
    root = Path(root) if root else REPO / "build" / "standalone"
    if out_dir_arg:
        base = Path(out_dir_arg)
        if not base.is_absolute():
            base = REPO / base
    else:
        name = re.sub(r"[^A-Za-z0-9_\-]+", "-", str(parsed.get("page") or "")).strip("-_") \
            or _slug(parsed.get("conclusion")) or "page"
        base = root / name
    out_dir = base
    n = 2
    while out_dir.exists():
        out_dir = base.parent / ("%s-%d" % (base.name, n))
        n += 1
    return out_dir, re.sub(r"[^A-Za-z0-9_\-]+", "-", out_dir.name)


_AUDIT_TAG = "[audit-class, standalone: reported, not blocked]"


# What a consultant can DO about each gate, one sentence each. Unknown rules
# fall back to the gate's own message, so a new gate is never silent here.
AUDIT_ADVICE = {
    "source-unverified": "the URL came from the research record and nobody has opened it. Ask the "
                         "consultant to check these pages in a browser and record it with "
                         "verify_sources; a client page is BLOCKED until they do.",
    "tier-unknown": "the source carries no tier, so nothing can judge how far the page may lean on "
                    "it. Ask the consultant what tier it is and set it with update_source.",
    "tier-too-low": "a T3 or T4 source is carrying a client page. Ask the consultant for a stronger "
                    "source, or for a decision to keep this one.",
    "do-not-cite": "the deck settings ban this source. Ask the consultant for another one, or to "
                   "lift the ban with update_deck_settings.",
    "mandatory-note-missing": "a claim on this page owes the reader a qualification and the footnote "
                              "does not carry it. Put it in the page's notes.",
    "insight-without-reference": "a rail entry states something the page's data does not carry. Give "
                                 "it a source, or say it reads the chart.",
    "scope-conflict": "two claims on the page cover different perimeters. Tell the consultant which "
                      "one the page means.",
    "run-context": "this page was built outside a deck, so the deck-layer checks did not run. Normal "
                   "for a single page; nothing for the consultant to do.",
    "tbv-client": "a to-be-verified figure is on a page marked for a client. Ask the consultant to "
                  "confirm the figure or take it off.",
    "rail-restates-chart": "the rail repeats figures the chart already shows. Offer the consultant a "
                           "rail that says what the chart cannot.",
}
AUDIT_MAX_CHARS = 1800


def _audit_subjects(messages):
    """The source keys or slots a group of warnings is about, deduplicated.
    Every audit gate names its subject in single quotes; a gate that names
    none falls back to the slot it reported against."""
    out = []
    for msg in messages:
        hits = re.findall(r"'([^']{1,80})'", msg)
        for h in hits:
            if h not in out:
                out.append(h)
    return out


def audit_report(lines):
    """Every audit-class warning the page raised, by gate, with what the
    consultant can do about it (owner order 2026-10-09).

    This used to be a count and nothing else: 'audit-class warnings: 4
    (source-unverified 4)', with the text only in build.log, which the agent
    in Claude Desktop cannot read. A consultant was therefore never told
    WHICH sources were unverified, and the one person who could act on it
    never heard about it.
    """
    from collections import OrderedDict
    groups = OrderedDict()
    for ln in lines:
        if _AUDIT_TAG not in ln:
            continue
        m = re.match(r"^\s*WARN\s+\[([A-Za-z0-9_\-]+)\]\s*(.*)$", ln)
        rule = m.group(1) if m else "other"
        msg = (m.group(2) if m else ln).replace(_AUDIT_TAG, "").strip()
        groups.setdefault(rule, []).append(msg)
    n = sum(len(v) for v in groups.values())
    if not n:
        return ["audit-class warnings: 0"]
    head = "audit-class warnings: %d (%s)" % (
        n, ", ".join("%s %d" % (k, len(v)) for k, v in groups.items()))
    out, used, dropped = [head], len(head), 0
    for rule, msgs in groups.items():
        subjects = _audit_subjects(msgs)
        line = "  %s (%d)%s" % (rule, len(msgs),
                                ": " + ", ".join(subjects) if subjects else "")
        advice = AUDIT_ADVICE.get(rule) or (msgs[0][:200] if msgs else "")
        block = line + "\n      " + advice
        if used + len(block) > AUDIT_MAX_CHARS:
            dropped += len(msgs)
            continue
        out.append(block)
        used += len(block)
    if dropped:
        out.append("  %d more warning(s) did not fit here; the full text of every one is in build.log"
                   % dropped)
    out.append("  Tell the consultant about every warning above that asks for a decision. They are the "
               "only person who can answer them, and a warning nobody repeats is a warning nobody acts on.")
    return out


def audit_summary(lines):
    """The one-line count, kept for callers that only want the tally."""
    return audit_report(lines)[0]


def image_block(png_path, max_side=1600):
    """An MCP image content block from a PNG, scaled so the long side is at
    most max_side (the scaled copy lands beside the original as
    <stem>.preview1600.png; the original is untouched). Returns
    (block, note) or (None, reason)."""
    import base64
    try:
        from PIL import Image
    except ImportError:
        return None, "preview image not attached (Pillow missing)"
    src = Path(png_path)
    if not src.exists():
        return None, "preview image not attached (%s missing)" % src.name
    with Image.open(src) as im:
        w, h = im.size
        scale = min(1.0, float(max_side) / max(w, h))
        if scale < 1.0:
            im = im.resize((max(1, int(w * scale)), max(1, int(h * scale))))
        dst = src.with_name(src.stem + ".preview1600.png")
        im.save(dst, format="PNG", optimize=True)
        sw, sh = im.size
    data = dst.read_bytes()
    return ({"type": "image", "data": base64.b64encode(data).decode("ascii"), "mimeType": "image/png"},
            "preview image attached: %s, %dx%d px, %d KB" % (dst.name, sw, sh, len(data) // 1024))


OPENED_STATE = REPO / "build" / "pp_io" / "tool_opened.json"


def open_in_powerpoint(path, tool):
    """Open a finished file in PowerPoint and remember WHICH document the
    tool opened, by name and full path (never by window index). Returns a
    line for the return text."""
    sys.path.insert(0, str(REPO))
    from engine.fill_chart import BUNDLE_ID, _osascript
    path = Path(path).resolve()
    script = ('tell application id "%s"\n    open POSIX file "%s"\n    delay 2\n'
              '    set theDoc to presentation "%s"\n    return (name of theDoc) & "|" & (full name of theDoc)\nend tell'
              % (BUNDLE_ID, path, path.name))
    ok, out = _osascript(script, timeout=120)
    if not ok or "|" not in out:
        return "open in PowerPoint: FAILED (%s)" % (out.strip()[:160] or "no answer")
    name, full = out.strip().split("|", 1)
    # opened because the consultant asked: class consultant, stays open (owner ruling 2026-09-14)
    from engine.pp_session import remember
    remember(name, path, tool, keep=True)
    return "opened in PowerPoint: %s (remembered by name and path in %s, kept open for you)" % (name, OPENED_STATE.relative_to(REPO))


def tool_opened_documents():
    try:
        return json.loads(OPENED_STATE.read_text(encoding="utf-8")) if OPENED_STATE.exists() else []
    except ValueError:
        return []


def _live_lines(fn, *a, **kw):
    """Run a live_deck act, collecting its log lines; a refusal becomes text."""
    sys.path.insert(0, str(REPO))
    from engine.live_deck import LiveDeckRefused
    lines = []
    try:
        res = fn(*a, log=lines.append, **kw)
    except LiveDeckRefused as exc:
        return None, lines, "REFUSED: %s" % exc
    return res, lines, None


def t_start_deck(args):
    """Owner ruling 2026-09-13: a new live deck, open in PowerPoint, active."""
    from engine.live_deck import start_deck
    deck = str(args.get("deck_name") or "").strip()
    if not deck:
        return "deck_name is required: letters, digits, underscore or hyphen; the deck lands on the Desktop as <deck_name>.pptx (or in out_dir)"
    out_dir = str(args.get("out_dir") or "").strip() or None
    res, lines, refused = _live_lines(start_deck, deck, out_dir)
    if refused:
        return refused + "\nnothing was written."
    text = "\n".join(["start_deck -> %s (0 pages; one blank placeholder slide, replaced by the first append)" % res["path"],
                       "active deck: %s (%s in PowerPoint; recorded by name and path)" % (res["name"], res["how"]),
                       _settings_summary(res["path"])] + lines)
    from engine.live_deck import DECK_HOME
    if Path(res["path"]).parent.resolve() not in (DECK_HOME.resolve(), (REPO / "build" / "pp_io").resolve()) \
            and not str(Path(res["path"]).resolve()).startswith(str(REPO / "build" / "pp_io")):
        text += ("\nnote: the first time a deck is saved into this directory PowerPoint may ask once for file access; "
                 "click Select to allow (measured 2026-09-16: the Desktop asks nothing)")
    title = str(args.get("title") or "").strip()
    if not title:
        return text + "\nnext: render_page with append: true adds each page to the end of this deck (a cover unit first, if you want one)"
    # owner ruling 2026-09-14: the cover page straight from start_deck's fields
    cover = {"page": "%s_cover" % deck, "units": [{"id": "cover", "kind": "cover", "title": title}]}
    for k in ("subtitle", "date", "client"):
        if str(args.get(k) or "").strip():
            cover["units"][0][k] = str(args[k]).strip()
    import yaml as _yaml
    res2 = t_render_page({"page_intent": _yaml.safe_dump(cover, sort_keys=False, allow_unicode=True), "append": True})
    text2, images = (res2 if isinstance(res2, tuple) else (res2, []))
    text += "\ncover page:\n" + "\n".join("  " + ln for ln in text2.splitlines())
    text += "\nnext: render_page with append: true adds each page; give each page a section and call refresh_toc for the table of contents"
    return (text, images) if images else text


def t_open_deck(args):
    """Owner ruling 2026-09-13: an existing standalone deck becomes the active deck."""
    from engine.live_deck import open_deck
    target = str(args.get("deck_name") or args.get("path") or "").strip()
    res, lines, refused = _live_lines(open_deck, target)
    if refused:
        return refused
    out = ["open_deck -> %s (%d pages; %s in PowerPoint)" % (res["path"], res["pages"], res["how"]),
           "active deck: %s (recorded by name and path)" % res["name"],
           _settings_summary(res["path"])]
    for i, lay in enumerate(res["layouts"], 1):
        rec = res["records"][i - 1] if i - 1 < len(res["records"]) else None
        out.append("  %d. %-40s %s" % (i, (rec or {}).get("name") or "(page not rendered by this tool)", lay))
    from engine.live_deck import DECK_HOME
    if not str(res["path"]).startswith(str(REPO / "build")) and Path(res["path"]).parent.resolve() != DECK_HOME.resolve():
        out.append("note: this deck is outside the Desktop and build; the first save in place may ask PowerPoint for file access to its directory once, click Select to allow")
    out.append("next: render_page with append: true adds each page to the end of this deck")
    return "\n".join(out)


# ---------------------------------------------------------------- deck source store (owner order 2026-09-17)
def _store_or_refusal():
    """(path, records, None) for the active deck's store, else (None, None, refusal text)."""
    sys.path.insert(0, str(REPO))
    from engine.source_store import active_store_path, load_store
    p = active_store_path()
    if p is None:
        return None, None, ("REFUSED: no active deck, so there is no deck to keep sources with. "
                            "Call start_deck (a new deck) or open_deck (an existing one) first.")
    try:
        return p, load_store(p), None
    except Exception as exc:  # noqa: BLE001 - a broken store is reported in words
        return p, None, "REFUSED: the deck source store %s cannot be read: %s: %s" % (p, type(exc).__name__, exc)


def _source_line(r):
    from engine.source_store import is_verified as _iv
    return "%-4s %-9s %-22s %-24s kind %-8s %s%s%s" % (
        r.get("tier", "UNKNOWN"),
        ("verified" if _iv(r) else "unchecked"),
        r.get("key", ""), (r.get("label") or "")[:24], r.get("kind", ""),
        ("| " + str(r.get("what"))[:80]) if r.get("what") else "",
        (" | as of " + str(r.get("as_of"))) if r.get("as_of") else "",
        (" | " + str(r.get("url"))) if r.get("url") else "")


def t_save_source(args):
    """Add one source record to the active deck's store (replacing a record
    with the same key). Nothing else is written."""
    from engine.source_store import FIELDS, validate_record, clean_record, upsert, save_store
    path, records, refusal = _store_or_refusal()
    if refusal:
        return refusal
    rec = {k: args.get(k) for k in FIELDS if args.get(k) not in (None, "")}
    # banned sources (deck settings, owner order 2026-09-17): a paid or
    # otherwise forbidden source never enters the store
    from engine.deck_settings import active_settings_path as _asp2, banned_match, load_settings as _lds2
    try:
        _sp2 = _asp2()
        _banned = ((_lds2(_sp2) or {}).get("banned_sources") or []) if _sp2 else []
    except Exception:  # noqa: BLE001
        _banned = []
    _hit = banned_match(_banned, rec.get("label"), rec.get("url"), rec.get("what"))
    if _hit:
        return ("REFUSED: %r is on this deck's banned source list (deck settings, banned_sources), matched by %r. "
                "Find the figure in a source the deck allows, or ask the consultant to lift the ban with "
                "update_deck_settings unban_source.\nnothing was saved." % (rec.get("label") or rec.get("url"), _hit))
    problems = validate_record(rec)
    if problems:
        return "REFUSED: the source record is not complete:\n- " + "\n- ".join(problems) + "\nnothing was saved."
    rec = clean_record(rec)
    records, existed = upsert(records, rec)
    save_store(path, records)
    return "\n".join(["%s source %r in %s (%d record(s) now)" % ("replaced" if existed else "saved", rec["key"], path, len(records)),
                      _source_line(rec),
                      "cite it in a page_intent as source: %s on the unit; a number token {name} under that unit prints the value with this source's marker and tier %s." % (rec["key"], rec["tier"])])


def t_list_sources(args):
    path, records, refusal = _store_or_refusal()
    if refusal:
        return refusal
    if not records:
        return "deck source store %s: empty (save_source adds a record)" % path
    from engine.source_store import is_verified as _iv95
    _nv = [r for r in records if not _iv95(r)]
    out = ["deck source store %s: %d record(s), %d verified, %d not checked yet"
           % (path, len(records), len(records) - len(_nv), len(_nv)),
           "tier checked   key                    label                    kind     what | as of | url"]
    for r in sorted(records, key=lambda r: (r.get("tier", "UNKNOWN"), r.get("key", ""))):
        out.append(_source_line(r))
        if r.get("evidence"):
            out.append("     evidence: %s" % str(r["evidence"])[:200])
        if r.get("verified_at"):
            out.append("     verified %s, consultant said: %s" % (r["verified_at"], str(r.get("verified_by_words"))[:120]))
    if _nv:
        out.append("")
        out.append("NOT CHECKED YET (%d): %s" % (len(_nv), ", ".join(r.get("key", "") for r in _nv)))
        out.append("A url nobody has opened carries a source-unverified warning on every page that cites it, "
                   "and BLOCKS a client page. When the consultant tells you they have checked some of them, "
                   "record it with verify_sources, in their words.")
    return "\n".join(out)


def t_verify_sources(args):
    """Owner order 2026-10-09: record that a PERSON opened these sources.

    A separate tool rather than a field on update_source, for the same
    reason confirm_deck_plan is separate from propose_deck_plan: it is not
    an edit to a record, it is an attestation by somebody who is not in this
    conversation, and it needs their words on it. A field would be set by
    whoever was writing the record at the time, which is the agent.
    """
    from datetime import datetime
    from engine.source_store import clean_record, save_store, upsert
    path, records, refusal = _store_or_refusal()
    if refusal:
        return refusal
    keys = args.get("keys")
    if isinstance(keys, str):
        keys = [keys]
    keys = [str(k).strip() for k in (keys or []) if str(k).strip()]
    said = str(args.get("consultant_said") or "").strip()
    if not keys:
        return ("REFUSED: verify_sources needs `keys`: the source keys the consultant told you they "
                "checked.\nnothing was changed.")
    if len(said) < 10:
        return ("REFUSED: verify_sources needs `consultant_said`: what the consultant actually wrote "
                "when they said they had opened these sources, copied word for word. You may not "
                "record a verification because YOU read the source; only a person checking it counts."
                "\nnothing was changed.")
    have = {r.get("key"): r for r in records}
    missing = [k for k in keys if k not in have]
    if missing:
        return ("REFUSED: %s is not in %s (list_sources shows the keys).\nnothing was changed."
                % (", ".join(missing), path))
    # The consultant has to have named what they checked. A blanket phrase
    # covers the lot; otherwise each key must appear in their words, by key
    # or by label, so the agent cannot quietly widen what was said.
    # "both" is NOT a blanket: it means the two they just named, and taking
    # it as one let a third source through on the first run of this code.
    low = said.lower()
    blanket = any(w in low for w in (" all ", "all of", "all the", "every ", "the lot", "each of"))
    if not blanket:
        unnamed = []
        for k in keys:
            label = str(have[k].get("label") or "")
            tokens = [k.lower()] + [t.lower() for t in label.split() if len(t) > 3]
            if not any(t in low for t in tokens):
                unnamed.append(k)
        if unnamed:
            return ("REFUSED: the consultant's words do not name %s. Record only what they actually "
                    "said they checked, or ask them about the rest.\nwhat they said: %s"
                    "\nnothing was changed." % (", ".join(unnamed), said))
    now = datetime.now().isoformat(timespec="seconds")
    for k in keys:
        rec = dict(have[k])
        rec["verified_at"] = now
        rec["verified_by_words"] = said
        records, _ = upsert(records, clean_record(rec))
    save_store(path, records)
    from engine.source_store import is_verified as _iv
    left = [r.get("key") for r in records if not _iv(r)]
    out = ["verified %d source(s) in %s: %s" % (len(keys), path, ", ".join(keys)),
           "consultant said: %s" % said,
           "recorded at %s" % now,
           "A url with this on it counts as url-verified, so the source-unverified warning goes and a "
           "client page is no longer blocked by it."]
    out.append("still not checked (%d): %s" % (len(left), ", ".join(left)) if left
               else "every source in this deck's store is now verified.")
    out.append("Pages already rendered keep their old gate result until they are rendered again "
               "(render_page with replace: N).")
    return "\n".join(out)


def t_update_source(args):
    """Change fields of one existing record; the key names it. There is no
    delete: a cited source removed would leave dangling tokens on the pages,
    so a wrong record is corrected here instead."""
    from engine.source_store import FIELDS, validate_record, clean_record, upsert, save_store
    path, records, refusal = _store_or_refusal()
    if refusal:
        return refusal
    key = str(args.get("key") or "").strip()
    cur = next((r for r in records if r.get("key") == key), None)
    if cur is None:
        return "REFUSED: no source %r in %s (list_sources shows the keys); save_source adds a new one.\nnothing was changed." % (key, path)
    if any(k in args for k in ("verified_at", "verified_by_words")):
        return ("REFUSED: verification is not an ordinary field. It records that a PERSON opened the "
                "source and said it carries what the page claims, so it is written only by "
                "verify_sources, with the consultant's own words.\nnothing was changed.")
    changes = {k: v for k, v in args.items() if k in FIELDS and k != "key" and v is not None
               and k not in ("verified_at", "verified_by_words")}
    if not changes:
        return "REFUSED: no field to change for %r (fields: %s).\nnothing was changed." % (key, ", ".join(f for f in FIELDS if f != "key"))
    new = dict(cur)
    for k, v in changes.items():
        if v == "":
            new.pop(k, None)
        else:
            new[k] = v
    problems = validate_record(new)
    if problems:
        return "REFUSED: the record would not be complete after the change:\n- " + "\n- ".join(problems) + "\nnothing was changed."
    new = clean_record(new)
    records, _ = upsert(records, new)
    save_store(path, records)
    return "\n".join(["updated source %r in %s: %s" % (key, path, ", ".join("%s: %r -> %r" % (k, cur.get(k), new.get(k)) for k in changes)),
                      _source_line(new),
                      "pages already rendered keep their old footnote until they are rendered again (render_page with replace: N)."])


# ------------------------------------------------- deck map and deck settings
def _settings_summary(deck_path):
    """The deck's settings in one line, for the deck-opening tools."""
    sys.path.insert(0, str(REPO))
    try:
        from engine.deck_settings import load_settings, settings_path_for_deck, summary_line
        s = load_settings(settings_path_for_deck(deck_path))
    except Exception as exc:  # noqa: BLE001 - never block opening a deck
        return "deck settings: unreadable (%s)" % type(exc).__name__
    return summary_line(s) + (" - call get_deck_settings and obey them" if any(s.get(k) for k in s) else
                              " - update_deck_settings records this deck's own rules")


def _settings_or_refusal():
    """(path, settings, None) for the active deck, else (None, None, refusal)."""
    sys.path.insert(0, str(REPO))
    from engine.deck_settings import active_settings_path, load_settings
    p = active_settings_path()
    if p is None:
        return None, None, ("REFUSED: no active deck, so there are no deck settings. "
                            "Call start_deck (a new deck) or open_deck (an existing one) first.")
    try:
        return p, load_settings(p), None
    except Exception as exc:  # noqa: BLE001 - a broken file is reported in words
        return p, None, "REFUSED: the deck settings %s cannot be read: %s: %s" % (p, type(exc).__name__, exc)


def _page_intent_facts(page_dir):
    """(source keys, n/a and pending marks) read off a built page's directory."""
    import yaml as _y
    keys, marks = [], []
    src = page_dir / "claims" / "sources.yaml"
    if src.exists():
        try:
            keys = [str(x.get("key")) for x in (_y.safe_load(src.read_text(encoding="utf-8")) or []) if x.get("key")]
        except Exception:  # noqa: BLE001
            keys = []
    intent = page_dir / "page_intent.yaml"
    if intent.exists():
        try:
            doc = _y.safe_load(intent.read_text(encoding="utf-8")) or {}
        except Exception:  # noqa: BLE001
            doc = {}
        n_na = 0
        for unit in doc.get("units") or []:
            for row in (unit.get("cells") or []):
                for cell in (row if isinstance(row, list) else []):
                    for frag in (cell if isinstance(cell, list) else [cell]):
                        if str(frag).strip().lower() in ("n/a", "na", "not available"):
                            n_na += 1
            for word in (unit.get("words") or []) if isinstance(unit.get("words"), list) else []:
                if isinstance(word, str) and str(word).strip().lower() in ("n/a", "na"):
                    n_na += 1
            for nid, num in (unit.get("numbers") or {}).items():
                text = "%s %s" % (num.get("words") or "", num.get("value"))
                if any(w in text.lower() for w in ("pending", "to be confirmed", "to confirm", "n/a")):
                    marks.append("%s pending" % nid)
        if n_na:
            marks.insert(0, "%d n/a" % n_na)
    return keys, marks


def t_deck_map(args):
    """One line per SLIDE of the active deck: what it is, what it cites, what
    is still marked n/a, and whether this tool built it."""
    sys.path.insert(0, str(REPO))
    from engine.live_deck import LiveDeckRefused, page_map, require_active_deck
    from engine.deck_settings import load_settings, settings_path_for_deck, summary_line
    try:
        _st, act = require_active_deck()
    except LiveDeckRefused as exc:
        return "REFUSED: %s" % exc
    deck = Path(act["path"])
    rows = page_map(deck, act.get("pages"))
    try:
        settings = load_settings(settings_path_for_deck(deck))
    except Exception:  # noqa: BLE001 - the map does not depend on the settings
        settings = {"locked_pages": []}
    locked = set(settings.get("locked_pages") or [])
    built = sum(1 for _n, hit, _fp in rows if hit)
    out = ["deck_map %s (%s): %d slide(s), %d built by this tool, %d added by hand"
           % (act.get("deck_name"), deck, len(rows), built, len(rows) - built),
           summary_line(settings),
           "%-3s %-5s %-5s %-28s %-34s %-12s %s" % ("#", "built", "lock", "layout", "sources", "n/a", "title")]
    for n, hit, fp in rows:
        title = (fp["texts"].get("slot_title") or fp["texts"].get("slot_statement") or "").replace("\n", " ").strip()
        lock = "LOCK" if n in locked else ""
        if hit is None:
            out.append("%-3d %-5s %-5s %-28s %-34s %-12s %s" % (n, "hand", lock, "hand-added", "-", "-", title[:80]))
            continue
        page_dir = Path(hit.get("final") or "").parent
        keys, marks = _page_intent_facts(page_dir)
        # keys are cut at a key boundary, never mid-key: a half key is a
        # key the agent cannot cite
        fit, width = [], 34
        for k in keys:
            if len(", ".join(fit + [k])) + (6 if len(keys) > len(fit) + 1 else 0) > width:
                break
            fit.append(k)
        shown = ", ".join(fit) + (" +%d" % (len(keys) - len(fit)) if len(fit) < len(keys) else "")
        out.append("%-3d %-5s %-5s %-28s %-34s %-12s %s"
                   % (n, "tool", lock, str(hit.get("layout"))[:28], (shown or "-"), (", ".join(marks) or "-")[:12], title[:80]))
    out.append("hand-added: this deck's state has no record and no page_intent for it - only the title above is known. "
               "A tool page can be re-rendered with render_page (replace: N); a hand-added page cannot.")
    return "\n".join(out)


def t_get_deck_settings(args):
    from engine.deck_settings import render
    path, settings, refusal = _settings_or_refusal()
    if refusal:
        return refusal
    return "\n".join(render(settings, path))


def t_update_deck_settings(args):
    """Change one deck's settings; only the fields given are touched."""
    from engine.deck_settings import load_settings, render, save_settings
    path, settings, refusal = _settings_or_refusal()
    if refusal:
        return refusal

    def _as_list(v):
        if v is None:
            return []
        if isinstance(v, str):
            return [x.strip() for x in v.split("\n") if x.strip()] if "\n" in v else ([v.strip()] if v.strip() else [])
        return [str(x).strip() for x in v if str(x).strip()]

    def _as_pages(v):
        out = []
        for x in _as_list(v):
            for part in str(x).replace(",", " ").split():
                if "-" in part and part.replace("-", "").isdigit():
                    a, b = part.split("-", 1)
                    out += list(range(int(a), int(b) + 1))
                elif part.isdigit():
                    out.append(int(part))
                else:
                    raise ValueError("page %r is not a number or a range like 1-13" % part)
        return out

    changes = []
    try:
        for field, key, verb in (("rules", "add_rule", "added"), ("file_rules", "add_file_rule", "added"),
                                 ("banned_sources", "ban_source", "banned")):
            for item in _as_list(args.get(key)):
                if item in settings[field]:
                    changes.append("%s already there: %r" % (field, item))
                else:
                    settings[field].append(item); changes.append("%s %s: %r" % (field, verb, item))
        for field, key in (("rules", "remove_rule"), ("file_rules", "remove_file_rule"), ("banned_sources", "unban_source")):
            for item in _as_list(args.get(key)):
                hit = [x for x in settings[field] if x == item or item.lower() in x.lower()]
                if not hit:
                    changes.append("%s: nothing matches %r" % (field, item))
                for x in hit:
                    settings[field].remove(x); changes.append("%s removed: %r" % (field, x))
        add_pages = _as_pages(args.get("lock_pages"))
        for n in add_pages:
            if n not in settings["locked_pages"]:
                settings["locked_pages"].append(n)
        if add_pages:
            changes.append("locked: %s" % ", ".join(str(n) for n in sorted(set(add_pages))))
        drop_pages = _as_pages(args.get("unlock_pages"))
        for n in drop_pages:
            if n in settings["locked_pages"]:
                settings["locked_pages"].remove(n)
        if drop_pages:
            changes.append("unlocked: %s" % ", ".join(str(n) for n in sorted(set(drop_pages))))
    except ValueError as exc:
        return "REFUSED: %s\nnothing was changed." % exc
    if not changes:
        return ("REFUSED: nothing to change. Pass add_rule, remove_rule, lock_pages, unlock_pages, ban_source, "
                "unban_source, add_file_rule or remove_file_rule.\nnothing was changed.")
    save_settings(path, settings)
    return "\n".join(["updated %s" % path] + ["  " + c for c in changes] + [""] + render(load_settings(path)))


def t_refresh_toc(args):
    """Owner ruling 2026-09-14: the table of contents of the active deck from
    the pages' section fields; inserted after the cover or refreshed in place."""
    from engine.live_deck import refresh_toc
    res, lines, refused = _live_lines(refresh_toc)
    if refused:
        return refused + "\nthe deck is unchanged and open in PowerPoint."
    text = "\n".join(["refresh_toc -> %s: table of contents %s at page %d, %d section(s): %s; deck now %d page(s)"
                       % (res["deck"], "refreshed" if res["refreshed"] else "inserted", res["page_number"], len(res["sections"]),
                          " / ".join(res["sections"]), res["pages"]),
                       "other pages after the change (any difference reported):"] + ["  " + ln for ln in res["integrity"]] + lines)
    blk, note = image_block(res["png"])
    text += "\n" + note
    return (text, [blk]) if blk else text


def t_edit_page(args):
    """Owner ruling 2026-09-13: style acts on a finished page of the active
    deck without re-rendering; gates run, a miss rolls back."""
    from engine.live_deck import edit_page
    try:
        page_no = int(args.get("page"))
    except (TypeError, ValueError):
        return "page is required: the page number in the active deck (1-based)"
    ops = args.get("ops")
    if isinstance(ops, dict):
        ops = [ops]
    if not isinstance(ops, list) or not ops:
        return ("ops is required: a list of operations, each one of "
                "{op: chart_colors, colors: {category: theme role}} | {op: highlight_col, col: N, label: text} | "
                "{op: shade_row, row: N} | {op: delete_shape, name: shape name} | {op: set_text, name: ..., text: ...} | "
                "{op: set_cell, name: ..., row: N, col: N, text: ...} | {op: move, name: ..., left_cm: X, top_cm: Y} | "
                "{op: swap, names: [a, b]} | {op: set_notes, text: ...} | {op: relabel} | {op: content_size, pt: N, scope: page | column N | "
                "column body N | row N | header row | label column | cell rN cM | rail | rail entry N} | "
                "{op: chart_labels, decimals: auto | 0 | 1, percentages: true | false, series_names: true | false | legend} | "
                "{op: recolor} (writes the page's category colours and forecast tint back onto the chart after a move in PowerPoint lost them)")
    res, lines, refused = _live_lines(edit_page, page_no, ops)
    if refused:
        return refused + "\nthe deck is unchanged and open in PowerPoint."
    text = "\n".join(["edit_page -> page %d of %s: %s" % (res["page_number"], res["deck"], "; ".join(res["applied"])), res["gate_line"]] + lines)
    blk, note = image_block(res["png"])
    text += "\n" + note
    return (text, [blk]) if blk else text


def tiers_section(tiers):
    """The evidence grade of every number and cited unit on the page, grouped
    by tier (owner order 2026-09-17): a report, never a gate. UNKNOWN is
    printed first when present so it is not missed."""
    if not tiers:
        return ["Tiers on this page: no cited numbers or units"]
    groups = {}
    for t in tiers:
        groups.setdefault(t.get("tier") or "UNKNOWN", []).append(t)
    order = (["UNKNOWN"] if "UNKNOWN" in groups else []) + [k for k in ("T1", "T2", "T3", "T4") if k in groups]
    out = ["Tiers on this page" + (" - %d UNKNOWN: give these sources a tier with save_source or update_source" % len(groups["UNKNOWN"]) if "UNKNOWN" in groups else "")]
    for tier in order:
        by_label = {}
        for t in groups[tier]:
            by_label.setdefault(t.get("label") or t.get("source") or "(no source)", []).append(t)
        for label, items in by_label.items():
            ids = ", ".join(t["id"] for t in items)
            out.append("  %-8s %s    %s" % (tier, ids, label))
            places = sorted({w for t in items for w in (t.get("where") or [])})
            if places:
                out.append("           in: %s" % "; ".join(places))
    return out


def _series_strip_for(plan_page):
    """({members, current}, None) for a page of a series in a CONFIRMED plan,
    else (None, why not) in one sentence (owner order 2026-10-12).

    The strip is drawn from the PLAN, never from the page: the set is what
    the consultant confirmed, and the order is the order of the plan. A page
    that carries a series name but belongs to no confirmed plan gets no
    strip, and the return says so rather than leaving the consultant to
    wonder.
    """
    if plan_page is None:
        return None, None
    try:
        from engine.deck_plan import as_list, load_plan
        from engine.live_deck import LiveDeckRefused, require_active_deck
        try:
            _st, act = require_active_deck()
        except LiveDeckRefused:
            return None, None
        doc = load_plan(Path(act["path"])) or {}
        pages = doc.get("pages") or []
        if not pages:
            return None, None
        row = next((p for p in pages if str(p.get("no")) == str(plan_page)), None)
        if row is None:
            return None, None
        if not doc.get("confirmed"):
            return None, "no series strip: the deck plan is not confirmed yet"
        series = row.get("series")
        if not series:
            return None, None            # a page outside any series draws none, as it should
        members = [p for p in pages if p.get("series") == series]
        names = [str(p.get("short_name") or "").strip() for p in members]
        if not all(names):
            return None, ("no series strip: %d page(s) of series %r carry no short_name; "
                          "propose the plan again with one on every page" % (names.count(""), series))
        cur = next((i + 1 for i, p in enumerate(members) if str(p.get("no")) == str(plan_page)), None)
        return {"members": names, "current": cur, "series": str(series)}, None
    except Exception as exc:  # noqa: BLE001 - reporting never breaks a build
        return None, "no series strip: the plan could not be read (%s)" % type(exc).__name__


def _plan_row(plan_page):
    """The confirmed plan's row for this page number, or None. Read-only:
    the gate has already decided whether the page may be built."""
    if plan_page is None:
        return None
    try:
        from engine.deck_plan import load_plan
        from engine.live_deck import LiveDeckRefused, require_active_deck
        try:
            _st, act = require_active_deck()
        except LiveDeckRefused:
            return None
        doc = load_plan(Path(act["path"])) or {}
        return next((p for p in (doc.get("pages") or []) if str(p.get("no")) == str(plan_page)), None)
    except Exception:  # noqa: BLE001 - reporting never breaks a build
        return None


def _plan_gate(parsed, plan_page=None):
    """Refusal text when this page_intent belongs to a deck plan that is not
    confirmed, or departs from a confirmed one. None when it may be built.

    The plan row is found BY ITS NUMBER, which render_page carries in
    `plan_page` (owner ruling 2026-10-08). The first version matched the
    page's conclusion against the plan's thesis as text, normalised for case
    and spacing but otherwise exact. That makes the gate break on the most
    ordinary thing a consultant does: the live run on 2026-10-08 had the
    owner strike one word from a page's title, and a one-word edit is enough
    to make a page stop being the page it is. The thesis is no longer a key
    of any kind; the number is. What the gate still checks on the row it
    finds is the series and that a named layout is one the plan settled.
    """
    try:
        from engine.deck_plan import load_plan
        from engine.live_deck import LiveDeckRefused, require_active_deck
    except Exception:  # noqa: BLE001 - the gate never breaks a build by itself
        return None
    try:
        _st, act = require_active_deck()
    except LiveDeckRefused:
        return None          # no active deck, no plan to obey
    deck_name = Path(act["path"]).name
    doc = load_plan(Path(act["path"]))
    pages = (doc or {}).get("pages") or []
    if not pages:
        if plan_page is not None:
            return ("REFUSED: %s has no deck plan, so plan_page %s points at nothing. Build the "
                    "page without plan_page, or call propose_deck_plan first.\nnothing was built."
                    % (deck_name, plan_page))
        return None
    nos = [p.get("no") for p in pages]
    if plan_page is None:
        return ("REFUSED: %s has a deck plan covering page(s) %s, and render_page needs to know "
                "which one this is: pass plan_page.\nTo build a page the plan does not carry, put "
                "it in the plan first (propose_deck_plan) - a page outside the plan is a change to "
                "the plan.\nnothing was built."
                % (deck_name, ", ".join(str(n) for n in nos)))
    try:
        want_no = int(plan_page)
    except (TypeError, ValueError):
        return ("REFUSED: plan_page takes the page number from the deck plan (an integer); got %r."
                "\nnothing was built." % (plan_page,))
    row = next((p for p in pages if str(p.get("no")) == str(want_no)), None)
    if row is None:
        return ("REFUSED: the deck plan for %s carries page(s) %s; there is no page %d in it.\n"
                "Adding a page means proposing the plan again and having the consultant confirm "
                "it.\nnothing was built." % (deck_name, ", ".join(str(n) for n in nos), want_no))
    if not doc.get("confirmed"):
        return ("REFUSED: the deck plan for %s is not confirmed yet (page %s of the plan).\n"
                "Show the plan to the consultant, wait for them to agree, then call "
                "confirm_deck_plan with their own words.\nnothing was built."
                % (deck_name, row.get("no")))
    want_series, has_series = row.get("series"), parsed.get("series")
    if (want_series or None) != (has_series or None):
        return ("REFUSED: page %s of the confirmed plan carries series %r; this page_intent carries "
                "%r. Build the page the plan settled, or change the plan.\nnothing was built."
                % (row.get("no"), want_series, has_series))
    named = parsed.get("layout")
    cands = row.get("candidates") or []
    if named and cands and named not in cands:
        return ("REFUSED: page %s of the confirmed plan may take %s; this page_intent names %r.\n"
                "Build one of the planned layouts, or change the plan.\nnothing was built."
                % (row.get("no"), ", ".join(cands), named))
    return None


def t_render_page(args):
    """Owner ruling 2026-09-10: one page from a page_intent, outside any deck.
    page_intent -> engine.page_intent.generate -> build_page --standalone
    --fill --preview. Returns preview / final / layout + reason / brand-class
    BLOCK text verbatim / audit-class warning COUNT (no text) / shortened
    footnote original (if any). A brand block means no page."""
    import shutil
    intent = args.get("page_intent") or ""
    if not str(intent).strip():
        return "page_intent is required: YAML text (or a .yaml path on this machine). Format: docs/PAGE_INTENT.md"
    sys.path.insert(0, str(REPO))
    from engine.page_intent import IntentError, generate_in_deck, load_intent, looks_like_path
    append = bool(args.get("append", False))
    replace_no = args.get("replace")
    if replace_no is not None:
        try:
            replace_no = int(replace_no)
        except (TypeError, ValueError):
            return "REFUSED: replace takes the page number in the active deck (an integer).\nnothing was built."
    if append and replace_no is not None:
        return "REFUSED: append and replace exclude each other; give one of them.\nnothing was built."
    try:
        parsed = load_intent(intent)
    except IntentError as exc:
        return "page_intent refused; nothing was built:\n%s" % exc
    # the deck plan gate (owner order 2026-10-07): a page that belongs to a
    # plan is built from the plan, and only after the consultant confirmed it
    _plan_note = _plan_gate(parsed, args.get("plan_page"))
    if _plan_note:
        return _plan_note
    if append or replace_no is not None:
        from engine.live_deck import LiveDeckRefused, require_active_deck
        try:
            _, _active = require_active_deck()
        except LiveDeckRefused as exc:
            return "REFUSED: %s\nnothing was built." % exc
        if replace_no is not None:
            from engine.live_deck import fingerprints as _fps
            _n = len(_fps(_active["path"]))
            if not 1 <= replace_no <= _n:
                return "REFUSED: the active deck has %d page(s), there is no page %d to replace.\nnothing was built." % (_n, replace_no)
            # locked pages (deck settings, owner order 2026-09-17): a page the
            # deck declares finished by hand is never rebuilt from a page_intent
            from engine.deck_settings import load_settings as _lds, settings_path_for_deck as _spd
            try:
                _locked = set((_lds(_spd(_active["path"])) or {}).get("locked_pages") or [])
            except Exception:  # noqa: BLE001 - unreadable settings never block a build
                _locked = set()
            if replace_no in _locked:
                return ("REFUSED: page %d of this deck is locked (deck settings, locked_pages). A locked page was "
                        "finished by hand and replacing it would discard that work. get_deck_settings shows the list; "
                        "update_deck_settings with unlock_pages: [\"%d\"] unlocks it if the consultant says so."
                        "\nnothing was built." % (replace_no, replace_no))
    out_dir, page = page_dir_for(parsed, args.get("out_dir"))
    out_dir.mkdir(parents=True, exist_ok=False)
    intent_path = out_dir / "page_intent.yaml"
    if looks_like_path(intent):
        src = Path(str(intent).strip())
        if src.resolve() != intent_path.resolve():
            shutil.copy2(src, intent_path)
    else:
        intent_path.write_text(str(intent), encoding="utf-8")
    # the deck's two layout rules (owner order 2026-09-22) need the slide this
    # page will follow and the first page of its series; a page built outside a
    # deck has neither, so its choice is exactly what it always was
    ctx = None
    if append or replace_no is not None:
        from engine.live_deck import layout_context
        try:
            ctx = layout_context(series=parsed.get("series"), at_no=replace_no)
        except Exception:  # noqa: BLE001 - an unreadable state never blocks a build
            ctx = None
    _strip, _strip_why = _series_strip_for(args.get("plan_page"))
    try:
        gen = generate_in_deck(intent_path, out_dir, ctx, series_strip=_strip)
    except IntentError as exc:
        return "page_intent refused; nothing was built:\n%s" % exc
    stem = "standalone__" + page
    pp_io = REPO / "build" / "pp_io"
    pp_io.mkdir(parents=True, exist_ok=True)
    preview = out_dir / (page + ".png")
    cmd = ["engine/build_page.py", str(gen["spec"]), "--claims", str(gen["claims_dir"]),
           "--mapping", "brand/dwdg/mapping.yaml",
           "-o", str(pp_io / (stem + ".ppttc")), "--fill", "--fill-timeout", "300",
           "--filled", str(pp_io / (stem + ".filled.pptx")),
           "--final", str(pp_io / (stem + ".final.pptx")),
           "--standalone", "--preview", str(preview)]
    rc, o = run_cli(cmd, timeout=1800)
    (out_dir / "build.log").write_text(o, encoding="utf-8")
    lines = o.splitlines()
    # brand-class blocks: verbatim, with their indented continuation lines
    block_re = re.compile(r"^(BLOCK |BLOCKED|.*gate BLOCK|direct-path qa_pptx FAILED|"
                          r"table .* refused|row-stack REFUSED|no output written|"
                          r"cannot fill the chart|STOP )")
    blocks, grab = [], False
    lines = [ln.replace("Fix the blocks above, or pass --ignore-gates", "Fix the blocks above.")
             for ln in lines]  # the debug switch is not offered outside
    if any(ln.startswith("Traceback") for ln in lines):
        # a renderer refusal arrives as a Python traceback: relay its last
        # line (the reason) as a block, not the stack
        _err = [ln for ln in lines if ln and not ln.startswith(" ") and ":" in ln
                and ln.split(":")[0].endswith("Error")]
        if _err:
            lines = [ln for ln in lines if not ln.startswith("Traceback") and not ln.startswith("  File")
                     and not ln.startswith("    ")] 
            lines.append("BLOCK   [renderer] " + _err[-1].split(":", 1)[1].strip())
    for ln in lines:
        if block_re.match(ln):
            blocks.append(ln); grab = True
        elif grab and (ln.startswith("  ") or ln.startswith("\t")) and ln.strip():
            blocks.append(ln)
        else:
            grab = False
    shrunk = []
    for i, ln in enumerate(lines):
        if ln.startswith("footnote    ") and "SHORTENED" in ln:
            shrunk.append(ln)
            for x in lines[i + 1:i + 8]:
                if x.startswith("            "):
                    shrunk.append(x)
                else:
                    break
    prev_line = next((ln for ln in lines if ln.startswith("preview     ")), None)
    # post-fill readings the consultant should see (owner order 2026-09-15): the
    # label rewrite and the chart-header clearance
    fill_notes = [ln.replace("labels      ", "labels: ").replace("header      ", "chart header: ").replace("colours     ", "chart colours: ")
                  for ln in lines if ln.startswith(("labels      ", "header      ", "colours     "))]
    fill_notes += ["rail check: " + ln.split("] ", 2)[-1] for ln in lines if "[rail-restates-chart]" in ln]
    final_src = pp_io / (stem + ".final.pptx")
    out = ["render_page %s -> %s" % (page, "page produced" if rc == 0 else "NO page produced (rc=%s)" % rc)]
    out.append("page directory: %s (never overwritten; a repeated name takes -2, -3, ...)" % out_dir.name)
    if _strip:
        out.append("series strip: %s, entry %d of %d highlighted"
                   % (", ".join(_strip["members"]), _strip["current"], len(_strip["members"])))
    elif _strip_why:
        out.append(_strip_why)
    elif parsed.get("series") and args.get("plan_page") is None:
        out.append("no series strip: this page names a series but was built without plan_page, so there is "
                   "no confirmed plan to take the set and its order from")
    _row = _plan_row(args.get("plan_page"))
    if _row:
        # the plan beside the page (owner order 2026-10-09). No similarity
        # test and no block: the two are printed side by side and a person
        # decides. The live run of 2026-10-08 shipped a title naming a
        # mineral the page had no evidence for, and nothing put the planned
        # sentence and the printed one in front of the consultant together.
        out.append("plan page %s thesis: %s" % (_row.get("no"), _row.get("thesis") or "(none)"))
        out.append("page title as built: %s" % (parsed.get("conclusion") or "(none)"))
    out.append("layout: %s" % gen["layout"])
    if gen.get("layout_note"):
        out.append("layout note: %s" % gen["layout_note"])
    images = []
    out.append("layout_reason: %s" % gen["layout_reason"])
    STAGING_SUFFIXES = (".final.pptx", ".filled.pptx", ".ppttc", ".slots.json", ".final.as_built.json")
    produced = rc == 0 and final_src.exists()  # decided BEFORE the staging copies are deleted below
    if produced:
        for suffix in STAGING_SUFFIXES:
            f = pp_io / (stem + suffix)
            if f.exists():
                shutil.copy2(f, out_dir / (page + suffix))
        out.append("final.pptx: %s" % (out_dir / (page + ".final.pptx")))
    # the staging copies under build/pp_io are used up once the page directory
    # holds them (owner ruling 2026-09-14: 99 a day is not a design); a refused
    # page keeps its staged file under build/pp_io/_work as its evidence
    for suffix in STAGING_SUFFIXES:
        f = pp_io / (stem + suffix)
        if rc != 0 and suffix == ".ppttc":
            continue  # a refused fill names this file for the manual path; it stays
        if f.exists() and (rc != 0 or (out_dir / (page + suffix)).exists()):
            f.unlink()
    if produced:
        if prev_line:
            out.append(prev_line.replace("preview     ", "preview: "))
            blk, note = image_block(preview)
            out.append(note)
            if blk:
                images.append(blk)
        else:
            out.append("preview: none (build_page reported no preview line)")
        if args.get("open_in_powerpoint"):
            out.append(open_in_powerpoint(out_dir / (page + ".final.pptx"), "render_page"))
        if append or replace_no is not None:
            from engine.live_deck import append_page, replace_page
            rec = {"name": out_dir.name, "final": out_dir / (page + ".final.pptx"), "layout": gen["layout"],
                   "manifest": out_dir / (page + ".final.as_built.json"), "section": gen.get("section"),
                   "series": gen.get("series"), "kind": gen.get("kind") or "page"}
            verb = "append" if append else "replace"
            if append:
                res, alines, refused = _live_lines(append_page, rec["final"], rec)
            else:
                res, alines, refused = _live_lines(replace_page, rec["final"], rec, replace_no)
            for ln in alines:
                if ln.startswith(("clipboard", "checked")):
                    out.append("%s: %s" % (verb, " ".join(ln.split())))
            if refused:
                out.append("%s: %s (the page itself is built and kept in its directory)" % (verb, refused))
            else:
                out.append("%s: %s -> deck %s, %d pages, this page is number %d" % (verb, page, res["deck"], res["pages"], res["page_number"]))
                if res.get("landing"):
                    out.append(res["landing"])  # where the slide actually went, and every other open file
                # a copy of the page's preview with the deck, named by the
                # slide it became (owner order 2026-10-05); three per slide,
                # and never beside the deck itself
                try:
                    from engine.deck_paths import previews_dir as _pdir, keep_newest as _keep
                    _src_png = out_dir / (page + ".png")
                    if _src_png.exists():
                        _pv = _pdir(res["deck"]); _pv.mkdir(parents=True, exist_ok=True)
                        _dst_png = _pv / ("%s_slide%02d_%s.png" % (Path(res["deck"]).stem, res["page_number"],
                                                                   datetime.now().strftime("%Y%m%d_%H%M%S")))
                        shutil.copy2(_src_png, _dst_png)
                        _keep(_pv, "%s_slide%02d_*.png" % (Path(res["deck"]).stem, res["page_number"]), 3)
                        out.append("preview kept with the deck: %s (3 per slide)" % _dst_png)
                except Exception as _exc:  # noqa: BLE001 - a preview copy never fails a page
                    out.append("preview copy skipped: %s" % _exc)
                out.append("existing pages after the %s (any difference reported):" % verb)
                out.extend("  " + ln for ln in res["integrity"])
                out.append("deliverable QA on the deck: " + ("FAIL" if res["qa_failed"] else "PASS"))
                out.extend("  " + ln for ln in res["qa"])
    elif append or replace_no is not None:
        out.append("%s: skipped, the page was not produced" % ("append" if append else "replace"))
    else:
        out.append("final.pptx: none")
        out.append("Blocked here (brand-class gate text, verbatim):")
        out.extend("  " + b for b in (blocks or lines[-12:]))
    _ar = audit_report(lines)
    _ar[0] = _ar[0] + " (full text in %s)" % (out_dir / "build.log")
    out += _ar
    out.extend(tiers_section(gen.get("tiers") or []))
    if shrunk:
        out.append("footnote note shortened (sources and links untouched):")
        out.extend("  " + x.strip() for x in shrunk)
    else:
        out.append("footnote: not shortened")
    if gen.get("content_size"):
        out.append(gen["content_size"])
    out.extend(fill_notes)
    if any(ln.startswith("labels: ") for ln in fill_notes):
        out.append("WARNING the chart's value labels are STATIC TEXT on this page: the pipeline replaces think-cell's "
                   "own live field so the numbers print at the size and precision the house wants. If anyone edits the "
                   "data in think-cell the bars move and these numbers do NOT. After such an edit run "
                   "edit_page {op: relabel} on this page and the labels are rewritten from the chart's own data.")
    # how much width each column got (owner order 2026-10-07): under the
    # declared pitch think-cell floats the value labels out of the bars onto
    # leader lines. Read off the page that was just written, reported, never
    # blocked - the threshold is a mapping declaration, not a constant here.
    if produced:
        try:
            import yaml as _yaml_cp
            from pptx import Presentation as _Prs_cp
            from engine.chart_labels import column_pitch_note as _cpn
            _warn_in = float(((_yaml_cp.safe_load((REPO / "brand/dwdg/mapping.yaml").read_text(encoding="utf-8"))
                               or {}).get("chart_rules") or {}).get("column_pitch_warn_in", 0.6))
            _cols_cp = next((u.get("columns") for u in (parsed.get("units") or [])
                             if isinstance(u, dict) and u.get("kind") == "series"), None)
            if _cols_cp:
                _note_cp = _cpn(_Prs_cp(str(out_dir / (page + ".final.pptx"))).slides[0], _cols_cp, _warn_in)
                if _note_cp:
                    out.append(_note_cp)
        except Exception as _exc_cp:  # noqa: BLE001 - a reading never fails a page
            out.append("column pitch not measured: %s" % _exc_cp)
    if gen["supplied"]:
        out.append("fields supplied by the generator: " + "; ".join(
            x for x in gen["supplied"] if not x.startswith("content size:")))
    if gen.get("ignored"):
        out.append("page_intent fields ignored (outside the format, no effect): " + "; ".join(gen["ignored"]))
    out.append("output directory: %s" % out_dir)
    return ("\n".join(out), images) if images else "\n".join(out)


# ---------------------------------------------------------------- protocol
def t_assemble_pages(args):
    """Owner ruling 2026-09-11: one act merges finished standalone pages into
    a deck. Runs engine/assemble_standalone.py (PowerPoint merge, renumber,
    integrity, deliverable QA, PNG export) and relays its summary verbatim;
    a refusal arrives as the REFUSED line."""
    pages = args.get("pages")
    if isinstance(pages, str):
        pages = [x.strip() for x in re.split(r"[,\n]", pages) if x.strip()]
    if not isinstance(pages, list) or not pages or not all(isinstance(x, str) and x.strip() for x in pages):
        return "pages is required: a list of standalone page directory names under build/standalone, in deck order"
    deck = str(args.get("deck_name") or "").strip()
    if not deck:
        return "deck_name is required: letters, digits, underscore or hyphen; the deck lands on the Desktop as <deck_name>.pptx (or in out_dir)"
    sys.path.insert(0, str(REPO))
    from engine.live_deck import load_state as _lds
    _act = (_lds() or {}).get("active")
    if _act and Path(_act.get("path", "")).exists():
        return ("REFUSED: a live deck is active: %s. That deck is the deliverable, every render_page with append: true "
                "already lands in it, so there is nothing to assemble. To assemble a separate deck from collected pages, "
                "finish the live deck first (start_deck / open_deck set the active deck)." % _act["path"])
    overwrite = bool(args.get("overwrite", False))
    _od = str(args.get("out_dir") or "").strip()
    cmd = ["engine/assemble_standalone.py", "--deck-name", deck] + (["--overwrite"] if overwrite else []) + (["--out-dir", _od] if _od else []) + [x.strip() for x in pages]
    rc, o = run_cli(cmd, timeout=1800)
    log_dir = REPO / "build" / "decks_standalone" / re.sub(r"[^A-Za-z0-9_\-]", "_", deck)
    log_dir.mkdir(parents=True, exist_ok=True)
    (log_dir / "assemble.log").write_text(o, encoding="utf-8")
    lines = o.splitlines()
    refused = [ln for ln in lines if ln.startswith("REFUSED:")]
    if refused:
        idx = lines.index(refused[0])
        text = "\n".join(lines[idx:]) + "\nnothing was written. Log: %s" % (log_dir / "assemble.log")
        if "not clean" in text:
            mine = tool_opened_documents()
            if mine:
                text += "\ndocuments this tool opened earlier (open_in_powerpoint): %s. Close them in PowerPoint, then retry." % (
                    ", ".join(e["name"] for e in mine))
        return text
    if rc != 0 or not any(ln.startswith("assemble_pages ->") for ln in lines):
        tail = [ln for ln in lines if ln.strip()][-8:]
        return "assemble_pages failed (rc=%d); last lines:\n%s\nLog: %s" % (rc, "\n".join(tail), log_dir / "assemble.log")
    start = next(i for i, ln in enumerate(lines) if ln.startswith("assemble_pages ->"))
    text = "\n".join(lines[start:])
    images, notes = [], []
    m = re.search(r"^preview: (\S+) \(", text, re.M)
    if m:
        for png in sorted((REPO / m.group(1)).glob("slide_*.png")):
            blk, note = image_block(png)
            notes.append(note)
            if blk:
                images.append(blk)
    if notes:
        text += "\n" + "\n".join(notes)
    if args.get("open_in_powerpoint"):
        m2 = re.search(r"^assemble_pages -> (\S+) \(", text, re.M)
        if m2:
            _dp = Path(m2.group(1)).expanduser()
            text += "\n" + open_in_powerpoint(_dp if _dp.is_absolute() else REPO / _dp, "assemble_pages")
    text += "\nlog: %s" % (log_dir / "assemble.log")
    return (text, images) if images else text


TOOLS = [
    {"name": "deck_status",
     "description": "Per-page status table for the current deck (status, blocking gate in "
                    "plain words plus raw code, block text recovered from the page's "
                    "records), assembly state and hand-finished stamp. Read only.",
     "inputSchema": {"type": "object", "properties": {}}},
    {"name": "next_steps",
     "description": "What can happen now, in three lists: the machine can do it / awaiting "
                    "your ruling (the tools never decide these) / awaiting your content. "
                    "Read only.",
     "inputSchema": {"type": "object", "properties": {}}},
    {"name": "get_draft",
     "description": "Read one page's draft or spec in full (title and every slot) before "
                    "confirming it. Read only.",
     "inputSchema": {"type": "object", "required": ["page"], "properties": {
         "page": {"type": "string", "description": "page id, e.g. p03_headed_columns"}}}},
    {"name": "get_storyline_proposal",
     "description": "Read a storyline (lock state, page table, warnings, critic notes, gaps, "
                    "unused-claim sample). Read only.",
     "inputSchema": {"type": "object", "properties": {
         "path": {"type": "string", "description": "optional; defaults to the current deck's storyline.yaml"}}}},
    {"name": "deck_qa",
     "description": "Run the deliverable QA on the ACTIVE deck as saved on disk: package structure, page numbers, one master, "
                    "text scan (CJK, dashes), invisible runs, qa_language, qa_numfmt, brand per slide. Read only; refused when "
                    "no deck is active (start_deck or open_deck first).",
     "inputSchema": {"type": "object", "properties": {}}},
    {"name": "finish_list",
     "description": "The manual finish checklist (click-level steps) and the state of the "
                    "hand-finished stamp. Read only.",
     "inputSchema": {"type": "object", "properties": {}}},
    {"name": "build_page",
     "description": "Rebuild one page of the current deck through every gate. When blocked, "
                    "returns the block text and the precondition; ruling-class preconditions "
                    "(an unconfirmed draft) are never satisfied by the tool.",
     "inputSchema": {"type": "object", "required": ["page"], "properties": {
         "page": {"type": "string"}}}},
    {"name": "build_resume",
     "description": "Build every page of the current deck that is not green (drafts stop at "
                    "draft_pending and wait for your per-page confirmation).",
     "inputSchema": {"type": "object", "properties": {}}},
    {"name": "confirm_draft",
     "description": "Confirm one draft page and build it. One page at a time, no confirm-all "
                    "(fix for a past incident). Read the full draft with get_draft first; "
                    "this is your endorsement and the tool never gives it for you.",
     "inputSchema": {"type": "object", "required": ["page"], "properties": {
         "page": {"type": "string"}}}},
    {"name": "assemble",
     "description": "Assemble the deliverable (pages may be skipped). Refused while the "
                    "deliverable carries a hand-finished stamp, with the reason a human is "
                    "needed; overwriting requires overwrite_hand_finish=true and the manual "
                    "work redone.",
     "inputSchema": {"type": "object", "properties": {
         "skip": {"type": "array", "items": {"type": "string"},
                  "description": "page ids to leave out (e.g. held bio pages)"},
         "overwrite_hand_finish": {"type": "boolean",
             "description": "true = assemble knowing the manual work on the deliverable is wiped"}}}},
    {"name": "render_page",
     "description": (
         "Call get_writing_rules first, and get_deck_settings once per session before the first page; obey every "
         "rule it returns. For TWO PAGES OR MORE call propose_deck_plan first and build nothing "
         "until the consultant has confirmed the plan; then build each page with its plan_page. "
         "Then write the page_intent. "
         "Produces ONE slide from a page_intent (no storyline, no lock, no claim registry): "
         "generates the spec and a private claim set, runs the standalone build, fills the "
         "think-cell chart and exports a preview PNG. Returns preview path / final.pptx path / "
         "chosen layout with reason / brand-class gate BLOCK text verbatim (a block means no "
         "page) / audit-class warnings grouped by gate / the original footnote note if it was shortened, "
         "and the preview as an image block. The page directory is never overwritten (a repeated name takes -2, -3). "
         "append: true adds the finished page to the END of the active deck (start_deck or open_deck first); "
         "replace: N swaps page N of the active deck instead (the two exclude each other); without either, collect "
         "pages and call assemble_pages later. A page_intent may carry section: <name>, which refresh_toc lists in the "
         "table of contents. A cover unit alone makes the cover page. A series unit may carry colors {category: theme "
         "role} to colour the chart by category, and the chart label fields decimals (auto | 0 | 1), percentages (true | false) "
         "and series_names (true | false | legend): 'no decimals' is decimals: 0, 'drop the percentages' is percentages: false, "
         "'series names in a legend' is series_names: legend; left out, the page decides (no decimals when every value is an "
         "integer; percentages only on parts of one total; names beside the first column). Takes several minutes. Pass page_intent as YAML TEXT: the tool runs on the "
         "consultant's machine and cannot see your files.\n"
         "RULES IN BRIEF (each one blocks the page):\n"
         "- Two pages or more are PLANNED before any is built: propose_deck_plan, show what it returns "
         "to the consultant, stop. Build only after confirm_deck_plan carries their words, and give "
         "each page its plan_page. One page needs no plan and goes straight here.\n"
         "- House style bans: X-not-Y and rather-than / instead-of, dashes, vague quantifiers, invented "
         "acronyms, jargon. Full rules in get_writing_rules.\n"
         "- Read what the CONTENT is before the shape the brief drew: N objects compared on the same M "
         "attributes is a table. Propose data_table first and say why in one sentence; then build what the "
         "brief or the consultant asks for. Never go straight to boxes without saying what the content is.\n"
         "- Before building, call get_layout_catalogue and match what the consultant asked for against it. It matches: "
         "build it. It does not: say what cannot be done and what the nearest page in the catalogue would look "
         "like, then wait for the consultant to agree - never try a layout to find out whether it fits. If a "
         "layout still fails after they agree, report the refusal text verbatim and offer the alternative.\n"
         "- Every figure is a {token} pointing at a sourced number; never typed digits.\n"
         "- A page built from a plan returns the planned thesis and the title it actually printed, one "
         "under the other. Read them. If they do not say the same thing, put both in front of the "
         "consultant and let them say whether the page changes or the plan does.\n"
         "- The return lists every audit-class warning the page raised, by gate, with the source keys "
         "it is about and what can be done. TELL THE CONSULTANT about every one that asks for a "
         "decision, in your answer, in their words. They are the only person who can answer it, and a "
         "warning nobody repeats is a warning nobody acts on. Never summarise them as a count.\n"
         "- A raised number on a page means a NOTE, never a source (Seb 2026-10-08). The footnote lists "
         "the sources unnumbered, separated by semicolons; no figure, cell, row label or sentence "
         "carries a raised source number. Notes are numbered in the footnote and the page raises the "
         "matching number where each one applies: write one only where a reader who skips it would "
         "misread the page (method, perimeter, definition, assumption, data gap), never to hold a source.\n"
         "- Every sentence on the page must be carried by the source it cites. If you already know a "
         "sentence has no source, or that the source it hangs on does not say it, fix it or cut it "
         "BEFORE you build - never build it meaning to come back. A word in the title with no "
         "evidence behind it means the title changes, and a changed title changes the plan: propose "
         "it again and have the consultant confirm it.\n"
         "- A figure with no source key in the deck store (list_sources) or in the page: STOP and ask the "
         "consultant for the source; never search for one yourself, never guess a key. save_source records what "
         "the consultant confirms, then the page_intent cites it.\n"
         "- Report every item the brief lists under `data to collect`, one by one: found, with the source; or "
         "not found, written n.d., with what was searched. An item missing from your answer is a failed page.\n"
         "- A price, a volume or a capacity behind a paywall is not n.d. yet: look at the listed producers "
         "first (annual report, exchange filing, segment tables - revenue over volume gives a price per tonne). "
         "An audited statement filed with an exchange is T1, and it is usually outside the banned list.\n"
         "- The title is one sentence stating the conclusion, no closing punctuation, no status "
         "words (draft, preliminary, placeholder, WIP, internal only). It carries the SO WHAT: a bare "
         "measurement (a figure, a share, a growth rate) is the evidence, not the conclusion. Read the title "
         "back and ask 'so what'; if the sentence cannot answer, rewrite it. A figure may stand in the title, "
         "the title may not be only the figure.\n"
         "- When the storyline gives the page a title, copy it word for word: that wording was settled with the "
         "client. Propose a better one to whoever owns the storyline and wait; never substitute it silently.\n"
         "- A figure printed in the title is not repeated in the body.\n"
         "- Open with the finding; no 'in summary', 'overall', 'it is worth noting'.\n"
         "- A sentence explaining how to read the chart goes in the right-hand rail as a text "
         "unit, never in a note (notes are shortened when the footnote overflows).\n"
         "- Column headers and row labels are NOUNS, never questions: write 'Scope / Players and timing', "
         "never 'What it is / Who and by when'. A status label is one word or one noun phrase ('In place', "
         "'To be built'), never a sentence.\n"
         "- Put only the data that supports THIS page's message on it. A figure that is true, sourced and "
         "interesting but belongs to a later page is kept for that page, not parked here.\n"
         "- Appending a TABLE page does not use the clipboard: it is written straight into the deck's package, so "
         "the consultant can keep copying and pasting while it runs. A page with a think-cell chart still travels "
         "through the clipboard and the return says which route it took.\n"
         "- The tool writes NOTHING beside the deck: backups go to build/pp_io/<deck>/backups (five kept), "
         "previews to build/pp_io/<deck>/previews (three per page), pages to their own directory under "
         "build/standalone. Put a file on the consultant's Desktop only when they ask for that file by name.\n"
         "- When the consultant says the next pages are a SET (three workstreams, four cases, five "
         "countries, the same question per market), give each of those pages the same `series` name: "
         "they then keep one layout, which is what tells the reader the pages are parallel. Say nothing "
         "of the kind and the field stays out - never decide on your own that pages are a set. Pages "
         "with no series name vary: when the layout this page would take is the one the previous slide "
         "used, and another candidate holds the page at the same content size, the other one is taken "
         "and the return says so.\n"
         + FORMAT_SUMMARY + "\n" + LAYOUT_LIMITS),
     "inputSchema": {"type": "object", "required": ["page_intent"], "properties": {
         "page_intent": {"type": "string",
                         "description": "the page_intent as YAML text (recommended), or a .yaml path on this machine"},
         "out_dir": {"type": "string",
                     "description": "output directory; defaults to build/standalone/<page or conclusion slug>; an existing directory is never overwritten (-2, -3 suffix)"},
         "plan_page": {"type": "integer",
                       "description": "the page's number in the deck plan. REQUIRED once the active deck has a plan: the engine takes that row of the plan and checks this page against it. A deck with no plan does not take it"},
         "open_in_powerpoint": {"type": "boolean", "default": False,
                                "description": "after a successful build, open the final.pptx in PowerPoint (the tool remembers which document it opened)"},
         "append": {"type": "boolean", "default": False,
                    "description": "after a successful build, append the page to the END of the active deck (start_deck or open_deck first); the deck is saved in place and its QA rerun. The page travels through the clipboard (PowerPoint offers no other slide transfer): the tool saves the clipboard, shows a notification, pastes, checks the pasted slide against the page and restores the clipboard; the consultant should not copy or paste during those seconds"},
         "replace": {"type": "integer",
                     "description": "after a successful build, REPLACE this page number of the active deck with the new page (numbers re-flow; every other page is verified unchanged); excludes append; uses the clipboard the same way as append"}}}},
    {"name": "deck_map",
     "description": (
         "One line per SLIDE of the ACTIVE deck: slide number, whether this tool built it, whether the page is "
         "locked, the layout, the source keys it cites, what is still marked n/a or pending, and the title. Call it "
         "to find a page instead of reading the deck: 'which slide is the chemistry chart' is one call. A slide "
         "marked hand is one somebody added or changed in PowerPoint - the deck's state has no page_intent for it, "
         "so only its title is known and render_page cannot replace it safely."),
     "inputSchema": {"type": "object", "properties": {}}},
    {"name": "get_deck_settings",
     "description": (
         "The ACTIVE deck's own rules: rules to obey, pages locked against replace, banned sources, and how the "
         "files the consultant supplied may be used. CALL THIS ONCE PER SESSION BEFORE THE FIRST PAGE OR THE FIRST "
         "SOURCE and obey every rule it returns; they are this deck's, not the house writing rules "
         "(get_writing_rules has those)."),
     "inputSchema": {"type": "object", "properties": {}}},
    {"name": "update_deck_settings",
     "description": (
         "Change the ACTIVE deck's settings. Every field is optional and only what is passed is touched, so "
         "'do not use BNEF on this deck' is one call with ban_source. rules and file_rules are free text the agent "
         "reads and obeys; locked pages and banned sources are ENFORCED (render_page refuses a replace on a locked "
         "page, save_source refuses a banned source)."),
     "inputSchema": {"type": "object", "properties": {
         "add_rule": {"type": "array", "items": {"type": "string"}, "description": "rules to add, each one sentence the agent must obey"},
         "remove_rule": {"type": "array", "items": {"type": "string"}, "description": "rules to remove (exact text, or a substring of it)"},
         "lock_pages": {"type": "array", "items": {"type": "string"}, "description": "page numbers or ranges (\"1-13\") that replace must refuse"},
         "unlock_pages": {"type": "array", "items": {"type": "string"}, "description": "page numbers or ranges to unlock"},
         "ban_source": {"type": "array", "items": {"type": "string"}, "description": "source names or domains save_source must refuse"},
         "unban_source": {"type": "array", "items": {"type": "string"}, "description": "entries to remove from the banned list"},
         "add_file_rule": {"type": "array", "items": {"type": "string"}, "description": "how one supplied file may be used, one sentence"},
         "remove_file_rule": {"type": "array", "items": {"type": "string"}, "description": "file rules to remove (exact text, or a substring)"}}}},
    {"name": "save_source",
     "description": (
         "Call get_deck_settings once per session before the first page or the first source; obey every rule it "
         "returns. Record one source in the ACTIVE deck's source store (build/pp_io/<deck>/research/sources.yaml) so every "
         "page of that deck can cite it by key. WHEN THE CONSULTANT ASKS YOU TO LOOK SOMETHING UP, SAVE THE FIGURE'S "
         "SOURCE HERE AT ONCE, in the same turn, with what you read (what, as_of, evidence); a source that only "
         "lives in the conversation is lost when the conversation ends and has to be retyped. A page_intent then "
         "cites it with source: <key> on the unit and needs no sources entry of its own (page fields still win by key). "
         "Rules: key lowercase letters, digits, underscores; label at most three words (what the footnote prints); "
         "kind url needs the url; kind document needs `what` naming the file or publication and what it says (an "
         "organisation name alone is not a source); kind model is an internal model. tier is a LABEL only, it blocks "
         "nothing: T1 audited filings and official registers; T2 company self-reported figures, public announcements, "
         "trade associations, research institutes, news quoting them; T3 an inference or derivation that needed "
         "judgement (DWDG models); UNKNOWN when the consultant has not graded it. Same key again replaces the record."),
     "inputSchema": {"type": "object", "required": ["key", "label", "kind", "tier"], "properties": {
         "key": {"type": "string", "description": "the token pages cite, e.g. acea_2025"},
         "label": {"type": "string", "description": "footnote label, at most three words, e.g. ACEA 2025"},
         "kind": {"type": "string", "enum": ["model", "document", "url"]},
         "url": {"type": "string", "description": "required for kind url; optional otherwise"},
         "tier": {"type": "string", "enum": ["T1", "T2", "T3", "T4", "UNKNOWN"]},
         "what": {"type": "string", "description": "what this source or figure says; for kind document the file or publication name; for a human to check"},
         "as_of": {"type": "string", "description": "data cut-off or publication date, e.g. 2025-07-21 or FY2024"},
         "evidence": {"type": "string", "description": "the sentence or figures read at the time, one or two lines, for a one-second check"}}}},
    {"name": "list_sources",
     "description": "The ACTIVE deck's source store: every record with tier, key, label, kind, what, as_of, url and evidence. "
                    "Call it before writing a page_intent so the units cite existing keys.",
     "inputSchema": {"type": "object", "properties": {}}},
    {"name": "update_source",
     "description": "Change fields of one record in the ACTIVE deck's source store, named by key. There is no delete tool: a "
                    "cited source removed would leave dangling tokens on the pages, so correct the record instead (an empty "
                    "string clears an optional field). Pages already rendered keep their footnote until rendered again.",
     "inputSchema": {"type": "object", "required": ["key"], "properties": {
         "key": {"type": "string"}, "label": {"type": "string"}, "kind": {"type": "string", "enum": ["model", "document", "url"]},
         "url": {"type": "string"}, "tier": {"type": "string", "enum": ["T1", "T2", "T3", "T4", "UNKNOWN"]},
         "what": {"type": "string"}, "as_of": {"type": "string"}, "evidence": {"type": "string"}}}},
    {"name": "verify_sources",
     "description": ("Records that the CONSULTANT opened these sources and confirmed they carry what the pages claim. "
                     "A url nobody has opened is `source-unverified` on every page that cites it, and that BLOCKS a "
                     "page meant for a client; this is the only thing that clears it. "
                     "NEVER call this because YOU read the source, followed the link, or believe it is fine. The "
                     "stamp is a person's, not yours. Call it only after the consultant has told you, in their own "
                     "words, that they went and looked, and pass those words verbatim in `consultant_said`. "
                     "Their words have to name what they checked: the tool refuses a key the consultant did not "
                     "mention, unless they said all of them. "
                     "When a page comes back with source-unverified warnings, give the consultant the list of keys, "
                     "say a client page is blocked until they are checked, and ask them to look; then record what "
                     "they answer. list_sources shows which records are still unchecked, and deck_qa lists them for "
                     "the whole deck so they can be done in one sitting."),
     "inputSchema": {"type": "object", "required": ["keys", "consultant_said"], "properties": {
         "keys": {"type": "array", "items": {"type": "string"},
                  "description": "the source keys the consultant said they checked"},
         "consultant_said": {"type": "string",
                             "description": "what the consultant wrote when they said they had checked them, word for word"}}}},
    {"name": "get_writing_rules",
     "description": "Returns the writing rules every page_intent must follow. Call this before "
                    "writing a page_intent.",
     "inputSchema": {"type": "object", "properties": {}}},
    {"name": "start_deck",
     "description": ("Starts a new live deck: ~/Desktop/<deck_name>.pptx (or out_dir/<deck_name>.pptx) with the pages' own master and theme, opened "
                     "in PowerPoint and made the ACTIVE deck (remembered by name and path); with title (and subtitle, date, client) "
                     "the cover page is built and appended at once. Then every render_page with "
                     "append: true adds its page to the end. Refuses when the deck already exists (use another name, or "
                     "open_deck to keep appending)."),
     "inputSchema": {"type": "object", "required": ["deck_name"], "properties": {
         "deck_name": {"type": "string", "description": "letters, digits, underscore or hyphen"},
         "out_dir": {"type": "string", "description": "directory for the deck file (optional; default the Desktop)"},
         "title": {"type": "string", "description": "study title; when given, the cover page is built and appended right away"},
         "subtitle": {"type": "string", "description": "genre line under the title, e.g. Proposal (optional)"},
         "date": {"type": "string", "description": "date line (optional; default the current month and year from the system clock)"},
         "client": {"type": "string", "description": "client name, appended to the genre line as '... for <client>' (optional)"},
         "inherit_sources_from": {"type": "string", "description": "another deck's name: its source records are COPIED into this deck's store (optional). A key already here with different content refuses the whole copy and names the conflicts."}}}},
    {"name": "refresh_toc",
     "description": ("Inserts or refreshes the table of contents of the active deck: one numbered line per section, "
                     "taken from the `section` field of the pages rendered into the deck (pages without a section stay "
                     "out). Placed after the cover, or first when there is no cover. Call it after appending or replacing "
                     "pages, whenever the sections changed; safe to call repeatedly. Returns the page number, the sections, "
                     "a per-page check that nothing else moved, and the page as an image."),
     "inputSchema": {"type": "object", "properties": {}}},
    {"name": "open_deck",
     "description": ("Makes an existing standalone deck the ACTIVE deck for render_page append: true. deck_name is the deck's "
                     "name on the Desktop (~/Desktop/<name>.pptx), a .pptx path (absolute, ~/..., or Desktop/...), or a deck "
                     "directory under build/pp_io or build/decks_standalone. Recognises the deck when "
                     "PowerPoint already has it open, opens it otherwise. Returns the page count and one line per page "
                     "with its layout."),
     "inputSchema": {"type": "object", "properties": {
         "deck_name": {"type": "string", "description": "deck name (Desktop), a .pptx path, or a deck directory name under build"},
         "inherit_sources_from": {"type": "string", "description": "another deck's name: its source records are COPIED into this deck's store (optional). A key already here with different content refuses the whole copy and names the conflicts."}}}},
    {"name": "edit_page",
     "description": ("Changes the style of ONE finished page of the active deck without re-rendering it: ops is a list of "
                     "{op: chart_colors, colors: {category label: theme role}} (roles accent1..accent6, dk1, dk2, lt1, lt2; no hex), "
                     "{op: highlight_col, col: N, label: text} (brand-green frame around data column N with the label as a tag), "
                     "{op: shade_row, row: N} (light-green row), {op: delete_shape, name: shape name}, "
                     "{op: set_text, name: shape name | title | footnote, text: ...} or paragraphs: [one string per "
                     "existing paragraph} (replaces the words and KEEPS the size, weight and colour the page was built "
                     "with), {op: set_cell, name: table shape, row: N, col: N, text: ...} (row 1 is the header row, "
                     "column 1 the row-label column), {op: move, name: ..., left_cm / top_cm or left_emu / top_emu}, "
                     "{op: swap, names: [shape, shape]} (the two trade position and size), {op: set_notes, text: ...} "
                     "(the speaker notes of the page). Text ops go through the house-style rules and are refused with "
                     "the rule named; geometry ops do not. A think-cell object (the chart frame, the page's OLE object, "
                     "a think-cell label) is refused whatever the op: change those in the think-cell interface. "
                     "A page in locked_pages is refused. Hand-added pages ARE editable: these ops exist for a review "
                     "pass over pages nobody rendered. "
                     "{op: content_size, pt: N, scope: S} (font size in points for the whole page or one part of it: scope is "
                     "page | column N | column head N | column body N | row N | header row | label column | cell rN cM | rail | "
                     "rail entry N; any size is applied, a size outside the default 11 to 14 band is noted; the footer stays 8 pt; "
                     "the page is then marked hand-sized and may mix sizes), "
                     "{op: chart_labels, decimals: auto | 0 | 1, percentages: true | false, series_names: true | false | legend} "
                     "(the think-cell value labels of the page's chart: 'no decimals' is decimals: 0, 'drop the percentages' is "
                     "percentages: false, 'put the series names in a legend' is series_names: legend; give only the keys that change), "
                     "{op: relabel} (the value labels of this page's chart are static text, because the pipeline "
                     "replaces think-cell's live field to control precision; after someone edits the data in "
                     "think-cell the bars move and the labels do not, and this rewrites them from the chart's own "
                     "current data, reporting every label it changes; it matches the chart's series to the page's own "
                     "data by value, because think-cell reorders them when it rebuilds a chart, and it refuses the "
                     "whole page rather than print one number in the wrong place; it changes text only, so a chart "
                     "think-cell has REBUILT comes back with the right numbers on a page that is drawn wrong - the "
                     "return warns when it sees that, and the repair is a re-render), "
                     "{op: recolor} (the chart's point colours, category colours and the forecast tint, are lost when the chart is moved or "
                     "edited in PowerPoint; this writes them back from the page's own intent without re-rendering). "
                     "The deck is saved, edited, checked by the brand and "
                     "typography gates on that page (a miss rolls the edit back and says why), reopened, and the edited page comes "
                     "back as an image."),
     "inputSchema": {"type": "object", "required": ["page", "ops"], "properties": {
         "page": {"type": "integer", "description": "page number in the active deck (1-based)"},
         "ops": {"type": "array", "items": {"type": "object"}, "description": "operations, applied in order"}}}},
    {"name": "propose_deck_plan",
     "description": (
         "TWO PAGES OR MORE START HERE. When the consultant asks for a set of pages ('the five "
         "pages of part 4', 'one page per opportunity', 'a section on the trade routes'), do NOT "
         "build anything: write the plan, call this tool, show what it returns to the consultant "
         "and STOP. One page needs no plan and goes straight to render_page.\n"
         "Each entry of `pages` is one page: no (1, 2, 3...), section (the deck section it belongs "
         "to), thesis (ONE sentence, the judgement that page carries - not a figure, not a "
         "description; it obeys the title rules in get_writing_rules, and where the consultant or a "
         "storyline has already given a title you copy it word for word), why_here (why the page "
         "sits at this point in the argument), argument_shape (one of parallel, contrast, "
         "causal_chain, ranking, matrix, trend, single_message_with_evidence, sequence, bridge), "
         "series (the name of the SET this page belongs to - ONLY when the consultant said these "
         "pages are a set; never decide that yourself), short_name (REQUIRED on every page that has "
         "a series: two or three words that stand for the page in the strip above the title, where "
         "the reader sees the whole set with this page highlighted. The consultant chooses the "
         "words; a series of more than six pages, or a short_name too wide for its cell measured on "
         "the font, comes back as a problem and is never shrunk to fit), evidence (what the page "
         "has to show, in words), sources (the keys already in the deck store - list_sources shows "
         "them), gaps (evidence the deck does not have yet).\n"
         "What comes back: the plan as a table, the LAYOUTS THE ENGINE CAN BUILD for each page "
         "(computed from the argument shape and the deck type, not guessed), problems that stop the "
         "plan being confirmed, warnings the consultant should see, and the four judgements you "
         "have to make yourself and write under the table. A page whose argument shape has no "
         "buildable layout is named as a problem together with the nearest shapes that do have "
         "one - that is a question for the consultant, never a substitution you make.\n"
         "The plan is saved with the deck and is NOT confirmed. render_page refuses every page in "
         "an unconfirmed plan. Calling this again replaces the plan, confirmed or not."),
     "inputSchema": {"type": "object", "required": ["pages"], "properties": {
         "pages": {"type": "array", "description": "one object per page: no, section, thesis, "
                                                   "why_here, argument_shape, series, evidence, "
                                                   "sources, gaps",
                   "items": {"type": "object"}}}}},
    {"name": "confirm_deck_plan",
     "description": (
         "Locks the deck plan after the CONSULTANT has agreed to it. `consultant_said` carries "
         "their own words, copied from what they wrote. Do NOT call this tool because the plan "
         "looks fine to you: without the consultant's explicit agreement there is nothing to "
         "confirm, and a confirmation you invented is worse than no plan. Pass plan_hash (the hash "
         "printed under the plan) so a plan edited since you showed it cannot be confirmed by "
         "accident. Once confirmed, render_page builds the pages: each one takes its series and its "
         "thesis from the plan and its layout from that page's candidates. Changing anything means "
         "propose_deck_plan again and a fresh confirmation."),
     "inputSchema": {"type": "object", "required": ["consultant_said"], "properties": {
         "consultant_said": {"type": "string", "description": "the consultant's own words agreeing to the plan"},
         "plan_hash": {"type": "string", "description": "the hash printed under the plan you showed them"}}}},
    {"name": "get_layout_catalogue",
     "description": ("The pages that exist: one entry per layout the generator can build, with what the page looks like, "
                     "what the page_intent must carry for it (chart type, how many columns or rows, whether there is a "
                     "footnote slot, how a rating scale declares its direction) and the one misuse it is most often put "
                     "to. Generated from brand/dwdg/mapping.yaml, so it cannot drift from what the renderer does. Call it "
                     "before choosing a layout and match the consultant's request against it; what CANNOT be drawn at all "
                     "is already in render_page's own description, so a request for a scatter chart, a map or a process "
                     "diagram is refused before this is even needed."),
     "inputSchema": {"type": "object", "properties": {}}},
    {"name": "move_page",
     "description": ("Moves one page of the ACTIVE deck to another position. Only the slide order changes: no part of the "
                     "package is touched, so think-cell objects, charts and images are untouched by definition (the tool "
                     "verifies that the package's part list is identical afterwards). Works on the closed file, so "
                     "PowerPoint must not hold the deck: it refuses and says to close it. Backs the deck up first "
                     "(build/pp_io/<deck>/backups, five kept), runs gate 0 on the saved file and rolls back on a miss, "
                     "and keeps the deck's page records in the new order. A page in locked_pages is refused."),
     "inputSchema": {"type": "object", "required": ["from_page", "to_page"], "properties": {
         "from_page": {"type": "integer", "description": "the page's current number (1-based)"},
         "to_page": {"type": "integer", "description": "the position it should take (1-based)"}}}},
    {"name": "delete_page",
     "description": ("Removes one page from the ACTIVE deck. The parts only that page used go with it (its slide part and "
                     "rels, its think-cell tags, its OLE object, its chart and the chart's workbook, media nothing else "
                     "references); parts other pages still use stay. Works on the closed file, so PowerPoint must not hold "
                     "the deck: it refuses and says to close it. Backs the deck up first (build/pp_io/<deck>/backups, five "
                     "kept), runs gate 0 (part ownership and the slide list) on the saved file and rolls back on a miss, "
                     "and drops the page's record from the deck state. A page in locked_pages is refused. Returns which "
                     "parts went with the page."),
     "inputSchema": {"type": "object", "required": ["page"], "properties": {
         "page": {"type": "integer", "description": "the page to remove (1-based)"}}}},
    {"name": "copy_sources",
     "description": ("Copies source records from another deck's store into the ACTIVE deck's store, so a white paper split "
                     "across several decks states the same fact the same way. A COPY, not a reference: the two stores are "
                     "independent afterwards. A key the active deck already has with DIFFERENT content refuses the whole "
                     "copy and names every conflicting key, because only a person knows which version is right; a key with "
                     "identical content is skipped. Give keys to copy a few, leave it out to copy the lot. "
                     "start_deck and open_deck take inherit_sources_from for the same thing at the start."),
     "inputSchema": {"type": "object", "required": ["from_deck"], "properties": {
         "from_deck": {"type": "string", "description": "the deck to copy from: a deck name, a .pptx path, or a deck directory under build"},
         "keys": {"type": "array", "items": {"type": "string"}, "description": "source keys to copy (optional; default every record)"}}}},
    {"name": "assemble_pages",
     "description": (
         "Merges finished standalone pages into ONE deck: ~/Desktop/<deck_name>.pptx (or out_dir/<deck_name>.pptx; the slide PNGs and the log stay under build/decks_standalone/<deck_name>/) (refused while a live deck is active: that deck is the deliverable). "
         "pages are directory names under build/standalone, in the order you want them (the directory "
         "each render_page call reported as its output directory; a page must have passed its gates and "
         "carry a final.pptx). The pages' own master and layouts are kept, think-cell objects survive, "
         "slide numbers are set to the final order, source markers inside a page stay as they are. "
         "Refuses when the deck already exists unless overwrite is true. Returns the deck path, one line "
         "per page (position, directory, layout), the layout distribution, a note when two consecutive "
         "pages share a layout, a per-slide integrity comparison with the single-page finals, the "
         "deliverable QA results (page numbers, one master, text scan, invisible runs, qa_language, "
         "qa_numfmt, brand per slide) and the directory holding one PNG per slide exported through "
         "PowerPoint, each slide also returned as an image block. No cover and no agenda page are generated. Takes a few minutes; PowerPoint must "
         "not have other presentations open."),
     "inputSchema": {"type": "object", "required": ["pages", "deck_name"], "properties": {
         "pages": {"type": "array", "items": {"type": "string"},
                   "description": "standalone page directory names under build/standalone, in deck order"},
         "deck_name": {"type": "string",
                       "description": "letters, digits, underscore or hyphen; the deck lands on the Desktop as <deck_name>.pptx"},
         "out_dir": {"type": "string", "description": "directory for the deck file (optional; default the Desktop)"},
         "overwrite": {"type": "boolean", "default": False,
                       "description": "replace an existing deck of that name (default false: refuse)"},
         "open_in_powerpoint": {"type": "boolean", "default": False,
                                "description": "after assembling, open the deck in PowerPoint (the tool remembers which document it opened)"}}}},
]

# tools that touch PowerPoint end their round by closing the tool's own
# documents and saying what is left open (owner ruling 2026-09-14)
PP_TOOLS = {"render_page", "start_deck", "open_deck", "edit_page", "refresh_toc", "assemble_pages"}


def call_tool(name, fn, args):
    """One tool call as the dispatcher runs it: the handler, then for a
    PowerPoint-touching tool the wrap-up lines (engine.pp_session)."""
    res = fn(args)
    if name not in PP_TOOLS:
        return res
    sys.path.insert(0, str(REPO))
    from engine.pp_session import wrapup_lines
    try:
        tail = "\n".join(wrapup_lines())
    except Exception as exc:  # noqa: BLE001 - the wrap-up never hides the tool's result
        tail = "PowerPoint wrap-up failed: %s: %s" % (type(exc).__name__, exc)
    if isinstance(res, tuple):
        return (res[0] + "\n" + tail, res[1])
    return res + "\n" + tail


def t_get_layout_catalogue(args):
    """Owner order 2026-10-06: the catalogue on request, not in every
    tools/list. Same text, same generation, computed once at startup. The
    limits are NOT repeated here: they are in render_page's description,
    which the agent already has in front of it."""
    return "\n".join(catalogue_lines())


def t_move_page(args):
    """Owner order 2026-10-05: reorder the active deck, file level."""
    from engine.live_deck import LiveDeckRefused, move_page
    try:
        f, t = int(args.get("from_page")), int(args.get("to_page"))
    except (TypeError, ValueError):
        return "move_page needs from_page and to_page: the page's current number and the position it goes to (1-based)."
    lines = []
    try:
        res = move_page(f, t, log=lines.append)
    except LiveDeckRefused as exc:
        return "REFUSED: %s" % exc
    return "\n".join(lines + ["deck: %s, %d page(s); page %d is now page %d" % (res["deck"], res["pages"], f, t),
                              "backup before the move: %s" % res["backup"]])


def t_delete_page(args):
    """Owner order 2026-10-05: remove one page, with the parts only it used."""
    from engine.live_deck import LiveDeckRefused, delete_page
    try:
        n = int(args.get("page"))
    except (TypeError, ValueError):
        return "delete_page needs page: the page number to remove (1-based)."
    lines = []
    try:
        res = delete_page(n, log=lines.append)
    except LiveDeckRefused as exc:
        return "REFUSED: %s" % exc
    parts = res["parts_removed"]
    return "\n".join(lines + [
        "deck: %s, %d page(s) left" % (res["deck"], res["pages"]),
        "parts removed with the page (%d): %s" % (len(parts), ", ".join(p.split("/")[-1] for p in parts) or "none"),
        "backup before the delete: %s" % res["backup"]])


def t_copy_sources(args):
    """Owner order 2026-10-05: move source records between two decks' stores."""
    from engine.live_deck import LiveDeckRefused, require_active_deck, resolve_deck
    from engine.source_store import copy_records
    frm = str(args.get("from_deck") or "").strip()
    if not frm:
        return "copy_sources needs from_deck: the deck whose source records are copied into the active deck's store."
    keys = args.get("keys")
    if isinstance(keys, str):
        keys = [k.strip() for k in keys.split(",") if k.strip()]
    try:
        _, act = require_active_deck()
        other = resolve_deck(frm)
    except LiveDeckRefused as exc:
        return "REFUSED: %s" % exc
    try:
        res = copy_records(other, act["path"], keys)
    except ValueError as exc:
        return "REFUSED: %s" % exc
    if res["conflicts"]:
        return ("REFUSED: %d key(s) are already in this deck's store with DIFFERENT content: %s.\nNothing was copied. "
                "Decide which version is right (list_sources shows both decks' records), then copy_sources the rest by key."
                % (len(res["conflicts"]), ", ".join(res["conflicts"])))
    out = ["copied %d record(s) from %s: %s" % (len(res["copied"]), Path(other).stem, ", ".join(res["copied"]) or "none"),
           "already identical, skipped: %d%s" % (len(res["skipped"]), (" (%s)" % ", ".join(res["skipped"])) if res["skipped"] else "")]
    if res["missing"]:
        out.append("not in %s: %s" % (Path(other).stem, ", ".join(res["missing"])))
    out.append("this deck's store now holds %d record(s): %s" % (res.get("total", 0), res.get("store", "")))
    return "\n".join(out)


HANDLERS = {
    "deck_status": t_deck_status, "next_steps": t_next_steps,
    "get_draft": t_get_draft, "get_storyline_proposal": t_get_storyline_proposal,
    "deck_qa": t_deck_qa, "finish_list": t_finish_list,
    "propose_deck_plan": t_propose_deck_plan, "confirm_deck_plan": t_confirm_deck_plan,
    "build_page": t_build_page, "build_resume": t_build_resume,
    "confirm_draft": t_confirm_draft, "assemble": t_assemble,
    "render_page": t_render_page, "get_writing_rules": t_get_writing_rules,
    "assemble_pages": t_assemble_pages, "start_deck": t_start_deck, "open_deck": t_open_deck, "edit_page": t_edit_page,
    "refresh_toc": t_refresh_toc,
    "move_page": t_move_page, "delete_page": t_delete_page, "copy_sources": t_copy_sources,
    "get_layout_catalogue": t_get_layout_catalogue,
    "save_source": t_save_source, "list_sources": t_list_sources, "update_source": t_update_source,
    "verify_sources": t_verify_sources,
    "deck_map": t_deck_map, "get_deck_settings": t_get_deck_settings, "update_deck_settings": t_update_deck_settings,
}


def reply(id_, result=None, error=None):
    msg = {"jsonrpc": "2.0", "id": id_}
    if error is not None:
        msg["error"] = error
    else:
        msg["result"] = result
    sys.stdout.write(json.dumps(msg, ensure_ascii=False) + "\n")
    sys.stdout.flush()


def main():
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            req = json.loads(line)
        except json.JSONDecodeError:
            continue
        method = req.get("method")
        id_ = req.get("id")
        if method == "initialize":
            reply(id_, {
                "protocolVersion": req.get("params", {}).get(
                    "protocolVersion", "2024-11-05"),
                "capabilities": {"tools": {}},
                "serverInfo": {"name": "dwdg-deck", "version": "1.0.0"},
            })
        elif method == "notifications/initialized":
            continue
        elif method == "ping":
            reply(id_, {})
        elif method == "tools/list":
            reply(id_, {"tools": visible_tools()})
        elif method == "tools/call":
            params = req.get("params") or {}
            name = params.get("name")
            args = params.get("arguments") or {}
            fn = HANDLERS.get(name) if name in {t["name"] for t in visible_tools()} else None
            if fn is None:
                reply(id_, error={"code": -32602,
                                  "message": "unknown tool %r" % name})
                continue
            try:
                res = call_tool(name, fn, args)
                if isinstance(res, tuple):
                    text, images = res
                    reply(id_, {"content": [{"type": "text", "text": text}] + list(images)})
                else:
                    reply(id_, {"content": [{"type": "text", "text": res}]})
            except subprocess.TimeoutExpired:
                reply(id_, {"content": [{"type": "text", "text":
                      "command timed out (the build may still finish in the background; check deck_status)"}],
                      "isError": True})
            except Exception as exc:  # surface, never swallow
                reply(id_, {"content": [{"type": "text", "text":
                      "tool error: %s: %s" % (type(exc).__name__, exc)}],
                      "isError": True})
        elif id_ is not None:
            reply(id_, error={"code": -32601,
                              "message": "method %r not supported" % method})


if __name__ == "__main__":
    main()
