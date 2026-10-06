#!/usr/bin/env python3
"""Positive tests for CI3 step (b): ordinal addressing (b1), the M4
manifest gate (b2), magnitude-scaled value-in-source (b6).

    python3 qa/selftest_extract.py
"""
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from engine.extract import chapter_sections, load_chapters, _num_in_body, body_numbers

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
def check(name, ok, detail=""):
    global failed
    print(("ok   " if ok else "FAIL ") + name + (" " + str(detail) if not ok and detail else ""))
    failed += 0 if ok else 1

with tempfile.TemporaryDirectory() as td:
    td = Path(td)

    # b1 must-pass: unnumbered headings address by ordinal
    md = td / "doc.md"
    md.write_text("# T\n\n## Alpha\n\nbody a\n\n## Beta\n\n### Beta one\n\nb1 text\n\n"
                  "### Beta two\n\nb2 text\n\n## Gamma\n\nbody g\n")
    secs = chapter_sections(str(md), 2)
    check("b1 ordinal: 2nd h2 yields its h3 children",
          [n for n, _, _ in secs] == ["Beta one", "Beta two"], secs)
    secs = chapter_sections(str(md), 3)
    check("b1 ordinal: h3-less h2 yields itself",
          [n for n, _, _ in secs] == ["Gamma"] and "body g" in secs[0][1], secs)
    try:
        chapter_sections(str(md), 4)
        check("b1 ordinal: out of range refuses", False)
    except SystemExit as e:
        check("b1 ordinal: out of range refuses", "out of range" in str(e))
    # b1 regression: Alpha chapter 5 by ordinal == the numbered chapter 5
    secs = chapter_sections(FIXTURE_RESEARCH, 5)
    check("b1 Alpha compat: ordinal 5 is '5.x' sections",
          len(secs) == 8 and secs[0][0].startswith("5.1"), [n for n, _, _ in secs][:2])

    # b2/M4 must-catch: any skip null refuses extraction, listing chapters
    proj = td / "claims_p"
    proj.mkdir()
    (proj / "chapters.yaml").write_text(
        "chapters:\n  1: {stem: a, prefix: c1, skip: false}\n"
        "  2: {stem: b, prefix: c2, skip: null}\n")
    try:
        load_chapters(proj)
        check("M4: null skip refuses", False)
    except SystemExit as e:
        check("M4: null skip refuses and names the chapter",
              "undecided" in str(e) and "2" in str(e))
    check("M4: digest-check mode may read undecided manifests",
          load_chapters(proj, for_extraction=False)[2]["skip"] is None)
    (proj / "chapters.yaml").write_text(
        "chapters:\n  1: {stem: a, prefix: c1, skip: true}\n")
    check("M4: filled manifest loads", load_chapters(proj)[1]["skip"] is True)
    try:
        load_chapters(td / "nowhere")
        check("b2: missing manifest points at --propose", False)
    except SystemExit as e:
        check("b2: missing manifest points at --propose", "--propose" in str(e))

# b6 must-pass and must-catch
strings, floats = body_numbers("Revenue EUR 650m across 1.8 Mt, guidance 21bn, 535k units, 53 percent")
check("b6: raw EUR value matches its m-suffixed text",
      _num_in_body(650000000.0, strings, floats, "EUR"))
check("b6: raw EUR value matches its bn-suffixed text",
      _num_in_body(21000000000.0, strings, floats, "EUR"))
check("b6: unit count matches its k-suffixed text",
      _num_in_body(535000.0, strings, floats, "units"))
check("b6: share fraction still matches percent text",
      _num_in_body(0.53, strings, floats, "share"))
check("b6 must-catch: wrong raw value refuses",
      not _num_in_body(731000000.0, strings, floats, "EUR"))
check("b6 must-catch: no scaling outside the suffixed families",
      not _num_in_body(1800.0, strings, floats, "Mt"))
s2, f2 = body_numbers("market reaching $10.5bn by 2040, ~980k sets")
check("b6: USD raw value matches its bn-suffixed text (CJ4 rerun finding)",
      _num_in_body(10500000000.0, s2, f2, "USD"))
check("b6: sets raw value matches its k-suffixed text",
      _num_in_body(980000.0, s2, f2, "sets"))

# merge_new_sources onto an empty (flow-style) sources.yaml must produce
# valid YAML (found live: '[]' + block append is a parse error)
import yaml as _y
from engine.extract import merge_new_sources
with tempfile.TemporaryDirectory() as td2:
    sp = Path(td2) / "sources.yaml"
    sp.write_text("[]\n")
    merge_new_sources(sp, [{"key": "k1", "label": "L", "citation": "C"}])
    doc = _y.safe_load(sp.read_text())
    check("merge onto empty sources.yaml yields valid YAML",
          isinstance(doc, list) and doc[0]["key"] == "k1", sp.read_text()[:60])
    merge_new_sources(sp, [{"key": "k2", "label": "L2", "citation": "C2"}])
    doc = _y.safe_load(sp.read_text())
    check("second merge appends onto the block list",
          [d["key"] for d in doc] == ["k1", "k2"], doc)

# series invariant (owner 2026-08-31, the c301 case)
from engine.research import total_in_components, load_registry
c301 = {'Legs, slow walk': [250], 'Compute and AI': [120], 'Arms': [80],
        'Sensors and vision': [30], 'Other': [20], 'Average': [500]}
check("invariant catches c301's total row",
      total_in_components(c301) == 'Average')
c301_split = {'Legs, slow walk': [250], 'Compute and AI': [120],
              'Arms': [80], 'Sensors and vision': [30], 'Other': [20]}
check("legitimate composition with a coincidental sum passes "
      "(Legs = sum of the rest, found live)",
      total_in_components(c301_split) is None)
c323 = {'Tesla Optimus': [2.3], 'Figure 03': [2.3], 'Unitree G1': [0.42],
        'AgiBot A2-W': [2], 'AgiBot A2 bipedal': [0.7]}
check("invariant passes c323", total_in_components(c323) is None)
check("two equal rows do NOT trip it (below 3 rows)",
      total_in_components({'a': [5], 'b': [5]}) is None)
reg = load_registry(FIXTURE_CLAIMS)
check("invariant catches c241's Total row (registry legacy shape)",
      total_in_components(dict(reg.claims['c241'].rows)) is not None)
check("invariant passes c242 (the chartable cut)",
      total_in_components(dict(reg.claims['c242'].rows)) is None)

# deterministic ungraded marking
from engine.extract import mark_ungraded, check_ungraded_marked, UNGRADED_MARK
cl = [{"id": "x1", "tier": "UNKNOWN", "caveats": "House research; no external source named"},
      {"id": "x2", "tier": "P2", "caveats": ""},
      {"id": "x3", "tier": "UNKNOWN", "caveats": "author grade P5"}]
mark_ungraded(cl)
check("UNKNOWN without grade info gains the marker",
      UNGRADED_MARK in cl[0]["caveats"])
check("graded and non-UNKNOWN claims untouched",
      UNGRADED_MARK not in str(cl[1]) and UNGRADED_MARK not in cl[2]["caveats"])
check("gate catches a hand-stripped UNKNOWN",
      check_ungraded_marked([{"id": "y", "tier": "UNKNOWN", "caveats": ""}]) == ["y"])
check("gate passes after marking", check_ungraded_marked(cl) == [])

# CJ3: spec-identifier warning
from engine.extract import spec_identifier_warnings
bad = {"section": {"claims": [
    {"id": "z1", "type": "scalar", "value": 48, "unit": "V",
     "text": "48 V BMS product line, cross platform"}]}}
good = {"section": {"claims": [
    {"id": "z2", "type": "scalar", "value": 52, "unit": "V",
     "text": "measured nominal pack voltage of 52 V on the bench"}]}}
check("CJ3 warns on a spec-name scalar", bool(spec_identifier_warnings(bad)))
check("CJ3 silent on a measurement scalar",
      not spec_identifier_warnings(good), spec_identifier_warnings(good))

# A-table (8): a required slot filled with whitespace is missing
from engine.llm import validate_result
p = validate_result({"slots": {"step1_dur": "  "}}, [], None, ("slots",),
                    required_slots=["step1_dur"])
check("whitespace-only required slot counts as missing",
      any("required slot" in x for x in p))
p = validate_result({"slots": {"step1_dur": "2 weeks"}}, [], None, ("slots",),
                    required_slots=["step1_dur"])
check("filled required slot passes", not any("required slot" in x for x in p))

# signed-value relaxation (owner ruling, CJ4 sign conflict)
from engine.extract import load_direction_words, signed_value_check, check_section
down, up = load_direction_words()
check("whitelist file loads with both sections",
      "fell" in down and "rose" in up and len(down) >= 5)
s3, f3 = body_numbers("Output fell 21 percent over the period")
check("'fell 21 percent' accepts stored -0.21",
      signed_value_check(-0.21, s3, f3, "share", "BOF output fell 21 percent",
                         down, up) == "ok")
s4, f4 = body_numbers("the figure stands at 21 percent")
check("phantom -21 without a direction word is refused",
      signed_value_check(-0.21, s4, f4, "share",
                         "share of 21 percent", down, up) is None)
s5, f5 = body_numbers("fell 21 percent after rising in prior years")
check("conflicting direction words block as ambiguous",
      signed_value_check(-0.21, s5, f5, "share",
                         "fell 21 percent after rising earlier",
                         down, up) == "ambiguous")
check("explicit minus plus a direction word blocks as ambiguous",
      signed_value_check(-0.21, s5, f5, "share",
                         "fell by -21 percent", down, up) == "ambiguous")

print()

# magnitude-in-prose (owner ruling 2026-09-01, b6's mirror): a scaled-down
# value with the magnitude riding in caveats blocks; a full value quoting
# the source's suffix passes; foreign magnitudes next to non-currency
# units pass (not machine-judgeable whose magnitude it is)
from engine.research import magnitude_mismatch
c421 = {"id": "x1", "type": "scalar", "unit": "EUR", "value": 480,
        "text": "Enterprise value, EUR m",
        "caveats": "Value is in EUR millions as stated in the source."}
if not magnitude_mismatch(c421):
    print("MISS: c421 shape (scaled-down scalar) passed"); failed += 1
c465 = {"id": "x2", "type": "series", "unit": "EUR",
        "rows": {"Revenue": [2.6, 2.37]},
        "text": "Revenue, EUR bn",
        "caveats": "Values are in EUR billions as stated in the source."}
if not magnitude_mismatch(c465):
    print("MISS: c465 shape (scaled-down series) passed"); failed += 1
c101 = {"id": "x3", "type": "scalar", "unit": "EUR", "value": 6010000000,
        "text": "Net debt EUR 6,010m at 31 Dec 2025", "caveats": ""}
if magnitude_mismatch(c101):
    print("FALSE-POSITIVE: full value with quoted suffix refused"); failed += 1
c409 = {"id": "x4", "type": "scalar", "unit": "share", "value": 0.8,
        "text": "80% control at a $1.1bn valuation", "caveats": ""}
if magnitude_mismatch(c409):
    print("FALSE-POSITIVE: share with a foreign bn refused"); failed += 1
plain = {"id": "x5", "type": "scalar", "unit": "EUR", "value": 405,
         "text": "Blended realisation per tonne", "caveats": "Derived."}
if magnitude_mismatch(plain):
    print("FALSE-POSITIVE: small EUR value with no magnitude word refused"); failed += 1


# N30 quarantine (owner approved 2026-09-01): an unknown claim TYPE is
# quarantined singly with a loud count and a listable record; a KNOWN type
# with broken data still fails the whole registry (the boundary is
# a type vocabulary newer than the code, nothing else); a quarantined id referenced later fails
# at the point of use by name
import tempfile as _tf, os as _os, shutil as _sh
from engine.research import load_registry as _lr2, RegistryError as _RE
_td = _tf.mkdtemp()
_sh.copy(FIXTURE_CLAIMS + "/sources.yaml", _os.path.join(_td, "sources.yaml"))
open(_os.path.join(_td, "01_t.yaml"), "w").write("""
sections:
  - name: t
    claims:
      - {id: c901, type: scalar, text: ok, value: 405, unit: EUR,
         tier: P2, perimeter: p, source: null}
      - {id: c902, type: record, text: future thing,
         tier: P2, perimeter: p, source: null}
""")
_r = _lr2(_td)
if len(_r.claims) != 1 or len(_r.quarantined) != 1 \
        or _r.quarantined[0]["id"] != "c902" \
        or _r.quarantined[0]["type"] != "record":
    print("MISS: unknown type not quarantined singly"); failed += 1
if "c902" in _r.claims:
    print("MISS: quarantined id leaked into claims"); failed += 1
open(_os.path.join(_td, "01_t.yaml"), "w").write("""
sections:
  - name: t
    claims:
      - {id: c901, type: scalar, text: broken, value: not_a_number,
         unit: EUR, tier: P2, perimeter: p, source: null}
""")
try:
    _lr2(_td)
    print("MISS: known-type broken data no longer fails the registry"); failed += 1
except _RE:
    pass
_sh.rmtree(_td)


# locate_source_line (owner ruling 2026-09-01, the panel-v2 lesson): the
# Charlie/Bravo "13 countries" pair must resolve to each company's OWN
# line via block-head context; an unresolvable value returns None, never
# a guess
from engine.research import locate_source_line
from engine.extract import chapter_sections as _cs
_secs = {n: (b, l) for n, b, l in _cs(FIXTURE_RESEARCH, 6)}
_b63, _l63 = _secs["6.3 Verified players"]
_tsr = {"id": "t", "type": "scalar", "value": 13, "unit": "count",
        "text": "Countries", "perimeter": "Charlie, countries of operation"}
_der = {"id": "d", "type": "scalar", "value": 13, "unit": "count",
        "text": "Countries", "perimeter": "Bravo group, countries of operation, pre-Delta"}
_lt = locate_source_line(_tsr, _b63, _l63)
_ld = locate_source_line(_der, _b63, _l63)
if not (_lt and _ld and _lt != _ld):
    print("MISS: 13-countries pair not disambiguated (tsr=%s der=%s)" % (_lt, _ld)); failed += 1
else:
    _all = open(FIXTURE_RESEARCH).read().splitlines()
    if "Charlie" not in (_all[_lt-1] + _all[_lt-2]):
        print("MISS: Charlie line wrong (L%d)" % _lt); failed += 1
    if "4.4 Mt" not in _all[_ld-1] and "285" not in _all[_ld-1]:
        print("MISS: Bravo line wrong (L%d)" % _ld); failed += 1
_junk = {"id": "j", "type": "scalar", "value": 5, "unit": "count",
         "text": "Ambiguous fives", "perimeter": "no entity here"}
if locate_source_line(_junk, _b63, _l63) is not None:
    print("MISS: ambiguous value got a guessed line"); failed += 1


# GBP (owner item 6, 2026-09-01): renders with m/bn scaling like EUR/USD
from engine.resolve import render_claim as _rc
from schemas.models import ScalarClaim as _SC, Tier as _T, Unit as _U
_g = _SC(id="g", type="scalar", text="t", value=4e9, unit=_U.GBP,
         tier=_T.T2, perimeter="p", source=None)
if _rc(_g) != "\u00a34bn":  # abbreviations since 2026-09-16
    print("MISS: GBP does not scale (%r)" % _rc(_g)); failed += 1


# N27 (owner approved 2026-09-01): one-sided bounds. must-catch = the c423
# shape (body says "more than 3 Mt", claim stores bare 3); with bound set
# it passes; ceiling variant; render never prints a bound as a point.
from engine.extract import check_section as _cksec
def _sec27(claims):
    return {"section": {"name": "s", "claims": claims}}
_body27 = "Delta 2025: more than 3 Mt sold across metals. Capacity up to 800 kt."
_c27 = {"id": "c901", "type": "scalar", "text": "Volumes sold", "value": 3,
        "unit": "Mt", "tier": "P2", "perimeter": "p"}
_pr = _cksec(_sec27([_c27]), "s", _body27, ["c901"], set())
if not any("FLOOR" in p_ for p_ in _pr):
    print("MISS: bare floor value accepted (c423 shape)"); failed += 1
_pr = _cksec(_sec27([{**_c27, "bound": "floor"}]), "s", _body27, ["c901"], set())
if any("FLOOR" in p_ for p_ in _pr):
    print("FALSE-POSITIVE: bound floor still flagged"); failed += 1
_c28 = {"id": "c901", "type": "scalar", "text": "Capacity", "value": 800,
        "unit": "kt", "tier": "P2", "perimeter": "p"}
_pr = _cksec(_sec27([_c28]), "s", _body27, ["c901"], set())
if not any("CEILING" in p_ for p_ in _pr):
    print("MISS: bare ceiling value accepted"); failed += 1
_plain = {"id": "c901", "type": "scalar", "text": "Plain", "value": 2025,
          "unit": "count", "tier": "P2", "perimeter": "p"}
_pr = _cksec(_sec27([_plain]), "s", _body27, ["c901"], set())
if any("FLOOR" in p_ or "CEILING" in p_ for p_ in _pr):
    print("FALSE-POSITIVE: unqualified value flagged by N27"); failed += 1


# locator hardening (owner adjudication 2026-09-01, the c457 case): a
# single-digit value locates only through entity context; "1" never
# matches inside "1,383"; the real c457 resolves to Foxtrot's own line
_c457 = {"id": "c457", "type": "scalar", "value": 1, "unit": "Mt",
         "text": "Ferrous volume, 2025",
         "perimeter": "Foxtrot, ferrous volumes, 2025"}
_ln = locate_source_line(_c457, _b63, _l63)
_all2 = open(FIXTURE_RESEARCH).read().splitlines()
if _ln is None or "1 Mt ferrous" not in _all2[_ln-1]:
    print("MISS: c457 shape not located to its own line (got %s)" % _ln); failed += 1
_bare = {"id": "x", "type": "scalar", "value": 1, "unit": "Mt",
         "text": "One", "perimeter": "no entity words here at all"}
if locate_source_line(_bare, _b63, _l63) is not None:
    print("MISS: entity-less single digit nominated a line"); failed += 1
if locate_source_line(
        {"id": "x", "type": "scalar", "value": 1, "unit": "Mt",
         "text": "Thousands trap", "perimeter": "Golf figure"},
        "Golf EBITDA SEK 1,383m this year.", 100) is not None:
    print("MISS: bare 1 matched inside 1,383"); failed += 1


# P2-requires-source (owner definition completion 2026-09-01): P2 with a
# null source is an impossible state - extract refuses; P2 with a key and
# UNKNOWN with null both pass
from engine.research import p2_requires_source
if not p2_requires_source({"id": "z1", "tier": "P2", "source": None}):
    print("MISS: P2 with null source accepted"); failed += 1
if p2_requires_source({"id": "z2", "tier": "P2", "source": "some_key"}):
    print("FALSE-POSITIVE: sourced P2 refused"); failed += 1
if p2_requires_source({"id": "z3", "tier": "UNKNOWN", "source": None}):
    print("FALSE-POSITIVE: unsourced UNKNOWN refused"); failed += 1


# source-index pass (owner approved 2026-09-01): the s12 parser yields
# graded candidates and negatives, and extraction never claims the chapter
from engine.source_index import parse_source_index
from engine.extract import chapter_sections as _cs12
_b12 = "\n".join(b for _, b, _ in _cs12(FIXTURE_RESEARCH, 12))
_cands = parse_source_index(_b12)
_hints = [c["tier_hint"] for c in _cands]
if _hints.count("T1") < 4:
    print("MISS: s12 P1 list under-parsed (%d T1 hints)" % _hints.count("T1")); failed += 1
if not any(c["negative"] and c["note"] and "DEAD LINK" in c["note"] for c in _cands):
    print("MISS: DEAD LINK row not negative"); failed += 1
if not any(c["negative"] and "6.1" in c["citation"] for c in _cands):
    print("MISS: the P3 competitive-read-outs line not captured"); failed += 1
if not any("gmk.center" in (c.get("url") or "") for c in _cands):
    print("MISS: gmk.center candidate absent"); failed += 1
if any(not c["negative"] and c["tier_hint"] == "T3" for c in _cands):
    print("MISS: a P3 candidate is not marked negative"); failed += 1


# derived-claim inheritance (owner rule 2026-09-01): c123 live is the
# must-pass; a child whose basis differs from its parent, and a child
# missing an inherited page lock, both block
from engine.research import derived_inheritance_problems, load_registry as _lrI
_rI = _lrI(FIXTURE_CLAIMS)
if derived_inheritance_problems(_rI):
    print("MISS: live claims/bcm (c123 lineage) fails inheritance"); failed += 1

# parents_snapshot (H1, owner order 2026-09-04: the load check shipped
# 2026-09-03 with a CLAIMED synthetic test that never existed - s21
# violation found by the mechanism audit). Three cases: correct stamp
# loads clean; a changed parent BLOCKS; a missing parent stamp BLOCKS.
from engine.research import parent_fingerprint as _pfp
from schemas.models import ScalarClaim as _SCs, Tier as _Ts, Unit as _Us
import types as _tS
def _mks(cid, text="t", value=1.0, df=None, snap=None):
    return _SCs(id=cid, type="scalar", text=text, value=value, unit=_Us.MT,
                tier=_Ts.T2, perimeter="p", source="k",
                derived_from=df, parents_snapshot=snap)
_par = _mks("pp1", text="fifteen countries", value=15.0)
_okkid = _mks("kd1", df=["pp1"], snap={"pp1": _pfp(_par)})
_regA = _tS.SimpleNamespace(claims={"pp1": _par, "kd1": _okkid})
if [x for x in derived_inheritance_problems(_regA) if "kd1" in x]:
    print("MISS: correctly stamped derivation flagged"); failed += 1
_changed = _mks("pp1", text="fifteen countries", value=14.0)
_regB = _tS.SimpleNamespace(claims={"pp1": _changed, "kd1": _okkid})
if not any("CHANGED since derivation" in x for x in
           derived_inheritance_problems(_regB)):
    print("MISS: changed parent not caught by parents_snapshot"); failed += 1
_par2 = _mks("pp2", text="other", value=3.0)
_halfkid = _mks("kd2", df=["pp1", "pp2"], snap={"pp1": _pfp(_par)})
_regC = _tS.SimpleNamespace(claims={"pp1": _par, "pp2": _par2, "kd2": _halfkid})
if not any("misses parent pp2" in x for x in
           derived_inheritance_problems(_regC)):
    print("MISS: half-stamped snapshot not caught"); failed += 1
from schemas.models import ScalarClaim as _SCi, Tier as _Ti, Unit as _Ui
def _mki(cid, basis=None, nwp=None, df=None):
    return _SCi(id=cid, type="scalar", text="t", value=1.0, unit=_Ui.MT,
                tier=_Ti.T2, perimeter="p", source="k",
                comparability_basis=basis, never_with_page=nwp or [],
                derived_from=df)
import types as _tI
_fake = _tI.SimpleNamespace(claims={
    "p1": _mki("p1", basis="steel_only"),
    "kid": _mki("kid", basis="all_waste", df=["p1"])})
if not any("parental basis" in x for x in derived_inheritance_problems(_fake)):
    print("MISS: child-parent basis conflict not caught"); failed += 1
_fake2 = _tI.SimpleNamespace(claims={
    "p1": _mki("p1", nwp=["x1"]), "x1": _mki("x1"),
    "kid": _mki("kid", df="p1")})
if not any("inherited lock" in x for x in derived_inheritance_problems(_fake2)):
    print("MISS: missing inherited page lock not caught"); failed += 1
_fake3 = _tI.SimpleNamespace(claims={
    "p1": _mki("p1", basis="steel_only"), "p2c": _mki("p2c", basis="all_waste"),
    "kid": _mki("kid", basis="steel_only", df=["p1", "p2c"])})
if not any("disagree" in x for x in derived_inheritance_problems(_fake3)):
    print("MISS: multi-parent basis disagreement not caught"); failed += 1


# multi-value + categorical-evidence rules (owner 2026-09-02, the
# Bravo L507 must-catch): an atom where the text says "runs all
# three modes" is refused; a set of confirmable labels with a verbatim
# evidence quote passes; a fabricated quote is refused
from engine.extract_attributes import check_cells as _cc
_spec507 = {"columns": [{"key": "am", "domain": "scale",
                         "scale": ["in-plant", "container collection",
                                   "customer delivers to yard", "port export"],
                         "value_structures_allowed": ["atom_categorical", "set", "empty"]}],
            "rows_expected": [["Bravo"]]}
_body507 = ("**Bravo (France)**\n"
            "- **Runs all three modes**: in-plant industrial services "
            "(\"global management on industrial sites\"), container "
            "collection, and the Eco-VHU network")
_reg507 = type("R", (), {"claims": {}})()
_pr = _cc({"rows": [{"key": ["Bravo"], "cells": {"am": {
    "kind": "atom_categorical", "label": "in-plant",
    "evidence": "Runs all three modes"}}}]}, _spec507, _body507, _reg507)
if not any("give a set" in x for x in _pr):
    print("MISS: L507 atom-compression not caught"); failed += 1
_pr = _cc({"rows": [{"key": ["Bravo"], "cells": {"am": {
    "kind": "set", "members": ["in-plant", "container collection"],
    "evidence": "Runs all three modes"}}}]}, _spec507, _body507, _reg507)
if _pr:
    print("MISS: confirmable set refused: %s" % _pr); failed += 1
_pr = _cc({"rows": [{"key": ["Bravo"], "cells": {"am": {
    "kind": "set", "members": ["in-plant", "container collection"],
    "evidence": "quote that is not in the text"}}}]}, _spec507, _body507, _reg507)
if not any("not found verbatim" in x for x in _pr):
    print("MISS: fabricated evidence quote accepted"); failed += 1
_pr = _cc({"rows": [{"key": ["Bravo"], "cells": {"am": {
    "kind": "set", "members": ["in-plant", "mill captive"],
    "evidence": "Runs all three modes"}}}]}, _spec507, _body507, _reg507)
if not any("outside scale" in x for x in _pr):
    print("MISS: off-scale set member accepted"); failed += 1


# entity-boundary rule (owner 2026-09-02, the Golf Metal International
# must-catch): evidence from a longer entity extending the row name is
# refused; the row's own evidence passes
from engine.extract_attributes import check_cells as _cc2
_specB = {"columns": [{"key": "am", "domain": "scale",
                       "scale": ["container collection", "merchant purchase"],
                       "value_structures_allowed": ["atom_categorical", "set", "empty"]}],
          "rows_expected": [["Golf"]]}
_bodyB = ("**Golf Metall / Golf Recycling (Sweden)**\n"
          "- Same mode as Charlie: scheduled collection\n"
          "- Golf Metal International is the group's sales and trading arm")
_regB = type("R", (), {"claims": {}})()
_pr = _cc2({"rows": [{"key": ["Golf"], "cells": {"am": {
    "kind": "atom_categorical", "label": "merchant purchase",
    "evidence": "Golf Metal International is the group's sales and trading arm"}}}]},
    _specB, _bodyB, _regB)
if not any("boundary" in x for x in _pr):
    print("MISS: sister-entity evidence accepted (Golf must-catch)"); failed += 1
_pr = _cc2({"rows": [{"key": ["Golf"], "cells": {"am": {
    "kind": "atom_categorical", "label": "container collection",
    "evidence": "Same mode as Charlie: scheduled collection"}}}]},
    _specB, _bodyB, _regB)
if any("boundary" in x for x in _pr):
    print("FALSE-POSITIVE: own-line evidence flagged as boundary"); failed += 1


# hard/soft boundary split (owner 2026-09-02, second round): prose cells
# MAY mention a related entity, but the sentence must NAME the
# relationship; scale cells stay hard (the must-catch above)
_specP = {"columns": [{"key": "bm", "domain": "prose",
                       "value_structures_allowed": ["prose", "empty"]}],
          "rows_expected": [["Golf"]]}
_okP = ("Golf collects on schedule. Sales and trading of the recovered "
        "metal sit with a sister company, Golf Metal International, the "
        "group's trading arm.")
_pr = _cc2({"rows": [{"key": ["Golf"], "cells": {"bm": {
    "kind": "prose", "text": _okP}}}]}, _specP, _bodyB, _regB)
if any("relationship" in x or "boundary" in x for x in _pr):
    print("FALSE-POSITIVE: attributed prose mention flagged: %s" % _pr)
    failed += 1
_badP = ("Golf collects on schedule. Golf Metal International sells "
         "and trades the recovered metal.")
_pr = _cc2({"rows": [{"key": ["Golf"], "cells": {"bm": {
    "kind": "prose", "text": _badP}}}]}, _specP, _bodyB, _regB)
if not any("without stating its relationship" in x for x in _pr):
    print("MISS: unattributed prose mention accepted"); failed += 1


# N32 (activated 2026-09-02): a value the body states as an approximation
# must carry approx - bare blocks, approx passes, and floor is NEVER the
# fix for an approximation
_bodyN32 = "Table currently carries roughly 10 Mt across materials."
_cN32 = {"id": "c990", "type": "scalar", "text": "Volume", "value": 10,
         "unit": "Mt", "tier": "P2", "perimeter": "p"}
_pr = _cksec(_sec27([_cN32]), "s", _bodyN32, ["c990"], set())
if not any("APPROXIMATION" in x for x in _pr):
    print("MISS: bare approximation accepted (c454 shape)"); failed += 1
_pr = _cksec(_sec27([{**_cN32, "approx": True}]), "s", _bodyN32, ["c990"], set())
if any("APPROXIMATION" in x for x in _pr):
    print("FALSE-POSITIVE: approx-marked value flagged"); failed += 1
from engine.resolve import render_claim as _rcN
from schemas.models import ScalarClaim as _SCN, Tier as _TN, Unit as _UN
_a = _SCN(id="a", type="scalar", text="t", value=5, unit=_UN.MT,
          tier=_TN.T2, perimeter="p", source="k", approx=True)
if _rcN(_a) != "~5 Mt":
    print("MISS: approx renders %r" % _rcN(_a)); failed += 1

print("selftest_extract:", "PASS" if not failed else "%d FAILURE(S)" % failed)
sys.exit(1 if failed else 0)
