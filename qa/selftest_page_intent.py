#!/usr/bin/env python3
"""page_intent generator + marker placement selftest (owner rulings 2026-09-10)."""
import sys, tempfile
from pathlib import Path
import yaml
REPO = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(REPO))
from engine.page_intent import FORMAT_SUMMARY, IntentError, generate as _generate_real, layout_capability, supported_layouts


def generate(intent, out_dir, **kw):
    """test intents carry a scope unless the test is about its absence (scope is
    required since 2026-09-14; the fixtures predate that). Everything else is
    passed through, so a fixture can use any argument generate takes."""
    if isinstance(intent, dict) and "scope" not in intent and not any(u.get("kind") == "cover" for u in intent.get("units", []) if isinstance(u, dict)):
        intent = dict(intent, scope="test perimeter: the fixture's own scope")
    return _generate_real(intent, out_dir, **kw)
from engine.resolve import defer_digit_adjacent_markers


def _bad_series(intent, value):
    """True when a series name is refused (owner order 2026-09-22)."""
    try:
        load_intent(dict(intent, series=value))
        return False
    except IntentError as exc:
        return "series must be the set's name" in str(exc)
fails = []
def check(name, ok, detail=""):
    print("%s %s%s" % ("ok  " if ok else "MISS", name, (" - " + str(detail)[:200]) if (detail and not ok) else ""))
    if not ok: fails.append(name)
m = yaml.safe_load((REPO / "brand/dwdg/mapping.yaml").read_text(encoding="utf-8"))
cap = layout_capability(m)
check("22 layouts classified (pages 19 to 21 added by the owner on 2026-09-15, page 22 on 2026-09-17)", len(cap) == 22, len(cap))
check("twelve layouts supported by the generator (cover_title added 2026-09-14; table_block deck path only; the three 2026-09-15 chart pages wired the same evening; chart_over_cards 2026-09-17)",
      sorted(supported_layouts(m)) == ["chart_over_cards", "chart_with_table", "column_simple_with_insights", "combo_column_line_with_insights", "cover_title", "data_table",
                                       "headed_columns", "main_with_sidebar", "profile_row_stack", "single_text_block", "stacked_column_with_insights",
                                       "waterfall_with_insights"], supported_layouts(m))
check("the three new chart layouts carry their shapes: waterfall bridge, combination trend, chart_with_table trend and contrast",
      m["layouts"]["waterfall_with_insights"]["shapes"] == ["bridge"] and m["layouts"]["combo_column_line_with_insights"]["shapes"] == ["trend"]
      and m["layouts"]["chart_with_table"]["shapes"] == ["trend", "contrast"])
check("chart_full stays retired", cap["chart_full"]["missing"] == ["retired"])
tmp = Path(tempfile.mkdtemp())
base = {"page": "t", "conclusion": "Three suppliers took three routes", "argument_shape": "parallel",
        "sources": {"s": {"label": "Src", "url": "https://x.example/a"}},
        "units": [{"id": "a", "kind": "text", "head": "A", "words": ["one short bullet.", "another one."], "source": "s"},
                  {"id": "b", "kind": "text", "head": "B", "words": "one sentence.", "source": "s"},
                  {"id": "c", "kind": "text", "head": "C", "words": ["x.", "y.", "z."], "source": "s"}]}
r = generate(dict(base), tmp / "p1")
spec = yaml.safe_load((tmp / "p1" / "spec.yaml").read_text())
check("parallel with 3 headed units -> headed_columns", r["layout"] == "headed_columns", r["layout"])
check("bullet list -> one body block per bullet", len(spec["slots"]["col1_body"]) == 2 and len(spec["slots"]["col3_body"]) == 3)
check("layout_reason names the candidates and the passed-over ones", "candidate" in r["layout_reason"] and "main_with_sidebar" in r["layout_reason"])
side = dict(base); side["units"] = base["units"] + [{"id": "d", "kind": "text", "words": ["a headless bullet."], "source": "s"}]
r2 = generate(side, tmp / "p2")
check("a headless text unit moves the choice to main_with_sidebar", r2["layout"] == "main_with_sidebar", r2["layout"])
# single_text_block (owner order 2026-09-17): the conclusion is the statement and
# EXACTLY ONE text unit is the body line under it - zero is refused (units is a
# required non-empty list, so "the conclusion alone" was an unreachable layout)
one = {"page": "t", "conclusion": "One statement", "argument_shape": "single_message_with_evidence", "units": [
    {"id": "n", "kind": "number", "head": None, "words": None, "numbers": {"v": {"value": 1, "unit": "count", "words": "w"}}, "source": "s"}],
    "sources": {"s": {"label": "Src"}}}
try:
    generate(one, tmp / "p3_none"); check("no text unit refused on single_text_block", False)
except IntentError as exc:
    check("no text unit refused on single_text_block", "exactly ONE text unit" in str(exc), str(exc)[:120])
one_txt = dict(one); one_txt["units"] = one["units"] + [{"id": "body", "kind": "text", "words": ["The body line."], "source": "s"}]
r3 = generate(one_txt, tmp / "p3")
check("conclusion plus one text unit -> single_text_block", r3["layout"] == "single_text_block", r3["layout"])
_s3 = yaml.safe_load((tmp / "p3" / "spec.yaml").read_text())
check("single_text_block: the statement carries the conclusion then the text unit, the title slot keeps the section label",
      [b.get("text") for b in _s3["slots"]["statement"]] == ["One statement", None, "The body line."]
      and isinstance(_s3["slots"]["title"], str), _s3["slots"]["statement"])
two_txt = dict(one); two_txt["units"] = one["units"] + [
    {"id": "b1", "kind": "text", "words": ["One."], "source": "s"}, {"id": "b2", "kind": "text", "words": ["Two."], "source": "s"}]
try:
    generate(two_txt, tmp / "p3_two"); check("two text units refused on single_text_block", False)
except IntentError as exc:
    check("two text units refused on single_text_block", "2 text unit(s)" in str(exc), str(exc)[:120])
# 2026-09-16: the width model holds 44 characters per 3.10 in column line at 11pt (14.2 per inch), so six
# 120-character words (18 lines) fit the body area; twelve (36 lines) do not
big = dict(base); big["units"] = [dict(u, words=["x" * 120] * 12) for u in base["units"]]
try:
    generate(big, tmp / "p4"); check("overlong bullets refused before build", False)
except IntentError as exc:
    check("overlong bullets refused before build naming the slot and its overflow at 11pt", "does not fit even at 11pt" in str(exc)
          and "needs" in str(exc) and "line(s) at 11pt, the body area holds" in str(exc))
def show(runs):
    return "".join(("[%s]" % r["text"]) if r.get("superscript") else r["text"] for r in defer_digit_adjacent_markers(runs))
S = {"superscript": True, "text": "1"}
check("marker skips stopwords and lands on the next content word (2026-09-07 rule)",
      show([{"text": "peaks run "}, {"text": "4"}, dict(S), {"text": " to 20 times higher."}]) == "peaks run 4 to 20 times[1] higher.")
check("marker stays adjacent when the number closes the sentence (qa decides)",
      show([{"text": "arrive at "}, {"text": "2"}, dict(S), {"text": ". Next."}]) == "arrive at 2[1]. Next.")
bad_label = dict(base); bad_label["sources"] = {"s": {"label": "DWDG Robots and Batteries study, 2026, section 3.1"}}
try:
    generate(bad_label, tmp / "p5"); check("source label over three words refused", False)
except IntentError as exc:
    check("source label over three words refused with a short-form example", "THREE" in str(exc) and "DWDG study 2026" in str(exc))
bad_share = dict(one); bad_share["units"] = [dict(one["units"][0], numbers={"v": {"value": 50, "unit": "share", "words": "w"}})]
try:
    generate(bad_share, tmp / "p6"); check("share above 1 refused", False)
except IntentError as exc:
    check("share above 1 refused with the fraction definition", "between 0 and 1" in str(exc) and "0.5" in str(exc))
import json as _json
check("ppttc cells carry only the spec's keys (no invented numberformat)",
      "numberformat" not in _json.dumps(yaml.safe_load((tmp / "p1" / "spec.yaml").read_text())))
check("unit-bearing value keeps its marker", show([{"text": "from "}, {"text": "7.17 Mt"}, dict(S), {"text": " to more"}]) == "from 7.17 Mt[1] to more")
mdoc = yaml.safe_load((REPO / 'brand/dwdg/mapping.yaml').read_text())
# table unit -> data_table as a native table (owner ruling 2026-09-11); table_block is not a standalone candidate
tbl = {"page": "t", "conclusion": "Three routes compared on three criteria", "argument_shape": "matrix",
       "sources": {"s": {"label": "Src"}},
       "units": [{"id": "m", "kind": "table", "words": "Routes", "row_labels": ["Scope", "Approach", "Trade-off"],
                  "col_labels": ["Build", "Partner", "Supply"],
                  "cells": [[["Every layer", "Hardware and software"], "b", "c"], ["d", "e", ""], ["g", "h", "i"]], "source": "s",
                  "numbered": True, "highlight_col": {"col": 3, "label": "Focus"}, "shade_row": 3}]}
r5 = generate(tbl, tmp / "t1"); spec5 = yaml.safe_load((tmp / "t1" / "spec.yaml").read_text())
check("matrix + table unit -> data_table (native table)", r5["layout"] == "data_table", r5["layout"])
ct = spec5.get("content_table") or {}
check("spec carries the content table: labels, fragment cells, numbered, highlight, shade, claim",
      ct.get("col_labels") == ["Build", "Partner", "Supply"] and ct.get("row_labels") == ["Scope", "Approach", "Trade-off"]
      and ct["cells"][0][0] == ["Every layer", "Hardware and software"] and ct["cells"][1][2] == []
      and ct.get("numbered") is True and ct.get("highlight_col") == {"col": 3, "label": "Focus"} and ct.get("shade_row") == 3
      and ct.get("claim", "").startswith("c") and ct.get("row_header") == "" and not spec5.get("slots"), ct)
check("a sparse table page takes the default 14 with the thin-page hint", spec5.get("content_pt") == 14.0 and r5["content_size"] == "content size: 14pt"
      and any(x.startswith("page is thin") for x in r5["supplied"]), (r5.get("content_size"), [x for x in r5["supplied"] if "thin" in x]))
check("table_block is not a standalone candidate; data_table is", "table_block" not in supported_layouts(mdoc) and "data_table" in supported_layouts(mdoc))
stray = dict(tbl); stray["units"] = [tbl["units"][0], {"id": "r", "kind": "text", "words": "Read each column", "source": "s"}]
try:
    generate(stray, tmp / "t1c"); check("a text unit beside the table unit is refused (no rail on a native table)", False)
except IntentError as exc:
    check("a text unit beside the table unit is refused (no rail on a native table)", "table unit carries the page" in str(exc), str(exc)[:200])
bad = dict(tbl); bad["units"] = [dict(tbl["units"][0], highlight_col={"col": 5, "label": "x"}, shade_row=9, row_labels=["A", "A", "B"])]
try:
    generate(bad, tmp / "t1e"); check("highlight/shade out of range and repeated row labels refused", False)
except IntentError as exc:
    check("highlight/shade out of range and repeated row labels refused",
          "highlight_col.col 5" in str(exc) and "shade_row" in str(exc) and "repeat" in str(exc), str(exc)[:300])
par = dict(tbl, argument_shape="parallel")
check("parallel with a table unit may take data_table", generate(par, tmp / "t2")["layout"] == "data_table")
big = dict(tbl); big["units"] = [dict(tbl["units"][0], cells=[[["x" * 60] * 40, "b", "c"], ["d", "e", ""], ["g", "h", "i"]])]
try:
    generate(big, tmp / "t3"); check("oversized table refused", False)
except IntentError as exc:
    check("oversized table refused naming the row and column that set the height", "row 1 column 1" in str(exc) and "11pt" in str(exc), str(exc)[:200])
# the builder itself on the data_table template: cells written and read back, bottom edge on the region's
from pptx import Presentation as _P
from engine.build_table import build_content_table_on_slide, verify_cells_written
from qa.qa_brand import read_theme
_tpl = str(REPO / "brand/dwdg/layouts/data_table.pptx")
_scheme, _ = read_theme(_tpl)
_prs = _P(_tpl)
_pay = build_content_table_on_slide(_prs.slides[0], "slot_table_region", None, ct, 14, _scheme, align_left_to="slot_title")
_out = tmp / "native.pptx"; _prs.save(str(_out))
_back = {sh.name: sh for sh in _P(str(_out)).slides[0].shapes}
_t = _back["table_m"]
_A2 = "{http://schemas.openxmlformats.org/drawingml/2006/main}"
_hdr = _t.table.cell(0, 1)._tc.tcPr; _corner = _t.table.cell(0, 0)._tc.tcPr; _data = _t.table.cell(1, 1)._tc.tcPr
from engine.build_table import render_growth_allowance as _growth70


def _table_bottom_ok(shape):
    """The bottom edge lands at the body bottom MINUS the render allowance
    (owner order 2026-09-22): the body bottom is the footer rule minus the
    same 455011 as the gap under the title, and the allowance is what
    PowerPoint adds when it renders the rows."""
    n_rows = len(shape.table.rows)
    return shape.top + shape.height == 6453188 - 455011 - _growth70(n_rows)


check("native table follows the reference page: header fill tx2 (schemeClr), corner bg1, no borders anywhere, header centred, top 1436085, bottom at the body bottom minus the render allowance (2026-09-22)",
      _hdr.find(_A2 + "solidFill/" + _A2 + "schemeClr").get("val") == "tx2" and _corner.find(_A2 + "solidFill/" + _A2 + "schemeClr").get("val") == "bg1"
      and all(_tc.find(_A2 + side + "/" + _A2 + "noFill") is not None for _tc in (_hdr, _corner, _data) for side in ("lnL", "lnR", "lnT", "lnB"))
      and _t.table.cell(0, 1).text_frame.paragraphs[0].alignment == 2 and _hdr.get("anchor") == "ctr" and _data.get("anchor") == "t"
      and _t.top == 1436085 and _table_bottom_ok(_t))
check("native table: cells read back, left edge on the title, bottom edge clear of the body bottom, frame and tag present",
      not verify_cells_written(_out, {k: v for k, v in _pay.items() if k.startswith("table:")})
      and _t.left == _back["slot_title"].left and _table_bottom_ok(_t)
      and "table_m_highlight_frame" in _back and _back["table_m_highlight_label"].text_frame.text == "Focus"
      and "slot_table_region" not in _back and _t.table.cell(0, 1).text == "1. Build"
      and _t.table.cell(1, 1).text == "Every layer\nHardware and software", (_t.left, _t.top + _t.height))
# axis header (owner order 2026-09-15): dots | arrows | gradient above the table in place of the header row
_axb = dict(tbl); _axb["units"] = [dict(tbl["units"][0], highlight_col=None, axis="arrows", axis_labels=["1760 to 1850", "1900 to 1970", "1970 to 2000"])]
_axr = generate(_axb, tmp / "axis1"); _axs = yaml.safe_load((tmp / "axis1" / "spec.yaml").read_text())["content_table"]
check("spec carries the axis kind and the arrow labels; the return names the axis",
      _axs.get("axis") == "arrows" and _axs.get("axis_labels") == ["1760 to 1850", "1900 to 1970", "1970 to 2000"]
      and any("arrows axis in place of the header row" in x for x in _axr["supplied"]), _axr["supplied"])
_prs2 = _P(_tpl)
_pay2 = build_content_table_on_slide(_prs2.slides[0], "slot_table_region", None, _axs, 14, _scheme, align_left_to="slot_title")
_out2 = tmp / "axis.pptx"; _prs2.save(str(_out2))
_b2 = {sh.name: sh for sh in _P(str(_out2)).slides[0].shapes}; _t2 = _b2["table_m"]
check("axis: no header row (first cell is the first row label), table bottom still clear of the body bottom, axis names start at the table default top (title + 455011)",
      _t2.table.cell(0, 0).text == _axs["row_labels"][0] and _table_bottom_ok(_t2) and _b2["table_m_axis_name_1"].top == 1436085
      and _t2.top > 1436085, (_t2.table.cell(0, 0).text, _t2.top))
check("axis arrows: one name box, one arrow block per data column with its label, a line under the names, payload carries the texts",
      all("table_m_axis_arrow_%d" % i in _b2 and "table_m_axis_name_%d" % i in _b2 for i in (1, 2, 3)) and "table_m_axis_line" in _b2
      and _b2["table_m_axis_arrow_2"].text_frame.text == "1900 to 1970" and _pay2.get("table_m_axis_arrow_2") == "1900 to 1970"
      and _pay2.get("table_m_axis_name_1") == _b2["table_m_axis_name_1"].text_frame.text == "1. " + _axs["col_labels"][0],
      (sorted(k for k in _b2 if "axis" in k), _pay2.get("table_m_axis_name_1")))
check("axis arrows: the blocks sit under the line and above the table, each 97.6 percent of its column, centred",
      _b2["table_m_axis_arrow_1"].top > _b2["table_m_axis_line"].top and _b2["table_m_axis_arrow_1"].top + _b2["table_m_axis_arrow_1"].height < _t2.top
      and abs(_b2["table_m_axis_arrow_1"].width - int(_t2.table.columns[1].width * 0.976)) <= 2)
for _kind, _extra in (("dots", {}), ("gradient", {})):
    _axc = dict(tbl); _axc["units"] = [dict(tbl["units"][0], highlight_col=None, axis=_kind, **_extra)]
    _ct3 = yaml.safe_load((generate(_axc, tmp / ("axis_" + _kind))["spec"]).read_text())["content_table"]
    _prs3 = _P(_tpl); build_content_table_on_slide(_prs3.slides[0], "slot_table_region", None, _ct3, 14, _scheme, align_left_to="slot_title")
    _out3 = tmp / ("axis_%s.pptx" % _kind); _prs3.save(str(_out3)); _b3 = {sh.name: sh for sh in _P(str(_out3)).slides[0].shapes}
    if _kind == "dots":
        _dots = [_b3["table_m_axis_dot_%d" % i] for i in (1, 2, 3)]
        _cw = [c.width for c in _b3["table_m"].table.columns]
        _cols = [_b3["table_m"].left + sum(_cw[:i]) + _cw[i] // 2 for i in (1, 2, 3)]
        check("axis dots: a bar across the data columns and one dot centred on each column, all above the table",
              "table_m_axis_bar" in _b3 and all(abs(d.left + d.width // 2 - c) <= 2 for d, c in zip(_dots, _cols))
              and all(d.top + d.height < _b3["table_m"].top for d in _dots), [(d.left + d.width // 2, c) for d, c in zip(_dots, _cols)])
    else:
        _w = _b3["table_m_axis_wedge"]
        _x = __import__("lxml.etree", fromlist=["x"]).tostring(_w._element).decode()
        check("axis gradient: one wedge across the data columns, rotated 180, gradient of theme colours (bg2, bg2 at 75 percent, accent1) as read off reference page 13",
              _w.rotation == 180 and _w.left == _b3["table_m"].left + _b3["table_m"].table.columns[0].width and 'schemeClr val="accent1"' in _x and 'lumMod val="75000"' in _x and "gradFill" in _x)
    from engine.verify_stamp import package_structure_violations as _psv3
    check("axis %s: gate 0 on the built file" % _kind, _psv3(_out3) == [])
_bad_ax = dict(tbl); _bad_ax["units"] = [dict(tbl["units"][0], axis="dots")]  # highlight_col still set on the fixture
try:
    generate(_bad_ax, tmp / "axis_bad"); check("axis with highlight_col refused", False)
except IntentError as exc:
    check("axis with highlight_col refused; arrows without axis_labels refused", "axis and highlight_col exclude each other" in str(exc))
_bad_ax2 = dict(tbl); _bad_ax2["units"] = [dict(tbl["units"][0], highlight_col=None, axis="arrows")]
try:
    generate(_bad_ax2, tmp / "axis_bad2"); check("arrows without axis_labels refused", False)
except IntentError as exc:
    check("arrows without axis_labels refused", "needs axis_labels" in str(exc))
# cross-column spans and the aside card (owner order 2026-09-15, reference pages 13 and 47)
_sp = dict(tbl); _sp["units"] = [dict(tbl["units"][0], highlight_col=None, axis="gradient",
                                     spans=[{"label": "Humanoids", "from": 1, "to": 2, "after": 1}, {"label": "AMR", "from": 3, "to": 3}])]
_rsp = generate(_sp, tmp / "spans"); _csp = yaml.safe_load((tmp / "spans" / "spec.yaml").read_text())["content_table"]
check("spec carries the spans (label, from, to, after) and the return counts them",
      _csp.get("spans") == [{"label": "Humanoids", "from": 1, "to": 2, "after": 1}, {"label": "AMR", "from": 3, "to": 3}]
      and any("2 cross-column span bar(s)" in x for x in _rsp["supplied"]), _rsp["supplied"])
_prs4 = _P(_tpl); _pay4 = build_content_table_on_slide(_prs4.slides[0], "slot_table_region", None, _csp, 14, _scheme, align_left_to="slot_title")
_out4 = tmp / "spans.pptx"; _prs4.save(str(_out4)); _b4 = {sh.name: sh for sh in _P(str(_out4)).slides[0].shapes}; _t4 = _b4["table_m"]
_cw4 = [c.width for c in _t4.table.columns]
check("spans: one grid row per span, in order: data row 1, Humanoids, data rows 2 and 3, AMR; span rows have no label",
      len(_t4.table.rows) == 5 and [_t4.table.cell(r, 0).text for r in range(5)] == [_csp["row_labels"][0], "", _csp["row_labels"][1], _csp["row_labels"][2], ""],
      [_t4.table.cell(r, 0).text for r in range(len(_t4.table.rows))])
_s1, _s2 = _b4["table_m_span_1"], _b4["table_m_span_2"]
_rt = [_t4.top + sum(r.height for r in list(_t4.table.rows)[:i]) for i in range(len(_t4.table.rows))]
check("spans: the bar runs from the left edge of column from to the right edge of column to, centred in its row, dashed emphasis outline, translucent fill, label text",
      _s1.left == _t4.left + _cw4[0] and _s1.left + _s1.width == _t4.left + sum(_cw4[:3]) and _s2.left == _t4.left + sum(_cw4[:3]) and _s2.left + _s2.width == _t4.left + sum(_cw4)
      and _rt[1] <= _s1.top and _s1.top + _s1.height <= _rt[2] and _s1.text_frame.text == "Humanoids"
      and 'alpha val="23137"' in __import__("lxml.etree", fromlist=["x"]).tostring(_s1._element).decode() and 'prstDash val="dash"' in __import__("lxml.etree", fromlist=["x"]).tostring(_s1._element).decode()
      and _pay4.get("table_m_span_1") == "Humanoids", (_s1.left, _s1.width, _t4.left, _cw4))
for _bad in ({"spans": [{"label": "x", "from": 2, "to": 1}]}, {"spans": [{"label": "x", "from": 1, "to": 9}]}):
    _bs = dict(tbl); _bs["units"] = [dict(tbl["units"][0], **_bad)]
    try:
        generate(_bs, tmp / "spans_bad"); check("span %r refused" % (_bad,), False)
    except IntentError as exc:
        check("span out of range or reversed refused: %s" % _bad["spans"][0], "must be data columns within 1 to" in str(exc))
_as = dict(tbl); _as["units"] = [dict(tbl["units"][0], highlight_col=None, axis="dots"),
                                 {"id": "cmt", "kind": "text", "head": "This time may differ", "aside": "right", "form": "bullets",
                                  "words": ["Robots may fill labor gaps", "Ratios of carers to elderly need more staff"], "source": "s"}]
_ras = generate(_as, tmp / "aside"); _sas = yaml.safe_load((tmp / "aside" / "spec.yaml").read_text()); _cas = _sas["content_table"]
check("aside: the text unit becomes content_table.aside (head, bullet items, form) and the layout reason names the card",
      _cas.get("aside", {}).get("head") == "This time may differ" and _cas["aside"]["items"] == ["Robots may fill labor gaps", "Ratios of carers to elderly need more staff"]
      and _cas["aside"]["form"] == "bullets" and "aside card" in _ras["layout_reason"], (_cas.get("aside"), _ras["layout_reason"]))
_prs5 = _P(_tpl); _pay5 = build_content_table_on_slide(_prs5.slides[0], "slot_table_region", None, _cas, int(_sas.get("content_pt") or 12), _scheme, align_left_to="slot_title")
_out5 = tmp / "aside.pptx"; _prs5.save(str(_out5)); _b5 = {sh.name: sh for sh in _P(str(_out5)).slides[0].shapes}; _t5 = _b5["table_m"]
_card = _b5["table_m_aside_card"]; _cx = __import__("lxml.etree", fromlist=["x"]).tostring(_card._element).decode()
check("aside: the table gives up the card width plus the gutter; the card runs to the BODY BOTTOM while the table stops a render allowance short of it (2026-09-22), with the reference shadow",
      _t5.left + _t5.width == _card.left - 496620 and _card.width == 1850554 and _card.left + _card.width == 11640312
      and _card.top == 1436085 and _card.top + _card.height == 6453188 - 455011 and _table_bottom_ok(_t5)
      and 'outerShdw blurRad="50800" dist="59227" dir="5400000"' in _cx and 'alpha val="43137"' in _cx, (_t5.left + _t5.width, _card.left, _card.top, _card.height))
check("aside: head bold in the emphasis colour, body bullets in the payload",
      _b5["table_m_aside_head"].text_frame.text == "This time may differ" and _b5["table_m_aside_head"].text_frame.paragraphs[0].runs[0].font.bold
      and _pay5.get("table_m_aside_body") == "Robots may fill labor gaps\nRatios of carers to elderly need more staff"
      and 'buChar' in __import__("lxml.etree", fromlist=["x"]).tostring(_b5["table_m_aside_body"]._element).decode(), _pay5.get("table_m_aside_body"))
_two = dict(_as); _two["units"] = _as["units"] + [dict(_as["units"][1], id="cmt2")]
try:
    generate(_two, tmp / "aside_two"); check("two asides refused", False)
except IntentError as exc:
    check("two asides refused", "one aside per page" in str(exc))
_noy = dict(base); _noy["units"] = base["units"] + [{"id": "cmt", "kind": "text", "head": "H", "aside": "right", "words": ["x"], "source": "s"}]
try:
    generate(_noy, tmp / "aside_notable"); check("aside without a table refused", False)
except IntentError as exc:
    check("aside without a table refused", "aside goes with a table unit" in str(exc))
from engine.verify_stamp import package_structure_violations as _psv5
check("spans and aside: gate 0 on the built files", _psv5(_out4) == [] and _psv5(_out5) == [])
# forecast columns (owner order 2026-09-16): forecast_from on a series unit
_fcst = {"page": "fc", "conclusion": "Electric cars take a third", "argument_shape": "trend", "scope": "test perimeter",
         "headers": {"chart": "Registrations by powertrain", "rail": "Notes"}, "sources": {"s": {"label": "Src", "kind": "document"}},
         "units": [{"id": "mix", "kind": "series", "words": "w", "unit": "share", "columns": [2024, 2025, 2026, 2027], "source": "s",
                    "rows": {"Electric": [0.2, 0.3, 0.4, 0.5], "Other": [0.8, 0.7, 0.6, 0.5]}, "parts_of_one_total": True, "forecast_from": 2026, "order": "as_given"},
                   {"id": "e1", "kind": "text", "head": "First", "words": ["One fragment."], "source": "s"}]}
_rf = generate(_fcst, tmp / "fcst"); _sf = yaml.safe_load((tmp / "fcst" / "spec.yaml").read_text())
check("forecast_from travels in the chart slot and the unit line says forecast from 2026; the return states the treatment",
      _sf["slots"]["chart"].get("forecast_from") == "2026" and _sf["slots"]["left_header"][1]["text"] == "% (forecast from 2026)"
      and any(x.startswith("forecast columns from 2026") for x in _rf["supplied"]), (_sf["slots"]["chart"], _sf["slots"]["left_header"]))
for _bad, _why in ((2030, "is not one of its columns"), (2024, "names the first column")):
    _f2 = dict(_fcst); _f2["units"] = [dict(_fcst["units"][0], forecast_from=_bad)] + _fcst["units"][1:]
    try:
        generate(_f2, tmp / "fcst_bad"); check("forecast_from refused: %s" % _why, False)
    except IntentError as exc:
        check("forecast_from refused: %s" % _why, _why in str(exc))
from engine.render import render_page as _rp2
from engine.build_page import load_registry as _lr2
from schemas.models import PageSpec as _PS2, BrandPack as _BP2
_reg = _lr2(str(Path(_rf["claims_dir"])))
_bp2 = _BP2(**yaml.safe_load((REPO / "brand/dwdg/mapping.yaml").read_text(encoding="utf-8")))
_render = _rp2(_PS2(**_sf), _bp2.layouts[_rf["layout"]], _reg.claims)
check("renderer: the forecast job names the chart, the categories as strings and the start column",
      _render.slots.get("chart_forecast") == [{"tc_name": "chart_main", "categories": ["2024", "2025", "2026", "2027"], "from": "2026"}], _render.slots.get("chart_forecast"))
_gp = REPO / "build/standalone/germany-supplies-de-of-the-pool/germany-supplies-de-of-the-pool.final.pptx"
if _gp.exists():
    import shutil as _sh3
    from engine.chart_colors import point_tints, tint_points
    from engine.chart_labels import recolour_labels_in_columns, tagged_text_shapes as _tts2, _text as _tx2
    _gc = tmp / "fcst_tint.pptx"; _sh3.copy(_gp, _gc); _pg = _P(str(_gc))
    _chs = [sh for sh in _pg.slides[0].shapes if getattr(sh, "has_chart", False) and sh.has_chart]
    _done = tint_points(_chs[0].chart, ["2023", "2024", "2025"], "2024")
    _n = recolour_labels_in_columns(_pg.slides[0], ["2023", "2024", "2025"], "2024")
    _pg.save(str(_gc)); _pg2 = _P(str(_gc)); _ch2 = [sh for sh in _pg2.slides[0].shapes if getattr(sh, "has_chart", False) and sh.has_chart][0]
    _tints = point_tints(_ch2.chart)
    check("tint_points: every series' points 2024 and 2025 carry the series role at lumMod 40000 / lumOff 60000 and read back",
          len(_done) == 10 and len(_tints) == 10 and all(v[1] == "40000" and v[2] == "60000" for v in _tints.values()) and all(k[1] in (1, 2) for k in _tints), (len(_done), _tints))
    _A3 = "{http://schemas.openxmlformats.org/drawingml/2006/main}"
    _recol = [sh for sh in _tts2(_pg2.slides[0]) if _tx2(sh).strip()[:1].isdigit() and sh.left + sh.width // 2 > 4000000]
    check("recolour_labels_in_columns: the value labels of the forecast columns carry the text colour (tx1, python-pptx's TEXT_1), the first column keeps its colour",
          _n >= 10 and all(__import__("lxml.etree", fromlist=["x"]).tostring(sh._element).decode().count('schemeClr val="tx1"') >= 1 for sh in _recol), (_n, len(_recol)))
    from engine.verify_stamp import package_structure_violations as _psv6
    check("forecast: gate 0 on the tinted file", _psv6(_gc) == [])
# master pages 19-21 wired (owner order 2026-09-15): waterfall unit + bridge, line_rows + combination, series + table -> chart_with_table
_wf = {"page": "wf", "conclusion": "Capacity reaches {c}", "argument_shape": "bridge", "scope": "test perimeter",
       "headers": {"chart": "Capacity bridge", "rail": "Steps"}, "sources": {"s": {"label": "Src", "kind": "document"}},
       "units": [{"id": "b", "kind": "waterfall", "words": "Capacity bridge", "unit": "GWh", "source": "s",
                  "steps": [{"label": "2024", "value": 200}, {"label": "Built", "value": 150}, {"label": "Cut", "value": -50}, {"label": "2030", "value": "total"}]},
                 {"id": "n", "kind": "number", "head": None, "words": None, "numbers": {"c": {"value": 300, "unit": "count", "words": "w"}}, "source": "s"},
                 {"id": "e1", "kind": "text", "head": "First", "words": ["One fragment."], "source": "s"}]}
_rwf = generate(_wf, tmp / "wf"); _swf = yaml.safe_load((tmp / "wf" / "spec.yaml").read_text())
_cwf = [c for c in yaml.safe_load((Path(_rwf["claims_dir"]) / "page.yaml").read_text())["sections"][0]["claims"] if c["type"] == "series"][0]
check("waterfall unit -> waterfall_with_insights for the bridge shape; the claim carries the computed total 300 and the waterfall flag",
      _rwf["layout"] == "waterfall_with_insights" and _cwf["columns"] == ["2024", "Built", "Cut", "2030"] and list(_cwf["rows"].values())[0] == [200.0, 150.0, -50.0, 300.0]
      and _cwf.get("waterfall_total") is True and any("computed total (start 200 plus steps = 300)" in x for x in _rwf["supplied"]), (_rwf["layout"], _cwf))
check("waterfall: the chart header prints the caption and the unit name; the label plan says the labels are the chart's own",
      any(x.startswith("chart header: 'Capacity bridge'") for x in _rwf["supplied"]) and any("chart's own data labels" in x for x in _rwf["supplied"]))
from schemas.models import SeriesClaim as _SC2, ChartElement as _CE2
from engine.render import series_to_table as _s2t
_tbl = _s2t(_SC2(id="c1", type="series", text="t", unit="GWh", columns=["2024", "Built", "Cut", "2030"], rows={"Capacity": [200, 150, -50, 300]}, series_kind="comparison", waterfall_total=True, tier="P1", source="s", perimeter="test"),
            _CE2(tc_name="chart_main", chart_type="waterfall"))
check("renderer: the waterfall table is one row with an empty series name, signed steps as numbers, the end column the e cell",
      len(_tbl) == 2 and _tbl[1] == [{"string": ""}, {"number": 200}, {"number": 150}, {"number": -50}, {"string": "e"}], _tbl)
_wf2 = dict(_wf); _wf2["units"] = [dict(_wf["units"][0], steps=[{"label": "a", "value": 10}, {"label": "b", "value": 5}, {"label": "c", "value": 20}])] + _wf["units"][1:]
_r2 = generate(_wf2, tmp / "wf2")
check("waterfall: an end column that differs from start plus steps is kept and the difference is stated",
      any("differs from start plus steps 15 by 5 (kept as written)" in x for x in _r2["supplied"]), [x for x in _r2["supplied"] if x.startswith("waterfall")])
for _bad, _why in (({"steps": [{"label": "a", "value": 1}, {"label": "b", "value": 2}]}, "at least three"),
                   ({"steps": [{"label": "a", "value": 1}, {"label": "b", "value": "total"}, {"label": "c", "value": 3}]}, "only the last step may be the computed total")):
    _w3 = dict(_wf); _w3["units"] = [dict(_wf["units"][0], **_bad)] + _wf["units"][1:]
    try:
        generate(_w3, tmp / "wf3"); check("waterfall refused: %s" % _why, False)
    except IntentError as exc:
        check("waterfall refused: %s" % _why, _why in str(exc))
_cb = {"page": "cb", "conclusion": "Additions peak", "argument_shape": "trend", "scope": "test perimeter",
       "headers": {"chart": "Additions and base", "rail": "Notes"}, "sources": {"s": {"label": "Src", "kind": "document"}},
       "units": [{"id": "sr", "kind": "series", "words": "w", "unit": "GWh", "columns": [2025, 2026, 2027], "source": "s",
                  "rows": {"Cumulative": [10, 25, 45], "Annual additions": [10, 15, 20]}, "line_rows": ["Cumulative"]},
                 {"id": "e1", "kind": "text", "head": "First", "words": ["One fragment."], "source": "s"}]}
_rcb = generate(_cb, tmp / "cb")
_ccb = [c for c in yaml.safe_load((Path(_rcb["claims_dir"]) / "page.yaml").read_text())["sections"][0]["claims"] if c["type"] == "series"][0]
check("line_rows -> combo_column_line_with_insights for trend, the stacked layout passed over; the line row is written last",
      _rcb["layout"] == "combo_column_line_with_insights" and "stacked_column_with_insights: stacked_column_with_insights draws columns only" in _rcb["layout_reason"]
      and list(_ccb["rows"]) == ["Annual additions", "Cumulative"], (_rcb["layout"], list(_ccb["rows"])))
check("combination: percentages off by default and the plan says the labels are the chart's own",
      yaml.safe_load((tmp / "cb" / "spec.yaml").read_text())["chart_labels"]["percentages"] is False and any("combination chart carries none" in x for x in _rcb["supplied"]))
for _bad, _why in (({"line_rows": ["Nope"]}, "which are not rows"), ({"line_rows": ["Cumulative", "Annual additions"]}, "every row is a line")):
    _c3 = dict(_cb); _c3["units"] = [dict(_cb["units"][0], **_bad)] + _cb["units"][1:]
    try:
        generate(_c3, tmp / "cb3"); check("line_rows refused: %s" % _why, False)
    except IntentError as exc:
        check("line_rows refused: %s" % _why, _why in str(exc))
_ct = {"page": "ct", "conclusion": "Demand grows", "argument_shape": "trend", "scope": "test perimeter",
       "headers": {"chart": "Demand by segment"}, "sources": {"s": {"label": "Src", "kind": "document"}},
       "units": [{"id": "sr", "kind": "series", "words": "w", "unit": "GWh", "columns": [2025, 2030], "source": "s",
                  "rows": {"Cars": [150, 400], "Storage": [40, 150]}, "parts_of_one_total": True},
                 {"id": "t", "kind": "table", "words": "Segments", "row_labels": ["Cars", "Storage"], "col_labels": ["Driver", "Chemistry"],
                  "cells": [["EV share", "LFP"], ["Tenders", "LFP"]], "source": "s"}]}
_rct = generate(_ct, tmp / "ct"); _sct = yaml.safe_load((tmp / "ct" / "spec.yaml").read_text())
check("series + table on a trend page -> chart_with_table; chart slot and content table both in the spec, no rail",
      _rct["layout"] == "chart_with_table" and "chart" in _sct["slots"] and _sct.get("content_table") and "insights" not in _sct["slots"], (_rct["layout"], sorted(_sct["slots"])))
_ct2 = dict(_ct); _ct2["units"] = _ct["units"] + [{"id": "e1", "kind": "text", "head": "H", "words": ["x."], "source": "s"}]
try:
    generate(_ct2, tmp / "ct2"); check("chart_with_table refuses a text unit (no rail)", False)
except IntentError as exc:
    check("chart_with_table refuses a text unit (no rail)", "has no rail" in str(exc))
# axis top rule (owner ruling 2026-09-15): with an axis the table never raises its top, the size drops; without one the top may rise first.
# The first cell carries five items (2026-10-06): with the data cells measured
# on the font instead of the mean character model the four-item version fits at
# 14pt, and the fixture stopped exercising the rule it is here for.
_wave = {"page": "w", "conclusion": "Waves destroy and create jobs", "argument_shape": "matrix", "scope": "test perimeter",
         "sources": {"s": {"label": "Src", "kind": "document"}},
         "units": [{"id": "waves", "kind": "table", "words": "Waves", "row_labels": ["Job displaced", "Job created", "New industries and ecosystem"],
                    "col_labels": ["Steam engine and industrialization", "Automobile and motorisation", "Computing and IT", "Autonomous robotics"],
                    "cells": [[["Hand-weavers", "Artisans", "Agricultural labor", "Hand-spinners in cottage workshops", "Rural piece-rate weaving households"], ["Coachmen", "Farriers", "Stable workers", "Carriage trades"], ["Typists", "Clerks", "Bookkeepers", "Routine admin roles"], ["Warehouse pickers", "Material handlers", "Basic inspection roles", "Simple assembly tasks"]],
                              [["Factory workers", "Miners", "Engineers", "Railway workers"], ["Assembly workers", "Mechanics", "Dealers", "Insurers"], ["Software engineers", "IT managers", "Analysts", "Web developers"], ["Robot technicians", "AI trainers", "Fleet managers", "Integration engineers"]],
                              [["Coal", "Steel", "Canals", "Rail and urban retail"], ["Oil", "Roads", "Motels", "Suburbs and real estate"], ["E-commerce", "Digital media", "Fintech", "SaaS, cloud and cybersecurity"], ["Physical AI platforms", "Robotics-as-a-Service", "Data labeling and robot training services", "Insurance, liability and safety"]]],
                    "source": "s"}]}
_wa = dict(_wave); _wa["units"] = [dict(_wave["units"][0], axis="arrows", axis_labels=["1760 to 1850", "1900 to 1970", "1970 to 2000", "2025 onward"])]
_ra = generate(_wa, tmp / "wave_axis"); _sa = yaml.safe_load((tmp / "wave_axis" / "spec.yaml").read_text())
_rn = generate(dict(_wave), tmp / "wave_plain"); _sn = yaml.safe_load((tmp / "wave_plain" / "spec.yaml").read_text())
check("axis table: the top never rises (no top_emu, no 'table top raised' note); the size drops below 14 instead",
      "top_emu" not in _sa["content_table"] and not any(x.startswith("table top raised") for x in _ra["supplied"]) and _sa.get("content_pt", 14) < 14,
      (_sa["content_table"].get("top_emu"), _sa.get("content_pt"), [x for x in _ra["supplied"] if x.startswith(("table top", "content size"))]))
check("the same table without an axis (a header row is lower than the axis block) stays at 14pt under the default top; the raise-first order for plain tables is checked on the dense fixture below",
      _sn.get("content_pt") == 14 and "top_emu" not in _sn["content_table"], (_sn.get("content_pt"), _sn["content_table"].get("top_emu")))
# series colors (owner ruling 2026-09-13): theme roles only, categories must exist, the chart slot carries them
ser = {"page": "s", "conclusion": "A ships more than B", "argument_shape": "contrast", "scope": "test scope", "sources": {"s": {"label": "Src"}},
       "units": [{"id": "sr", "kind": "series", "order": "as_given", "words": "Output by supplier", "unit": "Mt", "columns": ["A", "B"],
                  "rows": {"Output": [1.0, 2.0]}, "source": "s"},
                 {"id": "h", "kind": "text", "head": "A leads", "words": ["A leads B on output"], "reads": "sr"}]}
base_series = ser
col = dict(ser); col["units"] = [dict(ser["units"][0], colors={"A": "accent1"})] + ser["units"][1:]
rc = generate(col, tmp / "c1"); specc = yaml.safe_load((tmp / "c1" / "spec.yaml").read_text())
chart_slot = next(v for v in specc["slots"].values() if isinstance(v, dict) and "claim" in v)
check("series colors ride on the chart slot and are reported", chart_slot.get("colors") == {"A": "accent1"} and any("chart colours" in x for x in rc["supplied"]))
lst_c = dict(ser); lst_c["units"] = [dict(ser["units"][0], colors=["B", "A"])] + ser["units"][1:]
rlc = generate(lst_c, tmp / "c3"); specl = yaml.safe_load((tmp / "c3" / "spec.yaml").read_text())
_cs = next(v for v in specl["slots"].values() if isinstance(v, dict) and "claim" in v)["colors"]
check("colors as a list take the emphasis order: first tx2, then accent1", _cs == {"B": "tx2", "A": "accent1"} and "emphasis order" in " ".join(rlc["supplied"]))
badc = dict(ser); badc["units"] = [dict(ser["units"][0], colors={"Nowhere": "FF0000"})] + ser["units"][1:]
try:
    generate(badc, tmp / "c2"); check("unknown category and hex colour refused", False)
except IntentError as exc:
    check("unknown category and hex colour refused", "not one of its columns" in str(exc) and "only theme roles" in str(exc))
from engine.render import series_to_table
from schemas.models import SeriesClaim, ChartElement
_cl = SeriesClaim(id="c1", type="series", text="t", source="s", unit="Mt", columns=["A", "B"], rows={"r": [1.0, 2.0]}, tier="P1", perimeter="x", series_kind="comparison")
_el = ChartElement(kind="chart", tc_name="x", chart_type="column_simple")
_tbl = series_to_table(_cl, _el, fills={"B": "008F43"})
check("ppttc cell of the coloured category carries fill #RRGGBB, the other does not", _tbl[1][2].get("fill") == "#008F43" and "fill" not in _tbl[1][1])
from engine.render import render_page as _rp
from engine.build_page import load_registry as _lr
from schemas.models import PageSpec as _PS, BrandPack as _BP
_reg = _lr(str(tmp / "c1" / "claims"))
_spec = _PS.model_validate(specc)
_pack = _BP.model_validate(mdoc)
_rnd = _rp(_spec, _pack.layouts[_spec.layout], _reg.claims)
_cc = _rnd.slots.get("chart_colors") or []
check("render records the post-fill colour job with the built category order (order: as_given keeps A, B)", bool(_cc) and _cc[0]["categories"] == ["A", "B"] and _cc[0]["colors"] == {"A": "accent1"})
from engine.chart_colors import set_point_fill, point_fills
from lxml import etree as _et
_ser = _et.fromstring('<c:ser xmlns:c="http://schemas.openxmlformats.org/drawingml/2006/chart" xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main"><c:idx val="0"/><c:order val="0"/><c:spPr/><c:invertIfNegative val="0"/><c:cat/><c:val/></c:ser>')
set_point_fill(_ser, 1, "accent4"); set_point_fill(_ser, 0, "accent1")
_tags = [c.tag.split("}")[1] for c in _ser]
check("dPt written at the schema position, ordered by index", _tags == ["idx", "order", "spPr", "invertIfNegative", "dPt", "dPt", "cat", "val"] and _ser.findall("{http://schemas.openxmlformats.org/drawingml/2006/chart}dPt")[0].find("{http://schemas.openxmlformats.org/drawingml/2006/chart}idx").get("val") == "0")
try:
    set_point_fill(_ser, 2, "FF0000"); check("hex refused by set_point_fill", False)
except ValueError:
    check("hex refused by set_point_fill", True)
# table bullets default on, bullets: false off
nob = dict(tbl); nob["units"] = [dict(tbl["units"][0], bullets=False)]
check("table bullets default true, bullets: false recorded",
      (yaml.safe_load((tmp / "t1" / "spec.yaml").read_text())["content_table"].get("bullets") is True)
      and yaml.safe_load((generate(nob, tmp / "t1f"), tmp / "t1f" / "spec.yaml")[1].read_text())["content_table"].get("bullets") is False)
_A = "{http://schemas.openxmlformats.org/drawingml/2006/main}"
_cell = _t.table.cell(1, 1); _lab = _t.table.cell(1, 0)
check("data cells carry the three-column bullet (hanging indent 171450, glyph, tx2), the label column does not",
      all(p._p.pPr is not None and p._p.pPr.find(_A + "buChar") is not None and p._p.pPr.get("marL") == "171450" for p in _cell.text_frame.paragraphs)
      and all(p._p.pPr is None or p._p.pPr.find(_A + "buChar") is None for p in _lab.text_frame.paragraphs))
# cover unit (owner ruling 2026-09-14): alone on its page, cover_title, no thesis, date from the clock
cov = {"page": "cv", "section": "Front", "units": [{"id": "c", "kind": "cover", "title": "Humanoid robots for Forvia", "subtitle": "Proposal", "client": "Forvia"}]}
rcv = generate(cov, tmp / "cv1"); speccv = yaml.safe_load((tmp / "cv1" / "spec.yaml").read_text())
import datetime as _dt
check("cover unit -> cover_title, title = study name, genre line with the client, date from the system clock, no thesis, section reported",
      rcv["layout"] == "cover_title" and speccv["title"] == "Humanoid robots for Forvia" and speccv["slots"]["subtitle"] == "Proposal for Forvia"
      and speccv["slots"]["date"] == _dt.datetime.now().strftime("%B %Y") and "thesis" not in speccv and rcv["section"] == "Front" and rcv["kind"] == "cover")
try:
    generate({"page": "cv2", "units": [{"id": "c", "kind": "cover", "title": "T"}, {"id": "t", "kind": "text", "head": "H", "words": "w", "source": "s"}], "sources": {"s": {"label": "Src"}}}, tmp / "cv2")
    check("cover unit with another unit refused", False)
except IntentError as exc:
    check("cover unit with another unit refused", "stands alone" in str(exc))
try:
    generate({"page": "cv3", "units": [{"id": "c", "kind": "cover"}]}, tmp / "cv3"); check("cover without title refused", False)
except IntentError as exc:
    check("cover without title refused", "needs a title" in str(exc))
# content size (owner ruling 2026-09-15): 14 by default, 13 / 12 / 11 when the page does not fit, refusal below; whitespace only hints
from engine.page_intent import body_whitespace, choose_content_size, SIZE_DEFAULT, SIZE_MIN, THIN_PAGE_EMPTY
check("whitespace is one function: 1 - used / available", body_whitespace(600, 1000) == 0.4 and body_whitespace(0, 0) == 0.0)
def _m(table):
    return lambda size: table[size]
sz, note, ref, hint = choose_content_size(_m({14: (True, 300, 1000, [])}))
check("14 fits -> 14, plain note, thin hint when the body area is over half empty", sz == 14.0 and note == "content size: 14pt" and ref is None and hint == "page is thin: the body area is about 70 percent empty", (note, hint))
sz, note, ref, hint = choose_content_size(_m({14: (True, 600, 1000, [])}))
check("no thin hint at 40 percent empty", hint is None)
sz, note, ref, hint = choose_content_size(_m({14: (False, 0, 1000, ["slot 'col1_body' needs 9 line(s) at 14pt, the box holds 8"]), 13: (False, 0, 1000, ["slot 'col1_body' needs 9 line(s) at 13pt, the box holds 8"]), 12: (True, 800, 1000, [])}))
check("14 and 13 do not fit -> 12, the note names the overflow", sz == 12.0 and note == "content size: 12pt (14 and 13 do not fit: slot 'col1_body' needs 9 line(s) at 14pt, the box holds 8)", note)
sz, note, ref, hint = choose_content_size(_m({14: (False, 0, 1, ["a"]), 13: (True, 900, 1000, [])}))
check("14 does not fit -> 13", sz == 13.0 and note.startswith("content size: 13pt (14 does not fit: a)"), note)
sz, note, ref, hint = choose_content_size(_m({s_: (False, 0, 1, ["slot 'col1_body' needs 13 line(s) at %dpt, the box holds 12" % s_]) for s_ in (14, 13, 12, 11)}))
check("11 does not fit -> refusal naming the slot and the overflow", sz is None and ref.startswith("the copy does not fit even at 11pt") and "col1_body" in ref and "13 line(s) at 11pt" in ref, ref)
check("the constants are the ruling's: default 14, floor 11, hint at half", SIZE_DEFAULT == 14 and SIZE_MIN == 11 and THIN_PAGE_EMPTY == 0.5)
short = dict(base); r6 = generate(short, tmp / "s1"); spec6 = yaml.safe_load((tmp / "s1" / "spec.yaml").read_text())
check("three short columns take the default 14 and get the thin-page hint", spec6.get("content_pt") == 14.0 and r6["content_size"] == "content size: 14pt"
      and any(x.startswith("page is thin") for x in r6["supplied"]), (r6["content_size"], [x for x in r6["supplied"] if "thin" in x]))
mid = dict(base); mid["units"] = [dict(u, words=["w" * 20 + " " + "y" * 20] * 4) for u in base["units"]]
r8 = generate(mid, tmp / "s3"); spec8 = yaml.safe_load((tmp / "s3" / "spec.yaml").read_text())
check("medium columns take 14 too", spec8.get("content_pt") == 14.0, r8["content_size"])
longer = dict(base); longer["units"] = [dict(u, words=["w" * 29 + " " + "y" * 30] * 9) for u in base["units"]]
r7 = generate(longer, tmp / "s2"); spec7 = yaml.safe_load((tmp / "s2" / "spec.yaml").read_text())
check("long columns step down until they fit the body area, the note says which sizes did not", spec7.get("content_pt") in (13.0, 12.0, 11.0)
      and "do not fit" in r7["content_size"] or "does not fit" in r7["content_size"], (spec7.get("content_pt"), r7["content_size"]))
from engine.build_table import rating_of, header_groups, plan_content_table, build_content_table_on_slide, content_style, verify_cells_written
check("rating_of reads the words and the numbers, nothing else",
      [rating_of(x) for x in ("strong", "Partial", "NONE", 2, 1, 0, "2", "text", ["a"], None, True)] == ["strong", "partial", "none", "strong", "partial", "none", "strong", None, None, None, None])
rt = {"page": "rt", "conclusion": "Sectors against drivers", "argument_shape": "matrix", "scope": "six sectors, five drivers",
      "sources": {"s": {"label": "Src"}},
      "units": [{"id": "m", "kind": "table", "words": "Drivers by sector", "row_header": "Sector",
                 "row_labels": ["Manufacturing", "Logistics", "Energy"],
                 "col_labels": [{"group": "Drivers", "cols": ["Labor", "Economics", "Precision"]}, "Use cases"],
                 "rating_labels": ["Primary driver", "Limited driver"],
                 "cells": [["strong", 1, "none", ["Exception handling", "Cable routing"]], [2, "partial", 0, ["Mixed-SKU picking"]], ["none", "none", "strong", ["Remote diagnostics"]]],
                 "source": "s"}]}
r9 = generate(rt, tmp / "rt"); spec9 = yaml.safe_load((tmp / "rt" / "spec.yaml").read_text()); ct9 = spec9["content_table"]
check("grouped col_labels -> leaf labels plus col_groups with spans", ct9["col_labels"] == ["Labor", "Economics", "Precision", "Use cases"]
      and ct9["col_groups"] == [{"label": "Drivers", "span": 3}, {"label": None, "span": 1}], ct9.get("col_groups"))
check("rating cells normalised to {rating: level}; words and numbers alike; text cells stay fragment lists",
      ct9["cells"][0][:3] == [{"rating": "strong"}, {"rating": "partial"}, {"rating": "none"}] and ct9["cells"][1][:3] == [{"rating": "strong"}, {"rating": "partial"}, {"rating": "none"}]
      and ct9["cells"][0][3] == ["Exception handling", "Cable routing"], ct9["cells"][0])
check("rating_labels as a list maps onto strong / partial in order", ct9["rating_labels"] == {"strong": "Primary driver", "partial": "Limited driver"}, ct9.get("rating_labels"))
check("the return names the two header layers and counts the rating cells",
      any("header in two layers (Drivers)" in x and "rating cells 9 (strong 3, partial 2, none 4)" in x for x in r9["supplied"]), [x for x in r9["supplied"] if x.startswith("table:")])
check("the fit reason counts leaf columns", "3 rows x 4 columns" in r9["layout_reason"] and "two layers" in r9["layout_reason"], r9["layout_reason"])
leaves, groups = header_groups(ct9)
check("header_groups covers the leaves", leaves == ct9["col_labels"] and [g[1] for g in groups] == [3, 1])
style9 = content_style(mdoc["layouts"]["data_table"]["table_style"]["content"])
plan9 = plan_content_table(ct9, style9, 12, 11089512, 4916915)
from engine.build_table import _word_width_emu as _wwe72, WORD_FIT_SAFETY as _safe72
_econ72 = int(_wwe72("Economics", 12, True) * _safe72) + 2 * style9["side_margin_emu"]
check("plan: two header rows, a legend row, rating columns at the reference pitch EXCEPT the one whose header "
      "word needs more (Economics, measured 2026-10-05), the text column wider",
      len(plan9["header_rows"]) == 2 and plan9["legend_h"] > 0
      and plan9["col_emu"][1] == plan9["col_emu"][3] == 980712
      and plan9["col_emu"][2] == _econ72 > 980712
      and plan9["col_emu"][4] > 980712 and plan9["fits"], plan9["col_emu"])
import shutil as _sh2
from pptx import Presentation as _P9
from qa.qa_brand import read_theme as _rt
dst9 = tmp / "rt_table.pptx"; _sh2.copy(REPO / "brand/dwdg/layouts/data_table.pptx", dst9)
prs9 = _P9(str(dst9)); scheme9, _ = _rt(str(dst9))
pay9 = build_content_table_on_slide(prs9.slides[0], "slot_table_region", mdoc["layouts"]["data_table"]["table_style"]["content"], ct9, 12, scheme9, align_left_to="slot_title")
prs9.save(str(dst9)); prs9 = _P9(str(dst9)); sl9 = prs9.slides[0]
t9 = next(sh.table for sh in sl9.shapes if getattr(sh, "has_table", False) and sh.has_table)
check("built table: 2 header rows + legend row + 3 data rows, 5 columns", len(t9.rows) == 6 and len(t9.columns) == 5)
check("upper header: corner spans both rows, the group spans its three columns, the ungrouped column spans both rows",
      t9.cell(0, 0).is_merge_origin and t9.cell(1, 0).is_spanned and t9.cell(0, 1).is_merge_origin and t9.cell(0, 1).span_width == 3
      and t9.cell(0, 4).is_merge_origin and t9.cell(1, 4).is_spanned and t9.cell(0, 1).text == "Drivers" and t9.cell(0, 4).text == "Use cases")
check("lower header carries the leaf labels", [t9.cell(1, c).text for c in (1, 2, 3)] == ["Labor", "Economics", "Precision"])
check("rating cells carry no text; text cells keep theirs", t9.cell(3, 1).text == "" and t9.cell(3, 4).text.startswith("Exception handling"))
from lxml import etree as _et
A_ = "{http://schemas.openxmlformats.org/drawingml/2006/main}"
def _fill(sh):
    sf = sh._element.find(".//{http://schemas.openxmlformats.org/presentationml/2006/main}spPr/" + A_ + "solidFill")
    if sf is None: return None
    sc = sf.find(A_ + "schemeClr"); lm = sc.find(A_ + "lumMod") if sc is not None else None
    return (sc.get("val"), lm.get("val") if lm is not None else None) if sc is not None else ("rgb", sf.find(A_ + "srgbClr").get("val"))
names9 = {sh.name: sh for sh in sl9.shapes}
check("rating blocks: one named shape per rating cell (9), theme fills tx2 / accent5 / bg1 lumMod 95000, no text",
      sum(1 for n in names9 if "_rating_r" in n) == 9 and _fill(names9["table_m_rating_r1c1"]) == ("tx2", None)
      and _fill(names9["table_m_rating_r1c2"]) == ("accent5", None) and _fill(names9["table_m_rating_r1c3"]) == ("bg1", "95000")
      and not names9["table_m_rating_r1c1"].text_frame.text, [(_fill(names9[n])) for n in sorted(names9) if "_rating_r1" in n])
rb = names9["table_m_rating_r1c1"]; col_left = names9["table_m"].left + t9.columns[0].width
row_top = names9["table_m"].top + sum(r.height for r in list(t9.rows)[:3])
check("rating block inset by the side margin (91440) and the cell margin (36000) inside its cell",
      rb.left == col_left + 91440 and rb.width == t9.columns[1].width - 2 * 91440 and rb.top == row_top + 36000 and rb.height == t9.rows[3].height - 2 * 36000,
      (rb.left - col_left, rb.top - row_top))
check("legend row: swatches and words for the levels present, in strong / partial / none order, words from rating_labels",
      [names9["table_m_legend_text_%s" % l].text_frame.text for l in ("strong", "partial", "none")] == ["Primary driver", "Limited driver", "None"]
      and _fill(names9["table_m_legend_swatch_partial"]) == ("accent5", None) and names9["table_m_legend_swatch_strong"].width == 140487)
check("legend words at 11pt (the band's floor; the references use 10 / 10.5)",
      {r.font.size.pt for l in ("strong", "partial", "none") for p in names9["table_m_legend_text_%s" % l].text_frame.paragraphs for r in p.runs} == {11.0})
check("payload: header addresses for leaves, group addresses, empty text for rating cells, rating levels aside",
      pay9["table:m:header:c1"] == "Labor" and pay9["table:m:group:Drivers"] == "Drivers" and pay9["table:m:Manufacturing:c1"] == ""
      and pay9["rating:m:Manufacturing:c1"] == "strong" and pay9["table:m:Manufacturing:c4"] == "Exception handling\nCable routing")
from engine.verify_stamp import package_structure_violations as _psv
check("rating table passes gate 0 (merged header cells, added shapes)", _psv(str(dst9)) == [], _psv(str(dst9))[:3])
from engine.handfill import _slot_texts_from_pptx as _stp
back9 = _stp(dst9, set(k for k in pay9 if k.startswith("table:")), table_expected={k: v for k, v in pay9.items() if k.startswith("table:")})
check("hand-fill addresses resolve through the two-layer header (leaf labels on row 1, group labels on row 0), none unresolvable",
      back9["table:m:header:c1"] == "Labor" and back9["table:m:Manufacturing:c4"].startswith("Exception handling") and back9["table:m:Logistics:c2"] == ""
      and back9["table:m:group:Drivers"] == "Drivers" and not any("unresolvable" in str(v) for v in back9.values()),
      {k: v for k, v in back9.items() if "unresolvable" in str(v)})
check("verify_cells_written accepts the rating table's payload", verify_cells_written(dst9, {k: v for k, v in pay9.items() if k.startswith("table:")}) == [])
wide = dict(rt); wide["units"] = [dict(rt["units"][0], col_labels=[{"group": "G", "cols": ["a", "b", "c", "d", "e"]}, "f", "g", "h", "i"],
                                    cells=[["strong"] * 9] * 3)]
try:
    generate(wide, tmp / "rt_wide"); check("nine columns refused", False)
except IntentError as exc:
    check("nine columns refused (a native table holds 1 to 8)", "9 columns" in str(exc) and "1 to 8" in str(exc), str(exc)[:200])
badc = dict(rt); badc["units"] = [dict(rt["units"][0], cells=[["strong", 5, "none", "x"], [2, "partial", 0, "y"], ["none", {"a": 1}, "strong", "z"]])]
try:
    generate(badc, tmp / "rt_bad"); check("a cell that is neither text nor a rating is refused", False)
except IntentError as exc:
    check("a cell that is neither text nor a rating is refused, naming row and column", "row 1 column 2" in str(exc) and "row 3 column 2" in str(exc), str(exc)[:300])
# profile rows (owner ruling 2026-09-14, reference page 82): sections, check / cross items, label colours, 2 to 4 rows
pr = {"page": "pr", "conclusion": "Skanska deploys AMRs on one site", "argument_shape": "single_message_with_evidence",
      "scope": "one deployment", "headers": {"subhead": "Site layout"}, "sources": {"s": {"label": "Src"}},
      "units": [{"id": "ctx", "kind": "text", "head": "Context", "words": ["Skanska (US) - construction", "Status: completed"], "source": "s"},
                {"id": "rob", "kind": "text", "head": "Robot", "words": ["Supplier: Dusty Robotics", {"head": "Why this robot", "items": ["One pass", {"check": "Single operator"}]}], "source": "s"},
                {"id": "ben", "kind": "text", "head": "Benefits and limitations", "label_color": "accent6",
                 "words": [{"head": "Benefits", "style": "check", "items": ["Faster", "Accurate"]}, {"head": "Limitations", "style": "cross", "items": ["Indoor only"]}], "source": "s"}]}
r10 = generate(pr, tmp / "pr"); spec10 = yaml.safe_load((tmp / "pr" / "spec.yaml").read_text())
check("three headed units -> profile_row_stack (2 to 4 rows)", r10["layout"] == "profile_row_stack", r10["layout"])
check("unused fourth row removed and reported", spec10.get("remove_shapes") == ["slot_label_4", "slot_body_4"]
      and any("unused rows removed: slot_label_4, slot_body_4" in x for x in r10["supplied"]), spec10.get("remove_shapes"))
check("label fills: tx2 on every row unless label_color (accent6 on the third)",
      spec10.get("shape_fills") == {"slot_label_1": "tx2", "slot_label_2": "tx2", "slot_label_3": "accent6"}, spec10.get("shape_fills"))
b2 = [(b["style"], b["text"]) for b in spec10["slots"]["body_2"]]
check("row body: plain items are bullets, a section head is a bold sub, items take the section style or their own",
      b2 == [("bullet", "Supplier: Dusty Robotics"), ("sub", "Why this robot"), ("bullet", "One pass"), ("check", "Single operator")], b2)
b3 = [(b["style"], b["text"]) for b in spec10["slots"]["body_3"]]
check("check and cross sections", b3 == [("sub", "Benefits"), ("check", "Faster"), ("check", "Accurate"), ("sub", "Limitations"), ("cross", "Indoor only")], b3)
five = dict(pr); five["units"] = pr["units"] + [dict(pr["units"][0], id="x4", head="Four"), dict(pr["units"][0], id="x5", head="Five")]
r5r = generate(five, tmp / "pr5"); spec5r = yaml.safe_load((tmp / "pr5" / "spec.yaml").read_text())
check("five rows: the fifth is cloned from the master's row 4 (clone_shapes), no shape removed, five label fills",
      spec5r.get("clone_shapes") == [{"from": "slot_label_4", "to": "slot_label_5"}, {"from": "slot_body_4", "to": "slot_body_5"}]
      and not spec5r.get("remove_shapes") and len(spec5r.get("shape_fills") or {}) == 5 and "body_5" in spec5r["slots"], (spec5r.get("clone_shapes"), spec5r.get("remove_shapes")))
six = dict(pr); six["units"] = five["units"] + [dict(pr["units"][0], id="x6", head="Six")]
try:
    generate(six, tmp / "pr6"); check("six rows refused", False)
except IntentError as exc:
    check("six rows refused naming the five the layout holds", "holds up to 5 rows" in str(exc) and "has 6 units" in str(exc), str(exc)[:300])
check("three rows: only the master's unused fourth row is removed, the absent fifth is not named", spec10.get("remove_shapes") == ["slot_label_4", "slot_body_4"], spec10.get("remove_shapes"))
one = dict(pr); one["units"] = pr["units"][:1]
# one headed unit is no longer a dead end (owner order 2026-09-17): profile_row_stack
# still refuses it and says why, and the page lands on single_text_block instead
r1r = generate(one, tmp / "pr1")
check("one row: profile_row_stack refuses it (2 to 5 units with a head) and the page goes to single_text_block",
      r1r["layout"] == "single_text_block" and "needs 2 to 5 units" in r1r["layout_reason"], (r1r["layout"], r1r["layout_reason"][:160]))
badlc = dict(pr); badlc["units"] = [dict(pr["units"][0], label_color="red")] + pr["units"][1:]
try:
    generate(badlc, tmp / "prlc"); check("label_color outside the theme refused", False)
except IntentError as exc:
    check("label_color outside the theme refused", "label_color is a theme role" in str(exc), str(exc)[:200])
tall = dict(pr); tall["units"] = [dict(u, words=[{"head": "H", "items": ["w" * 70] * 12}]) for u in pr["units"]]
try:
    generate(tall, tmp / "prtall"); check("an overfull row stack is refused as a stack", False)
except IntentError as exc:
    check("an overfull row stack is refused as a stack against the band, rows named",
          "as a stack" in str(exc) and "body_1" in str(exc) and "band above the footnote" in str(exc), str(exc)[:300])
# postprocess: the four row styles synthesised on a body that has only bullet paragraphs (slot_body_1)
from engine.postprocess import fill_blocks as _fb
dstp = tmp / "prs_body.pptx"; _sh2.copy(REPO / "brand/dwdg/layouts/profile_row_stack.pptx", dstp)
prsp = _P9(str(dstp)); shp = next(sh for sh in prsp.slides[0].shapes if sh.name == "slot_body_1")
_fb(shp, [{"style": "sub", "text": "Benefits"}, {"style": "check", "text": "Faster"}, {"style": "cross", "text": "Indoor only"}, {"style": "bullet", "text": "Plain"}])
prsp.save(str(dstp)); shp = next(sh for sh in _P9(str(dstp)).slides[0].shapes if sh.name == "slot_body_1")
def _bu(p):
    pPr = p._p.find(A_ + "pPr"); bc = pPr.find(A_ + "buChar"); bf = pPr.find(A_ + "buFont"); cl = pPr.find(A_ + "buClr")
    col = None
    if cl is not None:
        col = cl.find(A_ + "schemeClr").get("val") if cl.find(A_ + "schemeClr") is not None else cl.find(A_ + "srgbClr").get("val")
    return (bc.get("char") if bc is not None else ("none" if pPr.find(A_ + "buNone") is not None else None), bf.get("typeface") if bf is not None else None, col, p.runs[0].font.bold)
got = [_bu(p) for p in shp.text_frame.paragraphs]
check("synthesised styles on slot_body_1: sub = no bullet bold; check = Wingdings u00fc dk2; cross = x FF4F24; bullet = u2022 Arial dk2, items regular",
      got == [("none", None, None, True), ("\u00fc", "Wingdings", "dk2", False), ("x", None, "FF4F24", False), ("\u2022", "Arial", "dk2", False)], got)
check("synthesised paragraphs keep gate 0 (schema order of the bullet elements)", _psv(str(dstp)) == [], _psv(str(dstp))[:3])
# scope is required in plain words (owner ruling 2026-09-14); a cover needs none
noscope = {k: v for k, v in base.items() if k != "scope"}
try:
    _generate_real(noscope, tmp / "noscope"); check("a page without scope is refused at load", False)
except IntentError as exc:
    check("a page without scope is refused at load, in plain words, before the build",
          "scope is required" in str(exc) and "perimeter" in str(exc) and "pydantic" not in str(exc).lower(), str(exc)[:200])
check("a cover page needs no scope", _generate_real({"page": "cvs", "units": [{"id": "c", "kind": "cover", "title": "Study"}]}, tmp / "cvs")["layout"] == "cover_title")
# table top as a default that may rise to the reference floor (owner ruling 2026-09-14)
dense = dict(tbl); dense["units"] = [dict(tbl["units"][0], highlight_col=None, row_labels=["R%d" % i for i in range(8)],
                                          cells=[[["Point one of the cell", "Point two of the cell", "Point three here"], "b", "c"] for _ in range(8)])]
r11 = generate(dense, tmp / "dense"); spec11 = yaml.safe_load((tmp / "dense" / "spec.yaml").read_text())
raised = [x for x in r11["supplied"] if x.startswith("table top raised")]
check("a dense table raises its top above the default and says by how much, floor named",
      raised and "floor is 1012067" in raised[0] and 1012067 <= spec11["content_table"]["top_emu"] < 1436085, (raised, spec11["content_table"].get("top_emu")))
check("a table that fits under the default top keeps it and says nothing", "top_emu" not in ct9 and not any(x.startswith("table top raised") for x in r9["supplied"]))
huge = dict(tbl); huge["units"] = [dict(tbl["units"][0], row_labels=["R%d" % i for i in range(8)],
                                        cells=[[["x" * 40] * 4, ["x" * 40] * 4, ["x" * 40] * 4] for _ in range(8)])]
try:
    generate(huge, tmp / "huge"); check("a table over the floor is refused", False)
except IntentError as exc:
    check("a table that does not fit even with the top at the floor is refused, the text names the raised region and the two ways out",
          "top raised to the floor" in str(exc) and "split the page in two" in str(exc) and "edit_page" in str(exc), str(exc)[:300])
# owner ruling 2026-09-15: title by printed lines, rail form, title-to-body gap, rail right edge, theme colours, zero segments
from engine.text_metrics import title_lines, title_cpl
_t165 = 'Specialized robots already automate simple tasks at scale; humanoids are likely to follow in waves - from industry to services and eventually open-world environments'  # reference deck slide 19: PowerPoint sets it on two lines
check("title model: 82 characters fit one line, 91 need two, the 165-character reference title fits two",
      title_lines("x" * 40 + " " + "y" * 41) == 1 and title_lines(" ".join(["word"] * 18) + " " + "y" * 5) == 2 and title_lines(_t165) == 2 and title_cpl() == 82,
      (title_lines(_t165), len(_t165)))
r12 = generate(base, tmp / "tt"); check("the return says how many lines the title takes as printed", any(x.startswith("title: ") and "line(s) at 22pt" in x for x in r12["supplied"]), [x for x in r12["supplied"] if x.startswith("title")])
longt = dict(base, conclusion=" ".join(["Germany"] * 40))
try:
    generate(longt, tmp / "tt2"); check("a three-line title is refused", False)
except IntentError as exc:
    check("a three-line title is refused with the overflow in characters", "title runs to" in str(exc) and "shorten it by about" in str(exc), str(exc)[:200])
tok = dict(base, conclusion="Share is {s} of the pool " + "and more words here " * 6)
tok["units"] = base["units"] + [{"id": "n", "kind": "number", "head": None, "words": None, "numbers": {"s": {"value": 0.3, "unit": "share", "words": "w"}}, "source": "s"}]
r13 = generate(tok, tmp / "tt3"); tl = next(x for x in r13["supplied"] if x.startswith("title: "))
check("tokens count as they print (30%, 3 characters since 2026-09-16, not the token)", "%d characters" % len("Share is 30% of the pool " + "and more words here " * 6) in tl, tl)
# rail form: paragraph by default, bullets on request
rail = {"page": "rl", "conclusion": "Trend", "argument_shape": "trend", "scope": "s", "sources": {"s": {"label": "Src"}},
        "units": [{"id": "sr", "kind": "series", "words": "w", "unit": "Mt", "columns": [2023, 2024], "rows": {"A": [1, 2]}, "source": "s"},
                  {"id": "e1", "kind": "text", "head": "First", "words": ["One fragment", "Second fragment."], "source": "s"},
                  {"id": "e2", "kind": "text", "head": "Second", "form": "paragraph", "words": ["Alpha", "Beta"], "source": "s"}]}
r14 = generate(rail, tmp / "rl"); spec14 = yaml.safe_load((tmp / "rl" / "spec.yaml").read_text())
ins = [(b["style"], b.get("text")) for b in spec14["slots"]["insights"]]
check("rail entry default = head + indented bullets (2026-09-16); form: paragraph = fragments joined into ONE paragraph",
      ins == [("head", "First"), ("bullet", "One fragment"), ("bullet", "Second fragment."), ("gap", None), ("head", "Second"), ("body", "Alpha. Beta.")], ins)
badf = dict(rail); badf["units"] = rail["units"][:2] + [dict(rail["units"][2], form="lines")]
try:
    generate(badf, tmp / "rlb"); check("form outside paragraph | bullets refused", False)
except IntentError as exc:
    check("form outside paragraph | bullets refused", "form is bullets" in str(exc), str(exc)[:200])
# geometry: first body element 455011 under the title box, rail right edge at the content frame
g = spec14.get("geometry") or {}
check("chart page: headers and rail moved so the first body element sits 455011 EMU under the title (1436085); the think-cell frame is left to the fill",
      g.get("slot_left_header", {}).get("top") == 1436085 and g.get("slot_right_header", {}).get("top") == 1436085
      and g.get("slot_right_body", {}).get("top") == 1782564 + (1436085 - 1197864) and not any(k.startswith("Chart ") for k in g), g)
check("rail header and body end at 11662652 (content right 11676000 minus 13348)",
      6910386 + g["slot_right_header"]["width"] == 11662652 and 6910386 + g["slot_right_body"]["width"] == 11662652, g.get("slot_right_body"))
check("the return names the gap and the rail edge", any(x.startswith("title to body gap: 455011") for x in r14["supplied"]) and any("slot_right_body right edge" in x for x in r14["supplied"]))
g10 = spec10.get("geometry") or {}
check("profile page: subhead and rows moved down together (+302635) so the subhead sits 455011 under the title box (bottom 980999)",
      g10.get("slot_subhead", {}).get("top") == 980999 + 455011 and g10.get("slot_label_1", {}).get("top") == 1496975 + (980999 + 455011 - 1133375), g10.get("slot_label_1"))
check("table page: no geometry shift (its default top already is title + 455011)", "geometry" not in spec9)
# theme colours on written runs (postprocess). Since the 2026-09-15 master
# hand session the profile template carries no literal colour on the subhead,
# so the written run inherits; the rewrite rule itself is checked directly.
dstc = tmp / "prs_colour.pptx"; _sh2.copy(REPO / "brand/dwdg/layouts/profile_row_stack.pptx", dstc)
prsc = _P9(str(dstc)); shc = next(sh for sh in prsc.slides[0].shapes if sh.name == "slot_subhead")
_fb(shc, [{"style": "body", "text": "Four capabilities"}]); prsc.save(str(dstc))
shc = next(sh for sh in _P9(str(dstc)).slides[0].shapes if sh.name == "slot_subhead")
rPr = shc.text_frame.paragraphs[0].runs[0]._r.find(A_ + "rPr"); sf = None if rPr is None else rPr.find(A_ + "solidFill")
check("a written subhead run carries no literal srgbClr (template clean since the master session; colour inherited or a schemeClr)",
      sf is None or (sf.find(A_ + "srgbClr") is None and sf.find(A_ + "schemeClr") is not None), None if sf is None else _et.tostring(sf))
from engine.postprocess import _theme_colour as _tc
_rp_lit = _et.fromstring('<a:rPr xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main"><a:solidFill><a:srgbClr val="000000"/></a:solidFill></a:rPr>')
_sf = _tc(_rp_lit).find(A_ + "solidFill")
check("_theme_colour: a literal srgbClr run prototype becomes schemeClr dk1", _sf.find(A_ + "srgbClr") is None and _sf.find(A_ + "schemeClr").get("val") == "dk1")
_rp_inh = _et.fromstring('<a:rPr xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" lang="en-GB"/>')
check("_theme_colour: an inherited (no fill) prototype stays inherited", _tc(_rp_inh).find(A_ + "solidFill") is None)
from qa.qa_brand import check_brand as _cb
pb, nb = _cb(str(dstc), str(REPO / "brand/dwdg/mapping.yaml"), "profile_row_stack", scope={"slot_subhead"})
check("the deck-level brand check passes on that slot", pb == [] and nb >= 1, pb)
# zero segments never reach the ppttc as printed values
from engine.render import series_to_table
from schemas.models import SeriesClaim
from engine.layout_params import effective_mapping as _em
brand_ = BrandPack(**mdoc) if "BrandPack" in dir() else __import__("schemas.models", fromlist=["BrandPack"]).BrandPack(**mdoc)
el_ = brand_.require("stacked_column_with_insights").elements["chart"]
sc = SeriesClaim(id="c1", type="series", unit="count", columns=["A", "B"], rows={"Base": [800, 2000], "Range": [500, 0]}, source="s", perimeter="p", series_kind="decomposition", parts_of_one_total=True) if False else None
try:
    sc = SeriesClaim.model_validate({"id": "c1", "type": "series", "unit": "count", "columns": ["A", "B"], "rows": {"Base": [800, 2000], "Range": [500, 0]}, "source": "s", "perimeter": "p", "text": "t", "tier": "UNKNOWN", "series_kind": "decomposition", "parts_of_one_total": True})
    tbl_ = series_to_table(sc, el_)
    zero_cells = [c for row in tbl_[1:] for c in row[1:] if c is None]
    check("a zero segment is an empty cell in the ppttc table (no 0.0 label), the other segments keep their values", len(zero_cells) == 1 and any(c.get("number") == 800 for row in tbl_[1:] for c in row[1:] if isinstance(c, dict)), tbl_)
except Exception as exc:  # noqa: BLE001
    check("a zero segment is an empty cell in the ppttc table (fixture built)", False, repr(exc)[:200])
from engine.style import parse_style_rules
rs_ = parse_style_rules((REPO / "config/style_rules.md").read_text())
ia = next(x for x in rs_ if x.rule_id == "invented-acronym")
check("invented-acronym carries the allow list and the prompt prints it", "GWh" in (ia.allow or "") and "Known abbreviations" in rs_.prompt_text())
# the .ppttc contract check (owner ruling 2026-09-15): null is the empty cell; {} and {"number": null} are refused in our words
from engine.render import validate_ppttc
good = [{"template": "t", "data": [{"name": "chart_main", "table": [[None, {"string": "A"}, {"string": "B"}], [{"string": "Base"}, {"number": 800}, {"number": 2000}], [{"string": "Range"}, {"number": 500}, None]]}]}]
check("a table with a null empty cell passes the contract check", validate_ppttc(good) == [], validate_ppttc(good))
bad1 = [{"template": "t", "data": [{"name": "chart_main", "table": [[None, {"string": "A"}], [{"string": "Range"}, {}]]}]}]
bad2 = [{"template": "t", "data": [{"name": "chart_main", "table": [[None, {"string": "A"}], [{"string": "Range"}, {"number": None}]]}]}]
bad3 = [{"template": "t", "data": [{"name": "chart_main", "table": [[None, {"string": "A"}, {"string": "B"}], [{"string": "Range"}, {"number": 1}]]}]}]
check("an empty object is refused naming the four keys", any("exactly one of string/number/percentage/date" in x for x in validate_ppttc(bad1)), validate_ppttc(bad1))
check("number: null is refused pointing at the null cell", any("null cell" in x for x in validate_ppttc(bad2)), validate_ppttc(bad2))
check("a ragged table is refused", any("ragged" in x for x in validate_ppttc(bad3)), validate_ppttc(bad3))
# subheads describe (owner ruling 2026-09-15): the two gates and the bracket form
from engine.style import parse_style_rules as _psr
_rs = _psr((REPO / "config/style_rules.md").read_text())
_h = _rs.check("Four capabilities already in place, built for export", slot="subhead")
check("subhead-asserts hits already / in place / built for on a subhead", {x.matched for x in _h if x.rule == "subhead-asserts"} == {"already", "in place", "built for"}, sorted({x.matched for x in _h}))
_c = [x for x in _rs.check("Pack capacity, kilowatt hours", slot="left_header") if x.rule == "subhead-clause"]
check("subhead-clause blocks the comma and prescribes brackets in its message", _c and _c[0].severity == "block" and "put units, years or scope in brackets" in _c[0].message() and "Pack capacity (kilowatt hours)" in _c[0].message(), _c[0].message()[:160] if _c else None)
check("bracket forms pass", _rs.check("Pack capacity (kWh)", slot="left_header") == [] and _rs.check("Announced routes (2025 to 2026)", slot="subhead") == [] and _rs.check("Scrap production by country (Mt)", slot="left_header") == [])
_us = [x for x in _rs.check("Pack capacity (kilowatt hours) rose 50 percent after a 1.2 billion euro expansion", slot="insights") if x.rule == "unit-spelled-out"]
check("unit-spelled-out blocks the word forms and names the abbreviation (2026-09-16)", {x.matched for x in _us} == {"kilowatt hours", "percent", "billion euro"} and all(x.severity == "block" for x in _us) and "kilowatt hours -> kWh" in _us[0].message() and "percent -> %" in _us[0].message(), [(x.matched, x.severity) for x in _us])
check("unit-spelled-out leaves a count's word alone", _rs.check("3.5 million vehicles and the percentage of cars", slot="insights") == [] or not any(x.rule == "unit-spelled-out" for x in _rs.check("3.5 million vehicles and the percentage of cars", slot="insights")))
check("the gates do not run on body slots or the title", _rs.check("Why announced capacity slips, and more", slot="insights") == [] and not [x for x in _rs.check("Strong base, built for export", slot="title") if x.rule.startswith("subhead")])
# chart header two lines + column order (owner ruling 2026-09-15)
from engine.page_intent import order_series_columns, unit_names
from schemas.models import Unit as _U
check("every Unit member has a full name in config/unit_names.yaml", set(u.value for u in _U) <= set(unit_names()), sorted(set(u.value for u in _U) - set(unit_names())))
from engine.resolve import format_value as _fv
check("units print as abbreviations (2026-09-16): %, currency sign with M / bn, MAD with a space, fixed magnitudes",
      [_fv(0.5, _U.SHARE), _fv(3_500_000, _U.EUR), _fv(1_200_000_000, _U.EUR), _fv(4e9, _U.GBP), _fv(72.1, _U.MAD_BN), _fv(3.5, _U.EUR_M), _fv(2, _U.USD_BN), _fv(64, _U.GWH)]
      == ["50%", "\u20ac3.5M", "\u20ac1.2bn", "\u00a34bn", "MAD 72.1bn", "\u20ac3.5M", "$2bn", "64 GWh"],
      [_fv(0.5, _U.SHARE), _fv(3_500_000, _U.EUR), _fv(72.1, _U.MAD_BN)])
check("the unit line prints the abbreviation: MAD_bn -> 'MAD bn', share -> '%'", unit_names()["MAD_bn"] == "MAD bn" and unit_names()["share"] == "%", (unit_names()["MAD_bn"], unit_names()["share"]))
_one = {"page": "one", "conclusion": "Exports rose", "argument_shape": "trend", "sources": {"s": {"label": "Src"}},
        "units": [{"id": "x", "kind": "series", "words": "Exports", "unit": "MAD_bn", "columns": [2020, 2021], "rows": {"Automotive exports": [72.1, 84.0]}, "source": "s"},
                  {"id": "e1", "kind": "text", "head": "First", "words": ["One fragment"], "source": "s"}]}
_r1 = generate(_one, tmp / "one_series"); _s1 = yaml.safe_load((tmp / "one_series" / "spec.yaml").read_text())
check("single series: series_names false in the plan", _s1["chart_labels"]["series_names"] is False, _s1["chart_labels"].get("series_names"))
_wf = {"page": "wf", "conclusion": "Capacity lands at {end}", "argument_shape": "bridge", "sources": {"s": {"label": "Src"}},
       "units": [{"id": "w", "kind": "waterfall", "words": "Bridge", "unit": "GWh", "source": "s",
                  "steps": [{"label": "Start", "value": 200}, {"label": "Added", "value": 1800}, {"label": "Lost", "value": -700}, {"label": "End", "value": "total"}]},
                 {"id": "n", "kind": "number", "head": None, "words": None, "numbers": {"end": {"value": 1300, "unit": "GWh", "words": "w"}}, "source": "s"},
                 {"id": "e1", "kind": "text", "head": "First", "words": ["One fragment"], "source": "s"}]}
_rw = generate(_wf, tmp / "wf_colors"); _sw = yaml.safe_load((tmp / "wf_colors" / "spec.yaml").read_text())
check("waterfall colours by meaning travel in the chart slot: ends tx2, increases accent3, decreases accent6, one sign per step",
      _sw["slots"]["chart"].get("waterfall_colors", {}).get("roles") == {"ends": "tx2", "up": "accent3", "down": "accent6"}
      and _sw["slots"]["chart"]["waterfall_colors"].get("signs") == ["start", "+", "-", "end"]
      # 2026-09-17: the step names locate the columns and the label colour per role rides along (mapping waterfall_labels)
      and _sw["slots"]["chart"]["waterfall_colors"].get("categories") == ["Start", "Added", "Lost", "End"]
      and _sw["slots"]["chart"]["waterfall_colors"].get("label_roles") == {"up": "dk1"}
      and any(x.startswith("waterfall colours by meaning") for x in _rw["supplied"]), _sw["slots"]["chart"].get("waterfall_colors"))
_wf2 = dict(_wf); _wf2["units"] = [dict(_wf["units"][0], colors={"down": "accent5"})] + _wf["units"][1:]
_rw2 = generate(_wf2, tmp / "wf_colors2"); _sw2 = yaml.safe_load((tmp / "wf_colors2" / "spec.yaml").read_text())
check("a waterfall unit's colors overrides one role", _sw2["slots"]["chart"]["waterfall_colors"]["roles"] == {"ends": "tx2", "up": "accent3", "down": "accent5"}, _sw2["slots"]["chart"]["waterfall_colors"])
_wf3 = dict(_wf); _wf3["units"] = [dict(_wf["units"][0], colors={"up": "FF0000"})] + _wf["units"][1:]
try:
    generate(_wf3, tmp / "wf_colors3"); check("a hex waterfall colour is refused", False)
except IntentError as exc:
    check("a hex waterfall colour is refused", "not a theme role" in str(exc), str(exc)[:160])
cat = {"id": "s", "columns": ["Build", "Partner", "Supply"], "rows": {"Base": [1, 3, 2], "Range": [1, 0, 2]}}
cols, rows, note = order_series_columns(cat)
check("category axis: columns by total, largest first; rows follow", cols == ["Supply", "Partner", "Build"] and rows["Base"] == [2, 3, 1] and rows["Range"] == [2, 0, 1] and "largest first" in note, (cols, rows, note))
cols, rows, note = order_series_columns(dict(cat, order="asc")); check("order: asc", cols == ["Build", "Partner", "Supply"] and "smallest first" in note, cols)
cols, rows, note = order_series_columns(dict(cat, order="as_given")); check("order: as_given keeps the page_intent order", cols == cat["columns"] and "as given" in note)
tm = {"id": "t", "columns": [2023, 2024, 2025], "rows": {"A": [3, 2, 1]}}
cols, rows, note = order_series_columns(tm); check("time axis never sorted", cols == [2023, 2024, 2025] and "time axis is never sorted" in note, note)
r15 = generate(rail, tmp / "hdr"); spec15 = yaml.safe_load((tmp / "hdr" / "spec.yaml").read_text())
lh = spec15["slots"]["left_header"]
check("chart header = two blocks: title 14pt bold from the series words, unit name 12pt regular", lh == [{"style": "sub", "text": "w", "size_pt": 14, "bold": True}, {"style": "body", "text": "Mt", "size_pt": 12, "bold": False}], lh)
check("chart header box grows to two lines in the geometry", (spec15.get("geometry") or {}).get("slot_left_header", {}).get("height") == 213360 + 182879, (spec15.get("geometry") or {}).get("slot_left_header"))
check("the return names the header lines and the column order", any(x.startswith("chart header:") for x in r15["supplied"]) and any(x.startswith("chart columns as given (time series") or x.startswith("chart columns as given (two point") for x in r15["supplied"]), [x for x in r15["supplied"] if x.startswith("chart")])
badu = dict(rail); badu["units"] = [dict(rail["units"][0], unit="GWh", order="random")] + rail["units"][1:]
try:
    generate(badu, tmp / "hdrb"); check("order outside desc/asc/as_given refused", False)
except IntentError as exc:
    check("order outside desc/asc/as_given refused", "order is desc" in str(exc), str(exc)[:200])
gwh = dict(rail); gwh["units"] = [dict(rail["units"][0], unit="GWh")] + rail["units"][1:]
r16 = generate(gwh, tmp / "hdrg"); check("GWh is a unit now and prints GWh under the title (abbreviations since 2026-09-16)", yaml.safe_load((tmp / "hdrg" / "spec.yaml").read_text())["slots"]["left_header"][1]["text"] == "GWh")
# postprocess honours block size and weight
dsth = tmp / "hdr.pptx"; _sh2.copy(REPO / "brand/dwdg/layouts/stacked_column_with_insights.pptx", dsth)
prsh = _P9(str(dsth)); shh = next(sh for sh in prsh.slides[0].shapes if sh.name == "slot_left_header")
_fb(shh, [{"style": "sub", "text": "Title", "size_pt": 14, "bold": True}, {"style": "body", "text": "Gigawatt hours", "size_pt": 12, "bold": False}]); prsh.save(str(dsth))
shh = next(sh for sh in _P9(str(dsth)).slides[0].shapes if sh.name == "slot_left_header")
got = [(p.runs[0].font.size.pt, p.runs[0].font.bold) for p in shh.text_frame.paragraphs]
check("written header runs carry 14 bold then 12 regular", got == [(14.0, True), (12.0, False)], got)
# bracketed unit in the chart title refused; empty first-column segment warned (owner ruling 2026-09-15)
bru = dict(rail); bru["headers"] = {"chart": "Pack capacity (kWh)"}
try:
    generate(bru, tmp / "bru"); check("bracketed unit in headers.chart refused", False)
except IntentError as exc:
    check("bracketed unit in headers.chart refused, the fix given", "carries the unit in brackets" in str(exc) and "'Pack capacity'" in str(exc), str(exc)[:200])
bru2 = dict(rail); bru2["headers"] = {"chart": "Pack capacity (Mt)"}
try:
    generate(bru2, tmp / "bru2"); check("bracketed unit symbol refused too", False)
except IntentError as exc:
    check("bracketed unit symbol refused too", "carries the unit in brackets" in str(exc))
okb = dict(rail); okb["headers"] = {"chart": "Pack capacity (five shipping robots)"}
check("a bracketed scope that is not a unit passes", generate(okb, tmp / "okb")["layout"] == "stacked_column_with_insights")
emp = dict(rail); emp["units"] = [{"id": "sr", "kind": "series", "words": "w", "unit": "Mt", "columns": ["A", "B", "C"], "rows": {"Base": [3, 2, 1], "Range": [0, 1, 1]}, "parts_of_one_total": True, "source": "s"}] + rail["units"][1:]
r17 = generate(emp, tmp / "emp")
check("a series with no value in the first column (after sorting) draws the series-label warning naming the series",
      any(x.startswith("series label(s) 'Range' sit on an empty first-column segment") for x in r17["supplied"]), [x for x in r17["supplied"] if x.startswith("series label")])
full = dict(emp); full["units"][0] = dict(full["units"][0], rows={"Base": [3, 2, 1], "Range": [1, 1, 1]})
check("no warning when every series has a value in the first column", not any(x.startswith("series label(s)") for x in generate(full, tmp / "full")["supplied"]))

# ---- series and the deck's two layout rules (owner order 2026-09-22) ----
from engine.page_intent import fitting_layouts, generate_in_deck, load_intent, _deck_type_of, _mapping_doc
_dt, _mp = _deck_type_of({}), _mapping_doc()
_tr = {"page": "t_trend", "conclusion": "Demand moves to three chemistries",
       "argument_shape": "trend", "scope": "test perimeter: the fixture's own scope",
       "sources": {"s": {"label": "Src", "url": "https://x.example/a"}},
       "units": [{"id": "sr", "kind": "series", "words": "capacity", "unit": "GWh", "columns": ["2024", "2025", "2026"],
                  "rows": {"LFP": [3, 4, 5], "NMC": [2, 2, 1]}, "parts_of_one_total": True, "source": "s"},
                 {"id": "a", "kind": "text", "head": "A", "words": "one sentence.", "source": "s"},
                 {"id": "b", "kind": "text", "head": "B", "words": "another sentence.", "source": "s"}]}
check("a trend page with a chart and headed units really has two candidates that fit",
      fitting_layouts(load_intent(dict(_tr)), _dt, _mp) == ["stacked_column_with_insights", "chart_over_cards"],
      fitting_layouts(load_intent(dict(_tr)), _dt, _mp))
check("series must be a short name in one line",
      all(_bad_series(dict(_tr), v) for v in ("", "   ", "x" * 61, "two\nlines")))
_r = generate_in_deck(dict(_tr, series="cases"), tmp / "ser_first", None)
check("the first page of a series chooses normally and carries the series name",
      _r["layout"] == "stacked_column_with_insights" and _r["series"] == "cases" and _r["layout_note"] is None, _r["layout_note"])
_ctx = {"prev_no": 6, "prev_layout": "data_table", "series_no": 4, "series_layout": "chart_over_cards", "series_count": 1}
_r = generate_in_deck(dict(_tr, series="cases"), tmp / "ser_keep", _ctx)
check("a later page of a series takes the series layout, not the one it would have chosen",
      _r["layout"] == "chart_over_cards", _r["layout"])
check("and says so in one line", _r["layout_note"] == "same layout as slide 4 (series 'cases')", _r["layout_note"])
_r = generate_in_deck(dict(_tr, series="cases"), tmp / "ser_same", dict(_ctx, series_layout="stacked_column_with_insights"))
check("a series layout the page would have chosen anyway is still reported as the series",
      _r["layout"] == "stacked_column_with_insights" and "series 'cases'" in _r["layout_note"], _r["layout_note"])
try:
    generate_in_deck(dict(_tr, series="cases"), tmp / "ser_refuse", dict(_ctx, series_layout="data_table"))
    check("a page that does not fit its series layout is refused", False)
except IntentError as exc:
    check("a page that does not fit its series layout is refused in the owner's words",
          str(exc).startswith("page 2 in series 'cases' does not fit the series layout data_table:"), str(exc)[:160])
try:
    generate_in_deck(dict(_tr, series="cases", layout="stacked_column_with_insights"), tmp / "ser_clash", _ctx)
    check("a named layout clashing with the series is refused", False)
except IntentError as exc:
    check("a named layout clashing with the series is refused, both ways out given",
          "A series keeps one layout" in str(exc) and "drop the series" in str(exc), str(exc)[:160])
_r = generate_in_deck(dict(_tr), tmp / "var_same", {"prev_no": 9, "prev_layout": "stacked_column_with_insights"})
check("no series: the previous slide's layout is not repeated when another candidate holds the page as well",
      _r["layout"] == "chart_over_cards" and _r["layout_note"] == "layout chart_over_cards; slide 9 used stacked_column_with_insights",
      (_r["layout"], _r["layout_note"]))
_r = generate_in_deck(dict(_tr), tmp / "var_diff", {"prev_no": 9, "prev_layout": "data_table"})
check("no series: a page whose choice already differs from the previous slide keeps it",
      _r["layout"] == "stacked_column_with_insights" and _r["layout_note"] == "layout stacked_column_with_insights; slide 9 used data_table",
      (_r["layout"], _r["layout_note"]))
_r = generate_in_deck(dict(_tr), tmp / "var_none", None)
check("no deck context: the choice and the return are exactly what they were before this rule",
      _r["layout"] == "stacked_column_with_insights" and _r["layout_note"] is None and _r["layout_alternatives"] == [])
_one = {"page": "t_one", "conclusion": "One market opened on four conditions", "argument_shape": "matrix",
        "scope": "test perimeter: the fixture's own scope", "sources": {"s": {"label": "Src", "url": "https://x.example/a"}},
        "units": [{"id": "t", "kind": "table", "words": "w", "col_labels": ["A", "B"], "row_labels": ["r1", "r2"],
                   "cells": [["x", "y"], ["z", "w"]], "source": "s"}]}
_r = generate_in_deck(dict(_one), tmp / "var_solo", {"prev_no": 3, "prev_layout": "data_table"})
check("a page with only one candidate repeats it and the note offers nothing",
      _r["layout"] == "data_table" and _r["layout_note"] == "same layout as slide 3" and _r["layout_alternatives"] == [],
      (_r["layout"], _r["layout_note"]))
_r = generate_in_deck(dict(_tr, layout="stacked_column_with_insights"), tmp / "var_named",
                      {"prev_no": 9, "prev_layout": "stacked_column_with_insights"})
check("a layout named in the page_intent is never varied away",
      _r["layout"] == "stacked_column_with_insights" and "named in the page_intent" in (_r["layout_note"] or ""), _r["layout_note"])


# ---- furniture travels with the text block it belongs to (owner order 2026-09-22) ----
from engine.page_intent import body_decorations, _template_shapes


def _deco_of(layout_name):
    lay = m["layouts"][layout_name]
    sh = _template_shapes(REPO / "brand/dwdg" / lay["template_file"])
    slots = {x[0]: (x[1], x[2], x[3], x[4]) for x in sh if x[0].startswith("slot_")}
    skip = {n for n in slots if "title" in n}
    for el in (lay.get("elements") or {}).values():
        if isinstance(el, dict) and el.get("role") in ("sources_and_notes", "footnote"):
            skip.add(el.get("shape_name"))
    for r in ((lay.get("manual") or {}).get("remove_on_build") or []):
        skip.add(r.get("shape_name") if isinstance(r, dict) else r)
    return body_decorations(sh, {k: v for k, v in slots.items() if k not in skip}, skip)


_hc = _deco_of("headed_columns")
check("headed_columns: all six pieces of column furniture are recognised (3 hairlines, 3 check groups)",
      len(_hc) == 6 and sorted({d[0] for d in _hc}) == ["Group 57", "Straight Connector 56"], _hc)
check("duplicate shape names are kept apart by their template top, so all three hairlines are seen",
      len([d for d in _hc if d[0] == "Straight Connector 56"]) == 3)
_others = {n: _deco_of(n) for n in supported_layouts(m) if n != "headed_columns"}
check("no OTHER layout the generator builds carries furniture that belongs to a text block",
      not any(_others.values()), {k: v for k, v in _others.items() if v})
check("think-cell's own labels never travel, even the ones drawn outside its frame",
      _others["stacked_column_with_insights"] == [] and _others["chart_with_table"] == []
      and _others["combo_column_line_with_insights"] == [])
_tpl = {x[0]: x for x in _template_shapes(REPO / "brand/dwdg" / m["layouts"]["headed_columns"]["template_file"])}
_cols = {"page": "t_hc", "conclusion": "Three routes carry three conditions", "argument_shape": "parallel",
         "scope": "test perimeter: the fixture's own scope",
         "sources": {"s": {"label": "Src", "url": "https://x.example/a"}},
         "units": [{"id": "u%d" % i, "kind": "text", "head": "H%d" % i, "words": "one sentence.", "source": "s"}
                   for i in (1, 2, 3)]}
_r = generate(dict(_cols), tmp / "hc_shift")
_spec = yaml.safe_load((tmp / "hc_shift" / "spec.yaml").read_text())
_moves = _spec.get("shift_shapes") or []
check("a headed_columns page carries the moves in its spec, one per distinct name and template top",
      len(_moves) == 4 and {x["name"] for x in _moves} == {"Group 57", "Straight Connector 56"}, _moves)
_slot_delta = _spec["geometry"]["slot_col1_body"]["top"] - _tpl["slot_col1_body"][2]
check("the furniture takes exactly the delta the text took, to the EMU",
      _moves and all(x["top"] - x["was_top"] == _slot_delta for x in _moves),
      (_slot_delta, [x["top"] - x["was_top"] for x in _moves]))
check("every move names a shape that really sits at that height in the template",
      all(any(t[0] == x["name"] and t[2] == x["was_top"]
              for t in _template_shapes(REPO / "brand/dwdg" / m["layouts"]["headed_columns"]["template_file"]))
          for x in _moves))
_tbl = {"page": "t_tbl", "conclusion": "Four markets open on four conditions", "argument_shape": "matrix",
        "scope": "test perimeter: the fixture's own scope",
        "sources": {"s": {"label": "Src", "url": "https://x.example/a"}},
        "units": [{"id": "t", "kind": "table", "words": "w", "col_labels": ["A", "B"], "row_labels": ["r1", "r2"],
                   "cells": [["x", "y"], ["z", "w"]], "source": "s"}]}
generate(dict(_tbl), tmp / "tbl_none")
check("a layout with no such furniture writes no moves at all",
      "shift_shapes" not in yaml.safe_load((tmp / "tbl_none" / "spec.yaml").read_text()))
generate(dict(_tr), tmp / "chart_none")
check("a chart page writes no moves either, so think-cell's frame is never addressed",
      "shift_shapes" not in yaml.safe_load((tmp / "chart_none" / "spec.yaml").read_text()))


# ---- verbatim: an outside author's wording, exempt but never silent (2026-09-22) ----
from engine.style import load_style_rules, mask_quotes
from engine.gates import gate_house_style, style_hits as _style_hits
from schemas.models import PageSpec as _PageSpec, Report as _Report
_QUOTE = "The moat is the in-plant position, not the processing technology"
_vb = {"page": "t_vb", "conclusion": "The reviewer's wording is kept as written",
       "argument_shape": "single_message_with_evidence", "layout": "single_text_block",
       "scope": "test perimeter: the fixture's own scope",
       "sources": {"rev": {"label": "Review 2026", "kind": "document"}},
       "units": [{"id": "closing", "kind": "text", "head": None, "form": "paragraph",
                  "source": "rev", "words": _QUOTE}]}
_ok = generate(dict(_vb, verbatim=[{"text": _QUOTE, "source": "rev"}]), tmp / "vb_ok")
check("a quote with an attribution reaches the spec", 
      yaml.safe_load((tmp / "vb_ok" / "spec.yaml").read_text()).get("verbatim") == [{"text": _QUOTE, "source": "rev"}])
check("and the generator reports that the house style was not applied to it",
      any("house style not applied to 1 quoted sentence" in x for x in _ok["supplied"]), _ok["supplied"][-1])
for _bad, _why in (([_QUOTE], "a bare sentence"), ([{"text": _QUOTE}], "a quote with no source")):
    try:
        generate(dict(_vb, verbatim=_bad), tmp / "vb_bad")
        check("%s is refused" % _why, False)
    except IntentError as exc:
        check("%s is refused, and the refusal asks for the attribution" % _why,
              "source" in str(exc) and "verbatim[0]" in str(exc), str(exc)[:150])
try:
    generate(dict(_vb, sources={**_vb["sources"], "other": {"label": "Other 2026", "kind": "document"}},
                  verbatim=[{"text": _QUOTE, "source": "other"}]), tmp / "vb_uncited")
    check("a quote whose source no unit cites is refused", False)
except IntentError as exc:
    check("a quote whose source no unit cites is refused: the footnote would not carry it",
          "which no unit on this page cites" in str(exc), str(exc)[:150])
try:
    generate(dict(_vb, verbatim=[{"text": "A sentence that stands nowhere on this page", "source": "rev"}]), tmp / "vb_absent")
    check("a quote that is not on the page is refused", False)
except IntentError as exc:
    check("a quote that is not on the page is refused", "is not on this page" in str(exc), str(exc)[:150])
_rules = load_style_rules(str(REPO / "config/style_rules.md"))
_spec_txt = yaml.safe_load((tmp / "vb_ok" / "spec.yaml").read_text())
_rep = _Report(); gate_house_style(_PageSpec(**_spec_txt), _rules, _rep)
check("the house-style gate does not block a page whose only offence is inside the quote",
      not _rep.blocks(), [f.rule for f in _rep.blocks()])
check("and it reports the exemption, naming the sentence and who is credited",
      any(f.rule == "verbatim-exempt" and "rev" in f.message and _QUOTE in f.message for f in _rep.warnings()),
      [f.message[:90] for f in _rep.warnings()])
_spec_plain = yaml.safe_load((tmp / "vb_ok" / "spec.yaml").read_text()); _spec_plain.pop("verbatim")
_rep2 = _Report(); gate_house_style(_PageSpec(**_spec_plain), _rules, _rep2)
check("the same sentence without the verbatim field still BLOCKS, so nothing was weakened",
      [f.rule for f in _rep2.blocks()] == ["negation-contrast"], [f.rule for f in _rep2.blocks()])
check("the model retry loop sees the quote as exempt too",
      not _style_hits(_PageSpec(**_spec_txt), _rules) and _style_hits(_PageSpec(**_spec_plain), _rules))
check("masking blanks the quote and leaves the words on either side apart",
      mask_quotes("Before. %s. After." % _QUOTE, [_QUOTE])[0].split() == ["Before.", ".", "After."],
      mask_quotes("Before. %s. After." % _QUOTE, [_QUOTE])[0])


# ---- what a table page says about the units it turns away (owner order 2026-09-22) ----
from engine.page_intent import _fit as _fit70
_tbl70 = {"id": "t", "kind": "table", "words": "w", "col_labels": ["A"], "row_labels": ["r"],
          "cells": [["x"]], "source": "s"}
_num70 = {"id": "capex", "kind": "number", "head": "Capex", "source": "s", "words": "cost {c}",
          "numbers": {"c": {"value": 1, "unit": "EUR_bn", "words": "w"}}}
_txt70 = {"id": "note", "kind": "text", "head": "H", "words": "one sentence.", "source": "s"}
_base70 = {"page": "p", "conclusion": "c", "argument_shape": "matrix", "scope": "test perimeter: the fixture's own scope",
           "sources": {"s": {"label": "Src 2026", "url": "https://x.example/a"}}}
_ok70, _f70 = _fit70("data_table", load_intent(dict(_base70, units=[_tbl70, _num70])), m)
check("a number unit with a head is refused, named as a number unit, with the way out",
      not _ok70 and "capex (number unit)" in _f70 and "head: null" in _f70, _f70)
_ok71, _f71 = _fit70("data_table", load_intent(dict(_base70, units=[_tbl70, _txt70])), m)
check("a text unit is refused as a text unit, and still points at the aside card",
      not _ok71 and "note (text unit)" in _f71 and "aside: right" in _f71 and "head: null" not in _f71, _f71)
_ok72, _f72 = _fit70("data_table", load_intent(dict(_base70, units=[_tbl70, dict(_num70, head=None)])), m)
check("a number unit with head: null rides along with the table, as the refusal promises", _ok72, _f72)
check("the format summary says where a number token may be cited",
      "the cells of a table unit" in FORMAT_SUMMARY)


# ---- polarity: a rating scale says which direction is good (2026-10-05) ----
_rt72 = {"page": "t_pol", "conclusion": "Four risks carry four exposures", "argument_shape": "matrix",
         "scope": "test perimeter: the fixture's own scope",
         "sources": {"s": {"label": "Src 2026", "url": "https://x.example/a"}},
         "units": [{"id": "r", "kind": "table", "words": "w", "row_header": "Risk",
                    "row_labels": ["Origin", "Power"], "col_labels": ["Likelihood", "Impact"],
                    "cells": [["strong", "partial"], ["partial", "none"]], "source": "s"}]}
_g72 = generate(dict(_rt72), tmp / "pol_default")
_sp72 = yaml.safe_load((tmp / "pol_default" / "spec.yaml").read_text())
check("a table with no polarity writes none into the spec: the default is unchanged",
      "polarity" not in _sp72["content_table"])
_u72 = dict(_rt72); _u72["units"] = [dict(_rt72["units"][0], polarity="negative")]
_g73 = generate(_u72, tmp / "pol_neg")
_sp73 = yaml.safe_load((tmp / "pol_neg" / "spec.yaml").read_text())
check("polarity: negative reaches the spec", _sp73["content_table"].get("polarity") == "negative")
check("and the generator says what it means on the page",
      any("negative scale: a strong rating is a bad thing" in x for x in _g73["supplied"]), _g73["supplied"][-1])
check("the legend words change with it",
      any("High / Moderate / Low" in x for x in _g73["supplied"]))
_bad72 = dict(_rt72); _bad72["units"] = [dict(_rt72["units"][0], polarity="bad")]
try:
    generate(_bad72, tmp / "pol_bad")
    check("an unknown polarity is refused", False)
except IntentError as exc:
    check("an unknown polarity is refused, both directions explained",
          "polarity is positive" in str(exc) and "negative" in str(exc), str(exc)[:140])
check("the format summary tells the agent when to use it",
      "polarity: negative when a strong rating is a BAD thing" in FORMAT_SUMMARY)

# ---- the main body's paragraph spacing follows the content size, and the
# title is measured on the theme's own title face (owner order 2026-10-06) ----
from engine.text_metrics import (TITLE_PT, measured_lines, theme_typefaces,
                                 title_lines, title_lines_measured)
_tpl = REPO / "brand/dwdg/layouts/main_with_sidebar.pptx"
_faces = theme_typefaces(_tpl)
check("the title face is READ from the template's own theme, not written down here",
      _faces.get("major") == "Futura Medium" and _faces.get("minor") == "Arial", _faces)
_t = "European battery demand grows from 280 GWh to 751 GWh between 2025 and 2030 across every segment"
_n_major, _ok_major = title_lines_measured(_t, 11125200 - 182880, TITLE_PT, _faces.get("major"))
check("the title is counted on the font when the face can be read", _ok_major and _n_major >= 1)
_n_none, _ok_none = title_lines_measured(_t, 11125200, TITLE_PT, "No Such Face Anywhere")
check("a face that is not installed falls back to the character model and SAYS it did (no silent fallback)",
      _ok_none is False and _n_none == title_lines(_t, 11125200, TITLE_PT))
check("Futura Medium sets wider than Arial at the same size, which is why the title moved",
      measured_lines("x" * 0 + _t, 11125200, TITLE_PT, "Futura Medium")
      >= measured_lines(_t, 11125200, TITLE_PT, "Arial"))

check("main_with_sidebar declares the size its template spacing was set for",
      (yaml.safe_load((REPO / "brand/dwdg/mapping.yaml").read_text())["layouts"]["main_with_sidebar"]
       ["elements"]["main"].get("spacing_ref_pt")) == 14)
# the written page carries the scaled spacing, read back off the file
import tempfile as _tf
from engine.postprocess import A as _A, apply_page as _apply
_out = Path(_tf.mkdtemp()) / "mws13.pptx"
_apply(str(REPO / "brand/dwdg/layouts/main_with_sidebar.pptx"), str(_out),
       {"slot_main": [{"style": "head", "text": "A head"}, {"style": "body", "text": "A body paragraph."}]},
       para_spacing={"slot_main": 13 / 14.0})
_spc = []
for _sh in _P(str(_out)).slides[0].shapes:
    if _sh.name == "slot_main" and _sh.has_text_frame:
        for _p in _sh.text_frame.paragraphs:
            _ppr = _p._p.find(_A + "pPr")
            _e = _ppr.find(_A + "spcAft") if _ppr is not None else None
            if _e is not None and len(_e) and _e[0].get("val"):
                _spc.append(int(_e[0].get("val")))
check("the page is WRITTEN with the scaled spacing: 12pt after a body paragraph becomes 11.1 at 13pt",
      1114 in _spc, _spc)

# ---- the deck plan and the three shapes with no buildable layout
# (owner order 2026-10-07) ----
from engine.deck_plan import (SHAPES, candidates_for, check_plan, plan_hash,
                              shape_problem)
from engine.storyline import load_deck_type as _ldt92
_m92 = yaml.safe_load((REPO / "brand/dwdg/mapping.yaml").read_text(encoding="utf-8"))
_dt92 = _ldt92("rfp_response", str(REPO / "config/deck_types.yaml"))
check("every one of the nine argument shapes is known to the planner", len(SHAPES) == 9)
for _s92 in ("ranking", "causal_chain", "sequence"):
    _p92 = shape_problem(_s92, _dt92, _m92)
    check("%s has no buildable layout and the refusal says so in words" % _s92,
          bool(_p92) and "NO layout this tool can build" in _p92 and "nearest shapes" in _p92, _p92)
check("main_with_sidebar no longer answers for sequence",
      "sequence" not in (_m92["layouts"]["main_with_sidebar"].get("shapes") or []))
check("trend still has four buildable candidates", len(candidates_for("trend", _dt92, _m92)[0]) == 4)
# a page_intent asking for one of the three is refused by NAME, not as "none"
_seq92 = {"page": "s", "conclusion": "Government has to act before the window closes",
          "argument_shape": "sequence", "scope": "test perimeter",
          "sources": {"s": {"label": "Src", "kind": "document", "what": "a file"}},
          "units": [{"id": "a", "kind": "text", "head": "First", "words": ["One."], "source": "s"},
                    {"id": "b", "kind": "text", "head": "Second", "words": ["Two."], "source": "s"}]}
try:
    generate(_seq92, tmp / "seq92")
    check("a sequence page_intent is refused", False)
except IntentError as _e92:
    check("a sequence page_intent is refused by name, with alternatives and a hand-off to the consultant",
          "NO layout this tool can build" in str(_e92) and "nearest shapes" in str(_e92)
          and "consultant" in str(_e92), str(_e92)[:160])
# the plan's own checks
_rows92 = [{"no": 1, "section": "opportunities", "thesis": "Cells are the entry point",
            "why_here": "opens the set", "argument_shape": "parallel", "series": "opportunities",
            "evidence": ["capacity"], "sources": [], "gaps": ["capacity by plant"]},
           {"no": 2, "section": "opportunities", "thesis": "Cathode follows the cells",
            "why_here": "second of the set", "argument_shape": "parallel", "series": "opportunities",
            "evidence": ["volumes"], "sources": [], "gaps": ["tonnage"]}]
_v92 = check_plan([dict(r) for r in _rows92], _dt92, _m92, source_keys=[])
check("a series of same-shape pages raises NO layout-repeat warning (the repeat is the point)",
      not any("would all take" in w for w in _v92["warnings"]), _v92["warnings"])
_rows93 = [dict(_rows92[0], series=None, no=1), dict(_rows92[1], series=None, no=2)]
_v93 = check_plan(_rows93, _dt92, _m92, source_keys=[])
check("the same two pages WITHOUT a series name do raise the repeat warning",
      any("would all take" in w for w in _v93["warnings"]), _v93["warnings"])
_v94 = check_plan([dict(_rows92[0], argument_shape="sequence", series=None, no=1),
                   dict(_rows92[1], series=None, no=2)], _dt92, _m92, source_keys=[])
check("a planned page whose shape has no layout is a PROBLEM, not a warning",
      any("NO layout this tool can build" in x for x in _v94["problems"]), _v94["problems"])
check("the plan hash changes when a thesis changes",
      plan_hash(_rows92) != plan_hash([dict(_rows92[0], thesis="Something else"), _rows92[1]]))


# ---- a table rests on as many sources as it has rows (owner 2026-10-09) ----
# A Desktop run on 2026-10-08 wanted a five-row risk table on four sources,
# passed a list of keys, and the tool came back FAILED rather than refused:
# TypeError: unhashable type: 'list', 500 lines downstream of the field.
from engine.page_intent import (source_keys as _sk94, table_row_source_keys as _trs94,
                                table_source_keys as _tsk94, type_problems as _tp94)
check("a source field is one key or a list of keys, and nothing is nothing",
      _sk94("a") == ["a"] and _sk94(["a", "b"]) == ["a", "b"] and _sk94(None) == [])
_u94 = {"id": "t", "kind": "table", "words": "Risks", "source": "d",
        "row_labels": ["r1", "r2", "r3"], "col_labels": ["What"],
        "cells": [["x"], ["y"], ["z"]],
        "row_sources": ["a", None, "b"]}
check("a row that names no source of its own stands on the table's",
      _trs94(_u94) == [["a"], ["d"], ["b"]])
check("the keys are numbered in the order a READER meets them, the table's own last",
      _tsk94(_u94) == ["a", "d", "b"])
check("a table that names no row and no cell sources prints no markers at all, exactly as before",
      _trs94({k: v for k, v in _u94.items() if k != "row_sources"}) == [])

def _table94(**over):
    u = {"id": "risks", "kind": "table", "words": "Risks that decide it",
         "row_labels": ["Trade rules", "Offtake", "Power"],
         "col_labels": ["What it is", "What it turns on"],
         "cells": [["Tariff reset", "European decision"],
                   ["No signed deals", "Buyer talks"],
                   ["Grid queue", "Utility plan"]],
         "source": "dwdg"}
    u.update(over)
    return {"page": "p", "conclusion": "Three risks decide the plants", "argument_shape": "matrix",
            "scope": "test perimeter", "layout": "data_table",
            "sources": {k: {"label": "Label %s" % k, "kind": "url", "url": "https://example.org/%s" % k,
                            "tier": "T2"} for k in ("dwdg", "alpha", "bravo")},
            "units": [u]}

_r94 = generate(_table94(row_sources=["alpha", "bravo", None]), tmp / "tbl94")
_s94 = yaml.safe_load((tmp / "tbl94" / "spec.yaml").read_text())
check("a row's source prints NOTHING beside it: a raised number means a note (Seb 2026-10-08)",
      "row_source_keys" not in (_s94.get("content_table") or {})
      and "cell_source_keys" not in (_s94.get("content_table") or {}))
check("but every source the rows name still reaches the gates through the table's claims",
      sorted((_s94.get("content_table") or {}).get("source_claims") or []) == ["c902", "c903"])
_c94 = yaml.safe_load((tmp / "tbl94" / "claims" / "page.yaml").read_text())["sections"][0]["claims"]
check("one claim per source, so the footnote lists every one and numbers them in reading order",
      [c["source"] for c in _c94] == ["alpha", "bravo", "dwdg"])
_plain94 = generate(_table94(), tmp / "tbl94b")
_sp94 = yaml.safe_load((tmp / "tbl94b" / "spec.yaml").read_text())
check("a table with one source is byte for byte the page it always was: no row keys in the spec",
      "row_source_keys" not in (_sp94.get("content_table") or {})
      and [c["source"] for c in yaml.safe_load((tmp / "tbl94b" / "claims" / "page.yaml").read_text())
           ["sections"][0]["claims"]] == ["dwdg"])
try:
    generate(_table94(row_sources=["alpha", "bravo"]), tmp / "tbl94c")
    check("row_sources shorter than the rows is refused", False)
except IntentError as _e94:
    check("row_sources shorter than the rows is refused, with both counts",
          "2 entry(ies), row_labels has 3" in str(_e94), str(_e94)[:120])
_cs94 = generate(_table94(cell_sources=[["alpha", "bravo"], [], []]), tmp / "tbl94d")
_sc94 = yaml.safe_load((tmp / "tbl94d" / "spec.yaml").read_text())
check("a cell's own source reaches the footnote and prints nothing in the cell",
      "cell_source_keys" not in _sc94["content_table"]
      and sorted(_sc94["content_table"].get("source_claims") or []) == ["c902", "c903"])
try:
    generate({"page": "p", "conclusion": "One route", "argument_shape": "parallel",
              "scope": "test perimeter",
              "sources": {"a": {"label": "A", "kind": "document", "what": "f"},
                          "b": {"label": "B", "kind": "document", "what": "f"}},
              "units": [{"id": "r1", "kind": "text", "head": "One", "words": ["Something."], "source": ["a", "b"]},
                        {"id": "r2", "kind": "text", "head": "Two", "words": ["Else."], "source": "a"}]},
             tmp / "txt94")
    check("a text unit with two sources is refused", False)
except IntentError as _e94b:
    check("a text unit with two sources is refused by name, and told how to say it instead",
          "source is ONE source key" in str(_e94b) and "two statements" in str(_e94b), str(_e94b)[:140])

# ---- field shapes, checked once at the entrance (owner 2026-10-09) ----
check("a list where text belongs is named, with what was expected and what came",
      any("conclusion takes text; got a list" in x for x in _tp94({"conclusion": ["a", "b"]})))
check("text where a list belongs is named too",
      any("units takes a list; got text" in x for x in _tp94({"units": "a unit"})))
check("text where a whole number belongs is named",
      any("decimals takes a whole number; got text" in x
          for x in _tp94({"units": [{"id": "u", "kind": "series", "decimals": "two"}]})))
check("a number for a text field is fine: YAML reads date: 2026 as an int and str() is the answer",
      not _tp94({"units": [{"id": "u", "kind": "cover", "date": 2026}]}))
check("the shapes real pages use are not refused: a series rows mapping, a colors list",
      not _tp94({"units": [{"id": "u", "kind": "series", "rows": {"A": [1, 2]}, "colors": ["tx2"]}]}))
try:
    generate({"page": "p", "conclusion": ["not", "a", "sentence"], "argument_shape": "matrix",
              "scope": "s", "units": []}, tmp / "ty94")
    check("a wrong shape stops at the entrance", False)
except IntentError as _e94c:
    check("a wrong shape stops at the entrance rather than crashing somewhere downstream",
          "conclusion takes text; got a list" in str(_e94c))


# ---- a raised number means a note, never a source (Seb, 2026-10-08) ----
from engine.page_intent import ordered_notes as _on95

def _notepage(notes, **over):
    u = {"id": "risks", "kind": "table", "words": "Risks that decide it",
         "row_labels": ["Trade rules", "Scrap access", "Maturity"],
         "col_labels": ["What could happen", "Links exposed"],
         "cells": [["Tariff reset", "Cells"], ["Scrap closed", "Recycling"],
                   ["Still in development", "Phosphate"]],
         "source": "dwdg"}
    u.update(over)
    return {"page": "p", "conclusion": "Three risks decide the plants", "argument_shape": "matrix",
            "scope": "test perimeter", "layout": "data_table", "notes": notes,
            "sources": {k: {"label": "Label %s" % k, "kind": "url",
                            "url": "https://example.org/%s" % k, "tier": "T2"}
                        for k in ("dwdg", "alpha", "bravo")},
            "units": [u]}

_n95 = [{"text": "Second note, written first.", "at": {"cell": [2, 1]}},
        {"text": "First note, written second.", "at": {"row": "Trade rules"}}]
_ord95 = _on95(_notepage(_n95))
check("notes are numbered by where they sit on the page, not by the order they were typed",
      [n["no"] for n in _ord95] == [1, 2]
      and _ord95[0]["text"].startswith("First note"))
_rn95 = generate(_notepage(_n95), tmp / "note95")
_sn95 = yaml.safe_load((tmp / "note95" / "spec.yaml").read_text())
check("the spec carries the notes in that order, for the footnote to number",
      _sn95.get("numbered_notes") == ["First note, written second.", "Second note, written first."])
check("the row the note is about carries its number, and the other rows carry none",
      _sn95["content_table"].get("row_note_marks") == [1, None, None])
check("and the cell the other note is about carries its own",
      _sn95["content_table"].get("cell_note_marks") == [[None, None], [2, None], [None, None]])
_plain95 = generate(_notepage([]), tmp / "note95b")
_sp95 = yaml.safe_load((tmp / "note95b" / "spec.yaml").read_text())
check("a page with no notes carries no note machinery at all",
      "numbered_notes" not in _sp95 and "row_note_marks" not in _sp95["content_table"])
for _bad, _want in (
        ([{"text": "A note."}], "at says where the note applies"),
        ([{"text": "A note.", "at": {"unit": "nope"}}], "names no unit on this page"),
        ([{"text": "A note.", "at": {"row": "Nowhere"}}], "is no row label"),
        ([{"text": "A note.", "at": {"cell": [9, 1]}}], "is outside table"),
        ([{"text": "A note.", "at": {"unit": "risks", "row": "Trade rules"}}],
         "at names exactly one of unit, row, cell")):
    try:
        generate(_notepage(_bad), tmp / ("note95x%d" % (abs(hash(_want)) % 10000)))
        check("a note at %r is refused" % _want, False)
    except IntentError as _e95:
        check("a note that cannot be placed is refused: %s" % _want, _want in str(_e95), str(_e95)[:140])
# a note on a text unit rides at the end of its last sentence
_txt95 = {"page": "p", "conclusion": "Two routes stand open", "argument_shape": "parallel",
          "scope": "test perimeter",
          "notes": [{"text": "Capacity is nameplate.", "at": {"unit": "r2"}}],
          "sources": {"a": {"label": "A 2026", "kind": "document", "what": "a file"}},
          "units": [{"id": "r1", "kind": "text", "head": "One", "words": ["First route."], "source": "a"},
                    {"id": "r2", "kind": "text", "head": "Two", "words": ["Second route.", "Third line."],
                     "source": "a"}]}
_rt95 = generate(_txt95, tmp / "note95t")
_st95 = yaml.safe_load((tmp / "note95t" / "spec.yaml").read_text())
_marked95 = [(k, b) for k, v in _st95["slots"].items() if isinstance(v, list)
             for b in v if isinstance(b, dict) and b.get("note_mark")]
check("a note on a text unit is raised on that unit only, at its LAST sentence",
      len(_marked95) == 1 and _marked95[0][1]["note_mark"] == 1
      and _marked95[0][1]["text"] == "Third line.")


# ---- verification is a person's word, carried into the gate (2026-10-09) ----
from engine.source_store import (as_intent_source as _ais96, is_verified as _iv96,
                                 validate_record as _vr96)
check("a record with neither verification field is simply unchecked",
      not _iv96({"key": "k", "label": "L", "kind": "url", "url": "https://x/y"}))
check("and one with both is verified",
      _iv96({"key": "k", "label": "L", "kind": "url", "url": "https://x/y",
             "verified_at": "2026-10-09T10:00:00", "verified_by_words": "I opened it."}))
check("half a verification is refused: a date with nobody's words behind it says nothing",
      any("go together" in p for p in _vr96({"key": "k", "label": "L", "kind": "url",
                                             "url": "https://x/y", "verified_at": "2026-10-09"})))
check("the page sources carry the verified flag through to the generator",
      _ais96({"key": "k", "label": "L", "kind": "url", "url": "https://x/y", "tier": "T2",
              "verified_at": "2026-10-09T10:00:00", "verified_by_words": "I opened it."}).get("verified") is True
      and "verified" not in _ais96({"key": "k", "label": "L", "kind": "url", "url": "https://x/y", "tier": "T2"}))

def _vpage(verified):
    src = {"label": "Alpha 2026", "kind": "url", "url": "https://example.org/a", "tier": "T2"}
    if verified:
        src["verified"] = True
    return {"page": "p", "conclusion": "One route stands open", "argument_shape": "parallel",
            "scope": "test perimeter", "sources": {"a": src},
            "units": [{"id": "r1", "kind": "text", "head": "One", "words": ["First route."], "source": "a"},
                      {"id": "r2", "kind": "text", "head": "Two", "words": ["Second route."], "source": "a"}]}

generate(_vpage(False), tmp / "ver96a")
_s96a = yaml.safe_load((tmp / "ver96a" / "claims" / "sources.yaml").read_text())
check("an unchecked url is research-text, which is what the gate warns on",
      _s96a[0]["verification"] == "research-text")
generate(_vpage(True), tmp / "ver96b")
_s96b = yaml.safe_load((tmp / "ver96b" / "claims" / "sources.yaml").read_text())
check("a url the consultant checked is url-verified, which the gate passes",
      _s96b[0]["verification"] == "url-verified")
from engine.gates import Report as _Rp96, gate_source_verification as _gsv96
from engine.research import load_registry as _lr96
for _d, _want in ((tmp / "ver96a", 1), (tmp / "ver96b", 0)):
    _reg96 = _lr96(str(_d / "claims"))
    _r96 = _Rp96()
    class _Sp96: audience = __import__("schemas.models", fromlist=["Audience"]).Audience.CLIENT
    _gsv96(_Sp96, _reg96, list(_reg96.claims), _r96)
    check("the verification gate %s on a %s url for a client page"
          % ("blocks" if _want else "passes", "unchecked" if _want else "checked"),
          len(_r96.blocks()) == _want)


# ---- the series locator strip (owner order 2026-10-12) ----
from engine.deck_plan import SERIES_MAX as _SMAX97, series_strip_problems as _ssp97, strip_cell_emu as _sce97
_m97 = yaml.safe_load((Path(REPO) / "brand/dwdg/mapping.yaml").read_text(encoding="utf-8"))
_drawn97 = sorted(k for k, v in _m97["layouts"].items() if v.get("series_strip"))
check("the strip's band is declared per LAYOUT in the mapping, as the footnote's geometry is",
      len(_drawn97) == 10 and all(_m97["layouts"][k]["series_strip"]["top_emu"] == 60564
                                  and _m97["layouts"][k]["series_strip"]["height_emu"] == 178200
                                  for k in _drawn97))
check("the cover and the single statement page declare none, so they draw none",
      not _m97["layouts"]["cover_title"].get("series_strip")
      and not _m97["layouts"]["single_text_block"].get("series_strip"))
_C97 = ["profile_row_stack", "single_text_block"]
def _row97(no, short, series="S"):
    return {"no": no, "series": series, "short_name": short, "candidates": _C97,
            "thesis": "T", "why_here": "W", "argument_shape": "single_message_with_evidence"}
_five97 = [_row97(i, n) for i, n in enumerate(["Phosphate", "Cobalt", "Cathode and anode", "Cells", "Recycling"], 1)]
check("five short names that fit raise nothing", _ssp97(_five97, _m97) == [])
check("the cells are the title box split evenly, so every page's highlight is the same width",
      _sce97(_m97, "profile_row_stack", _five97) == 11125200 // 5)
_miss97 = _ssp97([_row97(1, "Phosphate"), _row97(2, None)], _m97)
check("a page of a series with no short_name is a problem that names the page",
      any("page(s) 2 carry no short_name" in x and "the consultant chooses it" in x for x in _miss97))
_long97 = _ssp97([_row97(i, n) for i, n in enumerate(
    ["Phosphate", "Cobalt", "Cathode and anode material for Europe", "Cells", "Recycling"], 1)], _m97)
check("a short_name too wide for its cell is a problem, measured, with how far over it is",
      any("too wide" in x and "never prints below 12pt" in x for x in _long97))
_many97 = _ssp97([_row97(i, "N%d" % i) for i in range(1, _SMAX97 + 2)], _m97)
check("a series with more pages than the strip holds is a problem naming both numbers",
      any("has %d pages; the strip above the title holds %d" % (_SMAX97 + 1, _SMAX97) in x for x in _many97))

def _strippage(layout="profile_row_stack"):
    return {"page": "p", "conclusion": "Phosphate is the entry point", "argument_shape": "single_message_with_evidence",
            "scope": "test perimeter", "layout": layout, "series": "S",
            "sources": {"a": {"label": "A 2026", "kind": "document", "what": "a file"}},
            "units": [{"id": "r%d" % i, "kind": "text", "head": "Head %d" % i,
                       "words": ["Something about it."], "source": "a"} for i in (1, 2)]}
_SS97 = {"members": ["Phosphate", "Cobalt", "Cathode and anode", "Cells", "Recycling"], "current": 2}
_g97 = generate(_strippage(), tmp / "strip97", series_strip=_SS97)
_s97 = yaml.safe_load((tmp / "strip97" / "spec.yaml").read_text())
check("the spec carries the members, the current entry and the layout's own band",
      _s97["series_strip"]["members"] == _SS97["members"] and _s97["series_strip"]["current"] == 2
      and _s97["series_strip"]["band"]["top_emu"] == 60564)
_g97b = generate(_strippage(), tmp / "strip97b")
check("a page built without a strip carries none", "series_strip" not in _g97b and
      "series_strip" not in yaml.safe_load((tmp / "strip97b" / "spec.yaml").read_text()))
_one97 = dict(_strippage(layout="single_text_block"))
_one97["units"] = _one97["units"][:1]
_g97c = generate(_one97, tmp / "strip97c", series_strip=_SS97)
check("a layout that declares no band carries no strip even when one is offered",
      "series_strip" not in yaml.safe_load((tmp / "strip97c" / "spec.yaml").read_text()))

# ---- which page of a series this is (owner ruling 2026-10-12) ----
from engine.live_deck import layout_context as _lc97
import json as _js97, os as _os97
_tmp97 = tmp / "ctx97"; _tmp97.mkdir(parents=True, exist_ok=True)
_deck97 = _tmp97 / "d.pptx"; _deck97.write_bytes(b"x")
_st97 = _tmp97 / "state.json"
_st97.write_text(_js97.dumps({"active": {"deck_name": "d", "path": str(_deck97), "name": "d.pptx",
                                         "pages": [{"name": "p%d" % i, "series": "S", "layout": "profile_row_stack"}
                                                   for i in range(1, 6)]}, "decks": {}}))
_old97 = _os97.environ.get("DWDG_LIVE_DECK_STATE")
_os97.environ["DWDG_LIVE_DECK_STATE"] = str(_st97)
try:
    check("replacing slide 1 of a five-page series is page 1, not page 6",
          _lc97(deck_path=_deck97, series="S", at_no=1)["series_pos"] == 1)
    check("replacing slide 4 is page 4", _lc97(deck_path=_deck97, series="S", at_no=4)["series_pos"] == 4)
    check("appending to it is page 6", _lc97(deck_path=_deck97, series="S")["series_pos"] == 6)
finally:
    if _old97 is None:
        _os97.environ.pop("DWDG_LIVE_DECK_STATE", None)
    else:
        _os97.environ["DWDG_LIVE_DECK_STATE"] = _old97

print("selftest_page_intent: %s" % ("PASS" if not fails else "FAIL (%d)" % len(fails)))
sys.exit(1 if fails else 0)
