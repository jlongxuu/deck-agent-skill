#!/usr/bin/env python3
"""Fill text slots in a think-cell output deck, preserving template formatting.

The think-cell pass (.ppttc) owns charts, tables and automation text fields.
This pass owns ordinary PowerPoint text shapes: titles, headers, body copy,
footnotes. It never touches think-cell elements, so the two passes compose.

How formatting survives
-----------------------
Each target shape already carries the formatting we want, spread across its
existing paragraphs. We read those paragraphs as a style palette:

    head   a paragraph that carries a bullet character
    body   a paragraph with runs and no bullet character
    gap    a paragraph with no runs at all

We then discard the paragraphs and rebuild the shape from a caller-supplied
block sequence, cloning the matching prototype for each block. Bullet glyph,
hanging indent, bold, point size, spacing and theme colours all ride along in
the cloned pPr and rPr, so nothing has to be hard-coded here.

Block sequence
--------------
    [
      {"style": "head", "text": "Germany down"},
      {"style": "body", "text": "S&P forecasts output falling ..."},
      {"style": "gap"},
      {"style": "body", "runs": [
          {"text": "Sources: "},
          {"text": "ACEA", "href": "https://www.acea.auto/"},
      ]},
    ]

"text" is shorthand for a single run. "runs" gives per-run control and is how
hyperlinks are expressed. Any number of blocks in any order is valid, so a
page may carry two insights or six, bulleted or not, with plain paragraphs
interleaved between bullets.

One thing this pass also does to the finished page, explained at the constant
below: it stamps a language on every run it writes. It adds and removes no
shapes, so the think-cell fingerprint crosses it unchanged.
"""

from copy import deepcopy

from lxml import etree
from pptx import Presentation

A = "{http://schemas.openxmlformats.org/drawingml/2006/main}"

HEAD = "head"
BODY = "body"
GAP = "gap"
# row-body styles (profile_row_stack, owner ruling 2026-09-14): a bold
# subhead with no bullet, a regular bullet, a Wingdings tick, an x glyph.
# The glyphs and colours are the brand template's own (layouts/
# profile_row_stack.pptx slot_body_4): tick U+00FC in Wingdings coloured
# dk2, cross "x" coloured FF4F24, bullet U+2022 coloured dk2.
SUB = "sub"
BULLET = "bullet"
CHECK = "check"
CROSS = "cross"
ROW_STYLES = (SUB, BULLET, CHECK, CROSS)
CHECK_CHAR = "\u00fc"
CROSS_CHAR = "x"
BULLET_CHAR = "\u2022"
CROSS_COLOR = "FF4F24"

# The template inherits fr-FR on some paragraphs, so a cloned prototype carries
# it into generated English copy and PowerPoint underlines every word. Two of
# the five slots on slide 7 are affected: slot_left_header and
# slot_right_header hold fr-FR, slot_title and slot_right_body hold en-GB. The
# language is therefore set explicitly on every run this module writes rather
# than left to whichever prototype it happened to clone.
#
# think-cell's own label shapes also carry fr-FR. They are not touched here:
# F8 and F11 say think-cell rebuilds them on every relayout, so an edit would
# not survive.
# en-US since 2026-09-04 (owner ruling, inventory gap A6): the house
# standard is American English and clients saw spellcheck redlines under
# the old en-GB stamp. The owner accepted that this re-tags every future
# build. qa_brand asserts written runs carry THIS value - single source.
TEXT_LANG = "en-US"


def _classify(para):
    """Return the style name a template paragraph should serve as prototype for."""
    if not para.findall(A + "r"):
        return GAP
    pPr = para.find(A + "pPr")
    if pPr is not None and pPr.find(A + "buChar") is not None:
        ch = pPr.find(A + "buChar").get("char")
        if ch == CHECK_CHAR:
            return CHECK
        if ch == CROSS_CHAR:
            return CROSS
        return HEAD
    return BODY


def _run_has_link(run):
    rPr = run.find(A + "rPr")
    return rPr is not None and rPr.find(A + "hlinkClick") is not None


def _para_size(para):
    """Largest run font size in the paragraph, or None."""
    sizes = [int(r.find(A + "rPr").get("sz"))
             for r in para.findall(A + "r")
             if r.find(A + "rPr") is not None
             and r.find(A + "rPr").get("sz")]
    return max(sizes) if sizes else None


class StylePalette:
    """Prototypes harvested from one shape's existing paragraphs.

    Classification is two-signal (2026-08-31, the p15 slot_main case):
    buChar marks a HEAD in shapes that bullet their heads, but some house
    templates mark hierarchy by FONT SIZE alone (main_with_sidebar's main:
    14pt numbered heads over 11pt bodies, all buNone). When no buChar HEAD
    exists and the content paragraphs carry two or more distinct sizes,
    the largest size is the HEAD prototype and the rest are BODY - both
    prototypes still come from the shape itself, nothing is invented."""

    def __init__(self, txBody):
        self.paragraphs = {}
        self.plain_rPr = {}
        self.link_rPr = {}
        paras = txBody.findall(A + "p")
        styles = [_classify(p_) for p_ in paras]
        if HEAD not in styles:
            sized = [(_para_size(p_), i) for i, p_ in enumerate(paras)
                     if styles[i] == BODY and _para_size(p_) is not None]
            distinct = sorted({sz for sz, _ in sized})
            if len(distinct) >= 2:
                biggest = distinct[-1]
                for sz, i in sized:
                    if sz == biggest:
                        styles[i] = HEAD
        for para, style in zip(paras, styles):
            if style not in self.paragraphs:
                self.paragraphs[style] = deepcopy(para)
            for run in para.findall(A + "r"):
                rPr = run.find(A + "rPr")
                if rPr is None:
                    continue
                target = self.link_rPr if _run_has_link(run) else self.plain_rPr
                if style not in target:
                    clone = deepcopy(rPr)
                    link = clone.find(A + "hlinkClick")
                    if link is not None:
                        clone.remove(link)
                    target[style] = clone
        if paras and not [s_ for s_ in self.paragraphs if s_ != GAP]:
            # an EMPTY placeholder (master page 22, 2026-09-17: slot_title and
            # slot_footnote ship with no run at all): the first paragraph is
            # the body prototype and its paragraph-mark properties the run
            # style; everything else is what the placeholder inherits from
            # its layout. Nothing invented, the shape's own XML only.
            self.paragraphs[BODY] = deepcopy(paras[0])
            end = paras[0].find(A + "endParaRPr")
            if end is not None:
                rPr = deepcopy(end)
                rPr.tag = A + "rPr"
                self.plain_rPr[BODY] = rPr

    def styles(self):
        return sorted(self.paragraphs)

    def _synthesise_row_style(self, style):
        """A row-body prototype the shape lacks, built from what it has:
        the bullet paragraph (or any content paragraph) with the bullet
        elements rewritten in schema order and the run weight set.
        Nothing is invented beyond the template's own glyphs."""
        content = [k for k in self.paragraphs if k != GAP]
        if not content:
            raise KeyError("no content prototype to build style %r from" % style)
        base_key = next((k for k in (HEAD, BULLET, CHECK, CROSS, BODY, SUB) if k in self.paragraphs), content[0])
        para = deepcopy(self.paragraphs[base_key])
        pPr = para.find(A + "pPr")
        if pPr is None:
            pPr = etree.Element(A + "pPr")
            para.insert(0, pPr)
        old_bu = {el.tag: deepcopy(el) for el in pPr if el.tag in _BU_TAGS}
        for el in list(pPr):
            if el.tag in _BU_TAGS:
                pPr.remove(el)
        anchor = next((c for c in pPr if c.tag in _PPR_TAIL), None)

        def put(el):
            if anchor is not None:
                anchor.addprevious(el)
            else:
                pPr.append(el)

        if style == SUB:
            pPr.set("marL", "0")
            pPr.set("indent", "0")
            put(etree.Element(A + "buNone"))
        else:
            pPr.set("marL", pPr.get("marL") if pPr.get("marL") not in (None, "0") else "171450")
            pPr.set("indent", pPr.get("indent") if pPr.get("indent") not in (None, "0") else "-171450")
            clr = etree.Element(A + "buClr")
            if style == CROSS:
                etree.SubElement(clr, A + "srgbClr").set("val", CROSS_COLOR)
            elif A + "buClr" in old_bu and old_bu[A + "buClr"].find(A + "schemeClr") is not None:
                clr = old_bu[A + "buClr"]
            else:
                etree.SubElement(clr, A + "schemeClr").set("val", "dk2")
            put(clr)
            if A + "buSzPts" in old_bu:
                put(old_bu[A + "buSzPts"])
            elif A + "buSzPct" in old_bu:
                put(old_bu[A + "buSzPct"])
            if style == CHECK:
                font = etree.Element(A + "buFont")
                font.set("typeface", "Wingdings"); font.set("pitchFamily", "2"); font.set("charset", "2")
                put(font)
            elif style == BULLET:
                font = etree.Element(A + "buFont"); font.set("typeface", "Arial")
                put(font)
            ch = etree.Element(A + "buChar")
            ch.set("char", {BULLET: BULLET_CHAR, CHECK: CHECK_CHAR, CROSS: CROSS_CHAR}[style])
            put(ch)
        self.paragraphs[style] = para
        # run weight: subheads bold, items regular; colour and size stay the base run's
        src = None
        for k in (BODY, HEAD, BULLET, CHECK, CROSS, SUB):
            if k in self.plain_rPr:
                src = self.plain_rPr[k]; break
        if src is not None:
            rPr = deepcopy(src)
            rPr.set("b", "1" if style == SUB else "0")
            self.plain_rPr[style] = rPr
        return para

    def paragraph_proto(self, style):
        if style in self.paragraphs:
            return self.paragraphs[style]
        if style in ROW_STYLES:
            return self._synthesise_row_style(style)
        if BODY in self.paragraphs:
            return self.paragraphs[BODY]
        # A shape whose every content paragraph is bulleted (bio_profile's
        # bodies, for instance) harvests only a HEAD prototype. Its bullets
        # ARE its body style, so when exactly one non-gap prototype exists it
        # serves every requested style rather than failing. Shapes carrying
        # both head and body prototypes never reach this line.
        content = [s for s in self.paragraphs if s != GAP]
        if len(content) == 1:
            return self.paragraphs[content[0]]
        raise KeyError(
            "no prototype for style %r and no body fallback; shape has %s"
            % (style, self.styles())
        )

    def run_proto(self, style, linked):
        if style in ROW_STYLES and style not in self.paragraphs:
            self._synthesise_row_style(style)
        table = self.link_rPr if linked else self.plain_rPr
        for key in (style, BODY, HEAD):
            if key in table:
                return table[key]
        for key in (style, BODY, HEAD):
            if key in self.plain_rPr:
                return self.plain_rPr[key]
        return None


# pPr child order per the drawingml schema - a grafted bullet must land
# before defRPr/extLst or PowerPoint refuses the run properties silently.
_PPR_TAIL = (A + "tabLst", A + "defRPr", A + "extLst")
_BU_TAGS = (A + "buClrTx", A + "buClr", A + "buSzTx", A + "buSzPct",
            A + "buSzPts", A + "buFontTx", A + "buFont", A + "buNone",
            A + "buAutoNum", A + "buChar")


def graft_bullets(palette, donor_palette):
    """Copy the donor's bulleted-head bullet properties onto every content
    prototype of `palette` that carries none (owner order 2026-08-31, the
    p15 slot_main case). marL/indent ride along so the glyph hangs the way
    it does on the donor; sizes, spacing and colours of the receiving
    prototype stay its own. No donor head prototype -> loud error, never a
    silent no-op."""
    src = donor_palette.paragraphs.get(HEAD)
    src_pPr = src.find(A + "pPr") if src is not None else None
    if src_pPr is None or src_pPr.find(A + "buChar") is None:
        raise KeyError("bullets_from donor has no bulleted head prototype")
    # freeze a gap prototype from the UNGRAFTED body first: a shape with
    # no gap paragraphs would otherwise fall back to the grafted body and
    # render a floating bullet glyph on every blank line
    if GAP not in palette.paragraphs and BODY in palette.paragraphs:
        gap = deepcopy(palette.paragraphs[BODY])
        for child in list(gap):
            if child.tag in (A + "r", A + "br", A + "fld"):
                gap.remove(child)
        palette.paragraphs[GAP] = gap
    for style in (HEAD, BODY):
        proto = palette.paragraphs.get(style)
        if proto is None:
            continue
        pPr = proto.find(A + "pPr")
        if pPr is None:
            pPr = etree.Element(A + "pPr")
            proto.insert(0, pPr)
        if pPr.find(A + "buChar") is not None                 or pPr.find(A + "buAutoNum") is not None:
            continue
        for tag in _BU_TAGS:
            for el in pPr.findall(tag):
                pPr.remove(el)
        for attr in ("marL", "indent"):
            if src_pPr.get(attr) is not None:
                pPr.set(attr, src_pPr.get(attr))
        anchor = next((c for c in pPr if c.tag in _PPR_TAIL), None)
        for tag in (A + "buClr", A + "buSzPct", A + "buFont", A + "buChar"):
            el = src_pPr.find(tag)
            if el is None:
                continue
            clone = deepcopy(el)
            if anchor is not None:
                anchor.addprevious(clone)
            else:
                pPr.append(clone)


PP_NS = "{http://schemas.openxmlformats.org/presentationml/2006/main}"


def ensure_slide_number(prs):
    """Add the slide-number placeholder from the slide layout when the slide
    lacks one (owner ruling 2026-08-31: four brand-pack templates shipped
    without the instance - column_simple, stacked, main_with_sidebar, cover
    - while their slide LAYOUTS all carry it except cover's, which is the
    design's own cover exemption). Cloning the layout's placeholder is what
    PowerPoint's own insert-from-layout does: geometry and format ride
    along, the fld renders the real number. Returns "added", "present" or
    "no-layout-ph"."""
    from pptx.oxml.ns import qn
    slide = prs.slides[0]
    for sh in slide.shapes:
        el = sh._element
        ph = el.find(".//" + PP_NS + "ph")
        if ph is not None and ph.get("type") == "sldNum":
            return "present"
    donor = None
    for sh in slide.slide_layout.shapes:
        el = sh._element
        ph = el.find(".//" + PP_NS + "ph")
        if ph is not None and ph.get("type") == "sldNum":
            donor = el
            break
    if donor is None:
        return "no-layout-ph"
    slide.shapes._spTree.append(deepcopy(donor))
    return "added"


def _blank(para):
    """Strip content-bearing children, keep pPr and endParaRPr."""
    for child in list(para):
        if child.tag in (A + "r", A + "br", A + "fld"):
            para.remove(child)
    return para


# OOXML expresses superscript as a raised baseline in thousandths of a
# percent. 30000 is the 30 percent PowerPoint applies from its own superscript
# button, so a generated marker matches one an analyst types by hand.
SUPERSCRIPT_BASELINE = "30000"


def _theme_colour(rPr):
    """A run prototype with a hard-coded srgbClr fill takes schemeClr dk1
    instead (owner ruling 2026-09-15: no template-written literal colour
    survives into a built page; the deck-level brand gate reads literals
    as off-theme). Inherited colour (no fill) stays inherited: the title's
    green and the label boxes' white come from the theme through the
    placeholder, which is the point."""
    if rPr is None:
        return rPr
    fill = rPr.find(A + "solidFill")
    if fill is None:
        return rPr
    srgb = fill.find(A + "srgbClr")
    if srgb is None:
        return rPr
    fill.remove(srgb)
    etree.SubElement(fill, A + "schemeClr").set("val", "dk1")
    return rPr


def _append_run(para, rPr_proto, text, superscript=False, lang=TEXT_LANG):
    run = etree.Element(A + "r")
    # An rPr is always created now, because lang has to live somewhere. Cloning
    # the prototype first keeps every inherited property; setting lang on the
    # clone cannot reach the prototype, so the palette stays intact for the
    # next block that borrows it. An rPr carrying only lang inherits the rest,
    # so the run with no prototype is unchanged in appearance.
    if rPr_proto is not None:
        rPr = _theme_colour(deepcopy(rPr_proto))
        run.append(rPr)
    else:
        rPr = etree.SubElement(run, A + "rPr")
    if lang:
        rPr.set("lang", lang)
    if superscript:
        rPr.set("baseline", SUPERSCRIPT_BASELINE)
    t = etree.SubElement(run, A + "t")
    t.text = text
    t.set("{http://www.w3.org/XML/1998/namespace}space", "preserve")
    end = para.find(A + "endParaRPr")
    if end is not None:
        end.addprevious(run)
    else:
        para.append(run)
    return run


def _invisible(block):
    texts = [r.get("text", "") for r in (block.get("runs") or [])]
    joined = "".join(texts)
    return bool(texts) and not joined.replace("\u200b", "").strip()


def _build_paragraph(palette, block, lang=TEXT_LANG):
    style = block.get("style", BODY)
    try:
        proto = palette.paragraph_proto(style)
    except KeyError:
        # blank_on_build writes an INVISIBLE run (U+200B) into stray empty
        # placeholders (P1, 2026-08-31). Such a shape has only gap
        # paragraphs, so there is nothing to clone - and nothing worth
        # cloning: the text cannot be seen, formatting is moot. A gap
        # prototype (or a bare paragraph) serves. Visible text still fails
        # loudly, exactly as before.
        if _invisible(block) and palette.paragraphs:
            proto = next(iter(palette.paragraphs.values()))
        else:
            raise
    para = _blank(deepcopy(proto))
    # The paragraph mark carries its own language and proofs the empty line
    # after the last run, so it is set too.
    end = para.find(A + "endParaRPr")
    if end is not None and lang:
        end.set("lang", lang)
    if style == GAP:
        # CE2: spacing computed at render time rides on the block. spcBef
        # on the empty paragraph pushes the next entry down.
        pts = block.get("space_pts")
        if pts:
            pPr = para.find(A + "pPr")
            if pPr is None:
                pPr = etree.SubElement(para, A + "pPr")
                para.insert(0, pPr)
            for tag in ("spcBef",):
                el = pPr.find(A + tag)
                if el is not None:
                    pPr.remove(el)
                # schema position (owner ruling 2026-09-14): pPr is a
                # sequence lnSpc, spcBef, spcAft, bullet elements, tabLst,
                # defRPr, extLst - spcBef goes right after lnSpc, never at
                # the end (35 pages carried it after buClr; PowerPoint
                # tolerated it, the schema layer of gate 0 does not)
                spc = etree.Element(A + tag)
                etree.SubElement(spc, A + "spcPts").set("val", str(int(pts) * 100))
                ln = pPr.find(A + "lnSpc")
                if ln is not None:
                    ln.addnext(spc)
                else:
                    pPr.insert(0, spc)
        return para, []
    segments = block.get("runs")
    if segments is None:
        segments = [{"text": block.get("text", "")}]
    pending_links = []
    for index, segment in enumerate(segments):
        href = segment.get("href")
        proto = palette.run_proto(style, linked=bool(href))
        _append_run(
            para,
            proto,
            segment.get("text", ""),
            superscript=bool(segment.get("superscript")),
            lang=lang,
        )
        if href:
            pending_links.append((index, href))
    # a block may set its runs' size and weight (the chart header's two
    # lines, owner ruling 2026-09-15: title bold at the subhead's size, the
    # unit line one step smaller and regular)
    if block.get("size_pt") or block.get("bold") is not None:
        for run in para.findall(A + "r"):
            rPr = run.find(A + "rPr")
            if rPr is None:
                rPr = etree.SubElement(run, A + "rPr")
            if block.get("size_pt"):
                rPr.set("sz", str(int(round(float(block["size_pt"]) * 100))))
            if block.get("bold") is not None:
                rPr.set("b", "1" if block["bold"] else "0")
    return para, pending_links


def fill_blocks(shape, blocks, lang=TEXT_LANG, bullet_donor=None):
    """Rebuild one text shape from a block sequence. Returns the block count.

    `bullet_donor` is another shape on the slide (mapping bullets_from):
    its bulleted-head prototype's bullet properties are grafted onto this
    shape's prototypes before building, when this shape offers none."""
    if not shape.has_text_frame:
        raise ValueError("shape %r has no text frame" % shape.name)
    txBody = shape.text_frame._txBody
    palette = StylePalette(txBody)
    if bullet_donor is not None:
        graft_bullets(palette, StylePalette(bullet_donor.text_frame._txBody))

    built = []
    for block in blocks:
        para, pending = _build_paragraph(palette, block, lang=lang)
        _lvl = block.get("level") if isinstance(block, dict) else getattr(block, "level", None)
        _sty = block.get("style") if isinstance(block, dict) else getattr(block, "style", None)
        if _sty == BULLET and _lvl and int(_lvl) >= 1:
            # a second-level bullet (owner order 2026-09-16, the chart rail):
            # one more step of 228600 EMU (0.25 in) in from the head's glyph,
            # the same hanging indent and glyph
            pPr = para.find(A + "pPr")
            if pPr is not None:
                pPr.set("marL", str(int(pPr.get("marL") or "171450") + 228600))
                if not pPr.get("indent"):
                    pPr.set("indent", "-171450")
        built.append((para, pending))

    for para in txBody.findall(A + "p"):
        txBody.remove(para)
    for para, _ in built:
        txBody.append(para)

    # Hyperlinks need relationship ids, so go through the python-pptx layer
    # once the paragraphs are in place.
    paragraphs = shape.text_frame.paragraphs
    for para_index, (_, pending) in enumerate(built):
        if not pending:
            continue
        runs = paragraphs[para_index].runs
        for run_index, href in pending:
            runs[run_index].hyperlink.address = href
    return len(built)


def fill_text(shape, text, lang=TEXT_LANG):
    """Convenience wrapper for a single-paragraph slot."""
    return fill_blocks(shape, [{"style": BODY, "text": text}], lang=lang)


def _format_shape(shape, fmt):
    """Page-set text formatting for a template cell (table_block, 2026-09-11).
    plain: no fill, runs not bold in the text colour (tx1). no_bullet: the
    paragraphs lose their bullet and hanging indent. anchor: bodyPr anchor
    ("t" top). Sizes are left to the fonts pass."""
    from pptx.enum.dml import MSO_THEME_COLOR
    A = "{http://schemas.openxmlformats.org/drawingml/2006/main}"
    if fmt.get("plain"):
        shape.fill.background()
    if not shape.has_text_frame:
        return
    if fmt.get("anchor"):
        bodyPr = shape.text_frame._txBody.find(A + "bodyPr")
        if bodyPr is not None:
            bodyPr.set("anchor", str(fmt["anchor"]))
    for para in shape.text_frame.paragraphs:
        if fmt.get("no_bullet"):
            pPr = para._p.get_or_add_pPr()
            for tag in ("buChar", "buAutoNum", "buBlip", "buNone", "buFont", "buSzPct", "buClr"):
                for el in pPr.findall(A + tag):
                    pPr.remove(el)
            # schema order: the bullet element sits before tabLst/defRPr/extLst
            bu = pPr.makeelement(A + "buNone", {})
            tail = [el for tag in ("tabLst", "defRPr", "extLst") for el in pPr.findall(A + tag)]
            if tail:
                tail[0].addprevious(bu)
            else:
                pPr.append(bu)
            pPr.set("marL", "0")
            pPr.set("indent", "0")
        if fmt.get("plain"):
            for run in para.runs:
                run.font.bold = False
                run.font.color.theme_color = MSO_THEME_COLOR.TEXT_1


def shapes_by_name(slide):
    return {shape.name: shape for shape in slide.shapes}


def apply_page(path_in, path_out, slots, lang=TEXT_LANG, remove=(),
               ensure_slidenum=False, bullet_donors=None, fonts=None,
               geometry=None, text_format=None, shape_fills=None, shift_shapes=None,
               para_spacing=None):
    """Apply a mapping of shape name to block sequence, then save.

    This pass rewrites the text inside shapes the caller names, and adds no
    shape - which is what lets qa_pptx compare the think-cell fingerprint
    straight across it with no allowances. It removes shapes ONLY when the
    caller names them in `remove` (mapping manual.remove_on_build, owner
    ruling 2026-08-31): plain template decoration, never a tc-managed shape.
    A named shape that is absent raises - a silent no-op here would hide a
    template rename exactly the way a silent str.replace once did.
    """
    prs = Presentation(path_in)
    index = shapes_by_name(prs.slides[0])
    missing = [name for name in slots if name not in index]
    if missing:
        raise KeyError("shapes not found on slide 1: %s" % missing)
    gone = [name for name in remove if name not in index]
    if gone:
        raise KeyError("remove_on_build names shapes not on slide 1: %s"
                       % gone)
    for name in remove:
        # every shape carrying the name goes (chart_over_cards, 2026-09-17:
        # the master's nine sample label chips share one name); a unique
        # name behaves as before
        for sh in [x for x in prs.slides[0].shapes if x.name == name]:
            el = sh._element
            el.getparent().remove(el)
    if ensure_slidenum:
        ensure_slide_number(prs)
    donors = bullet_donors or {}
    bad_donor = [n for n, d in donors.items() if d not in index]
    if bad_donor:
        raise KeyError("bullet donors not on slide 1: %s"
                       % [donors[n] for n in bad_donor])
    for name, blocks in slots.items():
        if isinstance(blocks, str):
            fill_text(index[name], blocks, lang=lang)
        else:
            fill_blocks(index[name], blocks, lang=lang,
                        bullet_donor=index[donors[name]]
                        if name in donors else None)
    # cell text formatting (table_block, 2026-09-10/11): the template carries
    # a rating scale in bold colour, a tinted column, bulleted labels and one
    # centred column; a table unit has none of that, so the page says per
    # shape what the cell looks like
    for name, fmt in (text_format or {}).items():
        if name not in index:
            raise KeyError("text_format names a shape not on slide 1: %r" % name)
        _format_shape(index[name], fmt or {})
    # page-set geometry (table_block rows re-spaced when the table has fewer
    # rows than the master; connectors take the same four values).
    # All four values are written from the effective getters (the
    # 2026-09-07 zero-width xfrm incident).
    for name, geo in (geometry or {}).items():
        if name not in index:
            raise KeyError("geometry names a shape not on slide 1: %r" % name)
        sh = index[name]
        vals = {"left": sh.left, "top": sh.top, "width": sh.width, "height": sh.height}
        vals.update({k: int(v) for k, v in geo.items() if k in vals})
        sh.left, sh.top, sh.width, sh.height = vals["left"], vals["top"], vals["width"], vals["height"]
    # furniture that belongs to a text block moves with it (owner order
    # 2026-09-22): the green check groups and the hairlines of headed_columns
    # used to stay at their template height while the columns rose, 798892 EMU
    # out of place on 44 of the 78 pages built so far. Matched by name AND the
    # template top, because the master gives all three hairlines one name and a
    # name-keyed dict can only ever move one of them.
    for mv in (shift_shapes or []):
        hits = [sh for sh in prs.slides[0].shapes
                if sh.name == mv["name"] and sh.top is not None and int(sh.top) == int(mv["was_top"])]
        if not hits:
            raise KeyError("shift_shapes names no shape at that height on slide 1: %r at top %s"
                           % (mv["name"], mv["was_top"]))
        for sh in hits:
            sh.top = int(mv["top"])
    # solid fills by theme role (profile_row_stack labels in emphasis order,
    # owner ruling 2026-09-14); verified on the way back like geometry
    if shape_fills:
        from engine.build_table import theme_enum, resolve_role
        for name, role in shape_fills.items():
            if name not in index:
                raise KeyError("shape_fills names a shape not on slide 1: %r" % name)
            sh = index[name]
            sh.fill.solid()
            sh.fill.fore_color.theme_color = theme_enum(resolve_role(role))
    # explicit run sizes (owner 2026-09-03): stamped AFTER filling so no
    # slot relies on placeholder inheritance ("coincidentally right is
    # not written-down right" - the 8pt footer case)
    from pptx.util import Pt as _Pt
    for name, pt_size in (fonts or {}).items():
        if name in index and index[name].has_text_frame:
            for para in index[name].text_frame.paragraphs:
                for run in para.runs:
                    run.font.size = _Pt(pt_size)
    # paragraph spacing that follows the content size (owner order
    # 2026-10-06): the template's absolute spcBef / spcAft are scaled by the
    # ratio the page declares, so a smaller size buys the room the line
    # model counted on. Percentage spacing already follows the line and is
    # left alone.
    for name, factor in (para_spacing or {}).items():
        if name not in index:
            raise KeyError("para_spacing names a shape not on slide 1: %r" % name)
        if not index[name].has_text_frame:
            continue
        for para in index[name].text_frame.paragraphs:
            ppr = para._p.find(A + "pPr")
            if ppr is None:
                continue
            for tag in ("spcBef", "spcAft"):
                el = ppr.find(A + tag)
                if el is not None and len(el) and el[0].tag == A + "spcPts" and el[0].get("val"):
                    el[0].set("val", str(max(0, int(round(int(el[0].get("val")) * float(factor))))))
    prs.save(path_out)
    problems = verify_written(path_out, slots, remove=remove)
    if geometry:
        back = shapes_by_name(Presentation(path_out).slides[0])
        for name, geo in geometry.items():
            for k, v in geo.items():
                if k in ("left", "top", "width", "height") and int(getattr(back[name], k)) != int(v):
                    problems.append("geometry %s.%s: wrote %d, file says %d"
                                    % (name, k, int(v), int(getattr(back[name], k))))
    if shift_shapes:
        _back = Presentation(path_out).slides[0].shapes
        for mv in shift_shapes:
            left_behind = [sh.name for sh in _back if sh.name == mv["name"] and sh.top is not None
                           and int(sh.top) == int(mv["was_top"])]
            landed = [sh.name for sh in _back if sh.name == mv["name"] and sh.top is not None
                      and int(sh.top) == int(mv["top"])]
            if left_behind or not landed:
                problems.append("shift_shapes %s: wanted top %d, file still has %d shape(s) at %d"
                                % (mv["name"], int(mv["top"]), len(left_behind), int(mv["was_top"])))
    if shape_fills:
        from engine.build_table import theme_enum, resolve_role
        back = shapes_by_name(Presentation(path_out).slides[0])
        for name, role in shape_fills.items():
            want = theme_enum(resolve_role(role))
            got = back[name].fill.fore_color.theme_color if back[name].fill.type is not None else None
            if got != want:
                problems.append("shape_fills %s: wrote %s, file says %s" % (name, want, got))
    if problems:
        raise RuntimeError(
            "write-back verification failed - the save reported success "
            "but the FILE does not carry the content (the no-op-save / "
            "unwritten-script family, owner rule 2026-09-03: verify "
            "against the file, never the output):\n  "
            + "\n  ".join(problems))
    return path_out


def _expected_plain(blocks):
    """The plain text a block sequence should read back as."""
    if isinstance(blocks, str):
        return blocks
    paras = []
    for b in blocks:
        b = b if isinstance(b, dict) else b.model_dump()
        if b.get("runs") is not None:
            paras.append("".join(r.get("text", "") for r in b["runs"]))
        else:
            paras.append(b.get("text", "") or "")
    return "\n".join(paras)


def verify_written(path_out, slots, remove=()):
    """Read the SAVED file back and assert every written slot carries its
    text and every removed shape is gone (owner rule 2026-09-03: a
    file-changing operation is verified on the file itself - twice bitten
    by success-reporting writes that never landed)."""
    prs = Presentation(path_out)
    index = shapes_by_name(prs.slides[0])
    problems = []
    for name, blocks in slots.items():
        shape = index.get(name)
        if shape is None or not shape.has_text_frame:
            problems.append("%s: written slot missing from the saved file"
                            % name)
            continue
        want = _expected_plain(blocks)
        got = shape.text_frame.text
        if got != want:
            problems.append("%s: saved file reads %r, expected %r"
                            % (name, got[:60], want[:60]))
    for name in remove:
        if name in index:
            problems.append("%s: removed shape still in the saved file"
                            % name)
    return problems


def main():
    """CLI: apply a slots file produced by build_page to a think-cell output.

        python engine/postprocess.py filled.pptx \
            --slots build/out.slots.json -o build/final.pptx

    Phase 0 finding F11: think-cell renumbers its own shapes on every run, so
    the slots file must only ever name manually assigned slot_ shapes.
    """
    import argparse
    import json

    parser = argparse.ArgumentParser()
    parser.add_argument("pptx", help="deck produced by opening the .ppttc")
    parser.add_argument("--slots", required=True, help="out.slots.json")
    parser.add_argument("-o", "--out", required=True)
    parser.add_argument(
        "--ensure-slidenum", action="store_true",
        help="clone the slide layout's slide-number placeholder onto the "
             "slide when the slide lacks one (no-op when present; no-op "
             "when the layout has none, e.g. the cover)")
    parser.add_argument(
        "--lang",
        default=TEXT_LANG,
        help="language stamped on every generated run. The template inherits "
        "fr-FR on some paragraphs, which makes PowerPoint underline English copy",
    )
    args = parser.parse_args()

    with open(args.slots, encoding="utf-8") as fh:
        payload = json.load(fh)
    shapes = payload.get("shapes", payload)

    for warning in payload.get("warnings", []):
        print("WARNING  %s" % warning)

    apply_page(args.pptx, args.out, shapes, lang=args.lang,
               remove=payload.get("remove") or (),
               ensure_slidenum=args.ensure_slidenum,
               bullet_donors=payload.get("bullet_donors") or {},
               fonts=payload.get("fonts") or {})
    print("filled   %d shapes" % len(shapes))
    print("lang     %s" % args.lang)
    print("out      %s" % args.out)
    return 0


if __name__ == "__main__":
    import sys

    sys.exit(main())
