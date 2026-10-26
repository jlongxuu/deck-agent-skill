#!/usr/bin/env python3
"""Check a DWDG deck before it goes to a consultant.

    python3 check_deck.py <deck.pptx> [--sources sources.yaml] [--page N]

Every check here reads the file and nothing else: no PowerPoint, no network,
no state on this machine. Python standard library plus python-pptx.

What it reads:

  fit         every text box measured on the real advance widths of the
              brand faces (assets/glyph_widths.json), so a line that would
              run out of its box is reported with how much is over
  type        font sizes against the house floor, and only the brand faces
  colour      theme colours only, or a literal that is exactly a theme colour
  characters  no CJK, no em dash, no en dash
  footnote    Sources unnumbered and semicolon separated, each source name a
              hyperlink; a raised number on the page means a note, and every
              note number has a matching raised number in the body
  title       one sentence, at most two lines when measured
  page number the slide number field is on the page
  geometry    nothing off the slide, nothing on the brand furniture, nothing
              overlapping anything else
  notes       speaker notes inherited from a layout template, and TODO words
  charts      every data label carries its figure as written text and
              matches the chart's own data, every point has one, and no
              figure is left for PowerPoint to render through the region
              of whoever opens the file
  properties  the file properties are no longer the template's
  sources     with --sources: every source the footnotes name is in the file,
              and every url nobody has verified is listed

One line per problem: the page, the shape, what is wrong, what to do.
The last line is PASS or FAIL with the counts.
"""
import argparse
import hashlib
import json
import re
import sys
import unicodedata
from pathlib import Path

HERE = Path(__file__).resolve().parent
GLYPHS_PATH = HERE.parent / "assets" / "glyph_widths.json"

EMU_PER_PT = 12700
EMU_PER_IN = 914400
SLIDE_W = 12192000
SLIDE_H = 6858000

A_NS = "{http://schemas.openxmlformats.org/drawingml/2006/main}"
P_NS = "{http://schemas.openxmlformats.org/presentationml/2006/main}"

# ---------------------------------------------------------------- brand facts
# Read off brand/dwdg/master_all_layouts.pptx, theme1.
THEME_HEX = {
    "dk1": "262626", "lt1": "FFFFFF", "dk2": "00C259", "lt2": "D3F2E1",
    "accent1": "008F43", "accent2": "00C259", "accent3": "CFFFE2",
    "accent4": "2683C6", "accent5": "FFC000", "accent6": "6C6C6C",
    "hlink": "2582C6", "folHlink": "1FADE8",
}
THEME_ALIAS = {"tx1": "dk1", "tx2": "dk2", "bg1": "lt1", "bg2": "lt2"}
BRAND_FACES = {"Arial", "Trebuchet MS", "Futura Medium", "Futura", "+mn-lt", "+mj-lt"}
THEME_MAJOR = "Futura Medium"
THEME_MINOR = "Arial"
TITLE_FACE = "Trebuchet MS"      # the slide master's titleStyle names it
TITLE_PT = 22.0
TITLE_MAX_LINES = 2
TITLE_MAX_CHARS = 160

CONTENT_PT_MIN = 11.0
CONTENT_PT_MAX = 14.0
FOOTER_PT = 8.0
ABSOLUTE_PT_MIN = 8.0

# Roles whose typeface, size and weight are DECLARED by the master or by
# brand/dwdg/mapping.yaml and never move. (face, size, bold); None means
# the role does not fix that value.
#   title        master slideMaster1 txStyles titleStyle: sz 2200 b 1,
#                latin Trebuchet MS, solidFill schemeClr tx2
#   subhead      layout "Title and subtitle" placeholder idx 19:
#                sz 1400 b 1, latin Arial, solidFill schemeClr tx1
#   footnote     the same layout, placeholder idx 18: sz 800
#   chart header mapping.yaml font_sizes [14, 12] on chart_column_header
#   statement    mapping.yaml role_bands section_statement 22
#   column head  no mapping declaration: the master's own example page
#                leaves the run inheriting. It is a HEADER, the same family
#                as the subhead, the rail header and the card head, and the
#                house sets all of those at 14 bold.
DECLARED_ROLES = {
    "title":          ("Trebuchet MS", 22.0, True),
    "subhead":        ("Arial", 14.0, True),
    "footnote":       ("Arial", 8.0, None),
    "chart header":   ("Arial", 14.0, True),
    "chart unit line": ("Arial", 12.0, False),
    "rail header":    ("Arial", 14.0, True),
    "column head":    ("Arial", 14.0, True),
    "card head":      ("Arial", 14.0, True),
    "locator strip":  ("Arial", 12.0, True),
    "section statement": (None, 22.0, None),
}

# measured line pitch as a multiple of the font size (brand engine, 53 samples)
LINE_PITCH = 1.2
# the footnote placeholder leads differently: two lines in 295938 EMU
FOOTNOTE_LINE_EMU = 147969

FOOTER_RULE_EMU = 6453188          # the grey line across the foot of the page
CONTENT_LEFT = 550800
CONTENT_RIGHT = 11676000
TITLE_TOP = 349199
TITLE_BOTTOM = 981074
BODY_TOP = 1436085
BODY_BOTTOM = 5998177
BAND = BODY_BOTTOM - BODY_TOP      # 4562092

# How much of the body band a page's content has to cover.
#
# CALIBRATED 2026-10-26 against the brand master's own example pages, under
# the content based rule (a block counts for the height its text needs).
# The sample is the FULL brand master, brand/dwdg/master_all_layouts.pptx,
# which carries 22 example pages: 16 were counted and 6 left out. The
# skill's own template.pptx carries 12 of those pages, so the calibration
# was never a reading of the template alone. The 16 pages the brand drew
# and meant to be full run from 57 to 99 percent, median 89. The lowest
# is process_chain at 57, a boxes and arrows page with deliberate air.
# 0.55 sits just under that, so no page DWDG drew ever fails DWDG's own
# check, with two points of margin for the difference between this wrap
# model and PowerPoint's own.
#
# The first value was 0.75, set the same day under the OLD rule, which
# counted the box. Counting text instead moved every page down, and 0.75
# then fired on almost everything, which turns a warning into noise.
#
# Tunable: it is a judgement about how much white a DWDG page carries.
# reference/geometry.md carries the same number and the same reasoning;
# change both together.
FILL_MIN = 0.55

# Layouts whose pages are MEANT to be mostly empty: a cover and a section
# divider carry a statement and air, and measuring their fill says nothing.
SPARSE_LAYOUTS = ("cover", "contrast")
# the brand decoration on the left edge of a body page, and the foot band
KEEP_OUT = [
    ("the footer band (rule, logo, copyright, page number)", 0, FOOTER_RULE_EMU, SLIDE_W, SLIDE_H),
    ("the brand mark at the left edge", 0, 246322, 447419, 669587),
]
# shapes that are allowed to live in the footer band
FOOTER_SHAPES = re.compile(r"^(slot_footnote|.*footnote.*|.*slide ?number.*|.*numéro.*|Graphic \d+|ZoneTexte 30)$", re.I)
FURNITURE_PLACEHOLDERS = ("SLIDE_NUMBER", "FOOTER", "DATE")

CJK_RANGES = ((0x3400, 0x4DBF), (0x4E00, 0x9FFF), (0xF900, 0xFAFF),
              (0x3000, 0x303F), (0xFF00, 0xFFEF), (0x20000, 0x2A6DF))
DASHES = {0x2013: "en dash", 0x2014: "em dash"}

TODO_WORDS = re.compile(
    r"\b(todo|to-?do|tbd|tba|fixme|xxx+|placeholder|lorem ipsum|draft note|"
    r"to be (?:completed|written|confirmed|checked)|insert .{0,20}here|\?\?\?)\b", re.I)

# Speaker notes the layout templates carry. Only the hashes travel: a
# sentence of an inherited note, whitespace collapsed and lower-cased, is
# sha256'd and the first 16 hex characters kept. The note text itself is a
# client's and is not in this file.
INHERITED_NOTE_SENTENCES = {
    "02480794e64a0714", "03ba33bac2a3804f", "08b836bddeba4faa", "0bb70245e483447a",
    "0cb4bc65f2f3f455", "10eb964fe1446c98", "1534483fa92b9640", "2369f730656ed8bb",
    "23e9d51824869e3f", "23fa892764b08f8c", "241fc0f5133e5386", "28721a8d32e5752a",
    "2c474add75e6abf9", "33ee204ba576c1fd", "3604ce7c5d95b8bc", "3ae87fd1ba4a6acb",
    "3fa87661325cd17f", "415a7f010f1e7c6e", "45c2b31e468db075", "4749a8ca1b4177cc",
    "4800a9c2e5c63eee", "49c9eb3c12a656d0", "4c626692054bd5cb", "4ff2386b50b7152f",
    "52e136436634749b", "55e2ba6381b18543", "59611ab3361912fe", "5c6e5409e7dd369b",
    "5fa92822938f71df", "6352ee71008e2ac7", "67ac275525406b7e", "6926776a417a8e5b",
    "694bada5ddff6d77", "6a5d86c422cd46ae", "6b31c1998d51930c", "6ba458aab0e22b88",
    "759157de163c408e", "7650b0cd6e6ebff5", "76d7f4ef4c1838b4", "7a2c999a8cb464c1",
    "7bb153445e308765", "7c05e1c36faea551", "7cb9142b6da9417a", "8268cb973d44c1a9",
    "847b981a7393a574", "88ca53ce4d91c64f", "8f15f8779b64ac5f", "91356fa417317178",
    "920d72bcadd43323", "94784e2e86c535f0", "9592507631db0424", "96598eada393eadd",
    "9933854936310092", "9ce68fd8493b2e01", "9dfc5ceed25dee40", "a0c8474287064707",
    "ad2ead7990b10e80", "af39c0b25ba90b89", "b26054ad6c917057", "b460feeb7a47b3ec",
    "b5a7879b34b92808", "bfa7fa1ce4d97786", "c06d66520fe228aa", "c38ba5b6006650f4",
    "d5f34f2ec1ac570e", "d6e18f5ca2529c55", "dbeda9df3db684c2", "e2ab9eee39880e4f",
    "eb8b3fe1896e966c", "ee84d16b00734e01", "f4151d2ab319f5ae", "f4cd1b11402c9300",
    "f6b486e17d1bcd6c", "f6c703b8960410e0", "f9419111f9c9917e",
}

SUPERSCRIPT_DIGITS = "¹²³⁰⁴⁵⁶⁷⁸⁹"
SUPERSCRIPT_MAP = {"¹": "1", "²": "2", "³": "3", "⁰": "0",
                   "⁴": "4", "⁵": "5", "⁶": "6", "⁷": "7",
                   "⁸": "8", "⁹": "9"}

TEMPLATE_PROPERTIES = {"author": "DoWellDoGood", "title": "", "last_modified_by": ""}


# ------------------------------------------------------------------ measuring
class Glyphs:
    """Advance widths of the brand faces, in thousandths of an em."""

    def __init__(self, path=GLYPHS_PATH):
        self.ok = Path(path).exists()
        self.faces = {}
        if self.ok:
            doc = json.loads(Path(path).read_text(encoding="utf-8"))
            self.per_em = float(doc.get("units_per_em", 1000))
            self.faces = doc["faces"]
        else:
            self.per_em = 1000.0

    def face_key(self, typeface, bold):
        name = {"+mj-lt": THEME_MAJOR, "+mn-lt": THEME_MINOR}.get(typeface, typeface)
        if name == "Futura":
            name = "Futura Medium"
        key = "%s|%s" % (name, "bold" if bold else "regular")
        if key in self.faces:
            return key
        fallback = "%s|%s" % (THEME_MINOR, "bold" if bold else "regular")
        return fallback if fallback in self.faces else None

    def width_pt(self, text, typeface, size_pt, bold=False):
        """Printed width of `text` in points, or None when nothing measures it."""
        key = self.face_key(typeface, bold)
        if key is None:
            return None
        face = self.faces[key]
        advance, default = face["advance"], face["default_advance"]
        total = sum(advance.get(ch, default) for ch in str(text))
        return total / self.per_em * float(size_pt)


GLYPHS = Glyphs()


def is_furniture(name, shape):
    """The page number, the date and the footer line the brand master draws.

    They sit in the foot band on purpose, their boxes are the height of the
    cap and not of the line, and nothing a page writes belongs in them.
    """
    try:
        if shape.is_placeholder and any(k in str(shape.placeholder_format.type)
                                        for k in FURNITURE_PLACEHOLDERS):
            return True
    except Exception:  # noqa: BLE001
        pass
    return bool(FOOTER_SHAPES.match(name or ""))


def is_footnote_shape(name, shape):
    """The footnote box: named, or the layout's body placeholder idx 18, or a
    body placeholder sitting under the footer rule."""
    if (name or "").startswith("slot_footnote"):
        return True
    try:
        if shape.is_placeholder and shape.placeholder_format.idx == 18:
            return True
        if (shape.is_placeholder and (shape.top or 0) >= FOOTER_RULE_EMU
                and "BODY" in str(shape.placeholder_format.type)):
            return True
    except Exception:  # noqa: BLE001
        pass
    return False


def wrap_count(pieces, width_pt, glyphs=GLYPHS):
    """Lines a paragraph takes, greedily, on the real widths.

    `pieces` is [(text, typeface, size_pt, bold)] in run order. A word wider
    than the line takes a line of its own, as PowerPoint breaks inside it.
    """
    words = []
    for text, face, size, bold in pieces:
        parts = re.split(r"(\s+)", text)
        for part in parts:
            if not part or part.isspace():
                continue
            w = glyphs.width_pt(part, face, size, bold)
            if w is None:
                return None
            words.append((part, w, glyphs.width_pt(" ", face, size, bold)))
    if not words:
        return 1
    lines, cur = 1, 0.0
    for _word, w, space in words:
        add = w if cur == 0 else space + w
        if cur + add > width_pt and cur > 0:
            lines += 1
            cur = w
        else:
            cur += add
    return lines


# ------------------------------------------------------- format of a text run
def _theme_faces(prs):
    major, minor = THEME_MAJOR, THEME_MINOR
    try:
        xml = prs.slide_masters[0].part.part_related_by(
            "http://schemas.openxmlformats.org/officeDocument/2006/relationships/theme").blob.decode("utf-8")
        for tag, which in (("majorFont", "major"), ("minorFont", "minor")):
            m = re.search(r"<a:%s>.*?<a:latin typeface=\"([^\"]*)\"" % tag, xml, re.S)
            if m and m.group(1):
                if which == "major":
                    major = m.group(1)
                else:
                    minor = m.group(1)
    except Exception:  # noqa: BLE001 - a package that will not answer keeps the defaults
        pass
    return major, minor


def _lvl1_defrpr(element):
    """(size_pt, bold, typeface) from a shape element's own lvl1pPr defRPr."""
    size = bold = face = None
    for lvl in element.iter(A_NS + "lvl1pPr"):
        for rpr in lvl.iter(A_NS + "defRPr"):
            if rpr.get("sz"):
                size = int(rpr.get("sz")) / 100.0
            if rpr.get("b") is not None:
                bold = rpr.get("b") in ("1", "true")
            latin = rpr.find(A_NS + "latin")
            if latin is not None and latin.get("typeface"):
                face = latin.get("typeface")
            break
        break
    return size, bold, face


class FormatBook:
    """Where a run's size, weight and typeface come from when it does not say.

    PowerPoint resolves run -> paragraph -> the shape's own list style ->
    the matching placeholder on the layout -> the same on the master ->
    the master's txStyles -> the theme. This walks the same path; a deck the
    walk cannot answer for falls back to the master's body style, and the
    report says when a measurement rests on a fallback.
    """

    def __init__(self, prs):
        self.prs = prs
        self.major, self.minor = _theme_faces(prs)
        self.master_styles = self._master_styles()

    def _master_styles(self):
        out = {}
        try:
            xml = self.prs.slide_masters[0]._element.xml
        except Exception:  # noqa: BLE001
            return out
        for tag, key in (("titleStyle", "title"), ("bodyStyle", "body"), ("otherStyle", "other")):
            m = re.search(r"<p:%s>(.*?)</p:%s>" % (tag, tag), xml, re.S)
            if not m:
                continue
            lvl = re.search(r"<a:lvl1pPr.*?</a:lvl1pPr>", m.group(1), re.S)
            if not lvl:
                continue
            block = lvl.group(0)
            size = re.search(r'<a:defRPr[^>]*\bsz="(\d+)"', block)
            bold = re.search(r'<a:defRPr[^>]*\bb="(\d)"', block)
            face = re.search(r'<a:defRPr[^>]*>.*?<a:latin typeface="([^"]*)"', block, re.S)
            out[key] = (int(size.group(1)) / 100.0 if size else None,
                        bold.group(1) == "1" if bold else None,
                        face.group(1) if face else None)
        return out

    def _placeholder_chain(self, shape, slide):
        """The same placeholder on the layout and then on the master."""
        out = []
        try:
            if not shape.is_placeholder:
                return out
            idx = shape.placeholder_format.idx
            ph_type = shape.placeholder_format.type
        except Exception:  # noqa: BLE001
            return out
        for part in (slide.slide_layout, slide.slide_layout.slide_master):
            try:
                for cand in part.placeholders:
                    fmt = cand.placeholder_format
                    if fmt.idx == idx or (fmt.type == ph_type and ph_type is not None):
                        out.append(cand)
                        break
            except Exception:  # noqa: BLE001
                continue
        return out

    def _style_key(self, shape):
        try:
            if shape.is_placeholder:
                name = str(shape.placeholder_format.type)
                if "TITLE" in name:
                    return "title"
                return "body"
        except Exception:  # noqa: BLE001
            pass
        return "other"

    def run_format(self, run, para, shape, slide):
        """(size_pt, bold, typeface, source) for one run."""
        size = run.font.size.pt if run.font.size is not None else None
        bold = run.font.bold
        face = run.font.name
        source = "run"
        if size is None or bold is None or face is None:
            s2, b2, f2 = _lvl1_defrpr(shape._element)
            size, bold, face = (size if size is not None else s2,
                                bold if bold is not None else b2,
                                face if face else f2)
            if s2 or f2:
                source = "shape"
        if size is None or bold is None or face is None:
            for cand in self._placeholder_chain(shape, slide):
                s2, b2, f2 = _lvl1_defrpr(cand._element)
                size = size if size is not None else s2
                bold = bold if bold is not None else b2
                face = face if face else f2
                if size is not None and bold is not None and face:
                    source = "layout"
                    break
        if size is None or bold is None or face is None:
            s2, b2, f2 = self.master_styles.get(self._style_key(shape), (None, None, None))
            size = size if size is not None else s2
            bold = bold if bold is not None else b2
            face = face if face else f2
            source = "master"
        if size is None:
            size, source = 18.0, "default"
        if face in (None, "", "+mn-lt"):
            face = self.minor
        elif face == "+mj-lt":
            face = self.major
        return float(size), bool(bold), face, source


# --------------------------------------------------------------- the problems
class Report:
    def __init__(self):
        self.rows = []
        self.warnings = []       # said out loud, counted apart, never a FAIL
        self.notes = []          # said out loud, never counted, never a FAIL

    def add(self, page, shape, kind, message, fix):
        row = {"page": page, "shape": shape or "-", "kind": kind,
               "message": message, "fix": fix, "times": 1}
        for seen in self.rows:
            if (seen["page"], seen["shape"], seen["kind"], seen["message"]) == \
                    (row["page"], row["shape"], row["kind"], row["message"]):
                seen["times"] += 1
                return
        self.rows.append(row)

    def warn(self, page, shape, kind, message, fix):
        """Something a person should look at that does not refuse the page.
        It prints, it is counted on its own line, and it never fails a run."""
        self.warnings.append({"page": page, "shape": shape or "-", "kind": kind,
                              "message": message, "fix": fix})

    def warning_lines(self):
        out = []
        for row in sorted(self.warnings, key=lambda r: (r["page"], r["kind"])):
            out.append("warn p%-3d %-21s %-24s %s  FIX: %s"
                       % (row["page"], row["shape"][:21], row["kind"],
                          row["message"], row["fix"]))
        return out

    def note(self, text):
        """Something the consultant should know that is NOT a problem with
        this deck: it never counts toward the total and never fails a run."""
        self.notes.append(text)

    def __len__(self):
        return len(self.rows)

    def lines(self):
        out = []
        for row in sorted(self.rows, key=lambda r: (r["page"], r["kind"], r["shape"])):
            times = "" if row["times"] == 1 else " (%d times)" % row["times"]
            out.append("p%-3d %-26s %-24s %s%s  FIX: %s"
                       % (row["page"], row["shape"][:26], row["kind"], row["message"],
                          times, row["fix"]))
        return out


# ------------------------------------------------------------------- the walk
def iter_shapes(container, prefix=""):
    for shape in container:
        name = (prefix + (shape.name or "")) if prefix else (shape.name or "")
        yield name, shape
        if shape.shape_type is not None and int(shape.shape_type) == 6:
            for sub in iter_shapes(shape.shapes, name + "/"):
                yield sub


def paragraph_pieces(para, shape, slide, book):
    pieces = []
    for run in para.runs:
        size, bold, face, _src = book.run_format(run, para, shape, slide)
        pieces.append((run.text, face, size, bold))
    return pieces


def paragraph_indent_emu(para):
    pPr = para._p.find(A_NS + "pPr")
    if pPr is None:
        return 0
    try:
        return max(0, int(pPr.get("marL") or 0))
    except ValueError:
        return 0


def paragraph_spacing_pt(para, size_pt):
    """(line pitch, space before, space after) in points."""
    pitch = LINE_PITCH * size_pt
    before = after = 0.0
    pPr = para._p.find(A_NS + "pPr")
    if pPr is not None:
        ln = pPr.find(A_NS + "lnSpc")
        if ln is not None:
            pct = ln.find(A_NS + "spcPct")
            pts = ln.find(A_NS + "spcPts")
            if pct is not None and pct.get("val"):
                pitch = LINE_PITCH * size_pt * int(pct.get("val")) / 100000.0
            elif pts is not None and pts.get("val"):
                pitch = int(pts.get("val")) / 100.0
        for tag, which in ((A_NS + "spcBef", "before"), (A_NS + "spcAft", "after")):
            el = pPr.find(tag)
            if el is None:
                continue
            pts = el.find(A_NS + "spcPts")
            pct = el.find(A_NS + "spcPct")
            value = (int(pts.get("val")) / 100.0 if pts is not None and pts.get("val")
                     else (size_pt * int(pct.get("val")) / 100000.0
                           if pct is not None and pct.get("val") else 0.0))
            if which == "before":
                before = value
            else:
                after = value
    return pitch, before, after


def autofit_kind(shape):
    bodyPr = shape._element.find(".//" + A_NS + "bodyPr")
    if bodyPr is None:
        return "none"
    if bodyPr.find(A_NS + "spAutoFit") is not None:
        return "grow"
    if bodyPr.find(A_NS + "normAutofit") is not None:
        return "shrink"
    return "none"


def text_frame_height_pt(shape, slide, book, in_footer):
    """(needed height in points, available height in points, detail)."""
    tf = shape.text_frame
    lIns = tf.margin_left if tf.margin_left is not None else 91440
    rIns = tf.margin_right if tf.margin_right is not None else 91440
    tIns = tf.margin_top if tf.margin_top is not None else 45720
    bIns = tf.margin_bottom if tf.margin_bottom is not None else 45720
    width_pt = (shape.width - lIns - rIns) / EMU_PER_PT
    if width_pt <= 0:
        return None, None, "the shape has no usable text width"
    total = 0.0
    measured = True
    biggest_pitch = 0.0
    for para in tf.paragraphs:
        pieces = paragraph_pieces(para, shape, slide, book)
        if not pieces:
            size = 12.0
            for run in para.runs:
                size = book.run_format(run, para, shape, slide)[0]
            pitch, before, after = paragraph_spacing_pt(para, size)
            total += pitch + before + after
            continue
        size = max(p[2] for p in pieces)
        indent = paragraph_indent_emu(para) / EMU_PER_PT
        lines = (1 if tf.word_wrap is False
                 else wrap_count(pieces, max(8.0, width_pt - indent)))
        if lines is None:
            measured = False
            lines = 1
        pitch, before, after = paragraph_spacing_pt(para, size)
        if in_footer:
            pitch = FOOTNOTE_LINE_EMU / EMU_PER_PT
        biggest_pitch = max(biggest_pitch, pitch)
        total += lines * pitch + before + after
    need = total + (tIns + bIns) / EMU_PER_PT
    have = shape.height / EMU_PER_PT
    # Half a line of slack: PowerPoint does not clip, it lets the last line
    # hang out of the box, and the master itself ships one-line boxes at the
    # height of the cap, leaving the line's descender outside (slot_subhead
    # is 16.4 pt for a 14 pt line). A page that runs a whole line over is
    # still reported, and a box that lands on what is under it belongs to
    # the overlap check, which reports it there.
    slack = max(1.0, 0.5 * biggest_pitch)
    return need, have + slack, ("measured" if measured else "a face this table does not carry")


def single_line_width_pt(shape, slide, book):
    """Width of the widest paragraph when the box does not wrap."""
    widest = 0.0
    for para in shape.text_frame.paragraphs:
        total = 0.0
        for text, face, size, bold in paragraph_pieces(para, shape, slide, book):
            w = GLYPHS.width_pt(text, face, size, bold)
            if w is None:
                return None
            total += w
        widest = max(widest, total)
    return widest


# ------------------------------------------------------------------- checkers
def check_characters(page, name, text, report):
    for ch in set(text):
        cp = ord(ch)
        if any(lo <= cp <= hi for lo, hi in CJK_RANGES):
            report.add(page, name, "character-cjk",
                       "the text carries the CJK character %r (%s)"
                       % (ch, unicodedata.name(ch, "unnamed")),
                       "a DWDG page is written in English; rewrite the line")
            break
    for cp, label in DASHES.items():
        if chr(cp) in text:
            snippet = text[max(0, text.find(chr(cp)) - 25):text.find(chr(cp)) + 25]
            report.add(page, name, "character-dash",
                       "the text carries an %s near %r" % (label, " ".join(snippet.split())),
                       "use a comma, a colon, or two sentences")


def check_type(page, name, shape, slide, book, in_footer, report):
    for para in shape.text_frame.paragraphs:
        for run in para.runs:
            if not run.text.strip():
                continue
            size, _bold, face, source = book.run_format(run, para, shape, slide)
            if size < ABSOLUTE_PT_MIN - 0.01:
                report.add(page, name, "type-size-floor",
                           "a run is set at %.0f pt, under the %.0f pt floor (%r)"
                           % (size, ABSOLUTE_PT_MIN, run.text[:30]),
                           "raise the size, or cut the text so it fits at %.0f pt" % CONTENT_PT_MIN)
            elif not in_footer and size < CONTENT_PT_MIN - 0.01:
                report.add(page, name, "type-size-body",
                           "a body run is set at %.0f pt, under the %.0f pt body minimum "
                           "(%s, %r)" % (size, CONTENT_PT_MIN, source, run.text[:30]),
                           "body text runs 11 to 14 pt; only the footnote and a rating legend go to 8 pt")
            if face not in BRAND_FACES:
                report.add(page, name, "type-face",
                           "a run is set in %r (%s), which is not a brand face" % (face, source),
                           "the brand faces are Trebuchet MS for titles, Arial for everything else")


def _solid_hex(fill_element):
    """(hex, kind) of a solidFill element: kind is 'theme' or 'literal'."""
    scheme = fill_element.find(A_NS + "schemeClr")
    if scheme is not None:
        return scheme.get("val"), "theme"
    srgb = fill_element.find(A_NS + "srgbClr")
    if srgb is not None:
        return srgb.get("val"), "literal"
    return None, None


def check_colour(page, name, shape, report):
    for solid in shape._element.iter(A_NS + "solidFill"):
        value, kind = _solid_hex(solid)
        if value is None or kind == "theme":
            continue
        upper = str(value).upper()
        if upper in {v.upper() for v in THEME_HEX.values()}:
            report.add(page, name, "colour-literal-theme",
                       "the colour %s is written as a literal, and it is a theme colour" % upper,
                       "name the theme role instead, so a brand change carries")
        else:
            report.add(page, name, "colour-outside-theme",
                       "the colour %s is not a theme colour" % upper,
                       "use a theme role: tx2 for the brand green, accent6 for grey, dk1 for text")


def check_geometry(page, shapes, report):
    boxes = []
    for name, shape in shapes:
        if shape.left is None or shape.top is None or shape.width is None or shape.height is None:
            continue
        if "/" in name:            # a member of a group, placed by the group
            continue
        left, top = int(shape.left), int(shape.top)
        right, bottom = left + int(shape.width), top + int(shape.height)
        if left < 0 or top < 0 or right > SLIDE_W or bottom > SLIDE_H:
            over = max(-left, -top, right - SLIDE_W, bottom - SLIDE_H)
            report.add(page, name, "geometry-off-slide",
                       "the shape runs %0.2f in past the edge of the page" % (over / EMU_PER_IN),
                       "move it inside the content frame, %d to %d EMU across"
                       % (CONTENT_LEFT, CONTENT_RIGHT))
        if not (is_furniture(name, shape) or is_footnote_shape(name, shape)):
            for label, kx, ky, kr, kb in KEEP_OUT:
                ox = max(0, min(right, kr) - max(left, kx))
                oy = max(0, min(bottom, kb) - max(top, ky))
                if ox > 0 and oy > 0 and ox * oy > 0.02 * max(1, int(shape.width) * int(shape.height)):
                    report.add(page, name, "geometry-brand-furniture",
                               "the shape covers %s" % label,
                               "the body ends at %d EMU, which is 0.50 in above the footer rule"
                               % (FOOTER_RULE_EMU - 455011))
                    break
        boxes.append((name, left, top, right, bottom, shape))
    for i in range(len(boxes)):
        for j in range(i + 1, len(boxes)):
            n1, l1, t1, r1, b1, s1 = boxes[i]
            n2, l2, t2, r2, b2, s2 = boxes[j]
            ox = max(0, min(r1, r2) - max(l1, l2))
            oy = max(0, min(b1, b2) - max(t1, t2))
            if ox <= 0 or oy <= 0:
                continue
            area = ox * oy
            smaller = min((r1 - l1) * (b1 - t1), (r2 - l2) * (b2 - t2))
            if smaller <= 0 or area < 0.05 * smaller:
                continue
            if not (_carries_ink(s1) and _carries_ink(s2)):
                continue
            if is_furniture(n1, s1) or is_furniture(n2, s2):
                continue
            if is_footnote_shape(n1, s1) or is_footnote_shape(n2, s2):
                continue
            report.add(page, "%s + %s" % (n1, n2), "geometry-overlap",
                       "the two shapes overlap over %.0f%% of the smaller one"
                       % (100.0 * area / smaller),
                       "move one of them, or make the box the size of its content")


def _carries_ink(shape):
    try:
        if shape.has_text_frame and shape.text_frame.text.strip():
            return True
    except Exception:  # noqa: BLE001
        pass
    try:
        if shape.fill.type is not None and int(shape.fill.type) == 1:
            return True
    except Exception:  # noqa: BLE001
        pass
    try:
        if shape.has_chart or shape.has_table:
            return True
    except Exception:  # noqa: BLE001
        pass
    return False


def _raised_runs(name, frame, out):
    for para in frame.paragraphs:
        for run in para.runs:
            rPr = run._r.find(A_NS + "rPr")
            raised = rPr is not None and rPr.get("baseline") not in (None, "0") \
                and int(rPr.get("baseline") or 0) > 0
            if raised and run.text.strip():
                out.append((name, run.text.strip()))
            for ch in run.text:
                if ch in SUPERSCRIPT_DIGITS:
                    out.append((name, SUPERSCRIPT_MAP[ch]))


def page_superscripts(slide):
    """Every raised number on the page, with the shape it sits in.

    Table cells are walked too: a note marker on a table cell is where the
    note rule most often puts one, and a table shape carries no text frame
    of its own, so a walk over text frames alone reports the note as having
    no mark and asks for a correct note to be deleted.
    """
    out = []
    for name, shape in iter_shapes(slide.shapes):
        if name == "slot_footnote" or is_footnote_shape(name, shape):
            continue
        try:
            if shape.has_table:
                for ri, row in enumerate(shape.table.rows):
                    for ci, cell in enumerate(row.cells):
                        _raised_runs("%s r%dc%d" % (name, ri + 1, ci + 1),
                                     cell.text_frame, out)
                continue
        except Exception:  # noqa: BLE001
            pass
        try:
            if not shape.has_text_frame:
                continue
        except Exception:  # noqa: BLE001
            continue
        _raised_runs(name, shape.text_frame, out)
    return out


def find_footnote(slide):
    for name, shape in iter_shapes(slide.shapes):
        if is_footnote_shape(name, shape):
            return name, shape
    for name, shape in iter_shapes(slide.shapes):
        try:
            if not shape.has_text_frame or shape.top is None:
                continue
        except Exception:  # noqa: BLE001
            continue
        if shape.top > FOOTER_RULE_EMU and shape.text_frame.text.strip().lower().startswith("source"):
            return name, shape
    return None, None


def check_footnote(page, slide, report, sources=None):
    name, shape = find_footnote(slide)
    supers = page_superscripts(slide)
    if shape is None:
        if supers:
            report.add(page, "-", "footnote-missing",
                       "the page raises %d number(s) and carries no footnote"
                       % len(supers),
                       "add the footnote box, or take the raised numbers off")
        return []
    paragraphs = [p for p in shape.text_frame.paragraphs]
    text_of = [" ".join(r.text for r in p.runs) for p in paragraphs]
    sources_line = next((t for t in text_of if t.strip().lower().startswith("source")), None)
    notes_line = next((t for t in text_of if t.strip().lower().startswith("note")), None)

    labels = []
    if sources_line:
        body = sources_line.split(":", 1)[1] if ":" in sources_line else sources_line
        if "," in body and ";" not in body:
            report.add(page, name, "footnote-separator",
                       "the sources are separated by commas",
                       "separate sources with a semicolon: Source one; Source two")
        labels = [s.strip() for s in re.split(r";", body) if s.strip()]
        for label in labels:
            if re.match(r"^\d+[.)]\s", label) or re.match(r"^\(\d+\)", label):
                report.add(page, name, "footnote-source-numbered",
                           "the source %r is numbered" % label,
                           "sources are never numbered; a raised number means a note")
        # which labels carry a hyperlink
        linked = set()
        for para in paragraphs:
            for run in para.runs:
                rPr = run._r.find(A_NS + "rPr")
                if rPr is not None and rPr.find(A_NS + "hlinkClick") is not None:
                    linked.add(run.text.strip())
        for label in labels:
            if label in linked:
                continue
            record = (sources or {}).get_by_label(label) if sources else None
            if sources is None:
                report.add(page, name, "footnote-source-no-link",
                           "the source %r carries no hyperlink" % label,
                           "a source with a url prints as a link; run with --sources to "
                           "check which of them have one")
            elif record is None:
                pass        # the missing-record check below says it better
            elif str(record.get("kind")) == "url":
                report.add(page, name, "footnote-source-no-link",
                           "the source %r is a url record and carries no hyperlink" % label,
                           "write the label as a hyperlink to %s" % record.get("url"))
    elif supers:
        report.add(page, name, "footnote-no-sources",
                   "the footnote names no sources and the page raises a number",
                   "write the Sources line, or take the raised numbers off")

    note_numbers = []
    if notes_line:
        body = notes_line.split(":", 1)[1] if ":" in notes_line else notes_line
        note_numbers = [int(n) for n in re.findall(r"(?:^|\s)(\d+)[.)]\s", body)]
        if not note_numbers and body.strip():
            report.add(page, name, "footnote-note-unnumbered",
                       "the Notes line carries no numbering",
                       "number notes 1. 2. 3. and raise the matching number on the page")
    raised = sorted({int(t) for _s, t in supers if t.isdigit()})
    for number in raised:
        if number not in note_numbers:
            report.add(page, "-", "footnote-raised-without-note",
                       "the page raises %d and the footnote has no note %d" % (number, number),
                       "a raised number means a note; sources are never raised")
    for number in note_numbers:
        if number not in raised:
            report.add(page, name, "footnote-note-without-mark",
                       "note %d is in the footnote and nothing on the page raises it" % number,
                       "raise %d at the spot the note is about, or cut the note" % number)
    return labels


def _marker_runs(frame):
    """(preceding text, marker text) for every raised run of a frame."""
    out = []
    for para in frame.paragraphs:
        tail = ""
        for run in para.runs:
            rPr = run._r.find(A_NS + "rPr")
            raised = (rPr is not None and rPr.get("baseline") not in (None, "0")
                      and int(rPr.get("baseline") or 0) > 0)
            if raised and run.text.strip():
                out.append((tail, run.text.strip()))
            for i, ch in enumerate(run.text):
                if ch in SUPERSCRIPT_DIGITS:
                    out.append((tail + run.text[:i], SUPERSCRIPT_MAP[ch]))
            if run.text:
                tail += run.text
    return out


def check_marker_after_digit(page, slide, report):
    """A note marker straight after a digit reads as an exponent.

    Owner hard rule, mechanized in the engine on 2026-09-07
    (engine/resolve.defer_digit_adjacent_markers, engine/qa_numfmt).
    """
    for name, shape in iter_shapes(slide.shapes):
        if is_footnote_shape(name, shape):
            continue
        frames = []
        try:
            if shape.has_table:
                for ri, row in enumerate(shape.table.rows):
                    for ci, cell in enumerate(row.cells):
                        frames.append(("%s r%dc%d" % (name, ri + 1, ci + 1),
                                       cell.text_frame))
        except Exception:  # noqa: BLE001
            pass
        if not frames:
            try:
                if not shape.has_text_frame:
                    continue
            except Exception:  # noqa: BLE001
                continue
            frames = [(name, shape.text_frame)]
        for where, frame in frames:
            for tail, mark in _marker_runs(frame):
                if tail.rstrip()[-1:].isdigit():
                    report.add(page, where, "marker-after-digit",
                               "the note marker %s sits straight after a digit "
                               "and reads as an exponent (%r)"
                               % (mark, tail.rstrip()[-14:] + "^" + mark),
                               "move the marker to the next content word "
                               "within four tokens, never past a sentence "
                               "end, or rewrite the line so a word follows "
                               "the figure")


def _cell_bullets(cell):
    """(paragraphs with text, how many of them carry a bullet)."""
    withtext, bulleted = 0, 0
    for para in cell.text_frame.paragraphs:
        if not "".join(r.text for r in para.runs).strip():
            continue
        withtext += 1
        pPr = para._p.find(A_NS + "pPr")
        if pPr is not None and pPr.find(A_NS + "buChar") is not None:
            bulleted += 1
    return withtext, bulleted


def check_table_bullets(page, slide, report):
    """A cell holding one fragment carries no bullet: a bullet in front of a
    single value is a list of one (house rule 2026-10-26)."""
    for name, shape in iter_shapes(slide.shapes):
        try:
            if not shape.has_table:
                continue
        except Exception:  # noqa: BLE001
            continue
        for ri, row in enumerate(shape.table.rows):
            if ri == 0:
                continue
            for ci, cell in enumerate(row.cells):
                withtext, bulleted = _cell_bullets(cell)
                if withtext == 1 and bulleted:
                    report.add(page, "%s r%dc%d" % (name, ri + 1, ci + 1),
                               "table-bullet-single",
                               "the cell holds one fragment (%r) and carries "
                               "a bullet" % cell.text.strip()[:30],
                               "a cell with one fragment carries no bullet; "
                               "two or more carry one each")


TABLE_FIGURE = re.compile(r"^[+-]?[\d  ,.]*\d\s*"
                          r"(%|pt|bn|M|k|Mt|kt|GWh|MWh|kWh|TWh|km|m2)?$")


def _cell_fragments(cell):
    """The cell's lines with any note marker left out: a raised number on a
    DWDG page is a note, never part of the figure it sits on."""
    out = []
    for para in cell.text_frame.paragraphs:
        text = ""
        for run in para.runs:
            rPr = run._r.find(A_NS + "rPr")
            if rPr is not None and rPr.get("baseline") not in (None, "0"):
                continue
            text += run.text
        if text.strip():
            out.append(text.strip())
    return out


def _is_number_column(table, ci):
    """Every body cell of this column is a figure. The same rule as
    is_number_column in recipes.md, read off the file instead of the data."""
    frags = []
    for ri in range(1, len(table.rows)):
        frags += _cell_fragments(table.cell(ri, ci))
    return bool(frags) and all(TABLE_FIGURE.match(f) for f in frags)


def _alignments(cell):
    """What the cell's own text paragraphs are aligned to. None is an
    alignment nobody set, which PowerPoint draws left."""
    seen = []
    for para in cell.text_frame.paragraphs:
        if not "".join(r.text for r in para.runs).strip():
            continue
        seen.append(para.alignment)
    return seen


def _align_name(value):
    if value is None:
        return "left (inherited, nobody set it)"
    return str(value).split(" ")[0].split(".")[-1].lower()


def check_table_align(page, slide, report):
    """style.md: the header row is centred, a column whose body cells are all
    figures is centred with its header, and every other column is left."""
    from pptx.enum.text import PP_ALIGN
    for name, shape in iter_shapes(slide.shapes):
        try:
            if not shape.has_table:
                continue
        except Exception:  # noqa: BLE001
            continue
        table = shape.table
        n_cols = len(table.columns)
        for ci in range(n_cols):
            numeric = _is_number_column(table, ci)
            head = _alignments(table.cell(0, ci))
            body = []
            for ri in range(1, len(table.rows)):
                body += _alignments(table.cell(ri, ci))
            want_body = PP_ALIGN.CENTER if numeric else PP_ALIGN.LEFT
            bad_head = [a for a in head if a != PP_ALIGN.CENTER]
            bad_body = [a for a in body if a != want_body]
            if not bad_head and not bad_body:
                continue
            kind = ("a column of figures" if numeric
                    else "a column of text" if ci else "the row label column")
            found = []
            if bad_head:
                found.append("its header is %s" % _align_name(bad_head[0]))
            if bad_body:
                found.append("its cells are %s" % _align_name(bad_body[0]))
            want = ("centred, header and cells together" if numeric
                    else "centred in the header row and left in the cells")
            report.add(page, "%s c%d" % (name, ci + 1), "table-align",
                       "%s, and %s" % (kind, " and ".join(found)),
                       "style.md: %s is %s" % (kind, want))


CHART_NS = "{http://schemas.openxmlformats.org/drawingml/2006/chart}"


def _chart_series(chartspace):
    """Every series of every plot: its name, its cached values, its written
    labels and whether the plot asks PowerPoint to render the figure."""
    out = []
    for ser in chartspace.iter(CHART_NS + "ser"):
        name = ""
        tx = ser.find(CHART_NS + "tx")
        if tx is not None:
            for v in tx.iter(CHART_NS + "v"):
                name = (v.text or "").strip()
                break
        cats = {}
        cat = ser.find(CHART_NS + "cat")
        if cat is not None:
            for pt in cat.iter(CHART_NS + "pt"):
                v = pt.find(CHART_NS + "v")
                cats[int(pt.get("idx", "0"))] = (v.text or "").strip() if v is not None else ""
        values = {}
        val = ser.find(CHART_NS + "val")
        if val is not None:
            for pt in val.iter(CHART_NS + "pt"):
                v = pt.find(CHART_NS + "v")
                text = (v.text or "").strip() if v is not None else ""
                try:
                    values[int(pt.get("idx", "0"))] = float(text)
                except ValueError:
                    continue
        written, deleted = {}, set()
        dlbls = ser.find(CHART_NS + "dLbls")
        if dlbls is not None:
            for dlbl in dlbls.findall(CHART_NS + "dLbl"):
                idx_el = dlbl.find(CHART_NS + "idx")
                if idx_el is None:
                    continue
                idx = int(idx_el.get("val", "0"))
                if dlbl.find(CHART_NS + "delete") is not None:
                    deleted.add(idx)
                    continue
                rich = dlbl.find(".//" + CHART_NS + "rich")
                if rich is None:
                    continue
                parts = [t.text or "" for t in
                         rich.iter("{http://schemas.openxmlformats.org/"
                                   "drawingml/2006/main}t")]
                written[idx] = "".join(parts).strip()
        plot = ser.getparent()
        kind = plot.tag.split("}")[-1] if plot is not None else ""
        out.append({"name": name, "cats": cats, "values": values,
                    "written": written, "deleted": deleted, "kind": kind,
                    "rendered": _series_renders_values(ser, chartspace)})
    return out


LINE_PLOTS = ("lineChart", "line3DChart")


def _needs_label(series, idx):
    """Which points carry a label (charts.md, owner's ruling 2026-10-26).
    Every point of a column, bar, waterfall, area or scatter. On a LINE the
    two ends only: the points between are the line's own job, and a label
    the page asked for in the middle is never reported, because the check
    cannot see the words that asked for it."""
    if series["kind"] not in LINE_PLOTS:
        return True
    # series["values"] is keyed by POINT NUMBER, so sorting it gives the
    # point numbers that carry data and never the data itself. The ends of
    # a line are its first and last POINT, wherever the high and the low
    # happen to fall.
    points = sorted(series["values"].keys())
    return idx in (points[0], points[-1]) if points else False


def _series_renders_values(ser, chartspace):
    """True when PowerPoint is asked to print the value itself, which it
    does through the region of whoever opens the file."""
    for holder in (ser, ser.getparent()):
        if holder is None:
            continue
        dlbls = holder.find(CHART_NS + "dLbls")
        if dlbls is None:
            continue
        show = dlbls.find(CHART_NS + "showVal")
        if show is not None and show.get("val") in ("1", "true"):
            return True
    return False


def _value_axis_shown(chartspace):
    for ax in chartspace.iter(CHART_NS + "valAx"):
        delete = ax.find(CHART_NS + "delete")
        if delete is None or delete.get("val") in ("0", "false"):
            return True
    return False


def _label_number(text):
    """The figure a written label shows: its value, how many decimals it
    prints, and whether it is a percentage. None when it is not a figure."""
    core = text.strip().replace(" ", "").replace(" ", "")
    pct = core.endswith("%")
    if pct:
        core = core[:-1]
    core = core.replace(",", "")
    if not core or not re.fullmatch(r"[+-]?\d*\.?\d+", core):
        return None
    decimals = len(core.split(".")[1]) if "." in core else 0
    return float(core), decimals, pct


def _label_matches(shown, decimals, pct, value):
    """The label against the chart's own cached value, at the rounding the
    label itself prints. A percentage label matches a share held either way."""
    for candidate in ([value, value * 100.0] if pct else [value]):
        if round(candidate, decimals) == round(shown, decimals):
            return True
    return False


def _expected_label(value, decimals, pct, sample):
    body = ("%+." + str(decimals) + "f") if sample.strip().startswith("+") \
        else ("%." + str(decimals) + "f")
    figure = value * 100.0 if pct and abs(value) <= 1 else value
    out = body % figure
    return out + "%" if pct else out


def check_chart_labels(page, slide, report):
    """House rule of 2026-10-26: a data label is a native label with the
    figure WRITTEN IN, so no figure on the page is left to the region
    settings of whoever opens the file. The cost is that a written label
    does not follow the data, and these three checks are what carries it."""
    for name, shape in iter_shapes(slide.shapes):
        try:
            if not shape.has_chart:
                continue
        except Exception:  # noqa: BLE001
            continue
        space = shape.chart._chartSpace
        if _value_axis_shown(space):
            report.add(page, name, "chart-number-localised",
                       "the value axis is shown, so PowerPoint prints its "
                       "ticks through the region of whoever opens the file",
                       "the house keeps the value axis off and lets the "
                       "labels carry the numbers: chart.value_axis.visible "
                       "= False")
        for series in _chart_series(space):
            label_of = series["written"]
            for idx in sorted(series["values"]):
                value = series["values"][idx]
                where = series["cats"].get(idx) or ("point %d" % (idx + 1))
                tag = "%s, %s" % (series["name"] or "the series", where)
                if idx in label_of:
                    text = label_of[idx]
                    parsed = _label_number(text)
                    if parsed is None:
                        continue
                    shown, decimals, pct = parsed
                    if not _label_matches(shown, decimals, pct, value):
                        report.add(page, name, "chart-label-mismatch",
                                   "%s: the label says %r and the chart's "
                                   "data holds %s" % (tag, text,
                                                      _trim(value)),
                                   "rewrite the label as %r, in the same "
                                   "edit as the data" %
                                   _expected_label(value, decimals, pct, text))
                elif idx in series["deleted"]:
                    if _needs_label(series, idx):
                        report.add(page, name, "chart-label-missing",
                                   "%s: the label on this point is switched "
                                   "off, and a line carries a label at each "
                                   "end" % tag,
                                   "write the figure into a label on this "
                                   "point, the way recipes.md section 6c "
                                   "does")
                elif series["rendered"]:
                    report.add(page, name, "chart-number-localised",
                               "%s: the figure is left to PowerPoint, which "
                               "prints it through the region of whoever "
                               "opens the file" % tag,
                               "write the figure into the label: "
                               "point.data_label.text_frame.text = fmt % "
                               "value, and drop the number format")
                elif _needs_label(series, idx):
                    end = (" This is an end of the line, and a line carries "
                           "a label at each end." if series["kind"] in
                           LINE_PLOTS else "")
                    report.add(page, name, "chart-label-missing",
                               "%s: the point carries no label and the house "
                               "keeps the value axis off, so nothing on the "
                               "page says what it is.%s" % (tag, end),
                               "write the figure into a label on this point, "
                               "the way recipes.md section %s does" %
                               ("6c" if series["kind"] in LINE_PLOTS else "6"))


def _trim(value):
    text = "%.4f" % value
    text = text.rstrip("0").rstrip(".")
    return text or "0"


def check_title(page, slide, book, report):
    title = None
    for name, shape in iter_shapes(slide.shapes):
        if name == "slot_title":
            title = (name, shape)
            break
    if title is None:
        for name, shape in iter_shapes(slide.shapes):
            try:
                if shape.is_placeholder and "TITLE" in str(shape.placeholder_format.type):
                    title = (name, shape)
                    break
            except Exception:  # noqa: BLE001
                continue
    if title is None:
        report.add(page, "-", "title-missing", "the page carries no title shape",
                   "every body page has slot_title; a cover uses the cover layout")
        return
    name, shape = title
    text = " ".join(shape.text_frame.text.split())
    if not text:
        report.add(page, name, "title-empty", "the title is empty",
                   "the title is the page's conclusion, in one sentence")
        return
    if len(text) > TITLE_MAX_CHARS:
        report.add(page, name, "title-length",
                   "the title is %d characters, over the %d the box is written for"
                   % (len(text), TITLE_MAX_CHARS),
                   "cut %d characters" % (len(text) - TITLE_MAX_CHARS))
    if text[-1] in ".!:":
        report.add(page, name, "title-punctuation",
                   "the title ends in %r" % text[-1],
                   "a title takes no closing full stop, exclamation or colon")
    sentences = [s for s in re.split(r"(?<=[.!?])\s+", text) if s.strip()]
    if len(sentences) > 1:
        report.add(page, name, "title-two-sentences",
                   "the title reads as %d sentences" % len(sentences),
                   "one sentence; move the second onto the page or cut it")
    size, bold, face, _src = TITLE_PT, True, TITLE_FACE, "master"
    for para in shape.text_frame.paragraphs:
        for run in para.runs:
            size, bold, face, _src = book.run_format(run, para, shape, slide)
            break
        break
    tf = shape.text_frame
    lIns = tf.margin_left if tf.margin_left is not None else 91440
    rIns = tf.margin_right if tf.margin_right is not None else 91440
    width_pt = (shape.width - lIns - rIns) / EMU_PER_PT
    lines = wrap_count([(text, face, size, bold)], width_pt)
    if lines is None:
        report.add(page, name, "title-not-measured",
                   "the title could not be measured: no width table for %r" % face,
                   "add the face to assets/glyph_widths.json, or set the title in Trebuchet MS")
        return
    if lines > TITLE_MAX_LINES:
        per_line = GLYPHS.width_pt(text, face, size, bold) / max(1, lines)
        over_pt = GLYPHS.width_pt(text, face, size, bold) - width_pt * TITLE_MAX_LINES
        cut = int(len(text) * over_pt / max(1.0, GLYPHS.width_pt(text, face, size, bold)))
        report.add(page, name, "title-lines",
                   "the title takes %d lines at %.0f pt, and the box holds %d"
                   % (lines, size, TITLE_MAX_LINES),
                   "cut about %d characters" % max(1, cut))


def check_page_number(page, slide, report):
    for _name, shape in iter_shapes(slide.shapes):
        try:
            if not shape.is_placeholder:
                continue
            if "SLIDE_NUMBER" in str(shape.placeholder_format.type):
                for fld in shape._element.iter(A_NS + "fld"):
                    if fld.get("type") == "slidenum":
                        return
                report.add(page, shape.name, "page-number-static",
                           "the page number is typed, not a field",
                           "insert the slide number field so it follows the page")
                return
        except Exception:  # noqa: BLE001
            continue
    report.add(page, "-", "page-number-missing", "the page carries no slide number field",
               "copy the slide number placeholder from the template, or use a layout that has it")


def check_notes(page, slide, report):
    if not slide.has_notes_slide:
        return
    text = slide.notes_slide.notes_text_frame.text
    if not text.strip():
        return
    for sentence in split_sentences(text):
        if sentence_hash(sentence) in INHERITED_NOTE_SENTENCES:
            report.add(page, "notes", "notes-inherited",
                       "the speaker notes carry a sentence the layout template ships "
                       "(%d characters of notes on this page)" % len(text),
                       "delete the notes slide: it is somebody else's page talk")
            break
    for hit in set(m.group(0) for m in TODO_WORDS.finditer(text)):
        report.add(page, "notes", "notes-todo",
                   "the speaker notes carry %r" % hit,
                   "a note to ourselves does not travel to a client; take it out")


def split_sentences(text):
    for raw in re.split(r"(?<=[.!?…])\s+|\n+", text):
        words = raw.split()
        if len(words) >= 8:
            yield " ".join(words)


def sentence_hash(sentence):
    norm = " ".join(re.sub(r"[^\w\s]", " ", sentence.lower()).split())
    return hashlib.sha256(norm.encode("utf-8")).hexdigest()[:16]


def check_properties(prs, report):
    cp = prs.core_properties
    current = {"author": cp.author or "", "title": cp.title or "",
               "last_modified_by": cp.last_modified_by or ""}
    if current == TEMPLATE_PROPERTIES:
        report.add(0, "file properties", "properties-template-default",
                   "the file properties are still the template's (author %r, no title)"
                   % TEMPLATE_PROPERTIES["author"],
                   "set the title to the deck's title and leave last modified by empty")
        return
    if not (cp.title or "").strip():
        report.add(0, "file properties", "properties-no-title",
                   "the file has no title property",
                   "set it to the deck's own title")
    if (cp.last_modified_by or "").strip():
        report.add(0, "file properties", "properties-last-modified-by",
                   "the file names %r as the last person to change it" % cp.last_modified_by,
                   "clear it: a client file carries no individual's name")


# ----------------------------------------------------------------- sources.yaml
def _norm(label):
    return " ".join(str(label or "").split()).lower()


class Sources:
    def __init__(self, path):
        self.path = Path(path)
        self.records = []
        self.error = None
        try:
            self.records = self._load()
        except Exception as exc:  # noqa: BLE001 - a bad file is reported, never raised
            self.error = str(exc)

    def _load(self):
        text = self.path.read_text(encoding="utf-8")
        try:
            import yaml
            raw = yaml.safe_load(text) or []
        except ImportError:
            raw = self._mini_yaml(text)
        if not isinstance(raw, list):
            raise ValueError("expected a list of source records")
        return [dict(r) for r in raw if isinstance(r, dict)]

    @staticmethod
    def _mini_yaml(text):
        """A list of flat `- key: value` records, without PyYAML."""
        records, current = [], None
        for raw in text.splitlines():
            if not raw.strip() or raw.lstrip().startswith("#"):
                continue
            if raw.startswith("- "):
                current = {}
                records.append(current)
                raw = "  " + raw[2:]
            if current is None:
                continue
            m = re.match(r"\s+([A-Za-z_][A-Za-z0-9_]*):\s*(.*)$", raw)
            if m:
                value = m.group(2).strip()
                if value[:1] in "'\"" and value[-1:] == value[:1]:
                    value = value[1:-1]
                current[m.group(1)] = value
        return records

    def get_by_label(self, label):
        want = _norm(label)
        for rec in self.records:
            if _norm(rec.get("label")) == want:
                return rec
        return None

    @staticmethod
    def _verified(rec):
        return bool(rec.get("verified_at")) and bool(str(rec.get("verified_by_words") or "").strip())

    def unverified_urls(self, labels=None):
        """Url records nobody has opened.

        `labels` is the set of source labels the deck's footnotes actually
        print. A record the deck does not cite is NOT this deck's problem:
        one sources.yaml serves a whole study and a three page extract from
        it cites a handful of the records. Reporting the rest made a clean
        deck read as fifteen failures (measured 2026-10-22 on a three page
        deck against a fifteen record file).
        """
        out = []
        for rec in self.records:
            if str(rec.get("kind")) != "url" or self._verified(rec):
                continue
            if labels is not None and _norm(rec.get("label")) not in labels:
                continue
            out.append(rec)
        return out

    def uncited(self, labels):
        """Records in the file that no footnote in this deck names."""
        return [r for r in self.records if _norm(r.get("label")) not in labels]


# ------------------------------------------------------------------- the main
def check_tables(page, slide, book, report):
    for name, shape in iter_shapes(slide.shapes):
        try:
            if not shape.has_table:
                continue
        except Exception:  # noqa: BLE001
            continue
        table = shape.table
        widths = [c.width for c in table.columns]
        bottom = int(shape.top) + sum(int(r.height) for r in table.rows)
        if bottom > FOOTER_RULE_EMU:
            report.add(page, name, "table-past-footer",
                       "the table ends %.2f in below the footer rule"
                       % ((bottom - FOOTER_RULE_EMU) / EMU_PER_IN),
                       "drop a row, shorten the cells, or move the table up")
        for ri, row in enumerate(table.rows):
            for ci, cell in enumerate(row.cells):
                if ci >= len(widths):
                    continue
                inner = (widths[ci] - 2 * 36000) / EMU_PER_PT
                for para in cell.text_frame.paragraphs:
                    pieces = paragraph_pieces(para, shape, slide, book)
                    for text, face, size, bold in pieces:
                        for word in text.split():
                            w = GLYPHS.width_pt(word, face, size, bold)
                            if w is not None and w > inner:
                                report.add(page, "%s r%dc%d" % (name, ri + 1, ci + 1),
                                           "table-word-splits",
                                           "the word %r is %.2f in wide and the column holds %.2f in"
                                           % (word, w / 72.0, inner / 72.0),
                                           "widen the column or use a shorter word; "
                                           "PowerPoint breaks inside the word otherwise")


def role_of(name, shape, para_index):
    """The declared role of one paragraph, or None when the paragraph is
    ordinary content. Recognised by shape name first, then by placeholder."""
    low = (name or "").lower()
    if low.startswith("slot_title"):
        return "title"
    if low.startswith("slot_subhead"):
        return "subhead"
    if low.startswith("series_strip"):
        return "locator strip"
    if low.startswith("slot_statement"):
        return "section statement"
    if is_footnote_shape(name, shape):
        return "footnote"
    if low.startswith("slot_left_header"):
        return "chart unit line" if para_index >= 1 else "chart header"
    if low.startswith("slot_right_header"):
        return "rail header"
    if re.match(r"^slot_card\d+_head$", low):
        return "card head"
    if re.match(r"^slot_col\d+_head$", low):
        return "column head"
    try:
        if shape.is_placeholder:
            kind = str(shape.placeholder_format.type)
            if "TITLE" in kind and "SUB" not in kind:
                return "title"
            if "SUBTITLE" in kind:
                return "subhead"
    except Exception:  # noqa: BLE001
        pass
    return None


def check_role_type(page, slide, book, report):
    """Every declared role carries the typeface, size and weight the brand
    master and the mapping fix for it."""
    for name, shape in iter_shapes(slide.shapes):
        try:
            if not shape.has_text_frame or not shape.text_frame.text.strip():
                continue
        except Exception:  # noqa: BLE001
            continue
        for pi, para in enumerate(shape.text_frame.paragraphs):
            role = role_of(name, shape, pi)
            if role is None:
                continue
            want = DECLARED_ROLES.get(role)
            if want is None:
                continue
            face_w, size_w, bold_w = want
            for run in para.runs:
                if not run.text.strip():
                    continue
                size, bold, face, src = book.run_format(run, para, shape, slide)
                if face_w and face != face_w:
                    report.add(page, name, "type-role-face",
                               "the %s is set in %r (%s) and the brand fixes "
                               "it at %r" % (role, face, src, face_w),
                               "write run.font.name = %r on the run" % face_w)
                if size_w is not None and abs(size - size_w) > 0.01:
                    report.add(page, name, "type-role-size",
                               "the %s is %.1f pt (%s) and the brand fixes it "
                               "at %.0f pt" % (role, size, src, size_w),
                               "write run.font.size = Pt(%d) on the run" % size_w)
                if bold_w is not None and bool(bold) != bold_w:
                    report.add(page, name, "type-role-weight",
                               "the %s is %s (%s) and the brand fixes it %s"
                               % (role, "bold" if bold else "regular", src,
                                  "bold" if bold_w else "regular"),
                               "write run.font.bold = %s on the run" % bold_w)
                break


def _content_runs(slide, book):
    """(shape name, size) for every run that takes the page's content size."""
    out = []
    for name, shape in iter_shapes(slide.shapes):
        if is_page_furniture(name, shape):
            continue
        try:
            if shape.has_table:
                for ri, row in enumerate(shape.table.rows):
                    for ci, cell in enumerate(row.cells):
                        for para in cell.text_frame.paragraphs:
                            for run in para.runs:
                                if not run.text.strip():
                                    continue
                                size, _b, _f, src = book.run_format(
                                    run, para, shape, slide)
                                if src in ("run", "shape"):
                                    out.append(("%s r%dc%d"
                                                % (name, ri + 1, ci + 1), size))
                                break
                            break
                continue
        except Exception:  # noqa: BLE001
            pass
        try:
            if not shape.has_text_frame or not shape.text_frame.text.strip():
                continue
        except Exception:  # noqa: BLE001
            continue
        for pi, para in enumerate(shape.text_frame.paragraphs):
            if role_of(name, shape, pi) is not None:
                continue
            for run in para.runs:
                if not run.text.strip():
                    continue
                size, _b, _f, src = book.run_format(run, para, shape, slide)
                if src in ("run", "shape"):
                    out.append((name, size))
                break
    return out


def check_content_size(page, slide, book, report):
    """One content size for the page, inside the 11 to 14 band."""
    runs = _content_runs(slide, book)
    if not runs:
        return
    sizes = sorted({round(size, 1) for _n, size in runs})
    for name, size in runs:
        if size < CONTENT_PT_MIN - 0.01 or size > CONTENT_PT_MAX + 0.01:
            report.add(page, name, "type-content-band",
                       "a content run is %.1f pt, outside the %.0f to %.0f pt "
                       "band" % (size, CONTENT_PT_MIN, CONTENT_PT_MAX),
                       "the content size is one size for the page, the largest "
                       "in the band at which every block fits")
            return
    if len(sizes) > 1:
        where = {}
        for name, size in runs:
            where.setdefault(round(size, 1), name)
        report.add(page, "body", "type-content-mixed",
                   "the page's content is set at %s (for example %s)"
                   % (", ".join("%.0f pt" % x for x in sizes),
                      ", ".join("%s at %.0f" % (where[x], x) for x in sizes)),
                   "one content size for the whole page, the largest in 11 to "
                   "14 at which every block fits")


def is_page_furniture(name, shape):
    """Everything that is NOT the page's argument: the title, the subhead,
    the footnote, the page number, the locator strip, the brand furniture."""
    lowered = (name or "").lower()
    if lowered.startswith(("slot_title", "slot_subhead", "series_strip")):
        return True
    if is_furniture(name, shape) or is_footnote_shape(name, shape):
        return True
    try:
        if shape.is_placeholder:
            kind = str(shape.placeholder_format.type)
            if any(k in kind for k in ("TITLE", "SUBTITLE", "SLIDE_NUMBER",
                                       "FOOTER", "DATE")):
                return True
    except Exception:  # noqa: BLE001
        pass
    return False


def content_height_emu(shape, slide, book):
    """The height this shape's CONTENT needs, capped at its box.

    A box taller than its text contributes only its text: stretching a box
    is not a way to fill a page, and before 2026-10-26 it was, because the
    ratio counted the box. Insets count, because they are part of what the
    element declares.
    """
    box = int(shape.height or 0)
    try:
        if shape.has_table:
            total = 0
            widths = [c.width for c in shape.table.columns]
            for row in shape.table.rows:
                tallest = 0
                for ci, cell in enumerate(row.cells):
                    if ci >= len(widths):
                        continue
                    need = _frame_need_emu(cell.text_frame, widths[ci],
                                           shape, slide, book,
                                           default_inset=36000)
                    tallest = max(tallest, need or 0)
                total += tallest
            return min(box, total) if total else box
    except Exception:  # noqa: BLE001
        pass
    try:
        if shape.has_chart:
            return box
    except Exception:  # noqa: BLE001
        pass
    try:
        if not shape.has_text_frame or not shape.text_frame.text.strip():
            return box
    except Exception:  # noqa: BLE001
        return box
    need = _frame_need_emu(shape.text_frame, int(shape.width or 0), shape,
                           slide, book)
    return min(box, need) if need else box


def _frame_need_emu(tf, box_width, shape, slide, book, default_inset=None):
    """Height in EMU the text of one frame needs, insets included."""
    lIns = tf.margin_left if tf.margin_left is not None else (
        default_inset if default_inset is not None else 91440)
    rIns = tf.margin_right if tf.margin_right is not None else (
        default_inset if default_inset is not None else 91440)
    tIns = tf.margin_top if tf.margin_top is not None else (
        default_inset if default_inset is not None else 45720)
    bIns = tf.margin_bottom if tf.margin_bottom is not None else (
        default_inset if default_inset is not None else 45720)
    width_pt = (box_width - lIns - rIns) / EMU_PER_PT
    if width_pt <= 0:
        return None
    total = 0.0
    for para in tf.paragraphs:
        pieces = paragraph_pieces(para, shape, slide, book)
        if not pieces:
            total += LINE_PITCH * 12
            continue
        size = max(p[2] for p in pieces)
        indent = paragraph_indent_emu(para) / EMU_PER_PT
        count = wrap_count(pieces, max(8.0, width_pt - indent))
        if count is None:
            count = 1
        pitch, before, after = paragraph_spacing_pt(para, size)
        total += count * pitch + before + after
    return int(total * EMU_PER_PT) + tIns + bIns


def fill_of(slide, book):
    """(fill ratio, bottom gap, number of content shapes) for one page.

    The ratio is the share of the body band covered VERTICALLY by the
    CONTENT of the page. Covered, never spanned: two blocks with a hole
    between them cover their own heights and nothing in the hole. And a box
    counts for its text, never for the air above and below it.
    """
    spans = []
    lowest = None
    for name, shape in iter_shapes(slide.shapes):
        if "/" in name:                     # a member of a group
            continue
        if shape.top is None or shape.height is None:
            continue
        if is_page_furniture(name, shape) or not _carries_ink(shape):
            continue
        height = content_height_emu(shape, slide, book)
        top = max(BODY_TOP, int(shape.top))
        bottom = min(BODY_BOTTOM, int(shape.top) + height)
        box_bottom = min(BODY_BOTTOM, int(shape.top) + int(shape.height))
        if bottom <= top:
            continue
        spans.append((top, bottom))
        lowest = box_bottom if lowest is None else max(lowest, box_bottom)
    if not spans:
        return None, None, 0
    spans.sort()
    covered, reach = 0, None
    for top, bottom in spans:
        if reach is None or top > reach:
            covered += bottom - top
            reach = bottom
        elif bottom > reach:
            covered += bottom - reach
            reach = bottom
    return covered / float(BAND), BODY_BOTTOM - lowest, len(spans)


def check_fill(page, slide, book, report):
    layout = (slide.slide_layout.name or "").lower()
    if any(word in layout for word in SPARSE_LAYOUTS):
        return
    ratio, gap, count = fill_of(slide, book)
    if ratio is None:
        return
    if ratio >= FILL_MIN:
        return
    report.warn(page, "body", "fill-ratio",
                "the content covers %.0f%% of the body band, under the %.0f%% "
                "floor, and the lowest block ends %d EMU (%.2f in) above the "
                "band's foot" % (ratio * 100, FILL_MIN * 100, gap,
                                 gap / float(EMU_PER_IN)),
                "carry the same words in fewer, wider blocks, or add a chart "
                "or a table the sources already support, or merge this page "
                "with another. The consultant chooses")


def check_slide(page, slide, book, report, sources):
    shapes = list(iter_shapes(slide.shapes))
    for name, shape in shapes:
        try:
            has_text = shape.has_text_frame
        except Exception:  # noqa: BLE001
            has_text = False
        furniture = is_furniture(name, shape)
        if has_text:
            text = shape.text_frame.text
            if text.strip():
                check_characters(page, name, text, report)
                in_footer = (shape.top or 0) >= FOOTER_RULE_EMU or is_footnote_shape(name, shape)
                check_type(page, name, shape, slide, book, in_footer, report)
                if name != "slot_title" and not furniture:
                    need, have, how = text_frame_height_pt(shape, slide, book, in_footer)
                    fit = autofit_kind(shape)
                    if need is None:
                        report.add(page, name, "fit-not-measured", how,
                                   "give the box a width, or name a brand face")
                    elif fit == "none" and need > have + 0.5:
                        report.add(page, name, "fit-overflow",
                                   "the text needs %.1f pt of height and the box is %.1f pt "
                                   "(%.1f pt over, about %d line(s))"
                                   % (need, have, need - have,
                                      max(1, round((need - have) / (LINE_PITCH * 12)))),
                                   "cut the text, or make the box taller inside the body band")
                    elif fit == "shrink" and need > have + 0.5:
                        report.add(page, name, "fit-shrink",
                                   "the text needs %.1f pt and the box is %.1f pt, so PowerPoint "
                                   "shrinks it" % (need, have),
                                   "cut the text instead: a shrunk box breaks the type scale")
                if shape.text_frame.word_wrap is False and not furniture:
                    widest = single_line_width_pt(shape, slide, book)
                    tf = shape.text_frame
                    lIns = tf.margin_left if tf.margin_left is not None else 91440
                    rIns = tf.margin_right if tf.margin_right is not None else 91440
                    room = (shape.width - lIns - rIns) / EMU_PER_PT
                    if widest is not None and widest > room + 0.5:
                        report.add(page, name, "fit-no-wrap",
                                   "the line is %.1f pt wide in a box of %.1f pt and the box "
                                   "does not wrap" % (widest, room),
                                   "shorten the line or widen the box")
        check_colour(page, name, shape, report)
    check_geometry(page, shapes, report)
    check_title(page, slide, book, report)
    check_page_number(page, slide, report)
    labels = check_footnote(page, slide, report, sources)
    check_tables(page, slide, book, report)
    check_notes(page, slide, report)
    check_marker_after_digit(page, slide, report)
    check_table_bullets(page, slide, report)
    check_table_align(page, slide, report)
    check_chart_labels(page, slide, report)
    check_role_type(page, slide, book, report)
    check_content_size(page, slide, book, report)
    check_fill(page, slide, book, report)
    return labels


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("deck")
    ap.add_argument("--sources", default=None, help="the deck's sources.yaml")
    ap.add_argument("--page", type=int, default=None, help="check one page only")
    args = ap.parse_args()

    try:
        from pptx import Presentation
    except ImportError:
        print("check_deck needs python-pptx: python3 -m pip install python-pptx")
        return 2

    deck = Path(args.deck)
    if not deck.exists():
        print("no such file: %s" % deck)
        return 2
    if not GLYPHS.ok:
        print("WARNING: %s is missing, so nothing can be measured for fit" % GLYPHS_PATH)

    prs = Presentation(str(deck))
    book = FormatBook(prs)
    report = Report()
    sources = Sources(args.sources) if args.sources else None
    if sources and sources.error:
        report.add(0, str(Path(args.sources).name), "sources-unreadable",
                   "the sources file could not be read: %s" % sources.error,
                   "a sources.yaml is a list of records with key, label, kind, url, tier")

    check_properties(prs, report)

    used_labels = set()
    pages = 0
    for index, slide in enumerate(prs.slides, 1):
        if args.page and index != args.page:
            continue
        pages += 1
        used_labels.update(check_slide(index, slide, book, report, sources))

    if sources and not sources.error:
        known = {_norm(r.get("label")) for r in sources.records}
        cited = {_norm(label) for label in used_labels}
        for label in sorted(used_labels):
            if _norm(label) not in known:
                report.add(0, "sources", "sources-missing-record",
                           "the footnotes name %r and %s has no record for it"
                           % (label, Path(args.sources).name),
                           "add the record, or correct the label on the page")
        for rec in sources.unverified_urls(cited):
            report.add(0, "sources", "sources-unverified",
                       "nobody has opened %s (%s)" % (rec.get("key"), rec.get("url")),
                       "ask the consultant to open it and say so, then record their words "
                       "in verified_at and verified_by_words")
        spare = sources.uncited(cited)
        if spare:
            report.note("%d record(s) in %s that no footnote in this deck names, "
                        "so nothing here checks them: %s"
                        % (len(spare), Path(args.sources).name,
                           ", ".join(str(r.get("key")) for r in spare)))

    for line in report.lines():
        print(line)
    for line in report.warning_lines():
        print(line)
    for text in report.notes:
        print("info %s" % text)
    kinds = {}
    for row in report.rows:
        kinds[row["kind"]] = kinds.get(row["kind"], 0) + 1
    summary = ", ".join("%s %d" % (k, v) for k, v in sorted(kinds.items()))
    print("%s  %d page(s), %d problem(s), %d warning(s)%s"
          % ("PASS" if not report.rows else "FAIL", pages, len(report),
             len(report.warnings), (": " + summary) if summary else ""))
    return 0 if not report.rows else 1


if __name__ == "__main__":
    sys.exit(main())
