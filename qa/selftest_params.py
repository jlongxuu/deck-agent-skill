#!/usr/bin/env python3
"""Layout-params regressions (2026-09-04).

Two live incidents this round, both from the same build:

  1. apply_geometry spent a round writing to a stale flat `out` while
     the chain continued on the untouched _work/ copy (relocation round
     moved the copy, not the call). verify_geometry now reads the file
     the chain uses and names what is missing/lingering.
  2. static remove_on_build entries kept naming shapes that count-n
     geometry deletes (slot_icon_3 at n=2) - postprocess then refuses.
     effective_mapping filters manual lists by n.
"""
import shutil
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from engine.build_page import load_brand_pack
from engine.layout_params import (ParamsError, apply_geometry,

                                  effective_mapping, read_params_config,
                                  verify_geometry)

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


def check(label, ok):
    global failed
    print("%s %s" % ("ok  " if ok else "MISS", label))
    if not ok:
        failed += 1


cfg = read_params_config("brand/dwdg/mapping.yaml")

# 1a. geometry applied to the file the chain uses -> verify passes
with tempfile.TemporaryDirectory() as td:
    work = Path(td) / "lrs.pptx"
    shutil.copy2("brand/dwdg/layouts/labeled_row_stack.pptx", work)
    apply_geometry(work, "labeled_row_stack", cfg, 2)
    try:
        verify_geometry(work, "labeled_row_stack", cfg, 2)
        check("verify passes on a correctly-geometried file", True)
    except ParamsError as e:
        check("verify passes on a correctly-geometried file (%s)" % e, False)

    # 1b. the incident shape: a file carrying count-2 geometry is NOT a
    # valid count-4 build (stale-file class) - verify must name it
    try:
        verify_geometry(work, "labeled_row_stack", cfg, 4)
        check("verify catches a stale file with the wrong n", False)
    except ParamsError as e:
        check("verify catches a stale file with the wrong n",
              "missing" in str(e) and "slot_label_3" in str(e))

# 1c. columns kind: lingering unit detected (template is n=3; verify
# against n=2 must flag col3 still present)
with tempfile.TemporaryDirectory() as td:
    work = Path(td) / "hc.pptx"
    shutil.copy2("brand/dwdg/layouts/headed_columns.pptx", work)
    try:
        verify_geometry(work, "headed_columns", cfg, 2)
        check("verify catches lingering units above n", False)
    except ParamsError as e:
        check("verify catches lingering units above n",
              "carries" in str(e) and "slot_col3_head" in str(e))

# 2. manual clearing lists follow the geometry
brand = load_brand_pack("brand/dwdg/mapping.yaml")
hc = brand.require("headed_columns")
eff2 = effective_mapping(hc, "headed_columns", cfg, 2)
check("remove_on_build drops the deleted unit's icon at n=2",
      "slot_icon_3" not in eff2.remove_on_build()
      and "slot_icon_2" in eff2.remove_on_build())
eff3 = effective_mapping(hc, "headed_columns", cfg, 3)
check("remove_on_build keeps all icons at template n",
      set(eff3.remove_on_build()) >= {"slot_icon_1", "slot_icon_2",
                                      "slot_icon_3"})

# run-context guard (owner ruling 2026-09-04, A10): a build_page run
# outside a deck refuses without --direct-run; with it, the bypass is
# stamped into the as-built manifest; --deck-context (build_deck's own
# flag) passes the guard without the stamp.
import json
import subprocess
import sys as _sys

with tempfile.TemporaryDirectory() as td:
    base = [_sys.executable, "engine/build_page.py",
            "examples/spec_cover_test.yaml", "--claims", FIXTURE_CLAIMS,
            "-o", str(Path(td) / "g.pptx"), "--fill"]
    r = subprocess.run(base, capture_output=True, text=True, timeout=300)
    check("direct run without the flag refuses (rc 12)",
          r.returncode == 12 and "--direct-run" in r.stdout)
    r = subprocess.run(base + ["--direct-run"], capture_output=True,
                       text=True, timeout=300)
    mp = Path(td) / "g.final.as_built.json"
    ok = r.returncode == 0 and mp.exists()
    ctx = json.loads(mp.read_text())["run_context"] if ok else ""
    check("--direct-run builds and stamps the bypass into the manifest",
          ok and ctx.startswith("DIRECT RUN"))
    r = subprocess.run(base + ["--deck-context"], capture_output=True,
                       text=True, timeout=300)
    ctx2 = json.loads(mp.read_text()).get("run_context")
    check("--deck-context passes the guard with NO bypass stamp",
          r.returncode == 0 and ctx2 is None)

# direct-path hand-fill guard (owner order 2026-09-06): a rerun onto a
# final carrying hand edits must refuse (return 14), never clobber
import json as _json
import subprocess as _sp
import sys as _sys2
from pptx import Presentation as _Pf
with tempfile.TemporaryDirectory() as td:
    base = [_sys2.executable, "engine/build_page.py",
            "examples/spec_cover_test.yaml", "--claims", FIXTURE_CLAIMS,
            "-o", str(Path(td) / "h.pptx"), "--fill", "--direct-run"]
    r = _sp.run(base, capture_output=True, text=True, timeout=300)
    fin = Path(td) / "h.final.pptx"
    check("guard baseline: first build lands", r.returncode == 0 and fin.exists())
    # hand-edit a rendered slot
    prs = _Pf(str(fin))
    sh = next(x for x in prs.slides[0].shapes if x.name == "slot_title")
    sh.text_frame.paragraphs[0].runs[0].text = "HAND EDITED BY A HUMAN"
    prs.save(str(fin))
    r2 = _sp.run(base, capture_output=True, text=True, timeout=300)
    check("rerun onto hand-edited final refuses (rc 14)",
          r2.returncode == 14 and "hand-edit" in r2.stdout.lower())
    check("hand-edited final left untouched",
          "HAND EDITED BY A HUMAN" in _Pf(str(fin)).slides[0]
          .shapes[1].text_frame.text or any(
              "HAND EDITED BY A HUMAN" in x.text_frame.text
              for x in _Pf(str(fin)).slides[0].shapes
              if getattr(x, "has_text_frame", False)))

# H3 (owner order 2026-09-04): the capacity constants live ONCE in
# engine/text_metrics; mapping's cpl_per_inch is a config input that must
# equal the constant (a drifted copy is the exact failure H3 closed).
# Baseline numbers pinned from the pre-unification capture - digit-equal
# was verified before this test existed; a future change here is a
# RECALIBRATION and needs its own evidence.
from engine.text_metrics import (CPL_PER_INCH_AT_11PT, FOOTNOTE_LINE_EMU,
                                 cpl_inch, line_emu)
import yaml as _y
check("line_emu(11) pinned (1.2 x 11 pt, recalibrated 2026-09-14)", line_emu(11) == 167640)
check("line_emu(8) pinned (1.2 x 8 pt)", line_emu(8) == 121920)
# recalibrated 2026-09-15 (owner order, whitespace numerator): PowerPoint's
# own line counts on Arial body text, see engine/text_metrics
check("cpl_inch(11) pinned (14.2, recalibrated 2026-09-15)", abs(cpl_inch(11) - 14.2) < 1e-9)
check("cpl_inch(8) pinned (14.2 x 11 / 8)", abs(cpl_inch(8) - 14.2 * 11 / 8) < 1e-9)
check("footnote line footprint pinned (empirical, not the pitch model)",
      FOOTNOTE_LINE_EMU == 147969 and FOOTNOTE_LINE_EMU != line_emu(8))
import re as _re
import yaml
_hits = _re.findall(r"cpl_per_inch:\s*([\d.]+)", open("brand/dwdg/mapping.yaml").read())
_col_blocks = [k for k, v in (yaml.safe_load(open("brand/dwdg/mapping.yaml")).get("params") or {}).items()
               if isinstance(v, dict) and v.get("kind") == "columns"]
check("mapping cpl_per_inch present once per columns params block (headed_columns; chart_over_cards since 2026-09-17)",
      len(_hits) == len(_col_blocks) == 2)
check("every mapping cpl_per_inch == the single-source constant",
      _hits and all(abs(float(h) - CPL_PER_INCH_AT_11PT) < 1e-9 for h in _hits))

if failed:
    print("selftest_params: %d MISS" % failed)
    raise SystemExit(1)
print("selftest_params: PASS")
