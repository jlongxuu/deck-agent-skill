#!/usr/bin/env python3
"""Table specs (design s5b, owner-approved 2026-09-02 with M4/M5).

A table spec is registry material, prior to and independent of extraction:
claims/<project>/tables/<name>.yaml. Hand-written or architect-PROPOSED
(.proposed suffix; the human rename is the confirmation act - M4-family).
This module loads, validates (the three proposal rules), digests (M5),
and reports change impact (M5).

    python3 engine/table_spec.py claims/bcm                    # list+validate
    python3 engine/table_spec.py claims/bcm --impact <name>    # M5 report
"""
import argparse
import hashlib
import sys
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from schemas.models import TableColumn  # noqa: E402


def spec_digest(spec: dict) -> str:
    """Digest of the parts whose change affects extraction: row vocabulary,
    arity, and the full column definitions. Label-only edits count too -
    cheaper to re-review a label than to argue about what counts."""
    core = {"row_vocabulary": spec.get("row_vocabulary"),
            "row_arity": spec.get("row_arity", 1),
            # rows_expected is the row-key vocabulary (owner 2026-09-02,
            # the CMC -> CMC Poland re-key): changing a row key orphans
            # that row's extracted cells, so it is extraction-affecting
            # and must flow through M5 like a column change
            "rows_expected": spec.get("rows_expected"),
            "columns": spec.get("columns"),
            "grouping": spec.get("grouping"),
            "scope_note": spec.get("scope_note"),
            "invariants": spec.get("invariants")}
    return hashlib.sha256(
        yaml.safe_dump(core, sort_keys=True).encode("utf-8")).hexdigest()[:12]


def validate_spec(spec: dict, claims_dir: Path, name: str):
    """The three proposal rules (owner: keep, especially the first):
    1. every comparability_basis must be IN THE PROJECT ENUM - an
       architect (or a hand) wanting a basis that does not exist is a
       prompt for the human to extend the enum, never an auto-add;
    2. every domain must be in the closed value-structure vocabulary
       (enforced by the TableColumn model);
    3. the row vocabulary must be named."""
    problems = []
    if not spec.get("row_vocabulary"):
        problems.append("%s: row_vocabulary must be named" % name)
    bases_path = claims_dir / "comparability_bases.yaml"
    known = set()
    if bases_path.exists():
        known = set((yaml.safe_load(bases_path.read_text(encoding="utf-8"))
                     or {}).get("bases") or {})
    for col in spec.get("columns") or []:
        try:
            TableColumn(**col)
        except Exception as exc:
            problems.append("%s column %r: %s" % (name, col.get("key"), exc))
            continue
        b = col.get("comparability_basis")
        if b is not None and b not in known:
            problems.append(
                "%s column %r: comparability_basis %r not in %s - extend "
                "the enum first (a review act, never an auto-add)"
                % (name, col.get("key"), b, bases_path))
    if not spec.get("columns"):
        problems.append("%s: a spec with no columns specifies nothing" % name)
    return problems


def load_table_specs(claims_dir):
    """{name: spec} for confirmed specs (.proposed files are NOT loaded -
    the rename is the human confirmation)."""
    claims_dir = Path(claims_dir)
    out = {}
    tdir = claims_dir / "tables"
    if not tdir.exists():
        return out
    for path in sorted(tdir.glob("*.yaml")):
        if path.name.endswith(".proposed.yaml"):
            continue
        spec = yaml.safe_load(path.read_text(encoding="utf-8"))
        name = path.stem
        problems = validate_spec(spec, claims_dir, name)
        if problems:
            raise SystemExit("table spec %s invalid:\n  %s"
                             % (path, "\n  ".join(problems)))
        spec["_name"] = name
        spec["_digest"] = spec_digest(spec)
        out[name] = spec
    return out


def impact_report(claims_dir, name):
    """M5: what a spec change touches. Compares the CURRENT spec against
    every table claim extracted under it (spec_name/spec_digest stamps).
    Orphans are reported, never deleted - a human rules them."""
    from engine.research import load_registry
    specs = load_table_specs(claims_dir)
    if name not in specs:
        raise SystemExit("no confirmed spec named %r in %s/tables"
                         % (name, claims_dir))
    spec = specs[name]
    cur_cols = {c["key"] for c in spec["columns"]}
    registry = load_registry(claims_dir)
    lines = []
    stale = fresh = 0
    used_cols = set()
    for cid, c in sorted(registry.claims.items()):
        if getattr(c, "spec_name", None) != name:
            continue
        if c.spec_digest == spec["_digest"]:
            fresh += 1
            continue
        stale += 1
        exp = {tuple(r) for r in (spec.get("rows_expected") or [])}
        for row in c.rows:
            if exp and tuple(row.key) not in exp:
                lines.append("  %s row %s: ORPHANED row key (left "
                             "rows_expected - the row-key vocabulary "
                             "changed) - human rules, nothing auto-deleted"
                             % (cid, list(row.key)))
            row_cols = set(row.cells)
            used_cols |= row_cols
            orphans = sorted(row_cols - cur_cols)
            if orphans:
                lines.append("  %s row %s: ORPHANED attribute(s) %s "
                             "(column removed from the spec) - human rules, "
                             "nothing auto-deleted" % (cid, row.key, orphans))
    new_cols = sorted(cur_cols - used_cols) if stale else []
    stale_entities = sorted({tuple(r.key)[0]
                             for cid, c in registry.claims.items()
                             if getattr(c, "spec_name", None) == name
                             and c.spec_digest != spec["_digest"]
                             for r in c.rows})
    print("spec %r digest %s: %d claim(s) current, %d stale"
          % (name, spec["_digest"], fresh, stale))
    for ln in lines:
        print(ln)
    if new_cols:
        print("  NEW column(s) with no extracted attributes yet "
              "(re-extraction backlog): %s" % new_cols)
        print("  backlog covers %d entit(ies): %s"
              % (len(stale_entities), stale_entities))
    if not stale:
        print("  no stale claims - spec unchanged since extraction")
    return 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("claims_dir")
    ap.add_argument("--impact", help="spec name for the M5 impact report")
    args = ap.parse_args()
    if args.impact:
        return impact_report(args.claims_dir, args.impact)
    specs = load_table_specs(args.claims_dir)
    if not specs:
        print("no confirmed table specs in %s/tables" % args.claims_dir)
        return 0
    for name, spec in specs.items():
        print("%s  digest=%s  rows_vocab=%s  columns=%s"
              % (name, spec["_digest"], spec["row_vocabulary"],
                 [c["key"] for c in spec["columns"]]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
