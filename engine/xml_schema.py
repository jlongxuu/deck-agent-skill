"""Part-level XML schema validity for a .pptx (owner ruling 2026-09-14,
blind-spot class 3 after the measure_method repair prompt: every part was
present, every reference resolved, the slide list matched, and one
bodyPr carried two spAutoFit elements).

Validation is the ISO/IEC 29500-4:2016 (transitional) XSD set, vendored in
qa/schemas/ISO-IEC29500-4_2016 and applied with lxml to every slide,
slideLayout, slideMaster and notesSlide part.

What is covered: the whole DrawingML / PresentationML grammar of those
parts - element order (sequence), repeated single-occurrence elements,
choice groups (the autofit choice under bodyPr, the fill choice under
tcPr/spPr/rPr, the bullet choices under pPr), unknown elements and
attributes, attribute value types and patterns.

What is NOT validated, and why:
  - mc:AlternateContent is unwrapped to its mc:Choice branch before
    validation (PowerPoint uses the Choice it understands; the schema has
    no element for the wrapper). The mc:Fallback branch is not validated.
  - the xml:space attribute on a:t is dropped (PowerPoint writes it, the
    XSD set does not declare it).
  - a:buSzPct/@val in the 100000 form is allowed (PowerPoint's own form;
    the 2016 pattern expects a percent string). This is the ONE value
    allow-list entry, measured on 14 healthy files / 420 parts.
  - chart, theme, presentation and package-level parts are outside this
    layer (package-level structure is verify_stamp's gate 0).
"""

import re
import zipfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
XSD_MAIN = REPO / "qa" / "schemas" / "ISO-IEC29500-4_2016" / "pml.xsd"
PART_RE = re.compile(r"ppt/(slides|slideLayouts|slideMasters|notesSlides)/[^/]+\.xml")
MC = "{http://schemas.openxmlformats.org/markup-compatibility/2006}"
XML_SPACE = "{http://www.w3.org/XML/1998/namespace}space"
# (local element name, attribute) pairs whose value-pattern errors are PowerPoint's own transitional form
ALLOWED_VALUE_FORMS = {("buSzPct", "val")}
_SCHEMA = None


def schema():
    global _SCHEMA
    if _SCHEMA is None:
        from lxml import etree
        if not XSD_MAIN.exists():
            raise FileNotFoundError("schema set missing: %s" % XSD_MAIN)
        _SCHEMA = etree.XMLSchema(etree.parse(str(XSD_MAIN)))
    return _SCHEMA


def prepare(doc):
    """Unwrap mc:AlternateContent to its Choice branch, drop xml:space and
    mc:* attributes; returns the same tree, edited in place."""
    for ac in list(doc.iter(MC + "AlternateContent")):
        choice = ac.find(MC + "Choice")
        branch = choice if choice is not None else ac.find(MC + "Fallback")
        parent = ac.getparent()
        idx = parent.index(ac)
        for child in (list(branch) if branch is not None else []):
            parent.insert(idx, child)
            idx += 1
        parent.remove(ac)
    for el in doc.iter():
        if XML_SPACE in el.attrib:
            del el.attrib[XML_SPACE]
        for a in list(el.attrib):
            if a.startswith(MC):
                del el.attrib[a]
    return doc


def _allowed(err):
    m = re.match(r"Element '\{[^}]+\}(\w+)', attribute '(\w+)': \[facet 'pattern'\]", str(err.message))
    return bool(m) and (m.group(1), m.group(2)) in ALLOWED_VALUE_FORMS


def xml_schema_violations(pptx_path, max_per_part=6):
    """Violations as strings 'part: line N: message'; empty when clean."""
    from lxml import etree
    sch = schema()
    out = []
    with zipfile.ZipFile(str(pptx_path)) as z:
        for name in z.namelist():
            if not PART_RE.fullmatch(name):
                continue
            try:
                doc = etree.fromstring(z.read(name))
            except etree.XMLSyntaxError as exc:
                out.append("%s: not well-formed XML: %s" % (name, exc))
                continue
            prepare(doc)
            if sch.validate(doc):
                continue
            errs = [e for e in sch.error_log if not _allowed(e)]
            for e in errs[:max_per_part]:
                msg = re.sub(r"\{http://schemas\.openxmlformats\.org/drawingml/2006/main\}", "a:", str(e.message))
                msg = re.sub(r"\{http://schemas\.openxmlformats\.org/presentationml/2006/main\}", "p:", msg)
                out.append("%s: line %s: %s" % (name, e.line, msg[:220]))
            if len(errs) > max_per_part:
                out.append("%s: ... and %d more schema error(s)" % (name, len(errs) - max_per_part))
    return out
