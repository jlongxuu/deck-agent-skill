#!/usr/bin/env python3
"""Regenerate the SPEC of every page_intent under build/standalone and
compare it with a saved baseline (owner discipline: a round that touches the
engine says, page by page, what moved on the single-page path).

Nothing is built: load_intent -> generate -> the spec's sha256. No PowerPoint,
no think-cell, no deck.

    python3 scripts/dev/regress_specs.py --baseline build/regress/specs_r93.json
    python3 scripts/dev/regress_specs.py --write build/regress/specs_r94.json

Why this is a file and not typed out each round: on 2026-10-08 the round's
throwaway script recorded `title` as the page's conclusion where the baseline
had recorded the title's measured line count, and 879 identical pages read as
879 changes. The comparable fields are the ones written here and nothing else.
"""
import argparse
import hashlib
import json
import sys
import tempfile
import warnings
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
warnings.filterwarnings("ignore")
sys.path.insert(0, str(REPO))

FIELDS = ("spec_sha256", "layout", "content_pt", "refused", "error")


def one(path):
    from engine.page_intent import IntentError, generate, load_intent
    try:
        intent = load_intent(str(path))
        with tempfile.TemporaryDirectory() as td:
            res = generate(intent, Path(td) / "page")
            spec = Path(td) / "page" / "spec.yaml"
            text = spec.read_text(encoding="utf-8") if spec.exists() else ""
            return {"spec_sha256": hashlib.sha256(text.encode()).hexdigest(),
                    "layout": (res or {}).get("layout"),
                    "content_pt": (res or {}).get("content_pt"),
                    "refused": False, "error": None}
    except IntentError as exc:
        return {"spec_sha256": None, "layout": None, "content_pt": None,
                "refused": True, "error": str(exc)[:400]}
    except Exception as exc:  # noqa: BLE001 - a crash is a result, recorded as one
        return {"spec_sha256": None, "layout": None, "content_pt": None,
                "refused": True, "error": "%s: %s" % (type(exc).__name__, str(exc)[:360])}


def run():
    ap = argparse.ArgumentParser()
    ap.add_argument("--baseline")
    ap.add_argument("--write")
    args = ap.parse_args()
    intents = sorted((REPO / "build/standalone").glob("*/page_intent.yaml"))
    out = {}
    for i, pi in enumerate(intents, 1):
        out[pi.parent.name] = one(pi)
        if i % 150 == 0:
            print("  %d/%d" % (i, len(intents)), file=sys.stderr)
    print("%d page_intent(s) regenerated" % len(out))
    if args.baseline:
        old = json.loads(Path(args.baseline).read_text(encoding="utf-8"))
        shared = sorted(set(old) & set(out))
        moved = [k for k in shared
                 if any(old[k].get(f) != out[k].get(f) for f in ("spec_sha256", "layout"))]
        flips = [k for k in shared
                 if bool(old[k].get("refused")) != bool(out[k].get("refused"))]
        print("comparable %d | spec or layout changed %d | refusal flips %d"
              % (len(shared), len(moved), len(flips)))
        for k in moved:
            print("  %s: %s -> %s (layout %s -> %s)"
                  % (k, old[k].get("spec_sha256"), out[k].get("spec_sha256"),
                     old[k].get("layout"), out[k].get("layout")))
        for k in flips:
            print("  FLIP %s: refused %s -> %s" % (k, old[k].get("refused"), out[k].get("refused")))
        for k in sorted(set(out) - set(old)):
            print("  new since the baseline: %s" % k)
        for k in sorted(set(old) - set(out)):
            print("  gone since the baseline: %s" % k)
    if args.write:
        Path(args.write).parent.mkdir(parents=True, exist_ok=True)
        Path(args.write).write_text(json.dumps(out, indent=1, sort_keys=True) + "\n", encoding="utf-8")
        print("baseline written: %s" % args.write)
    return 0


if __name__ == "__main__":
    raise SystemExit(run())
