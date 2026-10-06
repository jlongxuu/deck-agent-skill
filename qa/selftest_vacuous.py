#!/usr/bin/env python3
"""Positive tests for the denominator rule (revision_01 s27, general form).

The rule: any check that can report "all N present" or "clean" must state
its denominator, and a zero denominator is a FAILURE, never a pass. Found
live when chart-data-applied reported "all 0 ppttc numbers present" on a
share-unit chart - the arbiter that guards against s22's silent failure
was itself passing vacuously.

s21 discipline: each guarded check gets a case it MUST catch (the
zero-denominator input) and a case it must still pass (a real input).

    python3 qa/selftest_vacuous.py
"""

import json
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
REPO = Path(__file__).resolve().parents[1]

# The client registry and research file this suite used to open are not in
# the repository (owner order 2026-10-07): they carry a real project's
# companies, people and deal terms. qa/fixtures/claims_demo and
# qa/fixtures/research_demo.md are the same files with the organisations
# renamed Alpha, B, C..., the people removed and the deal detail
# neutralised; every field, level and entry count is identical, so this
# suite checks exactly what it checked before.
FIXTURE_CLAIMS = "qa/fixtures/claims_demo"
FIXTURE_RESEARCH = "qa/fixtures/research_demo.md"


# A fresh clone carries no build/ directory (it is generated, and .gitignore
# keeps it out), so this suite has nothing to run against. Say so plainly and
# pass: a consultant following docs/INSTALL.md must be able to tell "not
# installed" from "nothing built yet" (owner order 2026-10-07).
_NEEDS = REPO / "build" / "decks"
if not _NEEDS.exists():
    print("%s: SKIPPED, needs %s which a fresh clone does not carry "
          "(build one page first, then rerun)" % ('selftest_vacuous', _NEEDS))
    raise SystemExit(0)
PY = sys.executable

failed = 0


def check(name, ok, detail=""):
    global failed
    if not ok:
        failed += 1
        print("FAIL %s %s" % (name, detail))
    else:
        print("ok   %s" % name)


with tempfile.TemporaryDirectory() as td:
    td = Path(td)

    # 1. chart-data-applied: a ppttc with no numeric/percentage cells must
    # FAIL against any deck (must-catch), and a real page still passes
    # (must-pass, run against the rehearsal artefacts)
    real_page = REPO / "build/decks/bcm_rfp_technical/pages/p07_column_simple_with_insights"
    empty_ppttc = td / "empty.ppttc"
    empty_ppttc.write_text(json.dumps(
        [{"template": "x.pptx",
          "data": [{"name": "chart_main",
                    "table": [[None, {"string": "a"}],
                              [{"string": "row"}, {"string": "text only"}]]}]}]))
    r = subprocess.run([PY, "qa/qa_pptx.py", str(real_page / "final.pptx"),
                        "--ppttc", str(empty_ppttc)], capture_output=True,
                       text=True, cwd=REPO)
    check("chart-data-applied catches zero-cell ppttc",
          r.returncode != 0 and "nothing to verify" in r.stdout, r.stdout[-200:])
    r = subprocess.run([PY, "qa/qa_pptx.py", str(real_page / "final.pptx"),
                        "--ppttc", str(real_page / "out.ppttc")],
                       capture_output=True, text=True, cwd=REPO)
    check("forward direction still green on the Alpha technical page",
          "all 8 ppttc numbers present" in r.stdout, r.stdout[-200:])
    check("reverse check retroactively catches the Alpha technical page's "
          "phantom total (92 = sum of eight countries' growth PERCENTAGES, "
          "stacked pre-fix; the frozen rehearsal artefact keeps the defect "
          "as evidence)",
          r.returncode != 0 and "92.0" in r.stdout, r.stdout[-200:])

    # 2. text scan: a deck with no slide text must FAIL
    from pptx import Presentation
    blank = td / "blank.pptx"
    prs = Presentation()
    prs.slides.add_slide(prs.slide_layouts[6])  # blank layout, no text
    prs.save(str(blank))
    r = subprocess.run([PY, "qa/qa_pptx.py", str(blank)], capture_output=True,
                       text=True, cwd=REPO)
    check("text scan catches a textless deck",
          r.returncode != 0 and "no slide text" in r.stdout, r.stdout[-200:])
    r = subprocess.run([PY, "qa/qa_pptx.py", str(real_page / "final.pptx")],
                       capture_output=True, text=True, cwd=REPO)
    check("text scan still passes a real page and states its denominator",
          r.returncode == 0 and "text scan covered" in r.stdout, r.stdout[-200:])

    # 3. qa_ppttc: an empty array must FAIL (regression pin on existing
    # behaviour, now part of this rule's test set)
    empty_arr = td / "empty_arr.ppttc"
    empty_arr.write_text("[]")
    r = subprocess.run([PY, "qa/qa_ppttc.py", str(empty_arr)],
                       capture_output=True, text=True, cwd=REPO)
    check("qa_ppttc catches an empty array",
          r.returncode != 0 and "array is empty" in r.stdout, r.stdout[-200:])

    # 4. footnote gate: zero cited claims must WARN, not silently return
    from engine.gates import gate_footnote_present
    from engine.research import load_registry
    from schemas.models import PageSpec, Report
    registry = load_registry(str(REPO / FIXTURE_CLAIMS))
    spec = PageSpec(layout="cover_title", genre="proposal",
                    title="A title", slots={})
    report = Report()
    gate_footnote_present(spec, registry, [], report)
    check("footnote gate reports its zero denominator",
          any(f.rule == "footnote-missing" and "vacuous" in f.message
              for f in report.warnings()),
          str(report))

    # 5. verify_layout_params: an empty truth set must fail, a full one pass
    import engine.verify_layout_params as vlp
    saved = vlp.TRUTH
    try:
        vlp.TRUTH = {}
        rc = vlp.main()
        check("layout-params verification catches an empty truth set", rc == 1)
    finally:
        vlp.TRUTH = saved

# reverse chart-label check (third silent variant: a number ON the chart
# that exists nowhere in the payload - the p08/p10 phantom totals)
fx = REPO / "qa" / "fixtures"
for name, ppttc in (("phantom_total_p08", "phantom_total_p08"),
                    ("phantom_total_p10", "phantom_total_p10")):
    r = subprocess.run([PY, "qa/qa_pptx.py", str(fx / (name + ".final.pptx")),
                        "--ppttc", str(fx / (ppttc + ".ppttc"))],
                       capture_output=True, text=True, cwd=REPO)
    check("reverse check catches %s's phantom total" % name,
          r.returncode != 0 and "chart-label-unexplained" in r.stdout,
          r.stdout[-150:])
r = subprocess.run([PY, "qa/qa_pptx.py",
                    "build/decks/forvia_rfp/pages/p09_column_simple_with_insights/final.pptx",
                    "--ppttc",
                    "build/decks/forvia_rfp/pages/p09_column_simple_with_insights/out.ppttc",
                    "--stacked-decomposition"],
                   capture_output=True, text=True, cwd=REPO)
check("reverse check passes a true decomposition total (p09, 300+200=500)",
      r.returncode == 0 and "all explained" in r.stdout, r.stdout[-150:])
r = subprocess.run([PY, "qa/qa_pptx.py",
                    "build/decks/forvia_rfp/pages/p08_column_simple_with_insights/final.pptx",
                    "--ppttc",
                    "build/decks/forvia_rfp/pages/p08_column_simple_with_insights/out.ppttc"],
                   capture_output=True, text=True, cwd=REPO)
check("rebuilt comparison page passes STRICT (transpose removed the total)",
      r.returncode == 0, r.stdout[-150:])

print()
print("selftest_vacuous:", "PASS" if not failed else "%d FAILURE(S)" % failed)
sys.exit(1 if failed else 0)
