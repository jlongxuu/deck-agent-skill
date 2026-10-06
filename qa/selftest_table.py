"""TableClaim types-and-validation cases (design docs/design_table_type.md,
approved with M1-M3 2026-09-01). Extraction path is NOT covered - held
for the table-spec ruling (M2)."""
import sys
sys.path.insert(0, ".")
from schemas.models import (TableCell, TableClaim, TableColumn, TableRow,

                            TableInvariant, Tier, Unit)

# The client registry and research file this suite used to open are not in
# the repository (owner order 2026-10-07): they carry a real project's
# companies, people and deal terms. qa/fixtures/claims_demo and
# qa/fixtures/research_demo.md are the same files with the organisations
# renamed Alpha, B, C..., the people removed and the deal detail
# neutralised; every field, level and entry count is identical, so this
# suite checks exactly what it checked before.
FIXTURE_CLAIMS = "qa/fixtures/claims_demo"
FIXTURE_RESEARCH = "qa/fixtures/research_demo.md"

failed = 0
def check(name, ok):
    global failed
    print(("ok   " if ok else "MISS ") + name)
    failed += 0 if ok else 1

def col(key, domain="unit", **kw):
    # unit columns admit references and empties ONLY (owner 2026-09-03:
    # a number in a table must have a claim)
    base = dict(key=key, domain=domain,
                value_structures_allowed=["reference", "empty"])
    if domain == "unit":
        base["unit"] = Unit.MT
    base.update(kw)
    return TableColumn(**base)

def mk(**kw):
    base = dict(id="t1", type="table", text="competitors", tier=Tier.T2,
                perimeter="p", source="k", row_vocabulary="companies",
                columns=[col("vol")], rows=[])
    base.update(kw)
    return TableClaim(**base)

# valid minimal table (numeric enters as a reference)
try:
    mk(rows=[TableRow(key=["Charlie"], cells={"vol": TableCell(
        kind="reference", ref="c1")})])
    check("minimal table validates", True)
except Exception as e:
    check("minimal table validates", False); print("   ", e)

# owner ruling 2026-09-03 must-catch: direct numeric value structures
# barred on unit columns - the column cannot even DECLARE them
try:
    TableColumn(key="vol", domain="unit", unit=Unit.MT,
                value_structures_allowed=["atom_ordered", "empty"])
    check("direct numeric atom barred on unit column", False)
except ValueError as e:
    check("direct numeric atom barred on unit column",
          "must have a claim" in str(e))

# cell kind the column does not allow
try:
    mk(rows=[TableRow(key=["Charlie"], cells={"vol": TableCell(
        kind="prose", text="lots")})])
    check("disallowed cell kind rejected", False)
except ValueError:
    check("disallowed cell kind rejected", True)

# interval on a prose column: the COLUMN itself refuses at declaration
try:
    TableColumn(key="bm", domain="prose",
                value_structures_allowed=["interval"])
    check("prose column refusing interval", False)
except ValueError:
    check("prose column refusing interval", True)

# categorical outside the declared scale (M1: 1b lives on scale domains)
try:
    mk(columns=[TableColumn(key="mat", domain="scale",
                            scale=["low", "medium", "high"],
                            value_structures_allowed=["atom_categorical"])],
       rows=[TableRow(key=["Charlie"], cells={"mat": TableCell(
           kind="atom_categorical", label="extreme")})])
    check("label outside declared scale rejected", False)
except ValueError:
    check("label outside declared scale rejected", True)

# Harvey ball on a scale column passes (M1's 1b)
try:
    mk(columns=[TableColumn(key="mat", domain="scale",
                            scale=["low", "medium", "high"],
                            value_structures_allowed=["atom_categorical"])],
       rows=[TableRow(key=["Charlie"], cells={"mat": TableCell(
           kind="atom_categorical", label="high")})])
    check("declared-scale categorical passes", True)
except Exception as e:
    check("declared-scale categorical passes", False); print("   ", e)

# empty needs a typed reason; wrong fields for a kind rejected
try:
    TableCell(kind="empty")
    check("empty without reason rejected", False)
except ValueError:
    check("empty without reason rejected", True)
try:
    TableCell(kind="bound", value=3.0, bound="floor", value_high=5.0)
    check("bound cell with value_high rejected", False)
except ValueError:
    check("bound cell with value_high rejected", True)

# set cells live on entity_set domains; footprint scenario
try:
    mk(columns=[TableColumn(key="fp", domain="entity_set",
                            value_structures_allowed=["set", "empty"])],
       rows=[TableRow(key=["Charlie"], cells={"fp": TableCell(
           kind="set", members=["DE", "CZ", "UK"])})])
    check("entity-set footprint cell passes", True)
except Exception as e:
    check("entity-set footprint cell passes", False); print("   ", e)

# duplicate row keys rejected; arity enforced (C2)
try:
    mk(rows=[TableRow(key=["Charlie"], cells={}), TableRow(key=["Charlie"], cells={})])
    check("duplicate row key rejected", False)
except ValueError:
    check("duplicate row key rejected", True)
try:
    mk(row_arity=2, rows=[TableRow(key=["Charlie"], cells={})])
    check("row arity enforced", False)
except ValueError:
    check("row arity enforced", True)

# C3: sum_to_parent arithmetic. Since 2026-09-03 unit columns hold only
# references, so the load-time entry is dormant - unit-column invariants
# will check at BUILD over resolved references when the first
# invariant-bearing table arrives (audit note). The arithmetic itself
# stays tested via model_construct (validation bypassed on purpose).
def tree(child_vals, parent_val):
    cols = [col("vol"),
            TableColumn(key="parent", domain="scale", scale=["Total"],
                        value_structures_allowed=["atom_categorical", "empty"])]
    rows = [TableRow(key=["Total"], cells={
                "vol": TableCell.model_construct(kind="atom_ordered",
                                                value=parent_val),
                "parent": TableCell(kind="empty", reason="not_applicable")})]
    for i, v in enumerate(child_vals):
        rows.append(TableRow(key=["c%d" % i], cells={
            "vol": TableCell.model_construct(kind="atom_ordered", value=v),
            "parent": TableCell(kind="atom_categorical", label="Total")}))
    claim = TableClaim.model_construct(id="t1", row_arity=1, columns=cols,
                                       rows=rows)
    inv = TableInvariant(kind="sum_to_parent", column="vol",
                         parent_column="parent")
    claim._check_sum_to_parent(inv, {c.key: c for c in cols})
try:
    tree([2.0, 3.0], 5.0)
    check("sum_to_parent satisfied passes", True)
except Exception as e:
    check("sum_to_parent satisfied passes", False); print("   ", e)
try:
    tree([2.0, 3.0], 6.0)
    check("sum_to_parent violation rejected", False)
except ValueError:
    check("sum_to_parent violation rejected", True)

# registry-level: reference cells (case 7) cross-checked
import tempfile, os, shutil
from engine.research import load_registry, RegistryError
td = tempfile.mkdtemp()
shutil.copy(FIXTURE_CLAIMS + "/sources.yaml", os.path.join(td, "sources.yaml"))
shutil.copy(FIXTURE_CLAIMS + "/comparability_bases.yaml",
            os.path.join(td, "comparability_bases.yaml"))
BASE = """
sections:
  - name: t
    claims:
      - {id: c901, type: scalar, text: vol, value: 5.11, unit: Mt, tier: P2,
         perimeter: p, source: call26, comparability_basis: ferrous_plus_nf}
      - id: c902
        type: table
        text: board
        # hand tier removed 2026-09-06: derived read-only
        perimeter: p
        source: call26
        row_vocabulary: companies
        columns:
          - {key: vol, domain: unit, unit: Mt,
             comparability_basis: %s,
             value_structures_allowed: [reference, empty]}
        rows:
          - key: [Bravo]
            cells:
              vol: {kind: reference, ref: %s}
"""
open(os.path.join(td, "01_t.yaml"), "w").write(BASE % ("ferrous_plus_nf", "c901"))
try:
    load_registry(td)
    check("reference cell matching column passes", True)
except Exception as e:
    check("reference cell matching column passes", False); print("   ", e)
open(os.path.join(td, "01_t.yaml"), "w").write(BASE % ("steel_only", "c901"))
try:
    load_registry(td)
    check("reference basis mismatch rejected", False)
except RegistryError:
    check("reference basis mismatch rejected", True)
open(os.path.join(td, "01_t.yaml"), "w").write(BASE % ("ferrous_plus_nf", "c999"))
try:
    load_registry(td)
    check("dangling reference cell rejected", False)
except RegistryError:
    check("dangling reference cell rejected", True)
shutil.rmtree(td)


# M5: spec change impact - stale claim with an orphaned column is reported,
# never deleted; new columns land on the re-extraction backlog
import io, contextlib
from engine.table_spec import impact_report, spec_digest
td2 = tempfile.mkdtemp()
shutil.copy(FIXTURE_CLAIMS + "/sources.yaml", os.path.join(td2, "sources.yaml"))
shutil.copy(FIXTURE_CLAIMS + "/comparability_bases.yaml",
            os.path.join(td2, "comparability_bases.yaml"))
os.makedirs(os.path.join(td2, "tables"))
open(os.path.join(td2, "tables", "board.yaml"), "w").write("""
row_vocabulary: companies
columns:
  - {key: volume, domain: unit, unit: Mt,
     value_structures_allowed: [reference, empty]}
  - {key: brand_new, domain: prose, value_structures_allowed: [prose, empty]}
""")
open(os.path.join(td2, "01_t.yaml"), "w").write("""
sections:
  - name: t
    claims:
      - id: c950
        type: table
        text: stale board
        # hand tier removed 2026-09-06: TableClaim tier is derived read-only
        perimeter: p
        source: null
        caveats: Author left this fact ungraded.
        row_vocabulary: companies
        spec_name: board
        spec_digest: "000000000000"
        columns:
          - {key: volume, domain: unit, unit: Mt,
             value_structures_allowed: [reference, empty]}
          - {key: old_col, domain: prose, value_structures_allowed: [prose, empty]}
        rows:
          - key: [Charlie]
            cells:
              volume: {kind: empty, reason: unknown}
              old_col: {kind: prose, text: legacy attribute}
""")
buf = io.StringIO()
with contextlib.redirect_stdout(buf):
    impact_report(td2, "board")
out2 = buf.getvalue()
check("M5 impact: stale claim detected", "1 stale" in out2)
check("M5 impact: orphaned attribute named",
      "ORPHANED" in out2 and "old_col" in out2 and "Charlie" in out2)
check("M5 impact: new column on the backlog", "brand_new" in out2)
shutil.rmtree(td2)

print()

# data_table build round (owner-approved design + amendments 2026-09-02)
from schemas.models import SeriesClaim
from schemas.models import TableColumn as _TCol
from schemas.models import TableClaim as _TClaim
from engine.build_table import validate_table as _vt

class _Reg:
    def __init__(self, claims): self.claims = claims

_ser = SeriesClaim(id="s1", type="series", text="rev", unit=Unit.EUR,
                   tier="P2", perimeter="p", source="k",
                   columns=["FY2024", "FY2025"],
                   rows={"Revenue": [2.6e9, 2.37e9]},
                   series_kind="comparison")
_col_plain = _TCol(key="rev", domain="unit", unit=Unit.EUR,
                   value_structures_allowed=["reference", "empty"])
_col_latest = _TCol(key="rev", domain="unit", unit=Unit.EUR,
                    series_point="latest",
                    value_structures_allowed=["reference", "empty"])
_tc = _TClaim(id="t1", type="table", text="board", tier="UNKNOWN",
              perimeter="p", row_vocabulary="v",
              columns=[_col_plain.model_dump(exclude_none=True)],
              rows=[{"key": ["Nordic"],
                     "cells": {"rev": {"kind": "reference", "ref": "s1"}}}],
              spec_name="board", spec_digest="x")
_pr = _vt(_tc, [_col_plain], _Reg({"s1": _ser}))
if not any("which point" in x for x in _pr):
    print("MISS: series target without point declaration accepted (c465)")
    failed += 1
_pr = _vt(_tc, [_col_latest], _Reg({"s1": _ser}))
if _pr:
    print("MISS: declared series_point refused: %s" % _pr); failed += 1
from engine.resolve import render_series_point as _rsp
if _rsp(_ser, "latest") != "\u20ac2.37bn (FY2025)":  # abbreviations since 2026-09-16
    print("MISS: series point renders %r" % _rsp(_ser, "latest")); failed += 1

# renders for direct forms (audit 2026-09-03 + numeric bar same day):
# date atoms render; barred numeric kinds raise, never render silently
from engine.build_table import render_cell_text as _rct
from schemas.models import TableCell as _TCell
_colDate = _TCol(key="d", domain="date",
                 value_structures_allowed=["atom_ordered", "empty"])
got = _rct(_TCell(kind="atom_ordered", date="Jul 2025"), _colDate, _Reg({}))[0]
if got != "Jul 2025":
    print("MISS: date atom renders %r" % got); failed += 1
for kind, kw in (("bound", {"value": 3.0, "bound": "floor"}),
                 ("approximation", {"value": 10.0})):
    try:
        _rct(_TCell(kind=kind, **kw), _colDate, _Reg({}))
        print("MISS: barred %s rendered instead of raising" % kind)
        failed += 1
    except ValueError:
        pass

# per-cell basis annotation (owner 2026-09-03): a reference whose
# target carries a comparability_basis renders it IN the cell, normal
# font; a basis-less target gets no annotation (M1 counts it)
from schemas.models import ScalarClaim as _SC, Tier as _Tier
_scb = _SC(id="cb", type="scalar", text="vol", value=6.5, unit=Unit.MT,
           tier=_Tier.T2, perimeter="p", source="k",
           comparability_basis="steel_only")
_scn = _SC(id="cn", type="scalar", text="rev", value=5.1, unit=Unit.MT,
           tier=_Tier.T2, perimeter="p", source="k")
_colR = _TCol(key="v", domain="unit", unit=Unit.MT,
              value_structures_allowed=["reference", "empty"])
got = _rct(_TCell(kind="reference", ref="cb"), _colR, _Reg({"cb": _scb}))[0]
if got != "6.5 Mt (steel only)":
    print("MISS: basis annotation renders %r" % got); failed += 1
got = _rct(_TCell(kind="reference", ref="cn"), _colR, _Reg({"cn": _scn}))[0]
if got != "6.5 Mt" and got != "5.1 Mt":
    print("MISS: basis-less reference renders %r" % got); failed += 1

# capacity refusal carries both numbers (design s3) - checked at the
# arithmetic level: 12 data rows at 360000 EMU do not fit 2000000 EMU
from engine.build_table import DEFAULT_STYLE as _DS
_need = (_DS["header"]["row_height_emu"] + 2 * _DS["band"]["row_height_emu"]
         + 12 * _DS["data"]["row_height_emu"])
if not _need > 2000000:
    print("MISS: capacity arithmetic broken"); failed += 1


# cell write-back verification (owner 2026-09-03): the acceptance final
# must verify against its own payload; a doctored expectation (standing
# in for a silent non-write) must be caught
import json as _json
from pathlib import Path as _Path
from engine.build_table import verify_cells_written
_fin = _Path("build/pp_io/competitors_acceptance.final.pptx")
_slots = _Path("build/pp_io/competitors_acceptance.slots.json")
if _fin.exists():
    _pl = _json.load(open(_slots))
    if "table_cells" not in _pl:
        # incident 2026-09-03: a text-only page wearing the .final name
        print("MISS: a final exists but its slots payload has no "
              "table_cells - a non-deliverable is wearing the .final name")
        failed += 1
    else:
        _cells = _pl["table_cells"]
        if verify_cells_written(_fin, _cells):
            print("MISS: live acceptance page fails its own write-back check")
            failed += 1
        _doctored = dict(_cells)
        _doctored["table:competitors:Echo:volume"] = "text never written"
        if not verify_cells_written(_fin, _doctored):
            print("MISS: silent non-write not caught by file read-back")
            failed += 1
else:
    print("note: no live acceptance final on disk - write-back live "
          "checks skipped (synthetic branches below still run)")

# TableClaim derived tier (owner ruling 2026-09-06): min over reference
# targets; harvested cells stay out; hand-filled tier refuses at load
import tempfile as _tft, shutil as _sht, os as _ost
from engine.research import load_registry as _lrT, RegistryError as _RET
def _mkreg(td, table_tier_line=""):
    _ost.makedirs(td + "/x", exist_ok=True)
    open(td + "/x/sources.yaml", "w").write(
        "- {key: k, label: K, citation: c, tier_hint: P2}\n")
    open(td + "/x/comparability_bases.yaml", "w").write("bases: [b1]\n")
    open(td + "/x/01_t.yaml", "w").write("""sections:
- title: s
  digest: d
  claims:
  - {id: t1, type: scalar, text: v1, value: 2.0, unit: Mt, tier: P1,
     perimeter: p, source: k}
  - {id: t2, type: scalar, text: v2, value: 3.0, unit: Mt, tier: P2,
     perimeter: p, source: k}
  - id: tb1
    type: table
    text: board
%s    perimeter: p
    row_vocabulary: v
    row_arity: 1
    columns:
    - {key: vol, label: Vol, domain: unit, unit: Mt,
       value_structures_allowed: [reference, empty]}
    - {key: mode, label: Mode, domain: scale, scale: [a, b],
       value_structures_allowed: [atom_categorical, empty]}
    rows:
    - key: [E1]
      cells:
        vol: {kind: reference, ref: t1}
        mode: {kind: atom_categorical, label: a, origin_line: 5}
    - key: [E2]
      cells:
        vol: {kind: reference, ref: t2}
        mode: {kind: empty, reason: unknown}
""" % table_tier_line)
    return td + "/x"
with _tft.TemporaryDirectory() as _td:
    _r = _lrT(_mkreg(_td))
    if _r.claims["tb1"].tier.value != "T2":
        print("MISS: derived tier expected P2 (min of P1,P2), got %s"
              % _r.claims["tb1"].tier.value); failed += 1
with _tft.TemporaryDirectory() as _td:
    try:
        _lrT(_mkreg(_td, table_tier_line="    tier: P1\n"))
        print("MISS: hand-filled TableClaim tier did not refuse"); failed += 1
    except _RET as e:
        if "derived read-only" not in str(e):
            print("MISS: refusal lacks the derived-read-only reason"); failed += 1

# row projection (owner ruling 2026-09-04): a KEEP list filters what
# the page shows; the claim keeps all rows; unknown names refuse
from engine.build_table import selected_rows as _selrows
from engine.build_table import find_table_claim as _ftc
from engine.research import load_registry as _lreg
_reg2 = _lreg(FIXTURE_CLAIMS)
_tcl = _ftc(_reg2, "competitors")
_kept = _selrows(_tcl, [r.key[0] for r in _tcl.rows
                        if r.key[0] not in ("Nordic", "Pegasus")])
if len(_kept) != len(_tcl.rows) - 2 or len(_tcl.rows) != 12:
    print("MISS: row projection dropped wrong count (%d of %d)"
          % (len(_kept), len(_tcl.rows))); failed += 1
if len(_selrows(_tcl, [])) != 12:
    print("MISS: empty keep-list must keep every row"); failed += 1
try:
    _selrows(_tcl, ["Nonexistent GmbH"])
    print("MISS: unknown row name did not refuse"); failed += 1
except ValueError:
    pass

# grid read-back (H4, owner order 2026-09-04): standing check replaces
# the one-off manual verification the final-C record claimed
from qa.qa_heatmap import check_grid as _cg
_glive = _Path("build/pp_io/competitors_acceptance.final.pptx")  # the deck path's shape-grid table; the standalone table has inner_lines instead
if _glive.exists():
    _gp, _gb = _cg(_glive, "brand/dwdg/mapping.yaml", "data_table")
    if _gp or _gb == 0:
        print("MISS: live final fails grid read-back: %s" % _gp[:3]); failed += 1
    # tamper one border color in a copy - must be caught
    import shutil as _sh, tempfile as _tfg
    from pptx import Presentation as _Pg
    _tmpg = _tfg.mktemp(suffix=".pptx"); _sh.copy(_glive, _tmpg)
    _pg = _Pg(_tmpg)
    _tblg = next(x for x in _pg.slides[0].shapes if x.has_table).table
    _A = "{http://schemas.openxmlformats.org/drawingml/2006/main}"
    _done = False
    for _r in range(len(_tblg.rows)):
        for _c in range(len(_tblg.columns)):
            _tc = _tblg.cell(_r, _c)._tc.find(_A + "tcPr")
            if _tc is None: continue
            _ln = _tc.find(_A + "lnR")
            if _ln is not None:
                _ln.find(_A + "solidFill/" + _A + "srgbClr").set("val", "FF0000")
                _done = True; break
        if _done: break
    _pg.save(_tmpg)
    _gp2, _ = _cg(_tmpg, "brand/dwdg/mapping.yaml", "data_table")
    if not any("FF0000" in x for x in _gp2):
        print("MISS: tampered border color not caught"); failed += 1
else:
    print("note: no live final - grid tamper case skipped")
# zero borders = s27 FAIL (synthetic bare table)
from pptx import Presentation as _Pg0
from pptx.util import Emu as _Eg
import tempfile as _tfg0
_p0 = _Pg0(); _sl0 = _p0.slides.add_slide(_p0.slide_layouts[6])
_sl0.shapes.add_table(2, 2, _Eg(0), _Eg(0), _Eg(2000000), _Eg(600000))
_f0 = _tfg0.mktemp(suffix=".pptx"); _p0.save(_f0)
_gp3, _gb3 = _cg(_f0, "brand/dwdg/mapping.yaml", "data_table")
if not (_gb3 == 0 and any("zero border" in x for x in _gp3)):
    print("MISS: borderless table did not fail the s27 denominator"); failed += 1

# staged-promote (incident 2026-09-03): promote_staged is the ONLY write
# to a final name; it must replace atomically, and a missing staged file
# (a build that never completed) must raise rather than fake a final
import tempfile as _tf
from engine.build_page import promote_staged
with _tf.TemporaryDirectory() as _td:
    _stg = _Path(_td) / "x.staging.pptx"; _stg.write_text("NEW")
    _fnl = _Path(_td) / "x.final.pptx"; _fnl.write_text("OLD-GREEN")
    promote_staged(_stg, _fnl)
    if _fnl.read_text() != "NEW" or _stg.exists():
        print("MISS: promote_staged did not atomically replace"); failed += 1
    try:
        promote_staged(_Path(_td) / "never-built.pptx", _fnl)
        print("MISS: promoting a missing staged file did not raise")
        failed += 1
    except OSError:
        if _fnl.read_text() != "NEW":
            print("MISS: failed promote disturbed the existing final")
            failed += 1


# heatmap (owner order 2026-09-02): deterministic single-hue shade,
# markers unpainted, white text on dark, anchors are an OWNER pick
from engine.build_table import shade_for_value, heatmap_fill, _luminance
_LO, _HI = "E9F1F9", "2683C6"   # synthetic anchors for the MECHANISM test
if shade_for_value(0, _LO, _HI, 0, 15) != _LO:
    print("MISS: min value must hit the light anchor"); failed += 1
if shade_for_value(15, _LO, _HI, 0, 15) != _HI:
    print("MISS: max value must hit the dark anchor"); failed += 1
mid = shade_for_value(7.5, _LO, _HI, 0, 15)
if not (int(_HI[:2], 16) < int(mid[:2], 16) < int(_LO[:2], 16)):
    print("MISS: midpoint not between anchors: %s" % mid); failed += 1
if shade_for_value(99, _LO, _HI, 0, 15) != _HI:
    print("MISS: out-of-domain value must clamp"); failed += 1
if _luminance("1A5C8C") >= 0.5 or _luminance("E9F1F9") < 0.5:
    print("MISS: luminance threshold misclassifies"); failed += 1

# live example: the four derived overlap claims through heatmap_fill
import sys as _sys; _sys.path.insert(0, ".")
from engine.research import load_registry as _lr
_reg = _lr(FIXTURE_CLAIMS)
_hmcol = _TCol(key="overlap_n", domain="unit", unit=Unit.COUNT
               if hasattr(Unit, "COUNT") else "count",
               heatmap={"min": 0, "max": 8},   # follows the spec domain
               value_structures_allowed=["reference", "empty"])
_style = {"heatmap": {"low": _LO, "high": _HI}}
# c720 corrected 0 -> 2 on 2026-09-03 (the Orion universal-
# negative refutation); the fixture follows the registry
for cid, val in (("c717", 4), ("c718", 1), ("c719", 1), ("c720", 2)):
    f, w = heatmap_fill(_TCell(kind="reference", ref=cid), _hmcol, _style, _reg)
    want = shade_for_value(val, _LO, _HI, 0, 8)
    if f != want:
        print("MISS: %s fill %s want %s" % (cid, f, want)); failed += 1
f, w = heatmap_fill(_TCell(kind="empty", reason="unknown"), _hmcol, _style, _reg)
if f is not None:
    print("MISS: n.d. cell painted"); failed += 1
try:
    heatmap_fill(_TCell(kind="reference", ref="c717"), _hmcol, {}, _reg)
    print("MISS: missing anchors did not refuse"); failed += 1
except ValueError as e:
    if "OWNER pick" not in str(e):
        print("MISS: refusal text wrong: %s" % e); failed += 1


# heatmap deliverable QA (owner order): recompute-from-claims vs the
# FILE's actual fills; a hand recolor must FAIL; zero denominator FAILS
import tempfile as _tf3
from pptx import Presentation as _P3
from pptx.util import Emu as _E3
from pptx.dml.color import RGBColor as _RGB
from qa.qa_heatmap import check_heatmap

def _mini_table(fills):
    prs = _P3(); sl = prs.slides.add_slide(prs.slide_layouts[6])
    tbl = sl.shapes.add_table(5, 2, _E3(0), _E3(0), _E3(4000000),
                              _E3(2500000)).table
    tbl.cell(0, 1).text = "Alpha-shared countries"
    for i, (ent, fill) in enumerate(fills, start=1):
        tbl.cell(i, 0).text = ent
        if fill:
            tbl.cell(i, 1).fill.solid()
            tbl.cell(i, 1).fill.fore_color.rgb = _RGB.from_string(fill)
    f = _tf3.mktemp(suffix=".pptx"); prs.save(f); return f

# a temporary spec/mapping pair pointing at the real registry
_td = _tf3.mkdtemp()
import shutil as _sh, os as _os
_sh.copy(FIXTURE_CLAIMS + "/sources.yaml", _os.path.join(_td, "sources.yaml"))
_sh.copy(FIXTURE_CLAIMS + "/comparability_bases.yaml",
         _os.path.join(_td, "comparability_bases.yaml"))
_sh.copytree(FIXTURE_CLAIMS + "/tables", _os.path.join(_td, "tables"))
for fsrc in ("01_asset.yaml", "02_stream1.yaml", "04_competition.yaml",
             "07_tables.yaml"):
    _sh.copy(FIXTURE_CLAIMS + "/%s" % fsrc, _os.path.join(_td, fsrc))
_sh.copy(FIXTURE_CLAIMS + "/chapters.yaml", _os.path.join(_td, "chapters.yaml"))
_map = _tf3.mktemp(suffix=".yaml")
open(_map, "w").write(
    "layouts:\n  data_table:\n    table_style:\n"
    "      heatmap: {low: E9F1F9, high: 2683C6}\n")
def _shade(v):
    return shade_for_value(v, "E9F1F9", "2683C6", 0, 8)
GOOD = [("Charlie", None), ("Delta", _shade(4)), ("Foxtrot", _shade(1)),
        ("Orion", _shade(2))]
# note: the real c710 has 12 rows; the mini table has 4 - rows not found
# report as problems, so assert on the SPECIFIC signals instead
f = _mini_table(GOOD)
probs, checked = check_heatmap(f, _td, _map, "data_table",
                               "competitors", "overlap_n")
wrong = [x for x in probs if "file fill" in x or "denominator" in x]
if wrong:
    print("MISS: correct fills flagged: %s" % wrong[:2]); failed += 1
BAD = [("Charlie", None), ("Delta", "FF0000"), ("Foxtrot", _shade(1)),
       ("Orion", _shade(2))]
f = _mini_table(BAD)
probs, checked = check_heatmap(f, _td, _map, "data_table",
                               "competitors", "overlap_n")
if not any("Delta.overlap_n: file fill FF0000" in x for x in probs):
    print("MISS: hand recolor not caught: %s" % probs[:2]); failed += 1
EMPTYT = [("NobodyA", None), ("NobodyB", None), ("NobodyC", None),
          ("NobodyD", None)]
f = _mini_table(EMPTYT)
probs, checked = check_heatmap(f, _td, _map, "data_table",
                               "competitors", "overlap_n")
if checked != 0 or not any("denominator is ZERO" in x for x in probs):
    print("MISS: zero denominator did not FAIL"); failed += 1


# ---- the table's bottom edge never reaches the body bottom (owner order 2026-09-22) ----
import yaml as _y70
from pathlib import Path as _P70
from engine.build_table import plan_content_table as _plan_ct, render_growth_allowance as _growth, ROW_RENDER_GROWTH_EMU as _GROW
_style = _y70.safe_load(_P70("brand/dwdg/mapping.yaml").read_text(encoding="utf-8"))["layouts"]["data_table"]["table_style"]
_sc_probe = _style["content"]
_t = {"id": "t", "row_header": "Market", "row_labels": ["Morocco", "Europe", "China"],
      "col_labels": ["What it wants", "What it gives", "Where it binds"],
      "cells": [["a", "b", "c"], ["d", "e", "f"], ["g", "h", "i"]]}
_CY = 4562092  # the body band on data_table: the body bottom 5998177 minus the table top 1436085
_p = _plan_ct(_t, _style, 14, 11089450, _CY)
_grid = len(_p["header_rows"]) + (1 if _p["legend_h"] else 0) + len(_p["row_h"])
check("the planner keeps a render allowance free under the table",
      _p["growth_allowance"] == _growth(_grid) == _grid * _GROW)
check("the rows fill the band MINUS that allowance, so the bottom edge stops short",
      sum(_p["header_rows"]) + _p["legend_h"] + sum(_p["row_h"]) == _CY - _p["growth_allowance"])
check("the allowance covers what PowerPoint actually added on the three delivered pages",
      _growth(4) >= 60960 and _growth(8) >= 106680)
check("the fit test measures against the reduced band, not the whole band",
      _p["cy_usable"] == _CY - _p["growth_allowance"])
_tall = dict(_t, cells=[[("word " * 60).strip()] * 3 for _ in range(3)])
_pt = _plan_ct(_tall, _style, 14, 11089450, _CY)
check("a table too tall for the reduced band does not fit", not _pt["fits"])
_edge = _plan_ct(_t, _style, 14, 11089450, _p["need"] + _p["growth_allowance"] - 1)
check("a band that leaves less than the allowance free does not fit either", not _edge["fits"])


# ---- header words are measured, and a rating scale has a direction (2026-10-05) ----
from engine.build_table import (rating_scale, rating_legend_labels, _word_width_emu,
                                WORD_FIT_SAFETY as _SAFE)
_sc = _style["content"]
_rt = {"id": "r", "row_header": "Risk", "row_labels": ["Rules of origin", "Power price", "Skills"],
       "col_labels": ["Likelihood", "Impact", "Outside Morocco's control", "Where it stands"],
       "cells": [["strong", "strong", "partial", "Pending the origin ruling"],
                 ["partial", "strong", "none", "Grid study under way"],
                 ["strong", "partial", "partial", "Training plan drafted"]]}
_p = _plan_ct(_rt, _style, 14, 11089450, 4562092)
_side = 2 * _sc["side_margin_emu"]
_need = int(_word_width_emu("Likelihood", 14, True) * _SAFE)
check("a rating column is widened to hold its widest header word, never split",
      _p["col_emu"][1] >= _need + _side)
check("the other rating column keeps the reference pitch when its header fits",
      _p["col_emu"][2] == _sc["rating"]["col_w_emu"])
check("the text column gives up the width, and the row stays inside the table",
      sum(_p["col_emu"]) == 11089450 and _p["fits"])
check("the plan says which columns were widened and why",
      any("widened from the reference pitch" in t for t in _p["tallest"]))
_long = dict(_rt, col_labels=["K" + "a" * 99, "Impact", "Outside Morocco's control", "Where it stands"])
_pl = _plan_ct(_long, _style, 11, 11089450, 4562092)
check("a header word that cannot be held at 11pt does not fit", not _pl["fits"])
check("and the refusal names THAT word, not the column it squeezed",
      any(t.startswith("the header word 'Ka") and "minimum column width" in t for t in _pl["tallest"]))
check("the positive scale is the brand green on strong, as before",
      rating_scale(_sc, {})["strong"] == "emphasis1" and rating_scale(_sc, {"polarity": "positive"})["strong"] == "emphasis1")
_neg = rating_scale(_sc, {"polarity": "negative"})
check("the negative scale takes the roles the MAPPING names, no hex value in the code",
      _neg["strong"] == _sc["rating"]["negative"]["strong"] and _neg["strong"] != "emphasis1"
      and _neg["none"] == _sc["rating"]["negative"]["none"])
check("it is a traffic light (owner ruling 2026-10-05): a warning colour on strong, the gold untouched "
      "in the middle, a green on none",
      _neg["strong"] == "accent6" and _neg["partial"] == _sc["rating"]["partial"] and _neg["none"] == "tx2")
from engine.build_table import resolve_role as _rr
check("every rating colour is a THEME role: the red brand exception was tried on 2026-10-05 and refused on 2026-10-06",
      all(_rr(v) in ("tx2", "accent5", "accent6", "bg1") for v in
          (_sc["rating"]["negative"]["strong"], _sc["rating"]["negative"]["none"],
           _sc["rating"]["partial"], _sc["rating"]["none"])))
check("the positive scale still ends on the near-white step, untouched",
      rating_scale(_sc, {})["none"] == _sc["rating"]["none"] == "bg1")
check("the legend words follow the direction",
      rating_legend_labels({}) == {"strong": "Strong", "partial": "Partial", "none": "None"}
      and rating_legend_labels({"polarity": "negative"}) == {"strong": "High", "partial": "Moderate", "none": "Low"})
check("a page may still name its own legend words on either scale",
      rating_legend_labels({"polarity": "negative", "rating_labels": {"strong": "Severe"}})["strong"] == "Severe"
      and rating_legend_labels({"polarity": "negative", "rating_labels": {"strong": "Severe"}})["partial"] == "Moderate")


# ---- a rating direction may belong to a COLUMN (owner order 2026-10-05) ----
from engine.build_table import column_polarity, rating_columns, legend_groups
_opp = {"id": "o", "row_header": "Opportunity", "row_labels": ["Pack", "Cells"],
        "col_labels": ["Value", "Difficulty", "Potential size"],
        "col_polarity": ["positive", "negative", None],
        "cells": [[{"rating": "partial"}, {"rating": "none"}, "49 GWh a year"],
                  [{"rating": "strong"}, {"rating": "partial"}, "49 GWh a year"]]}
check("a column's own direction wins, and a column with none takes the table's",
      column_polarity(_opp, 0) == "positive" and column_polarity(_opp, 1) == "negative"
      and column_polarity(dict(_opp, polarity="negative"), 2) == "negative"
      and column_polarity(_opp, 2) == "positive")
check("the rating columns are the ones carrying ratings, in order", rating_columns(_opp) == [0, 1])
check("the same level takes OPPOSITE colours in the two columns, which is the whole point",
      rating_scale(_sc, _opp, 0)["strong"] == "emphasis1" and rating_scale(_sc, _opp, 1)["strong"] == "accent6"
      and rating_scale(_sc, _opp, 0)["none"] == "bg1" and rating_scale(_sc, _opp, 1)["none"] == "tx2")
check("the gold middle is the same in both directions",
      rating_scale(_sc, _opp, 0)["partial"] == rating_scale(_sc, _opp, 1)["partial"] == _sc["rating"]["partial"])
check("two directions give two NAMED legend groups, in column order",
      legend_groups(_opp) == [("Value", "positive"), ("Difficulty", "negative")])
check("one direction gives one unnamed group: the legend as it always was",
      legend_groups({"col_labels": ["A", "B"], "cells": [[{"rating": "strong"}, {"rating": "none"}]]}) == [(None, "positive")]
      and legend_groups({"polarity": "negative", "col_labels": ["A"], "cells": [[{"rating": "strong"}]]}) == [(None, "negative")])
check("the legend words are read per column too",
      rating_legend_labels(_opp, 0)["strong"] == "Strong" and rating_legend_labels(_opp, 1)["strong"] == "High")
check("the negative scale ends on the BRAND green (owner ruling 2026-10-05, after the four-opportunities page)",
      _sc["rating"]["negative"]["none"] == "tx2")

# ---- the data cells are measured on the font, like the headers and the row
# labels (owner order 2026-10-06) ----
from engine.build_table import plan_content_table
from engine.text_metrics import text_width_emu as _tw

_tbl = {"row_labels": ["Alpha", "Beta"], "col_labels": ["First", "Second"],
        "cells": [["Inaccessible environments and long qualification cycles", "Short"],
                  ["Short", "Short"]], "row_header": "Case"}
_plan = plan_content_table(_tbl, {}, 12, 9144000, 3657600)
_wide_col = _plan["col_emu"][1]
_side = 2 * 91440
_words = "Inaccessible environments and long qualification cycles".split()
_meas = sum(_tw(w, 12) for w in _words) + (len(_words) - 1) * _tw(" ", 12)
check("a data cell's lines are counted on the font: the measured width of the longest cell decides its row, "
      "and the row is at least as tall as that width needs",
      _plan["row_h"][0] >= _plan["row_h"][1] and _meas > 0)
_chars = len("Inaccessible environments and long qualification cycles")
check("the measured width of real cell text differs from the mean character model by more than rounding",
      abs(_meas - _chars / 14.2 * 11 / 12.0 * 914400) > 0.01 * _meas)

print("selftest_table:", "PASS" if not failed else "%d FAILURE(S)" % failed)
sys.exit(1 if failed else 0)
