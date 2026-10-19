#!/usr/bin/env python3
"""Prove skill/dwdg-slides/template.pptx carries nothing from the master's
example pages: no notes, no customXml, neutral file properties, and not one
of the names the master's own pages used.

The name list is READ off the master, never typed here: every capitalised
word and every all-capitals token in the master's slide text and speaker
notes, minus a stop list of ordinary English words and the firm's own name.
Each name is then searched for across every part of the sanitised package,
XML and binary alike.

    python3 scripts/dev/scan_skill_template.py
"""
import re
import sys
import unicodedata
import zipfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
MASTER = REPO / "brand/dwdg/master_all_layouts.pptx"
TEMPLATE = REPO / "skill/dwdg-slides/template.pptx"

# ordinary words that start a sentence or head a line; not names
STOP = set("""
a about above across after against all alone already also always an analyse and announced annual
any approach april are area as assessment at august autonomous available
back balance base based be because been before benefits best between body both build building built
business but by
can capabilities capability capacity car cars case cases cell chain challenges change chart check
checking click clients close co collaborative column columns come commercial company compared
competition competitive completed conducted confidential constraint content context contrast control
cost costs could country create creation critical current customer customers cut
data date days december deep define definition deliverable deployment design detailed detection
development disruptors do document domestic down draft drivers due during
each early economic efficiency eight electric emerging enabling end energy engineer engineering
equipment equity estimated events every example expected experienced experiences expert experts
exposure extended extreme
factors falling feedstock few field figure final financial find first five focus follow footprint for
found founder four free from full
geographic geography global go good graduate green group groups growth
had hard has have head heading health help high higher highest historical history hold home hours how
however human
impact important improved in increase increased independent industrial industries industry
information infrastructure inspection inspections integration internal into introduction investment is
it its
july june just
key kilograms
labour landing large largest launched leap led levels levers limitations line link links list local
locomotion long low lower
main maintenance major management manual manufacturing many march margin market markets material
materials maturity may measurement measurements medium meetings metals mid million mobility model
models modular modest month more most moving much
near need needs network networks never new next no none not notes november now number
objective october of off offer offshore on one only operation operational operations opportunities
opportunity option options order organization other our out output over overview own
page part partner partners parts people per performance physical placeholder plan planning plants
players please point points position positive possible potential power practice preliminary
pressure price prices pricing priorities probability process processes product production products
profile profit programme project projects providers purchasing
quality quarter
rate rates real recovery recycle recycled recycling reduce reduction regulatory relevance
remanufacturing repair replacement report reporting research resource reuse revenue review
risk risks road robot robots roi rough route routes row rows run runs
safety sales scale scenarios scope scrap second section sector sectors see segment segmentation
segments selection september series service services set seven several share shares should side
simulation since site sites six size sizing slide small snapshot software solutions source sources
specifications stage stairs standard start status step steps strategic strategies strategy
structure structures study subhead substitute summary supervised supplier suppliers supply support
supported synthesis synthetic system systems
table target targets task tasks team technical technologies technology ten terrain text that the
their them then there these they third this three through time times title to today top total
trade trends two type
under unit units until up updating use used using
validating value vehicle vehicles version very virtual volume
waste we weekly what when where which who why will with within without work workstream world would
write writing
year years yes zero
""".split())

# the firm's own name and brand words travel with the brand on purpose
ALLOWED = {"DWDG", "DOWELLDOGOOD", "DO", "WELL", "GOOD", "GWH", "MT", "EU", "US", "UK", "USA",
           "KWH", "TWH", "AI", "LLM", "LLMS", "VLM", "VLMS", "VLA", "VLAS", "CEO", "PTZ", "DOF",
           "KPIS", "M&A", "EBITDA", "VDD", "IM", "SERIES", "AGENDA", "PART", "SOURCE", "SOURCES",
           "NOTE", "NOTES", "TITLE", "CHART", "CARD", "COLUMN", "ROW", "LABEL", "HEAD", "HEADER",
           "SIDEBAR", "STATEMENT", "SUBHEAD", "TABLE", "AREA", "BODY", "STUDY", "DOCUMENT",
           "PLACEHOLDER", "MONTH", "YEAR", "UNIT", "CONTENT", "CLICK", "EDIT", "MASTER", "STYLE",
           "STYLES", "LEVEL", "SECOND", "THIRD", "FOURTH", "FIFTH", "OFFICE", "BLANK", "COVER",
           "TWO", "AND", "SUBTITLES", "METHODOLOGY", "PROPOSALS", "AGENDA", "WHITE", "CONTRAST",
           "HIGH", "ONLY", "TYPE", "ROLE", "OR", "CLIENT", "LOGO", "PICTURE", "SLIDE", "NUMBER",
           "DATE", "DISCLAIMER", "ENGLISH", "UNITED", "STATES", "ARIAL", "TREBUCHET", "MS",
           "WINGDINGS", "ROBOTO", "FUTURA", "MEDIUM", "CALIBRI", "THINKCELL", "THINK", "CELL",
           "TEMPLATE", "WIDESCREEN", "MICROSOFT", "MACINTOSH", "POWERPOINT", "APPLICATION"}

CJK = ((0x3400, 0x4DBF), (0x4E00, 0x9FFF), (0xF900, 0xFAFF), (0x3000, 0x303F),
       (0xFF00, 0xFFEF), (0x20000, 0x2A6DF))


def slide_text(path):
    from pptx import Presentation
    out = []

    def walk(shapes):
        for shape in shapes:
            if shape.shape_type is not None and int(shape.shape_type) == 6:
                walk(shape.shapes)
                continue
            try:
                if shape.has_text_frame and shape.text_frame.text.strip():
                    out.append(shape.text_frame.text)
            except Exception:  # noqa: BLE001 - a shape with no text frame
                pass
            try:
                if shape.has_table:
                    for row in shape.table.rows:
                        for cell in row.cells:
                            out.append(cell.text)
            except Exception:  # noqa: BLE001
                pass

    prs = Presentation(str(path))
    for slide in prs.slides:
        walk(slide.shapes)
        if slide.has_notes_slide:
            out.append(slide.notes_slide.notes_text_frame.text)
    return "\n".join(out)


def names_in(text):
    """Capitalised and all-capitals tokens that are not ordinary words."""
    found = set()
    for token in re.findall(r"[A-Za-zÀ-ɏ][A-Za-zÀ-ɏ'&.\-]{2,}", text):
        bare = token.strip(".-'&")
        if len(bare) < 3:
            continue
        if bare.lower() in STOP or bare.upper() in ALLOWED:
            continue
        if bare[0].isupper():
            found.add(bare)
    return found


TEXT_EXT = (".xml", ".rels")
PRINTABLE = re.compile(rb"[\x20-\x7e]{3,}")


def part_text(name, data):
    """What a part can be searched for words in: the XML of a text part, the
    printable ASCII and UTF-16 runs of a binary one (a compressed image gives
    almost none, which is the point: no coincidence hits)."""
    if name.endswith(TEXT_EXT):
        return data.decode("utf-8", "ignore")
    runs = [m.group(0).decode("ascii") for m in PRINTABLE.finditer(data)]
    try:
        wide = data.decode("utf-16-le", "ignore")
        runs += ["".join(ch if ch.isprintable() else " " for ch in wide)]
    except Exception:  # noqa: BLE001
        pass
    return "\n".join(runs)


def main():
    master_names = names_in(slide_text(MASTER))
    print("names read off the master's example pages and notes: %d" % len(master_names))
    print("  " + ", ".join(sorted(master_names)))
    print()

    with zipfile.ZipFile(TEMPLATE) as z:
        parts = {n: z.read(n) for n in z.namelist()}
    searchable = {n: part_text(n, d) for n, d in parts.items()}

    fails = 0

    notes = [n for n in parts if n.startswith("ppt/notesSlides/")]
    print("notes slide parts: %d %s" % (len(notes), "" if not notes else notes))
    fails += bool(notes)

    custom = [n for n in parts if n.startswith("customXml/") or n == "docProps/custom.xml"]
    print("customXml / custom property parts: %d %s" % (len(custom), "" if not custom else custom))
    fails += bool(custom)

    from pptx import Presentation
    prs = Presentation(str(TEMPLATE))
    cp = prs.core_properties
    print("file properties: author=%r title=%r last_modified_by=%r keywords=%r subject=%r category=%r"
          % (cp.author, cp.title, cp.last_modified_by, cp.keywords, cp.subject, cp.category))
    ok_props = (cp.author == "DoWellDoGood" and not cp.title and not cp.last_modified_by
                and not cp.keywords and not cp.subject and not cp.category)
    print("file properties neutral: %s" % ("yes" if ok_props else "NO"))
    fails += (not ok_props)
    company = re.search(r"<Company>(.*?)</Company>", searchable.get("docProps/app.xml", ""))
    print("app.xml Company: %r" % (company.group(1) if company else "(absent)"))
    fails += bool(company and company.group(1))

    cjk_hits = []
    for name, text in searchable.items():
        if not name.endswith(TEXT_EXT):
            continue
        bad = {ch for ch in text if any(lo <= ord(ch) <= hi for lo, hi in CJK)}
        if bad:
            cjk_hits.append((name, "".join(sorted(bad))))
    print("CJK characters in the text parts: %d part(s) %s" % (len(cjk_hits), cjk_hits[:3]))
    fails += bool(cjk_hits)

    hits = []
    for name in sorted(master_names):
        pattern = re.compile(r"(?<![A-Za-z])%s(?![A-Za-z])" % re.escape(name))
        where = [n for n, text in searchable.items() if pattern.search(text)]
        if where:
            hits.append((name, where))
    print("names still present in the sanitised package: %d" % len(hits))
    for name, where in hits:
        print("  %-28s in %s%s" % (name, ", ".join(sorted(where)[:5]),
                                   " ..." if len(where) > 5 else ""))
    fails += bool(hits)

    ext = []
    for name, text in searchable.items():
        if name.endswith(".rels"):
            ext += re.findall(r'Target="(https?://[^"]+)"', text)
    print("external hyperlinks in the package: %d %s" % (len(ext), ext[:5]))
    fails += bool(ext)

    slides = len([n for n in parts if re.match(r"ppt/slides/slide\d+\.xml$", n)])
    layouts = len([n for n in parts if re.match(r"ppt/slideLayouts/slideLayout\d+\.xml$", n)])
    masters = len([n for n in parts if re.match(r"ppt/slideMasters/slideMaster\d+\.xml$", n)])
    themes = len([n for n in parts if re.match(r"ppt/theme/theme\d+\.xml$", n)])
    print("package: %d slide(s), %d slide layout(s), %d slide master(s), %d theme(s), %d part(s) total"
          % (slides, layouts, masters, themes, len(parts)))

    print()
    print("PASS" if not fails else "FAIL (%d check(s))" % fails)
    return 0 if not fails else 1


if __name__ == "__main__":
    sys.exit(main())
