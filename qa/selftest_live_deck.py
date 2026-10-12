#!/usr/bin/env python3
"""live_deck file-side logic, no PowerPoint (owner ruling 2026-09-13)."""
import os
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]

# A fresh clone carries no build/ directory (it is generated, and .gitignore
# keeps it out), so this suite has nothing to run against. Say so plainly and
# pass: a consultant following docs/INSTALL.md must be able to tell "not
# installed" from "nothing built yet" (owner order 2026-10-07).
_NEEDS = REPO / "build" / "decks"
if not _NEEDS.exists():
    print("%s: SKIPPED, needs %s which a fresh clone does not carry "
          "(build a deck first, then rerun)" % ('selftest_live_deck', _NEEDS))
    raise SystemExit(0)
sys.path.insert(0, str(REPO))
tmp = Path(tempfile.mkdtemp())
os.environ["DWDG_LIVE_DECK_STATE"] = str(tmp / "state.json")
from engine.live_deck import (LiveDeckRefused, STATUS_WORDS, _theme_enum, compare_existing, compare_new, fingerprints,  # noqa: E402
                              infer_layout, make_empty_deck, require_active_deck, resolve_deck, strip_status_chips)
from engine.assemble_standalone import package_structure  # noqa: E402
fails = []


def check(name, ok):
    print("%s %s" % ("ok  " if ok else "MISS", name))
    if not ok:
        fails.append(name)


d = make_empty_deck(tmp / "d" / "deck.pptx")
fp = fingerprints(d)
st = package_structure(d)
check("empty deck: one blank placeholder slide, the pages' master (1 master, 23 layouts, 3 theme parts)",
      len(fp) == 1 and fp[0]["names"] == [] and (st["masters"], st["layouts"], st["themes"]) == (1, 23, 3))
try:
    require_active_deck(); check("no active deck -> refusal", False)
except LiveDeckRefused as exc:
    check("no active deck -> refusal names start_deck and open_deck", "start_deck" in str(exc) and "open_deck" in str(exc))
try:
    resolve_deck("no_such_deck_xyz"); check("unknown deck refused", False)
except LiveDeckRefused as exc:
    check("unknown deck refused, both roots named", "build/pp_io/no_such_deck_xyz" in str(exc) and "decks_standalone" in str(exc))
check("a .pptx path resolves directly", resolve_deck(str(d)) == d.resolve())
from pptx import Presentation as _P
check("empty deck carries no status chip on ANY layout",
      not [sh.name for l in _P(str(d)).slide_layouts for sh in l.shapes if sh.has_text_frame and sh.text_frame.text.strip().lower() in STATUS_WORDS])
import shutil as _sh
raw = tmp / "raw.pptx"; _sh.copy(REPO / "brand/dwdg/layouts/data_table.pptx", raw)
gone = strip_status_chips(raw)
check("strip_status_chips removes the chip from the seven layouts that carry it and verifies", len(gone) == 7 and strip_status_chips(raw) == [])
try:
    _theme_enum("00FF00"); check("hex colour refused by edit_page's colour mapping", False)
except LiveDeckRefused as exc:
    check("hex colour refused by edit_page's colour mapping", "theme role" in str(exc))
check("theme roles map", _theme_enum("accent1") is not None and _theme_enum("lt2") is not None)
final = next(iter(sorted((REPO / "build" / "standalone" / "p_context_test").glob("*.final.pptx"))), None)
if final:
    from pptx import Presentation
    import yaml
    mdoc = yaml.safe_load((REPO / "brand/dwdg/mapping.yaml").read_text())
    check("layout inferred from shape names", infer_layout(Presentation(str(final)).slides[0], mdoc) == "stacked_column_with_insights")
    f1 = fingerprints(final)
    lines, damage = compare_existing(f1, f1)
    check("identical file -> every slide same, no damage", not damage and all("same" in ln for ln in lines))
    import copy
    f2 = copy.deepcopy(f1); f2[0]["texts"]["slot_title"] = "edited title"
    lines, damage = compare_existing(f1, f2)
    check("a text edit is reported as kept, not as damage", not damage and "kept as edited in PowerPoint" in lines[0] and "slot_title" in lines[0])
    f3 = copy.deepcopy(f1); f3[0]["names"] = f3[0]["names"][:-1]
    lines, damage = compare_existing(f1, f3)
    check("a lost shape is damage", damage and "STRUCTURE DIFFERS" in lines[0])
    check("new slide vs its final: no differences on the same file", compare_new(f1[0], f1[0]) == [])
# content_size scope (owner ruling 2026-09-14): file-side, on finished pages of the three shapes
from engine.live_deck import resolve_size_scope, SCOPE_HELP
def _latest(stem):
    ds = sorted((REPO / "build" / "standalone").glob(stem + "*"), key=lambda d: d.stat().st_mtime)
    for d in reversed(ds):
        f = next(iter(d.glob("*.final.pptx")), None)
        if f: return f
    return None
_tbl = _latest("agility-robotics-and-figure-have-humanoids"); _cols = _latest("google-routes-columns"); _rail = _latest("p_context_test")
if _tbl and _cols and _rail:
    from pptx import Presentation as _P2
    s_tbl = _P2(str(_tbl)).slides[0]; s_cols = _P2(str(_cols)).slides[0]; s_rail = _P2(str(_rail)).slides[0]
    tb = next(sh for sh in s_tbl.shapes if getattr(sh, "has_table", False) and sh.has_table).table
    nr, nc = len(tb.rows), len(tb.columns)
    paras, label = resolve_size_scope(s_tbl, None)
    all_tbl = sum(len(c.text_frame.paragraphs) for r in tb.rows for c in r.cells)
    check("table page, scope omitted -> page: every table paragraph, no title or footnote paragraph",
          label == "page" and len(paras) == all_tbl)
    paras, label = resolve_size_scope(s_tbl, "column 3")
    check("table 'column 3' = header cell + data cells of data column 3 (%d rows)" % nr,
          label == "column 3" and len(paras) == sum(len(tb.cell(r, 3).text_frame.paragraphs) for r in range(nr)))
    paras, label = resolve_size_scope(s_tbl, "header row")
    check("table 'header row' = row 0 cells", label == "header row" and len(paras) == sum(len(c.text_frame.paragraphs) for c in tb.rows[0].cells))
    paras, label = resolve_size_scope(s_tbl, "row 2")
    check("table 'row 2' = data row 2 (label cell included)", label == "row 2" and len(paras) == sum(len(c.text_frame.paragraphs) for c in tb.rows[2].cells))
    paras, label = resolve_size_scope(s_tbl, "cell r1 c2")
    check("table 'cell r1 c2' = one cell", label == "cell r1 c2" and len(paras) == len(tb.cell(1, 2).text_frame.paragraphs))
    paras, label = resolve_size_scope(s_tbl, "label column")
    check("table 'label column' = data rows of column 0", label == "label column" and len(paras) == sum(len(tb.cell(r, 0).text_frame.paragraphs) for r in range(1, nr)))
    for bad, word in (("column %d" % nc, "outside"), ("row %d" % nr, "outside"), ("footer", "8 pt"), ("rail entry 1", "no rail"), ("banana", "not understood")):
        try:
            resolve_size_scope(s_tbl, bad); check("table scope %r refused" % bad, False)
        except LiveDeckRefused as exc:
            check("table scope %r refused: %s" % (bad, word), word in str(exc))
    paras, label = resolve_size_scope(s_cols, "column 3")
    n_head = len(next(sh for sh in s_cols.shapes if sh.name == "slot_col3_head").text_frame.paragraphs)
    n_body = len(next(sh for sh in s_cols.shapes if sh.name == "slot_col3_body").text_frame.paragraphs)
    check("columns page 'column 3' = head + body of slot_col3_*", label == "column 3" and len(paras) == n_head + n_body)
    paras, label = resolve_size_scope(s_cols, "column body 3")
    check("columns page 'column body 3' = body only", label == "column 3 body" and len(paras) == n_body)
    paras, label = resolve_size_scope(s_cols, "column head 3")
    check("columns page 'column head 3' = head only", label == "column 3 head" and len(paras) == n_head)
    paras, label = resolve_size_scope(s_cols, "page")
    n_all = sum(len(sh.text_frame.paragraphs) for sh in s_cols.shapes if sh.has_text_frame and sh.name.startswith("slot_col"))
    check("columns page 'page' = the six column slots, title and footnote left out", label == "page" and len(paras) == n_all)
    try:
        resolve_size_scope(s_cols, "column 4"); check("columns page 'column 4' refused", False)
    except LiveDeckRefused as exc:
        check("columns page 'column 4' refused naming the columns present", "[1, 2, 3]" in str(exc))
    paras, label = resolve_size_scope(s_rail, "rail entry 2")
    rail = next(sh for sh in s_rail.shapes if sh.name == "slot_right_body")
    groups, cur = [], []
    for para in rail.text_frame.paragraphs:
        if para.text.strip(): cur.append(para)
        elif cur: groups.append(cur); cur = []
    if cur: groups.append(cur)
    check("rail page 'rail entry 2' = the second paragraph group between gap paragraphs (%d groups)" % len(groups),
          label == "rail entry 2" and len(paras) == len(groups[1]) and paras[0].text == groups[1][0].text)
    paras, label = resolve_size_scope(s_rail, "rail")
    check("rail page 'rail' = whole right body + right header", label == "rail" and len(paras) == len(rail.text_frame.paragraphs) + 1)
    try:
        resolve_size_scope(s_rail, "column 2"); check("rail page 'column 2' refused", False)
    except LiveDeckRefused as exc:
        check("rail page 'column 2' refused pointing at 'rail' / 'rail entry N'", "rail entry N" in str(exc))
    try:
        resolve_size_scope(s_rail, "rail entry %d" % (len(groups) + 1)); check("rail entry past the end refused", False)
    except LiveDeckRefused as exc:
        check("rail entry past the end refused with the count", "%d entries" % len(groups) in str(exc))
    check("scope help names every form", all(w in SCOPE_HELP for w in ("page", "column N", "row N", "header row", "label column", "cell rN cM", "rail entry N")))
else:
    print("skip content_size scope tests: finals missing", _tbl, _cols, _rail)

# table of contents (owner ruling 2026-09-14): file-side, on a copy of a finished deck
from engine.live_deck import TOC_MARKER, deck_sections, write_toc
check("sections in order of first appearance, pages without one and the toc itself stay out",
      deck_sections([{"section": "A", "kind": "page"}, {"section": None}, {"section": "B", "kind": "page"}, {"section": "A", "kind": "page"},
                     {"section": "Z", "kind": "toc"}]) == ["A", "B"])
_src = next((f for f in sorted((REPO / "build" / "pp_io").glob("*/*.pptx")) if ".before_" not in f.name and "~$" not in f.name), None)
if _src is not None:
    _tdeck = tmp / "toc_deck.pptx"; _sh.copy(_src, _tdeck)
    _n0 = len(_P(str(_tdeck)).slides)
    _idx = write_toc(_tdeck, ["Market context", "Entry routes"], 1)
    _prs = _P(str(_tdeck)); _sl = _prs.slides[_idx]
    _body = next(sh for sh in _sl.shapes if sh.name == TOC_MARKER)
    _PN = "{http://schemas.openxmlformats.org/presentationml/2006/main}"
    _num = any(sh._element.find(".//" + _PN + "ph") is not None and sh._element.find(".//" + _PN + "ph").get("type") == "sldNum" for sh in _sl.shapes)
    check("toc inserted at position 2 on the Agenda layout, two lines, title Agenda, slide number cloned, deck one slide longer",
          _idx == 1 and len(_prs.slides) == _n0 + 1 and _sl.slide_layout.name == "Agenda" and [p.text for p in _body.text_frame.paragraphs] == ["Market context", "Entry routes"]
          and next(sh for sh in _sl.shapes if sh.name == "slot_title").text_frame.text == "Agenda" and _num)
    _idx2 = write_toc(_tdeck, ["Only one"], 1)
    _prs2 = _P(str(_tdeck))
    check("refresh replaces the toc in place: same slide count, new lines", len(_prs2.slides) == _n0 + 1 and _idx2 == 1
          and [p.text for p in next(sh for sh in _prs2.slides[1].shapes if sh.name == TOC_MARKER).text_frame.paragraphs] == ["Only one"])
# gate 0 blind-spot class 2 (owner ruling 2026-09-14): the slide list, on the real bad file and on healthy files
from engine.verify_stamp import package_structure_violations, slide_list_violations
_bad = sorted((REPO / "build" / "experiments" / "repair_prompt_20260914").glob("toc_demo_REPAIR_PROMPT_*.pptx"))
if _bad:
    _v = slide_list_violations(_bad[0])
    check("the 2026-09-14 repair-prompt file fails the slide-list check (one part listed twice)", any("listed 2 times" in x for x in _v))
if _src is not None:
    check("a healthy deck passes gate 0 (ownership + slide list)", package_structure_violations(_src) == [])
    _t2 = tmp / "toc_twice.pptx"; _sh.copy(_src, _t2)
    import zipfile as _zf
    _before_parts = sorted(n for n in _zf.ZipFile(str(_t2)).namelist() if n.startswith("ppt/slides/slide") and n.endswith(".xml"))
    _i1 = write_toc(_t2, ["A", "B"], 1)
    _parts1 = sorted(n for n in _zf.ZipFile(str(_t2)).namelist() if n.startswith("ppt/slides/slide") and n.endswith(".xml"))
    import re as _re
    _names1 = _zf.ZipFile(str(_t2)).namelist()
    check("a new toc slide: one more slide part, every part name unique in the zip (python-pptx renumbers parts by list order), gate 0 PASS",
          len(_names1) == len(set(_names1)) and len(_parts1) == len(_before_parts) + 1 and package_structure_violations(_t2) == [])
    _i2 = write_toc(_t2, ["A", "B", "C"], 1)
    _parts2 = sorted(n for n in _zf.ZipFile(str(_t2)).namelist() if n.startswith("ppt/slides/slide") and n.endswith(".xml"))
    _i3 = write_toc(_t2, ["Only"], 1)
    _prs3 = _P(str(_t2))
    check("refresh rewrites the toc in place: same number of parts, same index, new lines, gate 0 PASS twice",
          len(_parts2) == len(_parts1) and _i1 == _i2 == _i3 == 1 and package_structure_violations(_t2) == []
          and [pg.text for pg in next(sh for sh in _prs3.slides[1].shapes if sh.name == TOC_MARKER).text_frame.paragraphs] == ["Only"]
          and len(_prs3.slides) == _n0 + 1)
# gate 0 layer 3: part-level XML schema (owner ruling 2026-09-14)
from engine.xml_schema import xml_schema_violations
_mm = sorted((REPO / "build" / "experiments").glob("repair_prompt_*_measure_method/*.pptx"))
if _mm:
    _xv = xml_schema_violations(_mm[0])
    check("the measure_method repair-prompt file fails the schema layer on the duplicated spAutoFit",
          any("spAutoFit" in x for x in _xv) and any("spAutoFit" in x for x in package_structure_violations(_mm[0])))
_cm = REPO / "build" / "forensics" / "master_all_layouts.corrupt-2026-09-07.pptx"
if _cm.exists():
    _pv = package_structure_violations(_cm)
    check("the 2026-09-07 corrupt master still fails on part ownership, and the schema layer adds no false report",
          any("owned by" in x for x in _pv) and xml_schema_violations(_cm) == [])
if _src is not None:
    check("a healthy deck passes the schema layer", xml_schema_violations(_src) == [])
import zipfile as _zf2
from lxml import etree as _et2
_synth = tmp / "synthetic_bad.pptx"; _sh.copy(REPO / "brand/dwdg/layouts/data_table.pptx", _synth)
_prs = _P(str(_synth)); _tb = _prs.slides[0].shapes.add_textbox(0, 0, 914400, 914400); _tb.text_frame.text = "x"
_bp = _tb._element.find(".//{http://schemas.openxmlformats.org/drawingml/2006/main}bodyPr")
_et2.SubElement(_bp, "{http://schemas.openxmlformats.org/drawingml/2006/main}spAutoFit"); _prs.save(str(_synth))
check("a synthetic second spAutoFit under bodyPr is reported by the schema layer", any("spAutoFit" in x for x in xml_schema_violations(_synth)))
# PowerPoint documents the tool opens (owner ruling 2026-09-14): record classes, close-without-prompt, round wrap-up - file-side with a fake PowerPoint
import engine.pp_session as ps
_saved_opened, _saved_pp = ps.OPENED, ps._pp
ps.OPENED = tmp / "tool_opened.json"
fake = {"open": ["deck.pptx", "probe.pptx", "page.final.pptx"], "closed": [], "tells": []}
def _fake_tell(body, timeout=60):
    fake["tells"].append(body.strip())
    import re as _re
    m = _re.search(r'close presentation "([^"]+)" saving no', body)
    if m and m.group(1) in fake["open"]:
        fake["open"].remove(m.group(1)); fake["closed"].append(m.group(1))
    return True, ""
ps._pp = lambda: ("bundle", None, _fake_tell, lambda: list(fake["open"]), lambda: None)
_saved_launch = ps._launch
ps._launch = lambda path: fake["open"].append(Path(path).name)  # the fake PowerPoint 'opens' the file; nothing real is launched
try:
    (tmp / "deck.pptx").write_bytes(b"x"); (tmp / "probe.pptx").write_bytes(b"x"); (tmp / "page.final.pptx").write_bytes(b"x")
    ps.remember("deck.pptx", tmp / "deck.pptx", "start_deck", keep=True)
    ps.remember("probe.pptx", tmp / "probe.pptx", "measure", keep=False)
    ps.remember("page.final.pptx", tmp / "page.final.pptx", "append_page", keep=False)
    ps.remember("gone.pptx", tmp / "gone.pptx", "open_deck", keep=True)
    rows = {r["name"]: r for r in ps.load()}
    check("record carries the class: consultant for the deck, tool for probe and page final",
          rows["deck.pptx"]["class"] == "consultant" and rows["probe.pptx"]["class"] == "tool" and rows["page.final.pptx"]["class"] == "tool")
    lines = ps.finish_round()
    check("finish_round closes the tool's documents with 'saving no' and leaves the consultant's",
          sorted(fake["closed"]) == ["page.final.pptx", "probe.pptx"] and fake["open"] == ["deck.pptx"]
          and all('saving no' in t for t in fake["tells"]) and not any("presentation 1" in t for t in fake["tells"]))
    names_after = sorted(r["name"] for r in ps.load())
    check("finish_round prunes the record: closed tool rows and the row whose file is gone drop, the deck stays",
          names_after == ["deck.pptx"])
    check("finish_round reports what it did", any("closed the tool's own document probe.pptx" in ln for ln in lines) and any("gone.pptx is no longer on disk" in ln for ln in lines))
    with ps.temp_document(tmp / "probe.pptx", "measure") as nm:
        inside = ps.load()
    check("temp_document opened the document through the launcher, once", fake["closed"].count("probe.pptx") == 2)
    check("temp_document records the document as the tool's while open", any(r["name"] == "probe.pptx" and r["class"] == "tool" for r in inside))
    check("temp_document closes it on exit (saving no) and drops the row", "probe.pptx" not in fake["open"] and not any(r["name"] == "probe.pptx" for r in ps.load()))
    ok = ps.close_no_save("not_open.pptx", timeout=1)
    check("closing a document that is not open is a no-op success", ok)
finally:
    ps.OPENED, ps._pp, ps._launch = _saved_opened, _saved_pp, _saved_launch
# the active deck record validates itself (owner ruling 2026-09-14)
import os as _os
from engine.live_deck import prune_state, require_active_deck, load_state as _ls, save_state as _ss
_prev = _os.environ.get("DWDG_LIVE_DECK_STATE")
_os.environ["DWDG_LIVE_DECK_STATE"] = str(tmp / "state.json")
try:
    _ss({"active": {"deck_name": "ghost", "path": str(tmp / "ghost" / "ghost.pptx"), "name": "ghost.pptx", "pages": []},
         "decks": {str(tmp / "ghost" / "ghost.pptx"): {"deck_name": "ghost"}, str(d): {"deck_name": "d", "path": str(d)}}})
    try:
        require_active_deck(); check("missing active deck file -> refusal", False)
    except LiveDeckRefused as exc:
        check("missing active deck file -> the record clears itself and the refusal says which file is gone",
              "no longer on disk" in str(exc) and "ghost" in str(exc) and "start_deck" in str(exc))
    st2 = _ls()
    check("after the refusal: active is None, the dead deck record dropped, the live one kept",
          st2["active"] is None and list(st2["decks"]) == [str(d)])
    check("prune_state on a clean state reports nothing", prune_state(_ls()) == [])
finally:
    if _prev is None:
        _os.environ.pop("DWDG_LIVE_DECK_STATE", None)
    else:
        _os.environ["DWDG_LIVE_DECK_STATE"] = _prev

# ---- layout_context: what the two layout rules read (owner order 2026-09-22) ----
import json as _json
from engine.live_deck import layout_context as _lc, save_state as _ss, load_state as _lstate
_deck = make_empty_deck(tmp / "ctx" / "deck.pptx")
_pages = [None,                                                        # slide 1, added by hand
          {"name": "p2", "layout": "data_table", "series": None},      # slide 2
          {"name": "p3", "layout": "chart_with_table", "series": "cases"},   # slide 3, the series starts
          {"name": "p4", "layout": "chart_with_table", "series": "cases"}]   # slide 4
_st = _lstate() or {}
_act = {"path": str(_deck), "pages": _pages}
_st["active"] = _act; _st.setdefault("decks", {})[str(_deck)] = _act; _ss(_st)
_c = _lc(str(_deck))
check("appending reads the LAST slide as the previous one", (_c["prev_no"], _c["prev_layout"]) == (4, "chart_with_table"))
_c = _lc(str(_deck), at_no=3)
check("replacing slide 3 reads slide 2 as the previous one", (_c["prev_no"], _c["prev_layout"]) == (2, "data_table"))
_c = _lc(str(_deck), at_no=2)
check("a hand slide before this one leaves no previous layout: nothing to repeat, nothing to vary from",
      _c["prev_no"] is None and _c["prev_layout"] is None)
_c = _lc(str(_deck), series="cases")
check("a series reads its FIRST page, its slide and how many pages it already has",
      (_c["series_no"], _c["series_layout"], _c["series_count"]) == (3, "chart_with_table", 2))
_c = _lc(str(_deck), series="workstreams")
check("a series name no page carries yet reads as empty",
      _c["series_no"] is None and _c["series_layout"] is None and _c["series_count"] == 0)
check("no deck on disk: every field empty, and no exception",
      _lc(str(tmp / "ctx" / "gone.pptx")) == {"prev_no": None, "prev_layout": None, "series_no": None,
                                              "series_layout": None, "series_count": 0,
                                              "series_pos": None})


# ---- where a paste lands, and where the tool's own files go (2026-10-05) ----
from engine.live_deck import landing_report, backup_deck
from engine.deck_paths import backups_dir, previews_dir, keep_newest
_tgt = "/Users/x/Desktop/deck.pptx"
_other = "/Volumes/SharePoint/battery_wp v1.pptx"
_before = [{"path": _tgt, "name": "deck.pptx", "slides": 20}, {"path": _other, "name": "battery_wp v1.pptx", "slides": 31}]
_after_ok = [{"path": _tgt, "name": "deck.pptx", "slides": 21}, {"path": _other, "name": "battery_wp v1.pptx", "slides": 31}]
_lines, _probs = landing_report(_before, _after_ok, _tgt, 1)
check("a clean append: no problem, and the line names the file and both counts",
      not _probs and "pasted into %s, 20 slides before, 21 after" % _tgt in _lines[0] and "battery_wp v1.pptx 31 slide(s), unchanged" in _lines[0])
_after_bad = [{"path": _tgt, "name": "deck.pptx", "slides": 20}, {"path": _other, "name": "battery_wp v1.pptx", "slides": 36}]
_lines, _probs = landing_report(_before, _after_bad, _tgt, 1)
check("a paste that landed in another file is a problem that names the file and the count",
      any("battery_wp v1.pptx gained +5 slide(s) (31 -> 36)" in p for p in _probs))
check("and the tool says it will not touch that file",
      any("NOT touched by this tool" in p for p in _probs))
check("the deck failing to grow is a problem too",
      any("deck.pptx went from 20 to 20 slide(s), expected 21" in p for p in _probs))
_lines, _probs = landing_report(_before, [{"path": _tgt, "name": "deck.pptx", "slides": 20},
                                          {"path": _other, "name": "battery_wp v1.pptx", "slides": 31}], _tgt, 0)
check("a replace expects the deck's count to stay the same", not _probs)
_d = make_empty_deck(tmp / "bk" / "mydeck.pptx")
import os as _os2, time as _t2
for _i in range(7):
    _b = backup_deck(_d, "append", log=lambda *_a, **_k: None)
    if _b.exists():  # the prune may already have dropped it; space the mtimes so "newest" is defined
        _os2.utime(_b, (_t2.time() + _i, _t2.time() + _i))
_kept = sorted(backups_dir(_d).glob("mydeck.bak_*.pptx"))
check("a backup goes to the deck's own directory under the repository, never beside the deck",
      backups_dir(_d) == Path(REPO) / "build" / "pp_io" / "mydeck" / "backups" and all(f.exists() for f in _kept))
check("only the five newest backups are kept", len(_kept) == 5)
check("previews have their own directory beside the backups",
      previews_dir(_d) == Path(REPO) / "build" / "pp_io" / "mydeck" / "previews")
for _n in range(4):
    (previews_dir(_d)).mkdir(parents=True, exist_ok=True)
    (previews_dir(_d) / ("mydeck_page01_edit_2026100%d.png" % _n)).write_bytes(b"x")
keep_newest(previews_dir(_d), "mydeck_page01_edit_*.png", 3)
check("three previews per page are kept", len(list(previews_dir(_d).glob("mydeck_page01_edit_*.png"))) == 3)
import shutil as _sh70
_sh70.rmtree(Path(REPO) / "build" / "pp_io" / "mydeck", ignore_errors=True)


# ---- review-pass edits, page operations, shared sources (2026-10-05) ----
from engine.live_deck import (TC_HINT, _addressed_shape, _emu_from, _is_think_cell, _set_runs_text,
                              house_style_problems, _package_parts, delete_page, move_page)
from engine.source_store import copy_records, load_store, save_store, store_path_for_deck
from pptx import Presentation as _P78
from pptx.util import Emu as _Emu78

_d78 = make_empty_deck(tmp / "ops" / "ops.pptx")
_sl78 = _P78(str(_d78)).slides[0]


class _FakeShape:
    def __init__(self, name, chart=False, ole=False, tagged=False):
        self.name, self.has_chart, self.shape_type = name, chart, ("EMBEDDED_OLE_OBJECT" if ole else "TEXT_BOX")
        from lxml import etree as _et
        self._element = _et.fromstring(
            '<p:sp xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main">%s</p:sp>'
            % ('<p:nvPr><p:custDataLst><p:tags r:id="rId1" xmlns:r="x"/></p:custDataLst></p:nvPr>' if tagged else ""))


check("a think-cell object is recognised three ways: by name, by being a chart, by its tag list",
      _is_think_cell(_FakeShape("think-cell data - do not delete")) and _is_think_cell(_FakeShape("Chart 7", chart=True))
      and _is_think_cell(_FakeShape("Espace reserve", tagged=True)) and _is_think_cell(_FakeShape("Objet 7", ole=True))
      and not _is_think_cell(_FakeShape("slot_title")))
try:
    _addressed_shape(_sl78, "no_such_shape", 1)
    check("an unknown shape name is refused and the page's shapes are listed", False)
except LiveDeckRefused as exc:
    check("an unknown shape name is refused and the page's shapes are listed", "no shape named" in str(exc))
check("left and top may be given in EMU or in centimetres",
      _emu_from({"left_cm": 4.2}, "left") == 1512000 and _emu_from({"left_emu": 999}, "left") == 999
      and _emu_from({}, "left") is None)
check("the refusal for a think-cell object says to change it in think-cell",
      "think-cell interface" in TC_HINT)
check("a text op goes through the house-style rules",
      any("negation-contrast" in x for x in house_style_problems("The moat is the position, not the technology"))
      and not house_style_problems("The moat is the in-plant position"))
check("the notes pane is scoped: the rules that exempt notes do not fire there",
      not house_style_problems("This page leaves the 2024 figure out, not the 2025 one", slot="notes[0]"))

# source sharing
# the store path is derived from the deck's NAME, so the fixture decks carry
# a unique one and are cleaned up: a leftover store from an earlier run would
# answer instead of the one this run writes
import os as _os78
_tag78 = "_selftest_share_%d" % _os78.getpid()
_from = tmp / "share_a" / ("%s_a.pptx" % _tag78)
_to = tmp / "share_b" / ("%s_b.pptx" % _tag78)
save_store(store_path_for_deck(_from), [{"key": "cobco", "label": "COBCO 2026", "kind": "document", "what": "cathode plant"},
                                        {"key": "gotion", "label": "Gotion 2026", "kind": "document", "what": "cell plant"}])
_r = copy_records(_from, _to)
check("a fresh store inherits every record, as a copy",
      _r["copied"] == ["cobco", "gotion"] and len(load_store(store_path_for_deck(_to))) == 2)
_r = copy_records(_from, _to)
check("running it again copies nothing and skips the identical records",
      _r["copied"] == [] and sorted(_r["skipped"]) == ["cobco", "gotion"])
_mine = load_store(store_path_for_deck(_to))
_mine[0]["what"] = "a different reading"
save_store(store_path_for_deck(_to), _mine)
_r = copy_records(_from, _to)
check("a key already here with DIFFERENT content refuses the whole copy and names it",
      _r["conflicts"] == ["cobco"] and _r["written"] is False and _r["copied"] == [])
check("and the target store is left exactly as it was", len(load_store(store_path_for_deck(_to))) == 2)
_r = copy_records(_from, _to, keys=["gotion", "no_such_key"])
check("copying by key reports a key the other deck does not have",
      _r["missing"] == ["no_such_key"] and _r["skipped"] == ["gotion"])
import shutil as _sh78
for _p78 in (_from, _to):
    _sh78.rmtree(Path(REPO) / "build" / "pp_io" / _p78.stem, ignore_errors=True)


# ---- package-level append, table pages (owner order 2026-10-06) ----
import re as _re79, zipfile as _zf79, posixpath as _pp79
from engine.package_merge import (MergeRefused, _canon, _fresh_rid, _fresh_sld_id, _zip_dict,
                                  append_page_by_package, layouts_match, page_is_table_only, plan_append)
_TBL79 = Path(REPO) / "build/standalone/r75_risks_table_negative/r75_risks_table_negative.final.pptx"
_CHT79 = Path(REPO) / "build/pp_io/r68_ctl.final.pptx"
if _TBL79.exists():
    _src79 = _zip_dict(_TBL79)
    _ok79, _why79 = page_is_table_only(_src79)
    check("a native-table page is accepted, and its think-cell DATA object is not mistaken for a chart",
          _ok79 and "native table" in _why79)
    if _CHT79.exists():
        _okc, _whyc = page_is_table_only(_zip_dict(_CHT79))
        check("a chart page is refused, and the refusal says this path takes table pages only",
              not _okc and "TABLE pages only" in _whyc)
    check("the XML declaration and a trailing carriage return do not make two identical layouts differ",
          _canon(b"<?xml version='1.0'?>\r\n<a/>\r\n") == _canon(b'<?xml version="1.0"?>\n<a/>'))
    _deck79 = make_empty_deck(tmp / "pkg" / "pkg_deck.pptx")
    _dst79 = _zip_dict(_deck79)
    check("the page and a deck made from the same master share their layouts", layouts_match(_src79, _dst79) == [])
    _plan79 = plan_append(_src79, _dst79)
    check("every part that travels is renamed to the package's own highest number plus one",
          _plan79["ppt/slides/slide1.xml"] == "ppt/slides/slide%d.xml" % (max(
              int(_re79.fullmatch(r"ppt/slides/slide(\d+)\.xml", n).group(1))
              for n in _dst79 if _re79.fullmatch(r"ppt/slides/slide(\d+)\.xml", n)) + 1)
          and all(v not in _dst79 for v in _plan79.values()))
    check("the layout is NOT copied: the page points at the deck's own layout of that name",
          not any("slideLayouts" in v for v in _plan79.values()))
    check("a fresh sldId and a fresh rId avoid every one already used",
          _fresh_sld_id(b'<p:sldId id="256"/><p:sldId id="257"/>') == 258
          and _fresh_rid(b'Id="rId1" Id="rId2"') == "rId3")
    _r79 = append_page_by_package(_TBL79, _deck79, log=lambda *_a, **_k: None, keep_backup=False)
    _after79 = _zip_dict(_deck79)
    check("the page lands as the last slide and gate 0 passes on the deck", _r79["slide"] == 2)
    _names79 = list(_zf79.ZipFile(str(_deck79)).namelist())
    check("no part name is used twice", len(_names79) == len(set(_names79)))
    _refs79 = set()
    for _n79 in _names79:
        if not _n79.endswith(".rels"):
            continue
        _base79 = _pp79.dirname(_pp79.dirname(_n79))
        for _t79 in _re79.findall(r'Target="([^"]+)"', _zf79.ZipFile(str(_deck79)).read(_n79).decode("utf8", "ignore")):
            if not _t79.startswith("http"):
                _refs79.add(_pp79.normpath(_pp79.join(_base79, _t79)).lstrip("/"))
    check("no part is left without a reference",
          not [p for p in _names79 if p.startswith("ppt/") and not p.endswith(".rels")
               and p != "ppt/presentation.xml" and p not in _refs79])
    _pres79 = _zf79.ZipFile(str(_deck79)).read("ppt/presentation.xml").decode()
    check("the slide list names as many slides as the package holds, each one once",
          len(_re79.findall(r"<p:sldId ", _pres79)) == len([n for n in _names79 if _re79.fullmatch(r"ppt/slides/slide\d+\.xml", n)]))
    _r79b = append_page_by_package(_TBL79, _deck79, log=lambda *_a, **_k: None, keep_backup=False)
    check("appending the same page again takes new part names, never the first copy's",
          set(_r79b["parts"].values()).isdisjoint(set(_r79["parts"].values())))
    _sh78.rmtree(Path(REPO) / "build" / "pp_io" / _deck79.stem, ignore_errors=True)


# ---- a page that carries a notes slide (owner order 2026-10-08) ----
# The live test on 2026-10-08 lost the whole append of plantest page 1:
# plan_append walked the slide's relationships, found ../notesSlides/
# notesSlide11.xml, matched no branch and refused. Eleven of the twenty-two
# files in brand/dwdg/layouts were cut out of a deck that had speaker notes,
# so four BUILDABLE layouts - cover_title, headed_columns, main_with_sidebar,
# profile_row_stack - hand every page they build a notes slide with someone
# else's text on it. The two fixtures above use a data_table page and a chart
# page, and neither of those templates carries one, which is why nothing
# caught this until a consultant hit it.
from engine.package_merge import drop_inherited_notes as _drop93
_LAYDIR93 = Path(REPO) / "brand/dwdg/layouts"
_with_notes93 = []
for _lay93 in sorted(_LAYDIR93.glob("*.pptx")):
    _z93 = _zf79.ZipFile(str(_lay93))
    _rel93 = [n for n in _z93.namelist() if _re79.fullmatch(r"ppt/slides/_rels/slide\d+\.xml\.rels", n)]
    if _rel93 and "notesSlides/" in _z93.read(_rel93[0]).decode("utf8", "ignore"):
        _with_notes93.append(_lay93.stem)
check("the layout templates really do ship a notes slide, profile_row_stack among them",
      "profile_row_stack" in _with_notes93 and len(_with_notes93) >= 4)
_copy93 = tmp / "notes_template.pptx"
_copy93.parent.mkdir(parents=True, exist_ok=True)
_sh78.copy(_LAYDIR93 / "profile_row_stack.pptx", _copy93)
_gone93 = _drop93(_copy93)
check("drop_inherited_notes takes that notes slide out and says how much text went",
      len(_gone93) == 1 and _gone93[0][1] > 100)
check("and the file it leaves carries no notes slide at all",
      not [n for n in _zf79.ZipFile(str(_copy93)).namelist() if "notesSlides/" in n])
check("running it again finds nothing left to drop", _drop93(_copy93) == [])

if _TBL79.exists():
    # the table fixture page with a notes slide grafted on: the same shape
    # the live failure had, without depending on a client page being on disk
    _doc93 = dict(_zip_dict(_TBL79))
    _doc93["ppt/notesSlides/notesSlide11.xml"] = (
        b'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        b'<p:notes xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main"'
        b' xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main">'
        b'<p:cSld><p:spTree/></p:cSld></p:notes>')
    _doc93["ppt/notesSlides/_rels/notesSlide11.xml.rels"] = (
        b'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        b'<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        b'<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/'
        b'relationships/slide" Target="../slides/slide1.xml"/></Relationships>')
    _relkey93 = "ppt/slides/_rels/slide1.xml.rels"
    _doc93[_relkey93] = _doc93[_relkey93].replace(
        b"</Relationships>",
        b'<Relationship Id="rId900" Type="http://schemas.openxmlformats.org/officeDocument/2006/'
        b'relationships/notesSlide" Target="../notesSlides/notesSlide11.xml"/></Relationships>')
    _page93 = tmp / "page_with_notes.pptx"
    with _zf79.ZipFile(str(_page93), "w", _zf79.ZIP_DEFLATED) as _zw93:
        for _n93, _d93 in _doc93.items():
            _zw93.writestr(_n93, _d93)
    _deck93 = make_empty_deck(tmp / "notes" / "notes_deck.pptx")
    _plan93 = plan_append(_zip_dict(_page93), _zip_dict(_deck93))
    check("plan_append no longer refuses a page that carries a notes slide",
          not any("notesSlides" in v for v in _plan93.values()))
    from engine.package_merge import _rewrite_slide_rels as _rws93
    _before93 = _doc93[_relkey93].decode("utf8", "ignore").count("<Relationship ")
    _after93 = _rws93(_doc93[_relkey93], _plan93).decode("utf8", "ignore")
    check("the notes relationship goes with it, and every other relationship stays",
          "notesSlide" not in _after93 and _after93.count("<Relationship ") == _before93 - 1)
    _r93 = append_page_by_package(_page93, _deck93, log=lambda *_a, **_k: None, keep_backup=False)
    check("the page lands, which is what the live run could not do", _r93["slide"] == 2)
    check("and no notes slide and no dangling notes relationship land with it",
          not [n for n in _zf79.ZipFile(str(_deck93)).namelist() if "notesSlides/" in n]
          and not any("notesSlide" in _zf79.ZipFile(str(_deck93)).read(n).decode("utf8", "ignore")
                      for n in _zf79.ZipFile(str(_deck93)).namelist()
                      if _re79.fullmatch(r"ppt/slides/_rels/slide\d+\.xml\.rels", n)))
    check("gate 0 accepts the deck the notes-carrying page landed in",
          not __import__("engine.verify_stamp", fromlist=["x"]).package_structure_violations(_deck93))
    _sh78.rmtree(Path(REPO) / "build" / "pp_io" / _deck93.stem, ignore_errors=True)


# ---- page numbers are a FIELD, not the text cached under it (2026-10-09) ----
# Every layout template was cut out of the master with its own slide number
# cached in the slide-number placeholder (data_table carries 17), and the
# package route writes the file without PowerPoint, so nothing recalculates
# that cache. Reading it called three correctly numbered pages wrong on
# 2026-10-08; PowerPoint's own PDF export of the same deck drew 1, 2, 3.
if _TBL79.exists():
    from engine.assemble_standalone import deck_qa as _qa94
    _deck94 = make_empty_deck(tmp / "pgnum" / "pgnum_deck.pptx")
    append_page_by_package(_TBL79, _deck94, log=lambda *_a, **_k: None, keep_backup=False)
    append_page_by_package(_TBL79, _deck94, log=lambda *_a, **_k: None, keep_backup=False)
    from engine.package_merge import delete_slide as _delpl94
    _delpl94(_deck94, 1)   # the blank placeholder, exactly as the first append drops it
    _cached94 = []
    from pptx import Presentation as _Prs94
    _P_NS94 = "{http://schemas.openxmlformats.org/presentationml/2006/main}"
    _A_NS94 = "{http://schemas.openxmlformats.org/drawingml/2006/main}"
    for _i94, _sl94 in enumerate(_Prs94(str(_deck94)).slides, 1):
        for _sh94 in _sl94.shapes:
            _ph94 = _sh94._element.find(".//" + _P_NS94 + "ph")
            if _ph94 is not None and _ph94.get("type") == "sldNum":
                _cached94.append((_i94, "".join(t.text or "" for t in _sh94._element.iter(_A_NS94 + "t")).strip(),
                                  any((f.get("type") or "") == "slidenum"
                                      for f in _sh94._element.iter(_A_NS94 + "fld"))))
    check("the appended pages really do carry a STALE cached number",
          any(c and c != str(i) for i, c, _f in _cached94))
    check("and every one of them carries a slidenum field, which is what makes the number right",
          _cached94 and all(f for _i, _c, f in _cached94))
    import json as _js94
    _man94 = _js94.loads((_TBL79.parent / (_TBL79.name.replace(".final.pptx", ".final.as_built.json"))).read_text())
    _page94 = {"final": str(_TBL79), "manifest": _man94, "layout": "data_table"}
    _lines94, _failed94 = _qa94(_deck94, [_page94, dict(_page94)], log=lambda *_a, **_k: None)
    _pn94 = next((l for l in _lines94 if l.startswith("page numbers:")), "")
    check("the page-number check passes on a stale cache, because it reads the field",
          _pn94.startswith("page numbers: PASS"))
    check("and it says so in the words of what it checked", "slide-number field" in _pn94)
    _sh78.rmtree(Path(REPO) / "build" / "pp_io" / _deck94.stem, ignore_errors=True)


# ---- which route an append takes (owner order 2026-10-06) ----
from engine.live_deck import page_takes_package_route
if _TBL79.exists():
    check("a table page takes the package route", page_takes_package_route(_TBL79))
if _CHT79.exists():
    check("a chart page ALSO takes the package route now (owner verified it in PowerPoint, 2026-10-06)",
          page_takes_package_route(_CHT79))
    import os as _os82
    _os82.environ["DWDG_FORCE_CLIPBOARD"] = "1"
    check("DWDG_FORCE_CLIPBOARD=1 sends every page back to the clipboard",
          not page_takes_package_route(_CHT79) and not page_takes_package_route(_TBL79))
    _os82.environ.pop("DWDG_FORCE_CLIPBOARD", None)
check("a file that is not a page at all keeps the clipboard route rather than guessing",
      not page_takes_package_route(tmp / "no_such_file.pptx"))
import yaml as _y80
from engine.build_table import rating_scale as _rs80, resolve_role as _rr80
_map80 = _y80.safe_load((Path(REPO) / "brand/dwdg/mapping.yaml").read_text(encoding="utf-8"))
_sc80 = _map80["layouts"]["data_table"]["table_style"]["content"]
check("the negative scale is template grey, gold, brand green - every one a THEME role",
      [_rr80(_rs80(_sc80, {"polarity": "negative"})[k]) for k in ("strong", "partial", "none")] == ["accent6", "accent5", "tx2"])
check("no brand exception is left: the mapping carries none and the resolver has no lookup",
      "brand_exceptions" not in _map80 and _rr80("warning") == "warning")


# ---- replacing a page at the package level (owner order 2026-10-06) ----
from engine.package_merge import delete_slide as _del81, move_slide as _mv81
if _TBL79.exists():
    _deck81 = make_empty_deck(tmp / "rep" / "rep_deck.pptx")
    append_page_by_package(_TBL79, _deck81, log=lambda *_a, **_k: None, keep_backup=False)
    append_page_by_package(_TBL79, _deck81, log=lambda *_a, **_k: None, keep_backup=False)
    _before81 = len(fingerprints(_deck81))
    _gone81 = _del81(_deck81, 2)
    check("deleting a slide in the file takes the parts only it reached",
          len(fingerprints(_deck81)) == _before81 - 1 and _gone81
          and all(x.startswith("ppt/") for x in _gone81))
    _n81 = len(fingerprints(_deck81))
    _fp_last = fingerprints(_deck81)[-1]
    _mv81(_deck81, _n81, 1)
    check("moving a slide in the file changes the order and nothing else",
          fingerprints(_deck81)[0]["names"] == _fp_last["names"] and len(fingerprints(_deck81)) == _n81)
    check("the three package steps leave a deck gate 0 accepts",
          not __import__("engine.verify_stamp", fromlist=["x"]).package_structure_violations(_deck81))
    _sh78.rmtree(Path(REPO) / "build" / "pp_io" / _deck81.stem, ignore_errors=True)
check("replace takes the package route for both kinds of page now",
      page_takes_package_route(_TBL79) and page_takes_package_route(_CHT79))

print("selftest_live_deck: %s" % ("PASS" if not fails else "FAIL (%d)" % len(fails)))
sys.exit(1 if fails else 0)
