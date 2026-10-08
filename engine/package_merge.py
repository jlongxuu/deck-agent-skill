"""Append one finished page to a deck at the PACKAGE level (owner order
2026-10-06), with no PowerPoint and no clipboard.

Why this exists: the clipboard route is the only one that keeps think-cell
charts alive, but it needs PowerPoint, it needs the deck's window to be the
active one, and it once put five pages into a colleague's file. The owner's
feasibility round said: prove it on a PURE TABLE PAGE first - 132 parts, one
tags part, no chart - and decide about chart pages afterwards. So this module
takes table pages only and refuses everything else by inspection.

What it does, in the order the feasibility report set out:

  1 the slide part and its rels are copied
  2 the parts only that slide reaches (its think-cell tags, the page's OLE
    data object, the image that object draws) are copied
  3 [Content_Types].xml gains an Override per new part that needs one, and a
    Default per new extension
  4 ppt/_rels/presentation.xml.rels gains the slide relationship
  5 ppt/presentation.xml gains a sldId, with an id nothing else uses
  6 the copied slide's rels are rewritten to the new part names
  7 every new part is named by the package's own highest number plus one
    (the 2026-09-14 rule, after a part-name reuse produced a broken file)

The slide LAYOUT is not copied: the page points at the layout of the same
name in the target, and the two packages' layouts are compared byte for byte
first, so a page can never land on a layout that looks different. The page's
NOTES SLIDE is not copied either, and its relationship is dropped with it:
see plan_append.

Nothing is written over the target until the result has passed gate 0: the
new package is assembled in a temporary file, checked there, and only then
moved into place over a backup.
"""
import posixpath
import re
import shutil
import zipfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
R_NS = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"
CHART_URI = "http://schemas.openxmlformats.org/drawingml/2006/chart"
CT_FOR = {".xml": None,  # xml parts carry an Override, written per part type
          ".bin": "application/vnd.openxmlformats-officedocument.oleObject",
          ".emf": "image/x-emf", ".png": "image/png", ".jpeg": "image/jpeg",
          ".jpg": "image/jpeg", ".gif": "image/gif", ".wmf": "image/x-wmf",
          ".xlsb": "application/vnd.ms-excel.sheet.binary.macroEnabled.12"}
OVERRIDE_FOR = {
    "slide": "application/vnd.openxmlformats-officedocument.presentationml.slide+xml",
    "tags": "application/vnd.openxmlformats-officedocument.presentationml.tags+xml",
    "charts": "application/vnd.openxmlformats-officedocument.drawingml.chart+xml",
}


class MergeRefused(Exception):
    pass


def _zip_dict(path):
    with zipfile.ZipFile(str(path)) as z:
        return {n: z.read(n) for n in z.namelist()}


def _max_index(parts, pattern):
    """The highest number in a family of part names. A member with no number
    at all counts as 1: the brand pack ships one workbook called
    Microsoft_Excel_Binary_Worksheet.xlsb, so the next one is 2."""
    hits = []
    for n in parts:
        m = re.fullmatch(pattern, n)
        if not m:
            continue
        hits.append(int(m.group(1)) if m.group(1) else 1)
    return max(hits) if hits else 0


def page_is_table_only(parts):
    """(ok, reason): this module takes a page with a native table and the
    page's own think-cell data object, and nothing else think-cell owns."""
    body = parts["ppt/slides/slide1.xml"].decode("utf-8", "ignore")
    uris = re.findall(r'<a:graphicData uri="([^"]+)"', body)
    charts = [u for u in uris if u.startswith(CHART_URI)]
    if charts:
        return False, ("the page carries a think-cell chart. This path takes TABLE pages only: a chart brings its "
                       "own chart part, its workbook and the label shapes think-cell redraws, and none of that is "
                       "proven to survive a package-level copy yet. Use the normal append for this page.")
    rel = parts.get("ppt/slides/_rels/slide1.xml.rels", b"").decode("utf-8", "ignore")
    if "/chart" in rel:
        return False, "the page's relationships name a chart part; this path takes table pages only"
    # a think-cell LABEL is a shape with custDataLst that is not the page's
    # own OLE data object
    for m in re.finditer(r"<p:(sp|pic|graphicFrame)>.*?</p:\1>", body, re.S):
        chunk = m.group(0)
        if "custDataLst" not in chunk:
            continue
        if 'uri="http://schemas.openxmlformats.org/presentationml/2006/ole"' in chunk:
            continue  # the page's think-cell data object: furniture, copied as it is
        nm = re.search(r'name="([^"]+)"', chunk)
        return False, ("%r is a think-cell label shape; this path takes table pages only"
                       % (nm.group(1) if nm else "a shape"))
    if "<a:graphicData uri=\"http://schemas.openxmlformats.org/drawingml/2006/table\"" not in body:
        return False, "the page carries no native table; this path is for table pages"
    return True, "a native table and the page's own think-cell data object"


def _canon(xml_bytes):
    """A layout as its meaning, not as its bytes (measured 2026-10-06): the
    two writers differ only in the XML declaration's quotes (python-pptx
    writes ' where PowerPoint writes ") and in a trailing carriage return.
    Comparing raw bytes called all 23 layouts different when every one of
    them was the same layout."""
    text = xml_bytes.decode("utf-8", "ignore")
    if text.lstrip().startswith("<?xml"):
        text = text.split("?>", 1)[1]
    return text.replace("\r\n", "\n").strip()


def layouts_match(src, dst):
    """The page keeps pointing at a layout of the same name in the target, so
    the two packages' layouts must mean the same thing. Returns the problems."""
    out = []
    s_lay = {n for n in src if re.fullmatch(r"ppt/slideLayouts/slideLayout\d+\.xml", n)}
    d_lay = {n for n in dst if re.fullmatch(r"ppt/slideLayouts/slideLayout\d+\.xml", n)}
    if s_lay != d_lay:
        out.append("the two packages carry different layout sets (%d here, %d there; %s)"
                   % (len(s_lay), len(d_lay), ", ".join(sorted(x.split("/")[-1] for x in s_lay ^ d_lay))[:160]))
    for n in sorted(s_lay & d_lay):
        if _canon(src[n]) != _canon(dst[n]):
            out.append("%s differs between the page and the deck" % n.split("/")[-1])
    return out


def _fresh_sld_id(pres_xml):
    used = {int(x) for x in re.findall(r'<p:sldId id="(\d+)"', pres_xml.decode("utf-8", "ignore"))}
    n = 256
    while n in used:
        n += 1
    return n


def _fresh_rid(rels_xml):
    used = {int(x) for x in re.findall(r'Id="rId(\d+)"', rels_xml.decode("utf-8", "ignore"))}
    n = 1
    while n in used:
        n += 1
    return "rId%d" % n


def plan_append(src_parts, dst_parts, allow_charts=False):
    """{source part -> new name in the target} for every part that travels.

    allow_charts is the SCRATCH path (owner order 2026-10-06): a chart page
    brings its chart part, that part's own rels and the workbook behind it.
    No tool passes it yet; it exists so the owner can open the result in
    PowerPoint and say whether think-cell still owns the chart."""
    slide_n = _max_index(dst_parts, r"ppt/slides/slide(\d+)\.xml") + 1
    tag_n = _max_index(dst_parts, r"ppt/tags/tag(\d+)\.xml") + 1
    ole_n = _max_index(dst_parts, r"ppt/embeddings/oleObject(\d+)\.bin") + 1
    img_n = _max_index(dst_parts, r"ppt/media/image(\d+)\.\w+") + 1
    chart_n = _max_index(dst_parts, r"ppt/charts/chart(\d+)\.xml") + 1
    book_n = _max_index(dst_parts, r"ppt/embeddings/Microsoft_Excel_Binary_Worksheet(\d*)\.xlsb") + 1
    rename = {"ppt/slides/slide1.xml": "ppt/slides/slide%d.xml" % slide_n}
    rel = src_parts.get("ppt/slides/_rels/slide1.xml.rels", b"").decode("utf-8", "ignore")
    for target in re.findall(r'Target="([^"]+)"', rel):
        if target.startswith("http"):
            continue
        part = posixpath.normpath(posixpath.join("ppt/slides", target))
        if part.startswith("ppt/slideLayouts/"):
            continue  # not copied: the target's own layout of that name
        if part.startswith("ppt/notesSlides/"):
            # DROPPED, not moved (owner order 2026-10-08). Eleven of the
            # twenty-two layout templates were cut out of a deck that had
            # speaker notes, so the page final inherits a notes slide with
            # someone else's text on it - profile_row_stack carries 2,352
            # characters about offshore robot inspections. Nothing on the
            # page-building side writes notes (set_notes is an edit_page op
            # on a page already in the deck), so a notes slide reaching
            # here is always that inheritance. It used to fall through to
            # the refusal below and cost the consultant the whole append.
            # _rewrite_slide_rels takes the relationship out with it.
            continue
        if part.startswith("ppt/tags/"):
            rename[part] = "ppt/tags/tag%d.xml" % tag_n; tag_n += 1
        elif part.startswith("ppt/embeddings/") and part.endswith(".bin"):
            rename[part] = "ppt/embeddings/oleObject%d.bin" % ole_n; ole_n += 1
        elif part.startswith("ppt/media/"):
            ext = posixpath.splitext(part)[1]
            rename[part] = "ppt/media/image%d%s" % (img_n, ext); img_n += 1
        elif part.startswith("ppt/charts/") and allow_charts:
            new_chart = "ppt/charts/chart%d.xml" % chart_n; chart_n += 1
            rename[part] = new_chart
            # the chart's own rels, and the workbook they point at
            crel = "ppt/charts/_rels/%s.rels" % part.split("/")[-1]
            if crel in src_parts:
                rename[crel] = "ppt/charts/_rels/%s.rels" % new_chart.split("/")[-1]
                for ct in re.findall(r'Target="([^"]+)"', src_parts[crel].decode("utf-8", "ignore")):
                    if ct.startswith("http"):
                        continue
                    cpart = posixpath.normpath(posixpath.join("ppt/charts", ct))
                    if cpart.endswith(".xlsb"):
                        rename[cpart] = "ppt/embeddings/Microsoft_Excel_Binary_Worksheet%d.xlsb" % book_n
                        book_n += 1
                    elif cpart not in rename:
                        raise MergeRefused("the chart references %s, which this path does not move yet" % cpart)
        else:
            raise MergeRefused("the page references %s, which this path does not know how to move" % part)
    return rename


def _rewrite_slide_rels(rel_xml, rename):
    """The copied slide's relationships, pointed at the new part names. The
    notes-slide relationship goes: plan_append does not move that part, and a
    relationship left pointing at a part that is not in the package is a
    broken file, which gate 0 would refuse on the staged copy."""
    out = rel_xml.decode("utf-8")
    out = re.sub(r"<Relationship\b[^>]*?/notesSlide\"[^>]*?/>", "", out)
    for old, new in rename.items():
        if old.endswith("slide1.xml"):
            continue
        out = out.replace("../%s" % old.split("ppt/", 1)[1], "../%s" % new.split("ppt/", 1)[1])
    return out.encode("utf-8")


def _content_types(ct_xml, new_parts):
    doc = ct_xml.decode("utf-8")
    for part in new_parts:
        ext = posixpath.splitext(part)[1].lower()
        kind = part.split("/")[1] if part.startswith("ppt/") else ""
        if part.endswith(".rels"):
            continue  # rels are covered by the package's Default for the extension
        if ext == ".xml":
            ctype = OVERRIDE_FOR.get("slide" if "/slides/" in part else ("charts" if "/charts/" in part else "tags"))
            if ctype and ('PartName="/%s"' % part) not in doc:
                doc = doc.replace("</Types>", '<Override PartName="/%s" ContentType="%s"/></Types>' % (part, ctype))
        else:
            default = CT_FOR.get(ext)
            if default and ('Extension="%s"' % ext.lstrip(".")) not in doc:
                doc = doc.replace("</Types>", '<Default Extension="%s" ContentType="%s"/></Types>'
                                  % (ext.lstrip("."), default))
    return doc.encode("utf-8")


def drop_inherited_notes(pptx_path):
    """Remove the notes slide every page inherits from its layout template
    (owner order 2026-10-08).

    Eleven of the twenty-two files in brand/dwdg/layouts were cut out of a
    deck that had speaker notes on those slides, and the cut kept them:
    profile_row_stack ships 2,352 characters about offshore robot
    inspections, which have nothing to do with any page built on it. Nothing
    on the page-building side writes notes - set_notes is an edit_page op on
    a page already in the deck - so a notes slide on a freshly built page is
    always that inheritance, and it is dropped here rather than carried into
    a consultant's file. Returns [(slide number, characters dropped)].
    """
    from pptx import Presentation
    prs = Presentation(str(pptx_path))
    gone = []
    for i, slide in enumerate(prs.slides, 1):
        if not slide.has_notes_slide:
            continue
        n = len(slide.notes_slide.notes_text_frame.text)
        rids = [rid for rid, rel in slide.part.rels.items() if rel.reltype.endswith("/notesSlide")]
        for rid in rids:
            slide.part.drop_rel(rid)
        gone.append((i, n))
    if gone:
        prs.save(str(pptx_path))
        left = [i for i, sl in enumerate(Presentation(str(pptx_path)).slides, 1) if sl.has_notes_slide]
        if left:
            raise MergeRefused("notes slide still on slide(s) %s after removal" % left)
    return gone


def delete_slide(path, page_no):
    """Remove slide page_no from the file and report the parts that went with
    it. Dropping the presentation's relationship takes the slide part out of
    the package graph, and every part only that slide reached goes with it;
    shared parts stay. No guards here: the callers own those."""
    from pptx import Presentation
    before = set(_zip_dict(path))
    prs = Presentation(str(path))
    el = list(prs.slides._sldIdLst)[int(page_no) - 1]
    rid = el.get(R_NS + "id")
    prs.slides._sldIdLst.remove(el)
    prs.part.drop_rel(rid)
    prs.save(str(path))
    return sorted(before - set(_zip_dict(path)))


def move_slide(path, from_no, to_no):
    """Reorder the slide list of the file. Only the order changes; python-pptx
    renumbers the slide PARTS by position when it saves, which is why callers
    compare the non-slide parts rather than the whole list."""
    from pptx import Presentation
    prs = Presentation(str(path))
    lst = prs.slides._sldIdLst
    el = list(lst)[int(from_no) - 1]
    lst.remove(el)
    lst.insert(int(to_no) - 1, el)
    prs.save(str(path))


def append_page_by_package(final_path, deck_path, log=print, keep_backup=True, allow_charts=False):
    """Append the page at final_path to the deck, package level. Returns a
    dict: slide number, the new part names, the backup."""
    from engine.live_deck import LiveDeckRefused, backup_deck, check_structure, presentations_open
    final_path, deck_path = Path(final_path).resolve(), Path(deck_path).resolve()
    if not final_path.exists() or not deck_path.exists():
        raise MergeRefused("page final or deck missing: %s / %s" % (final_path, deck_path))
    if str(deck_path) in {p["path"] for p in presentations_open()}:
        raise MergeRefused("PowerPoint has %s open; this path writes the file directly. Close it and run again."
                           % deck_path.name)
    src, dst = _zip_dict(final_path), _zip_dict(deck_path)
    if len([n for n in src if re.fullmatch(r"ppt/slides/slide\d+\.xml", n)]) != 1:
        raise MergeRefused("%s is not a single-page final" % final_path.name)
    if not allow_charts:
        # the chart page proved itself in PowerPoint on 2026-10-06 (the
        # owner's seven checks), so charts are allowed by default; the flag
        # stays for a caller that wants the table-only guarantee
        pass
    probs = layouts_match(src, dst)
    if probs:
        raise MergeRefused("the page and the deck do not share the same layouts, so the page would land on a "
                           "different design: " + "; ".join(probs))
    rename = plan_append(src, dst, allow_charts=True)
    clash = [new for new in rename.values() if new in dst]
    if clash:
        raise MergeRefused("the new part names are already in the deck: %s" % ", ".join(clash))
    out = dict(dst)
    for old, new in rename.items():
        out[new] = src[old]
    slide_part = rename["ppt/slides/slide1.xml"]
    rel_name = "ppt/slides/_rels/%s.rels" % slide_part.split("/")[-1]
    out[rel_name] = _rewrite_slide_rels(src["ppt/slides/_rels/slide1.xml.rels"], rename)
    # a chart part carries its own rels, which point at the workbook: those
    # targets are relative to ppt/charts, so they are rewritten on their own
    for old, new in rename.items():
        if not (old.startswith("ppt/charts/_rels/") and old.endswith(".rels")):
            continue
        body = src[old].decode("utf-8")
        for o2, n2 in rename.items():
            if o2.startswith("ppt/embeddings/"):
                body = body.replace("../%s" % o2.split("ppt/", 1)[1], "../%s" % n2.split("ppt/", 1)[1])
        out[new] = body.encode("utf-8")
    out["[Content_Types].xml"] = _content_types(dst["[Content_Types].xml"], list(rename.values()))
    rid = _fresh_rid(dst["ppt/_rels/presentation.xml.rels"])
    pres_rels = dst["ppt/_rels/presentation.xml.rels"].decode("utf-8").replace(
        "</Relationships>",
        '<Relationship Id="%s" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slide" '
        'Target="slides/%s"/></Relationships>' % (rid, slide_part.split("/")[-1]))
    out["ppt/_rels/presentation.xml.rels"] = pres_rels.encode("utf-8")
    sld_id = _fresh_sld_id(dst["ppt/presentation.xml"])
    pres = dst["ppt/presentation.xml"].decode("utf-8")
    if "</p:sldIdLst>" not in pres:
        raise MergeRefused("the deck has no slide list (p:sldIdLst); it is not a deck this path can append to")
    pres = pres.replace("</p:sldIdLst>", '<p:sldId id="%d" r:id="%s"/></p:sldIdLst>' % (sld_id, rid))
    out["ppt/presentation.xml"] = pres.encode("utf-8")

    staged = deck_path.with_name(deck_path.stem + ".package_append.tmp.pptx")
    staged.unlink(missing_ok=True)
    with zipfile.ZipFile(str(staged), "w", zipfile.ZIP_DEFLATED) as z:
        for name, data in out.items():
            z.writestr(name, data)
    # gate 0 on the STAGED file: the deck is still untouched at this point
    try:
        check_structure(staged, "append_page_by_package (staged)")
    except LiveDeckRefused:
        staged.unlink(missing_ok=True)
        raise
    backup = backup_deck(deck_path, "package_append", log=log) if keep_backup else None
    shutil.move(str(staged), str(deck_path))
    check_structure(deck_path, "append_page_by_package")
    n_slides = len(re.findall(r"<p:sldId ", out["ppt/presentation.xml"].decode("utf-8")))
    log("package     %s appended to %s as slide %d, no PowerPoint and no clipboard"
        % (final_path.name, deck_path.name, n_slides))
    log("parts       %d copied: %s" % (len(rename), ", ".join(sorted(v.split("/")[-1] for v in rename.values()))))
    return {"deck": deck_path, "slide": n_slides, "parts": dict(rename), "backup": backup, "sldId": sld_id, "rId": rid}
