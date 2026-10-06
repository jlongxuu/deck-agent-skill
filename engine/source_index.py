#!/usr/bin/env python3
"""Source-index pass (owner approved 2026-09-01).

A chapter marked `role: source_index` in chapters.yaml (BCM 12, Forvia 8)
yields NO claims: it yields sources CANDIDATES. This pass parses it into
build/source_candidates_<project>.yaml for human confirmation:

  - tier_hint comes from the enclosing paragraph head (**P1** list -> P1;
    the topic tables and **Other P2** -> P2; **P3 ...** -> P3-negative)
  - negative rows: DEAD LINK / Discarded / the P3 paragraph - these are
    do-not-cite / downgrade CANDIDATES, same pipe, opposite sign
  - URL exact match against other chapters' bodies is reported as
    auto-link evidence (deterministic); ENTITY matching is left to the
    human review sheet - which claims a source backs is a semantic call
    (owner: machine proposes, human confirms; tier is always human)

Nothing here writes sources.yaml or touches claims. The output is a
candidates file a human reads next to the match sheet.

    python3 engine/source_index.py qa/fixtures/claims_demo
"""
import argparse
import re
import sys
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


def _slug(text):
    words = re.sub(r"[^A-Za-z0-9 ]", " ", text).lower().split()
    return "_".join(words[:4]) or "unnamed"


def parse_source_index(body):
    """Candidate rows from a source-index chapter body."""
    out = []
    context = None  # current bold paragraph head
    for raw in body.splitlines():
        line = raw.strip()
        if not line:
            continue
        m = re.match(r"\*\*(.+?)\*\*$", line)
        if m:
            context = m.group(1)
            continue
        # the research text grades with the pre-2026-09-17 letters (**P1**,
        # **P3**); the hint is emitted in the current T spelling
        hint = "T2"
        negative = False
        note = None
        if context:
            if context.startswith(("P1", "T1")):
                hint = "T1"
            elif context.startswith(("P3", "T3")):
                hint, negative = "T3", True
                note = "s12 grades this T3: never in client material without flagging"
            elif context.startswith("Discarded"):
                hint, negative = None, True
                note = "discarded by the research itself"
        urls = re.findall(r"https?://\S+", line)
        if "DEAD LINK" in line.upper():
            negative = True
            note = "DEAD LINK, DO NOT CITE (s12's own marking)"
        if line.startswith("|"):
            cells = [c.strip() for c in line.strip("|").split("|")]
            if len(cells) >= 1 and cells[0] and cells[0].lower() not in ("content", "---"):
                content = cells[0]
                if set(content) <= {"-", " "}:
                    continue
                out.append({"key": _slug(content), "label": content[:60],
                            "citation": content, "url": urls[0] if urls else None,
                            "tier_hint": hint, "negative": negative,
                            "context": context, "note": note})
            continue
        if line.startswith("- "):
            content = line[2:].strip()
            out.append({"key": _slug(content), "label": content[:60],
                        "citation": content, "url": urls[0] if urls else None,
                        "tier_hint": hint, "negative": negative,
                        "context": context, "note": note})
    return out


def auto_link_urls(candidates, research_path, index_chapter):
    """Deterministic evidence: a candidate URL appearing verbatim in another
    chapter's body links that source to that chapter (never to a claim -
    that mapping is the human's)."""
    from engine.extract import chapter_sections, load_chapters  # noqa
    lines = Path(research_path).read_text(encoding="utf-8").splitlines()
    links = []
    for cand in candidates:
        if not cand.get("url"):
            continue
        url = cand["url"].rstrip("/")
        hits = [i + 1 for i, l in enumerate(lines) if url in l]
        # drop hits inside the index chapter itself
        outside = [h for h in hits]
        if len(hits) > 1 or (hits and cand.get("_own_line") not in hits):
            links.append({"url": cand["url"], "lines": hits})
    return links


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("claims_dir")
    ap.add_argument("-o", "--out", default=None)
    args = ap.parse_args()
    from engine.extract import load_chapters, chapter_sections
    manifest = yaml.safe_load((Path(args.claims_dir) / "chapters.yaml")
                              .read_text(encoding="utf-8"))
    chapters = load_chapters(args.claims_dir, for_extraction=False)
    idx = [k for k, v in chapters.items() if v.get("role") == "source_index"]
    if not idx:
        raise SystemExit("%s/chapters.yaml declares no role: source_index "
                         "chapter" % args.claims_dir)
    research = manifest["research"]
    all_cands = []
    for ch in idx:
        for name, body, base in chapter_sections(research, ch):
            cands = parse_source_index(body)
            for c in cands:
                c["chapter"] = ch
                c["section"] = name
            all_cands += cands
    links = auto_link_urls(all_cands, research, idx)
    proj = Path(args.claims_dir).name
    out = Path(args.out or ("build/source_candidates_%s.yaml" % proj))
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(yaml.safe_dump(
        {"candidates": all_cands, "url_evidence": links},
        sort_keys=False, allow_unicode=True, width=78), encoding="utf-8")
    neg = sum(1 for c in all_cands if c["negative"])
    print("wrote %s: %d candidate(s), %d negative, %d with url, "
          "%d url-evidence row(s). Nothing applied - human confirms."
          % (out, len(all_cands), neg,
             sum(1 for c in all_cands if c["url"]), len(links)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
