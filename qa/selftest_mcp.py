#!/usr/bin/env python3
"""MCP thin-layer selftest: protocol handshake, tool census, and the two
ruling-class refusals (the layer's core discipline - owner 2026-09-08)."""
import json
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]

# A fresh clone carries no build/ directory (it is generated, and .gitignore
# keeps it out), so this suite has nothing to run against. Say so plainly and
# pass: a consultant following docs/INSTALL.md must be able to tell "not
# installed" from "nothing built yet" (owner order 2026-10-07).
_NEEDS = REPO / "build" / "decks"
if not _NEEDS.exists():
    print("%s: SKIPPED, needs %s which a fresh clone does not carry "
          "(build a deck first, then rerun)" % ('selftest_mcp', _NEEDS))
    raise SystemExit(0)
fails = []
# nothing this suite does may leave a file on the consultant's Desktop
# (owner order 2026-10-05): forty-five test by-products were sitting there,
# the oldest from 2026-09-16.
_DESKTOP = Path.home() / "Desktop"
_DESK_BEFORE = sorted(p.name for p in _DESKTOP.iterdir()) if _DESKTOP.exists() else []


def check(name, ok):
    print("%s %s" % ("ok  " if ok else "MISS", name))
    if not ok:
        fails.append(name)


msgs = [
    {"jsonrpc": "2.0", "id": 1, "method": "initialize",
     "params": {"protocolVersion": "2024-11-05", "capabilities": {},
                "clientInfo": {"name": "selftest", "version": "0"}}},
    {"jsonrpc": "2.0", "method": "notifications/initialized"},
    {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
    {"jsonrpc": "2.0", "id": 3, "method": "tools/call",
     "params": {"name": "next_steps", "arguments": {}}},
    {"jsonrpc": "2.0", "id": 4, "method": "tools/call",
     "params": {"name": "confirm_draft",
                "arguments": {"page": "p01_cover_title"}}},
    {"jsonrpc": "2.0", "id": 5, "method": "tools/call",
     "params": {"name": "build_page", "arguments": {"page": "not-a-page"}}},
    {"jsonrpc": "2.0", "id": 6, "method": "tools/call",
     "params": {"name": "render_page",
                "arguments": {"page_intent": "argument_shape: trend\nunits: []\n"}}},
    {"jsonrpc": "2.0", "id": 7, "method": "tools/call",
     "params": {"name": "render_page",
                "arguments": {"page_intent": "conclusion: x\nargument_shape: contrast\n"
                              "units:\n  - id: s\n    kind: series\n    words: w\n    unit: kWh\n"
                              "    columns: [{key: a}]\n    rows: [{key: [x], values: [1]}]\n"
                              "    source: d\n" + "# padding\n" * 40}}},
]
import os
_legacy_env = dict(os.environ, DWDG_MCP_LEGACY="1")  # the deck tools are hidden by default
p = subprocess.run([sys.executable, str(REPO / "mcp" / "server.py")],
                   input="".join(json.dumps(m) + "\n" for m in msgs),
                   capture_output=True, text=True, timeout=600, env=_legacy_env)
by_id = {}
for line in p.stdout.splitlines():
    d = json.loads(line)
    if "id" in d:
        by_id[d["id"]] = d
check("initialize answers with serverInfo",
      by_id.get(1, {}).get("result", {}).get("serverInfo", {}).get("name") == "dwdg-deck")
tools = [t["name"] for t in by_id.get(2, {}).get("result", {}).get("tools", [])]
check("DWDG_MCP_LEGACY=1: the 10 deck tools + the 20 public tools", sorted(tools) == sorted([
    "deck_status", "next_steps", "get_draft", "get_storyline_proposal",
    "deck_qa", "finish_list", "build_page", "build_resume",
    "confirm_draft", "assemble", "render_page", "get_writing_rules", "assemble_pages", "start_deck", "open_deck", "edit_page", "refresh_toc",
    "save_source", "list_sources", "update_source",  # the deck source store tools, 2026-09-17
    "deck_map", "get_deck_settings", "update_deck_settings",  # the deck map and settings, 2026-09-17
    "move_page", "delete_page", "copy_sources",  # the review pass: reorder, remove, share sources, 2026-10-05
    "get_layout_catalogue",  # the catalogue off the description, 2026-10-06
    "propose_deck_plan", "confirm_deck_plan",  # the deck plan, 2026-10-07
    "verify_sources"]))                        # source verification, 2026-10-09
# default surface (owner ruling 2026-09-10): exactly two tools, the rules
# doc served verbatim, a hidden deck tool not callable
_pub = [
    {"jsonrpc": "2.0", "id": 1, "method": "tools/list"},
    {"jsonrpc": "2.0", "id": 2, "method": "tools/call",
     "params": {"name": "get_writing_rules", "arguments": {}}},
    {"jsonrpc": "2.0", "id": 3, "method": "tools/call",
     "params": {"name": "deck_status", "arguments": {}}},
]
_env = {k: v for k, v in os.environ.items() if k != "DWDG_MCP_LEGACY"}
q = subprocess.run([sys.executable, str(REPO / "mcp" / "server.py")],
                   input="".join(json.dumps(m) + "\n" for m in _pub),
                   capture_output=True, text=True, timeout=120, env=_env)
_by = {json.loads(l)["id"]: json.loads(l) for l in q.stdout.splitlines() if l.strip()}
_names = sorted(t["name"] for t in _by.get(1, {}).get("result", {}).get("tools", []))
check("default tools/list is exactly the twenty public tools (verify_sources joined 2026-10-09)",
      _names == ["assemble_pages", "confirm_deck_plan", "copy_sources", "deck_map", "delete_page", "edit_page",
                 "get_deck_settings", "get_layout_catalogue", "get_writing_rules", "list_sources", "move_page",
                 "open_deck", "propose_deck_plan", "refresh_toc", "render_page", "save_source", "start_deck",
                 "update_deck_settings", "update_source", "verify_sources"])
# live deck (owner ruling 2026-09-13): refusals before PowerPoint is touched; state redirected to a temp file
_lstate = REPO / "build" / "pp_io" / "_selftest_live_state.json"
_lstate.unlink(missing_ok=True)
_lenv = dict(os.environ, DWDG_LIVE_DECK_STATE=str(_lstate))
_lenv.pop("DWDG_MCP_LEGACY", None)
_ldeck = REPO / "build" / "pp_io" / "_selftest_live_existing"
_ldeck.mkdir(parents=True, exist_ok=True)
(_ldeck / "_selftest_live_existing.pptx").write_bytes(b"x")
_lmsgs = [
    {"jsonrpc": "2.0", "id": 1, "method": "initialize",
     "params": {"protocolVersion": "2024-11-05", "capabilities": {}, "clientInfo": {"name": "selftest", "version": "0"}}},
    {"jsonrpc": "2.0", "method": "notifications/initialized"},
    {"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {"name": "start_deck", "arguments": {"deck_name": "_selftest_live_existing"}}},
    {"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": "open_deck", "arguments": {"deck_name": "no_such_deck_xyz"}}},
    {"jsonrpc": "2.0", "id": 4, "method": "tools/call",
     "params": {"name": "render_page", "arguments": {"append": True, "page_intent": "conclusion: x\nscope: s\nargument_shape: parallel\nunits:\n  - id: a\n    kind: text\n    head: H\n    words: w\n    source: s\nsources:\n  s: {label: Src}\n"}}},
    {"jsonrpc": "2.0", "id": 5, "method": "tools/call", "params": {"name": "start_deck", "arguments": {"deck_name": "bad name!"}}},
    {"jsonrpc": "2.0", "id": 6, "method": "tools/call",
     "params": {"name": "render_page", "arguments": {"append": True, "replace": 2, "page_intent": "conclusion: x\nargument_shape: parallel\nunits: []\n"}}},
    {"jsonrpc": "2.0", "id": 7, "method": "tools/call", "params": {"name": "edit_page", "arguments": {"page": 1, "ops": [{"op": "content_size", "pt": 12}]}}},
    {"jsonrpc": "2.0", "id": 8, "method": "tools/call", "params": {"name": "edit_page", "arguments": {"page": 1}}},
    {"jsonrpc": "2.0", "id": 9, "method": "tools/call", "params": {"name": "refresh_toc", "arguments": {}}},
]
_pl = subprocess.run([sys.executable, str(REPO / "mcp" / "server.py")],
                     input="".join(json.dumps(m) + "\n" for m in _lmsgs), capture_output=True, text=True, timeout=600, env=_lenv)
_lby = {}
for _line in _pl.stdout.splitlines():
    _d = json.loads(_line)
    if "id" in _d:
        _lby[_d["id"]] = _d
_lt = lambda i: _lby.get(i, {}).get("result", {}).get("content", [{}])[0].get("text", "")  # noqa: E731
check("start_deck refuses an existing deck with the two ways out", "REFUSED" in _lt(2) and "another deck_name" in _lt(2) and "open_deck" in _lt(2))
check("open_deck refuses an unknown deck naming where it looked", "REFUSED" in _lt(3) and "no deck found" in _lt(3) and "build/pp_io/no_such_deck_xyz" in _lt(3))
check("render_page append without an active deck refuses BEFORE building", "REFUSED" in _lt(4) and "start_deck" in _lt(4) and "nothing was built" in _lt(4))
check("start_deck refuses a bad deck name", "REFUSED" in _lt(5) and "letters, digits" in _lt(5))
check("render_page refuses append together with replace before building", "exclude each other" in _lt(6) and "nothing was built" in _lt(6))
check("edit_page without an active deck refuses and names start_deck / open_deck", "REFUSED" in _lt(7) and "start_deck" in _lt(7))
check("edit_page without ops explains the five operations", "ops is required" in _lt(8) and "chart_colors" in _lt(8) and "content_size" in _lt(8))
check("refresh_toc without an active deck refuses and names start_deck / open_deck", "REFUSED" in _lt(9) and "start_deck" in _lt(9))
# assemble_pages is refused while a live deck is active (owner ruling 2026-09-13)
_astate = REPO / "build" / "pp_io" / "_selftest_live_state2.json"
_adeck = REPO / "build" / "pp_io" / "_selftest_active" / "_selftest_active.pptx"
_adeck.parent.mkdir(parents=True, exist_ok=True); _adeck.write_bytes(b"x")
_astate.write_text(json.dumps({"active": {"deck_name": "_selftest_active", "path": str(_adeck), "name": _adeck.name, "pages": []}, "decks": {}}))
_aenv = dict(os.environ, DWDG_LIVE_DECK_STATE=str(_astate)); _aenv.pop("DWDG_MCP_LEGACY", None)
_pa2 = subprocess.run([sys.executable, str(REPO / "mcp" / "server.py")],
                      input=json.dumps({"jsonrpc": "2.0", "id": 1, "method": "tools/call",
                                        "params": {"name": "assemble_pages", "arguments": {"pages": ["x"], "deck_name": "y"}}}) + "\n",
                      capture_output=True, text=True, timeout=300, env=_aenv)
_at = json.loads(_pa2.stdout.splitlines()[0]).get("result", {}).get("content", [{}])[0].get("text", "")
check("assemble_pages refuses while a live deck is active, naming the deck as the deliverable", "REFUSED" in _at and "live deck is active" in _at and str(_adeck) in _at and "nothing to assemble" in _at)
import shutil as _sh2
_sh2.rmtree(_adeck.parent, ignore_errors=True); _astate.unlink(missing_ok=True)
import shutil as _sh
_sh.rmtree(_ldeck, ignore_errors=True)
_lstate.unlink(missing_ok=True)
# assemble_pages (owner ruling 2026-09-11): refusals arrive before PowerPoint is touched
import shutil as _sh
_tmp_deck = REPO / "build" / "decks_standalone" / "_selftest_existing"
_tmp_deck.mkdir(parents=True, exist_ok=True)
(_tmp_deck / "_selftest_existing.pptx").write_bytes(b"x")
_pages_ok = [d.name for d in sorted((REPO / "build" / "standalone").iterdir())
             if d.is_dir() and list(d.glob("*.final.pptx"))][:2]
_amsgs = [
    {"jsonrpc": "2.0", "id": 1, "method": "initialize",
     "params": {"protocolVersion": "2024-11-05", "capabilities": {}, "clientInfo": {"name": "selftest", "version": "0"}}},
    {"jsonrpc": "2.0", "method": "notifications/initialized"},
    {"jsonrpc": "2.0", "id": 2, "method": "tools/call",
     "params": {"name": "assemble_pages", "arguments": {"pages": ["no_such_page_dir_xyz"], "deck_name": "_selftest_missing"}}},
    {"jsonrpc": "2.0", "id": 3, "method": "tools/call",
     "params": {"name": "assemble_pages", "arguments": {"pages": _pages_ok, "deck_name": "_selftest_existing",
                                                        "out_dir": str(REPO / "build" / "decks_standalone")}}},
    {"jsonrpc": "2.0", "id": 4, "method": "tools/call",
     "params": {"name": "assemble_pages", "arguments": {"pages": [], "deck_name": "x"}}},
]
# 2026-09-16: decks land on the Desktop by default; the test points the deck home at its own directory under build
_noactive = dict(os.environ, DWDG_LIVE_DECK_STATE=str(REPO / "build" / "pp_io" / "_selftest_no_active_state.json"), DWDG_DECK_HOME=str(_tmp_deck))
_pa = subprocess.run([sys.executable, str(REPO / "mcp" / "server.py")],
                     input="".join(json.dumps(m) + "\n" for m in _amsgs), capture_output=True, text=True, timeout=600, env=_noactive)
_aby = {}
for _line in _pa.stdout.splitlines():
    _d = json.loads(_line)
    if "id" in _d:
        _aby[_d["id"]] = _d
_t2 = _aby.get(2, {}).get("result", {}).get("content", [{}])[0].get("text", "")
_t3 = _aby.get(3, {}).get("result", {}).get("content", [{}])[0].get("text", "")
_t4 = _aby.get(4, {}).get("result", {}).get("content", [{}])[0].get("text", "")
check("assemble_pages refuses an unknown page directory and names the directory", "REFUSED" in _t2 and "no such page: no_such_page_dir_xyz" in _t2)
check("assemble_pages refuses an existing deck without overwrite", "REFUSED" in _t3 and "already exists" in _t3 and "overwrite: true" in _t3)
check("assemble_pages asks for the pages list when it is empty", "pages is required" in _t4)
_sh.rmtree(_tmp_deck, ignore_errors=True)
_sh.rmtree(REPO / "build" / "decks_standalone" / "_selftest_missing", ignore_errors=True)
_sh.rmtree(REPO / "build" / "decks_standalone" / "x", ignore_errors=True)
# the summary's layout distribution and the consecutive-layout note, without PowerPoint
sys.path.insert(0, str(REPO))
from collections import Counter as _C
from engine.assemble_standalone import summary_text as _st
_fake = {"deck": REPO / "build/decks_standalone/x/deck.pptx", "numbers": [1, 2, 3],
         "pages": [{"name": "a", "layout": "headed_columns", "note": None}, {"name": "b", "layout": "headed_columns", "note": None},
                   {"name": "c", "layout": "data_table", "note": "a later build was blocked"}],
         "rows": [{"n": 1, "same": True}, {"n": 2, "same": True}, {"n": 3, "same": False}], "qa": ["page numbers: PASS"], "qa_failed": False,
         "pngs": [], "png_dir": None, "distribution": _C(["headed_columns", "headed_columns", "data_table"]),
         "repeats": [(1, "headed_columns")]}
_txt = _st(_fake)
check("summary lists layouts, flags consecutive same layout (reported, not blocked), names a differing slide and a stale note",
      "layouts: headed_columns 2, data_table 1" in _txt and "pages 1 and 2 (headed_columns)" in _txt
      and "reported, not blocked" in _txt and "DIFFERS on slide(s) 3" in _txt and "note: a later build was blocked" in _txt)
_rules = _by.get(2, {}).get("result", {}).get("content", [{}])[0].get("text", "")
check("get_writing_rules returns docs/SLIDE_WRITING_RULES.md verbatim",
      _rules == (REPO / "docs" / "SLIDE_WRITING_RULES.md").read_text(encoding="utf-8"))
check("hidden deck tool is not callable by default", "error" in _by.get(3, {}))
_desc = next((t["description"] for t in _by.get(1, {}).get("result", {}).get("tools", []) if t["name"] == "render_page"), "")
check("render_page description opens with the get_writing_rules instruction and carries the format",
      _desc.startswith("Call get_writing_rules first") and "page_intent format" in _desc)
check("no ignore-gates switch anywhere in schemas",
      "ignore-gates" not in json.dumps(by_id.get(2, {}))
      and "ignore_gates" not in json.dumps(by_id.get(2, {})))
# (the bare word "ignored" is legitimate: FORMAT_SUMMARY says unknown
#  page_intent fields are ignored and reported back)
t3 = by_id.get(3, {}).get("result", {}).get("content", [{}])[0].get("text", "")
check("next_steps splits ruling from content",
      "Awaiting your ruling" in t3 and "Awaiting your content" in t3 and "machine can do now" in t3)
t4 = by_id.get(4, {}).get("result", {}).get("content", [{}])[0].get("text", "")
check("confirm_draft refuses non-pending page", t4.startswith("refused"))
t5 = by_id.get(5, {}).get("result", {}).get("content", [{}])[0].get("text", "")
check("bad page id refused with known-page list", "not valid" in t5 or "not in this deck" in t5)
t6 = by_id.get(6, {}).get("result", {}).get("content", [{}])[0].get("text", "")
check("render_page refuses a malformed page_intent before building",
      "format problems" in t6 and "conclusion" in t6 and "nothing was built" in t6)
t7 = by_id.get(7, {}).get("result", {}).get("content", [{}])[0].get("text", "")
check("render_page takes LONG yaml text (>255 bytes) as text, names the series shape error",
      "format problems" in t7 and "columns must be a list" in t7 and "rows must be a map" in t7
      and "File name too long" not in t7 and "format" in t7)

# --- block-reason recovery classes (owner probe 2026-09-09: p19/p20 had
# no build.log/qa.txt because slot-reconcile is an in-process gate that
# never writes one; the status must say so and name the runnable step,
# and must not pass off a stale log as the current intercept).
import os, tempfile, time, importlib.util
tmp = Path(tempfile.mkdtemp(prefix="mcp_selftest_"))
pages = tmp / "pages"
for pid in ("p01_never_built", "p02_stale_log", "p03_fresh_log"):
    (pages / pid).mkdir(parents=True)
now = time.time()
import datetime
iso = lambda t: datetime.datetime.fromtimestamp(t).isoformat(timespec="seconds")
# subprocess logs carry a first-line run header (plan A, 2026-09-09);
# staleness is decided by run identity, never by mtime
(pages / "p02_stale_log" / "qa.txt").write_text(
    "# dwdg-run run=OLD stage=qa at=2026-09-08T10:00:00\nFAIL old run: overflow\n")
(pages / "p03_fresh_log" / "qa.txt").write_text(
    "# dwdg-run run=NEW stage=qa at=%s\nqa FAIL fresh: zwsp mismatch\n" % iso(now))
(pages / "p06_legacy_log").mkdir()
(pages / "p06_legacy_log" / "qa.txt").write_text("FAIL legacy: no header\n")
(tmp / "state.yaml").write_text(
    "pages:\n"
    "  p01_never_built: {status: failed, code: slot-reconcile, attempts: 8, at: '%s'}\n"
    "  p02_stale_log: {status: failed, code: qa, attempts: 1, at: '%s', run: NEW}\n"
    "  p03_fresh_log: {status: failed, code: qa, attempts: 1, at: '%s', run: NEW}\n"
    "  p06_legacy_log: {status: failed, code: qa, attempts: 1, at: '%s', run: NEW}\n"
    % (iso(now), iso(now), iso(now), iso(now)))
os.environ["DWDG_DECK"] = str(tmp)
spec = importlib.util.spec_from_file_location("srv", REPO / "mcp" / "server.py")
srv = importlib.util.module_from_spec(spec); spec.loader.exec_module(srv)
r1 = srv.last_block_reason("p01_never_built")
check("never-built in-process gate: says dir is empty + names build_page",
      "page directory is empty" in r1 and "in-process gate" in r1 and "build_page p01_never_built" in r1)
r2 = srv.last_block_reason("p02_stale_log")
check("log from another run (header run!=row.run) named stale, text withheld",
      "belongs to run=OLD" in r2 and "not this run" in r2 and "overflow" not in r2
      and "build_page p02_stale_log" in r2)
r6 = srv.last_block_reason("p06_legacy_log")
check("legacy log without header: says undecidable, names build_page",
      "legacy log" in r6 and "no header" not in r6 and "build_page p06_legacy_log" in r6)
r3 = srv.last_block_reason("p03_fresh_log")
check("log of THIS run (header run==row.run): verbatim intercept returned",
      "zwsp mismatch" in r3 and "run=NEW" in r3 and "Next step" not in r3)
# block.txt records (engine block() since 2026-09-09): matched by run id
for pid in ("p04_block_mine", "p05_block_stale"):
    (pages / pid).mkdir(parents=True)
(pages / "p04_block_mine" / "block.txt").write_text(
    "# dwdg-block run=R1 code=drift at=2026-09-09T10:00:00 page=p04_block_mine\n"
    "  p04 DRIFT c1: 'a' -> 'b'\n"
    "# dwdg-block run=R2 code=drift at=2026-09-09T11:00:00 page=p04_block_mine\n"
    "  p04 DRIFT c1: 'a' -> 'c'\n")
(pages / "p05_block_stale" / "block.txt").write_text(
    "# dwdg-block run=R1 code=b-gates at=2026-09-09T10:00:00 page=p05_block_stale\n"
    "  p05 BLOCKED: number-without-brief\n")
(tmp / "state.yaml").write_text((tmp / "state.yaml").read_text() +
    "  p04_block_mine: {status: failed, code: drift, attempts: 2, at: '%s', run: R2}\n"
    "  p05_block_stale: {status: failed, code: slot-reconcile, attempts: 1, at: '%s', run: R9}\n"
    % (iso(now), iso(now)))
r4 = srv.last_block_reason("p04_block_mine")
check("block.txt: the record of THIS run is returned, older record ignored",
      "'a' -> 'c'" in r4 and "'a' -> 'b'" not in r4 and "run=R2" in r4)
r5 = srv.last_block_reason("p05_block_stale")
check("block.txt from another run is named stale, text not passed off",
      "not this run" in r5 and "number-without-brief" not in r5 and "build_page p05_block_stale" in r5)
check("every CODE_NAMES entry is classified (log file or in-process)",
      set(srv.CODE_NAMES) <= set(srv.CODE_LOG) | srv.IN_PROCESS_CODES)
import shutil; shutil.rmtree(tmp, ignore_errors=True)

# owner ruling 2026-09-13: page directories are never overwritten, audit warnings grouped by gate, previews as image blocks
import tempfile as _tf
from mcp.server import audit_summary as _as, image_block as _ib, page_dir_for as _pdf
_root = Path(_tf.mkdtemp())
_d1, _p1 = _pdf({"page": "My Page"}, root=_root)
check("page field -> directory name, unsafe characters replaced", _d1.name == "My-Page" and _p1 == "My-Page")
_d2, _p2 = _pdf({"conclusion": "The build, partner and component routes each hand Google a layer"}, root=_root)
check("no page field -> slug of the conclusion's first six words", _d2.name == "the-build-partner-and-component-routes")
_d2.mkdir(); (_root / "the-build-partner-and-component-routes-2").mkdir()
_d3, _p3 = _pdf({"conclusion": "The build, partner and component routes each hand Google a layer"}, root=_root)
check("an existing directory is never reused: -2 taken, so -3", _d3.name == "the-build-partner-and-component-routes-3" and _p3 == _d3.name)
_lines = ["WARN    [tier-unknown] [audit-class, standalone: reported, not blocked] c901 has no tier"] * 8 \
    + ["WARN    [source-unverified] [audit-class, standalone: reported, not blocked] x"] * 3 + ["WARN    [footnote-unlinked] no url"]
check("audit warnings grouped by gate name, one line, no text",
      _as(_lines) == "audit-class warnings: 11 (tier-unknown 8, source-unverified 3)")
check("zero audit warnings", _as(["ok"]) == "audit-class warnings: 0")
_png = next(iter(sorted((REPO / "build" / "standalone").glob("*/*.png"))), None)
if _png is not None:
    from PIL import Image as _Im
    _blk, _note = _ib(_png)
    _w, _h = _Im.open(_png.with_name(_png.stem + ".preview1600.png")).size
    check("preview image block: type image, PNG, long side within 1600, note carries the metadata",
          _blk and _blk["type"] == "image" and _blk["mimeType"] == "image/png" and max(_w, _h) <= 1600
          and "preview image attached" in _note and len(_blk["data"]) > 1000)

# ---- deck settings (owner order 2026-09-17): the two enforced fields ----
import tempfile as _tf
from pathlib import Path as _P2
sys.path.insert(0, str(REPO))
from engine.deck_settings import (banned_match, load_settings, render as _render_settings,
                                  save_settings, settings_path_for_deck, summary_line)
_sd = _P2(_tf.mkdtemp())
# the deck's own files live under build/pp_io/<deck name>/ wherever the pptx
# itself sits (a Desktop deck included), and the settings and the source store
# derive that directory from ONE function - deriving it twice is what let a
# banned-source check read a settings file that was not there (2026-09-17)
from engine.source_store import store_path_for_deck as _spd_store
_sp = settings_path_for_deck(_sd / "r64_deck.pptx")
_st_path = _spd_store(_sd / "r64_deck.pptx")
check("settings and source store sit in the same deck directory under build/pp_io",
      _sp.parent == _st_path.parent.parent and _sp.parent.name == "r64_deck"
      and _sp.parent.parent.name == "pp_io" and _sp.name == "deck_settings.yaml"
      and _st_path.name == "sources.yaml")
check("the deck directory does not depend on where the pptx sits",
      settings_path_for_deck(_P2("/somewhere/else/r64_deck.pptx")) == _sp)
_sp = _P2(_tf.mkdtemp()) / "deck_settings.yaml"  # an empty one, for the read below
check("a deck with no settings file reads as empty, never an error",
      load_settings(_sp) == {"rules": [], "locked_pages": [], "banned_sources": [], "file_rules": []})
save_settings(_sp, {"rules": ["Mark it n/a. Never estimate."], "locked_pages": [3, 1, 2, 13, 2],
                    "banned_sources": ["BNEF", "Fastmarkets"], "file_rules": ["Verkor workbook: percentages only."]})
_s2 = load_settings(_sp)
check("locked pages are stored sorted and unique", _s2["locked_pages"] == [1, 2, 3, 13])
check("the summary line counts each field and prints the locked pages as ranges",
      summary_line(_s2) == "deck settings: 1 rule(s), 4 locked page(s) (1 to 3, 13), 2 banned source(s), 1 file rule(s)")
check("a banned source matches on the label", banned_match(_s2["banned_sources"], label="BNEF 2026") == "BNEF")
check("a banned source matches on the url", banned_match(_s2["banned_sources"], label="Price note", url="https://about.bnef.com/x") == "BNEF")
check("a banned source matches on what (the publication named there)",
      banned_match(["Benchmark Mineral Intelligence"], label="Benchmark 2026", url="https://x.example/y",
                   what="Benchmark Mineral Intelligence price assessment") == "Benchmark Mineral Intelligence")
check("an allowed source matches nothing", banned_match(_s2["banned_sources"], label="ACEA 2026", url="https://www.acea.auto/x") is None)
check("the rendered settings name both enforced fields and every rule",
      any("locked pages" in l for l in _render_settings(_s2)) and any("banned sources" in l for l in _render_settings(_s2))
      and any("Never estimate" in l for l in _render_settings(_s2)))


# ---- layout catalogue (owner order 2026-09-22): generated, never written ----
import yaml as _y64
from engine.layout_catalogue import catalogue_lines as _cat_lines, catalogue_text as _cat_text, limits_lines as _lim_lines
from engine.page_intent import supported_layouts as _sup
_m64 = _y64.safe_load((REPO / "brand/dwdg/mapping.yaml").read_text(encoding="utf-8"))
_cat = _cat_text(_m64)
check("every layout the generator can build has a catalogue entry",
      all(("- %s [" % n) in _cat for n in _sup(_m64)))
check("a retired, legacy or tc-managed layout is not offered",
      not any(x in _cat for x in ("- chart_full [", "- table_block [", "- gantt_timeline [", "- tc_agenda_object [")))
check("column and row counts come from the params block, not from prose",
      "2 to 3 headed text units, one per column" in _cat        # headed_columns max_n 3
      and "2 to 4 headed text units, one per card" in _cat      # chart_over_cards max_n 4
      and "2 to 5 headed text units, one per row" in _cat)      # profile_row_stack row_stack
_m64b = _y64.safe_load((REPO / "brand/dwdg/mapping.yaml").read_text(encoding="utf-8"))
_m64b["params"]["headed_columns"]["max_n"] = 4
check("the counts are DERIVED: raising max_n in the mapping moves the catalogue line",
      "2 to 4 headed text units, one per column" in _cat_text(_m64b))
check("each entry carries the mapping's own not_for line as the common misuse",
      ("    not for: " + _m64["layouts"]["stacked_column_with_insights"]["not_for"][0]) in _cat)
check("the chart layouts name the chart their master object draws",
      "one series unit drawn as stacked columns" in _cat and "one waterfall unit (a start column" in _cat
      and "one series unit drawn as columns plus one line" in _cat)
check("a layout without a footnote slot says so",
      any(l.startswith("    takes:") and "NO footnote slot" in l for l in _cat_lines(_m64)))
_lim = "\n".join(_lim_lines())
check("the limits section names the things that cannot be drawn at all",
      all(w in _lim for w in ("Scatter chart", "Horizontal bar chart", "threshold", "Maps, including a small locator inset",
                              "More than one think-cell chart on a page")))
check("the limits section offers the nearest thing instead",
      "WHAT TO DO INSTEAD:" in _lim and "data_table" in _lim)


# ---- the catalogue never names a layout it cannot build (owner order 2026-09-22) ----
from engine.layout_catalogue import usable_misuse as _um
_unbuildable = set(_m64["layouts"]) - set(_sup(_m64))
check("no catalogue line names a layout the generator cannot build",
      not [n for n in _unbuildable if n in _cat])
check("the three leaking misuse lines lost the bracket and kept the description",
      "not for: rating grids against a fixed scale" in _cat
      and "not for: aspects with an order or causal chain" in _cat
      and "not for: members of an ordered sequence" in _cat)
check("a misuse line pointing at a layout that IS buildable keeps the name",
      "not for: a cross-sectional comparison at one moment (column_simple_with_insights)" in _cat)
check("the mapping's own not_for text is untouched: the strip happens in the copy the agent reads",
      _m64["layouts"]["headed_columns"]["not_for"][0].endswith("(process_chain)"))
_sup64, _all64 = set(_sup(_m64)), set(_m64["layouts"])
check("a bracket naming several layouts keeps only the buildable ones",
      _um("x (process_chain, data_table)", _sup64, _all64) == "x (data_table)")
check("a bracket that names no layout at all is left alone",
      _um("cells that are prose (two sentences)", _sup64, _all64) == "cells that are prose (two sentences)")


# ---- what a table page and a footnote-less page must say (owner order 2026-09-22) ----
check("both table layouts tell the agent a cell may cite a number token",
      sum(1 for l in _cat_lines(_m64) if "a cell may cite a {number} token carried by a number unit with head: null" in l) == 2)
check("the two layouts with no footnote slot say what that means for sourced figures",
      sum(1 for l in _cat_lines(_m64) if "NO footnote slot: use only for pages with no sourced figures" in l) == 3)
check("and those are exactly the layouts whose mapping declares no footnote role",
      {l.split(" [")[0][2:] for l in _cat_lines(_m64) if l.startswith("- ")
       and "NO footnote slot" in _cat_lines(_m64)[_cat_lines(_m64).index(l) + 1]}
      == {n for n in _sup(_m64) if not any((e or {}).get("role") in ("sources_and_notes", "footnote")
                                           for e in (_m64["layouts"][n].get("elements") or {}).values())})

_desk_after = sorted(p.name for p in _DESKTOP.iterdir()) if _DESKTOP.exists() else []
_desk_new = [n for n in _desk_after if n not in _DESK_BEFORE]
check("the suite left nothing new on the Desktop" + (": %s" % ", ".join(_desk_new[:6]) if _desk_new else ""),
      not _desk_new)


# ---- the three tools the review pass added (owner order 2026-10-05) ----
import json as _j78
_tools78 = {t["name"]: t for t in _S.visible_tools()} if False else None
from mcp import server as _srv78
_vis78 = {t["name"]: t for t in _srv78.visible_tools()}
check("move_page, delete_page and copy_sources are public tools",
      {"move_page", "delete_page", "copy_sources"} <= set(_vis78))
check("every public tool has a handler", all(n in _srv78.HANDLERS for n in _vis78))
check("delete_page says the parts only that page used go with it, and that PowerPoint must be closed",
      "only that page used" in _vis78["delete_page"]["description"] and "closed file" in _vis78["delete_page"]["description"])
check("move_page promises the package is untouched",
      "no part of the" in _vis78["move_page"]["description"] and "locked_pages" in _vis78["move_page"]["description"])
check("copy_sources says it is a copy and that a different value refuses",
      "A COPY, not a reference" in _vis78["copy_sources"]["description"]
      and "refuses the whole" in _vis78["copy_sources"]["description"])
check("both deck openers take inherit_sources_from",
      all("inherit_sources_from" in _vis78[n]["inputSchema"]["properties"] for n in ("start_deck", "open_deck")))
_ep78 = _vis78["edit_page"]["description"]
check("edit_page documents the six review ops",
      all(op in _ep78 for op in ("set_text", "set_cell", "op: move", "op: swap", "set_notes", "delete_shape")))
check("edit_page says text ops go through house style and geometry ops do not",
      "house-style rules" in _ep78 and "geometry ops do not" in _ep78)
check("edit_page says a think-cell object is refused whatever the op",
      "think-cell object" in _ep78 and "think-cell interface" in _ep78)


# ---- the catalogue is a tool now, the limits stay in the description (2026-10-06) ----
_vis79 = {t["name"]: t for t in _srv78.visible_tools()}
_rp79 = _vis79["render_page"]["description"]
check("get_layout_catalogue is a public tool with a handler",
      "get_layout_catalogue" in _vis79 and "get_layout_catalogue" in _srv78.HANDLERS)
check("it returns the catalogue, generated from the mapping, with every buildable layout",
      all(("- %s [" % n) in _srv78.HANDLERS["get_layout_catalogue"]({}) for n in _sup(_m64)))
check("the catalogue is NO LONGER in render_page's description",
      "- data_table [matrix]" not in _rp79 and "LAYOUT CATALOGUE (generated" not in _rp79)
check("what cannot be drawn STAYS in the description: it has to be read before the work starts",
      "CANNOT BE DRAWN AT ALL" in _rp79 and "Scatter chart" in _rp79 and "Maps, including a small locator inset" in _rp79)
check("the rule sends the agent to the tool before it picks a layout",
      "call get_layout_catalogue" in _rp79)
check("the tool does not repeat the limits the description already carries",
      "CANNOT BE DRAWN AT ALL" not in _srv78.HANDLERS["get_layout_catalogue"]({}))


# ---- static labels, the relabel op, and the package route (2026-10-06) ----
_rp82 = _vis79["render_page"]["description"] if "_vis79" in dir() else {t["name"]: t for t in _srv78.visible_tools()}["render_page"]["description"]
_ep82 = {t["name"]: t for t in _srv78.visible_tools()}["edit_page"]["description"]
check("edit_page documents the relabel op and says why it exists",
      "{op: relabel}" in _ep82 and "static text" in _ep82 and "current data" in _ep82)
check("the writing rules tell the consultant what to run after editing chart data",
      "op: relabel" in _srv78.HANDLERS["get_writing_rules"]({})
      and "static text, and what to do about it" in _srv78.HANDLERS["get_writing_rules"]({}))
check("appending a table page is documented as clipboard-free",
      "does not use the clipboard" in _rp82)


# ---- nothing goes on a page its source does not carry (owner 2026-10-08) ----
_wr94 = _srv78.HANDLERS["get_writing_rules"]({})
check("render_page's rules say a known-unsupported sentence is fixed BEFORE the build",
      "carried by the source it cites" in _rp82 and "never build it meaning to come back" in _rp82)
check("and that an unevidenced word in the title changes the title, which changes the plan",
      "A word in the title with no" in _rp82 and "confirm it" in _rp82)
check("the writing rules carry the same rule in full",
      "Nothing goes on the page that its source does not carry" in _wr94
      and "the round that never" in _wr94)

# ---- the plan gate matches by page NUMBER (owner ruling 2026-10-08) ----
# The first version matched the page's conclusion against the plan's thesis
# as text. The live run on 2026-10-08 had the owner strike one word from a
# title, and a one-word edit is enough to make a page stop being the page it
# is. These fixtures hold the number as the only key and the text as none.
import os as _os94, tempfile as _tf94, json as _js94, shutil as _sh94
sys.path.insert(0, str(REPO))
from engine.deck_plan import plan_path as _pp94, save_plan as _sp94
_tmp94 = Path(_tf94.mkdtemp(prefix="dwdg_plan_gate_"))
_deck94 = _tmp94 / "gatetest.pptx"
_deck94.write_bytes(b"")                    # the gate reads the plan, never the pptx
_state94 = _tmp94 / "state.json"
_state94.write_text(_js94.dumps({"active": {"deck_name": "gatetest", "path": str(_deck94),
                                            "name": "gatetest.pptx", "pages": []}, "decks": {}}))
_old94 = _os94.environ.get("DWDG_LIVE_DECK_STATE")
_os94.environ["DWDG_LIVE_DECK_STATE"] = str(_state94)
try:
    _intent94 = {"conclusion": "A thesis nobody planned, in nobody's words",
                 "series": "the set", "layout": None}
    check("a deck with no plan at all still builds single pages, gate silent",
          _srv78._plan_gate(_intent94) is None)
    check("but plan_page on a deck with no plan is refused rather than ignored",
          "no deck plan" in (_srv78._plan_gate(_intent94, 1) or ""))
    _rows94 = [{"no": 1, "section": "s", "thesis": "Phosphate is the entry point",
                "why_here": "opens", "argument_shape": "parallel", "series": "the set",
                "evidence": [], "sources": [], "gaps": [],
                "candidates": ["headed_columns", "main_with_sidebar"]},
               {"no": 2, "section": "s", "thesis": "Cobalt follows", "why_here": "second",
                "argument_shape": "parallel", "series": "the set", "evidence": [],
                "sources": [], "gaps": [], "candidates": ["headed_columns"]}]
    _sp94(_deck94, {"deck": str(_deck94), "confirmed": False, "hash": "x", "pages": _rows94})
    _r94 = _srv78._plan_gate(_intent94)
    check("a page built against a plan without plan_page is refused and told to pass it",
          "plan_page" in (_r94 or "") and "1, 2" in (_r94 or ""))
    check("an unconfirmed plan refuses the page it names, by number",
          "not confirmed yet (page 2" in (_srv78._plan_gate(_intent94, 2) or ""))
    _sp94(_deck94, {"deck": str(_deck94), "confirmed": True, "hash": "x", "pages": _rows94})
    check("a thesis that matches NOTHING in the plan builds anyway: the text is not a key",
          _srv78._plan_gate(_intent94, 1) is None)
    check("a page number the plan does not carry is refused and the real numbers named",
          "there is no page 99" in (_srv78._plan_gate(_intent94, 99) or ""))
    check("plan_page that is not a number is refused rather than guessed at",
          "an integer" in (_srv78._plan_gate(_intent94, "two") or ""))
    check("the series is still checked on the row the number found",
          "carries series" in (_srv78._plan_gate(dict(_intent94, series="another set"), 1) or ""))
    check("a layout outside that row's candidates is still refused",
          "may take" in (_srv78._plan_gate(dict(_intent94, layout="data_table"), 2) or ""))
    check("and a layout the row does allow passes",
          _srv78._plan_gate(dict(_intent94, layout="headed_columns"), 1) is None)
finally:
    if _old94 is None:
        _os94.environ.pop("DWDG_LIVE_DECK_STATE", None)
    else:
        _os94.environ["DWDG_LIVE_DECK_STATE"] = _old94
    _sh94.rmtree(_tmp94, ignore_errors=True)
    _sh94.rmtree(Path(_pp94(_deck94)).parent, ignore_errors=True)

# ---- the plan table cuts nothing short (owner order 2026-10-08) ----
_long94 = ["chart_over_cards", "chart_with_table", "combo_column_line_with_insights",
           "stacked_column_with_insights"]
_tbl94 = "\n".join(_srv78._plan_table([
    {"no": 1, "section": "Opportunities in the battery chain", "thesis": "T one",
     "why_here": "W one", "argument_shape": "single_message_with_evidence",
     "series": "Morocco battery opportunities", "candidates": _long94,
     "evidence": [], "sources": [], "gaps": []},
    {"no": 2, "section": "What next", "thesis": "T two", "why_here": "W two",
     "argument_shape": "parallel", "series": None, "candidates": ["main_with_sidebar"],
     "evidence": [], "sources": [], "gaps": []}]))
check("every layout name is printed whole, the one the first run cut to 'main_with_si' included",
      all(n in _tbl94 for n in _long94 + ["main_with_sidebar"]))
check("no line of the table ends mid-word in a layout name", "main_with_si\n" not in _tbl94)
check("the long section and the long shape survive too",
      "Opportunities in the battery chain" in _tbl94 and "single_message_with_evidence" in _tbl94)


# ---- a list field given a string (owner order 2026-10-09) ----
# The Desktop agent reported twice that the plan table spelled the evidence
# column out one letter at a time: list("Tariff timeline") is fifteen
# one-letter items, and that is what was stored and what was printed.
from engine.deck_plan import AGENT_CHECKS as _AC94, as_list as _al94
check("a bare string is ONE item, not one item per letter",
      _al94("Tariff timeline") == ["Tariff timeline"] and _al94(["a", "b"]) == ["a", "b"]
      and _al94(None) == [])
_rows94b = [{"no": 1, "section": "Risks", "thesis": "T one", "why_here": "W",
             "argument_shape": "matrix", "series": None, "candidates": ["data_table"],
             "evidence": "Tariff timeline", "sources": "usgs", "gaps": "none"},
            {"no": 2, "section": "Risks", "thesis": "T two", "why_here": "W",
             "argument_shape": "matrix", "series": None, "candidates": ["data_table"],
             "evidence": ["Proper", "List"], "sources": ["a", "b"], "gaps": []}]
_t94b = "\n".join(_srv78._plan_table(_rows94b))
check("the plan table prints a string evidence field as one item",
      "evidence:  Tariff timeline" in _t94b and "T, a, r, i, f, f" not in _t94b)
check("and a list evidence field as its items", "Proper, List" in _t94b)

# ---- what the plan can rule out before anything is built (2026-10-09) ----
from engine.deck_plan import check_plan as _cp94, footnote_problems as _fp94, footnote_room as _fr94
import yaml as _y94
_m94 = _y94.safe_load((REPO / "brand/dwdg/mapping.yaml").read_text(encoding="utf-8"))
from engine.storyline import load_deck_type as _ldt94
_dt94 = _ldt94("rfp_response", str(REPO / "config/deck_types.yaml"))
check("the footnote room is read off the layout template, measured to the slide edge",
      _fr94("data_table") and _fr94("data_table")[1] >= 1 and _fr94("cover_title") is None)
_four94 = [{"no": 6, "argument_shape": "matrix", "thesis": "T", "why_here": "W",
            "candidates": ["data_table"],
            "sources": ["a", "b", "c", "d"]}]
check("four sources on a table page is NOT a problem any more: the page builds",
      _fp94(_four94, {"a": "Alpha 2026", "b": "Bravo 2026", "c": "Charlie 2026", "d": "Delta 2026"}) == [])
_many94 = [{"no": 1, "argument_shape": "matrix", "thesis": "T", "why_here": "W",
            "candidates": ["data_table"], "sources": ["k%d" % i for i in range(40)]}]
check("but a page whose sources cannot fit the footnote is a problem BEFORE it is built",
      _fp94(_many94, {"k%d" % i: "Organisation Name %d" % i for i in range(40)}))
check("and the problem says how many lines are needed and how many there is room for",
      "needs" in _fp94(_many94, {"k%d" % i: "Organisation Name %d" % i for i in range(40)})[0]
      and "room for" in _fp94(_many94, {"k%d" % i: "Organisation Name %d" % i for i in range(40)})[0])
_bad94 = _cp94([{"no": 1, "argument_shape": "story_arc", "thesis": "T", "why_here": "W", "series": None},
                {"no": 2, "argument_shape": "parallel", "thesis": "T2", "why_here": "W", "series": None}],
               _dt94, _m94)
check("an argument_shape that is not one of the nine is a problem, and the nine are named",
      any("is not one of the nine" in x and "single_message_with_evidence" in x
          for x in _bad94["problems"]))

# ---- the fifth judgement the agent makes on a plan (owner 2026-10-09) ----
check("coverage joins the checks the engine hands to the agent",
      [k for k, _ in _AC94][-1] == "coverage")
check("it asks whether the thesis covers every row, column and card",
      any("every row" in w and "leaves out" in w for k, w in _AC94 if k == "coverage"))
check("the instruction no longer counts its own lines",
      "four lines" not in _srv78.HANDLERS["propose_deck_plan"].__doc__ + "")

# ---- the plan's thesis beside the title that printed (owner 2026-10-09) ----
check("render_page tells the agent to read the planned thesis against the printed title",
      "planned thesis and the title it actually printed" in _rp82
      and "let them say whether the page changes or the plan does" in _rp82)
check("render_page takes plan_page",
      "plan_page" in (_vis79["render_page"]["inputSchema"]["properties"]
                      if "_vis79" in dir() else
                      {t["name"]: t for t in _srv78.visible_tools()}["render_page"]["inputSchema"]["properties"]))


# ---- a raised number means a note, never a source (Seb, 2026-10-08) ----
check("render_page's rules say the footnote lists sources unnumbered",
      "A raised number on a page means a NOTE, never a source" in _rp82
      and "unnumbered, separated by semicolons" in _rp82)
check("and that a note is for what would make a reader misread the page",
      "method, perimeter, definition, assumption, data gap" in _rp82
      and "never to hold a source" in _rp82)
_fs95 = _srv78.HANDLERS["get_writing_rules"]({})
check("the writing rules carry the rule in full, with Seb's date on it",
      "A raised number means a note, never a source (Seb, 2026-10-08)" in _fs95
      and "cut the note." in _fs95 and "never a place to put a source" in _fs95)
from engine.page_intent import FORMAT_SUMMARY as _FS95
check("the page_intent format summary documents the notes field and where it may point",
      "notes (what a reader has to know" in _FS95 and "{row: <row label>}" in _FS95)
check("and tells the agent a table's row sources print nothing",
      "a raised number on a page means a note" in _FS95)


# ---- every warning reaches the agent, not just a count (owner 2026-10-09) ----
# The Desktop return said 'audit-class warnings: 4 (source-unverified 4)' and
# put the text in build.log, which the agent cannot read; the consultant was
# therefore never told WHICH sources were unverified.
_LOG96 = [
    "WARN    [source-unverified] [audit-class, standalone: reported, not blocked] source 'alpha_key' is "
    "verification: research-text (registered from the research record, URL not independently verified) - "
    "verify the URL in a browser (cited by c901)",
    "WARN    [source-unverified] [audit-class, standalone: reported, not blocked] source 'bravo_key' is "
    "verification: research-text (cited by c902)",
    "WARN    [tier-unknown] [audit-class, standalone: reported, not blocked] source 'charlie_key' has no tier",
    "WARN    [run-context] STANDALONE run, no deck context (audit-class, standalone: reported, not blocked)",
]
_rep96 = _srv78.audit_report(_LOG96)
_txt96 = "\n".join(_rep96)
check("the first line is still the count, so nothing that read it before breaks",
      _rep96[0].startswith("audit-class warnings: 3 (source-unverified 2, tier-unknown 1)"))
check("each gate gets a line naming the source keys it is about",
      "source-unverified (2): alpha_key, bravo_key" in _txt96 and "tier-unknown (1): charlie_key" in _txt96)
check("and a line saying what the consultant can do about it",
      "record it with verify_sources" in _txt96 and "set it with update_source" in _txt96)
check("the agent is told to pass them on, because only the consultant can answer",
      "Tell the consultant about every warning above" in _txt96)
check("a page with no audit warnings says so in one line",
      _srv78.audit_report(["WARN    [x] something else"]) == ["audit-class warnings: 0"])
_many96 = ["WARN    [rule%02d] [audit-class, standalone: reported, not blocked] source 'k%02d' is bad" % (i, i)
           for i in range(60)]
_rm96 = "\n".join(_srv78.audit_report(_many96))
check("a page drowning in warnings is capped and says how many did not fit",
      len(_rm96) < _srv78.AUDIT_MAX_CHARS + 400 and "did not fit here" in _rm96 and "build.log" in _rm96)
check("render_page tells the agent to pass the warnings to the consultant",
      "TELL THE CONSULTANT about every one that asks for a decision" in _rp82
      and "Never summarise them as a count" in _rp82)

# ---- the consultant verifies a source, never the agent (owner 2026-10-09) ----
check("verify_sources is a public tool with a handler",
      "verify_sources" in _srv78.PUBLIC_TOOLS and "verify_sources" in _srv78.HANDLERS)
_vs96 = {t["name"]: t for t in _srv78.visible_tools()}["verify_sources"]["description"]
check("its description forbids the agent stamping its own reading",
      "NEVER call this because YOU read the source" in _vs96 and "The stamp is a person's, not yours" in _vs96)
check("and says what it unblocks",
      "BLOCKS a page meant for a client" in _vs96)
check("update_source documents no verification field",
      "verified_at" not in {t["name"]: t for t in _srv78.visible_tools()}["update_source"]["inputSchema"]["properties"])


# ---- the strip comes from the PLAN, never from the page (2026-10-12) ----
_pdp97 = {t["name"]: t for t in _srv78.visible_tools()}["propose_deck_plan"]["description"]
check("propose_deck_plan documents short_name and who chooses the words",
      "short_name (REQUIRED on every page that has " in _pdp97 and "The consultant chooses the words" in _pdp97)
check("and says the engine never shrinks one to fit",
      "never shrunk to fit" in _pdp97)
_pt97 = "\n".join(_srv78._plan_table([
    {"no": 1, "section": "S", "thesis": "T", "why_here": "W", "argument_shape": "parallel",
     "series": "the set", "short_name": "Phosphate", "candidates": ["headed_columns"],
     "evidence": [], "sources": [], "gaps": []},
    {"no": 2, "section": "S", "thesis": "T2", "why_here": "W", "argument_shape": "matrix",
     "series": None, "candidates": ["data_table"], "evidence": [], "sources": [], "gaps": []}]))
check("the plan table shows short_name on a series page and leaves it off a page with no series",
      "short_name: Phosphate" in _pt97 and _pt97.count("short_name") == 1)

print("selftest_mcp: %s" % ("PASS" if not fails else "FAIL (%d)" % len(fails)))
sys.exit(1 if fails else 0)
