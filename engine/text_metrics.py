"""The measured text-capacity constants, defined ONCE (H3, owner order
2026-09-04). Before this module they were hardcoded independently in
engine/resolve.py, three places in engine/build_table.py, and duplicated
as mapping cpl_per_inch - so whether a capacity gate fired depended on
which copy a code path happened to read.

Every constant is a MEASUREMENT with provenance; changing one is a
recalibration act and needs its own evidence (revision_01 method rule:
single-parameter control, never two in one move).
"""
import math
import os

# chars per inch at 11pt, measured 2026-09-02: 352 chars rendered as
# 2 lines across the full slide region. Scales inversely with size.
# Recalibrated 2026-09-15 (owner order: the whitespace numerator must be what
# the text occupies). PowerPoint's own line count on a 220-character Arial
# paragraph in a 3.10 in box: 6 lines at 11 pt and at 12 pt, 7 at 13 pt -
# 11.8 to 12.9 chars per inch EFFECTIVE (word-wrap waste included). The
# planner now wraps by words itself, so it needs the line CAPACITY: on the
# Morocco table page 31- and 32-character fragments sat on one line in a
# 2.46 in cell at 12 pt (13.0 chars per inch at 12 pt = 14.2 at 11 pt). The
# old 10.32 (2026-09-14 survey, then noted as 22 percent pessimistic and
# left) predicted 21 lines for a table PowerPoint set in 16.
CPL_PER_INCH_AT_11PT = 14.2

# line pitch as a multiple of font size. Recalibrated 2026-09-14 (owner
# order): rendered pitch read from PowerPoint's own slide exports as the
# distance between ink-row centres of consecutive lines, 53 samples over
# 4 native tables (11/12/14 pt, incl. the owner's reference page
# build/reference/robotics_test_edited.pptx) and 9 three-column bodies
# (12/14 pt): median 1.200, range 1.05-1.25. The 2026-09-03 value 1.5 was
# fitted to whole-row heights and so absorbed the char-per-line model's
# over-count of wrapped lines; per line it was ~25 percent high, which
# pushed 12 pt tables to 11 pt. Chart rails (gap paragraphs inside),
# titles (1.02) and footnotes (1.03-1.13, FOOTNOTE_LINE_EMU below) are
# not governed by this factor and were measured but not fitted.
LINE_PITCH_FACTOR = 1.2

# EMPIRICAL footnote-box per-line footprint: the p16-family box ships
# TWO lines in 295,938 EMU. Deliberately NOT LINE_PITCH_FACTOR*8pt*12700
# (= 152,400): the footnote placeholder's internal leading differs from
# table rows. Two measured pitches for two containers - both kept, both
# HERE, so the divergence is a documented fact instead of a surprise.
FOOTNOTE_LINE_EMU = 147969

EMU_PER_PT = 12700
EMU_PER_IN = 914400


def cpl_inch(size_pt):
    """Chars per inch at size_pt (inverse scaling from the 11pt survey)."""
    return CPL_PER_INCH_AT_11PT * 11.0 / size_pt


def line_emu(size_pt):
    """Estimated line pitch in EMU for text at size_pt (table rows and
    body boxes; the footnote box uses FOOTNOTE_LINE_EMU instead)."""
    return int(LINE_PITCH_FACTOR * size_pt * EMU_PER_PT)


# Title line model (owner ruling 2026-09-15): the title is 22 pt bold in the
# theme's title face across the 11125200 EMU title box. Measured 2026-09-15
# on 28 titles of the Robotisation exec sum through PowerPoint's own line
# count (the one title with manual line breaks excluded): 81 and 82
# characters fit on one line, 91 needed two, 165 still fit on two. A greedy
# word wrap at 82 characters per line reproduces every measured count.
TITLE_PT = 22.0
TITLE_BOX_EMU = 11125200
TITLE_CPL_AT_22PT = 82
TITLE_MAX_LINES = 2


def title_cpl(width_emu=TITLE_BOX_EMU, pt=TITLE_PT):
    return max(10, int(TITLE_CPL_AT_22PT * (width_emu / float(TITLE_BOX_EMU)) * (TITLE_PT / float(pt))))


def wrap_lines(text, cpl):
    """Greedy word wrap: the line count of `text` at a capacity of `cpl`
    characters per line (a float is fine; a word longer than a line breaks
    inside the word, as PowerPoint does)."""
    lines, cur = 0, 0
    for word in str(text).split():
        n = len(word)
        if n > cpl:
            if cur:
                lines += 1
            lines += int(n // cpl)
            cur = n % cpl
            continue
        if cur and cur + 1 + n > cpl:
            lines += 1; cur = n
        else:
            cur = cur + 1 + n if cur else n
    return max(1, lines + (1 if cur else 0))


def title_lines(text, width_emu=TITLE_BOX_EMU, pt=TITLE_PT):
    """Greedy word wrap of the printed title text, on the character model."""
    return wrap_lines(text, title_cpl(width_emu, pt))


def measured_lines(text, width_emu, size_pt, typeface=None, bold=False):
    """Greedy word wrap counted on the font itself: the number of lines
    `text` takes across `width_emu`, or None when the face cannot be read.

    A word wider than the line takes a line of its own (PowerPoint breaks
    inside it; the count is the same to within that one line).
    """
    space = text_width_emu(" ", size_pt, bold, typeface)
    if space is None or width_emu <= 0:
        return None
    lines, cur = 0, 0
    for word in str(text).split():
        w = text_width_emu(word, size_pt, bold, typeface)
        if w is None:
            return None
        if cur and cur + space + w > width_emu:
            lines += 1
            cur = w
        else:
            cur = cur + space + w if cur else w
    return max(1, lines + (1 if cur else 0))


def title_lines_measured(text, width_emu=TITLE_BOX_EMU, pt=TITLE_PT, typeface=None, bold=False):
    """(lines, measured) for the title: the font's own count when the theme's
    title face can be read, the character model otherwise (owner order
    2026-10-06 - the fallback is never silent, the caller reports it)."""
    n = measured_lines(text, width_emu, pt, typeface, bold) if typeface else None
    if n is None:
        return title_lines(text, width_emu, pt), False
    return n, True


def chars_that_fit(text, width_emu, size_pt, lines, typeface=None, bold=False):
    """About how many characters of `text` fit in `lines` lines, measured;
    None when the face cannot be read. Used to say how much to cut."""
    w = text_width_emu(text, size_pt, bold, typeface)
    if not w or not text:
        return None
    return max(1, int(len(str(text)) * (width_emu * lines) / float(w)))


# Body text wrap model (owner order 2026-09-16): chars per line come from the
# slot's own text width (shape width minus the text frame's left and right
# insets), never from a per-slot declaration, so a widened slot holds more.
# Capacity = CPL_PER_INCH_AT_11PT scaled to the size, times WRAP_FACTOR, and
# the lines are counted by a greedy word wrap (wrap_lines), paragraph by
# paragraph. Measured 2026-09-16 on the four battery_wp chart rails (12 body
# paragraphs, 4.997 in text width, 11 and 12 pt, PowerPoint's own export read
# as ink rows): rendered lines held 48 to 70 characters, 0.74 to 0.99 of the
# capacity (65.0 at 12 pt, 71.0 at 11 pt). A ceil(chars / cpl) model needs a
# factor of 0.92 to 0.95 to never under-count and still over-counts 3 of the
# 12 paragraphs by one line each; the greedy word wrap AT the capacity
# (factor 1.0) reproduces 11 of 12 exactly and over-counts one by one line,
# never under - the residual is word-boundary waste, which the word wrap
# models directly instead of averaging. So WRAP_FACTOR is 1.0 by measurement;
# it stays a named constant so a later survey can move it with evidence.
WRAP_FACTOR = 1.0

# Narrow slots (owner order 2026-09-16, chart_over_cards preview r51): in a
# 1968719 EMU (2.15 in) card body at 12 pt, capacity 28.0, the 25-character
# line "Two segments, 10 GWh each" wrapped while the equally long "Both
# reach 63 GWh in 2030" did not; a character count cannot separate the two,
# so a slot whose text width is under 2.5 in takes a safety factor strictly
# below 25 / 28.0 = 0.8929: 0.88 gives 24.6 and counts that line as two.
# 14 of the 15 measured card bodies were exact at 1.0; the cost of 0.88 is an
# occasional over-count of one line on 25 to 28 character lines, never an
# under-count. Slots 2.5 in and wider are unchanged.
NARROW_WIDTH_EMU = 2286000
NARROW_FACTOR = 0.88


def cpl_for_width(width_emu, size_pt, factor=WRAP_FACTOR):
    """Characters per line for body text of size_pt across a text width
    (EMU, insets already removed). Never below 8. A text width under
    NARROW_WIDTH_EMU takes NARROW_FACTOR on top."""
    f = factor * (NARROW_FACTOR if float(width_emu) < NARROW_WIDTH_EMU else 1.0)
    return max(8.0, cpl_inch(size_pt) * (float(width_emu) / EMU_PER_IN) * f)


def block_lines(blocks, cpl):
    """Rendered line count of a block sequence at a capacity: a gap block is
    one line, every other block wraps by words (superscript runs carry no
    width worth counting)."""
    lines = 0
    for block in blocks:
        if block.get("style") == "gap":
            lines += 1
            continue
        if block.get("runs"):
            text = "".join(r.get("text", "") for r in block["runs"] if not r.get("superscript"))
        else:
            text = block.get("text") or ""
        lines += wrap_lines(text, cpl)
    return lines

# ---------------------------------------------------------------------------
# measured word width (owner order 2026-09-17)
# ---------------------------------------------------------------------------
# The characters-per-inch model is a MEAN over body text. It decides line
# counts well enough, and it cannot decide whether ONE word fits a column:
# bold "Hungary" at 14pt is 0.789 in, the 900000 EMU label column of a
# chart_with_table holds 0.784 in, and the mean model (8 characters) said
# yes while PowerPoint broke the word. The no-split rule therefore asks the
# font itself, and only for that question.
BRAND_FONT_FILES = {False: "/System/Library/Fonts/Supplemental/Arial.ttf",
                    True: "/System/Library/Fonts/Supplemental/Arial Bold.ttf"}
_FONT_CACHE = {}

# Which typeface a slot is measured on comes from the THEME, never from a
# constant here (owner order 2026-10-06): the deck's majorFont is Futura
# Medium and its minorFont Arial, so a title measured on Arial reads about
# six percent narrow. theme_typefaces reads the names out of the package and
# _font_file finds the file that carries that face on this machine; a name
# with no file on disk measures nothing and the caller says so out loud.
FONT_DIRS = ("/System/Library/Fonts/Supplemental", "/System/Library/Fonts",
             "/Library/Fonts", os.path.expanduser("~/Library/Fonts"))
_FILE_CACHE = {}
_THEME_CACHE = {}


def _face_matches(name, family, style, want_bold):
    """Does a font file's own (family, style) answer to `name`?"""
    want = " ".join(str(name).split()).lower()
    fam = " ".join(str(family or "").split()).lower()
    sty = " ".join(str(style or "").split()).lower()
    full = (fam + " " + sty).strip()
    if want_bold:
        # the bold of "Futura Medium" is the family's Bold face, not Medium
        base = want[:-len(sty)].strip() if sty and want.endswith(sty) else want
        return fam == (base.split()[0] if base else fam) and sty == "bold" or full == want + " bold"
    return full == want or (fam == want and sty in ("regular", "medium", "book"))


def _font_file(typeface, bold=False):
    """(path, face index) of the installed file carrying `typeface`, or None.

    The file is found by asking the files themselves for their family and
    style, so nothing here hard-codes where a face lives; only the
    directories macOS keeps fonts in are named.
    """
    key = (str(typeface), bool(bold))
    if key in _FILE_CACHE:
        return _FILE_CACHE[key]
    try:
        from PIL import ImageFont
    except Exception:  # noqa: BLE001 - no PIL, no measurement
        _FILE_CACHE[key] = None
        return None
    head = str(typeface).split()[0].lower() if str(typeface).split() else ""
    found = None
    for d in FONT_DIRS:
        if found or not os.path.isdir(d):
            continue
        for fn in sorted(os.listdir(d)):
            if not fn.lower().endswith((".ttf", ".ttc", ".otf")) or not fn.lower().startswith(head):
                continue
            path = os.path.join(d, fn)
            for idx in range(10):
                try:
                    probe = ImageFont.truetype(path, 12, index=idx)
                    fam, sty = probe.getname()
                except Exception:  # noqa: BLE001 - past the last face in the file
                    break
                if _face_matches(typeface, fam, sty, bold):
                    found = (path, idx)
                    break
            if found:
                break
    _FILE_CACHE[key] = found
    return found


def theme_typefaces(pptx_path):
    """{'major': ..., 'minor': ...} latin typefaces of a package's theme1.xml,
    or {} when the file cannot be read. The package is only READ."""
    key = str(pptx_path)
    if key in _THEME_CACHE:
        return _THEME_CACHE[key]
    out = {}
    try:
        import posixpath
        import re
        import zipfile
        with zipfile.ZipFile(key) as z:
            # the theme the FIRST slide master points at, never the first
            # theme part in the package: this deck ships three themes and
            # theme3 answered first, which reads as Calibri (2026-10-06)
            rels = z.read("ppt/slideMasters/_rels/slideMaster1.xml.rels").decode("utf-8")
            m = re.search(r'Type="[^"]*/theme"[^>]*Target="([^"]+)"', rels)
            name = posixpath.normpath(posixpath.join("ppt/slideMasters", m.group(1))) if m else None
            if name not in z.namelist():
                name = next((n for n in z.namelist() if re.match(r"ppt/theme/theme\d+\.xml$", n)), None)
            xml = z.read(name).decode("utf-8") if name else ""
        for tag, short in (("majorFont", "major"), ("minorFont", "minor")):
            m = re.search(r"<a:%s>.*?<a:latin typeface=\"([^\"]*)\"" % tag, xml, re.S)
            if m and m.group(1):
                out[short] = m.group(1)
    except Exception:  # noqa: BLE001 - an unreadable package names no font
        out = {}
    _THEME_CACHE[key] = out
    return out


# Measured once at 100 pt and scaled: per-size hinting moves the advance
# widths by a few hundred EMU either way, and the layout PowerPoint does is
# scalable, so the reference measurement is the honest one.
FONT_REF_PT = 100.0


def text_width_emu(text, size_pt, bold=False, typeface=None):
    """Printed width of `text` in EMU at `size_pt`, or None when the font
    cannot be read (then the caller keeps the character model).

    `typeface` names the face to measure on (a theme's majorFont for a
    title, its minorFont for body copy). Without it the brand body font
    stands, which is what every caller before 2026-10-06 asked for.
    """
    key = (typeface or "", bool(bold))
    font = _FONT_CACHE.get(key)
    if font is None:
        try:
            from PIL import ImageFont
            if typeface:
                found = _font_file(typeface, bold)
                font = ImageFont.truetype(found[0], int(FONT_REF_PT * 100), index=found[1]) if found else False
            else:
                font = ImageFont.truetype(BRAND_FONT_FILES[bool(bold)], int(FONT_REF_PT * 100))
        except Exception:  # noqa: BLE001 - no font, no measurement
            font = False
        _FONT_CACHE[key] = font
    if font is False:
        return None
    try:
        pt_at_ref = font.getlength(str(text)) / 100.0
    except Exception:  # noqa: BLE001
        return None
    return int(math.ceil(pt_at_ref * float(size_pt) / FONT_REF_PT * EMU_PER_PT))
