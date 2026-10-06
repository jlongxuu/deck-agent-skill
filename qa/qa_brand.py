#!/usr/bin/env python3
"""Brand conformance on the FINAL file: text colors and typefaces
(inventory gaps A3+A2, owner-ordered batch 2, 2026-09-04).

Authority - NOTHING hardcoded in this module:
  1. the file's OWN theme (slide1 -> layout -> master -> theme rels):
     the 12 scheme colors and the major/minor latin typefaces. Brand is
     inherited by physically copying the template (decision 3.2), so the
     file's theme IS the brand authority.
  2. values DECLARED in the layout's mapping entry (table_style colors/
     fonts, element font declarations): a declared value is a written-
     down design decision, checkable against its declaration - the same
     principle that resolved the typography gate's design-second-size
     false blocks (declaration over whitelist).

Jurisdiction mirrors the typography gate: pipeline-written slots only
(scope = shape-name set); tc-internal text and template-fixed content
are not the pipeline's to fix.

  python3 qa/qa_brand.py final.pptx --layout data_table [--scope a,b,c]
"""
import argparse
import re
import sys
import zipfile
from pathlib import Path

import yaml
from lxml import etree

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from pptx import Presentation

from engine.postprocess import TEXT_LANG as _TEXT_LANG

A = "{http://schemas.openxmlformats.org/drawingml/2006/main}"
R = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"
PR = "{http://schemas.openxmlformats.org/package/2006/relationships}"


def _rel_target(z, part, rid=None, reltype_end=None):
    base = part.rsplit("/", 1)[0]
    rels = "%s/_rels/%s.rels" % (base, part.rsplit("/", 1)[1])
    x = etree.fromstring(z.read(rels))
    for rel in x:
        if rid and rel.get("Id") != rid:
            continue
        if reltype_end and not rel.get("Type").endswith(reltype_end):
            continue
        tgt = rel.get("Target")
        if tgt.startswith("../"):
            return "ppt/" + tgt[3:]
        return base + "/" + tgt
    return None


def read_theme(pptx_path):
    """(scheme {name: hex}, {major, minor} typefaces) resolved through
    slide1 -> slideLayout -> slideMaster -> theme. No fallbacks: a file
    whose chain does not resolve raises - guessing a theme would verify
    against the wrong authority."""
    z = zipfile.ZipFile(str(pptx_path))
    slide = "ppt/slides/slide1.xml"
    if slide + ".rels" not in [n.replace("_rels/", "") for n in z.namelist()]:
        # the first slide by presentation order (a layout template saved by
        # python-pptx keeps its slideNN.xml part name, 2026-09-11)
        pres = etree.fromstring(z.read("ppt/presentation.xml"))
        P = "{http://schemas.openxmlformats.org/presentationml/2006/main}"
        R = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"
        first = pres.find(".//" + P + "sldId")
        if first is not None:
            slide = _rel_target(z, "ppt/presentation.xml", rid=first.get(R + "id")) or slide
    layout = _rel_target(z, slide, reltype_end="/slideLayout")
    master = _rel_target(z, layout, reltype_end="/slideMaster")
    theme = _rel_target(z, master, reltype_end="/theme")
    x = etree.fromstring(z.read(theme))
    scheme = {}
    for el in x.find(".//" + A + "clrScheme"):
        tag = etree.QName(el).localname
        srgb = el.find(A + "srgbClr")
        sysc = el.find(A + "sysClr")
        scheme[tag] = (srgb.get("val") if srgb is not None
                       else sysc.get("lastClr")).upper()
    fs = x.find(".//" + A + "fontScheme")
    fonts = {
        "major": fs.find(A + "majorFont/" + A + "latin").get("typeface"),
        "minor": fs.find(A + "minorFont/" + A + "latin").get("typeface"),
    }
    # owner ruling 2026-09-04 (title-typeface fork): the slide master's
    # txStyles OVERRIDE the theme for the bands they govern - the
    # official potx sets titleStyle lvl1 latin "Trebuchet MS" explicitly
    # (two independent sources agree: titleStyle + the house-style
    # sentence). Titles verify against titleStyle, body against
    # bodyStyle (falling back to the theme minor).
    mx = etree.fromstring(z.read(master))
    def _style_face(style_name, fallback):
        st = mx.find(".//{ns}txStyles/{ns}{sn}".format(
            ns="{http://schemas.openxmlformats.org/presentationml/2006/main}",
            sn=style_name))
        if st is not None:
            d = st.find(A + "lvl1pPr/" + A + "defRPr")
            lat = d.find(A + "latin") if d is not None else None
            if lat is not None:
                face = lat.get("typeface")
                if face == "+mj-lt":
                    return fonts["major"]
                if face == "+mn-lt":
                    return fonts["minor"]
                if face:
                    return face
        return fallback
    fonts["title"] = _style_face("titleStyle", fonts["major"])
    fonts["body"] = _style_face("bodyStyle", fonts["minor"])
    z.close()
    return scheme, fonts


def _declared_values(mapping_path, layout):
    """Declared design values, SCOPED (owner ruling 2026-09-04): a
    declaration authorizes a value only where it was declared for -
    table_style values inside the spec-built table, role_colors values on
    shapes carrying that role. Use outside the declared scope still warns
    ("a template happening to have a red" is exactly the state the
    formal-identity ruling retired). Returns
    (table_colors, table_faces, role_colors {role: set}, shape_roles)."""
    doc = yaml.safe_load(Path(mapping_path).read_text(encoding="utf-8"))
    entry = (doc.get("layouts") or {}).get(layout) or {}
    colors, faces = set(), set()
    ts = entry.get("table_style") or {}
    # theme role names and emphasisN tokens (2026-09-14) are declarations as
    # well: they resolve to the theme's own colours, which are conformant by
    # definition; recorded here so the declaration is explicit, not an exception
    roles = set()
    order = list(doc.get("emphasis_order") or [])

    def _walk(section):
        if not isinstance(section, dict):
            return
        for key, v in section.items():
            if isinstance(v, dict):
                _walk(v)
            elif key in ("color", "fill", "line", "label_fill", "label_color") and isinstance(v, str):
                if re.fullmatch(r"[0-9A-Fa-f]{6}", v):
                    colors.add(v.upper())
                elif v.startswith("emphasis") and v[8:].isdigit() and 0 < int(v[8:]) <= len(order):
                    roles.add(order[int(v[8:]) - 1])
                else:
                    roles.add(v)
    for section in ts.values():
        _walk(section)
        if isinstance(section, dict):
            for key in ("color", "fill"):
                v = section.get(key)
                if isinstance(v, str) and re.fullmatch(r"[0-9A-Fa-f]{6}", v):
                    colors.add(v.upper())
            f = section.get("font")
            if isinstance(f, str):
                faces.add(f)
    hm = ts.get("heatmap") or {}
    for v in hm.values():
        if isinstance(v, str) and re.fullmatch(r"[0-9A-Fa-f]{6}", v):
            colors.add(v.upper())
    grid = ts.get("grid") or {}
    v = grid.get("color")
    if isinstance(v, str) and re.fullmatch(r"[0-9A-Fa-f]{6}", v):
        colors.add(v.upper())
    role_colors = {}
    for role, vals in (entry.get("role_colors") or {}).items():
        role_colors[role] = {str(x).upper() for x in (vals or [])
                             if re.fullmatch(r"[0-9A-Fa-f]{6}", str(x))}
    shape_roles = {e.get("shape_name"): (e.get("role") or "")
                   for e in (entry.get("elements") or {}).values()
                   if isinstance(e, dict)}
    return colors, faces, role_colors, shape_roles


def _runs_of(holder):
    for para in holder.text_frame.paragraphs:
        for run in para.runs:
            if run.text.replace("​", "").strip():
                yield run


def check_brand(final, mapping_path, layout, scope=None, slide_index=0):
    """(problems, checked_runs). scope = pipeline-written shape names;
    None = whole page (standalone audits). slide_index: which slide of the
    file (an assembled deck is checked slide by slide, 2026-09-11)."""
    scheme, theme_fonts = read_theme(final)
    palette = set(scheme.values())
    tbl_colors, tbl_faces, role_colors, shape_roles = _declared_values(
        mapping_path, layout)
    title_faces = {theme_fonts["title"]}
    body_faces = {theme_fonts["body"], theme_fonts["minor"]}

    prs = Presentation(str(final))
    problems, checked = [], 0
    for sh in prs.slides[slide_index].shapes:
        if scope is not None and sh.name not in scope:
            continue
        is_table = bool(getattr(sh, "has_table", False) and sh.has_table)
        role = shape_roles.get(sh.name, "")
        is_title = "title" in role or sh.name == "slot_title"
        allowed_colors = palette | (tbl_colors if is_table else set()) \
            | role_colors.get(role, set())
        allowed_faces = (title_faces if is_title else body_faces) \
            | (tbl_faces if is_table else set())
        holders = []
        if is_table:
            tbl = sh.table
            for r in range(len(tbl.rows)):
                for c in range(len(tbl.columns)):
                    cell = tbl.cell(r, c)
                    if not cell.is_spanned:
                        holders.append(("%s!r%dc%d" % (sh.name, r, c), cell))
        elif getattr(sh, "has_text_frame", False):
            holders.append((sh.name, sh))
        for label, holder in holders:
            for run in _runs_of(holder):
                checked += 1
                rPr = run._r.find(A + "rPr")
                if rPr is None:
                    continue  # full inherit: theme governs by definition
                fill = rPr.find(A + "solidFill")
                if fill is not None:
                    srgb = fill.find(A + "srgbClr")
                    if srgb is not None:
                        hexv = srgb.get("val").upper()
                        if hexv not in allowed_colors:
                            problems.append(
                                "%s: text color %s is neither a theme "
                                "color nor declared for this scope (%r)"
                                % (label, hexv, run.text[:40]))
                    # schemeClr = theme reference, conformant by definition
                latin = rPr.find(A + "latin")
                if latin is not None:
                    face = latin.get("typeface")
                    if face and not face.startswith("+") \
                            and face not in allowed_faces:
                        problems.append(
                            "%s: typeface %r - %s shapes verify against "
                            "%s (%r)"
                            % (label, face,
                               "title" if is_title else "body",
                               "titleStyle %r" % theme_fonts["title"]
                               if is_title else
                               "bodyStyle/minor %r" % theme_fonts["body"],
                               run.text[:40]))
                # A6 (owner ruling 2026-09-04): pipeline-written runs are
                # stamped American English; single source is
                # postprocess.TEXT_LANG. Only checked under a scope -
                # template-fixed runs legitimately carry fr-FR etc.
                if scope is not None:
                    lang = rPr.get("lang")
                    if lang and lang != _TEXT_LANG:
                        problems.append(
                            "%s: run language %r, the pipeline writes %s "
                            "(%r)" % (label, lang, _TEXT_LANG,
                                      run.text[:40]))
    # chart data points (owner order 2026-09-16): the pipeline colours series
    # (chart_colors, emphasis roles) and forecast columns (a theme role at a
    # declared lumMod/lumOff tint); the gate reads every series fill and
    # every dPt fill in the slide's chart parts, whatever the scope, because
    # those fills are the pipeline's act, never the template's
    _cp, _cchecked = chart_point_problems(prs.slides[slide_index], mapping_path, palette)
    problems += _cp
    checked += _cchecked
    if checked == 0:
        problems.append("zero runs checked - nothing verified (s27)")
    return problems, checked


def _chart_point_declaration(mapping_path):
    """mapping `chart_points`: the tints (lumMod / lumOff pairs) the pipeline
    may put on a theme colour, and the note that series roles follow
    emphasis_order. Missing block = no tint allowed."""
    doc = yaml.safe_load(Path(mapping_path).read_text(encoding="utf-8"))
    cp = doc.get("chart_points") or {}
    tints = set()
    for t in cp.get("tints") or []:
        tints.add((str(t.get("lumMod", "")), str(t.get("lumOff", ""))))
    return tints


def chart_point_problems(slide, mapping_path, palette=None):
    """(problems, points_checked) for the chart parts on one slide: a
    schemeClr fill is a theme reference (conformant), a schemeClr with
    lumMod/lumOff passes only at a declared tint, an srgbClr passes only
    when the hex is a theme colour of the file; anything else is reported."""
    C = "{http://schemas.openxmlformats.org/drawingml/2006/chart}"
    tints = _chart_point_declaration(mapping_path)
    palette = set(palette or ())
    problems, checked = [], 0
    for sh in slide.shapes:
        if not (getattr(sh, "has_chart", False) and sh.has_chart):
            continue
        for si, ser in enumerate(sh.chart.plots[0].series) if sh.chart.plots else []:
            targets = [("series %d" % si, ser._element.find(C + "spPr"))]
            for d in ser._element.findall(C + "dPt"):
                i = d.find(C + "idx")
                targets.append(("series %d point %s" % (si, i.get("val") if i is not None else "?"), d.find(C + "spPr")))
            for label, sppr in targets:
                if sppr is None:
                    continue
                fill = sppr.find(A + "solidFill")
                if fill is None:
                    continue
                checked += 1
                sc = fill.find(A + "schemeClr"); srgb = fill.find(A + "srgbClr")
                if sc is not None:
                    lm = sc.find(A + "lumMod"); lo = sc.find(A + "lumOff")
                    mods = [c.tag.split("}")[1] for c in sc if c.tag.split("}")[1] not in ("lumMod", "lumOff")]
                    if lm is not None or lo is not None:
                        key = (lm.get("val") if lm is not None else "", lo.get("val") if lo is not None else "")
                        if key not in tints:
                            problems.append("%s, %s: theme colour %s at lumMod %s / lumOff %s is not a declared tint (mapping chart_points.tints)"
                                            % (sh.name, label, sc.get("val"), key[0] or "-", key[1] or "-"))
                    if mods:
                        problems.append("%s, %s: theme colour %s carries %s, which no declaration covers" % (sh.name, label, sc.get("val"), ", ".join(mods)))
                elif srgb is not None:
                    hexv = srgb.get("val").upper()
                    if hexv not in palette:
                        problems.append("%s, %s: literal colour %s on a chart fill, neither a theme colour nor a declaration" % (sh.name, label, hexv))
    return problems, checked


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("final")
    ap.add_argument("--mapping", default="brand/dwdg/mapping.yaml")
    ap.add_argument("--layout", required=True)
    ap.add_argument("--scope", default="",
                    help="comma-separated pipeline shape names; empty = whole page")
    a = ap.parse_args()
    scope = set(x for x in a.scope.split(",") if x) or None
    problems, checked = check_brand(a.final, a.mapping, a.layout, scope)
    for pr in problems[:20]:
        print("  FAIL   [brand] %s" % pr)
    if len(problems) > 20:
        print("  FAIL   [brand] ... and %d more" % (len(problems) - 20))
    print("  note   brand: %d run(s) checked" % checked)
    print("  result %s" % ("FAIL" if problems else "PASS"))
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())
