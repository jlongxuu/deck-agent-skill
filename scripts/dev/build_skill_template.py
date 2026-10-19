#!/usr/bin/env python3
"""Build skill/dwdg-slides/template.pptx from the brand master.

The master (brand/dwdg/master_all_layouts.pptx) is a real deck: 22 example
pages carrying client names, real figures, think-cell objects, speaker
notes in two languages and source hyperlinks. The skill ships to Claude,
so none of that may travel with it. The brand itself must travel: the
slide master, all 23 slide layouts, the theme, the logo, the footer rule,
the page number and the decoration.

What this does, in order:

  1. keeps only the example pages of the twelve layouts the catalogue can
     build, in master page order, and drops the other ten pages
  2. drops every notes slide
  3. deletes the think-cell OLE data stores, the think-cell charts and the
     static label text boxes think-cell drew, and marks each chart's
     visual area with a light grey rectangle of the same size
  4. strips every external hyperlink from the kept pages
  5. replaces the example copy with neutral placeholder text
  6. deletes the customXml parts
  7. writes neutral docProps (core, app, custom)

The master is only READ. Run from the repository root:

    python3 scripts/dev/build_skill_template.py
"""
import re
import shutil
import sys
import zipfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
MASTER = REPO / "brand/dwdg/master_all_layouts.pptx"
MASTER_SHA = "03ece0d0a3542b908c663d03c4827508642ea42aa004cf42fe3f3d02baf9f498"
OUT = REPO / "skill/dwdg-slides/template.pptx"

R_NS = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"
A_NS = "{http://schemas.openxmlformats.org/drawingml/2006/main}"

# master page number -> the layout name of brand/dwdg/layouts.yaml.
# These twelve are exactly the layouts engine/page_intent.supported_layouts
# returns, so the example pages and the catalogue agree.
KEEP = [
    (1, "stacked_column_with_insights"),
    (6, "cover_title"),
    (8, "headed_columns"),
    (9, "single_text_block"),
    (11, "main_with_sidebar"),
    (16, "column_simple_with_insights"),
    (17, "data_table"),
    (18, "profile_row_stack"),
    (19, "waterfall_with_insights"),
    (20, "combo_column_line_with_insights"),
    (21, "chart_with_table"),
    (22, "chart_over_cards"),
]

# Replacement copy, by layout name and shape name. A list gives one entry
# per existing paragraph, so each paragraph keeps its own run formatting
# (a bold head stays bold); a paragraph past the end of the list is emptied.
TEXT = {
    "stacked_column_with_insights": {
        "slot_title": ["Title placeholder: the conclusion of the page in one sentence"],
        "slot_left_header": ["Chart title placeholder (unit)"],
        "slot_right_header": ["Rail header placeholder"],
        "slot_right_body": ["Head placeholder", "Body text", "", "Head placeholder",
                            "Body text", "", "Head placeholder", "Body text"],
        "slot_footnote": ["Sources: Source name; Source name", "Notes: Note text"],
    },
    "cover_title": {
        "slot_title": ["Study title placeholder"],
        "slot_subtitle": ["Document type placeholder"],
        "slot_date": ["Month Year"],
    },
    "headed_columns": {
        "slot_title": ["Title placeholder: the conclusion of the page in one sentence"],
        "slot_footnote": ["Sources: Source name; Source name"],
        "slot_col1_head": ["Column header", "Column subhead placeholder"],
        "slot_col2_head": ["Column header", "Column subhead placeholder"],
        "slot_col3_head": ["Column header", "Column subhead placeholder"],
        "slot_col1_body": ["Body text", "", "Body text", "", "Body text"],
        "slot_col2_body": ["Body text", "", "Body text", "", "Body text"],
        "slot_col3_body": ["Body text", "", "Body text", "", "Body text"],
    },
    "single_text_block": {
        "slot_title": ["Part 1"],
        "slot_statement": ["Statement placeholder, one sentence"],
    },
    "main_with_sidebar": {
        "slot_title": ["Title placeholder: the conclusion of the page in one sentence"],
        "slot_subhead": ["Subhead placeholder"],
        "slot_main": ["1   Section head", "Body text | Body text | Body text",
                      "2   Section head", "Body text | Body text | Body text",
                      "3   Section head", "Body text | Body text | Body text",
                      "4   Section head", "Body text | Body text | Body text",
                      "5   Section head", "Body text | Body text | Body text",
                      "6   Section head", "Body text | Body text | Body text",
                      "7   Section head", "Body text | Body text | Body text"],
        "slot_sidebar": ["Sidebar head placeholder", "", "Body text", "", "Body text",
                         "", "Body text", "", "Body text"],
    },
    "column_simple_with_insights": {
        "slot_title": ["Title placeholder: the conclusion of the page in one sentence"],
        "slot_left_header": ["Chart title placeholder (unit)"],
        "slot_right_header": ["Rail header placeholder"],
        "slot_right_body": ["Head placeholder", "Body text", "", "Head placeholder",
                            "Body text", "", "Head placeholder", "Body text"],
        "slot_footnote": ["Sources: Source name; Source name", "Notes: Note text"],
    },
    "data_table": {
        "slot_title": ["Title placeholder: the conclusion of the page in one sentence"],
        "slot_footnote": ["Sources: Source name; Source name", "Notes: Note text"],
        "slot_table_region": ["Table area placeholder"],
    },
    "profile_row_stack": {
        "slot_title": ["Title placeholder: the conclusion of the page in one sentence"],
        "slot_subhead": ["Subhead placeholder"],
        "slot_footnote": ["Sources: Source name; Source name"],
        "slot_label_1": ["Row label"],
        "slot_label_2": ["Row label"],
        "slot_label_3": ["Row label"],
        "slot_label_4": ["Row label"],
        "slot_body_1": ["Body text", "Body text"],
        "slot_body_2": ["Body text", "Body text", "Body text"],
        "slot_body_3": ["Body text", "Body text", "Body text", "Body text", "Body text",
                        "Body text", "Body text", "Body text"],
        "slot_body_4": ["Body text", "Body text", "Body text", "Body text", "Body text",
                        "Body text", "Body text", "Body text"],
    },
    "waterfall_with_insights": {
        "slot_title": ["Title placeholder: the conclusion of the page in one sentence"],
        "slot_left_header": ["Chart title placeholder (unit)"],
        "slot_right_header": ["Rail header placeholder"],
        "slot_right_body": ["Head placeholder", "Body text", "", "Head placeholder",
                            "Body text", "", "Head placeholder", "Body text"],
        "slot_footnote": ["Sources: Source name; Source name", "Notes: Note text"],
    },
    "combo_column_line_with_insights": {
        "slot_title": ["Title placeholder: the conclusion of the page in one sentence"],
        "slot_left_header": ["Chart title placeholder (unit)"],
        "slot_right_header": ["Rail header placeholder"],
        "slot_right_body": ["Head placeholder", "Body text", "", "Head placeholder",
                            "Body text", "", "Head placeholder", "Body text"],
        "slot_footnote": ["Sources: Source name; Source name", "Notes: Note text"],
    },
    "chart_with_table": {
        "slot_title": ["Title placeholder: the conclusion of the page in one sentence"],
        "slot_left_header": ["Chart title placeholder (unit)"],
        "slot_footnote": ["Sources: Source name; Source name", "Notes: Note text"],
        "slot_table_region": ["Table area placeholder"],
    },
    "chart_over_cards": {
        "slot_title": ["Title placeholder: the conclusion of the page in one sentence"],
        "slot_left_header": ["Chart title placeholder", "Unit placeholder (unit)"],
        "slot_footnote": ["Sources: Source name; Source name"],
        "slot_card1_head": ["Card header"], "slot_card2_head": ["Card header"],
        "slot_card3_head": ["Card header"], "slot_card4_head": ["Card header"],
        "slot_card1_body": ["Body text", "Body text"],
        "slot_card2_body": ["Body text", "Body text"],
        "slot_card3_body": ["Body text", "Body text"],
        "slot_card4_body": ["Body text", "Body text"],
    },
}

# Think-cell writes its value and category labels as plain text boxes with
# this name, and draws leader lines as connectors. Both belong to the chart
# and go with it.
TC_LABEL_NAMES = ("Espace réservé du texte 2",)
CONNECTOR_RE = re.compile(r"^(Straight Connector|Connecteur droit)\b")


def sha256(path):
    import hashlib
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def set_paragraph_texts(shape, texts):
    """Write `texts` into the shape, one entry per existing paragraph.

    Each paragraph keeps its first run and that run's formatting, so a bold
    head stays bold and a 12 pt body stays 12 pt; the other runs go, and a
    paragraph past the end of `texts` is emptied.
    """
    paras = shape.text_frame.paragraphs
    for i, para in enumerate(paras):
        want = texts[i] if i < len(texts) else ""
        runs = list(para.runs)
        if not runs:
            continue
        runs[0].text = want
        # a run that carried a hyperlink loses it with the text
        rPr = runs[0]._r.find(A_NS + "rPr")
        if rPr is not None:
            for hl in rPr.findall(A_NS + "hlinkClick"):
                rPr.remove(hl)
        for extra in runs[1:]:
            extra._r.getparent().remove(extra._r)


def grey_chart_area(slide, boxes):
    """One light grey rectangle per chart area, named chart_area_N."""
    from pptx.enum.shapes import MSO_SHAPE
    from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
    from pptx.dml.color import MSO_THEME_COLOR
    from pptx.util import Emu, Pt
    for i, (x, y, cx, cy) in enumerate(boxes, 1):
        box = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Emu(x), Emu(y), Emu(cx), Emu(cy))
        box.name = "chart_area_%d" % i
        box.line.fill.background()
        box.shadow.inherit = False
        box.fill.solid()
        box.fill.fore_color.theme_color = MSO_THEME_COLOR.ACCENT_6
        box.fill.fore_color.brightness = 0.8
        tf = box.text_frame
        tf.vertical_anchor = MSO_ANCHOR.MIDDLE
        para = tf.paragraphs[0]
        para.alignment = PP_ALIGN.CENTER
        run = para.add_run()
        run.text = "Chart area placeholder"
        run.font.name = "Arial"
        run.font.size = Pt(11)
        run.font.bold = True
        run.font.color.theme_color = MSO_THEME_COLOR.TEXT_1


def main():
    from pptx import Presentation

    have = sha256(MASTER)
    if have != MASTER_SHA:
        print("REFUSED: %s is sha256 %s, expected %s" % (MASTER, have, MASTER_SHA))
        return 1
    print("master sha256 %s: as expected, read only" % have)

    OUT.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(MASTER, OUT)
    prs = Presentation(str(OUT))

    keep_idx = {page - 1 for page, _ in KEEP}
    names = {page - 1: name for page, name in KEEP}

    # 1 + 2 + 3 + 5, page by page, before any slide is dropped so the
    # master page numbers still address the right slides
    for i, slide in enumerate(prs.slides):
        if i not in keep_idx:
            continue
        layout_name = names[i]
        boxes, dropped = [], []
        for shape in list(slide.shapes):
            kill = False
            if shape.shape_type is not None and int(shape.shape_type) == 7:  # EMBEDDED_OLE_OBJECT
                kill = True
            elif shape.has_chart if hasattr(shape, "has_chart") else False:
                boxes.append((shape.left, shape.top, shape.width, shape.height))
                kill = True
            elif shape.name in TC_LABEL_NAMES:
                boxes.append((shape.left, shape.top, shape.width, shape.height))
                kill = True
            elif CONNECTOR_RE.match(shape.name or ""):
                kill = True
            if kill:
                dropped.append(shape.name)
                shape._element.getparent().remove(shape._element)
        # one rectangle over the union of the chart frame and the labels
        # think-cell drew for it: that union is the area a reader sees
        if boxes:
            x0 = min(b[0] for b in boxes)
            y0 = min(b[1] for b in boxes)
            x1 = max(b[0] + b[2] for b in boxes)
            y1 = max(b[1] + b[3] for b in boxes)
            grey_chart_area(slide, [(x0, y0, x1 - x0, y1 - y0)])
        # notes
        notes_dropped = 0
        for rid, rel in list(slide.part.rels.items()):
            if rel.reltype.endswith("/notesSlide"):
                notes_dropped += len(slide.notes_slide.notes_text_frame.text)
                slide.part.drop_rel(rid)
        # external hyperlinks
        links = 0
        for rid, rel in list(slide.part.rels.items()):
            if rel.is_external and rel.reltype.endswith("/hyperlink"):
                for el in slide._element.iter():
                    if el.get(R_NS + "id") == rid:
                        el.getparent().remove(el)
                slide.part.drop_rel(rid)
                links += 1
        # placeholder copy
        wrote = []
        for shape in slide.shapes:
            texts = TEXT.get(layout_name, {}).get(shape.name)
            if texts is None or not shape.has_text_frame:
                continue
            set_paragraph_texts(shape, texts)
            wrote.append(shape.name)
        print("page %-2d %-32s dropped %2d shape(s), %d chart area(s) marked, "
              "%d notes char(s), %d link(s); copy replaced in %d slot(s)"
              % (i + 1, layout_name, len(dropped), len(boxes and [1] or []),
                 notes_dropped, links, len(wrote)))

    # the think-cell data store sits on the slide master and on every
    # slide layout as well, invisible at 1588 EMU, and it carries the
    # datasheets of the deck this master was cut from. The brand look does
    # not depend on it and nothing in this skill can drive think-cell, so
    # it goes from the layouts and the master too.
    tc_on_layouts = 0
    for part in list(prs.slide_layouts) + list(prs.slide_masters):
        for shape in list(part.shapes):
            if shape.shape_type is not None and int(shape.shape_type) == 7:
                shape._element.getparent().remove(shape._element)
                tc_on_layouts += 1
    print("think-cell data store removed from %d layout/master part(s)" % tc_on_layouts)

    # 1: drop the other pages
    sld_id_lst = prs.slides._sldIdLst
    for pos, el in reversed(list(enumerate(list(sld_id_lst)))):
        if pos in keep_idx:
            continue
        prs.part.drop_rel(el.get(R_NS + "id"))
        sld_id_lst.remove(el)
    prs.save(str(OUT))
    print("pages kept: %d" % len(Presentation(str(OUT)).slides.__iter__.__self__._sldIdLst))

    # 6 + 7: package level
    rewrite_package(OUT)

    print("wrote %s (%d bytes)" % (OUT, OUT.stat().st_size))
    if sha256(MASTER) != MASTER_SHA:
        print("ALARM: the master changed during the run")
        return 1
    print("master sha256 unchanged after the run")
    return 0


CORE = (
    '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
    '<cp:coreProperties xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties"'
    ' xmlns:dc="http://purl.org/dc/elements/1.1/" xmlns:dcterms="http://purl.org/dc/terms/"'
    ' xmlns:dcmitype="http://purl.org/dc/dcmitype/" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">'
    "<dc:title></dc:title><dc:subject></dc:subject><dc:creator>DoWellDoGood</dc:creator>"
    "<cp:keywords></cp:keywords><dc:description></dc:description><cp:lastModifiedBy></cp:lastModifiedBy>"
    "<cp:revision>1</cp:revision><cp:category></cp:category></cp:coreProperties>"
)

APP = (
    '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
    '<Properties xmlns="http://schemas.openxmlformats.org/officeDocument/2006/extended-properties"'
    ' xmlns:vt="http://schemas.openxmlformats.org/officeDocument/2006/docPropsVTypes">'
    "<Application>Microsoft Macintosh PowerPoint</Application>"
    "<PresentationFormat>Widescreen</PresentationFormat><Slides>12</Slides><Notes>0</Notes>"
    "<HiddenSlides>0</HiddenSlides><MMClips>0</MMClips><ScaleCrop>false</ScaleCrop>"
    "<Company></Company><LinksUpToDate>false</LinksUpToDate><SharedDoc>false</SharedDoc>"
    "<HyperlinksChanged>false</HyperlinksChanged><AppVersion>16.0000</AppVersion></Properties>"
)


REMOVE_PREFIXES = (
    "customXml/",
    "ppt/tags/",            # think-cell's own state, including its datasheets
    "ppt/notesSlides/",
    "ppt/notesMasters/",
    "ppt/webextensions/",   # an add-in reference with a file id in it
    "ppt/handoutMasters/",  # no handouts here, and its theme names CJK fonts
)
REMOVE_EXACT = {
    "docProps/custom.xml",
    "ppt/authors.xml",      # colleague names and their email addresses
    "ppt/commentAuthors.xml",
}

# relationship types a part points at without naming the id in its XML
IMPLICIT = ("/slideLayout", "/slideMaster", "/theme", "/notesMaster", "/handoutMaster",
            "/tableStyles", "/presProps", "/viewProps", "/slide", "/commentAuthors",
            "/authors", "/webextension", "/taskpanes", "/customXml", "/customXmlProps",
            "/extended-properties", "/core-properties", "/thumbnail", "/metadata",
            "/customXmlProperties")

RELS_RE = re.compile(r"<Relationship\b[^>]*?/>")
REL_ID_RE = re.compile(r'Id="([^"]+)"')
REL_TYPE_RE = re.compile(r'Type="([^"]+)"')
REL_TARGET_RE = re.compile(r'Target="([^"]+)"')
REL_MODE_RE = re.compile(r'TargetMode="External"')


def _resolve(owner_rels_name, target):
    """Absolute part name a .rels Target points at."""
    import posixpath
    base = posixpath.dirname(posixpath.dirname(owner_rels_name))
    return posixpath.normpath(posixpath.join(base, target))


def _owner_of(rels_name):
    import posixpath
    return posixpath.join(posixpath.dirname(posixpath.dirname(rels_name)),
                          posixpath.basename(rels_name)[:-5])


def rewrite_package(path):
    """Drop the parts the skill must not carry, then every part nothing
    reaches any more: the think-cell datasheets, the chart parts and the
    pictures of the pages that went. Neutral docProps are written here too.
    """
    src = Path(str(path) + ".tmp")
    Path(path).rename(src)
    with zipfile.ZipFile(src) as zin:
        parts = {item.filename: zin.read(item.filename) for item in zin.infolist()}
    src.unlink()

    removed = sorted(n for n in parts
                     if n.startswith(REMOVE_PREFIXES) or n in REMOVE_EXACT)
    for name in removed:
        del parts[name]

    parts["docProps/core.xml"] = CORE.encode("utf-8")
    parts["docProps/app.xml"] = APP.encode("utf-8")

    # the notes master is gone, so the presentation may not list one, and a
    # shape may not point at a think-cell tag part that is no longer there
    pres = parts["ppt/presentation.xml"].decode("utf-8")
    pres = re.sub(r"<p:notesMasterIdLst>.*?</p:notesMasterIdLst>", "", pres, flags=re.S)
    pres = re.sub(r"<p:handoutMasterIdLst>.*?</p:handoutMasterIdLst>", "", pres, flags=re.S)
    pres = re.sub(r"<p:custDataLst>.*?</p:custDataLst>", "", pres, flags=re.S)
    parts["ppt/presentation.xml"] = pres.encode("utf-8")
    for name in [n for n in parts if n.startswith(("ppt/slides/slide", "ppt/slideLayouts/",
                                                   "ppt/slideMasters/")) and n.endswith(".xml")]:
        text = parts[name].decode("utf-8")
        new_text = re.sub(r"<p:custDataLst>.*?</p:custDataLst>", "", text, flags=re.S)
        if new_text != text:
            parts[name] = new_text.encode("utf-8")

    # drop relationships that point at a part that went, and relationships
    # whose id the owning part no longer names
    for _ in range(6):
        changed = False
        for rels_name in [n for n in parts if n.endswith(".rels")]:
            owner = _owner_of(rels_name)
            owner_xml = parts.get(owner, b"").decode("utf-8", "ignore")
            text = parts[rels_name].decode("utf-8")
            keep = []
            for rel in RELS_RE.findall(text):
                rid = REL_ID_RE.search(rel).group(1)
                rtype = REL_TYPE_RE.search(rel).group(1)
                target = REL_TARGET_RE.search(rel).group(1)
                external = bool(REL_MODE_RE.search(rel))
                if not external and _resolve(rels_name, target) not in parts:
                    changed = True
                    continue
                if (not any(rtype.endswith(t) for t in IMPLICIT)
                        and owner in parts and ('"%s"' % rid) not in owner_xml):
                    changed = True
                    continue
                keep.append(rel)
            if len(keep) != len(RELS_RE.findall(text)):
                body = "".join(keep)
                parts[rels_name] = re.sub(r"(<Relationships[^>]*>).*(</Relationships>)",
                                          lambda m: m.group(1) + body + m.group(2),
                                          text, flags=re.S).encode("utf-8")
        # anything nothing reaches any more
        reachable = {"[Content_Types].xml", "_rels/.rels"}
        queue = ["_rels/.rels"]
        while queue:
            rels_name = queue.pop()
            if rels_name not in parts:
                continue
            for rel in RELS_RE.findall(parts[rels_name].decode("utf-8")):
                if REL_MODE_RE.search(rel):
                    continue
                target = _resolve(rels_name, REL_TARGET_RE.search(rel).group(1))
                if target in reachable or target not in parts:
                    continue
                reachable.add(target)
                import posixpath
                child = posixpath.join(posixpath.dirname(target), "_rels",
                                       posixpath.basename(target) + ".rels")
                if child in parts:
                    reachable.add(child)
                    queue.append(child)
        orphans = [n for n in parts if n not in reachable and not n.endswith(".rels")]
        orphans += [n for n in parts if n.endswith(".rels") and n != "_rels/.rels"
                    and _owner_of(n) not in reachable]
        for name in sorted(set(orphans)):
            del parts[name]
            removed.append(name)
            changed = True
        if not changed:
            break

    # the content types must name only the parts that are left
    ct = parts["[Content_Types].xml"].decode("utf-8")
    ct = re.sub(r'<Override PartName="/([^"]+)"[^>]*/>',
                lambda m: m.group(0) if m.group(1) in parts else "", ct)
    parts["[Content_Types].xml"] = ct.encode("utf-8")

    problems = validate(parts)
    if problems:
        for line in problems:
            print("PACKAGE PROBLEM: %s" % line)
        raise SystemExit("the sanitised package would not open; nothing written")

    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as zout:
        for name in sorted(parts):
            zout.writestr(name, parts[name])
    print("package: %d part(s) removed, docProps rewritten neutral" % len(set(removed)))
    for group in ("customXml/", "ppt/tags/", "ppt/notesSlides/", "ppt/notesMasters/",
                  "ppt/webextensions/", "ppt/embeddings/", "ppt/charts/", "ppt/media/",
                  "ppt/authors.xml"):
        n = len([x for x in set(removed) if x.startswith(group)])
        if n:
            print("    %-24s %d" % (group, n))


def validate(parts):
    """Every reason PowerPoint would offer to repair the file: a part with
    no content type, a content type naming a part that is gone, and a
    relationship id an XML part still uses after the relationship went."""
    import posixpath
    out = []
    ct = parts["[Content_Types].xml"].decode("utf-8")
    defaults = set(re.findall(r'<Default Extension="([^"]+)"', ct))
    overrides = set(re.findall(r'<Override PartName="/([^"]+)"', ct))
    for name in parts:
        if name == "[Content_Types].xml" or name in overrides:
            continue
        if name.rsplit(".", 1)[-1].lower() not in defaults:
            out.append("%s has no content type" % name)
    for name in sorted(overrides - set(parts)):
        out.append("content type names the absent part %s" % name)
    for name in sorted(parts):
        if name.endswith(".rels") or not name.endswith(".xml"):
            continue
        rels = posixpath.join(posixpath.dirname(name), "_rels", posixpath.basename(name) + ".rels")
        ids = set(re.findall(r'Id="([^"]+)"', parts[rels].decode("utf-8"))) if rels in parts else set()
        used = set(re.findall(r'r:(?:id|embed|link|pict|dm|lo|qs|cs)="([^"]+)"',
                              parts[name].decode("utf-8", "ignore")))
        for rid in sorted(used - ids):
            out.append("%s still uses %s, whose relationship is gone" % (name, rid))
    return out


if __name__ == "__main__":
    sys.exit(main())
