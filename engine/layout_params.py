#!/usr/bin/env python3
"""Element-count parameterisation for chartless layouts (BE4/BG1).

A spec says `layout_params: {columns: 2}` (headed_columns) or `{rows: 3}`
(labeled_row_stack). Two things then have to move together:

  effective_mapping()  the capacities the gates and renderer see: slots
                       beyond n are dropped (or, columns 4-5, added), and
                       chars_per_line / max_chars / max_lines are rescaled
                       to the geometry the page will actually have (BG3/BG4)
  apply_geometry()     the template copy itself: shapes beyond n deleted
                       (or cloned), survivors repositioned by formula

The formulas and their evidence live in the `params:` block of mapping.yaml.
Nothing here touches think-cell shapes: both parameterised layouts carry only
the per-slide data container, and the pass never edits it.

Factory count == requested count is a strict no-op: the template passes
through byte-identical (BG2's zero-drift requirement for 3 columns).
"""

import copy
import math
import shutil
import zipfile
from pathlib import Path

from lxml import etree

P = "{http://schemas.openxmlformats.org/presentationml/2006/main}"
A = "{http://schemas.openxmlformats.org/drawingml/2006/main}"
EMU = 914400


class ParamsError(Exception):
    pass


def read_params_config(mapping_path):
    import yaml

    raw = yaml.safe_load(Path(mapping_path).read_text(encoding="utf-8"))
    return raw.get("params", {})


def requested_n(spec, cfg, layout):
    """Validate spec.layout_params against the layout's params block."""
    lp = spec.layout_params or {}
    if not lp:
        return None
    if layout not in cfg:
        raise ParamsError(
            "layout %r takes no layout_params; parameterised layouts: %s"
            % (layout, sorted(cfg))
        )
    block = cfg[layout]
    key = block["kind"]
    unknown = set(lp) - {key}
    if unknown:
        raise ParamsError(
            "layout_params for %r accepts only %r, got %s" % (layout, key, sorted(unknown))
        )
    n = lp[key]
    if not (block["min_n"] <= n <= block["max_n"]):
        raise ParamsError(
            "%s: %d is outside %d..%d. The maximum is the largest count the "
            "survey found in real decks; above it there is no evidence to "
            "build from, so this errors rather than degrades"
            % (key, n, block["min_n"], block["max_n"])
        )
    return None if n == block["factory_n"] else n


# ---------------------------------------------------------------------------
# capacities
# ---------------------------------------------------------------------------

def _slot_prefix(block):
    """The stem of a column unit's slot names: slot_<prefix>N_head / _body.
    headed_columns ships "col"; chart_over_cards (master page 22, 2026-09-17)
    ships "card". The block declares it; unset means "col"."""
    return str(block.get("slot_prefix") or "col")


def _column_width(block, n):
    return (block["frame_width"] - (n - 1) * block["gutter"]) / n


def _column_x(block, n, k):
    return block["frame_left"] + k * (_column_width(block, n) + block["gutter"])


def _row_layout(block, n):
    """(y, h) per surviving row: factory ratios stretched to fill the frame."""
    hs = block["factory_h"][:n]
    avail = block["frame_bottom"] - block["frame_top"] - (n - 1) * block["gap"]
    scale = avail / sum(hs)
    out, y = [], block["frame_top"]
    for h in hs:
        nh = h * scale
        out.append((y, nh))
        y += nh + block["gap"]
    return out


def effective_mapping(mapping, layout, cfg, n):
    """A copy of the LayoutMapping with slots and capacities for count n."""
    block = cfg[layout]
    eff = copy.deepcopy(mapping)
    els = eff.elements

    if block["kind"] == "columns":
        w = _column_width(block, n)
        cpl = round(block["cpl_per_inch"] * w)
        head_chars = round(block["head_chars_per_inch"] * (w - block["head_dx"]))
        pre = _slot_prefix(block)
        proto_head = els["%s1_head" % pre]
        proto_body = els["%s1_body" % pre]
        for k in range(1, 6):
            hk, bk = "%s%d_head" % (pre, k), "%s%d_body" % (pre, k)
            if k <= n:
                if hk not in els:
                    els[hk] = copy.deepcopy(proto_head)
                    els[bk] = copy.deepcopy(proto_body)
                    els[hk].shape_name = "slot_" + hk
                    els[bk].shape_name = "slot_" + bk
                els[hk].order = k * 10
                els[bk].order = k * 10 + 1
                els[hk].max_chars = head_chars
                els[bk].chars_per_line = cpl
            else:
                els.pop(hk, None)
                els.pop(bk, None)
    else:
        rows = _row_layout(block, n)
        for k in range(1, block["factory_n"] + 1):
            lk, bk = "label_%d" % k, "body_%d" % k
            if k <= n:
                lines = int(math.floor(rows[k - 1][1] / block["line_height"]))
                els[bk].max_lines = lines
                els[lk].max_lines = min(3, lines)
            else:
                els.pop(lk, None)
                els.pop(bk, None)

    # manual clearing lists follow the geometry (2026-09-04): a unit
    # deleted for count n takes its icon/label with it, so a static
    # remove_on_build/blank_on_build entry naming it would make
    # postprocess refuse ("names shapes not on slide"). Filter entries
    # that belong to units above n.
    import re as _re
    if eff.manual:
        pat = (_re.compile(r"^slot_(?:%s|icon)_?(\d+)" % _re.escape(_slot_prefix(block)))
               if block["kind"] == "columns"
               else _re.compile(r"^slot_(?:label|body)_(\d+)"))
        man = dict(eff.manual)
        for key in ("remove_on_build", "blank_on_build"):
            rows = man.get(key) or []
            kept = []
            for r in rows:
                nm = r["shape_name"] if isinstance(r, dict) else r
                m = pat.match(str(nm))
                if m and int(m.group(1)) > n:
                    continue
                kept.append(r)
            if rows:
                man[key] = kept
        eff.manual = man
    return eff


# ---------------------------------------------------------------------------
# geometry
# ---------------------------------------------------------------------------

def _boxes(tree):
    out = []
    for el in tree:
        if etree.QName(el).localname not in ("sp", "pic", "cxnSp", "grpSp", "graphicFrame"):
            continue
        xf = None
        for path in (P + "spPr/" + A + "xfrm", P + "grpSpPr/" + A + "xfrm", P + "xfrm"):
            xf = el.find(path)
            if xf is not None:
                break
        if xf is None:
            out.append((el, None, None, None))
            continue
        off, ext = xf.find(A + "off"), xf.find(A + "ext")
        out.append((el, xf,
                    (int(off.get("x")) / EMU, int(off.get("y")) / EMU),
                    (int(ext.get("cx")) / EMU, int(ext.get("cy")) / EMU)))
    return out


def _set_box(xf, x=None, y=None, w=None, h=None):
    off, ext = xf.find(A + "off"), xf.find(A + "ext")
    if x is not None:
        off.set("x", str(round(x * EMU)))
    if y is not None:
        off.set("y", str(round(y * EMU)))
    if w is not None:
        ext.set("cx", str(round(w * EMU)))
    if h is not None:
        ext.set("cy", str(round(h * EMU)))


def _name(el):
    nv = el.find(".//{*}cNvPr")
    return nv.get("name") if nv is not None else ""


def _column_units(tree, block):
    """Group shapes into per-column units keyed by factory column index."""
    units = {k: {} for k in range(len(block["factory_x"]))}
    pre = _slot_prefix(block)
    for el, xf, pos, size in _boxes(tree):
        if xf is None or pos is None:
            continue
        nm = _name(el)
        x = pos[0]
        for k, fx in enumerate(block["factory_x"]):
            if nm == "slot_%s%d_body" % (pre, k + 1):
                units[k]["body"] = (el, xf)
            elif nm == "slot_%s%d_head" % (pre, k + 1):
                units[k]["head"] = (el, xf)
            elif nm == "slot_icon_%d" % (k + 1):
                units[k]["icon"] = (el, xf)
            elif etree.QName(el).localname == "cxnSp" and abs(x - fx) < 0.10:
                units[k]["connector"] = (el, xf)
            elif etree.QName(el).localname == "grpSp" and abs(x - (fx + (block["factory_w"] - size[0]) / 2)) < 0.30 and size[0] < 1.0:
                units[k]["check"] = (el, xf)
    return units


def _place_column(unit, block, x, w, check_w):
    _set_box(unit["body"][1], x=x, w=w)
    _set_box(unit["head"][1], x=x + block["head_dx"], w=w - block["head_dx"])
    if "icon" in unit:
        _set_box(unit["icon"][1], x=x + block["icon_dx"])
    if "connector" in unit:
        _set_box(unit["connector"][1], x=x, w=w)
    if "check" in unit:
        _set_box(unit["check"][1], x=x + (w - check_w) / 2)


def _clone_column(tree, unit, k_new, prefix="col"):
    """Deep-copy one column unit; returns the new unit dict."""
    max_id = max(int(nv.get("id")) for nv in tree.findall(".//{*}cNvPr"))
    new = {}
    for i, (part, pair) in enumerate(sorted(unit.items())):
        el = pair[0]
        cl = copy.deepcopy(el)
        nv = cl.find(".//{*}cNvPr")
        nv.set("id", str(max_id + 1 + i))
        nm = _name(cl)
        if nm.startswith("slot_" + prefix):
            nv.set("name", "slot_%s%d_%s" % (prefix, k_new + 1, nm.rsplit("_", 1)[-1]))
        elif nm.startswith("slot_icon"):
            nv.set("name", "slot_icon_%d" % (k_new + 1))
        el.getparent().append(cl)
        xf = None
        for path in (P + "spPr/" + A + "xfrm", P + "grpSpPr/" + A + "xfrm", P + "xfrm"):
            xf = cl.find(path)
            if xf is not None:
                break
        new[part] = (cl, xf)
    return new


def apply_geometry(pptx_path, layout, cfg, n):
    """Rewrite slide 1 of the split-template copy for count n. In place."""
    block = cfg[layout]
    path = Path(pptx_path)
    zin = zipfile.ZipFile(path)
    parts = {name: zin.read(name) for name in zin.namelist()}
    zin.close()
    # Split files keep the master's part name for their one slide (the split
    # is subtractive), so the slide is found, not assumed.
    import re as _re
    slide_parts = [n for n in parts if _re.match(r"ppt/slides/slide\d+\.xml$", n)]
    if len(slide_parts) != 1:
        raise ParamsError("expected one slide in %s, found %d" % (path, len(slide_parts)))
    slide_name = slide_parts[0]
    x = etree.fromstring(parts[slide_name])
    tree = x.find(".//" + P + "cSld/" + P + "spTree")

    if block["kind"] == "columns":
        units = _column_units(tree, block)
        for k, u in units.items():
            missing = {"body", "head"} - set(u)
            if missing:
                raise ParamsError("column %d: template shapes missing %s" % (k + 1, missing))
        w = _column_width(block, n)
        check_w = 0.33
        for k in range(min(n, len(units))):
            _place_column(units[k], block, _column_x(block, n, k), w, check_w)
        for k in range(n, len(units)):
            for el, _ in units[k].values():
                el.getparent().remove(el)
        for k in range(len(units), n):
            unit = _clone_column(tree, units[len(units) - 1], k, _slot_prefix(block))
            _place_column(unit, block, _column_x(block, n, k), w, check_w)
    else:
        rows = _row_layout(block, n)
        named = {}
        for el, xf, pos, size in _boxes(tree):
            named[_name(el)] = (el, xf)
        for k in range(1, block["factory_n"] + 1):
            for stem in ("slot_label_%d" % k, "slot_body_%d" % k):
                if stem not in named:
                    raise ParamsError("template shape missing: %s" % stem)
                el, xf = named[stem]
                if k <= n:
                    y, h = rows[k - 1]
                    _set_box(xf, y=y, h=h)
                else:
                    el.getparent().remove(el)

    parts[slide_name] = etree.tostring(
        x, xml_declaration=True, encoding="UTF-8", standalone=True
    )
    tmp = path.with_suffix(".tmp")
    with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as zo:
        for name, data in parts.items():
            zo.writestr(name, data)
    shutil.move(tmp, path)


def verify_geometry(pptx_path, layout, cfg, n):
    """Read the file back and confirm count-n geometry is actually there
    (standing rule 2026-09-03: verify against the file, never the output;
    added after apply_geometry spent a round writing to a stale path).
    Raises ParamsError naming what the file is missing."""
    block = cfg[layout]
    zin = zipfile.ZipFile(Path(pptx_path))
    import re as _re
    slide_parts = [p for p in zin.namelist()
                   if _re.match(r"ppt/slides/slide\d+\.xml$", p)]
    if len(slide_parts) != 1:
        zin.close()
        raise ParamsError("verify: expected one slide in %s, found %d"
                          % (pptx_path, len(slide_parts)))
    x = etree.fromstring(zin.read(slide_parts[0]))
    zin.close()
    tree = x.find(".//" + P + "cSld/" + P + "spTree")
    names = {_name(el) for el, _xf, _p, _s in _boxes(tree)}
    if block["kind"] == "columns":
        pre = _slot_prefix(block)
        want = {"slot_%s%d_%s" % (pre, k + 1, part)
                for k in range(n) for part in ("head", "body")}
        gone = {"slot_%s%d_%s" % (pre, k + 1, part)
                for k in range(n, len(block["factory_x"]))
                for part in ("head", "body")}
    else:
        want = {"slot_%s_%d" % (stem, k + 1)
                for k in range(n) for stem in ("label", "body")}
        gone = {"slot_%s_%d" % (stem, k + 1)
                for k in range(n, block["factory_n"])
                for stem in ("label", "body")}
    missing = want - names
    lingering = gone & names
    if missing or lingering:
        raise ParamsError(
            "geometry verify on %s: n=%d but the file %s%s"
            % (pptx_path, n,
               "is missing %s" % sorted(missing) if missing else "",
               ("; still carries %s" % sorted(lingering)) if lingering else ""))
