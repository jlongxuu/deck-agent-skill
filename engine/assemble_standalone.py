#!/usr/bin/env python3
"""Assemble finished standalone pages into one deck (owner ruling 2026-09-11).

Standalone path only: the deck path's engine/assemble.py is reused as the
merge primitive (PowerPoint copy object / paste object keeps think-cell
objects alive, revision_01 s14/s25) and is not changed. What this module
adds, for pages that came out of render_page one by one:

  input      page directory names under build/standalone, in deck order
  output     ~/Desktop/<deck_name>.pptx (or --out-dir/<deck_name>.pptx; owner order 2026-09-16),
             png/ and assemble.log under build/decks_standalone/<deck_name>/
  refusals   a page without a final, an output that already exists
             (overwrite=false), PowerPoint not clean
  numbering  the slide-number field of every slide is re-set to its final
             position; source markers inside a page are page-local and stay
  masters    one slide master, the pages' own layout set, no second theme -
             verified on the file, not assumed
  integrity  per slide, the deck is compared with the single-page final:
             text shapes, tables, pictures, think-cell / OLE objects, the
             title text
  QA         the deliverable checks that concern brand and page numbers,
             run on the assembled file: page numbers, CJK / dash scan,
             U+200B sum, qa_language, qa_numfmt, qa_brand per slide
  preview    every slide exported to PNG through PowerPoint (PDF export,
             rendered; no clipboard, owner order 2026-09-16)

    python3 engine/assemble_standalone.py --deck-name demo p_context_test google_entry_routes
"""

import argparse
import json
import re
import subprocess
import sys
import time
import zipfile
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

REPO = Path(__file__).resolve().parents[1]
PAGES_ROOT = REPO / "build" / "standalone"
DECKS_ROOT = REPO / "build" / "decks_standalone"
PYTHON = sys.executable
P_NS = "{http://schemas.openxmlformats.org/presentationml/2006/main}"
A_NS = "{http://schemas.openxmlformats.org/drawingml/2006/main}"


class AssembleRefused(Exception):
    """A refusal the caller relays verbatim; nothing was written."""


# ---------------------------------------------------------------------------
# pages
# ---------------------------------------------------------------------------

def resolve_pages(names):
    """Directory names -> page records; every problem is collected and
    refused at once so the caller fixes the list in one go."""
    if not names:
        raise AssembleRefused("pages is empty: give the standalone page directory names in deck order")
    problems, pages = [], []
    for name in names:
        name = str(name).strip().strip("/")
        d = PAGES_ROOT / name
        if not re.fullmatch(r"[A-Za-z0-9_.\-]+", name) or not d.is_dir():
            problems.append("no such page: %s (directories under build/standalone: %s)"
                            % (name, ", ".join(sorted(p.name for p in PAGES_ROOT.iterdir() if p.is_dir())[:12]) + ", ..."))
            continue
        finals = sorted(d.glob("*.final.pptx"))
        if not finals:
            problems.append("%s has no final.pptx (the page never passed its gates; rerun render_page)" % name)
            continue
        if len(finals) > 1:
            problems.append("%s has %d final files; keep one" % (name, len(finals)))
            continue
        final = finals[0]
        layout = "unknown"
        spec = d / "spec.yaml"
        if spec.exists():
            m = re.search(r"^layout:\s*(\S+)", spec.read_text(encoding="utf-8"), re.M)
            if m:
                layout = m.group(1)
        manifest = {}
        mf = d / (final.name.replace(".pptx", ".as_built.json"))
        if mf.exists():
            try:
                manifest = json.loads(mf.read_text(encoding="utf-8"))
            except ValueError:
                manifest = {}
        note = None
        log = d / "build.log"
        if log.exists() and log.stat().st_mtime > final.stat().st_mtime + 1 \
                and "NOT written" in log.read_text(encoding="utf-8", errors="replace"):
            note = ("a later build of this page was blocked and produced no final; the deck carries the "
                    "final from %s" % time.strftime("%Y-%m-%d %H:%M", time.localtime(final.stat().st_mtime)))
        pages.append({"name": name, "dir": d, "final": final, "layout": layout, "manifest": manifest, "note": note})
    if problems:
        raise AssembleRefused("pages refused:\n- " + "\n- ".join(problems))
    return pages


# ---------------------------------------------------------------------------
# numbering, structure, integrity
# ---------------------------------------------------------------------------

def renumber_slides(deck_path):
    """Set every slide-number field's cached text to the slide's final
    position (PowerPoint recomputes the field on open; the cached text is
    what every file-level check reads). Returns the list of numbers set."""
    from pptx import Presentation
    prs = Presentation(str(deck_path))
    set_ = []
    for i, slide in enumerate(prs.slides, 1):
        for sh in slide.shapes:
            ph = sh._element.find(".//" + P_NS + "ph")
            if ph is None or ph.get("type") != "sldNum":
                continue
            for fld in sh._element.iter(A_NS + "fld"):
                if fld.get("type") == "slidenum":
                    t = fld.find(A_NS + "t")
                    if t is None:
                        t = fld.makeelement(A_NS + "t", {})
                        fld.append(t)
                    t.text = str(i)
                    set_.append(i)
    prs.save(str(deck_path))
    return set_


def package_structure(pptx_path):
    z = zipfile.ZipFile(str(pptx_path))
    names = z.namelist()
    return {
        "slides": len([n for n in names if re.fullmatch(r"ppt/slides/slide\d+\.xml", n)]),
        "layouts": len([n for n in names if re.fullmatch(r"ppt/slideLayouts/slideLayout\d+\.xml", n)]),
        "masters": len([n for n in names if re.fullmatch(r"ppt/slideMasters/slideMaster\d+\.xml", n)]),
        "themes": len([n for n in names if re.fullmatch(r"ppt/theme/theme\d+\.xml", n)]),
    }


def slide_census(slide):
    """Counts that must survive a whole-slide paste."""
    from pptx.enum.shapes import MSO_SHAPE_TYPE
    c = {"text_shapes": 0, "tables": 0, "pictures": 0, "tc_or_ole": 0, "shapes": 0, "title": ""}
    for sh in slide.shapes:
        c["shapes"] += 1
        if getattr(sh, "has_table", False) and sh.has_table:
            c["tables"] += 1
        if sh.shape_type == MSO_SHAPE_TYPE.PICTURE:
            c["pictures"] += 1
        is_ole = sh.shape_type == MSO_SHAPE_TYPE.EMBEDDED_OLE_OBJECT
        is_tc = "think-cell" in (sh.name or "").lower() or sh._element.find(".//" + P_NS + "custDataLst") is not None
        if is_ole or is_tc:
            c["tc_or_ole"] += 1
        if getattr(sh, "has_text_frame", False) and sh.has_text_frame and sh.text_frame.text.strip():
            c["text_shapes"] += 1
        if sh.name == "slot_title" and sh.has_text_frame:
            c["title"] = sh.text_frame.text.strip()
    return c


def integrity_rows(deck_path, pages):
    """Per slide: deck census vs the single final's census."""
    from pptx import Presentation
    deck = Presentation(str(deck_path))
    rows = []
    for i, (slide, page) in enumerate(zip(deck.slides, pages), 1):
        a = slide_census(slide)
        b = slide_census(Presentation(str(page["final"])).slides[0])
        same = all(a[k] == b[k] for k in ("text_shapes", "tables", "pictures", "tc_or_ole", "shapes", "title"))
        rows.append({"n": i, "page": page["name"], "deck": a, "final": b, "same": same})
    return rows


# ---------------------------------------------------------------------------
# deliverable QA (brand and page numbers)
# ---------------------------------------------------------------------------

def _zwsp_count(path):
    from pptx import Presentation
    n = 0
    for sl in Presentation(str(path)).slides:
        for sh in sl.shapes:
            if sh.has_text_frame:
                n += sh.text_frame.text.count("​")
            if getattr(sh, "has_table", False) and sh.has_table:
                for row in sh.table.rows:
                    for c in row.cells:
                        n += c.text_frame.text.count("​")
    return n


def deck_qa(deck_path, pages, log):
    """Returns (lines, failed). Each line is one check's verdict."""
    from pptx import Presentation
    from qa.qa_brand import check_brand
    from qa.qa_pptx import DASHES, is_cjk, iter_text
    lines, failed = [], False
    from engine.verify_stamp import package_structure_violations
    _sv = package_structure_violations(deck_path)
    if _sv:
        failed = True
        lines.append("package structure (gate 0): FAIL (%s)" % "; ".join(_sv))
    else:
        lines.append("package structure (gate 0): PASS (part ownership, sldIdLst one-to-one with the slide parts)")
    prs = Presentation(str(deck_path))
    # page numbers: every slide, in final order
    wrong, covers = [], 0
    for i, slide in enumerate(prs.slides, 1):
        if (slide.slide_layout.name or "").startswith("Cover"):
            covers += 1  # the cover carries no page number by design (deck rule since 2026-08-31)
            continue
        # What makes a page number right is the FIELD, not the text cached
        # under it (owner order 2026-10-09). Every one of the 22 layout
        # templates was cut out of the master with its own number cached in
        # <a:t> - profile_row_stack carries 18 - and the package append
        # writes the file without PowerPoint, so nothing recalculates the
        # cache. Reading the cache called three correctly numbered pages
        # wrong; measured the same day, PowerPoint's own PDF export of that
        # deck drew 1, 2, 3. So: the placeholder has to be there and it has
        # to carry a slidenum field. A placeholder that prints a LITERAL
        # instead is still checked against the position, because nothing
        # will recalculate that one.
        got, has_field = None, False
        for sh in slide.shapes:
            ph = sh._element.find(".//" + P_NS + "ph")
            if ph is not None and ph.get("type") == "sldNum":
                has_field = any((f.get("type") or "") == "slidenum"
                                for f in sh._element.iter(A_NS + "fld"))
                got = "".join(t.text or "" for t in sh._element.iter(A_NS + "t")).strip()
        if got is None:
            wrong.append("slide %d carries no slide-number placeholder" % i)
        elif not has_field and got != str(i):
            wrong.append("slide %d prints the literal %r, with no slide-number field to "
                         "recalculate it" % (i, got))
    if wrong:
        failed = True
        lines.append("page numbers: FAIL (%s)" % "; ".join(wrong))
    else:
        lines.append("page numbers: PASS (%d slide(s) carry a slide-number field, which PowerPoint "
                     "computes from the slide's position%s)"
                     % (len(prs.slides) - covers, ", cover exempt" if covers else ""))
    # structure: one master, the pages' own layout set, no second theme
    st = package_structure(deck_path)
    src = package_structure(pages[0]["final"])
    if st["masters"] != 1 or st["layouts"] != src["layouts"] or st["themes"] != src["themes"]:
        failed = True
        lines.append("masters: FAIL (deck has %d master(s), %d layout(s), %d theme part(s); a page has %d / %d / %d)"
                     % (st["masters"], st["layouts"], st["themes"], src["masters"], src["layouts"], src["themes"]))
    else:
        lines.append("masters: PASS (1 slide master, %d layouts, %d theme part(s), same as every page)" % (st["layouts"], st["themes"]))
    # prose scan: CJK and dashes (qa_pptx checks 1 and 2)
    bad = []
    for part, text in iter_text(str(deck_path)):
        for ch in text:
            cp = ord(ch)
            if is_cjk(cp):
                bad.append("%s: CJK %r" % (part.rsplit("/", 1)[-1], ch)); break
            if cp in DASHES:
                bad.append("%s: %s" % (part.rsplit("/", 1)[-1], DASHES[cp])); break
    if bad:
        failed = True
        lines.append("text scan: FAIL (%s)" % "; ".join(bad[:6]))
    else:
        lines.append("text scan: PASS (no CJK, no em or en dash)")
    # invisible runs: the deck carries exactly the pages' sum
    zs = sum(_zwsp_count(p["final"]) for p in pages)
    zd = _zwsp_count(deck_path)
    if zd != zs:
        failed = True
        lines.append("invisible runs: FAIL (deck carries %d U+200B, the pages sum to %d)" % (zd, zs))
    else:
        lines.append("invisible runs: PASS (%d U+200B, equal to the pages' sum)" % zd)
    # qa_language and qa_numfmt on the assembled file
    for script in ("qa/qa_language.py", "qa/qa_numfmt.py"):
        r = subprocess.run([PYTHON, str(REPO / script), str(deck_path)], cwd=str(REPO),
                           capture_output=True, text=True, timeout=600)
        name = script.split("/")[-1].replace(".py", "")
        if r.returncode != 0:
            failed = True
            tail = [ln for ln in (r.stdout + r.stderr).splitlines() if ln.strip()][-3:]
            lines.append("%s: FAIL (%s)" % (name, " | ".join(tail)))
        else:
            lines.append("%s: PASS" % name)
    # brand per slide, in each page's own layout scope (the slots its build wrote)
    bprob, bchk = [], 0
    for i, page in enumerate(pages):
        scope = set((page["manifest"].get("slots") or {}).keys())
        scope |= {sh.name for sh in prs.slides[i].shapes if getattr(sh, "has_table", False) and sh.has_table}
        scope = {s for s in scope if not s.startswith(("table:", "band:"))}
        if not scope or page["layout"] == "unknown":
            continue
        try:
            probs, checked = check_brand(str(deck_path), str(REPO / "brand/dwdg/mapping.yaml"), page["layout"],
                                         scope=scope, slide_index=i)
        except Exception as exc:  # noqa: BLE001 - reported, never hidden
            probs, checked = ["slide %d: brand check did not run (%s)" % (i + 1, exc)], 0
        bchk += checked
        bprob += ["slide %d: %s" % (i + 1, p) for p in probs if "zero runs checked" not in p]
    if bprob:
        failed = True
        lines.append("brand: FAIL (%d problem(s) in %d run(s): %s)" % (len(bprob), bchk, "; ".join(bprob[:5])))
    else:
        lines.append("brand: PASS (%d run(s) conform to theme and declarations across %d slides)" % (bchk, len(pages)))
    for ln in lines:
        log("qa          " + ln)
    return lines, failed


# ---------------------------------------------------------------------------
# preview
# ---------------------------------------------------------------------------

def export_deck_pngs(deck_path, out_dir, log, timeout=240):
    """Every slide to PNG: PowerPoint saves the deck as a PDF (owner order
    2026-09-16: no clipboard; save-as PNG writes nothing on this machine),
    PyMuPDF renders the pages. The deck file is verified unchanged
    afterwards. Returns the list of PNG paths."""
    import hashlib

    from engine.fill_chart import export_pdf, pdf_page_png, FillError
    from engine.pp_session import temp_document
    from pptx import Presentation
    deck_path = Path(deck_path).resolve()
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    n = len(Presentation(str(deck_path)).slides)
    before = hashlib.sha256(deck_path.read_bytes()).hexdigest()
    pngs = [out_dir / ("slide_%02d.png" % i) for i in range(1, n + 1)]
    for p in pngs:
        p.unlink(missing_ok=True)
    # the PDF lands where PowerPoint may write without asking (see
    # fill_chart.preview_pdf_path), then moves to the png directory
    from engine.fill_chart import preview_pdf_path
    pdf_tmp = preview_pdf_path(deck_path.stem)
    pdf = out_dir / (deck_path.stem + ".pdf")
    try:
        with temp_document(deck_path, "assemble_pages preview", timeout=90) as name:
            time.sleep(3)
            export_pdf(name, pdf_tmp, timeout=timeout)
    except (RuntimeError, FillError) as exc:
        pdf_tmp.unlink(missing_ok=True)
        raise AssembleRefused("preview export failed: %s" % exc)
    pdf.unlink(missing_ok=True)
    pdf_tmp.replace(pdf)
    after = hashlib.sha256(deck_path.read_bytes()).hexdigest()
    if after != before:
        raise AssembleRefused("PowerPoint changed the deck during the preview export (sha %s -> %s)" % (before[:12], after[:12]))
    for i, png in enumerate(pngs, 1):
        pdf_page_png(pdf, i, png)
    missing = [p.name for p in pngs if not p.exists() or p.stat().st_size == 0]
    if missing:
        raise AssembleRefused("preview export incomplete: %s" % ", ".join(missing))
    log("preview     %d slide PNG(s) in %s (rendered from %s); the deck file unchanged (sha verified)" % (n, out_dir, pdf.name))
    return pngs

def assemble_pages(names, deck_name, overwrite=False, log=print, preview=True, out_dir=None):
    if not re.fullmatch(r"[A-Za-z0-9_\-]{1,64}", str(deck_name or "")):
        raise AssembleRefused("deck_name must be letters, digits, underscore or hyphen (got %r)" % deck_name)
    pages = resolve_pages(names)
    from engine.live_deck import DECK_HOME, _show
    # the deck file lands where the consultant looks (owner order 2026-09-16:
    # the Desktop, or out_dir); the PNGs and the log stay under build
    base = Path(str(out_dir)).expanduser() if str(out_dir or "").strip() else DECK_HOME
    if not base.is_absolute():
        base = Path.home() / base
    work_dir = DECKS_ROOT / deck_name
    out = base / (deck_name + ".pptx")  # 2026-09-13: the file follows the deck name
    if out.exists() and not overwrite:
        raise AssembleRefused("%s already exists (%d bytes, %s). Pass overwrite: true to replace it, or choose another deck_name."
                              % (_show(out), out.stat().st_size,
                                 time.strftime("%Y-%m-%d %H:%M", time.localtime(out.stat().st_mtime))))
    from engine.assemble import AssembleError, assemble
    base.mkdir(parents=True, exist_ok=True)
    work_dir.mkdir(parents=True, exist_ok=True)
    out_dir = work_dir
    for p in pages:
        log("page        %-40s %s" % (p["name"], p["layout"]))
        if p["note"]:
            log("note        %s: %s" % (p["name"], p["note"]))
    try:
        assemble([str(p["final"]) for p in pages], out)
    except AssembleError as exc:
        raise AssembleRefused("merge failed: %s" % exc)
    from engine.live_deck import strip_status_chips
    gone = strip_status_chips(out)
    log("status      chip removed from %d layout(s) of the deck (standalone: no page carries one)" % len(gone))
    numbers = renumber_slides(out)
    log("numbering   slide numbers set to %s" % numbers)
    from engine.verify_stamp import keep_evidence, package_structure_violations
    _sv = package_structure_violations(out)
    if _sv:
        _copy = keep_evidence(out, "assemble_pages after merge: " + "; ".join(_sv))
        raise AssembleRefused("gate 0 (package structure) FAILED on the assembled deck: %s. The file is left in place; evidence copy: %s"
                              % ("; ".join(_sv), _copy))
    log("structure   gate 0 (package structure) PASS after the merge")
    st = package_structure(out)
    if st["slides"] != len(pages):
        raise AssembleRefused("deck has %d slide(s) for %d page(s)" % (st["slides"], len(pages)))
    rows = integrity_rows(out, pages)
    for r in rows:
        a, b = r["deck"], r["final"]
        log("integrity   slide %d %-34s %s: shapes %d/%d, text %d/%d, tables %d/%d, pictures %d/%d, think-cell or OLE %d/%d, title %s"
            % (r["n"], r["page"], "same" if r["same"] else "DIFFERS", a["shapes"], b["shapes"], a["text_shapes"], b["text_shapes"],
               a["tables"], b["tables"], a["pictures"], b["pictures"], a["tc_or_ole"], b["tc_or_ole"],
               "same" if a["title"] == b["title"] else "DIFFERS"))
    qa_lines, qa_failed = deck_qa(out, pages, log)
    pngs = []
    png_dir = out_dir / "png"
    if preview:
        pngs = export_deck_pngs(out, png_dir, log)
    dist = Counter(p["layout"] for p in pages)
    repeats = [(i, pages[i - 1]["layout"]) for i in range(1, len(pages)) if pages[i]["layout"] == pages[i - 1]["layout"]]
    return {"deck": out, "pages": pages, "numbers": numbers, "rows": rows, "qa": qa_lines, "qa_failed": qa_failed,
            "pngs": pngs, "png_dir": png_dir if pngs else None, "distribution": dist, "repeats": repeats}


def summary_text(res):
    from engine.live_deck import _show
    lines = ["assemble_pages -> %s (%d pages)" % (_show(res["deck"]), len(res["pages"]))]
    for i, p in enumerate(res["pages"], 1):
        lines.append("  %d. %-40s %s" % (i, p["name"], p["layout"]))
        if p["note"]:
            lines.append("     note: %s" % p["note"])
    lines.append("layouts: " + ", ".join("%s %d" % (k, v) for k, v in res["distribution"].most_common()))
    if res["repeats"]:
        lines.append("note: consecutive pages share a layout: " + "; ".join(
            "pages %d and %d (%s)" % (i, i + 1, lay) for i, lay in res["repeats"]) + " (reported, not blocked)")
    lines.append("integrity vs the single-page finals: " + ("every slide same (shapes, text shapes, tables, pictures, think-cell or OLE objects, title)"
                                                            if all(r["same"] for r in res["rows"]) else
                                                            "DIFFERS on slide(s) " + ", ".join(str(r["n"]) for r in res["rows"] if not r["same"])))
    lines.append("deliverable QA on %s: " % res["deck"].name + ("FAIL" if res["qa_failed"] else "PASS"))
    lines += ["  " + ln for ln in res["qa"]]
    if res["png_dir"]:
        lines.append("preview: %s (%d PNG, one per slide, PowerPoint export)" % (_show(res["png_dir"]), len(res["pngs"])))
    lines.append("no cover and no agenda page: those two layouts are not built by render_page yet; add them in PowerPoint.")
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("pages", nargs="+", help="standalone page directory names, in deck order")
    ap.add_argument("--deck-name", required=True)
    ap.add_argument("--overwrite", action="store_true")
    ap.add_argument("--no-preview", action="store_true")
    ap.add_argument("--out-dir", default=None, help="directory for the deck file (default: the Desktop)")
    args = ap.parse_args()
    try:
        res = assemble_pages(args.pages, args.deck_name, overwrite=args.overwrite, preview=not args.no_preview, out_dir=args.out_dir)
    except AssembleRefused as exc:
        print("REFUSED: %s" % exc)
        return 1
    print()
    print(summary_text(res))
    return 0


if __name__ == "__main__":
    sys.exit(main())
