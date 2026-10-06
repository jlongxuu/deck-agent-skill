#!/usr/bin/env python3
"""Positive tests for render's series_kind behaviour (owner item 2026-08-31):
every comparison shape has DEFINED behaviour, none implicit.

    python3 qa/selftest_render.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from engine.render import RenderError, series_to_table
from schemas.models import ChartElement, SeriesClaim

# The client registry and research file this suite used to open are not in
# the repository (owner order 2026-10-07): they carry a real project's
# companies, people and deal terms. qa/fixtures/claims_demo and
# qa/fixtures/research_demo.md are the same files with the organisations
# renamed Company A, B, C..., the people removed and the deal detail
# neutralised; every field, level and entry count is identical, so this
# suite checks exactly what it checked before.
FIXTURE_CLAIMS = "qa/fixtures/claims_demo"
FIXTURE_RESEARCH = "qa/fixtures/research_demo.md"

failed = 0
def check(name, ok, detail=""):
    global failed
    print(("ok   " if ok else "FAIL ") + name + ("" if ok else " " + str(detail)))
    failed += 0 if ok else 1

EL = ChartElement(tc_name="chart_main", chart_type="stacked_column")

def series(kind, columns, rows):
    return SeriesClaim(id="cTEST", text="t", tier="P2", perimeter="p",
                       unit="kW", columns=columns, rows=rows,
                       series_kind=kind)

# comparison N x 1 -> transposed to one series x N categories
t = series_to_table(series("comparison", ["capacity"],
                           {"A": [2.3], "B": [0.4], "C": [2.0]}), EL)
check("comparison Nx1 transposes (1 series, peers become categories)",
      len(t) == 2 and [c.get("string") for c in t[0][1:]] == ["A", "B", "C"]
      and [list(c.values())[0] for c in t[1][1:]] == [2.3, 0.4, 2.0], t)

# comparison N x 2 band (the c302/c350 shape) -> BLOCKED, named
try:
    series_to_table(series("comparison", ["low", "high"],
                           {"Stair": [1, 2], "Fall": [2, 5], "Jump": [5, 10]}), EL)
    check("banded comparison (Nx2) blocks", False)
except RenderError as e:
    check("banded comparison (Nx2) blocks with the band guidance",
          "value/value_high" in str(e))

# comparison 1 x 2 (the c359 two_point shape) -> renders unchanged
# (BQ3 bars it from being PICKED as a chart; render itself is agnostic)
t = series_to_table(series("comparison", [2030, 2040], {"Shipments": [0.69, 53.3]}), EL)
check("single-row comparison passes through unchanged",
      len(t) == 2 and t[1][0] == {"string": "Shipments"}, t)

# decomposition unchanged, stacks as before
t = series_to_table(series("decomposition", ["draw"],
                           {"Legs": [250], "Compute": [120], "Arms": [80]}), EL)
check("decomposition keeps its rows (stackable)", len(t) == 4, t)

# undeclared kind blocks
try:
    series_to_table(series(None, ["x"], {"A": [1], "B": [2], "C": [3]}), EL)
    check("undeclared series_kind blocks", False)
except RenderError as e:
    check("undeclared series_kind blocks", "series_kind" in str(e))

# CA2-B segment rules (A-table batch 1)
from engine.research import load_registry
reg = load_registry(FIXTURE_CLAIMS)
c213 = reg.claims["c213"]
st_el = ChartElement(tc_name="chart_main", chart_type="stacked_column")
try:
    series_to_table(c213, st_el)
    check("CA2-B passes c213 (9 segments incl Other, one under 4pc)", True)
except RenderError as e:
    check("CA2-B passes c213 (9 segments incl Other, one under 4pc)", False, e)
ten = series("decomposition", ["x"], {chr(65+i): [10] for i in range(10)})
try:
    series_to_table(ten, st_el)
    check("CA2-B catches 10 segments", False)
except RenderError as e:
    check("CA2-B catches 10 segments", "cap is 9" in str(e))
tiny2 = series("decomposition", ["x"],
               {"Big": [90], "Mid": [6], "T1": [2], "T2": [2]})
try:
    series_to_table(tiny2, st_el)
    check("CA2-B catches two segments under 4 percent", False)
except RenderError as e:
    check("CA2-B catches two segments under 4 percent", "under 4 percent" in str(e))

# remove_on_build (owner ruling 2026-08-31): named decoration must be
# deleted by apply_page, everything else untouched, and a name missing
# from the slide must raise, not no-op.
import tempfile, os
from pptx import Presentation
from engine.postprocess import apply_page
tpl = "brand/dwdg/layouts/headed_columns.pptx"
with tempfile.TemporaryDirectory() as td:
    outp = os.path.join(td, "out.pptx")
    before = {s.name for s in Presentation(tpl).slides[0].shapes}
    apply_page(tpl, outp, {}, remove=["slot_icon_1", "slot_icon_2",
                                      "slot_icon_3"])
    after = {s.name for s in Presentation(outp).slides[0].shapes}
    check("remove_on_build deletes the named shapes",
          not after & {"slot_icon_1", "slot_icon_2", "slot_icon_3"})
    check("remove_on_build touches nothing else",
          before - after == {"slot_icon_1", "slot_icon_2", "slot_icon_3"})
    try:
        apply_page(tpl, outp, {}, remove=["slot_icon_9"])
        check("remove_on_build raises on a missing name", False)
    except KeyError as e:
        check("remove_on_build raises on a missing name",
              "slot_icon_9" in str(e))

# ensure_slide_number (owner 2026-08-31, the p05-p10/p15 class): adds the
# layout's number placeholder when the slide lacks one, no-ops when present
# and when the layout has none (cover - the design's own exemption).
from engine.postprocess import ensure_slide_number
from pptx import Presentation as _Prs
# main_with_sidebar used to BE the lacking fixture; the master gained
# its placeholder on 2026-09-02 (p1/p11/p16/p17 patched at source), so
# the lack is now synthesized by deleting the placeholder from a copy.
import tempfile as _tf
_lack = _Prs("brand/dwdg/layouts/main_with_sidebar.pptx")
_PPNS = "{http://schemas.openxmlformats.org/presentationml/2006/main}"
for _sh in list(_lack.slides[0].shapes):
    _ph = _sh._element.find(".//" + _PPNS + "ph")
    if _ph is not None and _ph.get("type") == "sldNum":
        _sh._element.getparent().remove(_sh._element)
_lackp = _tf.mktemp(suffix=".pptx"); _lack.save(_lackp)
check("ensure adds on a lacking template",
      ensure_slide_number(_Prs(_lackp)) == "added")
check("ensure no-ops when present",
      ensure_slide_number(_Prs("brand/dwdg/layouts/headed_columns.pptx")) == "present")
check("ensure reports cover's designed absence",
      ensure_slide_number(_Prs("brand/dwdg/layouts/cover_title.pptx")) == "no-layout-ph")

# size-aware palette (the p15 slot_main case): a template that marks
# hierarchy by font size alone must yield distinct head/body prototypes
from engine.postprocess import StylePalette, A as _A
import zipfile as _zf
from lxml import etree as _et
_P = "{http://schemas.openxmlformats.org/presentationml/2006/main}"
_z = _zf.ZipFile("brand/dwdg/layouts/main_with_sidebar.pptx")
_slide = [n for n in _z.namelist()
          if n.startswith("ppt/slides/slide") and n.endswith(".xml")][0]
_root = _et.fromstring(_z.read(_slide))
_tx = None
for _sp in _root.iter(_P + "sp"):
    _nv = _sp.find(".//" + _P + "cNvPr")
    if _nv is not None and _nv.get("name") == "slot_main":
        _tx = _sp.find(".//" + _P + "txBody")
        if _tx is None:
            _tx = _sp.find(".//" + "{http://schemas.openxmlformats.org/drawingml/2006/main}txBody")
        break
if _tx is None:
    # p:txBody lives under p:sp/p:txBody in pml namespace
    check("size palette: slot_main txBody found", False)
else:
    _pal = StylePalette(_tx)
    check("size palette yields head AND body from size-marked template",
          "head" in _pal.paragraphs and "body" in _pal.paragraphs)

# graft_bullets (owner order 2026-08-31): main borrows sidebar's bullet
# form; a donor without a bulleted head raises instead of no-opping
from engine.postprocess import StylePalette as _SP, graft_bullets as _gb
_tx_main = _tx  # slot_main txBody found above
_tx_side = None
for _sp2 in _root.iter(_P + "sp"):
    _nv2 = _sp2.find(".//" + _P + "cNvPr")
    if _nv2 is not None and _nv2.get("name") == "slot_sidebar":
        _tx_side = _sp2.find(".//" + _P + "txBody")
        if _tx_side is None:
            _tx_side = _sp2.find(".//" + "{http://schemas.openxmlformats.org/drawingml/2006/main}txBody")
if _tx_main is not None and _tx_side is not None:
    _pal_m = _SP(_tx_main); _pal_s = _SP(_tx_side)
    _gb(_pal_m, _pal_s)
    _Adr = "{http://schemas.openxmlformats.org/drawingml/2006/main}"
    def _has_bu(proto):
        _pp = proto.find(_Adr + "pPr")
        return _pp is not None and _pp.find(_Adr + "buChar") is not None
    check("graft puts buChar on head and body protos",
          _has_bu(_pal_m.paragraphs["head"]) and _has_bu(_pal_m.paragraphs["body"]))
    check("graft freezes an unbulleted gap prototype",
          "gap" in _pal_m.paragraphs and not _has_bu(_pal_m.paragraphs["gap"]))
    try:
        _gb(_SP(_tx_main), _SP(_tx_main))  # main itself has no bulleted head
        check("graft raises on a bullet-less donor", False)
    except KeyError:
        check("graft raises on a bullet-less donor", True)
else:
    check("graft fixtures found", False)

print()

# footnote-zone capacity (owner 2026-09-03, geometry and font LOCKED):
# the Sources line grows with registration; overflow is absorbed by
# dropping Notes, whole line, loudly - Sources always stay. Positive
# case ordered by the owner: NINE sources must still fit the box after
# the drop.
from engine.resolve import fit_footnote
BOX_W, BOX_H = 9687304, 295938  # the master's slot_footnote geometry
def _mkblocks(n_sources, with_notes=True):
    runs = [{"text": "Sources: "}]
    labels = ["TSR Group", "Derichebourg", "Derichebourg Scholz completion",
              "Stena Recycling", "Galloo", "Paprec", "Kuusakoski",
              "Cronimet", "Veolia", "Aurubis Recycling", "Befesa", "Nyrstar",
              "Boliden Rönnskär", "Umicore Hoboken"][:n_sources]
    for i, l in enumerate(labels):
        if i: runs.append({"text": ";  "})
        runs.append({"text": "%d. " % (i + 1)}); runs.append({"text": l})
    blocks = [{"style": "body", "runs": runs}]
    if with_notes:
        blocks.append({"style": "body", "text": "Notes: Both EUR 3.5bn and "
                       "EUR 3.3bn are in circulation for Derichebourg group "
                       "revenue: date whichever figure is printed."})
    return blocks
_NOTE = ("Both EUR 3.5bn and EUR 3.3bn are in circulation for "
         "Derichebourg group revenue: date whichever figure is printed.")
# revised order (owner 2026-09-03): abbreviate -> EXTEND loudly ->
# deletion is a human act; the machine never drops content any more
kept, lines, v = fit_footnote(_mkblocks(3), BOX_W, BOX_H,
                              required_notes=[_NOTE])
check("three sources + notes fit untouched",
      len(kept) == 2 and v == "fits" and lines <= 2)
kept, lines, v = fit_footnote(_mkblocks(14), BOX_W, BOX_H,
                              required_notes=[_NOTE])
check("fourteen sources + mandatory note: EXTEND, nothing dropped (nine fit since the 2026-09-15 chars-per-inch recalibration)",
      v == "extend" and len(kept) == 2 and lines >= 3)


# write-back verification (owner 2026-09-03, third-strike rule after
# no-op save and the unwritten wiring script): a save that reports
# success while the FILE lacks the content must be caught by reading
# the file back, never trusted from output
from engine.postprocess import verify_written
from pptx import Presentation as _Prs2
from pptx.util import Emu as _Emu
import tempfile as _tf2
_prs = _Prs2()
_sl = _prs.slides.add_slide(_prs.slide_layouts[6])
_bx = _sl.shapes.add_textbox(_Emu(0), _Emu(0), _Emu(3000000), _Emu(400000))
_bx.name = "slot_probe"
_bx.text_frame.text = "the written text"
_f = _tf2.mktemp(suffix=".pptx"); _prs.save(_f)
check("write-back passes when the file carries the text",
      not verify_written(_f, {"slot_probe": "the written text"}))
_probs = verify_written(_f, {"slot_probe": "text the save silently lost"})
check("unwritten content caught by reading the file back",
      any("expected" in p for p in _probs))
_probs = verify_written(_f, {"slot_gone": "anything"})
check("missing slot caught", any("missing" in p for p in _probs))
_probs = verify_written(_f, {}, remove=["slot_probe"])
check("un-removed shape caught", any("still in" in p for p in _probs))


# shared chartability predicate (owner ruling 2026-09-06): one judgement,
# two callers - picker filters, render raises the same reason
from engine.render import chartability_problem as _cp
from schemas.models import SeriesClaim as _SCr, Tier as _Tr, Unit as _Ur
def _mkseries(kind, rows, cols):
    return _SCr(id="sx", type="series", text="t", unit=_Ur.MT, tier=_Tr.T2,
                perimeter="p", source="k", series_kind=kind,
                columns=cols, rows=rows)
_ok = _mkseries("decomposition", {"a": [1, 2], "b": [3, 4]}, ["c1", "c2"])
if _cp(_ok) is not None:
    print("MISS: decomposition wrongly refused"); failed += 1
_nxm = _mkseries("comparison", {"a": [1, 2], "b": [3, 4]}, ["lo", "hi"])
_prob = _cp(_nxm)
if not (_prob and "Multi-column comparisons" in _prob):
    print("MISS: NxM comparison not refused by the shared predicate"); failed += 1
_nokind = _mkseries(None, {"a": [1, 2]}, ["c1", "c2"])
if not (_cp(_nokind) and "series_kind" in _cp(_nokind)):
    print("MISS: missing series_kind not refused"); failed += 1
_n1 = _mkseries("comparison", {"a": [1], "b": [2]}, ["c1"])
if _cp(_n1) is not None:
    print("MISS: Nx1 comparison (transposable) wrongly refused"); failed += 1

# ---- mapping chars_per_line is LIVE, not an old-path leftover (read
# 2026-10-06): check_capacity warns on it and the gap spacing a page is
# written with is computed from it. Deleting the 80 declarations would
# change 352 shapes on the pages built so far, silently.
from schemas.models import TextElement as _TE
from engine.render import check_capacity as _cc, estimate_lines as _el
_el_cpl = _TE(shape_name="slot_x", max_lines=2, chars_per_line=20)
_blocks_cpl = [{"style": "body", "text": "x" * 120}]
if not any("max_lines" in w for w in _cc("x", _el_cpl, _blocks_cpl)):
    print("MISS: chars_per_line no longer feeds the capacity warning"); failed += 1
else:
    print("ok   chars_per_line feeds check_capacity's line warning")
if _el([{"style": "body", "text": "x" * 60}], 20) != 3:
    print("MISS: estimate_lines no longer counts on chars_per_line"); failed += 1
else:
    print("ok   the gap spacing a page is written with counts lines on chars_per_line")

# ---- one fill at a time (owner order 2026-10-07): the lock lives in the
# engine, because the Desktop agent and a terminal session are two processes
import tempfile as _tf87, time as _t87
from pathlib import Path as _P87
from engine.fill_chart import FillError as _FE87, fill_lock as _fl87
_lockfile = _P87(_tf87.mkdtemp()) / ".fill.lock"
# the exclusion that matters is BETWEEN PROCESSES (the Desktop agent and a
# terminal session), so it is checked with a real second process
import subprocess as _sp87
_taker = """
import sys
sys.path.insert(0, %r)
from engine.fill_chart import FillError, fill_lock
try:
    with fill_lock(timeout=1, path=%r):
        print("GOT")
except FillError as exc:
    print("REFUSED %%s %%s" %% (exc.code, "pid" in str(exc)))
""" % (str(_P87(__file__).resolve().parents[1]), str(_lockfile))
with _fl87(path=_lockfile):
    _out87 = _sp87.run([sys.executable, "-c", _taker], capture_output=True, text=True).stdout.strip()
if _out87 == "REFUSED busy True":
    print("ok   a second PROCESS waits for the lock and then refuses, naming the holder")
else:
    print("MISS: the second process got %r" % _out87); failed += 1
try:
    with _fl87(timeout=1, path=_lockfile):
        print("ok   the lock is free again once the holder leaves the block")
except _FE87:
    print("MISS: the lock was not released"); failed += 1
# the same process may take it twice without deadlocking: a build fills and
# then exports, and both halves now ask for the lock (owner order 2026-10-07)
try:
    with _fl87(path=_lockfile):
        with _fl87(timeout=2, path=_lockfile):
            print("ok   the lock is re-entrant inside one process, so fill then export cannot self-deadlock")
except _FE87:
    print("MISS: a nested take of the lock blocked itself"); failed += 1
import inspect as _insp87
from engine.fill_chart import export_slide_png as _esp87
if "fill_lock(" in _insp87.getsource(_esp87):
    print("ok   the PNG export drives PowerPoint under the same lock as fill")
else:
    print("MISS: export_slide_png does not take the fill lock"); failed += 1

print("selftest_render:", "PASS" if not failed else "%d FAILURE(S)" % failed)
sys.exit(1 if failed else 0)
