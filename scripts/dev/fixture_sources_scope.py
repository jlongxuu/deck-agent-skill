#!/usr/bin/env python3
"""Fixture: check_deck only asks about the sources a deck actually cites.

One sources.yaml serves a whole study, and a short deck cut out of that
study cites a handful of its records. Before 2026-10-22 the check reported
every unverified url in the file, so a clean three page deck came back as
fifteen failures and a FAIL line.

This builds a two page deck whose footnotes name two of five records, runs
skill/dwdg-slides/scripts/check_deck.py against it, and asserts:

  * exactly 2 sources-unverified lines, for the two records the deck cites
  * one info line naming the 3 records nothing on the pages cites
  * the info line is outside the problem count

    python3 scripts/dev/fixture_sources_scope.py
"""
import re
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
SKILL = REPO / "skill/dwdg-slides"
CHECK = SKILL / "scripts/check_deck.py"

RECORDS = """\
- key: alpha_report_2026
  label: Alpha 2026
  kind: url
  url: https://example.org/alpha
  tier: T1
  what: Alpha statistical yearbook, production chapter
  as_of: 2026-02
  evidence: production by country for the years in scope
- key: bravo_news_2025
  label: Bravo 2025
  kind: url
  url: https://example.org/bravo
  tier: T2
  what: Bravo trade news on the plant agreement
  as_of: 2025-09
  evidence: the agreement and the stated capacity
- key: charlie_filing_2024
  label: Charlie 2024
  kind: url
  url: https://example.org/charlie
  tier: T1
  what: Charlie annual report, segment tables
  as_of: 2024-12
  evidence: revenue and tonnes sold by segment
- key: delta_guide_2026
  label: Delta 2026
  kind: url
  url: https://example.org/delta
  tier: T2
  what: Delta published transit time guide
  as_of: '2026'
  evidence: the quoted range for the sea leg
- key: echo_model
  label: Echo model
  kind: model
  tier: T3
  what: in house model of the landed cost
  as_of: 2026-09
  evidence: the landed cost per tonne for the four origins
"""


def build_deck(path):
    """Two pages. Page 1 cites Alpha 2026, page 2 cites Bravo 2025."""
    import copy
    import shutil

    from lxml import etree
    from pptx import Presentation
    from pptx.dml.color import MSO_THEME_COLOR
    from pptx.enum.text import PP_ALIGN
    from pptx.util import Pt

    A = "{http://schemas.openxmlformats.org/drawingml/2006/main}"
    P = "{http://schemas.openxmlformats.org/presentationml/2006/main}"
    RID = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"

    shutil.copyfile(SKILL / "template.pptx", path)
    prs = Presentation(str(path))
    lst = prs.slides._sldIdLst
    for el in list(lst):
        prs.part.drop_rel(el.get(RID))
        lst.remove(el)
    for layout in prs.slide_layouts:
        for shape in list(layout.shapes):
            if shape.has_text_frame and shape.text_frame.text.strip().lower() \
                    in ("preliminary", "draft", "final"):
                shape._element.getparent().remove(shape._element)

    pages = [("Alpha carries the production figure this page rests on",
              "Alpha 2026", "https://example.org/alpha"),
             ("Bravo carries the plant agreement this page rests on",
              "Bravo 2025", "https://example.org/bravo")]

    layout = next(l for l in prs.slide_layouts if l.name == "Title and subtitle")
    for title_text, label, url in pages:
        slide = prs.slides.add_slide(layout)
        src = next((p for p in layout.placeholders
                    if "SLIDE_NUMBER" in str(p.placeholder_format.type)), None)
        if src is not None:
            el = copy.deepcopy(src._element)
            used = [int(s._element.find(".//" + P + "cNvPr").get("id")) for s in slide.shapes]
            el.find(".//" + P + "cNvPr").set("id", str(max(used + [1]) + 1))
            slide.shapes._spTree.append(el)
        for idx in (1, 19):
            for ph in list(slide.placeholders):
                if ph.placeholder_format.idx == idx:
                    ph._element.getparent().remove(ph._element)

        title = slide.shapes.title
        title.name = "slot_title"
        tf = title.text_frame
        tf.clear()
        para = tf.paragraphs[0]
        para.alignment = PP_ALIGN.LEFT
        run = para.add_run()
        run.text = title_text
        run.font.size, run.font.bold, run.font.name = Pt(22), True, "Trebuchet MS"
        run.font.color.theme_color = MSO_THEME_COLOR.TEXT_2

        fn = next(p for p in slide.placeholders if p.placeholder_format.idx == 18)
        fn.name = "slot_footnote"
        tf = fn.text_frame
        tf.clear()
        tf.word_wrap = True
        tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
        para = tf.paragraphs[0]
        lead = para.add_run()
        lead.text = "Sources: "
        lead.font.size, lead.font.name = Pt(8), "Arial"
        lead.font.color.theme_color = MSO_THEME_COLOR.TEXT_1
        link = para.add_run()
        link.text = label
        link.font.size, link.font.name = Pt(8), "Arial"
        link.hyperlink.address = url
        link.font.underline = True
        rPr = link._r.get_or_add_rPr()
        for old in rPr.findall(A + "solidFill"):
            rPr.remove(old)
        fill = etree.Element(A + "solidFill")
        etree.SubElement(fill, A + "schemeClr").set("val", "hlink")
        rPr.insert(0, fill)

    cp = prs.core_properties
    cp.title = "Sources scope fixture"
    cp.author = "DoWellDoGood"
    cp.last_modified_by = ""
    prs.save(str(path))


def main():
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        deck, yaml_path = tmp / "fixture.pptx", tmp / "sources.yaml"
        yaml_path.write_text(RECORDS, encoding="utf-8")
        build_deck(deck)

        out = subprocess.run([sys.executable, str(CHECK), str(deck),
                              "--sources", str(yaml_path)],
                             capture_output=True, text=True)
        print(out.stdout.rstrip())
        if out.stderr.strip():
            print(out.stderr.rstrip(), file=sys.stderr)

        lines = out.stdout.splitlines()
        unverified = [l for l in lines
                      if l.startswith("p") and "sources-unverified" in l]
        info = [l for l in lines if l.startswith("info ")]
        last = lines[-1] if lines else ""

        fails = []
        if len(unverified) != 2:
            fails.append("expected 2 sources-unverified line(s), got %d" % len(unverified))
        for key in ("alpha_report_2026", "bravo_news_2025"):
            if not any(key in l for l in unverified):
                fails.append("the deck cites %s and it was not reported" % key)
        for key in ("charlie_filing_2024", "delta_guide_2026", "echo_model"):
            if any(key in l for l in unverified):
                fails.append("%s is not cited by this deck and was reported" % key)
        if len(info) != 1:
            fails.append("expected 1 info line, got %d" % len(info))
        elif not all(k in info[0] for k in ("charlie_filing_2024", "delta_guide_2026",
                                            "echo_model")):
            fails.append("the info line does not name all three uncited records")
        count = re.search(r"(\d+) problem\(s\)", last)
        if count and int(count.group(1)) != len(unverified):
            fails.append("the count says %s problem(s) and %d line(s) were reported"
                         % (count.group(1), len(unverified)))

        print()
        for line in fails:
            print("FIXTURE FAILED: %s" % line)
        print("fixture PASS" if not fails else "fixture FAIL (%d)" % len(fails))
        return 0 if not fails else 1


if __name__ == "__main__":
    sys.exit(main())
