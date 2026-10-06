"""Claim drift detection (N22, CH4 design s5.3).

N11 recorded the gap: a spec does not know what a claim was worth when its
prose was written, so a later registry change re-renders the figure but
leaves sentences reasoned around the old value standing. The model layer is
not reproducible, so regenerate-and-compare is not available.

The closing move is a snapshot-vs-registry comparison:

  - write_spec appends `snapshot: {claim id: rendered value}` to the spec
    after the gates pass (this covers `claim:` declarations too, which have
    no reference to re-render and drift silently - revision_01 s12).
  - build_deck runs check_drift before rendering each page. A mismatch
    BLOCKS that page: a human re-reads the prose, then either accepts the
    drift (snapshot updated, page rebuilds with the new value) or rewrites
    the page. There is no automatic rewrite, because judging whether prose
    still holds is exactly the step no machine performs.

A registry change that touches several pages blocks each of them
independently, so the block list is the repair list.
"""

import json
import re
from typing import Dict, List, Tuple

from engine.resolve import REFERENCE, render_claim

Drift = Tuple[str, str, str]  # claim id, snapshotted, current


def _walk_strings(value):
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for k, v in value.items():
            if k == "claim" and isinstance(v, str):
                yield "{{%s}}" % v  # declared evidence counts as a citation
            else:
                yield from _walk_strings(v)
    elif isinstance(value, list):
        for v in value:
            yield from _walk_strings(v)


def cited_ids(spec: dict) -> List[str]:
    """Every claim id the spec cites: {{refs}}, claim: declarations, and
    the page-level claims list (the declared-only ids drift too)."""
    ids = [cid for cid in spec.get("claims") or []]
    for text in _walk_strings({k: v for k, v in spec.items()
                               if k not in ("snapshot", "claims")}):
        for m in REFERENCE.finditer(text):
            if m.group(1) not in ids:
                ids.append(m.group(1))
    return ids


def rendered_now(claim) -> str:
    """Canonical rendered form. Series snapshot the whole data shape: any
    cell moving is drift, and there is no single figure to compare."""
    if getattr(claim, "type", "") == "table":
        return json.dumps(
            {"columns": [c.key for c in claim.columns],
             "rows": [{"key": r.key,
                       "cells": {k: v.model_dump(exclude_none=True)
                                 for k, v in sorted(r.cells.items())}}
                      for r in claim.rows]}, sort_keys=True)
    if getattr(claim, "type", "") == "series":
        return json.dumps({"columns": list(claim.columns),
                           "rows": dict(claim.rows)}, sort_keys=True)
    if getattr(claim, "type", "") == "statement":
        return re.sub(r"\s+", " ", claim.text.strip())
    return render_claim(claim)


def snapshot(spec: dict, registry) -> Dict[str, str]:
    return {cid: rendered_now(registry.claims[cid])
            for cid in cited_ids(spec) if cid in registry.claims}


def check_drift(spec: dict, registry) -> List[Drift]:
    """(id, old, new) per cited claim whose rendered value moved since the
    spec was written. A spec with no snapshot returns [] - pre-N22 specs
    stay buildable, they just lack the protection."""
    drifts = []
    for cid, old in (spec.get("snapshot") or {}).items():
        claim = registry.claims.get(cid)
        if claim is None:
            drifts.append((cid, old, "<claim no longer in the registry>"))
            continue
        new = rendered_now(claim)
        if new != old:
            drifts.append((cid, old, new))
    return drifts
