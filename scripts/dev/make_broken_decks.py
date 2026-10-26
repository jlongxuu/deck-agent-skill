#!/usr/bin/env python3
"""Deliberately broken copies of a deck, one fault each, to prove
skill/dwdg-slides/scripts/check_deck.py catches what it claims to.

    python3 scripts/dev/make_broken_decks.py <good.pptx> <out dir>

The source file is only read. Each copy carries exactly one fault:

    overflow      a body row gets far more text than its box holds
    cjk           one line in Chinese
    emdash        an em dash in a body line
    numbered      the footnote numbers its sources
    notes         a speaker notes slide carrying an inherited template note
    properties    the file properties put back to the template's defaults
"""
import shutil
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
MASTER = REPO / "brand/dwdg/master_all_layouts.pptx"


def shape_named(slide, name):
    for shape in slide.shapes:
        if shape.name == name:
            return shape
    return None


def set_first_run(shape, text):
    para = shape.text_frame.paragraphs[0]
    runs = list(para.runs)
    runs[0].text = text
    for extra in runs[1:]:
        extra._r.getparent().remove(extra._r)


def main():
    from pptx import Presentation

    src = Path(sys.argv[1]).resolve()
    out = Path(sys.argv[2]).resolve()
    out.mkdir(parents=True, exist_ok=True)
    made = []

    def copy(tag):
        path = out / ("%s_%s.pptx" % (src.stem.replace("_good", ""), tag))
        shutil.copyfile(src, path)
        made.append(path)
        return path

    # 1 overflow
    path = copy("overflow")
    prs = Presentation(str(path))
    body = shape_named(prs.slides[0], "slot_body_1")
    set_first_run(body, ("The phosphate link carries the resource base, the players, the "
                         "target market and the binding constraint, and each of those is "
                         "written out at length here so the box can no longer hold the "
                         "paragraph it is given, which is the whole point of this copy, and "
                         "the line keeps running past the point where the box ends."))
    prs.save(str(path))

    # 2 CJK
    path = copy("cjk")
    prs = Presentation(str(path))
    # The faults are written as escapes so this source file stays pure
    # ASCII: the repository is English only, and the thing being planted
    # here is a line of CJK on a page.
    set_first_run(shape_named(prs.slides[0], "slot_body_2"),
                  "\u78f7\u9178\u76d0\u548c\u78f7\u9178\u94c1\u9502"
                  "\u4ea7\u7ebf\u5728\u540c\u4e00\u4e2a\u5382\u533a")
    prs.save(str(path))

    # 3 em dash
    path = copy("emdash")
    prs = Presentation(str(path))
    set_first_run(shape_named(prs.slides[0], "slot_body_3"),
                  "Output aimed at US and European demand \u2014 the plants "
                  "are built for export")
    prs.save(str(path))

    # 4 numbered sources
    path = copy("numbered")
    prs = Presentation(str(path))
    footnote = shape_named(prs.slides[0], "slot_footnote")
    para = footnote.text_frame.paragraphs[0]
    runs = list(para.runs)
    runs[0].text = "Sources: 1. USGS 2026; 2. CRU Sulphur; 3. Argus 2023"
    for extra in runs[1:]:
        extra._r.getparent().remove(extra._r)
    prs.save(str(path))

    # 5 inherited speaker notes, copied off the layout template that ships them
    path = copy("notes")
    prs = Presentation(str(path))
    note_text = ""
    for slide in Presentation(str(MASTER)).slides:
        if slide.has_notes_slide and len(slide.notes_slide.notes_text_frame.text) > 400:
            note_text = slide.notes_slide.notes_text_frame.text
            break
    prs.slides[1].notes_slide.notes_text_frame.text = note_text
    prs.save(str(path))

    # 6 template default properties
    path = copy("properties")
    prs = Presentation(str(path))
    cp = prs.core_properties
    cp.author = "DoWellDoGood"
    cp.title = ""
    cp.last_modified_by = ""
    prs.save(str(path))

    for path in made:
        print("%s (%d bytes)" % (path, path.stat().st_size))
    return 0


if __name__ == "__main__":
    sys.exit(main())
