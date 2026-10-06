"""think-cell chart labels rewritten AFTER the fill (owner ruling 2026-09-15).

Where the setting lives and why this is the path: docs/THINK_CELL_LABEL_SETTINGS.md.
In short, the number format, the percentage and the series names are settings
of the think-cell object on the master, the .ppttc contract cannot set them,
and they are per-page judgements (the BCM scrap page needs 2.1 / 0.9 / 0.2 and
its percentages). After the fill the labels are ordinary text shapes on the
page, which the pipeline already edits in postprocess. Measured 2026-09-15 on a
built page: a rewritten label ("800.0 (62%)" to "800") opens clean (gate 0
PASS), shows in PowerPoint's own render, stays after the chart is selected
and after the frame is moved (think-cell re-positioned the label boxes and
renamed its frame, the text stayed). think-cell's data model keeps the
template's format, so a re-fill of the same page would print the template
form again; the pipeline never re-fills a finished page, it rebuilds from the
intent and runs this step again.

Three fields on a series unit (page_intent) and the same three as an
edit_page op:

    decimals       auto | 0 | 1   auto: no decimals when every plotted value
                                  (and every column total) is an integer,
                                  otherwise one
    percentages    true | false   default: on for a decomposition of one
                                  total (parts_of_one_total, two or more
                                  rows, no row named as a construction such
                                  as base + range), off otherwise
    series_names   true | false | legend   default true (beside the first
                                  column, the template's placement)
"""
import re
from copy import deepcopy

from lxml import etree

A = "{http://schemas.openxmlformats.org/drawingml/2006/main}"
P = "{http://schemas.openxmlformats.org/presentationml/2006/main}"
C = "{http://schemas.openxmlformats.org/drawingml/2006/chart}"

# a think-cell value label: "800.0", "2,000.0", "0.4" optionally with a
# percentage in brackets on the next line: "800.0(62%)" once the runs are joined
VALUE = re.compile(r"^\s*(-?[\d,]+(?:\.\d+)?)\s*(?:\(\s*(-?[\d.]+)\s*%\s*\))?\s*$")
# a row name that says the stack is a CONSTRUCTION (a base plus a range or a
# delta), where a percentage of the column total means nothing
CONSTRUCTION = re.compile(r"\b(base|range|upper bound|lower bound|delta|uplift|gap|headroom|spread|"
                          r"minimum|maximum|low case|high case|downside|upside)\b", re.I)
DECIMALS_OK = ("auto", 0, 1)
SERIES_NAMES_OK = (True, False, "legend")
LEGEND_PREFIX = "chart_legend_"
SWATCH_W, SWATCH_H = 140487, 128012   # the table legend's swatch (build_table)
LEGEND_PT = 11
LEGEND_GAP = 60000                    # frame bottom to legend row, and swatch to text
LEGEND_ITEM_GAP = 240000
CHAR_EMU_11PT = 72000                 # Arial 11pt average advance, for the item width
FOOTER_RULE_Y = 6453188               # layout LINE shape; the legend must end above it


class ChartLabelError(Exception):
    pass


def normalise_decimals(v):
    """'auto' | 0 | 1 from YAML or a tool argument ('0' and '1' accepted)."""
    if v is None:
        return "auto"
    if isinstance(v, str) and v.strip().lower() == "auto":
        return "auto"
    if isinstance(v, bool):
        return v  # rejected by field_problems
    if isinstance(v, (int, float)) and float(v).is_integer():
        return int(v)
    if isinstance(v, str) and v.strip() in ("0", "1"):
        return int(v.strip())
    return v


def normalise_series_names(v):
    if v is None:
        return True
    if isinstance(v, str):
        low = v.strip().lower()
        if low == "legend":
            return "legend"
        if low in ("true", "yes", "on"):
            return True
        if low in ("false", "no", "off"):
            return False
    return v


def field_problems(where, decimals=None, percentages=None, series_names=None):
    """Plain-text problems for the three fields; empty when they are fine."""
    out = []
    d = normalise_decimals(decimals)
    if d not in DECIMALS_OK:
        out.append("%s: decimals must be auto, 0 or 1 (got %r); auto prints no decimals when every value is an integer" % (where, decimals))
    if percentages is not None and not isinstance(percentages, bool):
        out.append("%s: percentages must be true or false (got %r)" % (where, percentages))
    s = normalise_series_names(series_names)
    if s not in SERIES_NAMES_OK:
        out.append("%s: series_names must be true, false or legend (got %r)" % (where, series_names))
    return out


def fmt(v, decimals):
    return "{:,.{d}f}".format(float(v), d=int(decimals))


def plan_from_series(rows, columns, parts_of_one_total, decimals="auto", percentages=None, series_names=True, share_stack=False):
    """The label plan for one chart, with the default decisions spelled out.

    rows: {series name: [value per column]} in plot order; None or 0 is an
    empty segment (no label). Returns a dict that travels in the spec and the
    slots payload: decimals, percentages, series_names, series, columns,
    values, totals, notes (one line per decision, for the tool return)."""
    rows = {str(k): list(v or []) for k, v in (rows or {}).items()}
    cols = [str(c) for c in (columns or [])]
    values = [float(v) for vals in rows.values() for v in vals if v is not None and v != 0]
    stacked = len(rows) > 1
    totals = []
    if stacked:
        width = max((len(v) for v in rows.values()), default=0)
        totals = [sum(float(v[i] or 0) for v in rows.values() if i < len(v)) for i in range(width)]
        totals = [t for t in totals if t != 0]
    notes = []
    d = normalise_decimals(decimals)
    if d == "auto":
        all_int = all(float(v).is_integer() for v in values + totals)
        d = 0 if all_int else 1
        notes.append("decimals %d (%s)" % (d, "every value is an integer" if all_int else "a value carries a fraction"))
    else:
        notes.append("decimals %d (set in the intent)" % d)
    construction = [rn for rn in rows if CONSTRUCTION.search(rn)]
    if percentages is None:
        if not stacked:
            pct, why = False, "one series"
        elif not parts_of_one_total:
            pct, why = False, "the rows are a comparison, the stack is no total"
        elif construction:
            pct, why = False, "row %r names a construction (a base plus a range), the shares mean nothing" % construction[0]
        else:
            pct, why = True, "the rows are parts of one total"
        notes.append("percentages %s (%s)" % ("on" if pct else "off", why))
    else:
        pct = bool(percentages)
        notes.append("percentages %s (set in the intent)" % ("on" if pct else "off"))
    sn = normalise_series_names(series_names)
    notes.append({True: "series names beside the first column", False: "series names off",
                  "legend": "series names in a legend (under the category labels, else on the header unit line)"}[sn])
    drop_totals = bool(share_stack and stacked)
    if drop_totals:
        # owner ruling 2026-09-16: a share stack always totals 100, the total
        # label carries no information and rises into the chart header
        notes.append("total labels off (a share stack always totals 100)")
    return {"decimals": d, "percentages": pct, "series_names": sn, "series": list(rows), "columns": cols,
            "values": values, "totals": totals, "notes": notes, "drop_totals": drop_totals}


def _text(shape):
    return "".join(t.text or "" for t in shape._element.iter(A + "t"))


def tagged_text_shapes(slide):
    """think-cell's own text shapes (a custDataLst tag) on the slide."""
    return [sh for sh in slide.shapes
            if sh._element.tag == P + "sp" and sh._element.find(".//" + P + "tags") is not None
            and getattr(sh, "has_text_frame", False) and sh.has_text_frame]


def chart_frame(slide):
    for sh in slide.shapes:
        if getattr(sh, "has_chart", False) and sh.has_chart:
            return sh
    return None


def _expected_value(number_text, plan):
    """The intent value a printed label stands for, or None. think-cell
    prints at the template precision (one decimal); a page already rewritten
    prints integers, so both forms are matched."""
    for v in list(plan.get("values") or []) + list(plan.get("totals") or []):
        if number_text in (fmt(v, 1), fmt(v, 0), fmt(v, 2)):
            return v
    return None


def _rewrite_paragraph(para, text, tail=None):
    """One paragraph: keep pPr and endParaRPr, drop think-cell's fields and
    runs, write `text` as a run (and `tail` after a line break) with the
    first run's properties."""
    proto = para.find(".//" + A + "rPr")
    rpr = deepcopy(proto) if proto is not None else etree.Element(A + "rPr")
    rpr.attrib.pop("smtClean", None)
    for child in list(rpr):
        if child.tag == A + "pPr":
            rpr.remove(child)
    end = para.find(A + "endParaRPr")
    for child in list(para):
        if child.tag not in (A + "pPr", A + "endParaRPr"):
            para.remove(child)
    pieces = []
    run = etree.Element(A + "r"); run.append(deepcopy(rpr)); etree.SubElement(run, A + "t").text = text
    pieces.append(run)
    if tail:
        br = etree.Element(A + "br"); br.append(deepcopy(rpr)); pieces.append(br)
        run2 = etree.Element(A + "r"); run2.append(deepcopy(rpr)); etree.SubElement(run2, A + "t").text = tail
        pieces.append(run2)
    for piece in pieces:
        if end is not None:
            end.addprevious(piece)
        else:
            para.append(piece)


def _series_fills(frame):
    """Theme role or hex per series, in plot order, from the chart's own XML."""
    out = []
    for plot in frame.chart.plots:
        for ser in plot.series:
            sppr = ser._element.find(C + "spPr")
            role = None
            if sppr is not None:
                sc = sppr.find(".//" + A + "schemeClr")
                sr = sppr.find(".//" + A + "srgbClr")
                role = ("scheme", sc.get("val")) if sc is not None else (("rgb", sr.get("val")) if sr is not None else None)
            out.append(role)
    return out


_THEME_ENUM = {"accent1": "ACCENT_1", "accent2": "ACCENT_2", "accent3": "ACCENT_3", "accent4": "ACCENT_4",
               "accent5": "ACCENT_5", "accent6": "ACCENT_6", "tx1": "TEXT_1", "tx2": "TEXT_2", "dk1": "TEXT_1",
               "dk2": "TEXT_2", "bg1": "BACKGROUND_1", "bg2": "BACKGROUND_2", "lt1": "BACKGROUND_1", "lt2": "BACKGROUND_2"}


def _remove_legend(slide):
    n = 0
    for sh in list(slide.shapes):
        if sh.name.startswith(LEGEND_PREFIX):
            sh._element.getparent().remove(sh._element); n += 1
    return n


def _draw_legend(slide, plan):
    from pptx.dml.color import RGBColor
    from pptx.enum.dml import MSO_THEME_COLOR
    from pptx.enum.shapes import MSO_SHAPE
    from pptx.enum.text import MSO_ANCHOR
    from pptx.util import Emu, Pt
    frame = chart_frame(slide)
    if frame is None:
        raise ChartLabelError("series_names: legend needs a chart on the page; none found")
    fills = _series_fills(frame)
    names = plan["series"]
    if len(fills) < len(names):
        raise ChartLabelError("legend: the chart carries %d series, the intent names %d (%s)" % (len(fills), len(names), ", ".join(names)))
    row_h = max(SWATCH_H, int(LEGEND_PT * 12700 * 1.2))
    widths = [len(n) * CHAR_EMU_11PT + 2 * 45720 for n in names]
    total_w = sum(SWATCH_W + LEGEND_GAP + w for w in widths) + LEGEND_ITEM_GAP * (len(names) - 1)
    x, y, where = _legend_slot(slide, frame, total_w, row_h)
    made = []
    for i, name in enumerate(names):
        sw = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Emu(x), Emu(y + (row_h - SWATCH_H) // 2), Emu(SWATCH_W), Emu(SWATCH_H))
        sw.name = "%sswatch_%d" % (LEGEND_PREFIX, i + 1)
        sw.line.fill.background(); sw.shadow.inherit = False
        fill = fills[i]
        sw.fill.solid()
        if fill and fill[0] == "scheme" and fill[1] in _THEME_ENUM:
            sw.fill.fore_color.theme_color = getattr(MSO_THEME_COLOR, _THEME_ENUM[fill[1]])
        elif fill and fill[0] == "rgb":
            sw.fill.fore_color.rgb = RGBColor.from_string(fill[1])
        else:
            raise ChartLabelError("legend: series %r has no readable fill on the chart" % name)
        tw = len(name) * CHAR_EMU_11PT + 2 * 45720
        tb = slide.shapes.add_textbox(Emu(x + SWATCH_W + LEGEND_GAP), Emu(y), Emu(tw), Emu(row_h))
        tb.name = "%stext_%d" % (LEGEND_PREFIX, i + 1)
        tf = tb.text_frame
        tf.margin_left = tf.margin_right = Emu(0); tf.margin_top = tf.margin_bottom = Emu(0)
        tf.word_wrap = False; tf.vertical_anchor = MSO_ANCHOR.MIDDLE
        tf.text = name
        for para in tf.paragraphs:
            for run in para.runs:
                run.font.size = Pt(LEGEND_PT); run.font.bold = False
                run.font.color.theme_color = MSO_THEME_COLOR.TEXT_1
        made.append(name)
        x += SWATCH_W + LEGEND_GAP + tw + LEGEND_ITEM_GAP
    return made, where


def _legend_slot(slide, frame, total_w, row_h):
    """Where the legend row goes: (x, y, description). First choice under
    the category labels (measured: a two-line category label reaches
    6324600 EMU on a chart whose frame ends at 5991225, so the frame bottom
    alone is not the floor), else right-aligned on the chart header's unit
    line, clear of every think-cell text shape (the tallest value label
    rises above the frame top). No fit refuses in plain text."""
    texts = tagged_text_shapes(slide)
    boxes = [(sh.left, sh.top, sh.left + sh.width, sh.top + sh.height) for sh in texts]

    def clear(x0, y0, x1, y1):
        return not any(x0 < bx1 and bx0 < x1 and y0 < by1 and by0 < y1 for bx0, by0, bx1, by1 in boxes)

    floor = max([frame.top + frame.height] + [b[3] for b in boxes if b[1] >= frame.top + frame.height - 400000])
    y = floor + LEGEND_GAP
    if y + row_h <= FOOTER_RULE_Y - LEGEND_GAP:
        return frame.left, y, "under the category labels"
    header = next((sh for sh in slide.shapes if sh.name == "slot_left_header"), None)
    if header is not None:
        y = header.top + header.height - row_h
        x = frame.left + frame.width - total_w
        unit_text = header.text_frame.paragraphs[-1].runs[0].text if header.has_text_frame and header.text_frame.paragraphs[-1].runs else ""
        unit_right = header.left + len(unit_text) * 78000 + LEGEND_ITEM_GAP
        if x >= unit_right and clear(x, y, x + total_w, y + row_h):
            return x, y, "right-aligned on the header's unit line"
    raise ChartLabelError("legend: no room under the category labels (they end %d EMU above the footer rule) and the header's unit "
                          "line is taken by a value label; keep the series names (series_names: true) or turn them off (false)"
                          % (FOOTER_RULE_Y - floor))


def format_native_labels(slide, decimals):
    """think-cell draws some charts' value labels as the chart's own data
    labels (measured 2026-09-15 on the waterfall and combination templates):
    per-point c:dLbl elements with their own showVal and numFmt (the
    series-level dLbls carries showVal 0). Those take a number format on the
    chart XML: formatCode 0 or 0.0, not linked to the source. Returns the
    number of point labels formatted."""
    from lxml import etree
    n = 0
    fmt_code = "0" if int(decimals) == 0 else "0." + "0" * int(decimals)

    def _set(el):
        for old in el.findall(C + "numFmt"):
            el.remove(old)
        nf = etree.Element(C + "numFmt", formatCode=fmt_code, sourceLinked="0")
        # schema order inside dLbl / dLbls: idx, delete, layout, tx, numFmt, spPr, txPr, dLblPos, show...
        anchor = None
        for tag in ("tx", "layout", "delete", "idx"):
            anchor = el.find(C + tag)
            if anchor is not None:
                break
        if anchor is not None:
            anchor.addnext(nf)
        else:
            el.insert(0, nf)

    def _shows(el):
        sv = el.find(C + "showVal")
        return sv is not None and sv.get("val") in ("1", "true")

    for sh in slide.shapes:
        if not (getattr(sh, "has_chart", False) and sh.has_chart):
            continue
        for plot in sh.chart.plots:
            for ser in plot.series:
                d = ser._element.find(C + "dLbls")
                if d is None:
                    continue
                if _shows(d):
                    _set(d); n += 1
                for dl in d.findall(C + "dLbl"):
                    if _shows(dl):
                        _set(dl); n += 1
    return n


def recolour_labels_in_columns(slide, columns, from_category, role="dk1"):
    """Forecast columns print lighter (chart_colors.tint_points); the white
    value labels inside them lose contrast, so every tagged value label whose
    centre falls in a forecast column takes `role` (owner order 2026-09-16).
    Columns are located by the category label shapes (tagged text equal to a
    column name). Returns the number of labels recoloured."""
    cats = [str(c) for c in columns]
    if str(from_category) not in cats:
        return 0
    return recolour_labels_at(slide, cats, cats[cats.index(str(from_category)):], role)


def recolour_labels_at(slide, columns, selected, role="dk1"):
    """Every tagged value label whose centre falls in one of the `selected`
    categories takes `role` (a theme colour). Shared by the forecast columns
    and the waterfall increase columns (owner order 2026-09-17: a white label
    on the light green increase column is unreadable, contrast 1.10)."""
    from pptx.enum.dml import MSO_THEME_COLOR
    cats = [str(c) for c in columns]
    chosen = {str(c) for c in selected}
    centres = {}
    for sh in tagged_text_shapes(slide):
        t = _text(sh).strip()
        if t in cats and t not in centres:
            centres[t] = sh.left + sh.width // 2
    if len(centres) < 2:
        return 0
    order = sorted(centres.items(), key=lambda kv: kv[1])
    enum = {"dk1": MSO_THEME_COLOR.TEXT_1, "tx1": MSO_THEME_COLOR.TEXT_1, "dk2": MSO_THEME_COLOR.TEXT_2, "tx2": MSO_THEME_COLOR.TEXT_2}
    n = 0
    for sh in tagged_text_shapes(slide):
        t = _text(sh).strip()
        # think-cell groups thousands with a no-break space ("1 800"): the
        # value test reads the digits without it (measured 2026-09-17)
        t_num = re.sub(r"(?<=\d)[ \xa0\u202f](?=\d)", "", t)
        if not t or t in cats or not VALUE.match(t_num):
            continue
        cx = sh.left + sh.width // 2
        nearest = min(order, key=lambda kv: abs(kv[1] - cx))[0]
        if nearest in chosen:
            # think-cell backs a white label with a box in the segment's own
            # colour (measured 2026-09-16); on a tinted segment that box would
            # stay dark, so the box goes transparent and the text goes dark
            sppr = sh._element.spPr
            for tag in ("solidFill", "gradFill", "pattFill"):
                for el in sppr.findall(A + tag):
                    sppr.remove(el)
            if sppr.find(A + "noFill") is None:
                geom = sppr.find(A + "prstGeom")
                nofill = etree.Element(A + "noFill")
                (geom.addnext(nofill) if geom is not None else sppr.insert(0, nofill))
            for para in sh.text_frame.paragraphs:
                for run in para.runs:
                    run.font.color.theme_color = enum.get(role, MSO_THEME_COLOR.TEXT_1)
                # think-cell writes the value as a field (a:fld) with its own rPr
                for fld in para._p.findall(A + "fld"):
                    rpr = fld.find(A + "rPr")
                    if rpr is not None:
                        for f in rpr.findall(A + "solidFill"):
                            rpr.remove(f)
                        fill = etree.Element(A + "solidFill"); etree.SubElement(fill, A + "schemeClr").set("val", role)
                        # schema: solidFill follows ln (if any) and precedes effectLst / latin
                        ln = rpr.find(A + "ln")
                        (ln.addnext(fill) if ln is not None else rpr.insert(0, fill))
            n += 1
    return n


def ink_run_bottom_in_png(png_path, box, slide_w=12192000, slide_h=6858000, dark=120, cap_emu=0):
    """How far a text box's OWN ink reaches below its bottom edge.

    box is (x0, x1, y0, y1) in EMU. The rows under y1 are walked while they
    still carry ink inside the box's x range; the first clear row is the end
    of that run and its EMU is returned, with a flag saying whether the walk
    hit cap_emu first (owner order 2026-10-06).

    A chart header's second line ends in a bracket on three pages and its
    tail crosses the box edge; on one page the whole second line sits a few
    pixels low. Reading that as the chart's ink reported a collision on
    every build. Ink that is still running at the cap is NOT the header's:
    it is the header and whatever is under it, drawn as one, which is the
    collision the check is for.
    """
    from PIL import Image
    im = Image.open(png_path).convert("L")
    W, H = im.size
    sx, sy = W / float(slide_w), H / float(slide_h)
    px = im.load()
    x0, x1, _y0, y1 = box
    xa, xb = max(0, int(x0 * sx)), min(W - 1, int(x1 * sx))
    stop = min(H, int((y1 + cap_emu) * sy)) if cap_emu else min(H, int(y1 * sy) + 1)
    y = min(H - 1, int(y1 * sy))
    while y < stop:
        if not any(px[x, y] < dark for x in range(xa, xb)):
            return int(y / sy), False
        y += 1
    return int(y / sy), True


def ink_top_in_png(png_path, x0_emu, x1_emu, y0_emu, y1_emu, slide_w=12192000, slide_h=6858000, dark=120,
                   above_box=None, descender_emu=0):
    """The topmost dark pixel inside an x range of a PowerPoint export,
    scanning from y0 down to y1, as EMU; None when nothing is dark. This is
    how a chart whose labels are its own data labels (no position in the
    file) is measured against the header band (owner ruling 2026-09-16).

    above_box ((x0, x1, y0, y1) EMU) names a TEXT BOX that sits above the
    scan: the pixel columns its own glyphs occupy just above the scan's top
    are ignored for descender_emu below it, so the tail of a parenthesis or
    a 'g' is not read as the chart's ink (owner order 2026-10-06 - the
    warning fired on three pages whose header second line ends in
    brackets). Only the header's own columns are blinded, and only inside
    that shallow band: ink anywhere else, or deeper, counts as it did."""
    from PIL import Image
    im = Image.open(png_path).convert("L")
    W, H = im.size
    sx, sy = W / float(slide_w), H / float(slide_h)
    px = im.load()
    xa, xb = max(0, int(x0_emu * sx)), min(W - 1, int(x1_emu * sx))
    y_from = max(0, int(y0_emu * sy))
    blind, band_to = set(), -1
    if above_box and descender_emu > 0:
        bx0, bx1, by0, by1 = above_box
        ba, bb = max(0, int(bx0 * sx)), min(W - 1, int(bx1 * sx))
        rows = [y for y in range(max(0, int(by1 * sy) - 4), min(H, int(by1 * sy) + 1)) if y >= int(by0 * sy)]
        for x in range(ba, bb):
            if any(px[x, y] < dark for y in rows):
                blind.add(x)
        band_to = int((y0_emu + descender_emu) * sy)
    for y in range(y_from, min(H, int(y1_emu * sy))):
        cols = range(xa, xb) if y > band_to else (x for x in range(xa, xb) if x not in blind)
        if any(px[x, y] < dark for x in cols):
            return int(y / sy)
    return None


def column_pitch(slide, columns):
    """The mean distance between adjacent category label centres, in EMU, or
    None when fewer than two of the page's categories are on the slide.

    It is the width a column has to work with, which is what decides whether
    think-cell can put a value label inside its segment (owner order
    2026-10-07). Read from the category labels themselves, so it holds
    whatever the layout's chart frame happens to be.
    """
    cats = [str(c) for c in (columns or [])]
    centres = {}
    for sh in tagged_text_shapes(slide):
        t = _text(sh).strip()
        if t in cats and t not in centres:
            centres[t] = sh.left + sh.width // 2
    xs = sorted(centres.values())
    if len(xs) < 2:
        return None
    return sum(b - a for a, b in zip(xs, xs[1:])) // (len(xs) - 1)


def column_pitch_note(slide, columns, warn_in=0.6):
    """One WARNING line when the columns are too narrow for think-cell to
    keep the labels inside the bars, else None (owner order 2026-10-07).

    Measured 2026-10-06 over eighteen built pages: the labels stayed in their
    segments at a pitch of 0.87, 0.65 and 0.61 in and floated out at 0.55 and
    below, whatever the segment count (3 to 5) and the smallest segment (3 to
    10 percent). Reported, never blocked.
    """
    if not chart_frame(slide):
        return None
    pitch = column_pitch(slide, columns)
    if pitch is None:
        return None
    inches = pitch / 914400.0
    if inches >= float(warn_in):
        return None
    return ("WARNING column pitch %.2f in below %.2f, think-cell may float labels outside the bars: this page draws "
            "%d column(s) and each one is %.2f in wide. The labels then sit above the columns on leader lines. "
            "Drop columns (fewer years, or every other year), or split the series over two pages."
            % (inches, float(warn_in), len(columns or []), inches))


def header_clearance(slide, header_name="slot_left_header", exclude_texts=()):
    """Owner order 2026-09-15: after the fill, the tallest value label against
    the chart header's bottom. Returns (label_top, header_bottom, note).
    label_top is the top of the highest tagged numeric label (category labels
    such as years are excluded through exclude_texts, the plan's columns);
    when the chart prints its labels as native data labels (no tagged numeric
    text), the chart frame top stands in and the note says so."""
    header = next((sh for sh in slide.shapes if sh.name == header_name), None)
    if header is None:
        return None, None, "no chart header on this page"
    hb = header.top + header.height
    # a chart that prints any of its values as its own data labels (per-point
    # c:dLbl with showVal, the waterfall and combination templates) is measured
    # on the export's ink, whatever tagged labels it also carries (owner
    # ruling 2026-09-16: the frame is larger than the drawing, so the frame
    # top over-reports, and the file holds no position for those labels)
    for sh in slide.shapes:
        if getattr(sh, "has_chart", False) and sh.has_chart:
            for dl in sh.chart._chartSpace.iter(C + "dLbl"):
                sv = dl.find(C + "showVal")
                if sv is not None and sv.get("val") in ("1", "true"):
                    return None, hb, "native"
    skip = {str(x) for x in (exclude_texts or ())}
    tops = []
    for sh in tagged_text_shapes(slide):
        t = _text(sh).strip()
        if t and t not in skip and VALUE.match(t):
            tops.append(sh.top)
    if tops:
        return min(tops), hb, "tallest value label"
    frame = chart_frame(slide)
    if frame is None:
        return None, hb, "no chart on this page"
    return None, hb, "native"  # the caller measures the export's ink instead (ink_top_in_png)


def drop_duplicate_column_labels(slide, columns):
    """A ONE-SERIES column chart prints the value twice: think-cell writes the
    segment label inside the column and the column total above it, and with a
    single segment the two carry the same number (owner report 2026-09-17).
    The total goes, the segment label stays - the same reading as every other
    stacked page, and the same family as the share-stack rule.

    Labels are matched to their column by the category label's centre, and
    within a column the TOPMOST of two equal labels is the one above the
    bar. Returns the number removed."""
    cats = [str(c) for c in columns]
    centres = {}
    for sh in tagged_text_shapes(slide):
        t = _text(sh).strip()
        if t in cats and t not in centres:
            centres[t] = sh.left + sh.width // 2
    if len(centres) < 2:
        return 0
    order = sorted(centres.items(), key=lambda kv: kv[1])
    per_column = {}
    for sh in tagged_text_shapes(slide):
        t = _text(sh).strip()
        if not t or t in cats or not VALUE.match(t):
            continue
        cx = sh.left + sh.width // 2
        nearest = min(order, key=lambda kv: abs(kv[1] - cx))[0]
        per_column.setdefault(nearest, []).append((sh.top, t, sh))
    n = 0
    for _col, items in per_column.items():
        items.sort()
        texts = [t for _y, t, _sh in items]
        if len(items) == 2 and texts[0] == texts[1]:
            items[0][2]._element.getparent().remove(items[0][2]._element)
            n += 1
    return n


def chart_values(slide):
    """The chart's own cached series values, in plot order: [[v, ...], ...].

    After someone edits the datasheet in think-cell the bars move, which means
    the CHART PART was rewritten; the labels this pipeline wrote are static
    text and stay as they were. So the chart part is the truth a relabel reads
    (measured 2026-10-06: the cached values of a built page match its
    page_intent exactly, as percentages times one hundred), and think-cell's
    own binary store is never touched.
    """
    frame = chart_frame(slide)
    if frame is None:
        return []
    root = frame.chart._chartSpace
    out = []
    for ser in root.findall(".//" + C + "ser"):
        vals = []
        for pt in ser.findall(".//" + C + "val//" + C + "pt"):
            v = pt.find(C + "v")
            try:
                vals.append(float(v.text))
            except (TypeError, ValueError):
                vals.append(None)
        out.append(vals)
    return out


def labels_by_column(slide, columns):
    """{category label: [(top, text, shape), ...] bottom-up} for the value
    labels, matched to their column by the category label's centre - the same
    grouping drop_duplicate_column_labels and recolour_labels_at use."""
    cats = [str(c) for c in columns]
    centres = {}
    for sh in tagged_text_shapes(slide):
        t = _text(sh).strip()
        if t in cats and t not in centres:
            centres[t] = sh.left + sh.width // 2
    if len(centres) < 2:
        return {}
    order = sorted(centres.items(), key=lambda kv: kv[1])
    per_column = {}
    for sh in tagged_text_shapes(slide):
        t = _text(sh).strip()
        if not t or t in cats or not VALUE.match(t):
            continue
        cx = sh.left + sh.width // 2
        nearest = min(order, key=lambda kv: abs(kv[1] - cx))[0]
        per_column.setdefault(nearest, []).append((sh.top, t, sh))
    for col in per_column:
        per_column[col].sort(key=lambda item: -item[0])  # bottom-up: the first series sits lowest
    return per_column


def match_series(old_rows, new_series):
    """Map each series of the page's own data to the chart part's series.

    think-cell rewrites the chart part when it recalculates and it does NOT
    keep the series in the order the pipeline sent them: measured 2026-10-06,
    a four-series stack came back with the order exactly reversed. So the
    series are matched by their VALUES, point by point - an edited datasheet
    leaves most of the vector alone - and a series that fits two of the
    chart's equally well refuses the page rather than guessing.

    The two sides are not always in the same unit: a page whose unit is a
    share writes 0.06 where the chart holds 6.0 (measured on the BEV page), so
    one factor is tried as well as 1, read from the two sides' totals. The
    factor that agrees on more points wins. Matching by the vectors' SHAPE
    instead was tried and rejected the same day: normalised, trucks and light
    commercial on the demand page look alike, and the matcher swapped them.

    old_rows: [(name, [values])] in the page's own order.
    Returns ({index in old_rows: index in new_series}, problems).
    """
    def _close(a, b):
        return abs(a - b) <= max(1e-6, 1e-3 * max(abs(a), abs(b)))

    def _try(scale):
        out, problems, taken, agreed = {}, [], set(), 0
        for oi, (name, old) in enumerate(old_rows):
            o = [float(x) * scale for x in old]
            scores = sorted(((sum(1 for a, b in zip(o, new) if _close(a, b)), ni)
                             for ni, new in enumerate(new_series)
                             if ni not in taken and len(new) == len(o)), reverse=True)
            if not scores:
                problems.append("series %r has no counterpart of the same length in the chart" % name)
                continue
            best = scores[0]
            second = scores[1] if len(scores) > 1 else (-1, None)
            if best[0] == 0 or best[0] == second[0]:
                problems.append("series %r fits %s of the chart's series equally well (%d of %d point(s) each); the "
                                "labels cannot be mapped to the data"
                                % (name, "none" if best[0] == 0 else "two", best[0], len(o)))
                continue
            out[oi] = best[1]
            taken.add(best[1])
            agreed += best[0]
        return out, problems, agreed

    tot_old = sum(abs(float(x)) for _n, row in old_rows for x in row)
    tot_new = sum(abs(float(x)) for row in new_series for x in row)
    scales = [1.0]
    if tot_old and abs(tot_new / tot_old - 1.0) > 1e-6:
        scales.append(tot_new / tot_old)
    tried = [_try(k) for k in scales]
    clean = [t for t in tried if not t[1]]
    out, problems, _ = max(clean or tried, key=lambda t: (not t[1], t[2]))
    return out, problems

def relabel_from_chart(slide, columns, old_rows, decimals=0, percentages=False):
    """Rewrite the static value labels from the chart's CURRENT data (owner
    order 2026-10-06). Returns (changes, problems); changes are
    (column, old, new) triples and a problem stops the whole write.

    Two mappings have to hold, and they are established separately.

    The chart part's SERIES are matched to the page's own rows by their values
    (match_series), never by their order in the part: measured 2026-10-06,
    after a .ppttc re-send think-cell wrote the four series back in exactly the
    reverse order, so reading the part top to bottom would have printed the
    smallest segment's number on the largest segment.

    A LABEL is matched to its column by the category label's centre and to its
    segment by its position in the column, bottom-up, which is the stack order.
    Measured on the same re-sent file: think-cell re-lays the labels at a fixed
    pitch, so the gaps between them no longer follow the segments, but their
    order bottom-up still does. The order is cross-checked against what each
    label still says wherever it still says the value it was built with, and a
    label that carries another segment's old value refuses the whole page.

    old_rows: [(series name, [values as the page was built])], in page order.
    """
    series_vals = chart_values(slide)
    if not series_vals:
        return [], ["the page carries no chart"]
    per_column = labels_by_column(slide, columns)
    if not per_column:
        return [], ["the chart's category labels could not be read, so no label can be placed"]
    mapping, problems = match_series(old_rows, series_vals)
    if problems:
        return [], problems
    # the page's own data and the chart's are not always in the same unit (a
    # page whose unit is a share writes 0.06 and the chart holds 6.0), and the
    # cross-check below compares the label's text with the page's values, so
    # one factor is read from the matched pairs: the median of new over old,
    # which an edited cell or two cannot move
    ratios = sorted(float(series_vals[mapping[oi]][ci]) / float(row[ci])
                    for oi, (_n, row) in enumerate(old_rows) if oi in mapping
                    for ci in range(len(row))
                    if ci < len(series_vals[mapping[oi]]) and float(row[ci]) != 0)
    scale = ratios[len(ratios) // 2] if ratios else 1.0
    cols = [str(c) for c in columns]
    planned = []
    for ci, col in enumerate(cols):
        olds = [float(row[ci]) * scale for _n, row in old_rows if ci < len(row)]
        news = [float(series_vals[mapping[oi]][ci]) for oi in range(len(old_rows))
                if oi in mapping and ci < len(series_vals[mapping[oi]])]
        if len(olds) != len(news):
            problems.append("column %r: %d value(s) in the page's data, %d in the chart" % (col, len(olds), len(news)))
            continue
        items = per_column.get(col) or []
        if len(items) == len(news):
            wanted, totals = news, [sum(news)] * len(news)
        elif len(items) == len(news) + 1:
            wanted, totals = news + [sum(news)], [sum(news)] * len(news) + [None]
        else:
            problems.append("column %r carries %d value label(s) for %d segment(s); the labels cannot be matched to "
                            "the data" % (col, len(items), len(news)))
            continue
        for slot, ((top, text, sh), v, total) in enumerate(zip(items, wanted, totals)):
            m = VALUE.match(text)
            if not m:
                continue
            here = fmt(olds[slot], 0) if slot < len(olds) else fmt(sum(olds), 0)
            if m.group(1) != here:
                elsewhere = [i for i, o in enumerate(olds) if fmt(o, 0) == m.group(1) and fmt(o, 0) != here]
                if elsewhere:
                    problems.append("column %r: the label in stack position %d says %s, which is segment %d's value, "
                                    "so the labels are no longer in stack order; nothing was written"
                                    % (col, slot + 1, m.group(1), elsewhere[0] + 1))
                    continue
            pct = "%d" % round(100.0 * v / total) if (percentages and total) else None
            new = fmt(v, decimals)
            shown = new + (" (%s%%)" % pct if pct else "")
            # the label prints the percentage on a second line, so the shape's
            # text is compared through the parse, never by rebuilding the string
            planned.append((col, text, shown, sh, new, pct, m.group(1), m.group(2)))
    if problems:
        return [], problems
    changes = []
    for col, old, shown, sh, new, pct, had, had_pct in planned:
        if had == new and (had_pct or None) == (pct or None):
            continue
        paras = list(sh.text_frame.paragraphs)
        for extra in paras[1:]:
            extra._p.getparent().remove(extra._p)
        _rewrite_paragraph(paras[0]._p, new, ("(%s%%)" % pct) if pct else None)
        changes.append((col, old, shown))
    return changes, []

def apply(slide, plan):
    """Rewrite the labels on `slide` per `plan`. Returns report lines; raises
    ChartLabelError (plain text) when a label cannot be matched to the intent."""
    lines = []
    columns = set(plan.get("columns") or [])
    series = set(plan.get("series") or [])
    d = int(plan.get("decimals", 1))
    pct_on = bool(plan.get("percentages"))
    sn = normalise_series_names(plan.get("series_names", True))
    n_values, n_pct_dropped, n_pct_absent, n_series, n_totals_dropped = 0, 0, 0, 0, 0
    for sh in tagged_text_shapes(slide):
        txt = _text(sh)
        if not txt.strip():
            continue
        if txt in columns:
            continue
        if txt in series:
            if sn is not True:
                sh._element.getparent().remove(sh._element); n_series += 1
            continue
        m = VALUE.match(txt)
        if not m:
            continue
        v = _expected_value(m.group(1), plan)
        if v is None:
            raise ChartLabelError("value label %r on the chart matches no value of the intent (values %s, totals %s); labels were not rewritten"
                                  % (txt, [fmt(x, 1) for x in plan.get("values") or []], [fmt(x, 1) for x in plan.get("totals") or []]))
        if plan.get("drop_totals") and m.group(2) is None and any(m.group(1) in (fmt(t, 1), fmt(t, 0), fmt(t, 2)) for t in plan.get("totals") or []) \
                and not any(m.group(1) in (fmt(x, 1), fmt(x, 0), fmt(x, 2)) for x in plan.get("values") or []):
            sh._element.getparent().remove(sh._element); n_totals_dropped += 1
            continue
        pct = m.group(2)
        tail = None
        if pct is not None and pct_on:
            tail = "(%s%%)" % pct
        elif pct is not None:
            n_pct_dropped += 1
        elif pct_on and v not in (plan.get("totals") or []):
            n_pct_absent += 1  # a segment label without a percentage while percentages are wanted (totals never carry one)
        paras = list(sh.text_frame.paragraphs)
        for extra in paras[1:]:
            extra._p.getparent().remove(extra._p)
        _rewrite_paragraph(paras[0]._p, fmt(v, d), tail)
        n_values += 1
    lines.append("%d value label(s) printed with %d decimal(s)%s" % (n_values, d,
                 ", percentages kept" if pct_on and n_pct_dropped == 0 and n_pct_absent == 0 else
                 (", %d percentage(s) dropped" % n_pct_dropped if n_pct_dropped else
                  (", the template prints no percentage on this chart" if n_pct_absent else ""))))
    if sn is not True:
        lines.append("%d series name label(s) removed" % n_series)
    if plan.get("drop_totals"):
        lines.append("%d total label(s) removed (a share stack always totals 100)" % n_totals_dropped)
    if len(plan.get("series") or []) == 1:
        # one series: the column total repeats the only segment's value
        n_dup = drop_duplicate_column_labels(slide, plan.get("columns") or [])
        if n_dup:
            lines.append("%d duplicate total label(s) removed (one series: the total above the column repeats the segment)" % n_dup)
    n_native = format_native_labels(slide, d)
    if n_native:
        lines.append("%d of the chart's own data labels: number format %s on the chart%s"
                     % (n_native, "0" if d == 0 else "0." + "0" * d,
                        "" if d == 0 else " (the decimal separator follows PowerPoint's locale, a comma on a French install; measured 2026-09-15, a locale tag in the format does not change it)"))
    _remove_legend(slide)
    if sn == "legend":
        made, where = _draw_legend(slide, plan)
        lines.append("legend %s: %s" % (where, ", ".join(made)))
    return lines


def verify(slide, plan):
    """Read the slide back against the plan. Returns problems (empty = clean)."""
    problems = []
    columns = set(plan.get("columns") or [])
    series = set(plan.get("series") or [])
    d = int(plan.get("decimals", 1))
    pct_on = bool(plan.get("percentages"))
    sn = normalise_series_names(plan.get("series_names", True))
    seen_series = 0
    for sh in tagged_text_shapes(slide):
        txt = _text(sh)
        if txt in columns or not txt.strip():
            continue
        if txt in series:
            seen_series += 1
            continue
        m = VALUE.match(txt)
        if not m:
            continue
        num = m.group(1)
        if ("." in num) != (d > 0) or ("." in num and len(num.split(".")[1]) != d):
            problems.append("label %r does not print %d decimal(s)" % (txt, d))
        if m.group(2) is not None and not pct_on:
            problems.append("label %r still carries a percentage" % txt)
    if sn is not True and seen_series:
        problems.append("%d series name label(s) still on the chart" % seen_series)
    if plan.get("drop_totals"):
        for sh in tagged_text_shapes(slide):
            t = _text(sh).strip(); m = VALUE.match(t) if t and t not in columns else None
            if m and m.group(2) is None and any(m.group(1) in (fmt(x, 1), fmt(x, 0), fmt(x, 2)) for x in plan.get("totals") or []) \
                    and not any(m.group(1) in (fmt(x, 1), fmt(x, 0), fmt(x, 2)) for x in plan.get("values") or []):
                problems.append("total label %r still on the share stack" % t)
    legend = [sh for sh in slide.shapes if sh.name.startswith(LEGEND_PREFIX + "text_")]
    if sn == "legend" and len(legend) != len(series):
        problems.append("legend has %d entries, the chart has %d series" % (len(legend), len(series)))
    if sn != "legend" and legend:
        problems.append("a legend is on the page although series_names is %r" % sn)
    return problems


def apply_to_file(path, plan):
    """Open, rewrite, save, reopen and verify. Returns report lines."""
    from pptx import Presentation
    prs = Presentation(str(path))
    lines = apply(prs.slides[0], plan)
    prs.save(str(path))
    problems = verify(Presentation(str(path)).slides[0], plan)
    if problems:
        raise ChartLabelError("read-back after the label rewrite: " + "; ".join(problems))
    lines.append("read back on the file: labels as planned")
    return lines
