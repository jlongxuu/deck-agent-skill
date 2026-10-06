"""PageSpec plus mapping to a .ppttc payload and a postprocess slot file.

This module performs format conversion only. It makes no content judgement: it
does not shorten text, choose layouts, or decide what a page should say. Those
belong to the model layer in Phase 3.

Two outputs, because the pipeline has two passes.

    render_page(spec, mapping, registry) -> PageRender
        .ppttc_element   one entry of the top-level .ppttc array
        .slots           what postprocess.py needs to fill the text shapes

The .ppttc top level is an array of {template, data} objects, so single-page
mode writes a one-element array and deck mode concatenates. That is the whole
difference between the two, which is why build_deck needs no rendering changes.

Datasheet layout for a stacked column, confirmed in Phase 0:

    row 0    [null, category, category, category]
    row i    [{"string": series_name}, value, value, value]

Rows are stack segments, columns are categories. Cells carry exactly one of
string, number, percentage or date. Row 1 renders at the top of the stack, so
a mapping with stack_from: bottom reverses the claim's row order.
"""

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from schemas.models import (
    ChartElement,
    ClaimRef,
    LayoutMapping,
    PageSpec,
    SeriesClaim,
    StackFrom,
    TextBlock,
    TextElement,
)


@dataclass
class PageRender:
    ppttc_element: Dict[str, Any]
    slots: Dict[str, Any]
    claims_used: List[str] = field(default_factory=list)


class RenderError(Exception):
    pass


# Text roles that carry the page's body copy - the ones a content size applies to
BODY_ROLES = {"column_body", "insights_body", "row_body", "deliverable_outline",
              "priorities_sidebar", "row_cell", "case_intro"}


# ---------------------------------------------------------------------------
# cells
# ---------------------------------------------------------------------------


def _category_cell(value: Any) -> Dict[str, Any]:
    """Category labels.

    Phase 0 finding F4: the think-cell datasheet stores the BCM year categories
    as numbers, so numeric categories are emitted as numbers and anything else
    as a string. Dates are never inferred.
    """
    if isinstance(value, bool):
        raise RenderError("category %r is a boolean" % value)
    if isinstance(value, (int, float)):
        return {"number": value}
    return {"string": str(value)}


def _value_cell(value: Optional[float], cell_type: str, scale: float) -> Optional[Dict[str, Any]]:
    if value is None:
        return None
    return {cell_type: value * scale}
# Value-label precision (checked 2026-09-10): the .ppttc cell format has no
# number-format key (string / number / date / percentage / fill only), the
# chart part's numFmt is "General" with integer caches, and the label text
# "250.0" is a think-cell field on the slide drawn from the TEMPLATE chart's
# own label format. It is a think-cell UI setting on the template chart, i.e.
# a master-session act - not settable from the generation side.


# ---------------------------------------------------------------------------
# charts
# ---------------------------------------------------------------------------


def chartability_problem(claim) -> Optional[str]:
    """THE chartability judgement, template-independent half (owner
    ruling 2026-09-06, carrier-layer equivalence: chart_picker and
    render used to hold separate copies of this fact - the p06/c207
    interception was the picker choosing what the renderer refuses.
    One function, two callers: series_to_table raises on it, the picker
    filters candidates with it). Returns None if chartable, else the
    reason."""
    if getattr(claim, "type", "") != "series":
        return "claim %s is not a series" % claim.id
    if claim.series_kind is None:
        return ("claim %s has no series_kind - declare decomposition "
                "(parts of one whole, may stack) or comparison (parallel "
                "peers, never stacks). No default: a stacked comparison "
                "draws a total that exists nowhere (the p08/p10 case, "
                "2026-08-31)." % claim.id)
    if (claim.series_kind == "comparison" and len(claim.rows) > 1
            and len(claim.columns) > 1):
        return ("claim %s is a comparison with %d rows x %d columns. "
                "Multi-column comparisons cannot be charted: a clustered "
                "form does not exist in the library, and if the columns "
                "are low/high bounds (a band), stacking would ADD the "
                "bounds - extract bands as value/value_high scalars and "
                "use a table layout instead."
                % (claim.id, len(claim.rows), len(claim.columns)))
    return None


THEME_ROLES = ("tx1", "tx2", "bg1", "bg2", "accent1", "accent2", "accent3", "accent4", "accent5", "accent6", "dk1", "dk2", "lt1", "lt2")
_ROLE_ALIAS = {"tx1": "dk1", "tx2": "dk2", "bg1": "lt1", "bg2": "lt2"}


def resolve_theme_roles(colors, template_file):
    """{category: theme role} -> {category: hex} through the template's own
    theme (brand/dwdg/<template_file>). Only theme roles are accepted."""
    from pathlib import Path as _P
    from qa.qa_brand import read_theme
    bad = [r for r in colors.values() if r not in THEME_ROLES]
    if bad:
        raise RenderError("chart colors take theme roles only (%s); got %s" % (", ".join(THEME_ROLES), bad))
    tpl = _P(template_file)
    if not tpl.is_absolute():
        tpl = _P(__file__).resolve().parents[1] / "brand" / "dwdg" / tpl
    scheme, _ = read_theme(str(tpl))
    return {str(k): scheme[_ROLE_ALIAS.get(v, v)].upper() for k, v in colors.items()}


def series_to_table(claim: SeriesClaim, element: ChartElement, fills: Optional[Dict[str, str]] = None) -> List[List[Any]]:
    cell_type = claim.cell_type()
    scale = claim.scale()

    problem = None if str(element.chart_type) == "combo_column_line" else chartability_problem(claim)
    # a combination chart (owner order 2026-09-15) draws its rows as columns
    # plus one line on a shared axis: the rows are neither a stack nor a
    # banded comparison, so the multi-column comparison refusal does not apply
    if problem:
        raise RenderError(problem)
    if claim.series_kind == "comparison" and len(claim.rows) > 1:
        if len(claim.columns) == 1:
            # transpose deterministically: peers become categories, the one
            # measured dimension becomes the single series. No stacking, no
            # drawn total - which is the point.
            names = list(claim.rows)
            new_claim = claim.model_copy(update={
                "columns": names,
                "rows": {str(claim.columns[0]): [claim.rows[n][0] for n in names]},
            })
            claim = new_claim
        # the N x M / banded-comparison refusal now lives in
        # chartability_problem above (shared with chart_picker); a
        # single-row comparison passes through unchanged, and BQ3 bars
        # two_point at picker level - render does not duplicate that rule.

    if str(element.chart_type).startswith("stacked") \
            and claim.series_kind == "decomposition":
        # CA2-B, enforced at last (A-table batch 1, owner 2026-08-31): the
        # rule sat in stacked_column's when_to_use prose with no consumer.
        # As-practiced cap is NINE segments (c213, the reference page,
        # ships nine including its Other row); tc floats labels of
        # segments under ~4 percent, tolerated for ONE, aggregated when
        # SEVERAL (>=2) fall under it in any column.
        if len(claim.rows) > 9:
            raise RenderError(
                "claim %s stacks %d segments - the CA2-B cap is 9 "
                "(as practiced by c213). Aggregate the smallest rows into "
                "an Other row first (s18 rules, membership in the note)."
                % (claim.id, len(claim.rows)))
        names = list(claim.rows)
        ncols = len(claim.columns)
        for ci in range(ncols):
            colvals = [claim.rows[n][ci] for n in names]
            tot = sum(colvals)
            if tot > 0:
                small = [n for n, v in zip(names, colvals) if v / tot < 0.04]
                if len(small) >= 2:
                    raise RenderError(
                        "claim %s: %d segments under 4 percent of column %d "
                        "(%s) - tc floats their labels; aggregate them into "
                        "an Other row (CA2-B / s18)."
                        % (claim.id, len(small), ci + 1, ", ".join(small)))

    if element.max_series is not None and len(claim.rows) > element.max_series:
        raise RenderError(
            "claim %s carries %d series rows but %r holds %d placeholder "
            "series AS BUILT - think-cell drops the overflow SILENTLY "
            "(2026-08-31 finding). Aggregate rows (s18 Other rules) or "
            "transpose (c240 precedent) before charting."
            % (claim.id, len(claim.rows), element.tc_name, element.max_series))

    names = list(claim.rows)
    if element.stack_from is StackFrom.BOTTOM:
        names.reverse()

    table: List[List[Any]] = [[None] + [_category_cell(c) for c in claim.columns]]
    width = len(claim.columns)
    if str(element.chart_type) == "waterfall":
        # owner order 2026-09-15: one datasheet row; the steps are the
        # signed values as given (a zero step stays a null, empty cell); the
        # last cell is think-cell's `e` (equals) when the claim marks the end
        # column as the computed total. Measured 2026-09-15 on master page
        # 19: {"string": "e"} through the .ppttc reaches think-cell as the
        # equals marker and the total column prints start plus steps.
        if len(names) != 1:
            raise RenderError("claim %s: a waterfall takes exactly one series row, this claim has %d" % (claim.id, len(names)))
        values = claim.rows[names[0]]
        cells = [_value_cell(None if (isinstance(v, (int, float)) and not isinstance(v, bool) and v == 0) else v, cell_type, scale)
                 for v in values]
        if getattr(claim, "waterfall_total", False):
            cells[-1] = {"string": "e"}
        # no series name on a waterfall: think-cell reserves a gutter left of the
        # plot for the series label and a long caption there squeezes the columns
        # into the right half of the frame (measured 2026-09-15); the header
        # carries the caption
        table.append([{"string": ""}] + cells)
        return table
    for name in names:
        values = claim.rows[name]
        if len(values) != width:
            raise RenderError(
                "claim %s: series %r has %d values, columns has %d"
                % (claim.id, name, len(values), width)
            )
        # a zero segment carries no meaning on a stacked column (owner
        # ruling 2026-09-15): the cell stays empty so think-cell prints no
        # "0.0 (0%)" label; the other segments keep their names and colours
        cells = [_value_cell(None if (isinstance(v, (int, float)) and not isinstance(v, bool) and v == 0) else v, cell_type, scale)
                 for v in values]  # None -> JSON null, the empty cell the .ppttc already uses
        if fills:
            # think-cell .ppttc: a cell may carry "fill": "#RRGGBB" beside
            # its value - the segment of that category takes the colour
            for ci, cat in enumerate(claim.columns):
                hexv = fills.get(str(cat))
                if hexv and isinstance(cells[ci], dict):
                    cells[ci] = dict(cells[ci], fill="#" + hexv.lstrip("#").upper())
        table.append([{"string": name}] + cells)

    widths = {len(row) for row in table}
    if len(widths) != 1:
        raise RenderError("claim %s: built ragged table, widths %s" % (claim.id, sorted(widths)))
    return table


# ---------------------------------------------------------------------------
# text
# ---------------------------------------------------------------------------


def _blocks_from_value(value: Any) -> List[Dict[str, Any]]:
    """Normalise any text slot value into a block sequence."""
    if isinstance(value, str):
        return [{"style": "body", "text": value}]
    if isinstance(value, list):
        out = []
        for block in value:
            if isinstance(block, TextBlock):
                out.append(block.model_dump(exclude_none=True))
            elif isinstance(block, dict):
                out.append(TextBlock(**block).model_dump(exclude_none=True))
            else:
                raise RenderError("text slot holds %r, expected a block" % type(block))
        return out
    raise RenderError("text slot holds %r, expected a string or a block list" % type(value))


def estimate_lines(blocks: List[Dict[str, Any]], chars_per_line: int) -> int:
    """Rough rendered line count.

    The constants come from measuring the BCM slide 7 layout and are an
    estimate, not font metrics. Good enough to catch the overflow class of
    error, not good enough to certify a page fits.
    """
    lines = 0
    for block in blocks:
        if block.get("style") == "gap":
            lines += 1
            continue
        if block.get("runs"):
            length = sum(len(r.get("text", "")) for r in block["runs"])
        else:
            length = len(block.get("text", ""))
        lines += max(1, -(-length // chars_per_line))
    return lines


def check_capacity(slot: str, element: TextElement, blocks: List[Dict[str, Any]]) -> List[str]:
    warnings: List[str] = []

    if element.max_chars is not None:
        total = 0
        for block in blocks:
            if block.get("runs"):
                total += sum(len(r.get("text", "")) for r in block["runs"])
            else:
                total += len(block.get("text", "") or "")
        if total > element.max_chars:
            # BLOCKING since 2026-09-07 (owner ruling): this ran as a
            # warning and really let a 176-char title through a 160 cap
            # (p09) - a warning-channel assertion is no assertion. The
            # renderer refuses; shorten the copy or raise the declared cap.
            # EXCEPT the footnote slot: its capacity authority is the
            # 2026-09-03 owner ruling (overflow EXTENDS the box, goes on
            # the manual finish list, "sources and mandatory notes always
            # stay" - the consultant owns the final layout call). Blocking
            # here would contradict that standing ruling, so the footnote
            # keeps the warning that feeds that mechanism. Collision of
            # the two rulings reported to the owner 2026-09-07.
            if slot == "footnote":
                warnings.append(
                    "slot %r: %d characters exceeds max_chars %d "
                    "(footnote overflow mechanism owns the outcome)"
                    % (slot, total, element.max_chars)
                )
            else:
                raise RenderError(
                    "slot %r: %d characters exceeds max_chars %d"
                    % (slot, total, element.max_chars)
                )

    if element.max_lines is not None:
        cpl = element.chars_per_line or 45
        lines = estimate_lines(blocks, cpl)
        if lines > element.max_lines:
            warnings.append(
                "slot %r: about %d rendered lines exceeds max_lines %d"
                % (slot, lines, element.max_lines)
            )
    return warnings


# ---------------------------------------------------------------------------
# page
# ---------------------------------------------------------------------------


def render_page(spec: PageSpec, mapping: LayoutMapping, registry: Dict[str, Any]) -> PageRender:
    data: List[Dict[str, Any]] = []
    slots: Dict[str, Any] = {}
    claims_used: List[str] = []
    warnings: List[str] = []
    chart_colors: List[Dict[str, Any]] = []
    chart_forecast: List[Dict[str, Any]] = []
    waterfall_colors: List[Dict[str, Any]] = []

    unknown = set(spec.slots) - set(mapping.elements) - {"title", "footnote"}
    if unknown:
        raise RenderError(
            "spec slots not in mapping for layout %r: %s" % (spec.layout, sorted(unknown))
        )

    values: Dict[str, Any] = dict(spec.slots)
    values.setdefault("title", spec.title)
    if spec.footnote != "auto":
        values.setdefault("footnote", spec.footnote)

    for slot, element in mapping.elements.items():
        if getattr(element, "kind", None) == "table_region":
            # not a content slot: the rectangle declares the table's
            # area; engine/build_table.py consumes and deletes it
            continue
        if slot not in values:
            if isinstance(element, TextElement) and slot == "footnote":
                # footnote: auto is assembled by resolve.py in Phase 2.
                continue
            if getattr(element, "shape_name", None) in (getattr(spec, "remove_shapes", None) or []):
                continue  # the page removes this shape (table_block unused rows)
            if getattr(element, "clone_of", None):
                continue  # a clone-only element (fifth profile row) exists only on the page that clones it
            raise RenderError("layout %r requires slot %r" % (spec.layout, slot))

        value = values[slot]

        if isinstance(element, ChartElement):
            if isinstance(value, ClaimRef):
                claim_id = value.claim
            elif isinstance(value, dict) and "claim" in value:
                claim_id = value["claim"]
            else:
                raise RenderError("slot %r must reference a claim, got %r" % (slot, value))
            if claim_id not in registry:
                raise RenderError("slot %r references unknown claim %r" % (slot, claim_id))
            claim = registry[claim_id]
            if not isinstance(claim, SeriesClaim):
                raise RenderError(
                    "slot %r needs a series claim, %s is %s" % (slot, claim_id, claim.type)
                )
            fills = None
            _colors = getattr(value, "colors", None) or (value.get("colors") if isinstance(value, dict) else None)
            if _colors:
                fills = resolve_theme_roles(_colors, mapping.template_file)
            _table = series_to_table(claim, element, fills=fills)
            data.append({"name": element.tc_name, "table": _table})
            _cats = [str(c.get("string", c.get("number", c))) if isinstance(c, dict) else str(c) for c in _table[0][1:]]
            if _colors:
                # measured 2026-09-13: think-cell ignores the .ppttc "fill" key
                # on this install, so the colour is also applied AFTER the fill
                # on the chart's own data points (build_page, standalone);
                # the category order is the table's header row as built
                chart_colors.append({"tc_name": element.tc_name, "categories": _cats, "colors": dict(_colors)})
            _wc = value.get("waterfall_colors") if isinstance(value, dict) else getattr(value, "waterfall_colors", None)
            if _wc:
                # owner order 2026-09-16: end columns, increases and decreases
                # in fixed roles (build_page, standalone)
                waterfall_colors.append({"tc_name": element.tc_name, "roles": dict(_wc["roles"]), "signs": list(_wc["signs"]),
                                         # label colour per role and the step names that locate the columns (2026-09-17)
                                         "categories": [str(c) for c in (_wc.get("categories") or [])],
                                         "label_roles": dict(_wc.get("label_roles") or {})})
            _fc = value.get("forecast_from") if isinstance(value, dict) else getattr(value, "forecast_from", None)
            if _fc is not None:
                # owner order 2026-09-16: the columns from this category on are
                # forecast and print lighter (build_page, standalone)
                chart_forecast.append({"tc_name": element.tc_name, "categories": _cats, "from": str(_fc)})
            claims_used.append(claim_id)
            continue

        blocks = _blocks_from_value(value)
        warnings.extend(check_capacity(slot, element, blocks))
        # CE2: content-weighted entry spacing. Leftover capacity is split
        # equally across the gap paragraphs (head stays tight against its
        # own body), capped at 36pt per gap - three short insights pulling
        # an inch-wide seam looks worse than bottom whitespace, so the
        # remainder falls to the bottom. Deterministic from content, so
        # identical content always renders identical spacing (3.2 holds).
        if element.max_lines and element.chars_per_line:
            gaps = [b for b in blocks if b.get("style") == "gap"]
            if gaps:
                used = estimate_lines(blocks, element.chars_per_line)
                leftover = element.max_lines - used
                if leftover > 0:
                    per_gap = min(36, round(leftover * 14.1 / len(gaps)))
                    for g in gaps:
                        g["space_pts"] = per_gap
        for block in blocks:
            if block.get("claim"):
                claims_used.append(block["claim"])
        slots[element.shape_name] = blocks

    # blank_on_build (P1, 2026-08-31): unmapped stray shapes cleared on
    # every build. ZERO-WIDTH SPACE, not empty: a true placeholder with no
    # text renders its master prompt in the editing view and trips the
    # empty-placeholder QA - U+200B suppresses the prompt invisibly. The
    # real fix (delete in the master) is banked for the master session.
    for shape_name in mapping.blank_on_build():
        slots.setdefault(shape_name, [
            {"style": "body", "runs": [{"text": "\u200b", "superscript": False}]}])

    element_out = {"template": mapping.template_file, "data": data}
    render = PageRender(ppttc_element=element_out, slots=slots, claims_used=claims_used)
    donors = {e.shape_name: mapping.elements[e.bullets_from].shape_name
              for e in mapping.elements.values()
              if getattr(e, "bullets_from", None)
              and getattr(e, "shape_name", None)
              and getattr(mapping.elements.get(e.bullets_from), "shape_name", None)}
    fonts = {el.shape_name: el.font_size
             for el in mapping.text_elements().values()
             if getattr(el, "font_size", None)}
    # content size by space (owner ruling 2026-09-10): the spec may carry
    # one content size for the page; body slots without a declared size take
    # it (title, headers, footnote and declared slots are untouched)
    _cpt = getattr(spec, "content_pt", None)
    if _cpt:
        _cslots = getattr(spec, "content_slots", None)
        for key, el in mapping.text_elements().items():
            in_band = key in _cslots if _cslots is not None else getattr(el, "role", None) in BODY_ROLES
            if in_band and not getattr(el, "font_size", None) \
                    and not getattr(el, "font_sizes", None) and el.shape_name in slots:
                fonts[el.shape_name] = float(_cpt)
    # paragraph spacing that scales with the content size (owner order
    # 2026-10-06): a slot whose mapping declares the size its template
    # spacing was set for carries the ratio onto the page, so the spacing
    # the line model counted is the spacing PowerPoint draws
    para_spacing = {}
    if _cpt:
        for key, el in mapping.text_elements().items():
            ref = getattr(el, "spacing_ref_pt", None)
            if ref and el.shape_name in slots and float(ref) != float(_cpt):
                para_spacing[el.shape_name] = float(_cpt) / float(ref)
    render.slots = {"shapes": slots, "warnings": warnings, "fonts": fonts,
                    **({"para_spacing": para_spacing} if para_spacing else {}),
                    "remove": list(mapping.remove_on_build())
                    + [x for x in (getattr(spec, "remove_shapes", None) or [])
                       if x not in mapping.remove_on_build()],
                    "bullet_donors": donors}
    # page-set shape geometry and cell text formatting (table_block, 2026-09-10/11);
    # absent on every other page so the payload is unchanged there
    if getattr(spec, "geometry", None):
        render.slots["geometry"] = dict(spec.geometry)
    if getattr(spec, "text_format", None):
        render.slots["text_format"] = {k: dict(v) for k, v in spec.text_format.items()}
    if getattr(spec, "shape_fills", None):
        render.slots["shape_fills"] = dict(spec.shape_fills)
    # the fifth profile row is cloned from the master's fourth at build time
    # (owner ruling 2026-09-15). The spec carried the pairs and build_page
    # looks for them in the payload; this line was missing, so the clone never
    # ran and the text pass died on the shapes it was promised (2026-09-17).
    if getattr(spec, "clone_shapes", None):
        render.slots["clone_shapes"] = [dict(c) for c in spec.clone_shapes]
    if getattr(spec, "shift_shapes", None):
        render.slots["shift_shapes"] = [dict(c) for c in spec.shift_shapes]
    if chart_colors:
        render.slots["chart_colors"] = chart_colors
    if waterfall_colors:
        render.slots["waterfall_colors"] = waterfall_colors
    if chart_forecast:
        render.slots["chart_forecast"] = chart_forecast
    if getattr(spec, "chart_labels", None):
        render.slots["chart_labels"] = dict(spec.chart_labels)
    return render


PPTTC_CELL_KEYS = ("string", "number", "percentage", "date")


def validate_ppttc(doc: Any) -> List[str]:
    """The .ppttc contract as think-cell enforces it (owner ruling 2026-09-15:
    checked on our side before the file is handed over, so no think-cell
    dialog ever appears). Every data cell is null (an empty cell: measured
    2026-09-15, think-cell draws no segment and no legend entry for it) or an
    object with exactly one of string / number / percentage / date, plus an
    optional fill; rows are equal in width; the first row's first cell is
    null and the other first cells are strings. Returns the problems."""
    problems: List[str] = []
    if not isinstance(doc, list) or not doc:
        return ["the .ppttc document is not a non-empty list"]
    for pi, page in enumerate(doc):
        for el in (page.get("data") or []) if isinstance(page, dict) else []:
            name = el.get("name", "?") if isinstance(el, dict) else "?"
            table = el.get("table") if isinstance(el, dict) else None
            if not isinstance(table, list) or not table:
                problems.append("%s: no table" % name); continue
            widths = {len(r) for r in table if isinstance(r, list)}
            if len(widths) != 1 or any(not isinstance(r, list) for r in table):
                problems.append("%s: ragged table, row widths %s" % (name, sorted(widths))); continue
            for ri, row in enumerate(table):
                for ci, cell in enumerate(row):
                    where = "%s row %d col %d" % (name, ri, ci)
                    if ri == 0 and ci == 0:
                        if cell is not None:
                            problems.append("%s: the corner cell must be null" % where)
                        continue
                    if cell is None:
                        if ci == 0 or ri == 0:
                            problems.append("%s: a header or series-name cell cannot be empty" % where)
                        continue
                    if not isinstance(cell, dict):
                        problems.append("%s: %r is neither null nor an object" % (where, cell)); continue
                    keys = [k for k in PPTTC_CELL_KEYS if k in cell]
                    if len(keys) != 1:
                        problems.append("%s: the object must contain exactly one of %s (has %s)" % (where, "/".join(PPTTC_CELL_KEYS), sorted(cell)))
                        continue
                    v = cell[keys[0]]
                    if v is None or (keys[0] in ("number", "percentage") and not isinstance(v, (int, float))):
                        problems.append("%s: %s must carry a value (a zero-height segment is the null cell, not %r)" % (where, keys[0], v))
                    extra = set(cell) - set(PPTTC_CELL_KEYS) - {"fill"}
                    if extra:
                        problems.append("%s: unknown keys %s" % (where, sorted(extra)))
    return problems


def to_ppttc(renders: List[PageRender]) -> List[Dict[str, Any]]:
    """Wrap one or more page renders into a .ppttc document."""
    return [r.ppttc_element for r in renders]
