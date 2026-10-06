#!/usr/bin/env python3
"""Typography gate on the FINAL file (owner rule mechanized 2026-09-03).

The rule lived as a spoken standard while 8.5/9/8pt shipped for many
rounds - the third instance of a verbal rule outliving its violations
(when_to_use, the title meta phrase, now sizes). Checks, all against the
file, config from mapping `typography:`:

  1. every run in checked shapes carries an EXPLICIT size - inheritance
     is banned (the footer was 8pt only by placeholder coincidence);
  2. content runs sit inside [content_pt.min, content_pt.max];
  3. ONE content size per page (title and footer are their own bands
     and do not count);
  4. footer runs equal footer_pt exactly.

Denominator = runs checked; zero -> FAIL (s27).

    python3 qa/qa_typography.py final.pptx --mapping brand/dwdg/mapping.yaml \
        --layout data_table
"""
import argparse
import sys
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from pptx import Presentation

A = "{http://schemas.openxmlformats.org/drawingml/2006/main}"


def _runs_of(shape):
    for para in shape.text_frame.paragraphs:
        for run in para.runs:
            # U+200B is the blank_on_build clearing mark, not typography
            if run.text.replace("\u200b", "").strip():
                yield run


def _explicit_sz(run):
    rPr = run._r.find(A + "rPr")
    if rPr is None or rPr.get("sz") is None:
        return None
    return int(rPr.get("sz")) / 100.0


def check_typography(final, mapping_path, layout, scope=None, slide_index=0, hand_sized=False):
    """hand_sized (owner ruling 2026-09-14): a page whose content sizes a
    consultant set through edit_page keeps them - the one-content-size
    census and the 11 to 14 band are skipped on it; title, footer (8 pt)
    and declared role sizes are still checked.

    scope (owner ruling 2026-09-04): jurisdiction = PIPELINE-WRITTEN
    slots only. A set of shape names; shapes outside it are not checked
    (tc-internal text and template-fixed hierarchy sizes are not the
    pipeline's to fix - blocking them would be all false positives).
    scope=None keeps the whole-page behaviour for standalone audits."""
    doc = yaml.safe_load(Path(mapping_path).read_text(encoding="utf-8"))
    typo = doc.get("typography") or {}
    lo = typo.get("content_pt", {}).get("min", 11)
    hi = typo.get("content_pt", {}).get("max", 14)
    fpt = typo.get("footer_pt", 8)
    # footer-family roles (owner ruling 2026-09-04): in-table legends and
    # in-table notes are explanatory small print - footer band, not content
    footer_roles = set(typo.get("footer_roles") or ["footnote"])
    entry = doc["layouts"].get(layout) or {}
    els = entry.get("elements") or {}
    roles = {e.get("shape_name"): (e.get("role") or "")
             for e in els.values() if isinstance(e, dict)}
    # role bands (owner ruling 2026-09-06): a role may declare its own
    # exact size (mapping layout-level role_bands) - verified against
    # the declaration, outside the content band and its census; the
    # declaration's force is scoped to the role, nothing else moves
    role_bands = {str(k): float(v)
                  for k, v in (entry.get("role_bands") or {}).items()}
    # element declarations: font_size (one value) or font_sizes (a SET -
    # the template's own intra-shape hierarchy, e.g. head 14 / body 11
    # in one slot; third form of the declaration family, 2026-09-07:
    # value -> role band -> value set, effect always bound to its domain)
    declared = {}
    for e in els.values():
        if not isinstance(e, dict):
            continue
        if e.get("font_size") is not None:
            declared[e.get("shape_name")] = {float(e["font_size"])}
        elif e.get("font_sizes"):
            declared[e.get("shape_name")] = {float(x) for x in e["font_sizes"]}

    prs = Presentation(str(final))
    problems, content_sizes, checked = [], set(), 0
    unresolved = 0
    for sh in prs.slides[slide_index].shapes:
        if scope is not None and sh.name not in scope:
            continue
        texts = []
        note_rows = set()
        if getattr(sh, "has_table", False):
            tbl = sh.table
            n_rows, n_cols = len(tbl.rows), len(tbl.columns)
            # the in-table note row is the LAST row merged across the full
            # width (build_table writes it that way); footer-class 8pt
            # (owner ruling 2026-09-04). Band rows also merge but are
            # never last.
            last = n_rows - 1
            unspanned = [c for c in range(n_cols)
                         if not tbl.cell(last, c).is_spanned]
            if n_rows > 1 and len(unspanned) == 1:
                note_rows.add(last)
            for r in range(n_rows):
                for c in range(n_cols):
                    cell = tbl.cell(r, c)
                    if not cell.is_spanned:
                        texts.append(("%s!r%dc%d" % (sh.name, r, c), cell))
        elif getattr(sh, "has_text_frame", False) and sh.text_frame.text.strip():
            texts.append((sh.name, sh))
        for label, holder in texts:
            role = roles.get(getattr(holder, "name", None) or label.split("!")[0], "")
            in_note_row = ("!r" in label
                           and int(label.rsplit("!r", 1)[1].split("c")[0])
                           in note_rows)
            band = ("footer" if ("footnote" in role or role in footer_roles
                                 or in_note_row)
                    else "title" if "title" in role
                    else "furniture" if "Slide Number" in label
                    else "role_band" if role in role_bands
                    else "content")
            want = declared.get(getattr(holder, "name", None)
                                or label.split("!")[0])
            for run in _runs_of(holder if not hasattr(holder, "text_frame")
                                else holder):
                checked += 1
                sz = _explicit_sz(run)
                if sz is None:
                    if band == "footer":
                        # the footer was 8pt only by placeholder
                        # coincidence - explicitness is the rule here
                        problems.append("%s [footer]: run %r has NO "
                                        "explicit size - inheritance is "
                                        "banned for the footer"
                                        % (label, run.text[:20]))
                    elif want is not None:
                        problems.append("%s [%s]: mapping declares %s but "
                                        "the run %r carries no explicit "
                                        "size - stamping failed"
                                        % (label, band, sorted(want),
                                           run.text[:20]))
                    elif band == "content":
                        # band unverifiable at file level; counted and
                        # reported, blocking would be a false positive
                        # until the mapping declares a size to stamp
                        unresolved += 1
                    continue
                if want is not None and sz not in want:
                    problems.append("%s [%s]: %spt but the mapping declares "
                                    "%s" % (label, band, sz, sorted(want)))
                if band == "role_band":
                    if sz != role_bands[role]:
                        problems.append(
                            "%s [role %s]: %spt, the role declares exactly "
                            "%spt" % (label, role, sz, role_bands[role]))
                    continue  # declared role band: out of content census
                if band == "footer" and sz != fpt:
                    problems.append("%s [footer]: %spt, footer is fixed at "
                                    "%spt" % (label, sz, fpt))
                elif band == "content":
                    if hand_sized:
                        continue  # a consultant's choice; footer and title still bound above
                    if not (lo <= sz <= hi):
                        problems.append("%s [content]: %spt outside the "
                                        "%s-%spt band" % (label, sz, lo, hi))
                    # a mapping-declared size is a written-down design
                    # decision (eyebrow chip 11, name head 14): verified
                    # against the declaration and the band above, but it
                    # leaves the one-size census - that census exists to
                    # catch ACCIDENTAL mixes (8.5/9/8 coexisting), not
                    # declared hierarchy (owner jurisdiction ruling
                    # 2026-09-04; exceptions live in mapping, not code)
                    if want is None:
                        content_sizes.add(sz)
    if len(content_sizes) > 1:
        problems.append("page mixes %d content sizes %s - one content size "
                        "per page (title and footer are separate bands)"
                        % (len(content_sizes), sorted(content_sizes)))
    if checked == 0:
        problems.append("zero runs checked - nothing verified (s27)")
    return problems, checked, sorted(content_sizes), unresolved


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("final")
    ap.add_argument("--mapping", default="brand/dwdg/mapping.yaml")
    ap.add_argument("--layout", required=True)
    a = ap.parse_args()
    problems, checked, sizes, unresolved = check_typography(
        a.final, a.mapping, a.layout)
    for pr in problems[:20]:
        print("  FAIL   [typography] %s" % pr)
    if len(problems) > 20:
        print("  FAIL   [typography] ... and %d more" % (len(problems) - 20))
    print("  note   typography: %d run(s) checked, content sizes %s, "
          "%d inherited content run(s) unverifiable at file level"
          % (checked, sizes, unresolved))
    print("  result %s" % ("FAIL" if problems else "PASS"))
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())
