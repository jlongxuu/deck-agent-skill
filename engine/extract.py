#!/usr/bin/env python3
"""Extract claims from research.md chapters into registry drafts (CH1).

Three modes, one file:

    extract   python3 engine/extract.py research_master.md --chapters 5 \
                  --claims claims -o build/extract
    review    python3 engine/extract.py research_master.md --claims claims \
                  --review build/extract/03_market.draft.yaml
    confirm   python3 engine/extract.py research_master.md --claims claims \
                  --confirm build/extract/03_market.draft.yaml

A draft NEVER reaches claims/ by itself. The flow is extract -> review
(the review.html sheet over a merged view of registry plus draft, where
orange numbers are what extraction left behind) -> the human edits the
draft file, confirming or correcting every tier and perimeter -> confirm
promotes it.

Confirm recomputes each section digest with the documented formula
(engine.research.section_digest). That is the digest refresh revision_01
section 20 defers to re-extraction time: refreshed for the sections this
run extracted, and only those - stale digests elsewhere stay stale on
purpose, because the mismatch is the needs-re-review signal.

The model drafts tier and perimeter; the human confirms them (CH1
ruling). The retry loop enforces what a model cannot be trusted to hold
on its own: every numeric value present in the section text
(value-in-source), pydantic shape via the production loader, and id
discipline. A statement whose words stray from the section is reported
as a warning for the reviewer rather than blocked, since deletion-only
trimming is not machine-checkable.
"""

import argparse
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from engine.llm import LLMError, load_api_key, load_profile, parse_json_response, _post
from engine.research import load_registry, section_digest, total_in_components
from engine.review import split_markdown

def load_chapters(claims_dir, for_extraction=True):
    """The project's chapter manifest: ordinal -> {stem, prefix, skip}.

    Lives at <claims_dir>/chapters.yaml (CI3 s1): per project, hand-edited,
    diffable. M4: every row carries `skip: true|false` FILLED BY A HUMAN -
    the proposal writes null, and any null refuses extraction. The flagging
    criteria are heuristics; a pre-filled default would reduce the human
    confirmation to glancing at a default, and a correct-looking default is
    exactly the one nobody edits.
    """
    path = Path(claims_dir) / "chapters.yaml"
    if not path.exists():
        raise SystemExit(
            "%s has no chapters.yaml. Run\n"
            "  python3 engine/extract.py <research.md> --claims %s --propose\n"
            "to generate chapters.yaml.proposed, fill EVERY skip field with "
            "true or false, rename it chapters.yaml, and rerun."
            % (claims_dir, claims_dir))
    doc = yaml.safe_load(path.read_text(encoding="utf-8"))
    rows = {}
    pending = []
    for k, v in (doc.get("chapters") or {}).items():
        skip = v.get("skip", False if "skip" not in v else v["skip"])
        if for_extraction and not isinstance(skip, bool):
            pending.append(str(k))
        rows[int(k)] = {"stem": v.get("stem"), "prefix": v.get("prefix"),
                        "skip": skip if isinstance(skip, bool) else None,
                        # role: source_index (owner approved 2026-09-01) -
                        # the chapter yields no claims; engine/source_index.py
                        # reads it into sources CANDIDATES instead
                        "role": v.get("role")}
    if pending:
        raise SystemExit(
            "%s/chapters.yaml has undecided skip fields on chapter(s) %s - "
            "a human fills every one with true or false before any "
            "extraction runs (M4)" % (claims_dir, ", ".join(pending)))
    return rows


def propose_manifest(research, claims_dir):
    """Write chapters.yaml.proposed: one row per h2, skip: null everywhere.

    Flag evidence rides as comments; unflagged sections get skip: null all
    the same (M4) - the human decides every row, not only the suspicious
    ones. Existing registry prefixes are respected when a manifest already
    exists (re-proposal case)."""
    from engine.diagnose_research import flag_section
    lines = Path(research).read_text(encoding="utf-8").splitlines()
    heads = _heads(lines)
    h2 = [j for j, (_, lv, _) in enumerate(heads) if lv == 2]
    out = ["# PROPOSED chapter manifest - fill EVERY skip with true or false,",
           "# then rename to chapters.yaml. Extraction refuses to run on",
           "# any null (M4). Flag lines below each row are heuristic",
           "# evidence, not decisions.",
           "",
           "research: %s" % research,
           "addressing: ordinal",
           "chapters:"]
    for k, j in enumerate(h2, 1):
        i, _, title = heads[j]
        end_j = h2[k] if k < len(h2) else len(heads)
        end_i = heads[end_j][0] if end_j < len(heads) else len(lines)
        body = "\n".join(lines[i + 1:end_i])
        slug = re.sub(r"[^a-z0-9]+", "_",
                      re.sub(r"^\d+(\.\d+)*\.?\s*", "", title).lower()).strip("_")[:28]
        out.append("  %d: {stem: %02d_%s, prefix: c%d, skip: null}"
                   % (k, k, slug, k))
        out.append("  #   %s" % title)
        for crit in flag_section(title, body):
            out.append("  #   FLAGGED: %s" % crit)
        words = len(body.split())
        if words > 2500:
            out.append("  #   OVER 2500 WORDS (%d): split before extracting" % words)
    dest = Path(claims_dir) / "chapters.yaml.proposed"
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text("\n".join(out) + "\n", encoding="utf-8")
    print("proposal written: %s (%d chapters, every skip null - fill them "
          "all)" % (dest, len(h2)))
    return dest

NUMBER = re.compile(r"\d[\d,]*(?:\.\d+)?")


def load_direction_words(path="config/direction_words.txt"):
    """Explicit whitelist, never heuristics (owner 2026-08-31): this file
    is the auditable boundary of the signed-value relaxation."""
    down, up = set(), set()
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line.startswith("down:"):
            down.add(line.split(":", 1)[1].strip().lower())
        elif line.startswith("up:"):
            up.add(line.split(":", 1)[1].strip().lower())
    return down, up


def signed_value_check(v, strings, floats, unit, claim_text, down, up):
    """For a NEGATIVE stored value whose |v| is in the text: returns
    'ok' when exactly one down-direction is stated in the claim's own
    text; 'ambiguous' when direction words conflict or an explicit minus
    rides the digits; None when the relaxation does not apply."""
    if v >= 0:
        return None
    if not _num_in_body(abs(v), strings, floats, unit):
        return None
    words = set(re.findall(r"[a-z]+", str(claim_text).lower()))
    has_down = bool(words & down)
    has_up = bool(words & up)
    mag = abs(v) * (100 if unit == "share" else 1)
    tag = ("%d" % mag) if float(mag).is_integer() else str(mag)
    explicit_minus = ("-" + tag) in str(claim_text).replace(" ", "")         or ("minus " + tag) in str(claim_text).lower()
    if has_down and (has_up or explicit_minus):
        return "ambiguous"
    if has_down:
        return "ok"
    return None


# ---------------------------------------------------------------------------
# research.md slicing
# ---------------------------------------------------------------------------


def _heads(lines):
    return [(i, 2 if lines[i].startswith("## ") else 3,
             lines[i].lstrip("# ").strip())
            for i in range(len(lines)) if re.match(r"^#{2,3} ", lines[i])]


def chapter_sections(md_path, chapter):
    """[(section name, body text)] for the chapter-th h2, 1-based ORDINAL.

    b1: ordinal addressing replaces the N.-prefix regex, so unnumbered
    documents address the same way. On a fully numbered document such as
    BCM's the ordinal and the printed number coincide, which is what keeps
    the existing manifests valid. Sections are the h2's h3 children when it
    has any, else the whole h2 body.
    """
    lines = Path(md_path).read_text(encoding="utf-8").splitlines()
    heads = _heads(lines)
    h2 = [j for j, (_, lv, _) in enumerate(heads) if lv == 2]
    if not (1 <= chapter <= len(h2)):
        raise SystemExit("chapter ordinal %d out of range: %s has %d h2 "
                         "sections" % (chapter, md_path, len(h2)))
    start_j = h2[chapter - 1]
    end_j = h2[chapter] if chapter < len(h2) else len(heads)
    end_i = heads[end_j][0] if end_j < len(heads) else len(lines)
    subs = []
    for j in range(start_j + 1, end_j):
        i, _, title = heads[j]
        nxt = heads[j + 1][0] if j + 1 < len(heads) else len(lines)
        nxt = min(nxt, end_i)
        subs.append((title, "\n".join(lines[i + 1:nxt]), i + 2))
    if subs:
        return subs
    i, _, title = heads[start_j]
    first_child = heads[start_j + 1][0] if start_j + 1 < len(heads) else len(lines)
    return [(title, "\n".join(lines[i + 1:min(first_child, end_i)]), i + 2)]


# ---------------------------------------------------------------------------
# checks between attempts
# ---------------------------------------------------------------------------


def body_numbers(body):
    """Every number readable in the body, as strings and floats."""
    strings, floats = set(), set()
    for m in NUMBER.finditer(body):
        raw = m.group(0).replace(",", "")
        strings.add(raw)
        try:
            floats.add(float(raw))
        except ValueError:
            pass
    return strings, floats


def _num_in_body(value, strings, floats, unit=None):
    if value is None:
        return True
    try:
        v = float(value)
    except (TypeError, ValueError):
        return str(value) in strings
    if v in floats or str(value) in strings:
        return True
    # a share is stored as a fraction of a stated percentage
    if unit == "share" and round(v * 100, 6) in floats:
        return True
    # b6: EUR and unit counts store the RAW value while the text carries a
    # magnitude suffix ("EUR 650m", "21bn", "535k") - the registry precedent
    # is c102 (650000000.0 rendering as "EUR 650m"). Scaled match is limited
    # to the units that use suffixes, so 2000 never matches a bare "2".
    # every magnitude-suffixed unit family: EUR/USD (m/bn), units/sets (k/m).
    # USD was missed when the CJ2 batch landed - found by the CJ4 rerun,
    # where five monetary figures demoted to statements because the
    # expanded value failed verbatim matching.
    if unit in ("EUR", "USD", "GBP", "units", "sets"):
        for scale in (1e3, 1e6, 1e9):
            if v / scale in floats:
                return True
    return False


def check_section(result, name, body, allocated_ids, source_keys):
    """Deterministic problems with one section draft. Empty list = clean."""
    problems = []
    sec = result.get("section")
    if not isinstance(sec, dict):
        return ["output must carry a 'section' object"]
    if sec.get("name") != name:
        problems.append("section.name must be %r, got %r" % (name, sec.get("name")))
    claims = sec.get("claims")
    if not isinstance(claims, list) or not claims:
        return problems + ["section.claims must be a non-empty list"]

    got_ids = [c.get("id") for c in claims]
    want = allocated_ids[: len(got_ids)]
    if got_ids != want:
        problems.append(
            "ids must be exactly %s in order (got %s): use the allocated "
            "block, consecutively, no gaps" % (want, got_ids))

    strings, floats = body_numbers(body)
    down_words, up_words = load_direction_words()
    for c in claims:
        if c.get("type") == "series" and c.get("series_kind") not in (
                "decomposition", "comparison"):
            problems.append("%s: series_kind missing - declare "
                            "decomposition or comparison (no default)"
                            % c.get("id", "?"))
        if c.get("type") == "series" and c.get("rows"):
            tot = total_in_components(c["rows"])
            if tot:
                problems.append(
                    "%s: row %r equals the sum of the other rows - a total "
                    "never lives inside a series' rows (a stacked chart "
                    "would draw it doubled). Move the total out (separate "
                    "scalar, or leave it to the chart, F5)"
                    % (c.get("id", "?"), tot))
        cid, unit = c.get("id", "?"), c.get("unit")
        # N27 (owner approved 2026-09-01): a value the body states with a
        # one-sided qualifier must carry bound - stored bare it renders a
        # false point value (the c423 case: "more than 3 Mt" stored as 3).
        if c.get("type") == "scalar" and c.get("value") is not None:
            import re as _re
            v = float(c["value"])
            lits = {"%g" % v}
            for k in (1e3, 1e6, 1e9):
                q = v / k
                if 0.01 <= q < 10000 and round(q, 2) == q:
                    lits.add("%g" % q)
            if 0 < v < 1:
                lits.add("%g" % (v * 100))
            approx_w = r"(?:roughly|about|around|approximately|circa|~)"
            floor_w = r"(?:more than|at least|over|exceeds|above|-plus)"
            ceil_w = r"(?:up to|less than|under|below|at most)"
            for lit in lits:
                le = _re.escape(lit)
                if _re.search(approx_w + r"\s+" + le + r"(?![\d.])",
                              body, _re.I) and not c.get("approx"):
                    problems.append(
                        "%s: the body states this value as an APPROXIMATION "
                        "('roughly %s' family) but approx is not set - a "
                        "bare value renders a false precise point (N32); "
                        "set approx: true. NEVER bound=floor for an "
                        "approximation - that fabricates a 'more than'"
                        % (cid, lit))
                    break
                if _re.search(floor_w + r"\s+(?:roughly\s+)?" + le
                              + r"(?![\d.])", body, _re.I) \
                        or _re.search(le + r"-plus\b", body):
                    if c.get("bound") != "floor":
                        problems.append(
                            "%s: the body states this value with a FLOOR "
                            "qualifier ('more than %s' family) but bound is "
                            "%r - set bound: floor, or the render prints a "
                            "false point value (N27)"
                            % (cid, lit, c.get("bound")))
                    break
                if _re.search(ceil_w + r"\s+(?:roughly\s+)?" + le
                              + r"(?![\d.])", body, _re.I):
                    if c.get("bound") != "ceiling":
                        problems.append(
                            "%s: the body states this value with a CEILING "
                            "qualifier ('up to %s' family) but bound is %r "
                            "- set bound: ceiling (N27)"
                            % (cid, lit, c.get("bound")))
                    break
        from engine.research import magnitude_mismatch, p2_requires_source
        mm = magnitude_mismatch(c)
        if mm:
            problems.append(mm)
        ps = p2_requires_source(c)
        if ps:
            problems.append(ps)
        for field in ("value", "value_high"):
            if field in c and c[field] is not None and not _num_in_body(
                    c[field], strings, floats, unit):
                verdict = signed_value_check(
                    float(c[field]), strings, floats, unit,
                    c.get("text", ""), down_words, up_words)
                if verdict == "ok":
                    continue
                if verdict == "ambiguous":
                    problems.append(
                        "%s.%s=%r: AMBIGUOUS direction - the text carries "
                        "conflicting direction words or an explicit minus; "
                        "a human rules the sign, |value| matching does not "
                        "pass this through" % (cid, field, c[field]))
                    continue
                problems.append(
                    "%s.%s=%r does not appear in the section text "
                    "(value-in-source)" % (cid, field, c[field]))
        for row, cells in (c.get("rows") or {}).items():
            for v in cells:
                if not _num_in_body(v, strings, floats, unit):
                    problems.append(
                        "%s row %r cell %r not in the section text "
                        "(value-in-source)" % (cid, row, v))

    for s in result.get("new_sources") or []:
        for k in ("key", "label", "citation"):
            if not s.get(k):
                problems.append("new_sources entry missing %r: %r" % (k, s))
        if s.get("key") in source_keys:
            problems.append("new_sources key %r already exists; reuse it "
                            "instead" % s.get("key"))
    return problems


UNGRADED_MARK = "Author left this fact ungraded"


def mark_ungraded(claims):
    """Deterministic post-processing (owner, 2026-08-31): the explicit
    ungraded marker is appended by CODE whenever tier is UNKNOWN and the
    caveats do not already carry author-grade information. Prompting the
    model to emit an exact string would make the checker depend on the
    model's phrasing, which is how it under-delivered the first time
    (36 of 40 UNKNOWN claims lacked the mark, semantics present, exact
    string absent)."""
    for c in claims:
        if c.get("tier") != "UNKNOWN":
            continue
        cav = str(c.get("caveats") or "")
        if "author grade" in cav.lower() or UNGRADED_MARK in cav:
            continue
        c["caveats"] = (cav.rstrip().rstrip(".") + ". " if cav.strip() else "")             + UNGRADED_MARK
    return claims


def check_ungraded_marked(claims):
    """Gate: an UNKNOWN claim without the marker or author-grade info is a
    broken draft (hand-stripped or pre-rule)."""
    bad = []
    for c in claims:
        if c.get("tier") == "UNKNOWN":
            cav = str(c.get("caveats") or "")
            if UNGRADED_MARK not in cav and "author grade" not in cav.lower():
                bad.append(c.get("id", "?"))
    return bad


SPEC_NAME_NEXT = re.compile(
    r"\b(BMS|pack|platform|line|series|model|format|standard|class|cell|"
    r"bus|system|version|type|grade)\b", re.I)


def spec_identifier_warnings(result):
    """CJ3: a scalar whose text places the number against a product/model
    word is probably a NAME, not a quantity - and value-in-source cannot
    tell (the digits are genuinely in the text). Human confirms."""
    warnings = []
    for c in (result.get("section") or {}).get("claims", []):
        if c.get("type") != "scalar":
            continue
        text = str(c.get("text", ""))
        v = c.get("value")
        if v is None:
            continue
        for m in re.finditer(r"(?<![\w.])%s\s*[A-Za-z%%/]{0,6}\s+(\w+)"
                             % re.escape(_trim_num(v)), text):
            if SPEC_NAME_NEXT.match(m.group(1) or ""):
                warnings.append(
                    "%s: value %s sits against %r in the text - a "
                    "specification NAME is not a quantity (CJ3); confirm "
                    "this is a measurement" % (c.get("id"), v, m.group(0)))
    return warnings


def _trim_num(v):
    f = float(v)
    return str(int(f)) if f.is_integer() else str(f)


def statement_warnings(result, body):
    """Words in a statement/text that the section does not carry (reviewer aid)."""
    warnings = []
    lowered = re.sub(r"[^a-z0-9 ]", " ", body.lower())
    vocab = set(lowered.split())
    for c in (result.get("section") or {}).get("claims", []):
        words = re.sub(r"[^a-z0-9 ]", " ", str(c.get("text", "")).lower()).split()
        alien = sorted({w for w in words if len(w) > 3 and w not in vocab})
        if alien:
            warnings.append("%s text carries words not in the section: %s"
                            % (c.get("id"), ", ".join(alien[:8])))
    return warnings


def registry_validate(draft_doc, claims_dir):
    """Run the draft through the production loader beside the real registry.

    Uses load_registry on a temp dir holding the existing files plus the
    draft, so pydantic models, defaults merging and id uniqueness are the
    same code paths the build uses - the draft is valid iff the registry
    would load with it inside.
    """
    with tempfile.TemporaryDirectory() as td:
        for p in Path(claims_dir).glob("*.yaml"):
            shutil.copy(p, td)
        merge_new_sources(Path(td) / "sources.yaml", draft_doc.get("new_sources") or [])
        (Path(td) / "_draft.yaml").write_text(
            yaml.safe_dump({"sections": draft_doc["sections"]},
                           sort_keys=False, allow_unicode=True),
            encoding="utf-8")
        try:
            load_registry(td)
        except Exception as exc:  # pydantic and loader errors alike
            return [str(exc)]
    return []


# ---------------------------------------------------------------------------
# draft files
# ---------------------------------------------------------------------------


def merge_new_sources(sources_path, new_sources):
    """Append genuinely new sources to a sources.yaml, preserving its text.

    A text append is only legal onto a BLOCK-style list. An empty registry
    ships sources.yaml as `[]` (flow style), and appending block entries
    after that is invalid YAML - found live on the first Forvia extraction,
    where our own parse error was fed to the model as its problem for three
    retries. Empty or missing files are therefore REWRITTEN, not appended.
    """
    if not new_sources:
        return []
    text = sources_path.read_text(encoding="utf-8") if sources_path.exists() else ""
    existing = yaml.safe_load(text) or []
    added = [s for s in new_sources if s["key"] not in {e["key"] for e in existing}]
    if not added:
        return []
    block = "# Added by extract.py\n" + yaml.safe_dump(
        added, sort_keys=False, allow_unicode=True)
    if existing:
        sources_path.write_text(text.rstrip() + "\n\n" + block, encoding="utf-8")
    else:
        sources_path.write_text(block, encoding="utf-8")
    return added


def draft_path(out_dir, chapters, chapter):
    return Path(out_dir) / (chapters[chapter]["stem"] + ".draft.yaml")


# ---------------------------------------------------------------------------
# modes
# ---------------------------------------------------------------------------


CONVENTIONS = """The registry conventions you must follow are in your role
prompt. Existing source keys (reuse these; tier_hint is the starting
point for tier):

%s

Legal units, the complete current list: %s

Allocated claim ids for this section, in order: %s
Return JSON only."""


def run_extract(args):
    profile = load_profile("extractor", args.profiles)
    api_key = load_api_key()
    system = profile.prompt_path.read_text(encoding="utf-8")
    registry = load_registry(args.claims)
    existing_ids = set(registry.claims)
    sources = yaml.safe_load((Path(args.claims) / "sources.yaml").read_text(encoding="utf-8"))
    source_keys = {s["key"] for s in sources}
    source_table = "\n".join(
        "  %-22s %-10s %s" % (s["key"], s.get("tier_hint", "?"), s.get("label", ""))
        for s in sources)
    claim_index = "\n".join(
        "  %s: %s" % (cid, getattr(c, "text", ""))
        for cid, c in sorted(registry.claims.items()))

    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    chapters = load_chapters(args.claims)

    for chapter in args.chapters:
        if chapter not in chapters:
            raise SystemExit(
                "chapter %d not in %s/chapters.yaml; add a row (file "
                "naming and id block are human calls)" % (chapter, args.claims))
        if chapters[chapter].get("role") == "source_index":
            print("chapter %d is the source index (role: source_index) - "
                  "no claims extracted; run engine/source_index.py for the "
                  "sources pass" % chapter)
            continue
        if chapters[chapter]["skip"]:
            raise SystemExit(
                "chapter %d is marked skip: true in the manifest - flip it "
                "to false there if it should be extracted after all" % chapter)
        stem, prefix = chapters[chapter]["stem"], chapters[chapter]["prefix"]
        block = int(prefix[1:]) * 100
        taken = {i for i in existing_ids if i.startswith(prefix)}
        if taken:
            raise SystemExit(
                "id block %sxx already carries %d registry claims; "
                "re-extraction over an existing chapter needs --force and "
                "is not built yet" % (prefix, len(taken)))

        # resume: a crashed run keeps its finished sections in the draft
        path = draft_path(out_dir, chapters, chapter)
        sections_out, new_sources_out, next_id = [], [], 1
        if path.exists():
            prior = yaml.safe_load(path.read_text(encoding="utf-8"))
            sections_out = prior.get("sections", [])
            new_sources_out = prior.get("new_sources", [])
            next_id += sum(len(s["claims"]) for s in sections_out)
            print("resuming %s: %d section(s) already drafted"
                  % (path, len(sections_out)))
        done = {s["name"] for s in sections_out}
        for name, body, body_line in chapter_sections(args.research, chapter):
            if name in done:
                continue
            # allocate to the end of the chapter's id block: a fixed cap
            # truncated 6.3 at exactly 40 claims (Kuusakoski row missing)
            allocated = ["c%d" % (block + next_id + k)
                         for k in range(100 - next_id)]
            payload = {
                "section": {"name": name, "body": body},
                "registry_claims": claim_index,
                "conventions": CONVENTIONS % (
                    source_table,
                    ", ".join(u.value for u in __import__("schemas.models",
                              fromlist=["Unit"]).Unit),
                    ", ".join(allocated[:12]) + " ..."),
            }
            print("== extracting %r (ids from %s)" % (name, allocated[0]))
            messages = [{"role": "user", "content": json.dumps(payload, ensure_ascii=False)}]
            result, problems = None, ["no attempt made"]
            for attempt in range(1, profile.max_retries + 1):
                # a long section can legitimately generate for minutes
                text = _post(profile, system, messages, api_key, timeout=600)
                try:
                    result = parse_json_response(text)
                    problems = check_section(result, name, body, allocated,
                                             source_keys | {s["key"] for s in new_sources_out})
                    if not problems:
                        # the production loader IS the shape check (pydantic,
                        # defaults merge, id uniqueness) - run it per section
                        # so its errors reach the model, not just the operator
                        candidate = {
                            "sections": sections_out + [result["section"]],
                            "new_sources": new_sources_out
                            + (result.get("new_sources") or []),
                        }
                        problems = registry_validate(candidate, args.claims)
                except LLMError as exc:
                    result, problems = None, [str(exc)]
                if not problems:
                    from engine.research import locate_source_line
                    for c in result["section"].get("claims", []):
                        ln = locate_source_line(c, body, body_line)
                        c["origin"] = {"section": name, "line": ln}
                    break
                print("   attempt %d: %d problem(s)" % (attempt, len(problems)))
                for pr in problems[:6]:
                    print("     - %s" % pr)
                messages.append({"role": "assistant", "content": text})
                messages.append({"role": "user", "content":
                                 "Problems with that draft:\n- " + "\n- ".join(problems)
                                 + "\nReturn the corrected JSON only."})
            if problems:
                raise SystemExit("section %r failed after %d attempts:\n- %s"
                                 % (name, profile.max_retries, "\n- ".join(problems)))

            sec = result["section"]
            mark_ungraded(sec["claims"])
            if len(sec["claims"]) == len(allocated):
                print("   warn: section used its ENTIRE id allocation (%d) - "
                      "check the tail of the section for truncation"
                      % len(allocated))
            sec["digest"] = section_digest(body)
            sections_out.append(sec)
            new_sources_out.extend(result.get("new_sources") or [])
            next_id += len(sec["claims"])
            doc = {"sections": sections_out}
            if new_sources_out:
                doc["new_sources"] = new_sources_out
            path.write_text(yaml.safe_dump(doc, sort_keys=False,
                                           allow_unicode=True), encoding="utf-8")
            for w in statement_warnings(result, body):
                print("   warn:", w)
            for w in spec_identifier_warnings(result):
                print("   warn:", w)
            for n in result.get("notes") or []:
                print("   note:", n)

        doc = {"sections": sections_out}
        if new_sources_out:
            doc["new_sources"] = new_sources_out
        loader_problems = registry_validate(doc, args.claims)
        if loader_problems:
            raise SystemExit("draft fails the production loader:\n" +
                             "\n".join(loader_problems))
        path.write_text(yaml.safe_dump(doc, sort_keys=False, allow_unicode=True),
                        encoding="utf-8")
        n = sum(len(s["claims"]) for s in sections_out)
        print("wrote %s: %d sections, %d claims, %d new sources" %
              (path, len(sections_out), n, len(new_sources_out)))
        print("next: python3 engine/extract.py %s --claims %s --review %s"
              % (args.research, args.claims, path))


def run_digest_check(args):
    """Act-1 currency report: stale sections and unextracted chapters."""
    from engine.review import load_sections
    md = split_markdown(args.research)
    fresh = stale = 0
    for sec in load_sections(args.claims):
        body = next(("\n".join(v) for h, v in md.items() if h == sec["name"]), None)
        if body is None:
            print("  MOVED   %s (heading not found in the research file)" % sec["name"])
            stale += 1
        elif section_digest(body) == sec.get("digest"):
            fresh += 1
        else:
            print("  STALE   %s (research changed since extraction - re-review)"
                  % sec["name"])
            stale += 1
    print("digests: %d fresh, %d stale/moved" % (fresh, stale))
    chapters = load_chapters(args.claims, for_extraction=False)
    covered = {s["name"].split(".")[0] for s in load_sections(args.claims)}
    all_ch = {h.split(".")[0] for h in md if h[:1].isdigit()}
    missing = sorted(int(c) for c in all_ch - covered
                     if c.isdigit() and int(c) in chapters
                     and not chapters[int(c)]["skip"])
    if missing:
        print("chapters with no claims yet: %s  (extract: python3 "
              "engine/extract.py %s --chapters %s --claims %s)"
              % (missing, args.research,
                 ",".join(str(m) for m in missing), args.claims))


def run_review(args):
    doc = yaml.safe_load(Path(args.review).read_text(encoding="utf-8"))
    with tempfile.TemporaryDirectory() as td:
        for p in Path(args.claims).glob("*.yaml"):
            shutil.copy(p, td)
        merge_new_sources(Path(td) / "sources.yaml", doc.get("new_sources") or [])
        (Path(td) / Path(args.review).name.replace(".draft", "")).write_text(
            yaml.safe_dump({"sections": doc["sections"]}, sort_keys=False,
                           allow_unicode=True), encoding="utf-8")
        out = "build/review_extract.html"
        subprocess.run([sys.executable, "engine/review.py", args.research,
                        "--claims", td, "--out", out], check=True)
        print("review sheet over registry + draft: %s" % out)
        print("orange numbers in the drafted sections = what extraction "
              "left behind. Edit %s, then --confirm it." % args.review)


def run_confirm(args):
    src = Path(args.confirm)
    doc = yaml.safe_load(src.read_text(encoding="utf-8"))
    md = split_markdown(args.research)

    # recompute digests from the research file as it stands NOW - the
    # documented-formula refresh that belongs to this flow
    for sec in doc["sections"]:
        body = next(("\n".join(lines) for h, lines in md.items()
                     if h == sec["name"]), None)
        if body is None:
            raise SystemExit("section %r not found in %s - confirm refuses "
                             "to stamp a digest for text it cannot see"
                             % (sec["name"], args.research))
        sec["digest"] = section_digest(body)

    for sec in doc["sections"]:
        for c in sec["claims"]:
            if c.get("type") == "series" and c.get("rows"):
                tot = total_in_components(c["rows"])
                if tot:
                    raise SystemExit(
                        "%s: row %r equals the sum of the other rows - a "
                        "total never lives inside a series (it doubles a "
                        "stacked chart silently). Split it out before "
                        "confirming." % (c.get("id"), tot))
        mark_ungraded(sec["claims"])
        bad = check_ungraded_marked(sec["claims"])
        if bad:
            raise SystemExit("UNKNOWN claims without the ungraded marker "
                             "after post-processing (should be impossible - "
                             "investigate): %s" % bad)

    problems = registry_validate(doc, args.claims)
    if problems:
        raise SystemExit("draft fails the production loader:\n" + "\n".join(problems))

    target = Path(args.claims) / src.name.replace(".draft", "")
    if target.exists():
        raise SystemExit("%s already exists; re-extraction over an existing "
                         "file is not built yet" % target)
    added = merge_new_sources(Path(args.claims) / "sources.yaml",
                              doc.pop("new_sources", []))
    target.write_text(yaml.safe_dump(doc, sort_keys=False, allow_unicode=True),
                      encoding="utf-8")
    registry = load_registry(args.claims)
    print("confirmed %s (%d claims now in the registry, %d sources added)"
          % (target, len(registry.claims), len(added)))


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("research", nargs="?", help="research_master.md")
    ap.add_argument("--chapters", type=lambda s: [int(x) for x in s.split(",")],
                    help="comma separated chapter numbers, e.g. 5,6")
    ap.add_argument("--claims", required=True)
    ap.add_argument("--profiles", default="config/profiles.yaml")
    ap.add_argument("-o", "--out", default="build/extract")
    ap.add_argument("--propose", action="store_true",
                    help="write chapters.yaml.proposed for a new project "
                         "(one row per h2, every skip null - M4)")
    ap.add_argument("--digest-check", action="store_true",
                    help="report which registry sections are stale against "
                         "the research file, and which chapters carry no "
                         "claims at all")
    ap.add_argument("--review", help="draft file to view beside the registry")
    ap.add_argument("--confirm", help="draft file to promote into claims/")
    args = ap.parse_args()

    if args.propose:
        if not args.research:
            ap.error("propose needs the research file")
        return propose_manifest(args.research, args.claims)
    if args.digest_check:
        if not args.research:
            ap.error("digest-check needs the research file")
        return run_digest_check(args)
    if args.review or args.confirm:
        if not args.research:
            ap.error("review/confirm modes still need the research file as the first argument")
        return run_review(args) if args.review else run_confirm(args)
    if not args.research or not args.chapters:
        ap.error("extract mode needs research_master.md and --chapters")
    return run_extract(args)


if __name__ == "__main__":
    sys.exit(main())
