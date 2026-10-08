#!/usr/bin/env python3
"""Build a native PowerPoint table from a TableClaim (data_table layout).

Design: docs/design_table_layout.md (owner-approved 2026-09-02, four
amendments). The ruling behind the native path is revision_01 s45; the
s22 safety evidence is docs/probe_table_paths.md.

Contract:
- the master page carries ONE rectangle (slot_table_region) declaring
  the area; this module reads its xfrm, deletes it, and constructs the
  table there. Geometry lives in the master, style in the brand mapping
  (table_style block), logic here.
- everything value-bearing renders through resolve.render_claim /
  render_series_point, so tier, bound, approx, unit and period behavior
  stay single-sourced.
- capacity overflow REFUSES with both numbers; no font shrinking, no
  auto page split, no auto column drop.
- addresses hang on stable names, never grid positions (owner amendment
  2026-09-02): table:<spec>:<entity>:<colkey> for data cells,
  table:<spec>:header:<colkey> for headers, band:<value> for grouping
  bands, table:<spec>:legend for the marker legend.
"""
import copy
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from pptx.dml.color import RGBColor
from pptx.util import Emu, Pt

from engine.resolve import render_claim, render_series_point, resolve_series_point
from schemas.models import ScalarClaim, SeriesClaim

# Empty-cell PRESENTATION (owner ruling 2026-09-03, final form): every
# typed-empty cell renders FULLY BLANK - no text, no marker, no
# diagonal. The CLAIM layer keeps all three reasons distinct (this dict
# is display only); tbv's invisibility makes the CLIENT-audience gate
# the sole line of defence, which is exactly why that gate exists.
EMPTY_MARK = {"unknown": "", "to_be_verified": "",
              "not_applicable": ""}

DEFAULT_STYLE = {
    "band": {"fill": "E2F0D9", "color": "007A33", "font": "Arial",
             "size": 11, "bold": True, "row_height_emu": 260000},
    "header": {"color": "000000", "font": "Arial", "size": 11,
               "bold": True, "row_height_emu": 260000},
    "data": {"color": "000000", "font": "Arial", "size": 11,
             "row_height_emu": 360000, "first_col_bold": True},
    # in-table note row: footer-class 8pt (owner ruling 2026-09-04)
    "legend": {"color": "595959", "font": "Arial", "size": 8,
               "row_height_emu": 260000},
    "col_weights": {"prose": 3, "entity_set": 1.5, "entity_label": 1.2,
                    "default": 1},
    "min_col_width_emu": 900000,
    "cell_margin_emu": 12000,
    # inner grid fallback; the live value is brand config in mapping
    # table_style (FINAL: C, dk1@0.5pt, owner 2026-09-03)
    "grid": {"w": 6350, "color": "262626"},
}


def selected_rows(claim, keys):
    """Page-level ROW projection (owner ruling 2026-09-04: Cronimet and
    Veolia move OUT of the main board - 7/9 cells empty - while the
    TableClaim keeps all rows: moving a row off one page is a display
    decision, deleting it would be erasing evidence). `keys` is a KEEP
    list of entity names, mirroring the column projection; empty/None
    keeps every row. Unknown names refuse loudly."""
    if not keys:
        return list(claim.rows)
    have = {row.key[0] for row in claim.rows}
    unknown = [k for k in keys if k not in have]
    if unknown:
        raise ValueError("table_rows selects unknown row(s) %s - the claim "
                         "has %s" % (unknown, sorted(have)))
    keep = set(keys)
    return [row for row in claim.rows if row.key[0] in keep]


def find_table_claim(registry, spec_name):
    """Exactly one confirmed table claim per spec binding, or refuse."""
    hits = [c for c in registry.claims.values()
            if getattr(c, "spec_name", None) == spec_name]
    if len(hits) != 1:
        raise ValueError(
            "table binding %r resolves to %d claims (%s) - need exactly one"
            % (spec_name, len(hits), sorted(c.id for c in hits)))
    return hits[0]


def selected_columns(claim, column_keys=None):
    """The built columns: the page's selection (or all), minus the
    grouping column - the grouping column renders as BANDS, not cells."""
    grouping = getattr(claim, "grouping", None)
    cols = [c for c in claim.columns if c.key != grouping]
    if column_keys:
        by_key = {c.key: c for c in cols}
        missing = [k for k in column_keys if k not in by_key]
        if missing:
            raise ValueError("table_columns selects unknown column(s) %s "
                             "(spec has %s)" % (missing, sorted(by_key)))
        cols = [by_key[k] for k in column_keys]
    return cols


def group_rows(claim):
    """[(band_label, [rows...]), ...] in claim order. Grouping values
    must be contiguous; a value that reappears is a data error, not a
    layout decision to make silently."""
    grouping = getattr(claim, "grouping", None)
    if not grouping:
        return [(None, list(claim.rows))]
    out, seen = [], set()
    for row in claim.rows:
        cell = row.cells.get(grouping)
        label = getattr(cell, "label", None) if cell else None
        if label is None:
            raise ValueError("row %s: grouping cell %r is not a filled "
                             "atom - bands cannot be derived"
                             % (row.key, grouping))
        if out and out[-1][0] == label:
            out[-1][1].append(row)
        elif label in seen:
            raise ValueError("grouping value %r is not contiguous over "
                             "the rows - fix the row order in the claim"
                             % label)
        else:
            seen.add(label)
            out.append((label, [row]))
    return out


def validate_table(claim, columns, registry):
    """Pre-render validation of EVERY cell, all problems at once (design
    s4). The reference-type rule is the owner's 2026-09-02 amendment:
    a series target needs a point declaration (cell @period or column
    series_point) - never a default."""
    problems = []
    for row in claim.rows:
        ent = row.key[0]
        for col in columns:
            cell = row.cells.get(col.key)
            if cell is None:
                problems.append("%s.%s: no cell (typed empties are "
                                "explicit; absent is not a kind)"
                                % (ent, col.key))
                continue
            if cell.kind != "reference":
                continue
            ref = cell.ref or ""
            cid, _, point = ref.partition("@")
            target = registry.claims.get(cid)
            if target is None:
                problems.append("%s.%s: reference %r does not exist"
                                % (ent, col.key, cid))
                continue
            if isinstance(target, SeriesClaim):
                selector = point or col.series_point
                if not selector:
                    problems.append(
                        "%s.%s: target %s is a SERIES and neither the "
                        "cell (@period) nor the column (series_point) "
                        "says which point to take - no default (owner "
                        "2026-09-02). Wanting several periods is the "
                        "metric x period composite-column TODO, not a "
                        "cell's job" % (ent, col.key, cid))
                    continue
                try:
                    resolve_series_point(target, selector)
                except ValueError as exc:
                    problems.append("%s.%s: %s" % (ent, col.key, exc))
            elif not isinstance(target, ScalarClaim):
                problems.append(
                    "%s.%s: reference target %s is a %s - a cell can "
                    "carry a scalar or a series point, nothing else"
                    % (ent, col.key, cid, target.type))
    return problems


def shade_for_value(value, lo_hex, hi_hex, vmin, vmax):
    """Deterministic single-hue shade: linear RGB interpolation between
    the brand-selected light and dark anchors over the column's declared
    {min,max} domain (owner order 2026-09-02). Pure function - the
    deliverable QA recomputes shades through THIS same definitional
    mapping and compares against what the file actually carries."""
    t = (float(value) - vmin) / float(vmax - vmin)
    t = min(1.0, max(0.0, t))
    lo = [int(lo_hex[i:i + 2], 16) for i in (0, 2, 4)]
    hi = [int(hi_hex[i:i + 2], 16) for i in (0, 2, 4)]
    return "".join("%02X" % round(l + (h - l) * t) for l, h in zip(lo, hi))


def _luminance(hex6):
    r, g, b = (int(hex6[i:i + 2], 16) / 255.0 for i in (0, 2, 4))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def heatmap_fill(cell, col, style, registry):
    """(fill_hex or None, white_text: bool). None for every non-value
    cell - typed empties keep their marker and NO fill (owner rule).
    Refuses when the column declares a heatmap but the brand style
    carries no anchors: the hue is an owner pick, never invented here."""
    hm = getattr(col, "heatmap", None)
    if not hm or cell is None or cell.kind != "reference":
        return None, False
    anchors = (style or {}).get("heatmap")
    if not anchors or "low" not in anchors or "high" not in anchors:
        raise ValueError(
            "column %r declares a heatmap but table_style carries no "
            "heatmap anchors {low, high} - the hue is an OWNER pick from "
            "the template palette (candidates reported 2026-09-02); not "
            "chosen yet, so the page does not build" % col.key)
    cid = (cell.ref or "").partition("@")[0]
    target = registry.claims.get(cid)
    value = getattr(target, "value", None)
    if value is None:
        return None, False
    if value > hm["max"]:
        print("NOTICE      heatmap value %s exceeds the declared display "
              "domain max %s - shade CLAMPED to the dark anchor; if this "
              "recurs, revise the domain in the spec (an M5 act), never "
              "silently" % (value, hm["max"]))
    hexv = shade_for_value(value, anchors["low"], anchors["high"],
                           hm["min"], hm["max"])
    return hexv, _luminance(hexv) < 0.5


def display_label(col):
    """Header text for the SLIDE: the spec label minus its trailing
    parenthetical. Spec labels carry rules and internal pointers
    ("Volume (as reported; basis rides with the referenced claim)") -
    documentation, not slide copy; long headers also wrap and grow the
    header row past its declared height (the 2026-09-02 clearance
    finding). The full label stays authoritative in the spec."""
    import re as _re
    return _re.sub(r"\s*\(.*\)\s*$", "", col.label or col.key)


def render_cell_text(cell, col, registry):
    """(text, source_claim_id_or_None, marker_flag). The eight value
    structures, design s4."""
    k = cell.kind
    if k == "empty":
        return EMPTY_MARK[cell.reason], None, False
    if k == "atom_categorical":
        return cell.label, None, False
    if k == "set":
        members = list(cell.members or [])
        if col.domain == "scale" and col.scale:
            members.sort(key=col.scale.index)
        return ", ".join(members), None, False
    if k == "atom_ordered":
        if cell.date is not None:
            return cell.date, None, False
        raise ValueError(
            "unreachable by schema: direct numeric cells are barred on "
            "unit columns (owner 2026-09-03) - numbers enter as "
            "references. interval/bound/approximation render via the "
            "referenced claim (render_claim)")
    if k in ("interval", "bound", "approximation"):
        raise ValueError(
            "unreachable by schema: %r cells are barred as direct "
            "values (owner 2026-09-03); the structure lives on the "
            "referenced scalar claim (value_high / bound / approx) and "
            "renders through render_claim" % k)
    if k == "prose":
        return cell.text or "", None, False
    if k == "reference":
        cid, _, point = (cell.ref or "").partition("@")
        target = registry.claims[cid]
        members = getattr(target, "intersection_members", None)
        if members:
            # owner ruling 2026-09-03: intersection claims display the
            # COUNTRY LIST (ISO 3166-1 alpha-2), no number, no marker -
            # attribution is column-level. The validator guarantees
            # len(members) == value, so the heatmap (which colours by
            # value) can never disagree with the list shown. Overflow
            # fallback (list wider than the cell) is handled by the
            # caller, which reverts to render_claim + marker.
            return " ".join(members), cid, False
        if isinstance(target, SeriesClaim):
            text = render_series_point(target, point or col.series_point)
        else:
            text = render_claim(target)
        basis = getattr(target, "comparability_basis", None)
        if basis:
            text += " (%s)" % basis.replace("_", " ").replace(" nf", " NF")
        return text, cid, True
    raise ValueError("cell kind %r has no renderer" % k)


_A_NS = "{http://schemas.openxmlformats.org/drawingml/2006/main}"
_TCPR_ORDER = ["lnL", "lnR", "lnT", "lnB", "lnTlToBr", "lnBlToTr"]


def _cell_line(cell_obj, which, w, color):
    """Insert a border line element into tcPr at the schema position
    (line elements precede the fill python-pptx writes)."""
    from lxml import etree
    tcPr = cell_obj._tc.get_or_add_tcPr()
    tag = _A_NS + which
    old = tcPr.find(tag)
    if old is not None:
        tcPr.remove(old)
    ln = etree.SubElement(tcPr, tag)
    ln.set("w", str(w)); ln.set("cap", "flat")
    fill = etree.SubElement(ln, _A_NS + "solidFill")
    clr = etree.SubElement(fill, _A_NS + "srgbClr")
    clr.set("val", color)
    # reposition per schema order: lines first, before any fill element
    tcPr.remove(ln)
    idx = 0
    order = {t: i for i, t in enumerate(_TCPR_ORDER)}
    mine = order[which]
    for child in tcPr:
        t = child.tag.replace(_A_NS, "")
        if t in order and order[t] < mine:
            idx += 1
        elif t in order:
            break
        else:
            break
    tcPr.insert(idx, ln)


def _align_cell(cell_obj, center=True):
    from pptx.enum.text import PP_ALIGN
    from pptx.oxml.ns import qn
    cell_obj._tc.get_or_add_tcPr().set("anchor", "ctr")
    for para in cell_obj.text_frame.paragraphs:
        para.alignment = PP_ALIGN.CENTER if center else PP_ALIGN.LEFT


def _fmt_run(run, cfg, bold=None):
    run.font.name = cfg["font"]
    run.font.size = Pt(cfg["size"])
    run.font.bold = cfg.get("bold", False) if bold is None else bold
    run.font.color.rgb = RGBColor.from_string(cfg["color"])


def _set_cell(cell_obj, text, cfg, bold=None, fill=None, marker=None,
              margin_emu=12000, default_white=True):
    cell_obj.text = text
    para = cell_obj.text_frame.paragraphs[0]
    if not para.runs:
        para.add_run().text = ""
    for run in para.runs:
        _fmt_run(run, cfg, bold)
    if marker is not None:
        sup = para.add_run()
        sup.text = str(marker)
        _fmt_run(sup, cfg, bold)
        sup._r.get_or_add_rPr().set("baseline", "30000")
    if fill:
        cell_obj.fill.solid()
        cell_obj.fill.fore_color.rgb = RGBColor.from_string(fill)
    elif default_white:
        # owner rule 2026-09-03: the pasted table inherits PowerPoint's
        # default table style (green banding) which fights the blue
        # heatmap - every cell OUTSIDE a heatmap shade is painted WHITE
        # explicitly; only band rows keep their green
        cell_obj.fill.solid()
        cell_obj.fill.fore_color.rgb = RGBColor.from_string("FFFFFF")
    cell_obj.margin_top = Emu(margin_emu)
    cell_obj.margin_bottom = Emu(margin_emu)


def build_table_on_slide(slide, region_shape_name, style, claim, columns,
                         registry, numbers):
    """Construct the table; returns {address: rendered_text} for the
    payload/manifest. Refuses (ValueError) on capacity overflow with
    both numbers, per design s3."""
    style = {**DEFAULT_STYLE, **(style or {})}
    for k in ("band", "header", "data", "legend", "col_weights"):
        style[k] = {**DEFAULT_STYLE[k], **((style.get(k)) or {})} \
            if isinstance(DEFAULT_STYLE[k], dict) else style[k]

    region = next((sh for sh in slide.shapes
                   if sh.name == region_shape_name), None)
    if region is None:
        raise ValueError("no shape named %r on the slide - the layout "
                         "must carry the table region rectangle"
                         % region_shape_name)
    x, y, cx, cy = region.left, region.top, region.width, region.height
    region._element.getparent().remove(region._element)

    reserved = {"header", "legend", "row"}
    bad_keys = [r.key[0] for r in claim.rows if r.key[0] in reserved]
    if bad_keys:
        raise ValueError("row key(s) %s collide with reserved address "
                         "words %s" % (bad_keys, sorted(reserved)))
    groups = group_rows(claim)
    n_bands = sum(1 for label, _ in groups if label is not None)
    n_data = sum(len(rows) for _, rows in groups)
    foot_segments = []
    for col in columns:
        note = getattr(col, "display_note", None)
        if note:
            foot_segments.append("%s: %s" % (display_label(col), note))
    # scope_note is deliberately NOT rendered (owner 2026-09-03): it is
    # an internal evidence-boundary declaration - build report and
    # acceptance archive carry it, the client page does not
    foot_text = "; ".join(foot_segments)
    n_legend = 1 if foot_segments else 0
    for col in columns:
        stripped = (col.label or "") != (display_label(col) or "") \
            and display_label(col) != (col.label or col.key)
        if stripped and getattr(col, "display_note", None) is None:
            print("WARNING     column %r: header drops the label's "
                  "parenthetical (%r) and no display_note carries a "
                  "reader-facing qualifier - set display_note (text or "
                  "explicit \"\") in the spec" % (col.key, col.label))

    # column widths are needed BEFORE the height check: wrap estimates
    # depend on them
    n_cols = 1 + len(columns)
    weights = style["col_weights"]
    ws = [weights.get("entity_label", 1.2)] + [
        weights.get(col.domain, weights.get("default", 1))
        for col in columns]
    total_w = sum(ws)
    col_emu = [int(cx * w / total_w) for w in ws]

    # Rendered-height estimate (the 2026-09-02 footer incident: a built
    # table measured 980pt against a 405pt declaration - the declared
    # a:tr h is a MINIMUM and PowerPoint grows rows to fit wrapped
    # text). chars-per-line scales from the surveyed 10.32 cpl/inch at
    # 11pt; line height 1.2 x font size; cell side margins 91440 EMU
    # each, our top/bottom margins 18000 each.
    margin = style.get("cell_margin_emu", 12000)
    vpad = 2 * margin
    size = style["data"]["size"]
    # 1.5 = measured line pitch (2026-09-03: PowerPoint renders
    # ~1.53x font size per line at these sizes; the 1.2 model
    # under-declared the foot row and the table crossed the
    # footer separator by 1.4pt)
    from engine.text_metrics import cpl_inch as _cpl, line_emu as _le
    line_emu = _le(size)
    cpl_inch = _cpl(size)

    def est_lines(text, width_emu):
        usable_in = max((width_emu - 182880) / 914400.0, 0.2)
        cpl = max(int(usable_in * cpl_inch), 4)
        return max(1, -(-len(text) // cpl))

    tall = []
    hdr_size = style["header"]["size"]
    hdr_line = _le(hdr_size)
    hdr_cpl_inch = _cpl(hdr_size)
    est_header = style["header"]["row_height_emu"]
    for ci, col in enumerate(columns, start=1):
        text = display_label(col)
        usable_in = max((col_emu[ci] - 182880) / 914400.0, 0.2)
        lines = max(1, -(-len(text) // max(int(usable_in * hdr_cpl_inch), 4)))
        h = lines * hdr_line + vpad
        if h > est_header:
            est_header = h
            tall.append("header %s: ~%d chars wrap to ~%d lines"
                        % (col.key, len(text), lines))
    est_data = 0
    for row in claim.rows:
        ent = row.key[0]
        row_est = style["data"]["row_height_emu"]
        for ci, col in enumerate(columns, start=1):
            cell = row.cells.get(col.key)
            text, _cid, _m = render_cell_text(cell, col, registry)
            lines = est_lines(text, col_emu[ci])
            cell_h = lines * line_emu + vpad
            if cell_h > row_est:
                row_est = cell_h
                tall.append("%s.%s: ~%d chars wrap to ~%d lines in a "
                            "%d-EMU column - est. row %d EMU vs declared %d"
                            % (ent, col.key, len(text), lines, col_emu[ci],
                               cell_h, style["data"]["row_height_emu"]))
        est_data += row_est

    foot_h = 0
    if foot_segments:
        f_size = style["legend"]["size"]
        # cpl model verified by measurement (352 chars rendered 2 lines
        # across the full region); the miscalibration was line PITCH,
        # fixed above at 1.5x
        f_line = _le(f_size)
        f_cpl = max(int(max((cx - 182880) / 914400.0, 0.2)
                        * _cpl(f_size)), 4)
        f_lines = max(1, -(-len(foot_text) // f_cpl))
        foot_h = max(style["legend"]["row_height_emu"],
                     f_lines * f_line + vpad)
    need = (est_header
            + n_bands * style["band"]["row_height_emu"]
            + est_data
            + foot_h)
    if need > cy and tall:
        raise ValueError(
            "estimated RENDERED height %d EMU exceeds the region's %d EMU "
            "because these cells wrap beyond their rows (declared heights "
            "are minimums - PowerPoint grows rows):\n  %s\nShorten the "
            "text (a review act on the claim), drop the column, or enlarge "
            "the region - never a silent shrink or truncation"
            % (need, cy, "\n  ".join(tall)))
    if need > cy:
        cap = (cy - style["header"]["row_height_emu"]
               - n_bands * style["band"]["row_height_emu"]
               - n_legend * style["legend"]["row_height_emu"]) \
            // style["data"]["row_height_emu"]
        raise ValueError(
            "table needs %d data rows + %d bands + header%s = %d EMU, "
            "region holds %d EMU (%d data rows). Split the page, drop "
            "columns, or enlarge slot_table_region in the master - a "
            "human decision, never a silent shrink"
            % (n_data, n_bands, " + legend" if n_legend else "",
               need, cy, max(cap, 0)))

    print("table est. rendered height %d EMU of %d available (%.1f%%)"
          % (need, cy, 100.0 * need / cy))
    if n_cols * style["min_col_width_emu"] > cx:
        raise ValueError(
            "%d columns x min width %d EMU = %d EMU exceeds region "
            "width %d EMU - drop columns or widen the region"
            % (n_cols, style["min_col_width_emu"],
               n_cols * style["min_col_width_emu"], cx))

    n_rows = 1 + n_bands + n_data + n_legend
    gf = slide.shapes.add_table(n_rows, n_cols, x, y, cx, Emu(need))
    gf.name = "table_%s" % claim.spec_name
    tbl = gf.table
    tbl.first_row = False
    tbl.horz_banding = False

    for c, w_emu in zip(tbl.columns, col_emu):
        c.width = Emu(w_emu)

    basis_null = sum(
        1 for row in claim.rows for col in columns
        for cell in [row.cells.get(col.key)]
        if cell is not None and cell.kind == "reference"
        and getattr(registry.claims.get(
            (cell.ref or "").partition("@")[0]), "comparability_basis",
            None) is None)
    if basis_null:
        print("M1          %d reference cell(s) carry no comparability_"
              "basis - unannotated; the null rides to the frame-locker"
              % basis_null)

    payload = {}
    spec = claim.spec_name
    r = 0
    tbl.rows[r].height = Emu(style["header"]["row_height_emu"])
    _set_cell(tbl.cell(r, 0), "", style["header"], margin_emu=margin)
    _grid_h = style.get("grid") or {}
    if _grid_h:
        _cell_line(tbl.cell(r, 0), "lnR", _grid_h["w"], _grid_h["color"])
        _cell_line(tbl.cell(r, 0), "lnB", _grid_h["w"], _grid_h["color"])
    for ci, col in enumerate(columns, start=1):
        label = display_label(col)
        _set_cell(tbl.cell(r, ci), label, style["header"], margin_emu=margin)
        if _grid_h:
            if ci < n_cols - 1:
                _cell_line(tbl.cell(r, ci), "lnR", _grid_h["w"], _grid_h["color"])
            _cell_line(tbl.cell(r, ci), "lnB", _grid_h["w"], _grid_h["color"])
        _align_cell(tbl.cell(r, ci), center=True)
        payload["table:%s:header:%s" % (spec, col.key)] = label
    r += 1

    for band_label, rows in groups:
        if band_label is not None:
            tbl.rows[r].height = Emu(style["band"]["row_height_emu"])
            band_cell = tbl.cell(r, 0)
            band_cell.merge(tbl.cell(r, n_cols - 1))
            _set_cell(band_cell, band_label, style["band"],
                      fill=style["band"]["fill"], margin_emu=margin)
            payload["band:%s" % band_label] = band_label
            r += 1
        for row in rows:
            ent = row.key[0]
            tbl.rows[r].height = Emu(style["data"]["row_height_emu"])
            _set_cell(tbl.cell(r, 0), ent, style["data"],
                      bold=style["data"].get("first_col_bold", False),
                      margin_emu=margin)
            grid = style.get("grid") or {}
            if grid:
                _cell_line(tbl.cell(r, 0), "lnR", grid["w"], grid["color"])
                if r < n_rows - 1:
                    _cell_line(tbl.cell(r, 0), "lnB", grid["w"], grid["color"])
            _align_cell(tbl.cell(r, 0), center=False)
            payload["table:%s:row:%s" % (spec, ent)] = ent
            for ci, col in enumerate(columns, start=1):
                cell = row.cells.get(col.key)
                text, cid, mark = render_cell_text(cell, col, registry)
                marker = None
                if mark and cid:
                    target = registry.claims.get(cid)
                    src = getattr(target, "source", None)
                    marker = (numbers or {}).get(src)
                # ISO-list overflow rule (owner 2026-09-03; threshold
                # PROPOSED at two estimated lines, owner to ratify): a
                # list wider than the cell reverts to the number plus
                # ONE source marker
                if cell is not None and cell.kind == "reference" \
                        and not mark and text:
                    _lines_est = est_lines(text, col_emu[ci])
                    if _lines_est > 2:
                        _t2 = registry.claims[
                            (cell.ref or "").partition("@")[0]]
                        text = render_claim(_t2)
                        src2 = getattr(_t2, "source", None)
                        marker = (numbers or {}).get(src2)
                hm_fill, hm_white = heatmap_fill(cell, col, style, registry)
                tc_cell = tbl.cell(r, ci)
                _set_cell(tc_cell, text, style["data"],
                          marker=marker, margin_emu=margin, fill=hm_fill)
                if hm_white:
                    for para in tc_cell.text_frame.paragraphs:
                        for run in para.runs:
                            run.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)
                # inner grid (template width, theme colour): right border
                # except last column, bottom except last row - no outer
                grid = style.get("grid") or {}
                if grid:
                    if ci < n_cols - 1:
                        _cell_line(tc_cell, "lnR", grid["w"], grid["color"])
                    if r < n_rows - 1:
                        _cell_line(tc_cell, "lnB", grid["w"], grid["color"])
                _align_cell(tc_cell, center=True)
                payload["table:%s:%s:%s" % (spec, ent, col.key)] = \
                    text + (str(marker) if marker is not None else "")
            r += 1

    if foot_segments:
        tbl.rows[r].height = Emu(foot_h)
        legend_cell = tbl.cell(r, 0)
        legend_cell.merge(tbl.cell(r, n_cols - 1))
        _set_cell(legend_cell, foot_text, style["legend"], margin_emu=margin)
        payload["table:%s:legend" % spec] = foot_text

    return payload


def verify_cells_written(final_path, cell_payload):
    """Read the SAVED file back and assert every cell address carries its
    rendered text (owner rule 2026-09-03: file-changing operations are
    verified on the file, never on the output - the direct-run path has
    no downstream qa to catch a silent non-write)."""
    from engine.handfill import _slot_texts_from_pptx
    current = _slot_texts_from_pptx(final_path, set(cell_payload),
                                    table_expected=cell_payload)
    return ["%s: saved file reads %r, expected %r"
            % (k, str(current.get(k))[:60], v[:60])
            for k, v in cell_payload.items()
            if current.get(k) != v]


def table_reference_claims(claim, columns):
    """Referenced claim ids in reading order (row-major), for footnote
    numbering continuity across cells (design s5)."""
    out = []
    for row in claim.rows:
        for col in columns:
            cell = row.cells.get(col.key)
            if cell is not None and cell.kind == "reference":
                out.append((cell.ref or "").partition("@")[0])
    return out


# ---------------------------------------------------------------------------
# Content tables (owner ruling 2026-09-11, standalone path): a page_intent
# table unit becomes a NATIVE PowerPoint table whose geometry is computed
# from the content. Reuses the cell primitives above; the data_table
# semantics (typed registry columns, heatmap, ISO lists, bands) are not
# carried. Style values are theme colour names resolved through the
# slide's own theme (mapping data_table.table_style.content).
# ---------------------------------------------------------------------------

# the bullet of the three-column page (headed_columns column body prototype):
# hanging indent 171450 EMU, glyph U+2022 in Arial, colour tx2
BULLET_INDENT_EMU = 171450

# Axis header (owner order 2026-09-15): the header row of a native table
# replaced by an axis drawn above it. Geometry read off the reference deck
# "23032026 - DWDG - Robotisation- VF" (build/reference), pages 28 (dots),
# 47 (arrows) and 13 (gradient); every figure is EMU as measured there.
#   dots      p28: grey bar (bg1 at 85 percent) 199270 thick, one brand-green
#             dot 286719 x 262460 per column centred on the bar; the dot
#             centre sits 560933 under the column names; 277078 from the dot
#             bottom to the first row (the reference's tick marks above and
#             below each dot are not drawn)
#   arrows    p47: a thin line under the names, 76612 to the arrow blocks
#             (homePlate, 205563 high, 97.6 percent of the column, adj 36074,
#             gradient tx2 to accent2 at 6000000), 203848 to the first row;
#             the reference paints the last arrow solid accent1 to mark the
#             current wave, every arrow takes the gradient here
#   gradient  p13: a right triangle rotated 180 degrees, 344076 high, 20000
#             under the names and 177798 over the first row; gradient stops
#             bg2 at 22 percent, bg2 at 75 percent luminance at 58, accent1
#             at 86, linear 10800000 (the reference values)
AXIS_KINDS = ("dots", "arrows", "gradient")
AXIS = {
    "dots": {"names_to_dot_centre": 560933, "dot_w": 286719, "dot_h": 262460, "bar_h": 199270, "gap_below": 277078,
             # owner order 2026-09-16, read off VF p28: the row-label column is 1114750 EMU (regular weight), the
             # stage name may carry a second, regular line (dk1), and an optional gradient band sits under the last row
             "label_w": 1114750, "sub_role": "dk1",
             "band": {"above": 176020, "below": 244731,
                      "stops": [(0, "bg1", {"lumMod": 92000, "lumOff": 8000, "alpha": 57621}), (49000, "bg2", {}), (97000, "bg1", {})],
                      "ang": 5400000, "scaled": 1}},
    "arrows": {"line_w": 9525, "line_to_arrow": 76612, "arrow_h": 205563, "arrow_share": 0.976, "adj": 0.36074,
               "gap_below": 203848, "stops": [(0, "tx2", None), (100000, "accent2", None)], "ang": 6000000, "scaled": 0},
    "gradient": {"gap_above": 20000, "wedge_h": 344076, "gap_below": 177798,
                 "stops": [(22000, "bg2", None), (58000, "bg2", 75000), (86000, "accent1", None)], "ang": 10800000, "scaled": 1},
}


def axis_extra_emu(kind):
    """Height of the axis graphic and its gaps, under the column names."""
    a = AXIS[kind]
    if kind == "dots":
        return a["names_to_dot_centre"] + a["dot_h"] // 2 + a["gap_below"]
    if kind == "arrows":
        return a["line_to_arrow"] + a["arrow_h"] + a["gap_below"]
    return a["gap_above"] + a["wedge_h"] + a["gap_below"]


def _bullet_paragraph(para):
    from lxml import etree
    A = "{http://schemas.openxmlformats.org/drawingml/2006/main}"
    pPr = para._p.get_or_add_pPr()
    for tag in ("buClr", "buSzPct", "buFont", "buChar", "buNone", "buAutoNum"):
        for el in pPr.findall(A + tag):
            pPr.remove(el)
    pPr.set("marL", str(BULLET_INDENT_EMU))
    pPr.set("indent", str(-BULLET_INDENT_EMU))
    clr = etree.SubElement(pPr, A + "buClr"); etree.SubElement(clr, A + "schemeClr").set("val", "tx2")
    etree.SubElement(pPr, A + "buSzPct").set("val", "100000")
    etree.SubElement(pPr, A + "buFont").set("typeface", "Arial")
    etree.SubElement(pPr, A + "buChar").set("char", "\u2022")
    # schema order: bullet elements before tabLst/defRPr/extLst
    tail = [el for tag in ("tabLst", "defRPr", "extLst") for el in pPr.findall(A + tag)]
    for el in tail:
        pPr.remove(el); pPr.append(el)


CONTENT_STYLE = {
    "font": "Arial",
    "header": {"fill": "emphasis1", "color": "bg1", "bold": True, "align": "center"},
    "corner": {"fill": "bg1"},
    "label": {"color": "dk1", "bold": True},
    "data": {"color": "dk1", "bold": False},
    "shade": {"fill": "lt2"},
    "highlight": {"line": "emphasis1", "w": 19050, "label_fill": "emphasis1", "label_color": "bg1"},
    "borders": "none",
    "top_emu": 1436085,
    "cell_margin_emu": 36000,
    "side_margin_emu": 91440,
    "label_col_max_share": 0.35,
    "min_col_width_emu": 900000,
}


# cross-column span bars (reference page 13) and the aside card (reference
# page 47), owner order 2026-09-15; every figure read off the reference deck.
# The mapping (data_table table_style.content.span / .aside) declares the
# same values so the brand gate sees them as declarations.
CONTENT_STYLE.setdefault("span", {"fill": "emphasis2", "alpha": 23137, "line": "emphasis2", "dash": "dash",
                                  "h_emu": 344076, "color": "emphasis2", "pad_emu": 36000})
CONTENT_STYLE.setdefault("aside", {"width_emu": 1850554, "gutter_emu": 496620, "pad_emu": 36000, "fill": "bg1",
                                   "head_color": "emphasis1", "body_color": "dk1",
                                   "shadow": {"blur": 50800, "dist": 59227, "dir": 5400000, "color": "000000", "alpha": 43137}})
CONTENT_STYLE.setdefault("rating", {"strong": "emphasis1", "partial": "emphasis3", "none": "bg1", "none_brightness": -0.05,
                                    "swatch_w_emu": 140487, "swatch_h_emu": 128012, "swatch_gap_emu": 43225,
                                    "item_gap_emu": 300000, "legend_pt": 11, "col_w_emu": 980712})


def content_style(style):
    """mapping table_style.content merged over the defaults, sections deep."""
    out = {k: (dict(v) if isinstance(v, dict) else v) for k, v in CONTENT_STYLE.items()}
    for k, v in (style or {}).items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k].update(v)
        else:
            out[k] = v
    return out


# theme roles the pipeline may name; tx/bg are the clrMap aliases of dk/lt
THEME_ROLES = ("tx1", "tx2", "bg1", "bg2", "dk1", "dk2", "lt1", "lt2",
               "accent1", "accent2", "accent3", "accent4", "accent5", "accent6")
_ALIAS = {"tx1": "dk1", "tx2": "dk2", "bg1": "lt1", "bg2": "lt2"}
DEFAULT_EMPHASIS_ORDER = ["tx2", "accent1", "accent5", "accent4", "accent2", "accent3", "accent6"]


def emphasis_order(mapping_doc=None):
    """The brand's emphasis colour order (mapping.yaml emphasis_order, owner ruling 2026-09-14)."""
    if mapping_doc is None:
        import yaml
        from pathlib import Path as _P
        mapping_doc = yaml.safe_load((_P(__file__).resolve().parents[1] / "brand/dwdg/mapping.yaml").read_text(encoding="utf-8"))
    order = list(mapping_doc.get("emphasis_order") or DEFAULT_EMPHASIS_ORDER)
    bad = [r for r in order if r not in THEME_ROLES]
    if bad:
        raise ValueError("emphasis_order carries non-theme entries %s" % bad)
    return order


def resolve_role(value, order=None):
    """'emphasisN' -> the N-th role of the emphasis order; a theme role or a
    hex passes through.

    A brand-exception lookup lived here for one day (2026-10-05): the theme
    carries no red, so a warning colour was named in the mapping and resolved
    to its hex. The owner saw the red on a real deck and refused it; the
    negative rating scale ends on the template grey instead, which is a theme
    role like every other colour in this pipeline. The lookup is gone with
    it - every colour is a theme reference again.
    """
    v = str(value)
    if v.startswith("emphasis") and v[8:].isdigit():
        order = order or emphasis_order()
        n = int(v[8:])
        if not 1 <= n <= len(order):
            raise ValueError("%s: the emphasis order has %d entries" % (v, len(order)))
        return order[n - 1]
    return v


def theme_enum(role):
    """A theme role -> python-pptx MSO_THEME_COLOR (writes a schemeClr)."""
    from pptx.enum.dml import MSO_THEME_COLOR as M
    table = {"tx1": M.TEXT_1, "tx2": M.TEXT_2, "bg1": M.BACKGROUND_1, "bg2": M.BACKGROUND_2,
             "dk1": M.DARK_1, "dk2": M.DARK_2, "lt1": M.LIGHT_1, "lt2": M.LIGHT_2,
             "accent1": M.ACCENT_1, "accent2": M.ACCENT_2, "accent3": M.ACCENT_3,
             "accent4": M.ACCENT_4, "accent5": M.ACCENT_5, "accent6": M.ACCENT_6}
    if role not in table:
        raise ValueError("colour %r is not a theme role; accepted: %s (no hex values)" % (role, ", ".join(THEME_ROLES)))
    return table[role]


def _resolve_color(value, scheme, order=None):
    """A theme colour name (tx2, accent1, lt2, ...) or emphasisN resolves to
    hex through the slide's theme; a six-digit hex passes through."""
    if value is None:
        return None
    v = resolve_role(value, order)
    v = _ALIAS.get(v, v)
    if v in (scheme or {}):
        return scheme[v].upper()
    if len(v) == 6 and all(c in "0123456789abcdefABCDEF" for c in v):
        return v.upper()
    raise ValueError("table colour %r is neither a theme colour name nor a hex value" % value)


def _fill_cell(cell_obj, value, order=None):
    """Cell fill as a THEME reference when the value is a role (schemeClr,
    conformant by definition), hex otherwise."""
    from pptx.dml.color import RGBColor
    role = resolve_role(value, order)
    cell_obj.fill.solid()
    if role in THEME_ROLES:
        cell_obj.fill.fore_color.theme_color = theme_enum(role)
    else:
        cell_obj.fill.fore_color.rgb = RGBColor.from_string(str(role).upper())


def _cell_no_lines(cell_obj):
    """All four borders off (a:noFill), first in tcPr in lnL lnR lnT lnB order."""
    from lxml import etree
    tcPr = cell_obj._tc.get_or_add_tcPr()
    for which in ("lnL", "lnR", "lnT", "lnB"):
        old = tcPr.find(_A_NS + which)
        if old is not None:
            tcPr.remove(old)
    for i, which in enumerate(("lnL", "lnR", "lnT", "lnB")):
        ln = etree.Element(_A_NS + which)
        etree.SubElement(ln, _A_NS + "noFill")
        tcPr.insert(i, ln)


def _cell_outer_off(cell_obj, off):
    """Force the named edges to noFill and leave the others as they are
    (owner order 2026-09-17: a native table never carries an outer frame,
    whatever the table style would paint there). `off` is a subset of
    lnL lnR lnT lnB; the four elements keep their schema order at the head
    of tcPr. Edges that are neither named nor already present stay absent,
    so this pass moves the outer frame only."""
    from lxml import etree
    tcPr = cell_obj._tc.get_or_add_tcPr()
    present = {}
    for which in ("lnL", "lnR", "lnT", "lnB"):
        el = tcPr.find(_A_NS + which)
        if el is not None:
            present[which] = el
            tcPr.remove(el)
    ordered = []
    for which in ("lnL", "lnR", "lnT", "lnB"):
        if which in off:
            ln = etree.Element(_A_NS + which)
            etree.SubElement(ln, _A_NS + "noFill")
            ordered.append(ln)
        elif which in present:
            ordered.append(present[which])
    for i, ln in enumerate(ordered):
        tcPr.insert(i, ln)


def table_outer_frame_off(tbl, n_rows, n_cols):
    """Every boundary cell loses its outward-facing border. Returns the
    number of edges written."""
    n = 0
    for r in range(n_rows):
        for c in range(n_cols):
            off = set()
            if c == 0:
                off.add("lnL")
            if c == n_cols - 1:
                off.add("lnR")
            if r == 0:
                off.add("lnT")
            if r == n_rows - 1:
                off.add("lnB")
            if off:
                _cell_outer_off(tbl.cell(r, c), off)
                n += len(off)
    return n


def _cell_inner_lines(cell_obj, right, bottom, w, role):
    """Inner edges only (owner order 2026-09-16, Esther's review): the right
    and bottom borders carry a solid theme-colour line of width w when the
    cell has a neighbour on that side; left, top and the outer edges stay
    off, so the frame stays empty and filled cells read as cards."""
    from lxml import etree
    tcPr = cell_obj._tc.get_or_add_tcPr()
    for which in ("lnL", "lnR", "lnT", "lnB"):
        old = tcPr.find(_A_NS + which)
        if old is not None:
            tcPr.remove(old)
    for i, which in enumerate(("lnL", "lnR", "lnT", "lnB")):
        ln = etree.Element(_A_NS + which)
        on = (which == "lnR" and right) or (which == "lnB" and bottom)
        if on:
            ln.set("w", str(int(w))); ln.set("cap", "flat")
            fill = etree.SubElement(ln, _A_NS + "solidFill")
            etree.SubElement(fill, _A_NS + "schemeClr").set("val", role)
        else:
            etree.SubElement(ln, _A_NS + "noFill")
        tcPr.insert(i, ln)


RATING_LEVELS = ("strong", "partial", "none")
_RATING_WORDS = {"strong": "strong", "partial": "partial", "none": "none", "2": "strong", "1": "partial", "0": "none"}


RATING_POLARITIES = ("positive", "negative")
NEGATIVE_LEGEND = {"strong": "High", "partial": "Moderate", "none": "Low"}


def column_polarity(table, ci=None):
    """The rating direction of leaf column ci: the column's own when it
    names one, else the table's, else positive (owner order 2026-10-05).

    The four-opportunities page of battery_wp_v2 is why: a high Value is
    good and a high Difficulty is bad, in one table, so the direction
    belongs to the column and the table only sets the default.
    """
    pol = (table or {}).get("col_polarity") or []
    if ci is not None and ci < len(pol) and pol[ci]:
        return str(pol[ci])
    return str((table or {}).get("polarity") or "positive")


def rating_columns(table):
    """The leaf columns that carry at least one rating cell, in order."""
    cells = (table or {}).get("cells") or []
    n = len((table or {}).get("col_labels") or [])
    return [ci for ci in range(n)
            if any(rating_of(row[ci]) is not None for row in cells if ci < len(row))]


def legend_groups(table):
    """[(column names or None, polarity)] - one entry per rating direction
    present, in column order. One direction gives one unlabelled group, the
    legend as it always was; two give a labelled group each, because the
    same colour then means different things in different columns."""
    cols = rating_columns(table)
    labels = [str(x) for x in (table or {}).get("col_labels") or []]
    seen = []
    for ci in cols:
        pol = column_polarity(table, ci)
        hit = next((g for g in seen if g[1] == pol), None)
        if hit:
            hit[0].append(labels[ci] if ci < len(labels) else "")
        else:
            seen.append(([labels[ci] if ci < len(labels) else ""], pol))
    if len(seen) <= 1:
        return [(None, seen[0][1] if seen else column_polarity(table))]
    return [(" and ".join(n for n in names if n), pol) for names, pol in seen]


def rating_scale(style_content, table, ci=None):
    """The rating colours for this table, by polarity (owner order
    2026-10-05).

    The three levels used to be one fixed ramp: strong = the brand green.
    On a risk register that reads "a lot of green, so this is going well"
    while the green cells are the high risks. A table may now declare
    polarity: negative, and `strong` takes the template grey (accent6) the
    mapping names for that case, while none takes the brand green; partial is
    untouched, so the two ramps differ in the cells that carry the judgement.
    It was a red for one day (2026-10-05) and the owner refused it on a real
    deck; there is no red anywhere in this pipeline.

    The role name comes from the mapping, never a hex value here.
    """
    rs = dict(style_content["rating"])
    if column_polarity(table, ci) == "negative":
        neg = (rs.get("negative") or {})
        for lvl, role in neg.items():
            rs[lvl] = role
    return rs


def rating_legend_labels(table, ci=None):
    """The legend words: the page's own if it gives them, else Strong /
    Partial / None, or High / Moderate / Low on a negative scale."""
    base = dict({"strong": "Strong", "partial": "Partial", "none": "None"})
    if column_polarity(table, ci) == "negative":
        base = dict(NEGATIVE_LEGEND)
    base.update({k: v for k, v in (table.get("rating_labels") or {}).items() if str(v or "").strip()})
    return base


def rating_of(cell):
    """The rating level a page_intent cell value stands for, or None: the
    words strong / partial / none (any case) or the numbers 2 / 1 / 0
    (owner ruling 2026-09-14), and the spec form {"rating": level}."""
    if isinstance(cell, dict):
        lvl = str(cell.get("rating") or "").lower()
        return lvl if lvl in RATING_LEVELS else None
    if isinstance(cell, bool):
        return None
    if isinstance(cell, int):
        return _RATING_WORDS.get(str(cell))
    if isinstance(cell, str):
        return _RATING_WORDS.get(cell.strip().lower())
    return None


# PIL measures the font, PowerPoint lays the text out: the two agree to a
# fraction of a percent (kerning, rounding), and a tie must not be what
# decides whether a word is split. The fit test and the column sizing both
# keep this margin, so they stay consistent (owner order 2026-09-17).
WORD_FIT_SAFETY = 1.015


def _word_width_emu(text, size_pt, bold=False):
    """Measured width of one unbreakable piece plus the safety margin, or
    None when the brand font cannot be read (engine/text_metrics)."""
    from engine.text_metrics import text_width_emu
    w = text_width_emu(text, size_pt, bold)
    return None if w is None else int(-(-w * 1015 // 1000))


def _break_chunks(word):
    """A word split at its break opportunities: a hyphen or a slash ends a
    chunk and stays with it. Everything else is unbreakable."""
    return [c for c in re.split(r"(?<=[-/\u2013\u2014])", str(word)) if c]


def _fragments(cell):
    if cell is None or rating_of(cell) is not None and isinstance(cell, dict):
        return []
    if isinstance(cell, str):
        return [cell] if cell.strip() else []
    if isinstance(cell, dict):
        return []
    return [str(x) for x in cell if str(x).strip()]


def header_groups(table):
    """(leaves, groups): the leaf column labels and the upper header layer
    as [(label or None, span), ...] covering the leaves in order. A plain
    col_labels list has no upper layer (groups all unlabelled)."""
    leaves = [str(x) for x in table["col_labels"]]
    groups = table.get("col_groups") or [{"label": None, "span": 1} for _ in leaves]
    out = [((g.get("label") or None) if isinstance(g, dict) else None, int(g.get("span", 1)) if isinstance(g, dict) else 1) for g in groups]
    if sum(sp for _, sp in out) != len(leaves):
        raise ValueError("col_groups cover %d column(s), the table has %d" % (sum(sp for _, sp in out), len(leaves)))
    return leaves, out


def table_has_ratings(table):
    return any(rating_of(c) is not None for row in table.get("cells") or [] for c in row)


def rating_levels_present(table):
    return [lvl for lvl in RATING_LEVELS if any(rating_of(c) == lvl for row in table.get("cells") or [] for c in row)]


# PowerPoint renders a table row slightly taller than the height we declare,
# and it writes the grown frame back the first time it saves the file. Measured
# 2026-09-22 on three delivered pages: battery_wp_part4_5 slide 9 (4 grid rows)
# grew 60960 EMU, slide 10 (8 rows) 106680, wp_part2 slide 16 (8 rows) 106680 -
# every one an exact multiple of 15240 EMU (1.2pt), at most one per grid row.
# The planner used to share every leftover EMU out so the table's bottom edge
# landed ON the body bottom, which left nothing for that growth: the three
# pages above ended 60960 to 106680 EMU past the footer band. The fill now
# stops one growth allowance short, and the same allowance is taken off the
# height the fit test may use, so a table that needs it drops a size or raises
# its top instead of crossing the line.
ROW_RENDER_GROWTH_EMU = 15240


def render_growth_allowance(n_grid_rows):
    """What to keep free under a table of n_grid_rows so PowerPoint's own
    render cannot push it past the body bottom."""
    return int(max(0, n_grid_rows) * ROW_RENDER_GROWTH_EMU)


def plan_content_table(table, style, size, cx, cy):
    """Geometry from content at font size `size` (pt) inside a cx by cy EMU
    region. Returns a dict: col_emu, header_h, row_h (final, leftover
    shared out so the table's bottom edge lands on the region's), need
    (content-driven height before the share-out), fits, tallest (the
    cells that set each row's height)."""
    from engine.text_metrics import cpl_inch as _cpl, line_emu as _le
    st = content_style(style)
    side = 2 * st["side_margin_emu"]
    vpad = 2 * st["cell_margin_emu"]
    line = _le(size)
    cpl_in = _cpl(size)
    col_labels, groups = header_groups(table)
    row_labels = list(table["row_labels"])
    # an aside card on the right (owner order 2026-09-15, reference page 47)
    # takes its width and a gutter off the table region before the columns
    # are shared out
    aside = table.get("aside") or None
    cx_full = cx
    if aside:
        cx = cx - int(st["aside"]["width_emu"]) - int(st["aside"]["gutter_emu"])
    numbered = bool(table.get("numbered"))
    headers = [("%d. %s" % (i + 1, h)) if numbered else h for i, h in enumerate(col_labels)]
    n_cols = 1 + len(col_labels)
    has_groups = any(lbl for lbl, _ in groups)
    has_ratings = table_has_ratings(table)
    # label column: wide enough for the longest label on one line, bounded
    label_texts = [table.get("row_header") or ""] + row_labels
    longest = max(len(t) for t in label_texts) if label_texts else 0

    def _w_for_chars(nchars):
        """The narrowest column width whose own line model holds nchars.
        Sizing with the plain division and then measuring with int() lost a
        character to double truncation, and the no-split rule then refused a
        label the column had just been sized for (2026-09-17)."""
        w = int(nchars / cpl_in * 914400) + side
        while max(int(max((w - side) / 914400.0, 0.2) * cpl_in), 4) < nchars:
            w += 9144  # 0.01 in
        return w

    label_w = _w_for_chars(longest) if longest else st["min_col_width_emu"]
    # ... and never narrower than the widest single WORD, measured on the
    # brand font (2026-09-17). A multi-word label wraps, so the character
    # estimate above still sets the column for it and no existing table
    # moves; a label that is ONE wide word ("Hungary" in bold) was being
    # sized by a mean character count and PowerPoint broke it ("Hungar y").
    _label_bold_w = bool(st["label"].get("bold", True)) and table.get("axis") != "dots"
    _words = [w for t in label_texts for w in str(t).split()]
    _measured = [_word_width_emu(w, size, _label_bold_w) for w in _words]
    if _measured and all(m is not None for m in _measured):
        label_w = max(label_w, max(_measured) + side)
    label_w = max(st["min_col_width_emu"], min(label_w, int(cx * st["label_col_max_share"])))
    if table.get("axis") == "dots":
        # owner order 2026-09-16 (VF p28): a fixed narrow label column; the freed width goes to the data columns
        label_w = min(int(AXIS["dots"]["label_w"]), cx // 2)
    # a column whose every cell is a rating takes the reference page's column
    # pitch (page 24: 980712 EMU) when the equal share would be wider; text
    # columns share what is left (owner ruling 2026-09-14)
    rating_cols = [ci for ci in range(len(col_labels))
                   if row_labels and all(rating_of(table["cells"][ri][ci] if ci < len(table["cells"][ri]) else "") is not None
                                          for ri in range(len(row_labels)))]
    text_cols = [ci for ci in range(len(col_labels)) if ci not in rating_cols]
    rest = (cx - label_w) // max(1, len(col_labels))
    widths = [rest] * len(col_labels)
    _hdr_bold_w = bool(st["header"].get("bold", True))
    _subs_for_w = [str(x or "") for x in (table.get("col_subs") or [])]

    _hdr_word_need = {}   # rating column -> (word, EMU it needs with the safety margin)

    def _widest_header_word(ci):
        """The widest single word of this column's header, measured on the
        brand font (owner order 2026-10-05). The reference pitch was applied
        to a rating column whatever its header said, so bold "Likelihood"
        printed as "Likelihoo / d": the character model allows about two
        characters more than the font does on a capitalised bold word, which
        is the same gap that split "Hungary" in a row label on 2026-09-17.
        A word is never split, so the column is at least as wide as its
        widest word plus the side margins and the measuring safety margin."""
        words = str(headers[ci]).split()
        if ci < len(_subs_for_w) and _subs_for_w[ci]:
            words += str(_subs_for_w[ci]).split()
        best, best_word = 0, ""
        for w in words:
            for chunk in _break_chunks(w):
                m = _word_width_emu(chunk, size, _hdr_bold_w)
                if m is None:
                    return None          # no font to measure: the old estimate stands
                if int(m * WORD_FIT_SAFETY) > best:
                    best, best_word = int(m * WORD_FIT_SAFETY), chunk
        if best:
            _hdr_word_need[ci] = (best_word, best + side)
        return (best + side) if best else 0

    if rating_cols and text_cols:
        # the reference pitch (page 24: 980712 EMU), widened for a rating
        # column whose header carries a word the pitch cannot hold
        rw_ref = min(rest, int(st["rating"].get("col_w_emu", 980712)))
        rating_w = {}
        for ci in rating_cols:
            need_w = _widest_header_word(ci)
            rating_w[ci] = max(rw_ref, need_w or 0)
        for ci in rating_cols:
            widths[ci] = rating_w[ci]
        share = (cx - label_w - sum(rating_w.values())) // len(text_cols)
        for ci in text_cols:
            widths[ci] = share
        rest = min(widths)
        _widened = {ci: rating_w[ci] for ci in rating_cols if rating_w[ci] > rw_ref}
        if _widened and share < int(st["min_col_width_emu"]):
            # the widening starved the text columns: name the word that did
            # it, not the columns it squeezed (owner order 2026-10-05)
            _worst = max(_widened, key=lambda c: _widened[c])
            _w_word, _w_need = _hdr_word_need.get(_worst, ("", _widened[_worst]))
            _starve_note = ("the header word %r needs %d EMU and a word is never split; widening its column to hold it "
                            "leaves the other column(s) %d EMU, under the %d EMU minimum column width"
                            % (_w_word, _w_need, share, int(st["min_col_width_emu"])))
        else:
            _starve_note = None
        if _widened:
            too_narrow_note = ("rating column(s) %s widened from the reference pitch %d EMU to %s so the header word "
                               "is not split; the text columns share what is left (%d EMU each)"
                               % (", ".join(str(c + 1) for c in sorted(_widened)), rw_ref,
                                  ", ".join(str(v) for _c, v in sorted(_widened.items())), share))
        else:
            too_narrow_note = None
    else:
        too_narrow_note = None
        _starve_note = None
    col_emu = [label_w] + widths
    col_emu[-1] += cx - sum(col_emu)  # rounding remainder to the last column

    bullets = table.get("bullets", True)

    def lines_in(text, width, bullet=False):
        usable_in = max((width - side - (BULLET_INDENT_EMU if bullet else 0)) / 914400.0, 0.2)
        cpl = max(int(usable_in * cpl_in), 4)
        return max(1, -(-len(text) // cpl))

    too_narrow = []

    def header_lines_in(text, width, where=None, bold=False, measured=False):
        """Cells wrap at word boundaries (measured 2026-09-14 on the
        six-column rating matrix: 'Inaccessible environments' in a 980712 EMU
        column took four lines, the character count said three, and every row
        below drifted). A greedy word wrap counts what PowerPoint does.

        A WORD IS NEVER SPLIT (owner order 2026-09-17, after 'Hungary' printed
        as 'Hungar y' in a narrow column): a word that does not fit takes a
        line of its own and the column is recorded as too narrow, which makes
        the plan not fit, so the size drops and, at 11pt, the page is refused
        naming the word."""
        usable_in = max((width - side) / 914400.0, 0.2)
        usable_emu = max(width - side, int(0.2 * 914400))
        cpl = max(int(usable_in * cpl_in), 4)
        # measured: the LINE is counted on the font too, not only the
        # no-split test (owner order 2026-10-06). The mean character model
        # decides a line by a character count, which runs up to a tenth out
        # either way on real cell text, and the cells it over-filled printed
        # a row taller than the plan.
        space = _word_width_emu(" ", size, bold) if measured else None
        lines, cur = 0, 0
        for word in str(text).split():
            # a hyphen or a slash is a break opportunity, as in PowerPoint:
            # "Trade-off" may wrap as "Trade-" and "off"; what may never be
            # split is the piece between them
            for j, chunk in enumerate(_break_chunks(word)):
                n = len(chunk)
                sep = 1 if (cur and j == 0) else 0
                # does this piece fit? The font decides when it can be read
                # (the mean character model cannot call a 0.6 percent margin:
                # bold "Hungary" is 0.789 in against a 0.784 in column and
                # the model said 8 characters fit). No font, no measurement:
                # the character model stands, as before.
                w_emu = _word_width_emu(chunk, size, bold) if measured else None
                too_wide = (w_emu > usable_emu) if w_emu is not None else (n > cpl)
                if too_wide:
                    # the piece goes on a line of its own and still overflows,
                    # so the column is too narrow at this size
                    if cur:
                        lines += 1
                    lines += 1
                    cur = 0
                    too_narrow.append((str(word), cpl, where, w_emu, usable_emu))
                    continue
                # the running line is kept in the unit the fit test uses:
                # EMU when the font could be read, characters otherwise
                if space is not None and w_emu is not None:
                    step, cap, gap = w_emu, usable_emu, (space if sep else 0)
                else:
                    step, cap, gap = n, cpl, sep
                if cur and cur + gap + step > cap:
                    lines += 1; cur = step
                else:
                    cur = cur + gap + step if cur else step
        return max(1, lines + (1 if cur else 0))

    col_subs = [str(x or "") for x in (table.get("col_subs") or [])]
    _hdr_bold = bool(st["header"].get("bold", True))
    # the header is measured on the real font, like the row labels since
    # 2026-09-17 (owner order 2026-10-05): the character model let bold
    # "Likelihood" and "Outside Morocco's control" through columns that the
    # font cannot hold, and PowerPoint split them mid-word
    header_lines = max([header_lines_in(h, col_emu[i + 1], "column %d header" % (i + 1), bold=_hdr_bold, measured=True)
                        + (header_lines_in(col_subs[i], col_emu[i + 1], "column %d sub-header" % (i + 1), bold=_hdr_bold, measured=True)
                           if i < len(col_subs) and col_subs[i] else 0)
                        for i, h in enumerate(headers)]
                       + [header_lines_in(table.get("row_header") or "", col_emu[0], "the row header", bold=_hdr_bold, measured=True)])
    header_rows = []
    if has_groups:
        # upper layer: each group label over the width of its columns
        gl, c0 = 1, 1
        for lbl, span in groups:
            if lbl:
                gl = max(gl, header_lines_in(lbl, sum(col_emu[c0:c0 + span]), "group header %r" % lbl, bold=_hdr_bold))
            c0 += span
        header_rows.append(gl * line + vpad)
    header_rows.append(header_lines * line + vpad)
    header_h = sum(header_rows)
    axis = table.get("axis")
    axis_h = 0
    if axis:
        if any(col_subs) and axis != "dots":
            raise ValueError("a second line on the column names (col_labels {label, sub}) goes with axis: dots only")
        # owner order 2026-09-15: the header row is drawn as an axis above the
        # table; the column names keep their measured line count, the table
        # itself starts with the first data row
        if axis not in AXIS_KINDS:
            raise ValueError("axis must be one of %s, got %r" % (", ".join(AXIS_KINDS), axis))
        if has_groups:
            raise ValueError("axis and a two-layer header (col_labels groups) exclude each other")
        axis_h = header_lines * line + vpad + axis_extra_emu(axis)
        header_rows, header_h = [], 0
    cy_table = cy - axis_h
    legend_h = (_le(st["rating"]["legend_pt"]) + vpad) if has_ratings else 0
    rows_h, tallest = [], []
    _cell_bold = bool(st["data"].get("bold", False))
    for ri, label in enumerate(row_labels):
        _label_bold = bool(st["label"].get("bold", True)) and table.get("axis") != "dots"
        best = (header_lines_in(label, col_emu[0], "row label %r" % label, bold=_label_bold, measured=True),
                "row label %r" % label)
        for ci in range(len(col_labels)):
            cell = table["cells"][ri][ci] if ci < len(table["cells"][ri]) else ""
            if rating_of(cell) is not None:
                n = 1  # a colour block: one line of height at least
            else:
                frags = _fragments(cell)
                # word wrap per fragment (2026-09-15: the character count said
                # 5 / 5 / 7 / 4 lines on the Morocco table page, PowerPoint
                # set 4 / 4 / 4 / 4 - the per-fragment ceiling over-counted)
                n = sum(header_lines_in(f, col_emu[ci + 1] - (BULLET_INDENT_EMU if bullets else 0),
                                        "row %d column %d" % (ri + 1, ci + 1),
                                        bold=_cell_bold, measured=True) for f in frags)
            if n > best[0]:
                best = (n, "row %d column %d (%d point(s), ~%d line(s))" % (ri + 1, ci + 1, len(_fragments(cell)), n))
        rows_h.append(best[0] * line + vpad)
        tallest.append(best[1])
    # cross-column span bars (owner order 2026-09-15, reference page 13): each
    # span is a row of its own, one line high under the data-row rule, placed
    # after the data row `after` (default: after the last row), in the order given
    spans = list(table.get("spans") or [])
    n_data = len(row_labels)
    for sp in spans:
        f, t = int(sp["from"]), int(sp["to"])
        if not (1 <= f <= t <= len(col_labels)):
            raise ValueError("span %r: from %d to %d is outside the %d data column(s) or reversed" % (sp.get("label"), f, t, len(col_labels)))
    rows = []          # ("data", i) | ("span", j) in grid order
    rows_seq, tallest_seq = [], []
    for ri in range(n_data):
        rows.append(("data", ri)); rows_seq.append(rows_h[ri]); tallest_seq.append(tallest[ri])
        for si, sp in enumerate(spans):
            after = min(max(int(sp.get("after") or n_data), 1), n_data)
            if after == ri + 1:
                rows.append(("span", si)); rows_seq.append(line + vpad); tallest_seq.append("span %r (one line)" % sp["label"])
    tallest = tallest_seq + [t for t in tallest[n_data:]]
    rows_h = rows_seq
    need = header_h + legend_h + sum(rows_h)
    # the band the table may actually occupy: what is left after the render
    # allowance (owner order 2026-09-22 - the table's bottom edge is never
    # past the body bottom, on the page as PowerPoint draws it)
    growth = render_growth_allowance(len(header_rows) + (1 if legend_h else 0) + len(rows_h))
    cy_usable = cy_table - growth
    fits = need <= cy_usable
    if too_narrow:
        # a word wider than its column (owner order 2026-09-17): never split.
        # The size drops; at the floor the page is refused with the word named.
        fits = False
        seen = []
        for word, cpl, where, measured, usable_emu in too_narrow:
            key = (word, where)
            if key in seen:
                continue
            seen.append(key)
            how = ("it prints %d EMU wide, the column holds %d" % (measured, usable_emu)) if measured is not None \
                else ("the column holds about %d characters" % cpl)
            tallest.append("the word %r does not fit %s at %dpt (%s); a word is never split"
                           % (word, where or "its column", size, how))
    if rest < st["min_col_width_emu"]:
        fits = False
        tallest.append("%d data column(s) leave %d EMU each, under the %d EMU minimum column width"
                       % (len(col_labels), rest, st["min_col_width_emu"]))
    # the aside card: head (one line) plus the body lines must fit the card,
    # which runs from the region top (the axis top when there is one) to the
    # table bottom
    aside_plan = None
    if aside:
        a = st["aside"]
        inner_w = int(a["width_emu"]) - 2 * int(a["pad_emu"])
        items = list(aside.get("items") or [])
        bullet = str(aside.get("form") or "paragraph") == "bullets"
        body_lines = sum(header_lines_in(it, inner_w + side - (BULLET_INDENT_EMU if bullet else 0)) for it in items)
        head_lines = header_lines_in(aside.get("head") or "", inner_w + side)
        a_need = 2 * int(a["pad_emu"]) + head_lines * line + vpad + body_lines * line
        aside_plan = {"width": int(a["width_emu"]), "gutter": int(a["gutter_emu"]), "need": a_need, "body_lines": body_lines,
                      "head_lines": head_lines, "bullet": bullet, "items": items, "head": aside.get("head") or ""}
        if a_need > cy:
            fits = False
            tallest.append("the aside needs %d EMU (%d body line(s)), the card holds %d" % (a_need, body_lines, cy))
    if _starve_note:
        fits = False
        tallest.insert(0, _starve_note)
    if too_narrow_note:
        tallest.append(too_narrow_note)
    row_h = list(rows_h)
    if fits and rows_h:
        extra = (cy_usable - need) // len(rows_h)
        row_h = [h + extra for h in rows_h]
        row_h[-1] += cy_usable - header_h - legend_h - sum(row_h)
    return {"growth_allowance": growth, "cy_usable": cy_usable,
            "col_emu": col_emu, "header_h": header_h, "header_rows": header_rows, "legend_h": legend_h,
            "groups": groups, "row_h": row_h, "rows_h_content": rows_h, "rows": rows, "spans": spans,
            "need": need, "fits": fits, "tallest": tallest, "col_subs": col_subs, "headers": headers, "size": size,
            "axis": axis, "axis_h": axis_h, "names_h": (header_lines * line + vpad) if axis else 0,
            "cx_table": cx, "cx_full": cx_full, "aside": aside_plan}


def _shadow(shape, cfg):
    """The reference card's outer shadow (page 47), as an effectLst on spPr."""
    from lxml import etree
    A = "{http://schemas.openxmlformats.org/drawingml/2006/main}"
    shape.shadow.inherit = False  # writes an empty effectLst at the schema position
    eff = shape._element.spPr.find(A + "effectLst")
    if eff is None:
        eff = etree.SubElement(shape._element.spPr, A + "effectLst")
    for el in list(eff):
        eff.remove(el)
    sh = etree.SubElement(eff, A + "outerShdw", blurRad=str(cfg["blur"]), dist=str(cfg["dist"]), dir=str(cfg["dir"]),
                          algn="ctr", rotWithShape="0")
    clr = etree.SubElement(sh, A + "srgbClr", val=str(cfg["color"]).upper())
    etree.SubElement(clr, A + "alpha", val=str(cfg["alpha"]))


def _alpha_fill(shape, role, alpha):
    """A theme-colour fill at partial opacity (the page 13 span bars)."""
    from lxml import etree
    A = "{http://schemas.openxmlformats.org/drawingml/2006/main}"
    shape.fill.solid()
    shape.fill.fore_color.theme_color = theme_enum(role)
    clr = shape._element.spPr.find(A + "solidFill/" + A + "schemeClr")
    etree.SubElement(clr, A + "alpha", val=str(alpha))


def draw_spans(slide, plan, st, order, x, size, tid, row_tops):
    """The cross-column bars, one per span row: a rounded rectangle from the
    left edge of column `from` to the right edge of column `to`, the reference
    height centred in its row, translucent emphasis fill, dashed emphasis
    outline, bold centred label. Returns payload entries."""
    from pptx.enum.dml import MSO_LINE_DASH_STYLE
    from pptx.enum.shapes import MSO_SHAPE
    from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
    from pptx.util import Pt as _Pt
    cfg = st["span"]
    role = resolve_role(cfg["fill"], order)
    line_role = resolve_role(cfg["line"], order)
    text_role = resolve_role(cfg["color"], order)
    col_emu = plan["col_emu"]
    payload = {}
    for gi, (kind, idx) in enumerate(plan["rows"]):
        if kind != "span":
            continue
        sp = plan["spans"][idx]
        f, t = int(sp["from"]), int(sp["to"])
        left = x + sum(col_emu[:f])
        right = x + sum(col_emu[:t + 1])
        row_top, row_h = row_tops[gi]
        h = min(int(cfg["h_emu"]), max(row_h - 2 * st["cell_margin_emu"], 100000))
        bar = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Emu(left), Emu(row_top + (row_h - h) // 2), Emu(right - left), Emu(h))
        bar.name = "table_%s_span_%d" % (tid, idx + 1)
        _alpha_fill(bar, role, int(cfg["alpha"]))
        bar.line.color.theme_color = theme_enum(line_role)
        bar.line.dash_style = MSO_LINE_DASH_STYLE.DASH
        bar.shadow.inherit = False
        tf = bar.text_frame
        tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = Emu(int(cfg["pad_emu"]))
        tf.word_wrap = True; tf.vertical_anchor = MSO_ANCHOR.MIDDLE
        tf.text = str(sp["label"])
        for para in tf.paragraphs:
            para.alignment = PP_ALIGN.CENTER
            for run in para.runs:
                run.font.size = _Pt(size); run.font.bold = True
                run.font.color.theme_color = theme_enum(text_role)
        payload[bar.name] = str(sp["label"])
    return payload


def draw_aside(slide, plan, st, order, x_card, top, height, size, tid):
    """The comment card right of the table (reference page 47): white card
    with the reference shadow, a bold head in the emphasis colour, the body
    as a paragraph or house bullets. Returns payload entries."""
    from pptx.enum.shapes import MSO_SHAPE
    from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
    from pptx.util import Pt as _Pt
    from engine.text_metrics import line_emu as _le
    a = st["aside"]; ap = plan["aside"]
    pad = int(a["pad_emu"]); w = int(a["width_emu"])
    card = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Emu(x_card), Emu(top), Emu(w), Emu(height))
    card.name = "table_%s_aside_card" % tid
    card.fill.solid(); card.fill.fore_color.theme_color = theme_enum(resolve_role(a["fill"], order))
    card.line.fill.background()
    _shadow(card, a["shadow"])
    if card.has_text_frame:
        card.text_frame.text = ""
    line = _le(size); vpad = 2 * st["cell_margin_emu"]
    head_h = ap["head_lines"] * line + vpad
    head = slide.shapes.add_textbox(Emu(x_card + pad), Emu(top + pad), Emu(w - 2 * pad), Emu(head_h))
    head.name = "table_%s_aside_head" % tid
    tf = head.text_frame
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = Emu(0)
    tf.word_wrap = True; tf.vertical_anchor = MSO_ANCHOR.TOP
    tf.text = ap["head"]
    for para in tf.paragraphs:
        para.alignment = PP_ALIGN.LEFT
        for run in para.runs:
            run.font.size = _Pt(size); run.font.bold = True
            run.font.color.theme_color = theme_enum(resolve_role(a["head_color"], order))
    body_top = top + pad + head_h
    body = slide.shapes.add_textbox(Emu(x_card + pad), Emu(body_top), Emu(w - 2 * pad), Emu(max(height - pad - head_h - pad, line)))
    body.name = "table_%s_aside_body" % tid
    tf = body.text_frame
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = Emu(0)
    tf.word_wrap = True; tf.vertical_anchor = MSO_ANCHOR.TOP
    items = list(ap["items"]) or [""]
    tf.text = items[0]
    for it in items[1:]:
        para = tf.add_paragraph(); para.text = it
    for para in tf.paragraphs:
        para.alignment = PP_ALIGN.LEFT
        for run in para.runs:
            run.font.size = _Pt(size); run.font.bold = False
            run.font.color.theme_color = theme_enum(resolve_role(a["body_color"], order))
        if ap["bullet"] and para.text.strip():
            _bullet_paragraph(para)
    return {head.name: ap["head"], body.name: "\n".join(items)}


def _grad_fill(shape, stops, ang, scaled):
    """A linear gradient of theme colours on `shape` (stops: (pos, role,
    lumMod or None)); replaces whatever fill the shape had."""
    from lxml import etree
    A = "{http://schemas.openxmlformats.org/drawingml/2006/main}"
    spPr = shape._element.spPr
    for tag in ("solidFill", "noFill", "gradFill", "pattFill", "blipFill", "grpFill"):
        for el in spPr.findall(A + tag):
            spPr.remove(el)
    grad = etree.Element(A + "gradFill", flip="none", rotWithShape="1")
    gs_lst = etree.SubElement(grad, A + "gsLst")
    for pos, role, lum in stops:
        gs = etree.SubElement(gs_lst, A + "gs", pos=str(pos))
        clr = etree.SubElement(gs, A + "schemeClr", val=role)
        if lum:
            etree.SubElement(clr, A + "lumMod", val=str(lum))
    etree.SubElement(grad, A + "lin", ang=str(ang), scaled=str(scaled))
    geom = spPr.find(A + "prstGeom")
    if geom is not None:
        geom.addnext(grad)
    else:
        spPr.insert(0, grad)


def _axis_text(shape, text, size, role, bold, scheme=None):
    from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
    from pptx.util import Pt as _Pt
    tf = shape.text_frame
    tf.margin_left = tf.margin_right = Emu(0)
    tf.margin_top = tf.margin_bottom = Emu(0)
    tf.word_wrap = True
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    tf.text = text
    for para in tf.paragraphs:
        para.alignment = PP_ALIGN.CENTER
        for run in para.runs:
            run.font.size = _Pt(size)
            run.font.bold = bold
            run.font.color.theme_color = theme_enum(role)


def draw_axis(slide, table, plan, st, order, x, y, cx, size, tid):
    """The axis header above the table region at (x, y, cx): column names in
    the first emphasis colour over the data columns, then the axis graphic.
    Returns the payload entries (shape name -> text) for the manifest."""
    from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
    kind = plan["axis"]
    a = AXIS[kind]
    col_emu = plan["col_emu"]
    names_h = plan["names_h"]
    x0 = x + col_emu[0]
    x1 = x + cx
    name_role = resolve_role("emphasis1", order)
    payload = {}
    subs = plan.get("col_subs") or []
    for i, text in enumerate(plan["headers"]):
        cxi = x + sum(col_emu[:i + 1])
        tb = slide.shapes.add_textbox(Emu(cxi), Emu(y), Emu(col_emu[i + 1]), Emu(names_h))
        tb.name = "table_%s_axis_name_%d" % (tid, i + 1)
        _axis_text(tb, text, size, name_role, True)
        sub = subs[i] if i < len(subs) else ""
        if sub:
            # second line (owner order 2026-09-16, VF p28): the stage's subtitle, regular, dk1
            from pptx.enum.text import PP_ALIGN as _PA
            from pptx.util import Pt as _Pt2
            para = tb.text_frame.add_paragraph(); para.alignment = _PA.CENTER
            run = para.add_run(); run.text = sub
            run.font.size = _Pt2(size); run.font.bold = False; run.font.color.theme_color = theme_enum(a.get("sub_role", "dk1"))
            payload[tb.name] = text + "\n" + sub
        else:
            payload[tb.name] = text
    if kind == "dots":
        yc = y + names_h + a["names_to_dot_centre"]
        bar = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Emu(x0), Emu(yc - a["bar_h"] // 2), Emu(x1 - x0), Emu(a["bar_h"]))
        bar.name = "table_%s_axis_bar" % tid
        bar.fill.solid(); bar.fill.fore_color.theme_color = theme_enum("bg1"); bar.fill.fore_color.brightness = -0.15
        bar.line.fill.background(); bar.shadow.inherit = False
        if bar.has_text_frame:
            bar.text_frame.text = ""
        for i in range(len(col_emu) - 1):
            cxi = x + sum(col_emu[:i + 1]) + col_emu[i + 1] // 2
            dot = slide.shapes.add_shape(MSO_SHAPE.OVAL, Emu(cxi - a["dot_w"] // 2), Emu(yc - a["dot_h"] // 2), Emu(a["dot_w"]), Emu(a["dot_h"]))
            dot.name = "table_%s_axis_dot_%d" % (tid, i + 1)
            dot.fill.solid(); dot.fill.fore_color.theme_color = theme_enum(name_role)
            dot.line.fill.background(); dot.shadow.inherit = False
            if dot.has_text_frame:
                dot.text_frame.text = ""
    elif kind == "arrows":
        yl = y + names_h
        ln = slide.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Emu(x0), Emu(yl), Emu(x1), Emu(yl))
        ln.name = "table_%s_axis_line" % tid
        ln.line.color.theme_color = theme_enum("dk1"); ln.line.width = Emu(a["line_w"])
        labels = list(table.get("axis_labels") or [])
        for i in range(len(col_emu) - 1):
            w = int(col_emu[i + 1] * a["arrow_share"])
            cxi = x + sum(col_emu[:i + 1]) + (col_emu[i + 1] - w) // 2
            ar = slide.shapes.add_shape(MSO_SHAPE.PENTAGON, Emu(cxi), Emu(yl + a["line_to_arrow"]), Emu(w), Emu(a["arrow_h"]))
            ar.name = "table_%s_axis_arrow_%d" % (tid, i + 1)
            ar.adjustments[0] = a["adj"]
            _grad_fill(ar, a["stops"], a["ang"], a["scaled"])
            ar.line.fill.background(); ar.shadow.inherit = False
            text = str(labels[i]) if i < len(labels) else ""
            _axis_text(ar, text, size, "bg1", False)
            payload[ar.name] = text
    else:
        yt = y + names_h + a["gap_above"]
        wedge = slide.shapes.add_shape(MSO_SHAPE.RIGHT_TRIANGLE, Emu(x0), Emu(yt), Emu(x1 - x0), Emu(a["wedge_h"]))
        wedge.name = "table_%s_axis_wedge" % tid
        wedge.rotation = 180
        _grad_fill(wedge, a["stops"], a["ang"], a["scaled"])
        wedge.line.fill.background(); wedge.shadow.inherit = False
        if wedge.has_text_frame:
            wedge.text_frame.text = ""
    return payload


def resolve_cell_references(table, registry, numbers):
    """A content table whose cell fragments cite claims ({{cNNN}}, owner
    order 2026-09-17): returns (table copy with the fragments as they PRINT,
    {(row, col, fragment): runs}) where runs is resolve.resolve_to_runs's
    run list (value text plus a superscript source marker), for the
    fragments that carry a reference. A table with no reference returns
    (the same object, {})."""
    from engine.resolve import REFERENCE, resolve_to_runs
    cells = table.get("cells") or []
    if not any(isinstance(f, str) and REFERENCE.search(f) for row in cells for cell in row
               for f in (cell if isinstance(cell, list) else [cell])):
        return table, {}
    import copy
    out = copy.deepcopy(table)
    runs_at = {}
    for ri, row in enumerate(cells):
        new_row = []
        for ci, cell in enumerate(row):
            frags = cell if isinstance(cell, list) else cell
            if isinstance(frags, list):
                new_frags = []
                for fi, f in enumerate(frags):
                    if isinstance(f, str) and REFERENCE.search(f):
                        runs = resolve_to_runs(f, registry, numbers)
                        runs_at[(ri, ci, fi)] = runs
                        new_frags.append("".join(r["text"] for r in runs if not r.get("superscript")))
                    else:
                        new_frags.append(f)
                new_row.append(new_frags)
            elif isinstance(frags, str) and REFERENCE.search(frags):
                runs = resolve_to_runs(frags, registry, numbers)
                runs_at[(ri, ci, 0)] = runs
                new_row.append("".join(r["text"] for r in runs if not r.get("superscript")))
            else:
                new_row.append(cell)
        out["cells"][ri] = new_row
    return out, runs_at


def source_markers(table, numbers):
    """(row markers, cell markers) for a content table whose rows or cells
    name their own sources (owner order 2026-10-09).

    A marker is the footnote number of the source, the same number and the
    same superscript the cell number tokens have printed since 2026-09-17;
    several sources on one row print as "1,2". The KEYS travel in the spec
    and the numbers are resolved here, because the numbering is only settled
    once the page's claims are in reading order.
    """
    nums = numbers or {}
    def mark(keys):
        got = [nums[k] for k in (keys or []) if k in nums]
        return ",".join(str(x) for x in sorted(dict.fromkeys(got))) or None
    rows = [mark(k) for k in (table.get("row_source_keys") or [])]
    cells = [[mark(k) for k in row] for row in (table.get("cell_source_keys") or [])]
    return rows, cells


def _write_runs(para, runs, cfg):
    """Replace a paragraph's runs with a run list: plain text runs and
    superscript marker runs (baseline 30000, as _set_cell's marker)."""
    for r in list(para.runs):
        r._r.getparent().remove(r._r)
    for r in runs:
        run = para.add_run()
        run.text = r["text"]
        _fmt_run(run, cfg)
        if r.get("superscript"):
            run._r.get_or_add_rPr().set("baseline", "30000")


def build_content_table_on_slide(slide, region_shape_name, style, table, size, scheme,
                                 align_left_to=None, emphasis=None, registry=None, numbers=None):
    """Build the native table for a page_intent table unit. Returns the
    cell payload {address: text} in the data_table address grammar
    (table:<id>:header:<colkey>, table:<id>:row:<label>,
    table:<id>:<label>:<colkey>) so the manifest, hand-fill guard and
    write-back verification cover the cells unchanged."""
    from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
    from pptx.enum.shapes import MSO_SHAPE
    from pptx.util import Pt as _Pt
    runs_at = {}
    if registry is not None:
        table, runs_at = resolve_cell_references(table, registry, numbers)
    row_marks, cell_marks = source_markers(table, numbers)
    st = content_style(style)
    region = next((sh for sh in slide.shapes if sh.name == region_shape_name), None)
    if region is None:
        raise ValueError("no shape named %r on the slide - the layout must carry the table region rectangle"
                         % region_shape_name)
    x, y, cx, cy = region.left, region.top, region.width, region.height
    bottom = y + cy
    if table.get("bottom_emu"):
        # owner ruling 2026-09-15: the body bottom is the footer rule minus
        # the same margin as the gap under the title (symmetric), not the
        # template region's bottom
        bottom = int(table["bottom_emu"])
        cy = bottom - y
    title_bottom = None
    if align_left_to is not None:
        ref = next((sh for sh in slide.shapes if sh.name == align_left_to), None)
        if ref is not None:
            title_bottom = ref.top + ref.height
            if ref.left != x:
                cx = cx + (x - ref.left)  # keep the right edge, move the left one
                x = ref.left
    if table.get("top_emu") or st.get("top_emu"):
        # reference page (owner hand edit, 2026-09-14): a default top under
        # the title; the page may raise it when the content does not fit
        # (table["top_emu"], floored by the mapping's top_floor_emu); the
        # bottom still lands on the region's
        y = int(table.get("top_emu") or st["top_emu"])
        cy = bottom - y
    region._element.getparent().remove(region._element)
    order = emphasis or emphasis_order()

    hl = table.get("highlight_col") or None
    label_h = 0
    if hl:
        from engine.text_metrics import line_emu as _le
        label_h = _le(size) + 2 * st["cell_margin_emu"]
        if title_bottom is None or y - label_h < title_bottom:
            y, cy = y + label_h, cy - label_h  # no room above the table: it gives way to the tag
    plan = plan_content_table(table, style, size, cx, cy)
    if not plan["fits"]:
        raise ValueError("the table needs %d EMU at %dpt, the region holds %d EMU%s (%d of which is kept free so "
                         "PowerPoint's own render cannot push the table past the body bottom); the rows are set by: %s"
                         % (plan["need"], size, cy - plan["axis_h"] - plan["growth_allowance"],
                            " under the axis header" if plan["axis"] else "", plan["growth_allowance"],
                            "; ".join(plan["tallest"])))
    payload = {}
    tid = table.get("id") or "content"
    y_region, bottom_region = y, y + cy
    if plan["aside"]:
        # owner order 2026-09-15: the card takes the right strip, the table the rest
        payload.update(draw_aside(slide, plan, st, order, x + plan["cx_table"] + plan["aside"]["gutter"], y_region,
                                  bottom_region - y_region, size, tid))
        cx = plan["cx_table"]
    if plan["axis"]:
        # owner order 2026-09-15: the axis header stands where the header row
        # was, the first body element 455011 EMU under the title; the table
        # starts under it and still ends on the body bottom
        payload.update(draw_axis(slide, table, plan, st, order, x, y, cx, size, tid))
        y, cy = y + plan["axis_h"], cy - plan["axis_h"]
    col_labels, groups = header_groups(table)
    row_labels = list(table["row_labels"])
    n_head = len(plan["header_rows"])
    n_legend = 1 if plan["legend_h"] else 0
    r_data = n_head + n_legend  # first data row index
    n_rows, n_cols = r_data + len(plan["rows"]), 1 + len(col_labels)
    gf = slide.shapes.add_table(n_rows, n_cols, x, y, cx, Emu(cy))
    gf.name = "table_%s" % tid
    tbl = gf.table
    tbl.first_row = False
    tbl.horz_banding = False
    for c, w in zip(tbl.columns, plan["col_emu"]):
        c.width = Emu(w)
    for hi, h in enumerate(plan["header_rows"]):
        tbl.rows[hi].height = Emu(h)
    if n_legend:
        tbl.rows[n_head].height = Emu(plan["legend_h"])
    for ri, h in enumerate(plan["row_h"], start=r_data):
        tbl.rows[ri].height = Emu(h)
    # the frame carries the height the rows actually declare (owner order
    # 2026-09-22). add_table was given the whole band, so the frame kept the
    # band's height whatever the rows said, and a bottom-edge check read the
    # band back instead of the table. PowerPoint rewrites this value to what
    # it renders the first time it saves the file, which is what the
    # allowance under the last row is for.
    gf.height = Emu(sum(plan["header_rows"]) + plan["legend_h"] + sum(plan["row_h"]))

    font = st["font"]
    margin = st["cell_margin_emu"]
    hdr = {"font": font, "size": size, "bold": bool(st["header"].get("bold", True)),
           "color": _resolve_color(st["header"]["color"], scheme, order)}
    lab = {"font": font, "size": size, "bold": bool(st["label"].get("bold", True)) and table.get("axis") != "dots",  # VF p28: regular labels on the dots table
           "color": _resolve_color(st["label"]["color"], scheme, order)}
    dat = {"font": font, "size": size, "bold": bool(st["data"].get("bold", False)),
           "color": _resolve_color(st["data"]["color"], scheme, order)}
    header_fill = resolve_role(st["header"]["fill"], order)   # a theme role -> schemeClr fill
    corner_fill = resolve_role((st.get("corner") or {}).get("fill", "bg1"), order)
    shade_fill = resolve_role(st["shade"]["fill"], order)
    header_center = str(st["header"].get("align", "center")) == "center"
    borders = st.get("borders", "none")
    shade_row = table.get("shade_row")

    bullets = table.get("bullets", True)

    def write(cell_obj, frags, cfg, fill, anchor, bullet=False, center=False, runs=None):
        frags = frags or [""]
        runs = runs or {}
        _set_cell(cell_obj, frags[0], cfg, margin_emu=margin, default_white=False)
        if runs.get(0):
            _write_runs(cell_obj.text_frame.paragraphs[0], runs[0], cfg)
        for fi, extra in enumerate(frags[1:], 1):
            para = cell_obj.text_frame.add_paragraph()
            if runs.get(fi):
                _write_runs(para, runs[fi], cfg)
            else:
                run = para.add_run(); run.text = extra
                _fmt_run(run, cfg)
        for para in cell_obj.text_frame.paragraphs:
            para.alignment = PP_ALIGN.CENTER if center else PP_ALIGN.LEFT
            if bullet and para.text.strip():
                _bullet_paragraph(para)
        _fill_cell(cell_obj, fill or "bg1", order)  # white (bg1) where nothing else is asked
        cell_obj._tc.get_or_add_tcPr().set("anchor", anchor)
        cell_obj.margin_left = Emu(st["side_margin_emu"])
        cell_obj.margin_right = Emu(st["side_margin_emu"])
        if borders == "none":
            _cell_no_lines(cell_obj)

    # (payload already holds the axis header entries when the table carries one)
    # header row(s): first emphasis colour, white bold, centred; the corner cell white and empty.
    # Two layers (owner ruling 2026-09-14, reference page 30): group labels span their columns
    # on the upper row, leaf labels sit on the lower; an ungrouped column and the corner span both.
    _corner_text = table.get("row_header") or ""
    leaf_row = n_head - 1
    for r in range(n_head):
        write(tbl.cell(r, 0), [_corner_text if r == 0 else ""], hdr, header_fill if _corner_text else corner_fill, "ctr", center=header_center)
    if n_head == 2:
        tbl.cell(0, 0).merge(tbl.cell(1, 0))
        write(tbl.cell(0, 0), [_corner_text], hdr, header_fill if _corner_text else corner_fill, "ctr", center=header_center)
    if n_head:  # with an axis header the table has no header row; the names are the axis shapes
        payload["table:%s:header:c0" % tid] = _corner_text
        for ci, h in enumerate(plan["headers"], start=1):
            write(tbl.cell(leaf_row, ci), [h], hdr, header_fill, "ctr", center=header_center)
            payload["table:%s:header:c%d" % (tid, ci)] = h
    if n_head == 2:
        c0 = 1
        for lbl, span in groups:
            if lbl:
                for c in range(c0, c0 + span):
                    write(tbl.cell(0, c), [""], hdr, header_fill, "ctr", center=header_center)
                if span > 1:
                    tbl.cell(0, c0).merge(tbl.cell(0, c0 + span - 1))
                write(tbl.cell(0, c0), [lbl], hdr, header_fill, "ctr", center=header_center)
                payload["table:%s:group:%s" % (tid, lbl)] = lbl
            else:
                for c in range(c0, c0 + span):
                    write(tbl.cell(0, c), [""], hdr, header_fill, "ctr", center=header_center)
                    leaf = plan["headers"][c - 1]
                    tbl.cell(0, c).merge(tbl.cell(1, c))
                    write(tbl.cell(0, c), [leaf], hdr, header_fill, "ctr", center=header_center)
            c0 += span
    # legend row (rating tables): empty white cells, the swatches and words drawn over them
    if n_legend:
        for c in range(n_cols):
            write(tbl.cell(n_head, c), [""], dat, None, "ctr")
    # data rows: label column bold, data cells regular, left and top aligned, no borders
    rating_cells = []
    for gi, (rkind, ridx) in enumerate(plan["rows"]):
        r = r_data + gi
        if rkind == "span":
            for c in range(n_cols):
                write(tbl.cell(r, c), [""], dat, None, "ctr")
            continue
        ri, label = ridx + 1, row_labels[ridx]
        fill = shade_fill if shade_row == ri else None
        _rmk = row_marks[ridx] if ridx < len(row_marks) else None
        write(tbl.cell(r, 0), [label], lab, fill, "t",
              runs=({0: [{"text": label}, {"text": _rmk, "superscript": True}]} if _rmk else None))
        payload["table:%s:row:%s" % (tid, label)] = label + (_rmk or "")
        for ci in range(1, n_cols):
            cell = table["cells"][ri - 1][ci - 1] if ci - 1 < len(table["cells"][ri - 1]) else ""
            lvl = rating_of(cell)
            if lvl is not None:
                write(tbl.cell(r, ci), [""], dat, fill, "t")
                payload["table:%s:%s:c%d" % (tid, label, ci)] = ""
                payload["rating:%s:%s:c%d" % (tid, label, ci)] = lvl
                rating_cells.append((r, ci, lvl))
                continue
            frags = _fragments(cell)
            _runs = {fi: runs_at[(ri - 1, ci - 1, fi)] for fi in range(len(frags)) if (ri - 1, ci - 1, fi) in runs_at}
            _cmk = (cell_marks[ri - 1][ci - 1]
                    if ri - 1 < len(cell_marks) and ci - 1 < len(cell_marks[ri - 1]) else None)
            if _cmk and frags:
                # the cell names its own source: the marker rides at the end
                # of its last fragment, where a reader finishes the cell
                _last = len(frags) - 1
                _base = _runs.get(_last) or [{"text": frags[_last]}]
                _runs[_last] = list(_base) + [{"text": _cmk, "superscript": True}]
            write(tbl.cell(r, ci), frags, dat, fill, "t", bullet=bullets, runs=_runs)
            # the payload is the cell as PowerPoint reads it back: the marker
            # digit rides at the end of a fragment that cites
            payload["table:%s:%s:c%d" % (tid, label, ci)] = "\n".join(
                "".join(x["text"] for x in _runs[fi]) if fi in _runs else f for fi, f in enumerate(frags))
    # cross-column span bars (owner order 2026-09-15, reference page 13), one per span row
    if plan["spans"]:
        _t = y + sum(plan["header_rows"]) + (plan["legend_h"] if n_legend else 0)
        _row_tops = []
        for h in plan["row_h"]:
            _row_tops.append((_t, h)); _t += h
        payload.update(draw_spans(slide, plan, st, order, x, size, tid, _row_tops))
    # rating blocks (owner ruling 2026-09-14, reference pages 24/30): a colour
    # block inset by the cell margins, no text, one named shape per cell
    if rating_cells or n_legend:
        rs = rating_scale(st, table)
        row_tops = []
        t = y
        for h in list(plan["header_rows"]) + ([plan["legend_h"]] if n_legend else []) + list(plan["row_h"]):
            row_tops.append(t); t += h
        col_lefts = [x]
        for w in plan["col_emu"]:
            col_lefts.append(col_lefts[-1] + w)

        def swatch(name, left, top, w, h, lvl, ci=None):
            from pptx.dml.color import RGBColor as _RGB
            box = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Emu(left), Emu(top), Emu(w), Emu(h))
            box.name = name
            box.fill.solid()
            _scale = rating_scale(st, table, ci) if ci is not None else rs
            _role = resolve_role(_scale[lvl], order)
            if _role in THEME_ROLES:
                box.fill.fore_color.theme_color = theme_enum(_role)
            else:
                # a hex colour, not a theme role. Nothing in the mapping
                # declares one today (the one brand exception, a warning red,
                # was refused on a real deck 2026-10-05 and removed).
                box.fill.fore_color.rgb = _RGB.from_string(str(_role).upper())
            if lvl == "none" and _scale.get("none_brightness") and _scale["none"] == "bg1":
                # the near-white step is lifted off the page; a coloured one
                # (the green of a negative scale) is printed as it is
                box.fill.fore_color.brightness = float(_scale["none_brightness"])
            box.line.fill.background()
            box.shadow.inherit = False
            if box.has_text_frame:
                box.text_frame.text = ""
            return box

        row_h_all = list(plan["header_rows"]) + ([plan["legend_h"]] if n_legend else []) + list(plan["row_h"])
        for (r, ci, lvl) in rating_cells:
            swatch("table_%s_rating_r%dc%d" % (tid, r - r_data + 1, ci),
                   col_lefts[ci] + st["side_margin_emu"], row_tops[r] + margin,
                   plan["col_emu"][ci] - 2 * st["side_margin_emu"], row_h_all[r] - 2 * margin, lvl,
                   ci=ci - 1)  # col_lefts is label-column first; ci-1 is the leaf column
        if n_legend:
            from engine.text_metrics import cpl_inch as _cpl
            lt = row_tops[n_head]
            lh = row_h_all[n_head]
            left = x + st["side_margin_emu"]
            sw, sh_ = int(rs["swatch_w_emu"]), int(rs["swatch_h_emu"])
            pt = float(rs["legend_pt"])

            def _legend_text(name, text, bold=False):
                """One legend word (or a column name), left to right."""
                nonlocal left
                tw = int(len(text) / _cpl(pt) * 914400) + 2 * 36000
                tb = slide.shapes.add_textbox(Emu(left), Emu(lt), Emu(tw), Emu(lh))
                tb.name = name
                tf = tb.text_frame
                tf.margin_left = tf.margin_right = Emu(0)
                tf.margin_top = tf.margin_bottom = Emu(0)
                tf.word_wrap = False
                tf.vertical_anchor = MSO_ANCHOR.MIDDLE
                tf.text = text
                for para in tf.paragraphs:
                    para.alignment = PP_ALIGN.LEFT
                    for run in para.runs:
                        _fmt_run(run, {"font": font, "size": pt, "bold": bold,
                                       "color": _resolve_color(st["data"]["color"], scheme, order)})
                left += tw
                return text

            # one group per rating direction on the page (owner order
            # 2026-10-05). With one direction this is the legend as it always
            # was; with two, each group is named, because the same colour
            # means opposite things in the two columns
            groups = legend_groups(table)
            for gi, (gname, _pol) in enumerate(groups):
                _ci = None
                if gname:
                    _ci = next((c for c in rating_columns(table)
                                if str((table.get("col_labels") or [""] * (c + 1))[c]) in gname.split(" and ")), None)
                    payload["legend:%s:group%d" % (tid, gi + 1)] = _legend_text(
                        "table_%s_legend_group_%d" % (tid, gi + 1), gname + ":  ", bold=True)
                labels = rating_legend_labels(table, _ci)
                for lvl in rating_levels_present(table):
                    swatch("table_%s_legend_swatch_%s%s" % (tid, lvl, "_%d" % (gi + 1) if gname else ""),
                           left, lt + (lh - sh_) // 2, sw, sh_, lvl, ci=_ci)
                    left += sw + int(rs["swatch_gap_emu"])
                    text = str(labels.get(lvl) or lvl)
                    payload["legend:%s:%s%s" % (tid, lvl, ":%d" % (gi + 1) if gname else "")] = _legend_text(
                        "table_%s_legend_text_%s%s" % (tid, lvl, "_%d" % (gi + 1) if gname else ""), text)
                    left += int(rs["item_gap_emu"])
    # optional highlight: a brand-green frame around one data column with a
    # tag on top; both are named shapes so the manifest sees them
    if hl:
        col = int(hl["col"])
        if not 1 <= col <= len(col_labels):
            raise ValueError("highlight_col.col %d is outside the %d data column(s)" % (col, len(col_labels)))
        fx = x + sum(plan["col_emu"][:col])
        fw = plan["col_emu"][col]
        frame = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, fx, y, fw, Emu(cy))
        frame.name = "table_%s_highlight_frame" % tid
        frame.fill.background()
        frame.line.color.theme_color = theme_enum(resolve_role(st["highlight"]["line"], order))
        frame.line.width = Emu(int(st["highlight"].get("w", 19050)))
        frame.shadow.inherit = False
        if frame.has_text_frame:
            frame.text_frame.text = ""
        tag = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, fx, y - label_h, fw, Emu(label_h))
        tag.name = "table_%s_highlight_label" % tid
        tag.fill.solid()
        tag.fill.fore_color.theme_color = theme_enum(resolve_role(st["highlight"]["label_fill"], order))
        tag.line.fill.background()
        tag.shadow.inherit = False
        tf = tag.text_frame
        tf.text = str(hl.get("label") or "")
        tf.margin_top = tf.margin_bottom = Emu(0)
        for para in tf.paragraphs:
            para.alignment = PP_ALIGN.CENTER
            for run in para.runs:
                run.font.size = _Pt(size)
                run.font.bold = True
                run.font.color.theme_color = theme_enum(resolve_role(st["highlight"]["label_color"], order))
        payload["table_%s_highlight_label" % tid] = str(hl.get("label") or "")
    print("table       native table %d x %d at %dpt: content height %d EMU of %d, leftover shared over %d row(s); "
          "columns %s EMU" % (n_rows, n_cols, size, plan["need"], cy, len(row_labels), plan["col_emu"]))
    if table.get("band_last_row") and table.get("axis") == "dots" and n_rows:
        # gradient band under the last row (owner order 2026-09-16, VF p28:
        # 681282 / 5207180 / 10829435 / 983883 around a 563132 row: 176020 above,
        # 244731 below); behind the table, theme colours only, no line
        from lxml import etree as _et
        from pptx.enum.shapes import MSO_SHAPE as _MS
        _b = AXIS["dots"]["band"]
        _heights = [int(r.height) for r in tbl.rows]
        _last_top = int(gf.top) + sum(_heights[:-1]); _last_h = _heights[-1]
        _bt = _last_top - _b["above"]; _bb = min(_last_top + _last_h + _b["below"], 6453188 - 60000)
        band = slide.shapes.add_shape(_MS.RECTANGLE, Emu(int(gf.left)), Emu(_bt), Emu(int(gf.width)), Emu(_bb - _bt))
        band.name = "table_%s_last_row_band" % tid
        band.line.fill.background(); band.shadow.inherit = False
        _sp = band._element.spPr
        for _tag in ("solidFill", "noFill", "gradFill", "pattFill", "blipFill", "grpFill"):
            for _el in _sp.findall(_A_NS + _tag):
                _sp.remove(_el)
        _grad = _et.Element(_A_NS + "gradFill", flip="none", rotWithShape="1"); _gsl = _et.SubElement(_grad, _A_NS + "gsLst")
        for _pos, _role, _mods in _b["stops"]:
            _gs = _et.SubElement(_gsl, _A_NS + "gs", pos=str(_pos)); _clr = _et.SubElement(_gs, _A_NS + "schemeClr", val=_role)
            for _k, _v in _mods.items():
                _et.SubElement(_clr, _A_NS + _k, val=str(_v))
        _et.SubElement(_grad, _A_NS + "lin", ang=str(_b["ang"]), scaled=str(_b["scaled"]))
        _geom = _sp.find(_A_NS + "prstGeom")
        (_geom.addnext(_grad) if _geom is not None else _sp.insert(0, _grad))
        gf._element.addprevious(band._element)  # behind the table
        print("table       last row band %s: l %d t %d w %d h %d (gradient bg1 to bg2 to bg1, behind the table)" % (band.name, int(gf.left), _bt, int(gf.width), _bb - _bt))
    # inner lines (owner order 2026-09-16): declared in mapping
    # table_style.content.inner_lines, on every cell's inner right and bottom edge
    _il = st.get("inner_lines")
    if _il:
        _il_role = resolve_role(str(_il.get("color", "bg1")), order)
        for r in range(n_rows):
            for c in range(n_cols):
                _cell_inner_lines(tbl.cell(r, c), c < n_cols - 1, r < n_rows - 1, int(_il.get("w", 76200)), _il_role)
        print("table       inner lines %d EMU %s on every inner right and bottom edge (%d x %d cells), outer frame empty"
              % (int(_il.get("w", 76200)), _il_role, n_rows, n_cols))
    # no outer frame (owner order 2026-09-17): the last word on the table's
    # outward edges, after the borders / inner-lines passes and whatever the
    # PowerPoint table style ({5C22544A...} paints lt1 lines on wholeTbl)
    # would otherwise contribute. Inner edges are untouched.
    _edges = table_outer_frame_off(tbl, n_rows, n_cols)
    print("table       outer frame off: %d boundary edge(s) set noFill (inner lines untouched)" % _edges)
    return payload

