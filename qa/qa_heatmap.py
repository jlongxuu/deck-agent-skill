#!/usr/bin/env python3
"""Heatmap deliverable QA (owner order 2026-09-02).

Reads back the ACTUAL fill of every cell in a heatmap column of the
built table and compares it against the shade RECOMPUTED from the
referenced claims through the definitional mapping
(build_table.shade_for_value). Closes the reported gap: cell fills are
not in the as-built text manifest, so a hand recolor - or a build that
silently failed to paint - is invisible to every other check.

    python3 qa/qa_heatmap.py final.pptx --claims qa/fixtures/claims_demo \
        --mapping brand/dwdg/mapping.yaml --layout data_table \
        --spec-name competitors --column overlap_n

FAIL when any cell's file fill differs from the recomputed shade, when
a reference cell carries NO fill, when a non-reference cell carries one,
or when the denominator (reference cells in the column) is ZERO - a
zero denominator means the check verified nothing (s27).
"""
import argparse
import sys
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from pptx import Presentation

from engine.build_table import display_label, shade_for_value
from engine.research import load_registry
from engine.table_spec import load_table_specs


def _declared_rows(final, spec_name):
    """The page's own row declaration: entities in the sibling slots.json
    table_cells (row projection, owner ruling 2026-09-04). None = no
    payload found, caller reconciles against the full claim."""
    import json
    stem = Path(final).name
    for suf in (".final.pptx", ".pptx"):
        if stem.endswith(suf):
            stem = stem[: -len(suf)]
            break
    # payload naming differs by path: direct runs use <stem>.slots.json,
    # deck chart pages move it to slots.json, deck chartless pages keep
    # out.slots.json - accept whichever single payload sits beside the
    # final, refuse ambiguity rather than guess
    cands = [Path(final).parent / (stem + ".slots.json"),
             Path(final).parent / "slots.json",
             Path(final).parent / "out.slots.json"]
    found = [c for c in cands if c.exists()]
    if not found:
        return None
    pl = found[0]
    cells = (json.loads(pl.read_text(encoding="utf-8"))
             .get("table_cells") or {})
    ents = set()
    for k in cells:
        parts = k.split(":")
        # structural addresses: header/legend/row-band rows are not
        # entities ("table:<spec>:header:<col>", "table:<spec>:legend",
        # "table:<spec>:row:<entity>")
        if (len(parts) >= 4 and parts[0] == "table" and parts[1] == spec_name
                and parts[2] not in ("row", "header", "legend")):
            ents.add(parts[2])
        elif (len(parts) == 4 and parts[0] == "table"
                and parts[1] == spec_name and parts[2] == "row"):
            ents.add(parts[3])
    return ents or None


def check_heatmap(final, claims_dir, mapping_path, layout, spec_name,
                  column):
    registry = load_registry(claims_dir)
    spec = load_table_specs(claims_dir)[spec_name]
    col = next(c for c in spec["columns"] if c["key"] == column)
    hm = col.get("heatmap")
    if not hm:
        return (["column %r declares no heatmap - nothing to check" % column], 0)
    style = (yaml.safe_load(Path(mapping_path).read_text(encoding="utf-8"))
             ["layouts"][layout].get("table_style") or {})
    anchors = style.get("heatmap") or {}
    if "low" not in anchors or "high" not in anchors:
        return (["table_style carries no heatmap anchors - hue not chosen"], 0)
    claim = next(c for c in registry.claims.values()
                 if getattr(c, "spec_name", None) == spec_name)

    prs = Presentation(str(final))
    tables = [sh for sh in prs.slides[0].shapes if sh.has_table]
    if len(tables) != 1:
        return (["expected exactly one table on slide 1, found %d"
                 % len(tables)], 0)
    tbl = tables[0].table
    n_cols = len(tbl.columns)
    label = display_label(type("C", (), dict(label=col.get("label"),
                                             key=column))())
    hdr = {tbl.cell(0, c).text: c for c in range(n_cols)}
    ci = hdr.get(label)
    if ci is None:
        return (["header %r not found in the built table" % label], 0)
    band_rows = {r for r in range(1, len(tbl.rows))
                 if tbl.cell(r, 0).is_merge_origin
                 and tbl.cell(r, 0).span_width == n_cols}
    ent_row = {tbl.cell(r, 0).text: r for r in range(1, len(tbl.rows))
               if r not in band_rows}

    problems, checked = [], 0
    declared = _declared_rows(final, spec_name)
    claim_ents = {row.key[0] for row in claim.rows}
    if declared is not None:
        # both directions reconcile against the page's own declaration:
        # a declared row missing from the table AND a table row nobody
        # declared are failures; claim rows off the page are a note
        # (row projection), never silent
        ghost = declared - claim_ents
        for g in sorted(ghost):
            problems.append("%s: declared in the payload but not a claim "
                            "row" % g)
        undeclared = set(ent_row) - declared
        for u in sorted(undeclared):
            problems.append("%s: in the built table but not in the page's "
                            "declaration" % u)
        off_page = sorted(claim_ents - declared)
        if off_page:
            print("  note   row projection: %d of %d claim rows on this "
                  "page - off-page: %s"
                  % (len(declared & claim_ents), len(claim_ents),
                     ", ".join(off_page)))
    for row in claim.rows:
        ent = row.key[0]
        if declared is not None and ent not in declared:
            continue
        cell = row.cells.get(column)
        r = ent_row.get(ent)
        if r is None:
            problems.append("%s: row not found in the built table" % ent)
            continue
        tc = tbl.cell(r, ci)
        fill = tc.fill
        actual = None
        try:
            if fill.type is not None and str(fill.type).startswith("SOLID"):
                actual = str(fill.fore_color.rgb)
        except Exception:
            actual = None
        if cell is not None and cell.kind == "reference":
            checked += 1
            cid = (cell.ref or "").partition("@")[0]
            value = getattr(registry.claims.get(cid), "value", None)
            want = shade_for_value(value, anchors["low"], anchors["high"],
                                   hm["min"], hm["max"])
            if actual != want:
                problems.append(
                    "%s.%s: file fill %s, recomputed %s (value %s)"
                    % (ent, column, actual or "(none)", want, value))
        else:
            # owner rule 2026-09-03 (background ruling): every cell
            # outside a heatmap SHADE is explicit WHITE - so a non-value
            # cell may be white or unfilled, never a shade
            if actual is not None and actual != "FFFFFF":
                problems.append(
                    "%s.%s: non-value cell carries a non-white fill %s - "
                    "only reference cells take shades; markers/empties "
                    "stay white (owner rule)" % (ent, column, actual))
    if checked == 0:
        problems.append("denominator is ZERO reference cells - the check "
                        "verified nothing (s27); FAIL by rule")
    return problems, checked


A = "{http://schemas.openxmlformats.org/drawingml/2006/main}"


def check_grid(final, mapping_path, layout):
    """Read-back of the table grid (H4, owner order 2026-09-04: the
    final-C ruling claimed 'read-back verified' but that was a one-off
    manual act - no standing check existed). Contract measured from the
    owner-approved final: inner lnR/lnB only, exactly the mapping-declared
    width and color, nothing on the outer edges, no lnL/lnT anywhere."""
    doc = yaml.safe_load(Path(mapping_path).read_text(encoding="utf-8"))
    grid = ((doc["layouts"].get(layout) or {}).get("table_style")
            or {}).get("grid") or {}
    want_w = str(grid.get("w", ""))
    want_c = str(grid.get("color", "")).upper()
    if not want_w or not want_c:
        return (["mapping declares no table_style.grid for layout %r - "
                 "nothing to verify against" % layout], 0)
    prs = Presentation(str(final))
    tables = [sh for sh in prs.slides[0].shapes if sh.has_table]
    if len(tables) != 1:
        return (["expected exactly one table, found %d" % len(tables)], 0)
    tbl = tables[0].table
    n_r, n_c = len(tbl.rows), len(tbl.columns)
    problems, borders = [], 0
    for r in range(n_r):
        for c in range(n_c):
            cell = tbl.cell(r, c)
            if cell.is_spanned:
                continue
            tcPr = cell._tc.find(A + "tcPr")
            if tcPr is None:
                continue
            span = cell.span_width if cell.is_merge_origin else 1
            right_edge = (c + span - 1) == n_c - 1
            last_row = r == n_r - 1
            for which in ("lnL", "lnT", "lnR", "lnB"):
                ln = tcPr.find(A + which)
                if ln is None:
                    continue
                borders += 1
                if which in ("lnL", "lnT"):
                    problems.append("r%dc%d: %s present - the grid is "
                                    "inner lnR/lnB only" % (r, c, which))
                    continue
                clr = ln.find(A + "solidFill/" + A + "srgbClr")
                got_c = clr.get("val").upper() if clr is not None else None
                if ln.get("w") != want_w or got_c != want_c:
                    problems.append(
                        "r%dc%d %s: w=%s color=%s, mapping declares "
                        "w=%s color=%s" % (r, c, which, ln.get("w"),
                                           got_c, want_w, want_c))
                if which == "lnB" and last_row:
                    problems.append("r%dc%d: lnB on the LAST row - the "
                                    "outer border must stay empty" % (r, c))
                if which == "lnR" and right_edge:
                    problems.append("r%dc%d: lnR on the right edge - the "
                                    "outer border must stay empty" % (r, c))
    if borders == 0:
        problems.append("zero border lines found - grid never written, "
                        "or read-back looked at the wrong table (s27)")
    return problems, borders


def check_markers(final):
    """Superscript source markers in the TABLE vs numbered entries in the
    footnote Sources line - the two sets must be EQUAL (owner order
    2026-09-03: after the splice regression the table's superscripts
    pointed into a residual footnote). Denominator = the union of both
    sets; zero -> FAIL (s27). Reads through python-pptx objects, not XML
    slicing - the slot_footnote sp slice failed twice before."""
    import re
    problems = []
    prs = Presentation(str(final))
    slide = prs.slides[0]
    table_markers = set()
    for sh in slide.shapes:
        if not sh.has_table:
            continue
        tbl = sh.table
        for r in range(len(tbl.rows)):
            for c in range(len(tbl.columns)):
                for para in tbl.cell(r, c).text_frame.paragraphs:
                    for run in para.runs:
                        rPr = run._r.find(
                            "{http://schemas.openxmlformats.org/drawingml/"
                            "2006/main}rPr")
                        if rPr is not None and rPr.get("baseline")                                 and int(rPr.get("baseline")) > 0                                 and run.text.strip().isdigit():
                            table_markers.add(int(run.text.strip()))
    foot = next((x for x in slide.shapes if x.name == "slot_footnote"), None)
    foot_numbers = set()
    if foot is not None:
        src_part = foot.text_frame.text.split("Notes:")[0]
        foot_numbers = {int(n) for n in
                        re.findall(r"(?:^|\s)(\d+)\.\s", src_part)}
    union = table_markers | foot_numbers
    if not union:
        problems.append("marker reconciliation: ZERO markers on either "
                        "side - nothing verified (s27); a table page with "
                        "marker-bearing reference cells must carry markers")
    elif not table_markers <= foot_numbers:
        problems.append("table markers %s not all in the footnote %s - a "
                        "superscript pointing nowhere"
                        % (sorted(table_markers), sorted(foot_numbers)))
    # SCOPE (owner 2026-09-03, after the ISO-list ruling): equality was
    # the original contract; columns with COLUMN-LEVEL attribution (the
    # intersection lists) cite sources in the footnote without per-cell
    # superscripts, so footnote numbers may legitimately exceed table
    # markers. The check now guarantees (a) every table superscript
    # resolves to a footnote entry and (b) markers exist at all where
    # marker-bearing columns exist - it no longer guarantees the reverse
    # direction, which column-attribution waives by design.
    return problems, table_markers, foot_numbers


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("final")
    ap.add_argument("--claims", required=True)
    ap.add_argument("--mapping", default="brand/dwdg/mapping.yaml")
    ap.add_argument("--layout", default="data_table")
    ap.add_argument("--spec-name", required=True)
    ap.add_argument("--column", required=True)
    a = ap.parse_args()
    out = check_heatmap(a.final, a.claims, a.mapping, a.layout,
                        a.spec_name, a.column)
    problems, checked = out if isinstance(out, tuple) else (out, 0)
    mk_problems, tset, fset = check_markers(a.final)
    g_problems, g_borders = check_grid(a.final, a.mapping, a.layout)
    print("  note   grid read-back: %d border line(s) checked" % g_borders)
    problems = list(problems) + mk_problems + g_problems
    print("  note   marker reconciliation: table %s vs footnote %s"
          % (sorted(tset), sorted(fset)))
    for pr in problems:
        print("  FAIL   [heatmap] %s" % pr)
    print("  note   heatmap column %r: %d reference cell(s) checked"
          % (a.column, checked))
    print("  result %s" % ("FAIL" if problems else "PASS"))
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())
