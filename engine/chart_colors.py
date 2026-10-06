"""Colour a think-cell chart's data points by category with THEME colours
(owner ruling 2026-09-13, standalone). think-cell ignored the .ppttc "fill"
key on this install (measured), and its charts carry no value cache, so
python-pptx's point API cannot address the points; the c:dPt elements are
written directly, at their schema position, and read back."""

from lxml import etree

C = "{http://schemas.openxmlformats.org/drawingml/2006/chart}"
A = "{http://schemas.openxmlformats.org/drawingml/2006/main}"
THEME_ROLES = ("tx1", "tx2", "bg1", "bg2", "accent1", "accent2", "accent3", "accent4", "accent5", "accent6", "dk1", "dk2", "lt1", "lt2")
# elements that follow dPt inside a series (CT_BarSer / CT_LineSer / CT_AreaSer)
_AFTER_DPT = ("dLbls", "trendline", "errBars", "cat", "val", "shape", "smooth", "extLst")


def set_point_fill(ser_el, idx, role):
    """One data point of one series takes the theme colour `role`."""
    if role not in THEME_ROLES:
        raise ValueError("colour %r is not a theme role; accepted: %s" % (role, ", ".join(THEME_ROLES)))
    for old in ser_el.findall(C + "dPt"):
        i = old.find(C + "idx")
        if i is not None and i.get("val") == str(idx):
            ser_el.remove(old)
    dpt = etree.Element(C + "dPt")
    etree.SubElement(dpt, C + "idx").set("val", str(idx))
    etree.SubElement(dpt, C + "invertIfNegative").set("val", "0")
    etree.SubElement(dpt, C + "bubble3D").set("val", "0")
    sppr = etree.SubElement(dpt, C + "spPr")
    fill = etree.SubElement(sppr, A + "solidFill")
    etree.SubElement(fill, A + "schemeClr").set("val", role)
    # position: after the last existing dPt (ordered by idx), else before the first trailing element
    dpts = ser_el.findall(C + "dPt")
    anchor = None
    for d in dpts:
        i = d.find(C + "idx")
        if i is not None and int(i.get("val")) < int(idx):
            anchor = d
    if anchor is not None:
        anchor.addnext(dpt)
        return dpt
    for child in ser_el:
        tag = child.tag.replace(C, "")
        if tag in _AFTER_DPT or tag == "dPt":
            child.addprevious(dpt)
            return dpt
    ser_el.append(dpt)
    return dpt


def color_chart_points(chart, categories, colors):
    """Every series of `chart` (python-pptx Chart): the point of each named
    category takes its theme role. Returns the applied (category, role) list."""
    cats = [str(c) for c in categories]
    done = []
    for cat, role in colors.items():
        if str(cat) not in cats:
            raise ValueError("category %r is not on this chart; categories: %s" % (cat, cats))
        j = cats.index(str(cat))
        for ser in chart.plots[0].series:
            set_point_fill(ser._element, j, role)
        done.append((str(cat), role))
    return done


def point_fills(chart):
    """{(series index, point index): scheme role} as read from the chart."""
    out = {}
    for si, ser in enumerate(chart.plots[0].series):
        for d in ser._element.findall(C + "dPt"):
            i = d.find(C + "idx"); sc = d.find(".//" + A + "schemeClr")
            if i is not None and sc is not None:
                out[(si, int(i.get("val")))] = sc.get("val")
    return out


def series_role(ser_el, default="accent1"):
    """The theme role of a series' own fill (c:ser/c:spPr), or `default`."""
    sppr = ser_el.find(C + "spPr")
    if sppr is not None:
        sc = sppr.find(".//" + A + "schemeClr")
        if sc is not None and sc.get("val") in THEME_ROLES:
            return sc.get("val")
    return default


def tint_points(chart, categories, from_category, lum_mod=40000, lum_off=60000):
    """Forecast columns (owner order 2026-09-16): every data point of every
    series from `from_category` on takes its series' own theme colour at
    lumMod/lumOff (measured 2026-09-15: 40000 / 60000 reads as the same hue
    at 40 percent). Returns the list of (category, series index, role)."""
    cats = [str(c) for c in categories]
    if str(from_category) not in cats:
        raise ValueError("forecast_from %r is not on this chart; categories: %s" % (from_category, cats))
    start = cats.index(str(from_category))
    done = []
    for si, ser in enumerate(chart.plots[0].series):
        role = series_role(ser._element)
        for j in range(start, len(cats)):
            dpt = set_point_fill(ser._element, j, role)
            sc = dpt.find(".//" + A + "schemeClr")
            etree.SubElement(sc, A + "lumMod").set("val", str(lum_mod))
            etree.SubElement(sc, A + "lumOff").set("val", str(lum_off))
            done.append((cats[j], si, role))
    return done


def point_tints(chart):
    """{(series index, point index): (role, lumMod, lumOff)} for tinted points."""
    out = {}
    for si, ser in enumerate(chart.plots[0].series):
        for d in ser._element.findall(C + "dPt"):
            i = d.find(C + "idx"); sc = d.find(".//" + A + "schemeClr")
            if i is None or sc is None:
                continue
            lm = sc.find(A + "lumMod"); lo = sc.find(A + "lumOff")
            if lm is not None:
                out[(si, int(i.get("val")))] = (sc.get("val"), lm.get("val"), lo.get("val") if lo is not None else None)
    return out


def color_waterfall_points(chart, signs, roles):
    """A think-cell waterfall is a stacked column chart of two series: an
    invisible base (series 0, no fill; its first and last points are the
    end columns and carry a fill) and the visible steps (series 1). Colours
    by meaning (owner order 2026-09-16): the end columns take roles["ends"],
    a positive step roles["up"], a negative step roles["down"]. `signs` is
    one of "start", "+", "-", "end" per category. Returns the applied
    (series index, point index, role) list."""
    series = list(chart.plots[0].series)
    if not series:
        raise ValueError("the waterfall chart has no series")
    base = series[0]._element
    steps = series[1]._element if len(series) > 1 else series[0]._element
    done = []
    for i, sign in enumerate(signs):
        if sign in ("start", "end"):
            set_point_fill(base, i, roles["ends"])
            done.append((0, i, roles["ends"]))
        elif sign == "+":
            set_point_fill(steps, i, roles["up"])
            done.append((1 if len(series) > 1 else 0, i, roles["up"]))
        elif sign == "-":
            set_point_fill(steps, i, roles["down"])
            done.append((1 if len(series) > 1 else 0, i, roles["down"]))
    return done



def recolour_point_labels(chart, series_index, idxs, role):
    """The chart's own per-point data labels (c:dLbl) of the given points
    take `role` as their text colour (a theme reference in the label's
    defRPr). think-cell draws most waterfall values as its own text shapes
    (chart_labels.recolour_labels_at handles those); a point whose value is a
    native data label is handled here. Returns the number of labels changed."""
    series = list(chart.plots[0].series)
    if series_index >= len(series):
        return 0
    d = series[series_index]._element.find(C + "dLbls")
    if d is None:
        return 0
    n = 0
    for dl in d.findall(C + "dLbl"):
        idx_el = dl.find(C + "idx")
        if idx_el is None or int(idx_el.get("val")) not in idxs:
            continue
        for rpr in dl.iter(A + "defRPr"):
            for f in rpr.findall(A + "solidFill"):
                rpr.remove(f)
            fill = etree.Element(A + "solidFill")
            etree.SubElement(fill, A + "schemeClr").set("val", role)
            ln = rpr.find(A + "ln")
            (ln.addnext(fill) if ln is not None else rpr.insert(0, fill))
            n += 1
    return n
