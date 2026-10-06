#!/usr/bin/env python3
"""QA gate for a generated .pptx.

Checks:
  1. No CJK characters in any shape text.
  2. No em dash (U+2014) or en dash (U+2013) in any shape text.
  3. think-cell integrity against a reference file: package part count,
     embeddings, tag parts, think-cell tagged shapes, OLE objects,
     chart series values.
  4. Named shapes that were expected to survive are still present.

Usage:
    python3 qa_pptx.py <generated.pptx> --reference <template.pptx> \
        [--expect-shapes name1,name2,...]

Exit code 0 when every check passes, 1 otherwise.
"""

import argparse
import sys
import unicodedata
import zipfile

from lxml import etree

A = "{http://schemas.openxmlformats.org/drawingml/2006/main}"
P = "{http://schemas.openxmlformats.org/presentationml/2006/main}"
C = "{http://schemas.openxmlformats.org/drawingml/2006/chart}"

CJK_RANGES = (
    (0x3400, 0x4DBF),
    (0x4E00, 0x9FFF),
    (0xF900, 0xFAFF),
    (0x3000, 0x303F),
    (0xFF00, 0xFFEF),
    (0x20000, 0x2A6DF),
)

DASHES = {0x2013: "en dash", 0x2014: "em dash"}


def is_cjk(cp):
    return any(lo <= cp <= hi for lo, hi in CJK_RANGES)


def slide_parts(zf):
    return sorted(n for n in zf.namelist() if n.startswith("ppt/slides/slide"))


def fingerprint(path):
    """Structural facts that must survive any text-only edit."""
    zf = zipfile.ZipFile(path)
    names = zf.namelist()
    facts = {
        "parts": len(names),
        "embeddings": sorted(n for n in names if n.startswith("ppt/embeddings/")),
        "tag_parts": len([n for n in names if n.startswith("ppt/tags/")]),
        "shape_names": [],
        "tagged_names": [],
        "tc_tagged": 0,
        "ole_objects": 0,
        "chart_series": [],
    }
    for part in slide_parts(zf):
        if part.endswith(".rels"):
            continue
        root = etree.fromstring(zf.read(part))
        tree = root.find(".//" + P + "cSld/" + P + "spTree")
        if tree is None:
            continue
        for child in tree:
            if child.tag in (P + "nvGrpSpPr", P + "grpSpPr"):
                continue
            nv = child.find(".//" + P + "cNvPr")
            if nv is not None:
                facts["shape_names"].append(nv.get("name"))
            if child.find(".//" + P + "tags") is not None:
                facts["tc_tagged"] += 1
                if nv is not None:
                    facts["tagged_names"].append(nv.get("name"))
            if child.find(".//" + P + "oleObj") is not None:
                facts["ole_objects"] += 1
    for part in sorted(n for n in names if n.startswith("ppt/charts/chart")):
        if part.endswith(".rels"):
            continue
        root = etree.fromstring(zf.read(part))
        for ser in root.iter(C + "ser"):
            vals = [v.text for val in ser.findall(C + "val") for v in val.iter(C + "v")]
            facts["chart_series"].append(vals)
    facts["shape_names"] = sorted(facts["shape_names"])
    facts["tagged_names"] = sorted(facts["tagged_names"])
    return facts


def iter_text(path):
    zf = zipfile.ZipFile(path)
    for part in slide_parts(zf):
        if part.endswith(".rels"):
            continue
        root = etree.fromstring(zf.read(part))
        for t in root.iter(A + "t"):
            if t.text:
                yield part, t.text


def main():
    parser = argparse.ArgumentParser(
        description=(
            "Reference must be the file postprocess consumed, which is the deck "
            "think-cell produced from the .ppttc. Chart data legitimately differs "
            "from the template, since filling the chart is what the .ppttc pass "
            "is for. What must not change across postprocess is anything in the "
            "fingerprint, chart values included."
        )
    )
    parser.add_argument("path")
    parser.add_argument("--reference", default=None)
    parser.add_argument(
        "--expect-zwsp", type=int, default=None,
        help="exact number of U+200B characters this page must carry (the "
             "blank_on_build clearing marks). They are invisible, so they "
             "are COUNTED with positions printed - an uncounted invisible "
             "character is the denominator failure in another coat. "
             "Mismatch FAILS. Without the flag the count is reported as a "
             "note.")
    parser.add_argument(
        "--stacked-decomposition", action="store_true",
        help="the charted series are DECLARED decompositions: think-cell's "
             "drawn totals and percent shares are then real quantities and "
             "are allowed when derivable from the payload (column sums). "
             "Without this flag any chart-label number absent from the "
             "payload FAILS - a stacked comparison draws a total that "
             "exists nowhere (the p08/p10 phantom-total case, 2026-08-31).")
    parser.add_argument(
        "--tc-managed-text", action="store_true",
        help="skip the prose scans (CJK, dashes) on this file: its body "
             "text is a live think-cell object's own content (Gantt bars, "
             "agenda rows), which the pipeline must not touch and a human "
             "edits in the think-cell UI. The structural checks still run. "
             "Same domain logic as scope: !notes in the style rules - a "
             "prose rule has no jurisdiction over text the writer cannot "
             "edit. Pass it ONLY for tc_managed layouts.")
    parser.add_argument("--expect-shapes", default="")
    parser.add_argument(
        "--expect-footnote-overflow", type=int, default=0,
        help="how many text shapes may extend past the slide's bottom "
             "edge (the footnote-extension rule, owner 2026-09-03). "
             "Actual overflow count must EQUAL this - more OR fewer both "
             "FAIL: silent overflow is a machine-checkable failure "
             "turned human-only, and a recorded extension that is not "
             "in the file means the build lied.")
    parser.add_argument(
        "--require-slidenum", action="store_true",
        help="the slide must carry a slide-number placeholder with non-empty "
             "field text (owner ruling 2026-08-31: every deliverable page "
             "except the cover shows its number). Missing or empty FAILS; "
             "the check reports its denominator.")
    parser.add_argument(
        "--require-structure", default="",
        help="comma-separated shape names that are body-class slots: a named "
             "shape with two or more content paragraphs must SHOW structure "
             "- a bullet (buChar/buAutoNum) on some paragraph, or at least "
             "two distinct (size, bold) paragraph styles. Uniform unbulleted "
             "multi-paragraph prose FAILS (owner rule 2026-08-31: content of more "
             "than one paragraph may not go without bullets).")
    parser.add_argument(
        "--expect-absent", default="",
        help="comma-separated shape names that must NOT be on the slide "
             "(mapping manual.remove_on_build). A present name FAILS; with "
             "the flag the verified count is printed as a note.")
    parser.add_argument(
        "--ppttc",
        default=None,
        help="the .ppttc that produced this deck. Every number in its data "
             "tables must appear among the deck's chart values - catches a "
             "fill that opened the template but never applied the data "
             "(CA1), which every structural check waves through",
    )
    args = parser.parse_args()

    failures = []
    notes = []

    # Denominator rule (revision_01 s27): a scan that reports clean must
    # say what it scanned, and scanning nothing is a failure, not a pass.
    scanned_parts, scanned_chars = set(), 0
    # PowerPoint's own prompt text baked into a shape is never deliverable
    # content (P1 ruling 2026-08-31: the p04 case, "Click to edit master
    # subtitle style" printed on a finished page). Checked ALWAYS - even on
    # tc-managed pages, where only the prose rules are out of scope.
    PLACEHOLDER_PROMPTS = ("click to edit", "cliquez pour", "click icon to",
                           "modifiez le", "modifier le style",
                           "titre du masque", "texte du masque",
                           "master subtitle style", "master title style",
                           "master text style")
    for part, text in iter_text(args.path):
        low = text.lower()
        for pat in PLACEHOLDER_PROMPTS:
            if pat in low:
                failures.append(("placeholder-prompt-text",
                                 "%s: %r" % (part, text[:60])))
    # the p04 case proper: the prompt is usually NOT stored - an EMPTY
    # content placeholder renders its layout prompt in the editing view,
    # which is where a reviewer reads the deck. Page-number/date/footer
    # placeholders are legitimately fld-driven; every other empty ph on a
    # finished page is a hole wearing a prompt.
    import zipfile as _zf2
    from lxml import etree as _et2
    P_ = "{http://schemas.openxmlformats.org/presentationml/2006/main}"
    A_ = "{http://schemas.openxmlformats.org/drawingml/2006/main}"
    _z = _zf2.ZipFile(args.path)
    for part in _z.namelist():
        if not (part.startswith("ppt/slides/slide") and part.endswith(".xml")):
            continue
        root = _et2.fromstring(_z.read(part))
        for sp in root.iter(P_ + "sp"):
            ph = sp.find(".//" + P_ + "ph")
            if ph is None or ph.get("type") in ("sldNum", "dt", "ftr"):
                continue
            txt = "".join(t.text or "" for t in sp.iter(A_ + "t")).strip()
            if not txt:
                name_el = sp.find(".//" + P_ + "cNvPr")
                failures.append((
                    "empty-placeholder",
                    "%s: %r (ph type %s) is empty - it renders its master "
                    "prompt in the editing view"
                    % (part, name_el.get("name") if name_el is not None else "?",
                       ph.get("type") or "body")))
            elif txt.replace("\u200b", "").strip() \
                    and len(txt.replace("\u200b", "").strip()) <= 2 \
                    and not txt.replace("\u200b", "").strip().isdigit():
                # (a shape whose only content is ZWSP is a blank_on_build
                # clearing mark - zwsp-count owns those, not this check)
                # placeholder-stub (C3, owner 2026-08-31): the p22 case - a
                # placeholder holding a 1-char 'S', the sawn-off remnant of
                # a template label. Non-empty, so the empty check passed it;
                # not prompt text, so that check passed it too. The gap was
                # the "non-empty means content" assumption. Digits exempt
                # (page/rail numbers are legitimate short content); ZWSP
                # does not count as content.
                name_el = sp.find(".//" + P_ + "cNvPr")
                failures.append((
                    "placeholder-stub",
                    "%s: %r holds only %r - a fragment, not content: map "
                    "it, blank it, or delete it"
                    % (part, name_el.get("name") if name_el is not None else "?",
                       txt.strip()[:5])))
    for part, text in iter_text(args.path):
        scanned_parts.add(part)
        scanned_chars += len(text)
        if args.tc_managed_text:
            continue
        for ch in text:
            cp = ord(ch)
            if is_cjk(cp):
                failures.append(
                    ("no-cjk", "%s: %r (%s)" % (part, ch, unicodedata.name(ch, "unnamed")))
                )
            if cp in DASHES:
                failures.append(("no-dashes", "%s: %s in %r" % (part, DASHES[cp], text[:50])))

    zwsp = []
    for part, text in iter_text(args.path):
        for i, ch in enumerate(text):
            if ch == "\u200b":
                zwsp.append("%s: %r" % (part, text[:24]))
    if args.expect_zwsp is not None and len(zwsp) != args.expect_zwsp:
        failures.append(("zwsp-count",
                         "%d U+200B found, expected %d: %s"
                         % (len(zwsp), args.expect_zwsp, "; ".join(zwsp) or "none")))
    elif zwsp:
        notes.append("U+200B clearing marks: %d at %s"
                     % (len(zwsp), "; ".join(zwsp)))

    # footnote-overflow reconciliation (owner 2026-09-03): text shapes
    # whose bottom extends past the slide edge, counted from the FILE and
    # compared against the build's own record - overflow must never be
    # silent, and a recorded extension missing from the file is a lie.
    from pptx import Presentation as _PrsOv
    _prs_ov = _PrsOv(args.path)
    _slide_h = _prs_ov.slide_height
    over_shapes = []
    checked_shapes = 0
    for _sl in _prs_ov.slides:
        for _sh in _sl.shapes:
            if not getattr(_sh, "has_text_frame", False):
                continue
            if _sh.top is None or _sh.height is None:
                continue
            checked_shapes += 1
            if _sh.top + _sh.height > _slide_h:
                over_shapes.append("%s (bottom %d EMU, edge %d, over %d)"
                                   % (_sh.name, _sh.top + _sh.height,
                                      _slide_h, _sh.top + _sh.height
                                      - _slide_h))
    if checked_shapes == 0:
        failures.append(("footnote-overflow",
                         "zero text shapes measured - the check verified "
                         "nothing (s27)"))
    elif len(over_shapes) != args.expect_footnote_overflow:
        failures.append(("footnote-overflow",
                         "%d shape(s) extend past the slide edge, build "
                         "recorded %d: %s"
                         % (len(over_shapes), args.expect_footnote_overflow,
                            "; ".join(over_shapes) or "none")))
    elif over_shapes:
        notes.append("footnote overflow as recorded (%d): %s"
                     % (len(over_shapes), "; ".join(over_shapes)))

    if not scanned_parts:
        failures.append(("text-scan", "the file carries no slide text at "
                         "all - nothing was scanned, so nothing was checked"))
    else:
        notes.append("text scan covered %d chars across %d slide part(s)%s"
                     % (scanned_chars, len(scanned_parts),
                        " (prose rules skipped: tc-managed)" if args.tc_managed_text else ""))

    if args.ppttc:
        import json as _json
        import zipfile as _zipfile

        # Both cell kinds count. A share-unit chart carries "percentage"
        # cells, and counting only "number" made its check VACUOUS ("all 0
        # ppttc numbers present" - rehearsal p07, 2026-08-31): the exact
        # silent-skip failure this check exists to catch would have passed.
        # A percentage cell may surface in the chart XML as its face value
        # or as the fraction, so both scalings match.
        payload_numbers = []
        for element in _json.load(open(args.ppttc, encoding="utf-8"))[0]["data"]:
            for row in element["table"][1:]:
                for cell in row[1:]:
                    if not isinstance(cell, dict):
                        continue
                    if "number" in cell:
                        payload_numbers.append((float(cell["number"]), ("number",)))
                    elif "percentage" in cell:
                        p = float(cell["percentage"])
                        payload_numbers.append((p, ("percentage",)))
        zf = _zipfile.ZipFile(args.path)
        chart_values = []
        for name in zf.namelist():
            if name.startswith("ppt/charts/chart") and name.endswith(".xml"):
                root = etree.fromstring(zf.read(name))
                for v in root.iter("{http://schemas.openxmlformats.org/drawingml/2006/chart}v"):
                    try:
                        chart_values.append(float(v.text))
                    except (TypeError, ValueError):
                        pass
        def _present(n, kinds):
            if any(abs(n - c) < 1e-6 for c in chart_values):
                return True
            return "percentage" in kinds and any(
                abs(n / 100.0 - c) < 1e-9 for c in chart_values)
        # Reverse direction (third of the silent family: a number ON the
        # chart that exists NOWHERE in the payload). think-cell renders its
        # labels as <a:fld> runs; slot prose is plain <a:r> runs, so fld
        # numbers are exactly the chart-label population.
        import re as _re
        from lxml import etree as _etree
        A = "{http://schemas.openxmlformats.org/drawingml/2006/main}"
        # category/series NAME labels are payload strings rendered as flds
        # ("Figure 03" carries a 03 that is a product name, not a value)
        payload_strings = set()
        for element in _json.load(open(args.ppttc, encoding="utf-8"))[0]["data"]:
            for row in element["table"]:
                for cell in row:
                    if isinstance(cell, dict) and "string" in cell:
                        payload_strings.add(cell["string"].strip())
        fld_nums = []
        for part in zf.namelist():
            if not (part.startswith("ppt/slides/slide") and part.endswith(".xml")):
                continue
            root = _etree.fromstring(zf.read(part))
            for fld in root.iter(A + "fld"):
                # the slide-number field is page furniture, not a chart
                # label (class fix 2026-09-02: the master gained number
                # placeholders, and every page's "1" started tripping
                # this check - fld type slidenum is exempt by TYPE, not
                # by value, so a chart label that happens to equal the
                # page number is still checked)
                if (fld.get("type") or "").startswith("slidenum"):
                    continue
                text = "".join(t.text or "" for t in fld.iter(A + "t")).strip()
                if text in payload_strings:
                    continue
                for t in fld.iter(A + "t"):
                    # sign matters: a "-5.0" label must not match a +5
                    # payload value. The lookbehind keeps "2019-2025" from
                    # yielding a negative year.
                    for tok in _re.findall(r"(?<![\d.])-?\d[\d,]*(?:\.\d+)?",
                                           t.text or ""):
                        fld_nums.append((float(tok.replace(",", "")), t.text))
        payload_vals = [v for v, _ in payload_numbers]
        # header/category numbers are payload too
        for element in _json.load(open(args.ppttc, encoding="utf-8"))[0]["data"]:
            for cell in element["table"][0]:
                if isinstance(cell, dict) and "number" in cell:
                    payload_vals.append(float(cell["number"]))
            for row in element["table"][1:]:
                if isinstance(row[0], dict) and "number" in row[0]:
                    payload_vals.append(float(row[0]["number"]))
        col_sums = []
        pct_shares = []
        for element in _json.load(open(args.ppttc, encoding="utf-8"))[0]["data"]:
            rows = [r for r in element["table"][1:]]
            width = max((len(r) for r in rows), default=0)
            for ci in range(1, width):
                vals = [list(c.values())[0] for r in rows if ci < len(r)
                        for c in [r[ci]] if isinstance(c, dict)
                        and ("number" in c or "percentage" in c)]
                if vals:
                    s_ = sum(float(v) for v in vals)
                    col_sums.append(s_)
                    pct_shares.extend(100.0 * float(v) / s_ for v in vals if s_)

        def _label_match(x, pool):
            # a label is a ROUNDED print of its source: match within half a
            # unit of its printed precision ("7.7" covers 7.65..7.75)
            txt = repr(x)
            decimals = len(txt.split(".")[1]) if "." in txt and not x.is_integer() else 0
            tol = 0.51 * 10 ** -decimals
            return any(abs(x - v) <= tol for v in pool)

        allowed = list(payload_vals) + [v / 100.0 for v, k in payload_numbers
                                        if "percentage" in k]
        if args.stacked_decomposition:
            allowed += col_sums + pct_shares
        phantoms = []
        for x, ctx in fld_nums:
            if not _label_match(x, allowed):
                phantoms.append((x, ctx))
        if phantoms:
            failures.append((
                "chart-label-unexplained",
                "%d chart label number(s) exist nowhere in the payload%s: %s"
                % (len(phantoms),
                   "" if args.stacked_decomposition else
                   " (and no decomposition declaration allows drawn totals)",
                   ", ".join("%s in %r" % (x, c[:20]) for x, c in phantoms[:6]))))
        else:
            notes.append("chart labels: %d number(s), all explained by the "
                         "payload%s" % (len(fld_nums),
                         " or its column sums/shares" if args.stacked_decomposition else ""))

        missing = [n for n, kinds in payload_numbers if not _present(n, kinds)]
        if not payload_numbers:
            failures.append((
                "chart-data-applied",
                "the ppttc carries no numeric or percentage cells - there "
                "is nothing to verify, which is a failure of the input, "
                "not a pass (denominator rule, revision_01 s27)"))
        elif not chart_values:
            failures.append(("chart-data-applied",
                             "the deck carries no chart values at all"))
        if missing:
            failures.append((
                "chart-data-applied",
                "%d of %d ppttc numbers absent from the deck's charts "
                "(first missing: %s). think-cell opened the template but "
                "did not apply the data" % (len(missing), len(payload_numbers),
                                            missing[:4]),
            ))
        else:
            notes.append("all %d ppttc numbers present in chart values"
                         % len(payload_numbers))

    facts = fingerprint(args.path)
    notes.append(
        "parts=%d embeddings=%d tag_parts=%d tc_tagged=%d ole=%d chart_series=%d"
        % (
            facts["parts"],
            len(facts["embeddings"]),
            facts["tag_parts"],
            facts["tc_tagged"],
            facts["ole_objects"],
            len(facts["chart_series"]),
        )
    )

    if args.reference:
        ref = fingerprint(args.reference)

        # No allowances. postprocess rewrites text inside named shapes and does
        # nothing else, so every one of these must match exactly. A tagged
        # count that moved means a think-cell shape went missing, which is the
        # failure F10 and F11 exist to catch.
        for key in ("parts", "embeddings", "tag_parts", "tc_tagged", "ole_objects", "chart_series"):
            if facts[key] != ref[key]:
                failures.append(
                    ("thinkcell-integrity", "%s changed: %r -> %r" % (key, ref[key], facts[key]))
                )
        if not any(f[0] == "thinkcell-integrity" for f in failures):
            notes.append("think-cell structure identical to reference")

    expected = [s for s in args.expect_shapes.split(",") if s]
    for name in expected:
        if name not in facts["shape_names"]:
            failures.append(("shape-missing", name))
    if expected and not any(f[0] == "shape-missing" for f in failures):
        notes.append("all %d expected shapes present" % len(expected))

    if args.require_slidenum:
        import zipfile as _zf3
        from lxml import etree as _et3
        _z3 = _zf3.ZipFile(args.path)
        P3 = "{http://schemas.openxmlformats.org/presentationml/2006/main}"
        A3 = "{http://schemas.openxmlformats.org/drawingml/2006/main}"
        checked = ok_num = 0
        for part in _z3.namelist():
            if not (part.startswith("ppt/slides/slide") and part.endswith(".xml")):
                continue
            checked += 1
            root3 = _et3.fromstring(_z3.read(part))
            found = False
            for sp in root3.iter(P3 + "sp"):
                ph = sp.find(".//" + P3 + "ph")
                if ph is not None and ph.get("type") == "sldNum":
                    txt3 = "".join(t.text or "" for t in sp.iter(A3 + "t")).strip()
                    if txt3:
                        found = True
            if found:
                ok_num += 1
            else:
                failures.append(("slidenum-missing",
                                 "%s carries no slide-number placeholder "
                                 "with content" % part))
        if checked and ok_num == checked:
            notes.append("slide-number placeholder present with content "
                         "on %d of %d slide(s) checked" % (ok_num, checked))
        if not checked:
            failures.append(("slidenum-missing",
                             "no slides found - nothing was checked"))

    struct_names = [s2 for s2 in args.require_structure.split(",") if s2]
    if struct_names:
        import zipfile as _zf4
        from lxml import etree as _et4
        _z4 = _zf4.ZipFile(args.path)
        P4 = "{http://schemas.openxmlformats.org/presentationml/2006/main}"
        A4 = "{http://schemas.openxmlformats.org/drawingml/2006/main}"
        seen4 = {}
        for part in _z4.namelist():
            if not (part.startswith("ppt/slides/slide") and part.endswith(".xml")):
                continue
            root4 = _et4.fromstring(_z4.read(part))
            for sp in root4.iter(P4 + "sp"):
                nv = sp.find(".//" + P4 + "cNvPr")
                if nv is None or nv.get("name") not in struct_names:
                    continue
                styles4 = set()
                bullets = 0
                content_paras = 0
                explicit_bunone = 0
                for para in sp.iter(A4 + "p"):
                    txt4 = "".join(t.text or "" for t in para.iter(A4 + "t"))
                    if not txt4.strip().replace("\u200b", ""):
                        continue
                    content_paras += 1
                    pPr = para.find(A4 + "pPr")
                    if pPr is not None and (pPr.find(A4 + "buChar") is not None
                                            or pPr.find(A4 + "buAutoNum") is not None):
                        bullets += 1
                    if pPr is not None and pPr.find(A4 + "buNone") is not None:
                        explicit_bunone += 1
                    r4 = para.find(A4 + "r")
                    rPr4 = r4.find(A4 + "rPr") if r4 is not None else None
                    styles4.add((rPr4.get("sz") if rPr4 is not None else None,
                                 rPr4.get("b") if rPr4 is not None else None))
                # A paragraph with NO bu element may still render a bullet
                # inherited from layout list styles (placeholders) or the
                # shape's own lstStyle defaults (the bio textboxes carry
                # buClr/buSzPct hints with the glyph coming from lstStyle).
                # Only an EXPLICIT buNone proves bulletlessness - which is
                # exactly what a collapsed palette clones (the p15 case).
                seen4[nv.get("name")] = (content_paras, bullets, len(styles4),
                                         explicit_bunone)
        for name in struct_names:
            if name not in seen4:
                continue  # slot absent on this page (blank_on_build etc.)
            paras4, bullets4, nstyles, bunone4 = seen4[name]
            # s27 variant on record (owner 2026-08-31): an earlier form of
            # this check also required "one uniform style", which a font-
            # size-layered fix satisfied - the check was shaped to wave
            # through its own author's remedy. Whether a slot has bullets
            # has nothing to do with whether its sizes differ, so the
            # style condition is gone: >=2 paragraphs + zero bullets +
            # explicit buNone evidence FAILS, size layering notwithstanding.
            if paras4 >= 2 and bullets4 == 0 and bunone4 > 0:
                failures.append((
                    "unstructured-prose",
                    "%r carries %d paragraphs with no bullet (explicit "
                    "buNone) - multi-paragraph body content must carry "
                    "bullets or a bulleted-head structure (owner rule "
                    "2026-08-31)" % (name, paras4)))
        if seen4 and not any(f[0] == "unstructured-prose" for f in failures):
            notes.append("structure check: %d body-class slot(s) inspected, "
                         "all structured or single-paragraph" % len(seen4))

    # remove_on_build verification (owner ruling 2026-08-31): deletion is a
    # positive claim, so absence is COUNTED, not assumed - the denominator
    # rule (s27) for shapes instead of numbers.
    absent = [s for s in args.expect_absent.split(",") if s]
    for name in absent:
        if name in facts["shape_names"]:
            failures.append(("shape-not-removed",
                             "%r is still on the slide but remove_on_build "
                             "names it" % name))
    if absent and not any(f[0] == "shape-not-removed" for f in failures):
        notes.append("all %d remove_on_build shape(s) verified absent"
                     % len(absent))

    print("QA report for %s" % args.path)
    for note in notes:
        print("  note   %s" % note)
    for check, detail in failures:
        print("  FAIL   [%s] %s" % (check, detail))
    print("  result %s" % ("PASS" if not failures else "FAIL"))
    return 0 if not failures else 1


if __name__ == "__main__":
    sys.exit(main())
