#!/usr/bin/env python3
"""think-cell chart labels rewritten after the fill (owner ruling 2026-09-15):
the plan's default decisions, the field validation, the rewrite on a built page
copy with read-back, and the page_intent wiring."""
import shutil
import sys
import tempfile
from pathlib import Path

import yaml

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
from engine.chart_labels import (ChartLabelError, LEGEND_PREFIX, _text, apply_to_file, field_problems,  # noqa: E402
                                 fmt, plan_from_series, tagged_text_shapes, verify)
from engine.page_intent import IntentError, generate  # noqa: E402

fails = []


def check(name, ok, detail=""):
    print("%s %s%s" % ("ok  " if ok else "MISS", name, (" - " + str(detail)[:220]) if (detail and not ok) else ""))
    if not ok:
        fails.append(name)


# --- the plan's defaults -----------------------------------------------------
rows_c = {"Base": [2000, 800, 800], "Range to upper bound": [0, 500, 300]}
cols3 = ["Announced capacity 2030", "Demand 2030", "Realistic output 2030"]
p = plan_from_series(rows_c, cols3, True)
check("integers everywhere -> decimals 0", p["decimals"] == 0, p["notes"])
check("base plus range names a construction -> percentages off by default", p["percentages"] is False, p["notes"])
check("series names default: beside the first column", p["series_names"] is True)
check("values exclude empty segments, totals per column", p["values"] == [2000.0, 800.0, 800.0, 500.0, 300.0] and p["totals"] == [2000.0, 1300.0, 1100.0], (p["values"], p["totals"]))
rows_d = {"Germany": [2.1, 1.9, 1.9], "Spain": [0.9, 0.8, 0.8], "Czechia": [0.2, 0.2, 0.3]}
q = plan_from_series(rows_d, [2023, 2024, 2025], True)
check("a fraction anywhere -> decimals 1", q["decimals"] == 1, q["notes"])
check("parts of one total, country rows -> percentages on by default", q["percentages"] is True, q["notes"])
check("one series -> percentages off by default", plan_from_series({"Pool": [1, 2, 3]}, [1, 2, 3], True)["percentages"] is False)
check("a comparison (no parts_of_one_total) -> percentages off by default", plan_from_series(rows_d, [1, 2, 3], False)["percentages"] is False)
e = plan_from_series(rows_d, [2023, 2024, 2025], True, decimals=0, percentages=False, series_names="legend")
check("explicit fields win and are noted as set in the intent", e["decimals"] == 0 and e["percentages"] is False and e["series_names"] == "legend"
      and any("set in the intent" in n for n in e["notes"]), e["notes"])
check("fmt prints the house thousands format", fmt(2000, 0) == "2,000" and fmt(2000, 1) == "2,000.0" and fmt(0.25, 1) == "0.2" or fmt(0.25, 1) == "0.3")
check("field validation: bad decimals / percentages / series_names each named",
      len(field_problems("u", decimals=2, percentages="yes", series_names="left")) == 3
      and field_problems("u", decimals="auto", percentages=True, series_names="legend") == []
      and field_problems("u", decimals="0") == [], field_problems("u", decimals=2, percentages="yes", series_names="left"))

# --- the rewrite on a built page ----------------------------------------------
from pptx import Presentation  # noqa: E402
FINAL = REPO / "build/standalone/european-battery-demand-could-reach-demand-10/european-battery-demand-could-reach-demand-10.final.pptx"
if FINAL.exists():
    tmp = Path(tempfile.mkdtemp())
    def texts_of(slide):  # fields (a:fld) are not runs in python-pptx; read every a:t
        return [_text(sh) for sh in tagged_text_shapes(slide)]
    before = texts_of(Presentation(str(FINAL)).slides[0])
    check("fixture: the built page prints one decimal and percentages", "800.0(62%)" in before, before[:6])
    a = tmp / "a.pptx"; shutil.copy(FINAL, a)
    lines = apply_to_file(a, plan_from_series(rows_c, cols3, True))
    texts = texts_of(Presentation(str(a)).slides[0])
    check("default plan on the battery page: 800 and 2,000, no decimals, no percentages", "800" in texts and "2,000" in texts and not any("%" in t or ".0" in t for t in texts), texts)
    check("report names the counts and the read-back", any("8 value label(s)" in x and "5 percentage(s) dropped" in x for x in lines) and any("read back" in x for x in lines), lines)
    check("series names stay when series_names is true", "Base" in texts and "Range to upper bound" in texts)
    b = tmp / "b.pptx"; shutil.copy(FINAL, b)
    lines = apply_to_file(b, plan_from_series(rows_c, cols3, True, series_names="legend"))
    sl = Presentation(str(b)).slides[0]
    texts = texts_of(sl)
    legend = [sh for sh in sl.shapes if sh.name.startswith(LEGEND_PREFIX)]
    check("legend: series label shapes removed, two swatches and two texts drawn under the chart",
          "Base" not in texts and len(legend) == 4 and {sh.text_frame.text for sh in legend if sh.has_text_frame and sh.text_frame.text} == {"Base", "Range to upper bound"}, [sh.name for sh in legend])
    frame = [sh for sh in sl.shapes if getattr(sh, "has_chart", False) and sh.has_chart][0]
    from engine.chart_labels import tagged_text_shapes as _tts
    _boxes = [(sh.left, sh.top, sh.left + sh.width, sh.top + sh.height) for sh in _tts(sl)]
    _clear = all(not (sh.left < bx1 and bx0 < sh.left + sh.width and sh.top < by1 and by0 < sh.top + sh.height) for sh in legend for bx0, by0, bx1, by1 in _boxes)
    check("legend clears every think-cell text shape and ends above the footer rule (this page: on the header's unit line, the category labels leave no room below)",
          _clear and all(sh.top + sh.height < 6453188 for sh in legend) and any("unit line" in x for x in lines), lines)
    check("verify: clean on the plan it was drawn for", verify(sl, plan_from_series(rows_c, cols3, True, series_names="legend")) == [])
    check("verify: the same page fails a plan that wants percentages and one decimal",
          len(verify(sl, plan_from_series(rows_c, cols3, True, decimals=1, percentages=True, series_names=True))) >= 2)
    c = tmp / "c.pptx"; shutil.copy(FINAL, c)
    lines = apply_to_file(c, plan_from_series(rows_c, cols3, True, decimals=1, percentages=True))
    texts = texts_of(Presentation(str(c)).slides[0])
    check("decimals 1 with percentages on keeps the template's form", "800.0(62%)" in texts and "1,300.0" in texts, texts)
    d = tmp / "d.pptx"; shutil.copy(FINAL, d)
    try:
        apply_to_file(d, plan_from_series({"Base": [1, 2, 3], "Range to upper bound": [0, 1, 1]}, cols3, True))
        check("a label that matches no intent value is refused in plain text", False)
    except ChartLabelError as exc:
        check("a label that matches no intent value is refused in plain text", "matches no value of the intent" in str(exc), str(exc)[:150])
    from engine.verify_stamp import package_structure_violations
    check("gate 0 passes on the rewritten pages", package_structure_violations(a) == [] and package_structure_violations(b) == [])
else:
    print("skip rewrite tests: fixture final missing", FINAL)

# --- share stacks drop their total labels (owner ruling 2026-09-16) -------------
_ps = plan_from_series(rows_d, [2023, 2024, 2025], True, share_stack=True)
check("share_stack: the plan drops the totals and says so", _ps["drop_totals"] is True and any("total labels off" in n for n in _ps["notes"]), _ps["notes"])
check("a plain stack keeps its totals", plan_from_series(rows_d, [2023, 2024, 2025], True)["drop_totals"] is False)
if FINAL.exists():
    _g = REPO / "build/standalone/germany-supplies-de-of-the-pool/germany-supplies-de-of-the-pool.final.pptx"
    if _g.exists():
        _rows_g = {"Germany": [2.1, 1.9, 1.9], "Spain": [0.9, 0.8, 0.8], "Czechia": [0.8, 0.7, 0.7], "Slovakia": [0.6, 0.5, 0.5], "France": [0.5, 0.5, 0.5]}
        _gp = tmp / "g_share.pptx"; shutil.copy(_g, _gp)
        _lines = apply_to_file(_gp, plan_from_series(_rows_g, [2023, 2024, 2025], True, share_stack=True))
        _texts = texts_of(Presentation(str(_gp)).slides[0])
        check("share_stack on a built stack: the three total labels (4.9, 4.4, 4.4) are removed, the segment labels stay",
              any("3 total label(s) removed" in x for x in _lines) and "4.9" not in _texts and not any(t.startswith("4.4") for t in _texts) and any(t.startswith("2.1") for t in _texts), (_lines, _texts))

# --- page_intent wiring --------------------------------------------------------
tmp2 = Path(tempfile.mkdtemp())
intent = {"page": "t", "conclusion": "Capacity reaches {v}", "argument_shape": "trend",
          "scope": "test perimeter", "headers": {"chart": "Capacity by year", "rail": "Notes"},
          "sources": {"s": {"label": "Src", "url": "https://x.example/a"}},
          "units": [{"id": "sr", "kind": "series", "words": "w", "unit": "GWh", "columns": [2023, 2024, 2025],
                     "rows": {"Base": [3, 2, 1], "Range": [1, 1, 1]}, "parts_of_one_total": True, "source": "s"},
                    {"id": "n", "kind": "number", "head": None, "words": None, "numbers": {"v": {"value": 1, "unit": "count", "words": "w"}}, "source": "s"},
                    {"id": "e1", "kind": "text", "head": "First", "words": ["One fragment."], "source": "s"}]}
r = generate(intent, tmp2 / "a")
spec = yaml.safe_load((tmp2 / "a" / "spec.yaml").read_text())
cl = spec.get("chart_labels") or {}
check("spec carries the chart label plan with the defaults decided", cl.get("decimals") == 0 and cl.get("percentages") is False and cl.get("series_names") is True, cl)
check("the return states each decision", any(x.startswith("chart labels: decimals 0") and "percentages off" in x for x in r["supplied"]), [x for x in r["supplied"] if x.startswith("chart labels")])
i2 = dict(intent); i2["units"] = [dict(intent["units"][0], rows={"Base": [3, 2, 1], "Range": [0, 1, 1]}, order="as_given", series_names="legend")] + intent["units"][1:]
r2 = generate(i2, tmp2 / "b")
check("series_names: legend silences the empty-first-column warning", not any(x.startswith("series label(s)") for x in r2["supplied"])
      and (yaml.safe_load((tmp2 / "b" / "spec.yaml").read_text())["chart_labels"]["series_names"] == "legend"), r2["supplied"])
i3 = dict(intent); i3["units"] = [dict(intent["units"][0], decimals=3)] + intent["units"][1:]
try:
    generate(i3, tmp2 / "c"); check("decimals 3 refused at load", False)
except IntentError as exc:
    check("decimals 3 refused at load with the accepted values", "decimals must be auto, 0 or 1" in str(exc), str(exc)[:200])

# ---- the labels are static text; relabel reads the chart (owner order 2026-10-06) ----
from engine.chart_labels import chart_values, labels_by_column, relabel_from_chart
from pptx import Presentation as _P82
_F82 = REPO / "build/standalone/battery-electric-cars-take-bev-2029-10/battery-electric-cars-take-bev-2029-10.final.pptx"
if _F82.exists():
    _sl82 = _P82(str(_F82)).slides[0]
    _vals82 = chart_values(_sl82)
    check("the chart's own cached values are readable, one list per series",
          len(_vals82) == 4 and len(_vals82[0]) == 10 and all(isinstance(v, float) for v in _vals82[0]))
    _cols82 = [str(x) for x in range(2020, 2030)]
    _by82 = labels_by_column(_sl82, _cols82)
    check("every column's value labels are found and ordered bottom-up",
          len(_by82) == 10 and all(len(v) >= 4 for v in _by82.values())
          and all(_by82[c][0][0] >= _by82[c][-1][0] for c in _by82))
    import yaml as _y82
    _u82 = next(u for u in (_y82.safe_load((_F82.parent / "page_intent.yaml").read_text(encoding="utf-8")) or {})["units"]
                if u.get("kind") == "series")
    _old82 = [(k, [float(x) for x in v]) for k, v in _u82["rows"].items()]
    _ch82, _pr82 = relabel_from_chart(_sl82, _cols82, _old82, decimals=0, percentages=False)
    check("a page whose labels already match its data is left alone", _pr82 == [] and _ch82 == [])
    _pr83 = relabel_from_chart(_P82(str(_F82)).slides[0], ["nope", "also nope"], _old82, decimals=0)[1]
    check("labels that cannot be matched to columns are reported, and nothing is written", bool(_pr83))

    # think-cell writes the series back in its own order when it recalculates
    # (measured 2026-10-06: a four-series stack came back reversed), so the
    # series are matched by their values and never by the part's order
    from engine.chart_labels import match_series
    _rev82 = list(reversed(_vals82))
    _map82, _p82 = match_series(_old82, _rev82)
    check("a reversed chart part is matched back to the page's own rows by value",
          not _p82 and [_map82[i] for i in range(len(_old82))] == list(range(len(_old82) - 1, -1, -1)), (_map82, _p82))
    _same = [("a", [1.0, 1.0]), ("b", [1.0, 1.0])]
    check("two series a page cannot tell apart refuse the page rather than guess",
          bool(match_series(_same, [[1.0, 1.0], [1.0, 1.0]])[1]))
    _edited = [list(v) for v in _vals82]
    _edited[0][0] = _edited[0][0] + 0.5
    _me, _pe = match_series(_old82, _edited)
    check("one edited cell still matches its own series", not _pe and _me[0] == 0, (_me, _pe))

    # a label that carries ANOTHER segment's old value means the labels are no
    # longer in stack order: the page is refused, never half written
    _sl84 = _P82(str(_F82)).slides[0]
    _sw82 = labels_by_column(_sl84, _cols82)[_cols82[0]]
    _t0, _t1 = _sw82[0][2].text_frame, _sw82[1][2].text_frame
    _t0.paragraphs[0].runs[0].text, _t1.paragraphs[0].runs[0].text = _t1.paragraphs[0].runs[0].text, _t0.paragraphs[0].runs[0].text
    _pr85 = relabel_from_chart(_sl84, _cols82, _old82, decimals=0, percentages=False)[1]
    check("two labels swapped inside a column refuse the whole page", bool(_pr85) and "stack order" in _pr85[0], _pr85)

# ---- the chart header's own descenders are not the chart's ink (owner order
# 2026-10-06: the warning fired on every build of three pages whose header
# second line ends in a bracket) ----
from engine.chart_labels import chart_frame as _cf86, ink_run_bottom_in_png, ink_top_in_png
_F86 = REPO / "build/standalone/battery_wp_p6_storage-6"
if (_F86 / "battery_wp_p6_storage-6.png").exists():
    _sl86 = _P82(str(_F86 / "battery_wp_p6_storage-6.final.pptx")).slides[0]
    _h86 = next(s for s in _sl86.shapes if s.name == "slot_left_header")
    _fr86 = _cf86(_sl86)
    _hb86 = _h86.top + _h86.height
    _px86 = 6858000 // 900
    _end86, _still86 = ink_run_bottom_in_png(str(_F86 / "battery_wp_p6_storage-6.png"),
                                             (_h86.left, _h86.left + _h86.width, _h86.top, _hb86),
                                             cap_emu=2 * 14 * 12700)
    check("the header's own ink is walked out: it reaches below the box and then stops",
          not _still86 and 0 < _end86 - _hb86 < 2 * 14 * 12700, (_end86 - _hb86, _still86))
    _old86 = ink_top_in_png(str(_F86 / "battery_wp_p6_storage-6.png"), _fr86.left, _fr86.left + _fr86.width,
                            _hb86 + _px86, _fr86.top + _fr86.height)
    _new86 = ink_top_in_png(str(_F86 / "battery_wp_p6_storage-6.png"), _fr86.left, _fr86.left + _fr86.width,
                            _end86 + _px86, _fr86.top + _fr86.height)
    check("measured from the end of that run the chart is clear, measured from the box edge it was not",
          _old86 <= _hb86 + 2 * _px86 and _new86 > _hb86 + 2 * _px86, (_old86, _new86, _hb86))

# ---- the column pitch warning (owner order 2026-10-07) ----
from engine.chart_labels import column_pitch, column_pitch_note
import yaml as _y87          # the fixture above binds yaml only when its page exists
_WARN_IN = float(((_y87.safe_load((REPO / "brand/dwdg/mapping.yaml").read_text(encoding="utf-8")) or {})
                  .get("chart_rules") or {}).get("column_pitch_warn_in", 0))
check("the pitch threshold is DECLARED in the mapping, not written into the code", _WARN_IN == 0.6, _WARN_IN)
_P87 = REPO / "build/pp_io"
if (_P87 / "r85_c10.final.pptx").exists() and (_P87 / "r83_slide4.pptx").exists():
    _narrow = _P82(str(_P87 / "r85_c10.final.pptx")).slides[0]
    _wide = _P82(str(_P87 / "r83_slide4.pptx")).slides[0]
    _c10 = list(range(2020, 2030))
    _c6 = [2025, 2026, 2027, 2028, 2029, 2030]
    check("a ten-column stack is under the pitch and is warned about",
          (column_pitch_note(_narrow, _c10, _WARN_IN) or "").startswith("WARNING column pitch"),
          column_pitch(_narrow, _c10))
    check("the six-column page that draws its labels in place is NOT warned about",
          column_pitch_note(_wide, _c6, _WARN_IN) is None, column_pitch(_wide, _c6))
    check("the pitch is measured, not guessed: the narrow page's columns are the narrower pair",
          column_pitch(_narrow, _c10) < column_pitch(_wide, _c6))

print("selftest_chart_labels: %s" % ("PASS" if not fails else "FAIL (%d)" % len(fails)))
sys.exit(1 if fails else 0)
