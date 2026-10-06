#!/usr/bin/env python3
"""Mapping <-> split template <-> master reconciliation (owner question
2026-09-04: "when do the two sides desync, is there a check").

Nothing verified that a shape name written in mapping.yaml still exists
after a master session renames shapes - a stale "Rectangle 3" in
remove_on_build survived a rename by two days and would refuse the next
build. Two checks, both with denominators:

  1. every shape_name mapping references (elements, remove_on_build,
     blank_on_build) exists on slide 1 of that layout's template_file;
  2. every split file's shape-name set equals the matching master page's
     (the split is subtractive, so a stale split = a master edited
     without re-splitting).

Factory layouts (headed_columns col4+, labeled_row_stack beyond the
template) are expanded names effective_mapping creates - checked against
the FACTORY prototype instead of the file.

    python3 qa/qa_mapping_sync.py [--mapping brand/dwdg/mapping.yaml]
"""
import argparse
import re
import sys
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from pptx import Presentation


def _slide_names(path):
    prs = Presentation(str(path))
    out = []
    for sl in prs.slides:
        out.append({sh.name for sh in sl.shapes})
    return out


def _referenced(entry):
    """(context, shape_name) pairs a mapping layout entry references."""
    refs = []
    for key, el in (entry.get("elements") or {}).items():
        if isinstance(el, dict) and el.get("clone_of"):
            continue  # cloned at build time from another element's shape (a fifth profile row, 2026-09-15)
        if isinstance(el, dict) and el.get("shape_name"):
            refs.append(("elements.%s" % key, el["shape_name"]))
    man = entry.get("manual") or {}
    for lst in ("remove_on_build", "blank_on_build"):
        for r in man.get(lst) or []:
            nm = r["shape_name"] if isinstance(r, dict) else r
            refs.append(("manual.%s" % lst, nm))
    return refs


def check_sync(mapping_path, master_path=None):
    doc = yaml.safe_load(Path(mapping_path).read_text(encoding="utf-8"))
    base = Path(mapping_path).resolve().parent
    problems, checked_refs, checked_layouts = [], 0, 0

    master_slides = None
    if master_path is None:
        cand = base / "master_all_layouts.pptx"
        master_path = cand if cand.exists() else None
    if master_path:
        master_slides = _slide_names(master_path)

    for lay, entry in (doc.get("layouts") or {}).items():
        tf = entry.get("template_file")
        if not tf:
            continue
        tpl = base / tf
        if not tpl.exists():
            problems.append("%s: template_file %s does not exist" % (lay, tf))
            continue
        checked_layouts += 1
        names = _slide_names(tpl)[0]
        for ctx, nm in _referenced(entry):
            checked_refs += 1
            if nm in names:
                continue
            # factory names beyond the template are legitimate when the
            # prototype (unit 1) exists
            m = re.match(r"^(slot_(?:col|icon|label|body))_?(\d+)(_\w+)?$", nm)
            if m and (m.group(1) + "_1" + (m.group(3) or "") in names
                      or m.group(1) + "1" + (m.group(3) or "") in names):
                continue
            problems.append("%s %s: shape %r not on %s (stale name after "
                            "a rename?)" % (lay, ctx, nm, tf))
        if master_slides:
            match = [i for i, s in enumerate(master_slides) if s == names]
            if not match:
                best = max(range(len(master_slides)),
                           key=lambda i: len(master_slides[i] & names))
                diff_m = sorted(master_slides[best] - names)
                diff_s = sorted(names - master_slides[best])
                problems.append(
                    "%s: split file matches NO master page exactly; nearest "
                    "master page %d differs (master-only %s / split-only %s) "
                    "- master edited without re-splitting, or vice versa"
                    % (lay, best + 1, diff_m[:4], diff_s[:4]))
    if checked_refs == 0:
        problems.append("zero references checked - nothing verified (s27)")
    return problems, checked_refs, checked_layouts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mapping", default="brand/dwdg/mapping.yaml")
    a = ap.parse_args()
    problems, refs, lays = check_sync(a.mapping)
    for pr in problems:
        print("  FAIL   [mapping-sync] %s" % pr)
    print("  note   mapping-sync: %d shape reference(s) across %d layout(s) "
          "checked against templates%s" % (refs, lays,
          " + master" if (Path(a.mapping).parent / "master_all_layouts.pptx").exists() else ""))
    print("  result %s" % ("FAIL" if problems else "PASS"))
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())
