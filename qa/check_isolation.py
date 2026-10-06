#!/usr/bin/env python3
"""M3 isolation assertion for the cross-project first verification.

Both registries must be on disk. Asserts, with denominators printed
(s27): every claim id the spec cites resolves in the PROJECT registry;
no id that exists only in the OTHER registry is cited anywhere (spec or
storyline candidate set); the loaded entry count reconciles with the
directory's claim files. Detects the most likely failure of the
per-project design: a consumer falling back to the wrong registry.

    python3 qa/check_isolation.py --claims <project registry> --other <other registry> \
        --spec build/<page>.spec.yaml [--storyline build/decks/x/storyline.yaml]
"""
import argparse
import sys
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from engine.drift import cited_ids
from engine.research import load_registry


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--claims", required=True, help="the project registry")
    ap.add_argument("--other", required=True, help="the OTHER registry that must not leak in")
    ap.add_argument("--spec")
    ap.add_argument("--storyline")
    args = ap.parse_args()
    failed = 0

    def check(name, ok, detail=""):
        nonlocal failed
        print(("ok   " if ok else "FAIL ") + name + ("" if ok else "  " + str(detail)))
        failed += 0 if ok else 1

    mine = load_registry(args.claims)
    other = load_registry(args.other)
    claim_files = [p for p in sorted(Path(args.claims).glob("*.yaml"))
                   if p.name not in ("sources.yaml", "chapters.yaml")]
    per_file = {}
    for p in claim_files:
        doc = yaml.safe_load(p.read_text(encoding="utf-8"))
        per_file[p.name] = sum(len(s.get("claims", [])) for s in doc.get("sections", []))
    print("registry %s: %d claims loaded from %d claim file(s) %s"
          % (args.claims, len(mine.claims), len(claim_files), per_file))
    check("loaded count reconciles with the files on disk",
          sum(per_file.values()) == len(mine.claims) and len(mine.claims) > 0,
          (sum(per_file.values()), len(mine.claims)))

    leak_ids = set(other.claims) - set(mine.claims)
    print("other registry %s: %d claims, %d id(s) exist ONLY there (the "
          "leak-detector set)" % (args.other, len(other.claims), len(leak_ids)))
    check("leak-detector set is non-empty (else this check is vacuous, s27)",
          bool(leak_ids))

    cited = []
    if args.spec:
        spec = yaml.safe_load(Path(args.spec).read_text(encoding="utf-8"))
        cited = cited_ids(spec)
        print("spec cites %d claim id(s): %s" % (len(cited), cited))
        check("spec cites at least one claim (denominator > 0)", bool(cited))
        missing = [c for c in cited if c not in mine.claims]
        check("every cited id resolves in the project registry",
              not missing, missing)
        leaked = [c for c in cited if c in leak_ids]
        check("no other-registry-only id is cited", not leaked, leaked)

    if args.storyline:
        doc = yaml.safe_load(Path(args.storyline).read_text(encoding="utf-8"))
        check("storyline is bound to the project registry",
              doc.get("claims_dir") == args.claims, doc.get("claims_dir"))
        allocated = [c for p in doc.get("pages", [])
                     for c in (p.get("claims") or [])]
        unused = [u.get("id") for u in doc.get("unused") or []]
        pool = allocated + unused
        print("storyline candidate set: %d allocated + %d unused = %d id(s)"
              % (len(allocated), len(unused), len(pool)))
        check("candidate set is non-empty (denominator > 0)", bool(pool))
        bad = sorted({c for c in pool if c not in mine.claims})
        check("every candidate resolves in the project registry", not bad, bad)
        leaked = sorted({c for c in pool if c in leak_ids})
        check("no other-registry-only id entered the candidate set",
              not leaked, leaked)

    print()
    print("isolation:", "PASS" if not failed else "%d FAILURE(S)" % failed)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
