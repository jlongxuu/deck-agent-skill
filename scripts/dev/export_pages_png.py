#!/usr/bin/env python3
"""Every page of a .pptx to PNG, through PowerPoint's own PDF export.

Same discipline as engine/fill_chart.export_slide_png: the document is
opened as a temporary copy, closed by object reference (never by index),
nothing is printed, and the source file's sha256 is verified unchanged
afterwards.

    python3 scripts/dev/export_pages_png.py <deck.pptx> <out dir> [--prefix name] [--pages 1,3,5]
"""
import argparse
import hashlib
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("pptx")
    ap.add_argument("out_dir")
    ap.add_argument("--prefix", default=None)
    ap.add_argument("--pages", default=None, help="1-based page numbers, comma separated")
    ap.add_argument("--width", type=int, default=1600)
    ap.add_argument("--timeout", type=int, default=180)
    args = ap.parse_args()

    from engine.fill_chart import export_pdf, pdf_page_png, preview_pdf_path, fill_lock
    from engine.pp_session import temp_document

    src = Path(args.pptx).resolve()
    out = Path(args.out_dir).resolve()
    out.mkdir(parents=True, exist_ok=True)
    prefix = args.prefix or src.stem
    before = hashlib.sha256(src.read_bytes()).hexdigest()
    pdf = preview_pdf_path(src.stem + "_allpages")

    print("source %s sha256 %s" % (src, before))
    try:
        with fill_lock(600, log=lambda m: print("  %s" % m)):
            with temp_document(src, "export_pages_png", timeout=args.timeout) as name:
                time.sleep(2)
                export_pdf(name, pdf, timeout=args.timeout)
        after = hashlib.sha256(src.read_bytes()).hexdigest()
        if after != before:
            print("REFUSED: PowerPoint changed the source file (%s -> %s)" % (before[:12], after[:12]))
            return 1
        print("source unchanged after the export (sha verified)")
        import fitz
        doc = fitz.open(str(pdf))
        total = len(doc)
        doc.close()
        wanted = ([int(x) for x in args.pages.split(",")] if args.pages
                  else list(range(1, total + 1)))
        for page in wanted:
            png = out / ("%s_%02d.png" % (prefix, page))
            pdf_page_png(pdf, page, png, width_px=args.width)
            print("  %s (%d bytes)" % (png, png.stat().st_size))
    finally:
        pdf.unlink(missing_ok=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
