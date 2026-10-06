#!/usr/bin/env python3
"""Demand-driven entity-attribute extraction (design_table_type s5,
owner-approved 2026-09-02). One confirmed table spec = the demand; this
module harvests attribute cells per entity from a research chapter and
writes a DRAFT table claim for human review.

    python3 engine/extract_attributes.py research/research_master.md \
        --claims qa/fixtures/claims_demo --spec competitors --chapter 6 --id c710

Validation is deterministic and runs between retries:
  - atom-in-source with entity-context confirmation (a bullet inherits
    its block's company head - the locate_source_line machinery)
  - scale labels within the declared scale (the model layer re-checks
    what pydantic will enforce anyway, so the retry loop fixes it)
  - reference cells: the claim exists, unit matches the column, and the
    claim's perimeter/text names the entity
  - typed empties: to_be_verified needs the text's own unverified
    marking near the entity; not_applicable needs an explicit absence
"""
import argparse
import json
import re
import sys
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from engine.extract import chapter_sections, load_chapters  # noqa: E402
from engine.llm import load_api_key, load_profile, parse_json_response, _post  # noqa: E402
from engine.research import load_registry  # noqa: E402
from engine.table_spec import load_table_specs  # noqa: E402
from schemas.models import TableClaim  # noqa: E402


def _context_of(lines, idx):
    for k in range(idx, -1, -1):
        ls = lines[k].strip()
        if ls.startswith("#"):
            break
        if (ls.startswith("**") and not ls.startswith("- ")) or ls.startswith("| "):
            return lines[k]
    return ""


def _entity_lines(body, entity):
    """Indices of body lines whose own text or block context names the
    entity (prefix-stem match, the shared locator convention)."""
    lines = body.splitlines()
    stem = entity[:5]
    out = []
    for i, l in enumerate(lines):
        if stem in (l + " " + _context_of(lines, i)):
            out.append(i)
    return out, lines


def _entity_boundary_flag(evidence, entity):
    """The Stena Metal International case (owner rule 2026-09-02): when the
    evidence's subject is a LONGER entity name extending the row's (a
    group arm, a parent, a sister), the fact belongs to that entity, not
    the row. Returns the longer name, or None. Deterministic and narrow:
    row-stem followed by further capitalised words, or an explicit
    group-of marker."""
    import re as _re
    stem = entity.split()[0]
    m = _re.search(r"\b(%s(?:\s+[A-Z][A-Za-z]+)+)" % _re.escape(stem),
                   evidence)
    if m and m.group(1).strip() != entity:
        return m.group(1).strip()
    if _re.search(r"\bthe group's\b|\bgroup level\b|\bparent\b",
                  evidence, _re.I):
        return "a group-level subject"
    return None


# Hard/soft boundary split (owner ruling 2026-09-02, second round).
# HARD - value and scale cells: the boundary above BLOCKS; a subject
# mismatch is a wrong value, never mergeable. SOFT - prose cells:
# mentioning a parent/sister/subsidiary is legitimate (the related
# entity can be part of the row subject's model), but the sentence must
# NAME the relationship, so a reader cannot take the fact for the row
# subject's own. The soft check demands attribution instead of blocking
# the mention - blocking legitimate prose would be a false positive, and
# false positives teach people to distrust and bypass the mechanism.
_REL_MARKERS = re.compile(
    r"\b(parent|sister|subsidiar\w*|group|arm|division|owned by|"
    r"part of|holding)\b", re.I)


def _prose_attribution_problems(text, entity, where):
    problems = []
    for sent in re.split(r"(?<=[.;:])\s+", text or ""):
        longer = _entity_boundary_flag(sent, entity)
        if longer and not _REL_MARKERS.search(sent):
            problems.append(
                "%s: prose names %r without stating its relationship to "
                "the row's %r - say whether it is the parent, a sister or "
                "a subsidiary (soft boundary: the mention is legitimate, "
                "the missing attribution is not)" % (where, longer, entity))
    return problems


def check_cells(result, spec, body, registry):
    problems = []
    cols = {c["key"]: c for c in spec["columns"]}
    expected = [tuple(r) for r in spec.get("rows_expected") or []]
    got = [tuple(r.get("key") or []) for r in result.get("rows") or []]
    if expected and sorted(got) != sorted(expected):
        problems.append("rows must be exactly the expected entities; "
                        "missing %s, extra %s"
                        % (sorted(set(expected) - set(got)),
                           sorted(set(got) - set(expected))))
    for row in result.get("rows") or []:
        entity = (row.get("key") or ["?"])[0]
        ent_idx, lines = _entity_lines(body, entity)
        ent_text = "\n".join(lines[i] for i in ent_idx)
        for ck, cell in (row.get("cells") or {}).items():
            col = cols.get(ck)
            where = "%s.%s" % (entity, ck)
            if col is None:
                problems.append("%s: unknown column" % where)
                continue
            kind = cell.get("kind")
            if kind not in (col.get("value_structures_allowed") or []):
                problems.append("%s: kind %r not allowed (column allows %s)"
                                % (where, kind, col["value_structures_allowed"]))
                continue
            if kind == "prose":
                problems.extend(_prose_attribution_problems(
                    cell.get("text", ""), entity, where))
            if kind == "set":
                for m in cell.get("members") or []:
                    if m not in ent_text:
                        problems.append(
                            "%s: member %r not verbatim in %s's own lines "
                            "(atom-in-source with entity context)"
                            % (where, m, entity))
            if kind == "atom_categorical":
                if cell.get("label") not in (col.get("scale") or []):
                    problems.append("%s: label %r outside scale %s"
                                    % (where, cell.get("label"), col.get("scale")))
                # multi-value rule (owner 2026-09-02, the L507 must-catch):
                # when the entity's own lines announce multiplicity, an
                # atom silently picks one - demand a set
                if "set" in (col.get("value_structures_allowed") or []) \
                        and re.search(r"runs all|all three|both modes|"
                                      r"all modes", ent_text, re.I):
                    problems.append(
                        "%s: the text announces multiple values ('runs "
                        "all'/'all three'/'both') but the cell is a single "
                        "atom - give a set of the confirmable labels"
                        % where)
            if kind in ("atom_categorical", "set") and col.get("domain") == "scale":
                if kind == "set":
                    off = sorted(set(cell.get("members") or [])
                                 - set(col.get("scale") or []))
                    if off:
                        problems.append("%s: set member(s) %s outside scale"
                                        % (where, off))
                # categorical evidence rule (owner 2026-09-02): scale cells
                # carry an 'evidence' verbatim quote so the origin line is
                # machine-verifiable - labels are scale words, not source
                # words, so the quote is the traceability carrier
                ev = cell.get("evidence")
                if not ev:
                    problems.append(
                        "%s: scale-domain cell needs an 'evidence' verbatim "
                        "quote from the entity's own lines" % where)
                elif ev not in ent_text:
                    problems.append(
                        "%s: evidence quote not found verbatim in %s's own "
                        "lines" % (where, entity))
                elif _entity_boundary_flag(ev, entity):
                    problems.append(
                        "%s: evidence names %r - a LONGER entity than the "
                        "row's %r (parent/sister/subsidiary boundary, owner "
                        "rule 2026-09-02): extraction never merges across "
                        "entity boundaries; leave the cell empty and state "
                        "the relationship as a reviewer's-call candidate in "
                        "notes" % (where, _entity_boundary_flag(ev, entity),
                                   entity))
            if kind == "reference":
                target = registry.claims.get(cell.get("ref"))
                if target is None:
                    problems.append("%s: reference %r does not exist"
                                    % (where, cell.get("ref")))
                else:
                    tunit = getattr(target, "unit", None)
                    if col["domain"] == "unit" and (
                            tunit is None or tunit.value != col["unit"]):
                        problems.append(
                            "%s: %s carries unit %s, column wants %s"
                            % (where, cell.get("ref"),
                               getattr(tunit, "value", None), col["unit"]))
                    hay = ((target.text or "") + " "
                           + (getattr(target, "perimeter", "") or "")
                           + " " + (getattr(target, "scope", "") or ""))
                    if entity[:5] not in hay:
                        problems.append(
                            "%s: referenced claim %s does not name the "
                            "entity" % (where, cell.get("ref")))
            if kind == "empty":
                reason = cell.get("reason")
                if reason == "to_be_verified" and not re.search(
                        r"NOT VERIFIED|verify before|tbv", ent_text, re.I):
                    problems.append(
                        "%s: to_be_verified needs the text's own unverified "
                        "marking near the entity" % where)
                if reason == "not_applicable" and not re.search(
                        r"\bn/a\b|\bno \w+|does not|nothing", ent_text, re.I):
                    problems.append(
                        "%s: not_applicable needs an explicit absence in "
                        "the entity's own lines" % where)
            if kind == "prose":
                from engine.resolve import unreferenced_numbers
                if unreferenced_numbers(cell.get("text") or ""):
                    problems.append(
                        "%s: prose cell carries typed figures - numbers "
                        "belong to reference cells" % where)
    return problems


def stamp_origins(result, body, base_line):
    lines = body.splitlines()
    for row in result.get("rows") or []:
        entity = (row.get("key") or ["?"])[0]
        ent_idx, _ = _entity_lines(body, entity)
        for ck, cell in (row.get("cells") or {}).items():
            ev = cell.pop("evidence", None)
            if ev:
                # categorical/set on scale domains: the verbatim evidence
                # quote (verified in check_cells) locates the line
                for i in ent_idx:
                    if ev in lines[i]:
                        cell["origin_line"] = base_line + i
                        break
                continue
            atoms = []
            if cell.get("kind") == "set":
                atoms = cell.get("members") or []
            elif cell.get("kind") == "prose":
                continue
            for i in ent_idx:
                if any(a in lines[i] for a in atoms):
                    cell["origin_line"] = base_line + i
                    break


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("research")
    ap.add_argument("--claims", required=True)
    ap.add_argument("--spec", required=True)
    ap.add_argument("--chapter", type=int, required=True)
    ap.add_argument("--id", required=True, help="claim id for the draft table")
    ap.add_argument("--columns", default=None,
                    help="comma-separated column keys: targeted backfill "
                         "harvests ONLY these (s41 appendix 2: reviewed "
                         "cells are immovable; a full re-run re-rolls them)")
    ap.add_argument("--profiles", default="config/profiles.yaml")
    ap.add_argument("-o", "--out", default=None)
    args = ap.parse_args()

    specs = load_table_specs(args.claims)
    if args.spec not in specs:
        raise SystemExit("no confirmed spec %r (M4: confirm the spec first)"
                         % args.spec)
    spec = specs[args.spec]
    registry = load_registry(args.claims)

    # Mechanism-level immutability (owner order 2026-09-02): once the
    # registry holds a reviewed claim for this spec, full-table extraction
    # is REFUSED - the 17-cell re-roll incident is why. Targeted runs may
    # only address columns that are absent or entirely empty in the
    # reviewed claim.
    existing = [c for c in registry.claims.values()
                if getattr(c, "spec_name", None) == spec["_name"]]
    only = [c.strip() for c in args.columns.split(",")] if args.columns else None
    if existing and only is None:
        raise SystemExit(
            "registry already holds a reviewed claim for spec %r (%s) - "
            "full re-extraction would re-roll reviewed cells. Run with "
            "--columns <new columns> for a targeted backfill."
            % (spec["_name"], ", ".join(c.id for c in existing)))
    if existing and only:
        touched = {}
        for c in existing:
            for row in c.rows:
                for ck, cell in row.cells.items():
                    if ck in only and cell.kind != "empty":
                        touched.setdefault(ck, []).append(row.key[0])
        if touched:
            raise SystemExit(
                "refusing --columns %s: reviewed non-empty cells exist "
                "there (%s) - reviewed cells are immovable; change the "
                "spec/claim through review, not re-extraction"
                % (sorted(touched), touched))
    if only:
        bad = sorted(set(only) - {c["key"] for c in spec["columns"]})
        if bad:
            raise SystemExit("--columns %s not in spec" % bad)
        spec = dict(spec)
        spec["columns"] = [c for c in spec["columns"] if c["key"] in only]

    sections = chapter_sections(args.research, args.chapter)
    body = "\n".join(b for _, b, _ in sections)
    base_line = sections[0][2]

    # compact entity-relevant claim index for reference columns
    ents = [r[0] for r in spec.get("rows_expected") or []]
    idx_rows = []
    for cid, c in sorted(registry.claims.items()):
        hay = ((c.text or "") + " " + (getattr(c, "perimeter", "") or "")
               + " " + (getattr(c, "scope", "") or ""))
        if any(e[:5] in hay for e in ents) and getattr(c, "unit", None):
            idx_rows.append("%s [%s %s %s] %s" % (
                cid, c.type, c.tier.value, c.unit.value, c.text[:70]))

    profile = load_profile("attribute_extractor", args.profiles)
    api_key = load_api_key()
    payload = {
        "section_body": body,
        "entities": [list(r) for r in spec.get("rows_expected") or []],
        "columns": [{k: v for k, v in c.items()
                     if k in ("key", "domain", "scale", "unit",
                              "value_structures_allowed", "label")}
                    for c in spec["columns"]],
        "claim_index": idx_rows,
    }
    messages = [{"role": "user", "content": json.dumps(payload, ensure_ascii=False)}]
    result, problems = None, ["no attempt"]
    for attempt in range(1, profile.max_retries + 1):
        text = _post(profile, profile.system_prompt(), messages, api_key,
                     timeout=600)
        try:
            result = parse_json_response(text)
            problems = check_cells(result, spec, body, registry)
        except Exception as exc:
            problems = [str(exc)]
        if not problems:
            break
        print("   attempt %d: %d problem(s)" % (attempt, len(problems)))
        for pr in problems[:8]:
            print("     - %s" % pr)
        messages.append({"role": "assistant", "content": text})
        messages.append({"role": "user", "content":
                         "Problems:\n- " + "\n- ".join(problems)
                         + "\nReturn the corrected JSON only."})
    if problems:
        raise SystemExit("attribute extraction failed:\n- " + "\n- ".join(problems))

    stamp_origins(result, body, base_line)
    draft = {
        "id": args.id, "type": "table",
        "text": "%s board (attribute extraction against spec %s)"
                % (args.spec, args.spec),
        "tier": "UNKNOWN",
        "perimeter": "Entities and attributes per table spec %s, chapter %d"
                     % (args.spec, args.chapter),
        "caveats": "DRAFT from demand-driven attribute extraction "
                   "(2026-09-02); human review pending. Harvested cells "
                   "carry origin lines; reference cells carry their "
                   "targets' own tier/basis.",
        "source": None,
        "row_vocabulary": spec["row_vocabulary"],
        "row_arity": spec.get("row_arity", 1),
        "columns": spec["columns"],
        "rows": result["rows"],
        "spec_name": spec["_name"],
        "spec_digest": spec["_digest"],
    }
    TableClaim(**{k: v for k, v in draft.items()})  # shape check now
    out = Path(args.out or ("build/extract/tables/%s.table.draft.yaml" % args.spec))
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(yaml.safe_dump({"draft": draft}, sort_keys=False,
                                  allow_unicode=True, width=78),
                   encoding="utf-8")
    filled = sum(1 for r in result["rows"] for c in (r.get("cells") or {}).values()
                 if c.get("kind") != "empty")
    total = len(result["rows"]) * len(spec["columns"])
    print("wrote %s: %d/%d cells non-empty" % (out, filled, total))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
