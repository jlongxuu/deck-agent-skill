#!/usr/bin/env python3
"""Internal-process language gate on the FINAL file (owner hard rule,
mechanized 2026-09-04 the title-carries-status way after the rule lived
as speech while "footprint sources registered per company in the claim
registry" shipped on the competitor board).

Scans EVERY visible text run on the page - table cells included - against
config/internal_language.yaml (phrases: literal case-insensitive;
patterns: regex). The page talks to the reader; the pipeline's words
about itself (claim registry, provenance, tiers, extraction) never
belong there, on any audience.

    python3 qa/qa_language.py final.pptx [--config config/internal_language.yaml]
"""
import argparse
import re
import sys
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from pptx import Presentation


def _texts(prs):
    for sl in prs.slides:
        for sh in sl.shapes:
            if getattr(sh, "has_table", False) and sh.has_table:
                tbl = sh.table
                for r in range(len(tbl.rows)):
                    for c in range(len(tbl.columns)):
                        cell = tbl.cell(r, c)
                        if not cell.is_spanned and cell.text_frame.text.strip():
                            yield ("%s!r%dc%d" % (sh.name, r, c),
                                   cell.text_frame.text)
            elif getattr(sh, "has_text_frame", False):
                t = sh.text_frame.text
                if t.replace("​", "").strip():
                    yield (sh.name, t)


def check_internal_language(final, config_path="config/internal_language.yaml"):
    cfg = yaml.safe_load(Path(config_path).read_text(encoding="utf-8")) or {}
    phrases = [p.lower() for p in cfg.get("phrases") or []]
    patterns = [re.compile(p, re.I) for p in cfg.get("patterns") or []]
    if not phrases and not patterns:
        return (["vocabulary config %s is empty - nothing checked (s27)"
                 % config_path], 0)
    prs = Presentation(str(final))
    problems, checked = [], 0
    for label, text in _texts(prs):
        checked += 1
        low = text.lower()
        for ph in phrases:
            if ph in low:
                problems.append("%s: internal-process language %r in %r"
                                % (label, ph, text[:70]))
        for pat in patterns:
            m = pat.search(text)
            if m:
                problems.append("%s: internal-process pattern %r in %r"
                                % (label, m.group(0), text[:70]))
    if checked == 0:
        problems.append("zero text runs on the page - nothing checked (s27)")
    return problems, checked


# --- Discourse-mode check (owner finding #2, 2026-09-07) --------------------
# The three leaks ("need verification", "date whichever figure is printed",
# 'Careful wording required: not "..."') were analyst-directives, invisible
# to any vocabulary list. This judges the SPEECH ACT, not the words: in
# footnote-role shapes (reader-facing caveat space), sentences that instruct
# the writer are flagged. Scoped to footnotes because body text on approach
# pages is deliberately imperative (workplan bullets) - page-wide it would
# mass-false-block. BLOCKING and ON by default (owner ruling 2026-09-07:
# "safety comes from the domain restriction, not from leniency" - dry run
# 3/3 true hits in footnotes, 0 false on 14 pages + 79 registry notes).
_DIRECTIVE_RES = [
    re.compile(r"\bneeds?\s+(verification|checking|review)\b", re.I),
    re.compile(r"\bto\s+be\s+(verified|checked|confirmed)\b", re.I),
    re.compile(r"\b(TBD|TODO|FIXME)\b"),
    re.compile(r"\bwording\s+(required|guidance)\b", re.I),
    re.compile(r"^\s*(date|verify|check|confirm|ensure|avoid|prefer|use|"
               r"remember|do\s+not|don't|never)\b", re.I),  # imperative opener
    re.compile(r"\bnot\s+\u201c[^\u201d]+\u201d\s*,?\s*only\s+\u201c", re.I),
    re.compile(r'\bnot\s+"[^"]+"\s*,?\s*only\s+"', re.I),  # quoted wording steer
]
_SENT_SPLIT = re.compile(r"(?<=[.!?])\s+|\n+|:\s+")  # colon too: directives hide after them ("...: date whichever")


def check_discourse_footnotes(final):
    """Flag analyst-directive sentences in footnote-role shapes."""
    prs = Presentation(str(final))
    problems, checked = [], 0
    for label, text in _texts(prs):
        if "footnote" not in label.lower():
            continue
        for sent in _SENT_SPLIT.split(text):
            sent = sent.strip().strip("\u200b")
            if not sent:
                continue
            checked += 1
            for pat in _DIRECTIVE_RES:
                if pat.search(sent):
                    problems.append(
                        "%s: analyst-directive discourse %r (pattern %s) - "
                        "footnotes speak to the reader, not the writer"
                        % (label, sent[:70], pat.pattern[:40]))
                    break
    return problems, checked


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("final")
    ap.add_argument("--config", default="config/internal_language.yaml")
    ap.add_argument("--discourse-footnotes", dest="discourse_footnotes",
                    action="store_true", default=True,
                    help="flag analyst-directive discourse in footnote "
                         "shapes (ON by default, owner ruling 2026-09-07)")
    ap.add_argument("--no-discourse-footnotes", dest="discourse_footnotes",
                    action="store_false")
    a = ap.parse_args()
    problems, checked = check_internal_language(a.final, a.config)
    if a.discourse_footnotes:
        d_problems, d_checked = check_discourse_footnotes(a.final)
        problems += d_problems
        print("  note   discourse: %d footnote sentence(s) judged" % d_checked)
    for pr in problems[:20]:
        print("  FAIL   [internal-language] %s" % pr)
    if len(problems) > 20:
        print("  FAIL   [internal-language] ... and %d more" % (len(problems) - 20))
    print("  note   internal-language: %d text block(s) scanned" % checked)
    print("  result %s" % ("FAIL" if problems else "PASS"))
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())
