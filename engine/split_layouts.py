#!/usr/bin/env python3
"""Generate one single-slide layout file per page of the multi-page master.

    python3 engine/split_layouts.py
    python3 engine/split_layouts.py --manifest brand/dwdg/layouts.yaml --check

Decision D3. The .ppttc `template` field names a file, and the schema offers no
way to select a slide inside that file, so every layout needs its own .pptx.
Keeping those as hand-maintained files would mean editing N of them for every
brand change and letting them drift apart. So one master is maintained by hand
and the per-layout files are generated from it.

Subtractive, because python-pptx cannot copy a slide between files. Each output
is the whole master with every slide but one deleted. Layouts, master, theme
and fonts survive untouched and no cross-file reference needs rewriting.

What deleting a slide actually does
-----------------------------------
Measured before this script was written, because F13 established that deletion
in this format removes different things depending on how it is done, and that
the difference is not visible without counting parts.

A two-slide deck was built from the think-cell page plus one ordinary blank
slide, and split both ways:

    deck                                parts  tags  tc_tagged  ole  embeds
    two slides                            180    72         44    1       8
    kept think-cell, dropped blank        178    72         44    1       8
    kept blank, dropped think-cell        129    28          0    0       6

The first row of results is the case this script performs, and it is clean: the
kept page's fingerprint is identical to the same page standing alone, so an
unrelated deletion disturbs nothing.

The second row answers the question that decides whether D3 scales. Deleting a
think-cell page removed 51 parts: its chart, its OLE object, its media and its
44 tag parts. What stayed behind was traced to its owners, and every one of the
28 surviving tag parts and 6 surviving embeddings belongs to a slide layout,
the slide master, or presentation.xml. That is think-cell's document-level
state, which every layout file has to carry anyway because it is the brand
pack. **None of it is residue from the deleted page.**

So a split file costs the document-level baggage once, not once per layout, and
adding layouts to the master does not inflate the files split out of it.

Verification
------------
Every output is checked against the page it came from, and the script fails
rather than warning, because a layout file that has quietly lost a think-cell
element produces a page that looks right until somebody edits the chart:

    slot_ shapes        the same set of manually assigned names
    tc_tagged           the same count of think-cell tagged shapes
    ole_objects         the same count
    chart_series        the same series values
    slide count         exactly one
"""

import argparse
import shutil
import sys
import zipfile
from pathlib import Path

import yaml
from lxml import etree
from pptx import Presentation

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

P = "{http://schemas.openxmlformats.org/presentationml/2006/main}"
C = "{http://schemas.openxmlformats.org/drawingml/2006/chart}"
R_ID = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"


class SplitError(Exception):
    pass


def slide_facts(path, index=0):
    """Structural facts about one slide, in the same terms qa_pptx uses.

    Read from the package rather than through python-pptx, because tag parts
    and OLE objects are what matter here and both live below the object model.
    """
    zf = zipfile.ZipFile(path)
    names = zf.namelist()
    slides = sorted(
        (n for n in names
         if n.startswith("ppt/slides/slide") and n.endswith(".xml")),
        key=lambda n: int(n[len("ppt/slides/slide"):-len(".xml")])
    )
    if index >= len(slides):
        raise SplitError("%s has no slide at index %d" % (path, index))

    facts = {"slot_shapes": [], "tc_tagged": 0, "ole_objects": 0, "chart_series": []}
    root = etree.fromstring(zf.read(slides[index]))
    tree = root.find(".//" + P + "cSld/" + P + "spTree")
    if tree is not None:
        for child in tree:
            if child.tag in (P + "nvGrpSpPr", P + "grpSpPr"):
                continue
            nv = child.find(".//" + P + "cNvPr")
            name = nv.get("name") if nv is not None else None
            if name and name.startswith("slot_"):
                facts["slot_shapes"].append(name)
            if child.find(".//" + P + "tags") is not None:
                facts["tc_tagged"] += 1
            if child.find(".//" + P + "oleObj") is not None:
                facts["ole_objects"] += 1

    # Only the chart parts this slide references. Counting every chart part
    # in the package was correct while the master had one page; with six, a
    # split that keeps page 2 correctly drops page 1's chart, and a
    # package-wide count reports that as loss.
    rels_name = slides[index].replace("ppt/slides/", "ppt/slides/_rels/") + ".rels"
    slide_charts = set()
    if rels_name in names:
        rels_root = etree.fromstring(zf.read(rels_name))
        for rel in rels_root:
            target = rel.get("Target") or ""
            if "charts/chart" in target:
                slide_charts.add("ppt/" + target.replace("../", ""))
    for part in sorted(slide_charts):
        if part.endswith(".rels") or part not in names:
            continue
        chart = etree.fromstring(zf.read(part))
        for ser in chart.iter(C + "ser"):
            facts["chart_series"].append(
                [v.text for val in ser.findall(C + "val") for v in val.iter(C + "v")]
            )

    facts["slot_shapes"] = sorted(facts["slot_shapes"])
    return facts


def slide_count(path):
    return len(Presentation(str(path)).slides._sldIdLst)


def split_one(source, keep_page, target):
    """Copy the master and delete every slide except `keep_page` (1-based)."""
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(source, target)

    prs = Presentation(str(target))
    id_list = prs.slides._sldIdLst
    entries = list(id_list)
    if not 1 <= keep_page <= len(entries):
        raise SplitError(
            "%s names page %d, but %s has %d page(s)"
            % (target.name, keep_page, Path(source).name, len(entries))
        )

    for i, sldId in enumerate(entries):
        if i == keep_page - 1:
            continue
        # Drop the relationship first. Removing only the sldId leaves the part
        # in the package, related to nothing, which is the orphaning F13 warns
        # about in the shape case.
        prs.part.drop_rel(sldId.get(R_ID))
        id_list.remove(sldId)

    prs.save(str(target))
    return target


def dangling_rids(path):
    """[(part, [rIds])] used in a slide but not defined in its rels.

    Added 2026-09-02 after the master-corruption incident: a deep-copied
    shape carried three footnote-hyperlink r:ids into a slide whose rels
    did not define them. python-pptx reads such a file fine; PowerPoint
    raises the repair prompt. This scan catches the whole class
    machine-side - it is DEFENSE IN DEPTH, not the acceptance test: a
    programmatic master change is only DONE after PowerPoint itself has
    opened the file with no dialog (s22 discipline, owner 2026-09-02).
    """
    import re
    # scope extended 2026-09-02 ahead of the footer-backfill hand session
    # (owner order): LAYOUT and MASTER parts scan too - the backfill
    # pastes a PICTURE into a layout, exactly where a dangling image rel
    # would land, and the slide-only scan would never see it.
    PART = re.compile(r"ppt/(?:slides/slide|slideLayouts/slideLayout|"
                      r"slideMasters/slideMaster)\d+\.xml$")
    bad = []
    with zipfile.ZipFile(path) as z:
        names = set(z.namelist())
        for n in sorted(names):
            if not PART.match(n):
                continue
            x = z.read(n).decode("utf-8", "replace")
            head, _, base = n.rpartition("/")
            rels_name = "%s/_rels/%s.rels" % (head, base)
            rels = z.read(rels_name).decode() if rels_name in names else ""
            defined = set(re.findall(r'Id="([^"]+)"', rels))
            used = set(re.findall(
                r'r:(?:id|embed|link|pict|dm|lo|qs|cs)="([^"]+)"', x))
            missing = sorted(used - defined)
            if missing:
                bad.append((n, missing))
    return bad


def verify(source, keep_page, target):
    """Compare the split output against the page it came from."""
    problems = []
    for part, rids in dangling_rids(target):
        problems.append("dangling relationship id(s) %s in %s - "
                        "PowerPoint will demand repair" % (rids, part))
    before = slide_facts(source, index=keep_page - 1)
    after = slide_facts(target, index=0)

    count = slide_count(target)
    if count != 1:
        problems.append("has %d slides, expected exactly 1" % count)

    if before["slot_shapes"] != after["slot_shapes"]:
        lost = sorted(set(before["slot_shapes"]) - set(after["slot_shapes"]))
        gained = sorted(set(after["slot_shapes"]) - set(before["slot_shapes"]))
        detail = []
        if lost:
            detail.append("lost %s" % ", ".join(lost))
        if gained:
            detail.append("gained %s" % ", ".join(gained))
        problems.append("slot_ shapes changed: %s" % "; ".join(detail))

    for key, label in (("tc_tagged", "think-cell tagged shapes"),
                       ("ole_objects", "OLE objects")):
        if before[key] != after[key]:
            problems.append("%s went %d -> %d" % (label, before[key], after[key]))

    if before["chart_series"] != after["chart_series"]:
        problems.append(
            "chart series changed: %d -> %d"
            % (len(before["chart_series"]), len(after["chart_series"]))
        )

    return problems, before, after


def load_manifest(path):
    doc = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    base = Path(path).resolve().parent
    source = base / doc.get("source", "master_all_layouts.pptx")
    out_dir = base / doc.get("output_dir", "layouts")
    pages = doc.get("pages") or []
    if not pages:
        raise SplitError("%s lists no pages" % path)

    seen_pages, seen_names = {}, {}
    for entry in pages:
        page, name = entry.get("page"), entry.get("name")
        if not isinstance(page, int) or page < 1:
            raise SplitError("every entry needs a 1-based integer page: %r" % entry)
        if not name:
            raise SplitError("every entry needs a name: %r" % entry)
        if page in seen_pages:
            raise SplitError("page %d is claimed by %r and %r" % (page, seen_pages[page], name))
        if name in seen_names:
            raise SplitError("name %r is used for pages %d and %d" % (name, seen_names[name], page))
        seen_pages[page], seen_names[name] = name, page

    if not source.exists():
        raise SplitError("master not found: %s" % source)
    return source, out_dir, pages


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--manifest", default="brand/dwdg/layouts.yaml")
    parser.add_argument(
        "--check",
        action="store_true",
        help="verify existing outputs without regenerating them",
    )
    args = parser.parse_args()

    try:
        source, out_dir, pages = load_manifest(args.manifest)
    except SplitError as exc:
        print("manifest error: %s" % exc, file=sys.stderr)
        return 1

    print("master   %s (%d page(s))" % (source, slide_count(source)))
    print("output   %s" % out_dir)

    # Gate order (owner ruling 2026-09-07, post-corruption): the master is
    # consumed ONLY under a valid human-verification stamp bound to its
    # current sha256, and only if gate 0 (part-ownership cardinality) is
    # clean. Both structural: a script cannot stamp, an edit kills the
    # stamp, and the corruption class that passed every reference-level
    # scan (two slides sharing one tags/oleObject part) blocks here.
    from engine.verify_stamp import (StampError, part_ownership_violations,
                                     require_stamp)
    if not args.check:
        try:
            digest, row = require_stamp(source)
        except StampError as exc:
            print("REFUSED: %s" % exc, file=sys.stderr)
            return 1
        print("stamp    %s... verified_by %s on %s"
              % (digest[:12], row.get("verified_by"), row.get("date")))
        viols = part_ownership_violations(source)
        if viols:
            for v in viols:
                print("gate 0 FAIL %s" % v, file=sys.stderr)
            print("REFUSED: master violates part-ownership cardinality",
                  file=sys.stderr)
            return 1
        print("gate 0      part-ownership cardinality clean")
    print()

    failed = 0
    produced = {}
    for entry in pages:
        page, name = entry["page"], entry["name"]
        target = out_dir / ("%s.pptx" % name)

        try:
            if not args.check:
                split_one(source, page, target)
            elif not target.exists():
                print("  FAIL  %-34s missing: %s" % (name, target))
                failed += 1
                continue
            problems, before, after = verify(source, page, target)
        except SplitError as exc:
            print("  FAIL  %-34s %s" % (name, exc))
            failed += 1
            continue

        if problems:
            print("  FAIL  %-34s page %d" % (name, page))
            for problem in problems:
                print("        %s" % problem)
            failed += 1
            continue

        print("  ok    %-34s page %d -> %s" % (name, page, target.name))
        print("        slots=%d tc_tagged=%d ole=%d series=%d"
              % (len(after["slot_shapes"]), after["tc_tagged"],
                 after["ole_objects"], len(after["chart_series"])))
        produced[target.name] = target

    print()
    if failed:
        print("%d of %d layout(s) failed. Nothing downstream should use these."
              % (failed, len(pages)))
        return 1
    print("%d layout(s) %s and verified against the master."
          % (len(pages), "checked" if args.check else "written"))
    if not args.check:
        from engine.verify_stamp import sha256, write_provenance
        write_provenance(out_dir, source, sha256(source), produced)
        print("provenance sidecar written (%d file sha(s), master sha bound)"
              % len(produced))
    return 0


if __name__ == "__main__":
    sys.exit(main())
