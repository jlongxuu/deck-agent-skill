#!/usr/bin/env python3
"""Storyline: deck skeleton plus claim allocation, checked, frame-locked.

Two steps by design (CH4 s4.4, approved):

  step 1  deterministic: instantiate the skeleton from config/deck_types.yaml
          plus brief.yaml. B-class pages become lines directly (repeat pages
          expand over brief lists) carrying a ROLE and its allowed argument
          shapes, not a layout (owner ruling 2026-09-09) - the layout is
          chosen at write_spec time by the architect from layout_candidates()
          below; a brief.yaml per-item layout override still wins. No
          section dividers are inserted (same ruling); A-class sections
          stay open.
  step 2  the architect (one model call per deck) allocates claims into the
          open sections: one line per page - section, layout, thesis, claims.
          Code re-checks everything checkable; the deck_critic adds warn-only
          semantic readings; a human locks the frame.

The single-page engine is untouched: an A line feeds write_spec --thesis
with --use set to the line's claims, and chart_picker re-derives the chart
inside those bounds.

    python3 engine/storyline.py --deck-type rfp_response \
        --brief build/decks/bcm_rfp/brief.yaml --claims claims \
        -o build/decks/bcm_rfp/storyline.yaml
    ... human reads the printout, edits if needed, then:
    python3 engine/storyline.py --lock build/decks/bcm_rfp/storyline.yaml
"""

import argparse
import hashlib
import json
import sys
from datetime import date
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from engine.llm import LLMError, load_api_key, load_profile, parse_json_response, _post
from engine.research import load_registry
from engine.resolve import unreferenced_numbers
from engine.style import load_style_rules
from engine.write_spec import series_shape

_THESIS_RULES = None


def _thesis_rule_hits(text):
    """Block-severity style hits on a thesis. The p07 case: the architect
    wrote 'far above' into a thesis, and every faithful filler echo of it
    died at vague-quantifier three retries later. Same detector as the
    gate, run where the sentence is BORN."""
    global _THESIS_RULES
    if _THESIS_RULES is None:
        _THESIS_RULES = load_style_rules("config/style_rules.md")
    return [h for h in _THESIS_RULES.check(text) if h.severity == "block"]

ALLOCATABLE_TIERS = {"T1", "T2"}

# board (owner-approved 2026-09-02, design_table_layout.md s1): entity
# rows judged against shared typed columns; the table IS the argument.
# Added as its own member rather than stretching parallel - a mandatory
# boilerplate parallel_rationale on every table page is exactly the
# signal dilution CJ6 exists to prevent.
RELATION_VOCAB = {"parallel", "contrast_pair", "chain", "two_plus_one", "board",
                  "ordered_member", "single_subject_profile", "reading",
                  "main_aside", "single_assertion"}


# ---------------------------------------------------------------------------
# step 1: the skeleton is a lookup
# ---------------------------------------------------------------------------


def load_deck_type(name, path="config/deck_types.yaml"):
    doc = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    if name not in doc:
        raise SystemExit("deck type %r not in %s (known: %s)"
                         % (name, path, ", ".join(sorted(doc))))
    return doc[name]


def missing_brief_fields(deck_type, brief):
    return [(f, q) for f, q in (deck_type.get("brief_fields") or {}).items()
            if not brief.get(f)]


REPEAT_LISTS = {"per_workstream": "workstreams", "per_member": "team"}


def instantiate_skeleton(deck_type, brief):
    """(fixed B pages in order, open A sections). Pure lookup, no model."""
    fixed, open_sections = [], []
    for sec in deck_type["sections"]:
        if not sec.get("required", False) and not sec.get("pages"):
            continue
        # Section dividers: the auto-insert rule (2026-08-31) was DELETED
        # 2026-09-09 (owner ruling) - the TOC row is the only agenda page.
        if sec.get("class") == "A":
            open_sections.append(sec)
            fixed.append({"section": sec["key"], "class": "A",
                          "role": "open"})  # placeholder, replaced in step 2
            continue
        for page in sec.get("pages") or []:
            repeat = page.get("repeat")
            if repeat:
                key = REPEAT_LISTS[repeat]
                items = brief.get(key) or []
                if page.get("max"):
                    items = items[: page["max"]]
                for item in items:
                    row = {k: v for k, v in page.items()
                           if k not in ("repeat", "max")}
                    row.update({"section": sec["key"], "class": page["class"],
                                "repeat_item": item})
                    # Per-item layout override lives in the BRIEF (project
                    # side), never in deck_types (generic): a repeat item
                    # given as {text, layout} swaps the page's layout
                    # (owner ruling 2026-09-07 - Stream 3 "frame, screen,
                    # narrow" is a linear process and takes process_chain;
                    # the deck-type default stays headed_columns).
                    if isinstance(item, dict):
                        row["repeat_item"] = item.get("text", "")
                        if item.get("layout"):
                            row["layout"] = item["layout"]
                    fixed.append(row)
            else:
                row = dict(page)
                row["section"] = sec["key"]
                fixed.append(row)
    return fixed, open_sections


# ---------------------------------------------------------------------------
# B-page layout: candidates from shapes, chosen at write_spec time
# ---------------------------------------------------------------------------


def load_shapes(path="config/argument_shapes.yaml"):
    return yaml.safe_load(Path(path).read_text(encoding="utf-8"))["shapes"]


def layout_candidates(allowed_shapes, deck_type, mapping_doc):
    """Owner ruling 2026-09-09: candidate set = layouts whose mapping
    `shapes` express one of the page's allowed shapes, intersected with
    the deck type's top-level allowed_layouts. A role with NO shapes (cover,
    toc - pages that argue nothing) matches layouts that declare none."""
    pool = deck_type.get("allowed_layouts") or list(mapping_doc["layouts"])
    want = set(allowed_shapes or [])
    out = []
    for name in pool:
        m = mapping_doc["layouts"].get(name) or {}
        have = set(m.get("shapes") or [])
        if (want and have & want) or (not want and not have):
            out.append(name)
    return out


def select_b_layout(page, deck_type, mapping_doc, brief,
                    profiles="config/profiles.yaml", pid=None):
    """Choose a B page's layout once its content exists (write_spec stage).
    Returns {argument_shape, layout, layout_reason, candidates}. One
    candidate: deterministic, the reason says so. Several: the architect
    role chooses (second call mode, prompts/architect.md) against the
    candidates' when_to_use / not_for and the shape definitions. None:
    a configuration error, refused by name."""
    allowed = list(page.get("allowed_shapes") or [])
    cands = layout_candidates(allowed, deck_type, mapping_doc)
    where = pid or page.get("role") or page.get("section")
    if not cands:
        raise SystemExit(
            "%s: no layout in the deck type's allowed_layouts expresses any of "
            "its allowed_shapes %s - fix config/deck_types.yaml or the mapping's "
            "shapes fields" % (where, allowed))
    if len(cands) == 1:
        return {"argument_shape": allowed[0] if allowed else None,
                "layout": cands[0], "candidates": cands,
                "layout_reason": "only candidate: the sole layout in the deck "
                                 "type's pool expressing %s" % (allowed or "no argument")}
    shapes_doc = load_shapes()
    lays = mapping_doc["layouts"]
    payload = {
        "task": "b_page_layout",
        "role": page.get("role"), "section": page.get("section"),
        "content": page.get("content"), "repeat_item": page.get("repeat_item"),
        "allowed_shapes": {k: shapes_doc.get(k) for k in allowed} or
                          "none - this page argues nothing (structural page)",
        "candidates": {n: {"when_to_use": " ".join(str(lays[n].get("when_to_use") or "").split()),
                           "not_for": lays[n].get("not_for") or [],
                           "shapes": lays[n].get("shapes") or []} for n in cands},
        "brief": brief,
    }
    profile = load_profile("architect", profiles)
    api_key = load_api_key()
    system = profile.prompt_path.read_text(encoding="utf-8")
    messages = [{"role": "user", "content": json.dumps(payload, ensure_ascii=False)}]
    result, problems = None, ["no attempt"]
    for attempt in range(1, profile.max_retries + 1):
        text = _post(profile, system, messages, api_key, timeout=300)
        try:
            result = parse_json_response(text)
        except Exception as exc:  # noqa: BLE001 - the retry loop is the correction
            problems = ["output is not the JSON object asked for: %s" % exc]
        else:
            problems = []
            if result.get("layout") not in cands:
                problems.append("layout %r is not a candidate; choose one of %s"
                                % (result.get("layout"), cands))
            if allowed and result.get("argument_shape") not in allowed:
                problems.append("argument_shape %r is not one of this page's "
                                "allowed_shapes %s" % (result.get("argument_shape"), allowed))
            if not str(result.get("layout_reason") or "").strip():
                problems.append("layout_reason is empty - one sentence against "
                                "the chosen layout's when_to_use")
        if not problems:
            return {"argument_shape": result.get("argument_shape") if allowed else None,
                    "layout": result["layout"], "candidates": cands,
                    "layout_reason": " ".join(str(result["layout_reason"]).split())}
        messages.append({"role": "assistant", "content": text})
        messages.append({"role": "user", "content":
                         "Problems:\n- " + "\n- ".join(problems)
                         + "\nReturn the corrected JSON only."})
    raise SystemExit("architect (b_page_layout) failed for %s after %d attempts:\n- %s"
                     % (where, profile.max_retries, "\n- ".join(problems)))


# ---------------------------------------------------------------------------
# step 2: the architect allocates, code re-checks
# ---------------------------------------------------------------------------


def claim_index(registry):
    """Compact one-line-per-claim index for the architect payload.

    do_not_cite claims are withheld entirely (the write_spec precedent);
    T3/UNKNOWN appear marked so the model knows what exists but may not
    allocate them.
    """
    rows = []
    if getattr(registry, "quarantined", None):
        # N30: "not seen = does not exist" is the silent form of quarantine - the
        # architect is told what it cannot see
        rows.append("NOTE: %d claim(s) with types this code version does "
                    "not know are QUARANTINED and absent from this index: %s"
                    % (len(registry.quarantined),
                       ", ".join(sorted(q["id"] for q in registry.quarantined))))
    for cid in sorted(registry.claims):
        c = registry.claims[cid]
        if getattr(c, "do_not_cite", False):
            continue
        shape = ""
        if getattr(c, "type", "") == "series":
            shape = " shape=%s cols=%s rows=%s" % (
                series_shape(c), list(c.columns), list(c.rows))
        rows.append("%s [%s %s]%s %s | perimeter: %s" % (
            cid, c.type, c.tier.value, shape, c.text, c.perimeter))
    return "\n".join(rows)


def chart_slot_counts(mapping_doc):
    return {name: sum(1 for e in (m.get("elements") or {}).values()
                      if e.get("kind") == "chart")
            for name, m in mapping_doc["layouts"].items()}


def footnote_capable(mapping_doc):
    """Layouts whose mapping binds a sources line. Ruled 2026-08-31: an
    A-class page's evidence reaches the reader through the footnote, so a
    layout with no footnote slot must not carry an A page - judged here,
    at storyline time, not at build time."""
    return {name for name, m in mapping_doc["layouts"].items()
            if "footnote" in (m.get("elements") or {})}


def check_allocation(result, open_sections, registry, mapping_doc, fresh=True,
                     table_specs=None):
    """fresh=True is the architect flow (A1 gate active); fresh=False is a
    lock recheck of a storyline that may carry adjudicated hand-set rows,
    where the parallel-exclusions requirement reports a warning-grade
    problem instead of blocking (owner A1 ruling 2026-08-31 targets the
    judgement flow, not human-ruled rows)."""
    problems = []
    pages = result.get("pages")
    if not isinstance(pages, list) or not pages:
        return ["output must carry a non-empty pages list"]
    by_key = {s["key"]: s for s in open_sections}
    charts = chart_slot_counts(mapping_doc)
    with_footnote = footnote_capable(mapping_doc)

    counts = {}
    seen_theses = {}
    for i, p in enumerate(pages):
        where = "pages[%d]" % i
        sec = by_key.get(p.get("section"))
        if sec is None:
            problems.append("%s: section %r is not an open A section"
                            % (where, p.get("section")))
            continue
        counts[sec["key"]] = counts.get(sec["key"], 0) + 1
        if p.get("layout") not in (sec.get("allowed_layouts") or []):
            problems.append("%s: layout %r not allowed in section %r"
                            % (where, p.get("layout"), sec["key"]))
        if p.get("layout") and p["layout"] not in with_footnote:
            problems.append("%s: layout %r has no footnote slot and cannot "
                            "carry an A page (ruled 2026-08-31: evidence "
                            "needs a sources line)" % (where, p.get("layout")))
        thesis = (p.get("thesis") or "").strip()
        if not thesis:
            problems.append("%s: empty thesis" % where)
        bare = unreferenced_numbers(thesis)
        if bare:
            problems.append("%s: thesis carries bare figure(s) %s - a "
                            "thesis states the idea in words, the numbers "
                            "live in the claims (number-without-claim "
                            "blocks this at build otherwise)"
                            % (where, bare))
        for h in _thesis_rule_hits(thesis):
            problems.append("%s: thesis violates house rule %s (%r) - the "
                            "filler cannot quote this thesis without dying "
                            "at the same gate" % (where, h.rule, h.matched))
        norm = " ".join(thesis.lower().split())
        if norm and norm in seen_theses:
            problems.append("%s: thesis duplicates pages[%d]"
                            % (where, seen_theses[norm]))
        seen_theses.setdefault(norm, i)

        cids = p.get("claims") or []
        n_series = 0
        n_chartable = 0
        unchartable = []
        for cid in cids:
            c = registry.claims.get(cid)
            if c is None:
                problems.append("%s: claim %r does not exist" % (where, cid))
                continue
            if getattr(c, "do_not_cite", False):
                problems.append("%s: %s is do_not_cite" % (where, cid))
            if c.tier.value not in ALLOCATABLE_TIERS:
                problems.append("%s: %s is tier %s - not allocatable to "
                                "client material" % (where, cid, c.tier.value))
            # Verification-depth gate at the allocation point (owner ruling
            # 2026-09-07, twin of the page-level gate): a research-text
            # source cannot back a client page - verify the URL in a
            # browser and upgrade the registry entry, then allocate.
            _src = registry.sources.get(c.source) if c.source else None
            if _src is not None                     and getattr(_src, "verification", None) == "research-text":
                problems.append(
                    "%s: %s cites source %r with verification: research-text "
                    "(URL never independently verified) - not allocatable to "
                    "client material until the source is verified and "
                    "upgraded" % (where, cid, c.source))
            hits_nwp = set(cids) & set(getattr(c, "never_with_page", []) or [])
            if hits_nwp:
                problems.append(
                    "%s: %s and %s share this page but %s declares "
                    "never_with_page (mixed measurement bases; owner ruling "
                    "2026-09-01) - allocate them to different pages"
                    % (where, cid, ", ".join(sorted(hits_nwp)), cid))
            if getattr(c, "type", "") == "series":
                n_series += 1
                # mirror of render.series_to_table's hard refusal (the p08
                # live case, 2026-08-31): a multi-column comparison has no
                # clustered form in the library and stacking would add the
                # columns, so it satisfies the slot COUNT and then dies at
                # render. Judged here so the architect can re-allocate.
                if getattr(c, "series_kind", None) == "comparison" \
                        and len(getattr(c, "rows", {}) or {}) > 1 \
                        and len(getattr(c, "columns", []) or []) > 1:
                    unchartable.append(cid)
                else:
                    n_chartable += 1
        lay_m = mapping_doc["layouts"].get(p.get("layout") or "", {})
        # CJ6: the architect judges the relation among the page's claims;
        # code matches it against the layout's presumption. No default -
        # the series_kind placement (a missing judgement blocks, it never
        # silently passes).
        rel = p.get("relation")
        lay_rels = lay_m.get("relations") or []
        if rel not in RELATION_VOCAB:
            problems.append(
                "%s: relation missing or unknown (%r) - judge the relation "
                "among this page's claims (one of: %s), no default"
                % (where, rel, ", ".join(sorted(RELATION_VOCAB))))
        elif rel == "parallel" and fresh:
            # A1 (owner 2026-08-31): parallel is the loosest option and the
            # judge's observed failure mode is defaulting to it (BCM round:
            # both errors were something-else judged parallel). Before
            # calling parallel the judge must explicitly rule out the two
            # relations it was wrongly chosen over, in writing. A parallel
            # without both exclusions is treated as a missing judgement.
            pr = p.get("parallel_rationale") or {}
            if not (isinstance(pr, dict)
                    and str(pr.get("not_ordered") or "").strip()
                    and str(pr.get("not_profile") or "").strip()):
                problems.append(
                    "%s: relation 'parallel' without exclusions - parallel "
                    "is the loosest call, so it must carry "
                    "parallel_rationale: {not_ordered: why the members are "
                    "not ranked, not_profile: why they are not aspects of "
                    "one subject}. Without both it is a missing judgement."
                    % where)
        if rel in RELATION_VOCAB and lay_rels and rel not in lay_rels:
            problems.append(
                "%s: judged relation %r but layout %r presumes %s - decide "
                "whether the relation call or the layout choice is wrong"
                % (where, rel, p.get("layout"), lay_rels))
        # (the ordered_sequence_member precondition check - "no sequence
        # field, refuse" - was DELETED 2026-09-09 by owner ruling, together
        # with the precondition on labeled_row_stack; no replacement.)
        # M4 (owner 2026-09-02): table-spec binding, the relation-field
        # treatment applied to tables - a page that uses a table names its
        # spec; a layout that requires one blocks without it; declared
        # columns must exist in the spec, differences reported by name.
        tref = p.get("table")
        if (lay_m.get("requires_table")) and not tref:
            problems.append(
                "%s: layout %r requires a table-spec binding (table: "
                "<spec name>) and the line carries none - the same "
                "no-default rule as relation" % (where, p.get("layout")))
        if tref is not None:
            spec = (table_specs or {}).get(tref)
            if spec is None:
                problems.append(
                    "%s: table %r is not a confirmed spec (known: %s)"
                    % (where, tref, sorted(table_specs or {})))
            else:
                want = [c["key"] for c in spec["columns"]]
                cols = p.get("table_columns")
                if cols:
                    extra = sorted(set(cols) - set(want))
                    if extra:
                        problems.append(
                            "%s: table_columns %s not in spec %r (spec has "
                            "%s) - change the page or change the spec, "
                            "never silently diverge"
                            % (where, extra, tref, want))
        need = charts.get(p.get("layout"), 0)
        if n_series < need:
            # every chart slot needs its own series: an unfed slot keeps
            # the template's placeholder data SILENTLY (s22 family), so
            # this is caught at storyline time, not discovered on a page
            problems.append("%s: layout %r carries %d chart slot(s) but "
                            "only %d series claim(s) are allocated"
                            % (where, p.get("layout"), need, n_series))
        elif n_chartable < need:
            problems.append(
                "%s: layout %r needs %d chartable series but the allocated "
                "series (%s) are multi-column comparisons that render "
                "refuses to chart (no clustered form in the library; "
                "stacking would add the columns) - pick a chartable series "
                "or a chartless layout for this thesis"
                % (where, p.get("layout"), need, ", ".join(unchartable)))
        if not cids:
            problems.append("%s: an A page with no claims is a gap entry, "
                            "not a page" % where)

    for sec in open_sections:
        n = counts.get(sec["key"], 0)
        if n < sec.get("min_pages", 1) or n > sec.get("max_pages", 99):
            problems.append("section %r has %d page(s), budget is %d-%d"
                            % (sec["key"], n, sec.get("min_pages", 1),
                               sec.get("max_pages", 99)))

    # route, never drop: every allocatable claim is on a page or in unused
    allocatable_all = {cid for cid, c in registry.claims.items()
                       if not getattr(c, "do_not_cite", False)
                       and c.tier.value in ALLOCATABLE_TIERS}
    if not allocatable_all:
        problems.append("the registry carries ZERO allocatable claims "
                        "(T1/T2, citable) - every downstream check would "
                        "pass vacuously, so this fails here")
    allocated = {cid for p in pages for cid in (p.get("claims") or [])}
    unused = {u.get("id") for u in (result.get("unused") or [])}
    dropped = allocatable_all - allocated - unused
    if dropped:
        problems.append("claims neither allocated nor in unused (route, "
                        "never drop): %s" % ", ".join(sorted(dropped)))
    return problems


def run_architect(brief, deck_type_name, open_sections, registry,
                  mapping_doc, profiles="config/profiles.yaml",
                  claims_dir=None):
    # claims_dir threads to check_allocation's table-spec validation
    # (M4); it was referenced as a bare `args.claims` when the table
    # binding landed and the path never executed until the first
    # storyline run after data_table (latent-branch class, 2026-09-04)
    profile = load_profile("architect", profiles)
    api_key = load_api_key()
    system = profile.prompt_path.read_text(encoding="utf-8")
    sections_desc = []
    for s in open_sections:
        lay = {name: (mapping_doc["layouts"][name].get("when_to_use") or "").strip()
               for name in s.get("allowed_layouts") or []}
        sections_desc.append({"key": s["key"], "min_pages": s.get("min_pages", 1),
                              "max_pages": s.get("max_pages", 99),
                              "allowed_layouts": lay})
    payload = {
        "deck_type": deck_type_name,
        "client": brief.get("client"),
        "goal": brief.get("goal"),
        "open_sections": sections_desc,
        "claim_index": claim_index(registry),
    }
    messages = [{"role": "user", "content": json.dumps(payload, ensure_ascii=False)}]
    result, problems = None, ["no attempt"]
    for attempt in range(1, profile.max_retries + 1):
        text = _post(profile, system, messages, api_key, timeout=600)
        try:
            result = parse_json_response(text)
            from engine.table_spec import load_table_specs as _lts
            problems = check_allocation(result, open_sections, registry,
                                        mapping_doc,
                                        table_specs=_lts(claims_dir) if claims_dir
                        else {})
        except LLMError as exc:
            result, problems = None, [str(exc)]
        if not problems:
            return result
        print("   architect attempt %d: %d problem(s)" % (attempt, len(problems)))
        for pr in problems:
            print("     - %s" % pr)
        messages.append({"role": "assistant", "content": text})
        messages.append({"role": "user", "content":
                         "Problems:\n- " + "\n- ".join(problems)
                         + "\nReturn the corrected JSON only."})
    raise SystemExit("architect failed after %d attempts:\n- %s"
                     % (profile.max_retries, "\n- ".join(problems)))


# ---------------------------------------------------------------------------
# assembly, deterministic cross-page checks, critic, lock
# ---------------------------------------------------------------------------


def assemble(fixed, allocation):
    """Replace each open A placeholder with that section's allocated pages."""
    pages, by_section = [], {}
    for p in allocation["pages"]:
        by_section.setdefault(p["section"], []).append(p)
    for row in fixed:
        if row.get("role") == "open":
            for p in by_section.get(row["section"], []):
                row = {"section": p["section"], "class": "A",
                       "layout": p["layout"], "thesis": p["thesis"],
                       "claims": list(p.get("claims") or []),
                       "why_here": p.get("why_here", "")}
                # judgement fields ride along - dropping them here made a
                # storyline that the LOCK recheck would refuse (found live
                # on the BCM checks round: architect judged relations,
                # assemble lost them)
                for k in ("relation", "sequence", "parallel_rationale",
                          "table", "table_columns", "layout_reason"):
                    if p.get(k) is not None:
                        row[k] = p[k]
                pages.append(row)
        else:
            pages.append(dict(row))
    for i, p in enumerate(pages, 1):
        p["no"] = i
    return pages


def cross_page_warnings(pages, mapping_doc=None):
    warnings = []
    for p in pages:
        lay = (mapping_doc or {}).get("layouts", {}).get(p.get("layout") or "", {})
        if lay.get("select_warning"):
            warnings.append("page %s (%s): %s"
                            % (p.get("no"), p.get("layout"),
                               " ".join(str(lay["select_warning"]).split())))
    seen_series = {}
    for p in pages:
        for cid in p.get("claims") or []:
            seen_series.setdefault(cid, []).append(p["no"])
    for cid, nos in seen_series.items():
        if len(nos) > 1:
            warnings.append("claim %s appears on pages %s - legitimate for "
                            "citations, a smell for charts" % (cid, nos))
    # deck-level layout diversity (owner, 2026-08-31): adjacent same-layout
    # pages warn with the run length; a layout holding more than half of a
    # section's content pages warns too. Warn, never block - deliberate
    # parallel structures exist, but the frame-locker must SEE them.
    def _pack(lay):
        return bool((mapping_doc or {}).get("layouts", {})
                    .get(lay or "", {}).get("pack"))
    run_layout, run_start = None, 0
    for i, p in enumerate(pages):
        lay = p.get("layout")
        if lay == run_layout and lay != "tc_agenda_object":
            if i == run_start + 1:
                pass  # report once per run, at its end
        else:
            if run_layout and run_layout != "tc_agenda_object" \
                    and not _pack(run_layout) and i - run_start >= 2:
                warnings.append("pages %d-%d run the same layout %r "
                                "(length %d)" % (pages[run_start]["no"],
                                pages[i - 1]["no"], run_layout, i - run_start))
            run_layout, run_start = lay, i
    if run_layout and run_layout != "tc_agenda_object" \
            and not _pack(run_layout) and len(pages) - run_start >= 2:
        warnings.append("pages %d-%d run the same layout %r (length %d)"
                        % (pages[run_start]["no"], pages[-1]["no"],
                           run_layout, len(pages) - run_start))
    # Owner ruling 2026-08-31 (BCM checks round): a layout serving BOTH
    # A pages (findings) and B pages (method/plan) blurs the one visual
    # cue a reader has for telling the two apart. Warn, never block -
    # the library is small and sharing may be the right call, but the
    # frame-locker must see it.
    by_class = {}
    for p in pages:
        lay, cls = p.get("layout"), p.get("class")
        if lay and lay != "tc_agenda_object" and cls in ("A", "B"):
            by_class.setdefault(lay, set()).add(cls)
    for lay in sorted(by_class):
        if by_class[lay] == {"A", "B"}:
            warnings.append(
                "layout %r carries both A and B pages - page-class boundary unclear: the "
                "reader cannot tell a finding from a plan by the page's "
                "look" % lay)
    from collections import Counter as _C
    by_sec = {}
    for p in pages:
        if p.get("layout") and p.get("layout") != "tc_agenda_object":
            by_sec.setdefault(p.get("section"), []).append(p["layout"])
    for sec, lays in by_sec.items():
        if len(lays) >= 2:
            lay, n = _C(lays).most_common(1)[0]
            if _pack(lay):
                continue
            if n * 2 > len(lays):
                warnings.append("section %r: %d of %d content pages use "
                                "%r" % (sec, n, len(lays), lay))
    return warnings


def run_critic(pages, brief, profiles="config/profiles.yaml"):
    """Warn-only. A critic failure must never block the run."""
    try:
        profile = load_profile("deck_critic", profiles)
        api_key = load_api_key()
        table = "\n".join(
            "%2d | %-12s | %s | %-28s | %s | %s" % (
                p["no"], p["section"], p["class"], p.get("layout", ""),
                p.get("thesis", p.get("content", "")),
                ",".join(p.get("claims") or []))
            for p in pages)
        text = _post(profile, profile.prompt_path.read_text(encoding="utf-8"),
                     [{"role": "user", "content": json.dumps(
                         {"goal": brief.get("goal"), "table": table},
                         ensure_ascii=False)}], api_key, timeout=300)
        return [w for w in parse_json_response(text).get("warnings", [])]
    except Exception as exc:  # noqa: BLE001 - warn-only by contract
        return [{"kind": "critic-unavailable", "note": str(exc), "pages": []}]


def deck_shape_findings(pages, mapping_doc):
    """A-table batch 1 (owner 2026-08-31): counting preconditions that sat
    in when_to_use prose with no consumer. Returns (problems, warnings)."""
    problems, warnings = [], []
    gantts = [p["no"] for p in pages if p.get("layout") == "gantt_timeline"]
    if len(gantts) > 1:
        problems.append("gantt_timeline appears on pages %s - its "
                        "when_to_use says exactly ONE per proposal" % gantts)
    agendas = [p for p in pages if p.get("layout") == "tc_agenda_object"]
    if agendas and len(pages) < 10:
        warnings.append("tc_agenda_object used in a %d-page deck - its "
                        "when_to_use wants ~10+ pages" % len(pages))
    return problems, warnings


def lock_hash(pages):
    canon = yaml.safe_dump(pages, sort_keys=True, allow_unicode=True)
    return hashlib.sha256(canon.encode("utf-8")).hexdigest()[:12]


def print_table(doc):
    print("\n%2s | %-11s | %s | %-30s | %s" % ("#", "section", "c", "layout", "thesis / content"))
    for p in doc["pages"]:
        lay = p.get("layout") or ("role=%s shapes=%s" % (
            p.get("role"), ",".join(p.get("allowed_shapes") or []) or "none"))
        print("%2d | %-11s | %s | %-30s | %s %s" % (
            p["no"], p["section"], p["class"], lay,
            p.get("thesis") or p.get("content", ""),
            ("[" + ",".join(p["claims"]) + "]") if p.get("claims") else ""))
        if p.get("layout_reason"):
            print("   |             |   | %-30s | why: %s" % ("", p["layout_reason"]))
    for w in doc.get("warnings") or []:
        print("warn: %s" % w)
    for w in doc.get("critic") or []:
        print("critic (%s, pages %s): %s" % (w.get("kind"), w.get("pages"), w.get("note")))
    for g in doc.get("gaps") or []:
        print("gap (%s): %s | missing: %s" % (g.get("section"),
              g.get("worth_saying"), g.get("missing")))
    print("unused claims: %s" % ", ".join(
        "%s (%s)" % (u.get("id"), u.get("why", "")) for u in doc.get("unused") or []))


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--deck-type")
    ap.add_argument("--brief")
    ap.add_argument("--claims", help="project registry directory, e.g. qa/fixtures/claims_demo")
    ap.add_argument("--mapping", default="brand/dwdg/mapping.yaml")
    ap.add_argument("--profiles", default="config/profiles.yaml")
    ap.add_argument("-o", "--out")
    ap.add_argument("--lock", help="storyline.yaml to frame-lock as it stands")
    args = ap.parse_args()

    if args.lock:
        path = Path(args.lock)
        doc = yaml.safe_load(path.read_text(encoding="utf-8"))
        # s5.4: locking re-runs every deterministic check first - a hand
        # edit between generation and lock must face the same gates the
        # architect faced.
        deck_type = load_deck_type(doc["deck_type"])
        claims_dir = args.claims or doc.get("claims_dir")
        if not claims_dir:
            raise SystemExit("no claims dir: the storyline carries none and "
                             "--claims was not given")
        registry = load_registry(claims_dir)
        mapping_doc = yaml.safe_load(Path(args.mapping).read_text(encoding="utf-8"))
        open_sections = [s for s in deck_type["sections"] if s.get("class") == "A"]
        a_pages = [p for p in doc["pages"] if p.get("class") == "A"]
        allocation = {"pages": a_pages,
                      "unused": doc.get("unused") or [],
                      "gaps": doc.get("gaps") or []}
        from engine.table_spec import load_table_specs
        table_specs = load_table_specs(claims_dir)
        problems = check_allocation(allocation, open_sections, registry,
                                    mapping_doc, fresh=False,
                                    table_specs=table_specs)
        if problems:
            raise SystemExit("lock refused, the storyline fails checks:\n- "
                             + "\n- ".join(problems))
        # A1: on a recheck the parallel-exclusions rule reports, not blocks
        # (hand-adjudicated rows never carry a rationale)
        legacy = [p for p in a_pages if p.get("relation") == "parallel"
                  and not (p.get("parallel_rationale") or {})]
        for p in legacy:
            print("warn: page %s: relation 'parallel' carries no exclusion "
                  "rationale (pre-A1 or hand-set row)" % p.get("no"))
        lock_problems, lock_warnings = deck_shape_findings(doc["pages"], mapping_doc)
        if lock_problems:
            raise SystemExit("lock refused, deck shape checks:\n- "
                             + "\n- ".join(lock_problems))
        for w in lock_warnings:
            print("warn: %s" % w)
        for w in cross_page_warnings(doc["pages"], mapping_doc):
            print("warn: %s" % w)
        used_specs = {p.get("table") for p in doc["pages"] if p.get("table")}
        for name in sorted(set(table_specs) - used_specs):
            print("warn: table spec %r is not used by any page (M4: a spec "
                  "nobody uses is either early or dead - the frame-locker "
                  "should know which)" % name)
        doc["lock"] = {"hash": lock_hash(doc["pages"]),
                       "at": date.today().isoformat()}
        path.write_text(yaml.safe_dump(doc, sort_keys=False, allow_unicode=True),
                        encoding="utf-8")
        print("locked %s (%s)" % (path, doc["lock"]["hash"]))
        return

    if not (args.deck_type and args.brief and args.out and args.claims):
        ap.error("need --deck-type, --brief, --claims and -o (or --lock)")
    brief = yaml.safe_load(Path(args.brief).read_text(encoding="utf-8"))
    deck_type = load_deck_type(args.deck_type)
    missing = missing_brief_fields(deck_type, brief)
    if missing:
        raise SystemExit("brief.yaml is missing: " + ", ".join(
            "%s (%s)" % m for m in missing))

    registry = load_registry(args.claims)
    mapping_doc = yaml.safe_load(Path(args.mapping).read_text(encoding="utf-8"))
    fixed, open_sections = instantiate_skeleton(deck_type, brief)
    print("skeleton: %d fixed page(s), %d open section(s)"
          % (sum(1 for f in fixed if f.get("role") != "open"), len(open_sections)))
    allocation = run_architect(brief, args.deck_type, open_sections, registry,
                               mapping_doc, args.profiles,
                               claims_dir=args.claims)
    pages = assemble(fixed, allocation)
    shape_problems, shape_warnings = deck_shape_findings(pages, mapping_doc)
    if shape_problems:
        raise SystemExit("deck shape checks refuse the storyline:\n- "
                         + "\n- ".join(shape_problems))
    doc = {
        "deck_type": args.deck_type,
        "client": brief.get("client"),
        "goal": brief.get("goal"),
        "claims_dir": args.claims,
        "lock": None,
        "pages": pages,
        "warnings": cross_page_warnings(pages, mapping_doc),
        "unused": allocation.get("unused") or [],
        "gaps": allocation.get("gaps") or [],
    }
    doc["warnings"].extend(shape_warnings)
    doc["critic"] = run_critic(pages, brief, args.profiles)
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(yaml.safe_dump(doc, sort_keys=False, allow_unicode=True),
                   encoding="utf-8")
    print_table(doc)
    print("\nB-page layout candidates (chosen at write_spec time; owner ruling "
          "2026-09-09):")
    for p in pages:
        if p.get("class") == "B" and not p.get("layout"):
            print("  %2d %-18s %s" % (p["no"], p.get("role"), ", ".join(
                layout_candidates(p.get("allowed_shapes"), deck_type, mapping_doc))))
        elif p.get("class") == "B":
            print("  %2d %-18s %s (brief override)" % (p["no"], p.get("role"), p["layout"]))
    print("\nwrote %s (unlocked). Edit it, then: python3 engine/storyline.py "
          "--lock %s" % (out, out))


def selftest():
    """s21 discipline: the footnote-capability rule ships with cases it
    must catch and cases it must pass."""
    mapping_doc = yaml.safe_load(Path("brand/dwdg/mapping.yaml").read_text(encoding="utf-8"))
    from engine.research import load_registry as _lr
    # the de-identified fixture, not a client registry (owner order
    # 2026-10-07): this self-check only needs a registry with a
    # multi-column comparison in it. A real project points --claims at
    # its own directory; this path is only the self-check's own input.
    registry = _lr("qa/fixtures/claims_demo")
    sec = [{"key": "context", "min_pages": 1, "max_pages": 9,
            "allowed_layouts": ["single_text_block", "headed_columns",
                                 "stacked_column_with_insights"]}]
    cite = [cid for cid, c in sorted(registry.claims.items())
            if c.tier.value in ALLOCATABLE_TIERS
            and not getattr(c, "do_not_cite", False)][:1]
    series = [cid for cid, c in sorted(registry.claims.items())
              if getattr(c, "type", "") == "series"
              and c.tier.value in ALLOCATABLE_TIERS
              and not getattr(c, "do_not_cite", False)][:1]
    def alloc(layout, claims):
        allocatable = {cid for cid, c in registry.claims.items()
                       if not getattr(c, "do_not_cite", False)
                       and c.tier.value in ALLOCATABLE_TIERS}
        rest = sorted(allocatable - set(claims))
        return {"pages": [{"section": "context", "layout": layout,
                           "thesis": "One idea", "claims": claims}],
                "unused": [{"id": cid, "why": "test"} for cid in rest]}
    failed = 0
    hits = check_allocation(alloc("single_text_block", cite), sec, registry, mapping_doc)
    if not any("no footnote slot" in h for h in hits):
        print("MISS: single_text_block accepted as A"); failed += 1
    hits = check_allocation(alloc("headed_columns", cite), sec, registry, mapping_doc)
    if any("no footnote slot" in h for h in hits):
        print("FALSE-POSITIVE: headed_columns refused"); failed += 1
    hits = check_allocation(alloc("stacked_column_with_insights", series), sec,
                            registry, mapping_doc)
    if any("no footnote slot" in h for h in hits):
        print("FALSE-POSITIVE: stacked refused"); failed += 1
    # chart-slot coverage rule: chart_full has two chart slots and must be
    # refused with a single series claim
    sec2 = [dict(sec[0], allowed_layouts=["chart_full",
                                          "stacked_column_with_insights"])]
    hits = check_allocation(alloc("chart_full", series), sec2, registry,
                            mapping_doc)
    if not any("chart slot(s)" in h for h in hits):
        print("MISS: chart_full accepted with one series"); failed += 1
    hits = check_allocation(alloc("stacked_column_with_insights", series),
                            sec2, registry, mapping_doc)
    if any("chart slot(s)" in h for h in hits):
        print("FALSE-POSITIVE: stacked refused on series count"); failed += 1
    # chartability coverage (p08 live case, 2026-08-31): a multi-column
    # comparison satisfies the slot count and dies at render - storyline
    # must refuse it; a chartable series on the same layout must pass
    multicol = [cid for cid, c in sorted(registry.claims.items())
                if getattr(c, "type", "") == "series"
                and getattr(c, "series_kind", None) == "comparison"
                and len(c.rows) > 1 and len(c.columns) > 1
                and c.tier.value in ALLOCATABLE_TIERS
                and not getattr(c, "do_not_cite", False)][:1]
    chartable = [cid for cid, c in sorted(registry.claims.items())
                 if getattr(c, "type", "") == "series"
                 and getattr(c, "series_kind", None) == "decomposition"
                 and c.tier.value in ALLOCATABLE_TIERS
                 and not getattr(c, "do_not_cite", False)][:1]
    sec5 = [dict(sec[0], allowed_layouts=["column_simple_with_insights"])]
    if multicol:
        hits = check_allocation(alloc("column_simple_with_insights", multicol),
                                sec5, registry, mapping_doc)
        if not any("refuses to chart" in h for h in hits):
            print("MISS: multi-column comparison accepted for a chart slot")
            failed += 1
    else:
        print("MISS: no multi-column comparison in the fixture registry to test with")
        failed += 1
    if chartable:
        hits = check_allocation(alloc("column_simple_with_insights", chartable),
                                sec5, registry, mapping_doc)
        if any("refuses to chart" in h for h in hits):
            print("FALSE-POSITIVE: chartable decomposition refused"); failed += 1

    # assemble carries the judgement fields (found live: lost relations)
    fixed_stub = [{"section": "context", "class": "A", "role": "open"}]
    out = assemble(fixed_stub, {"pages": [{"section": "context",
        "layout": "headed_columns", "thesis": "t", "claims": ["c101"],
        "relation": "parallel", "sequence": "1/3"}]})
    if out[0].get("relation") != "parallel" or out[0].get("sequence") != "1/3":
        print("MISS: assemble drops judgement fields"); failed += 1

    # Owner ruling 2026-09-09: no section dividers - the toc row is the
    # only agenda page; B rows carry role + allowed_shapes, never a layout
    # literal (a brief per-item override is the one exception); every B
    # row has a non-empty candidate set
    dt = load_deck_type("rfp_response")
    stub_brief = {"workstreams": ["w1", {"text": "w2", "layout": "process_chain"}],
                  "team": ["a", "b"], "client": "X", "goal": "g"}
    fixed_sk, _secs = instantiate_skeleton(dt, stub_brief)
    if any(r.get("role") == "divider" for r in fixed_sk):
        print("MISS: a section divider row was inserted"); failed += 1
    if sum(1 for r in fixed_sk if r.get("role") == "toc") != 1:
        print("MISS: skeleton does not carry exactly one toc row"); failed += 1
    b_rows = [r for r in fixed_sk if r.get("class") == "B"]
    if any(not r.get("role") or "allowed_shapes" not in r for r in b_rows):
        print("MISS: a B row lacks role or allowed_shapes"); failed += 1
    literal = [r for r in b_rows if r.get("layout") and r.get("repeat_item") != "w2"]
    if literal:
        print("MISS: B rows carry layout literals: %s" % literal); failed += 1
    if not any(r.get("layout") == "process_chain" and r.get("repeat_item") == "w2"
               for r in b_rows):
        print("MISS: brief per-item layout override lost"); failed += 1
    for r in b_rows:
        if not layout_candidates(r.get("allowed_shapes"), dt, mapping_doc):
            print("MISS: role %r has an empty candidate set" % r.get("role")); failed += 1
    if "headed_columns" not in layout_candidates(["parallel"], dt, mapping_doc):
        print("MISS: headed_columns not a candidate for parallel"); failed += 1
    if "headed_columns" in layout_candidates(["sequence"], dt, mapping_doc):
        print("FALSE-POSITIVE: headed_columns offered for sequence"); failed += 1
    if "chart_full" in layout_candidates([], dt, mapping_doc):
        print("FALSE-POSITIVE: retired chart_full in the pool"); failed += 1

    # A1 (owner 2026-08-31): parallel without written exclusions is a
    # missing judgement in the architect flow; with both exclusions it
    # passes; a lock recheck (fresh=False) tolerates legacy rows
    def par_alloc(rationale):
        a3 = alloc("headed_columns", cite)
        a3["pages"][0]["relation"] = "parallel"
        if rationale is not None:
            a3["pages"][0]["parallel_rationale"] = rationale
        return a3
    hits = check_allocation(par_alloc(None), sec, registry, mapping_doc)
    if not any("without exclusions" in h for h in hits):
        print("MISS: bare parallel accepted in architect flow"); failed += 1
    hits = check_allocation(par_alloc(
        {"not_ordered": "peers, no rank order among the aspects",
         "not_profile": "three independent subjects, not one"}),
        sec, registry, mapping_doc)
    if any("without exclusions" in h for h in hits):
        print("FALSE-POSITIVE: parallel with exclusions refused"); failed += 1
    hits = check_allocation(par_alloc(None), sec, registry, mapping_doc,
                            fresh=False)
    if any("without exclusions" in h for h in hits):
        print("FALSE-POSITIVE: lock recheck blocks legacy parallel"); failed += 1
    # assemble carries the rationale (the field-drop lesson, again)
    fixed_stub2 = [{"section": "context", "class": "A", "role": "open"}]
    out2 = assemble(fixed_stub2, {"pages": [{"section": "context",
        "layout": "headed_columns", "thesis": "t", "claims": ["c101"],
        "relation": "parallel",
        "parallel_rationale": {"not_ordered": "x", "not_profile": "y"}}]})
    if not (out2[0].get("parallel_rationale") or {}).get("not_ordered"):
        print("MISS: assemble drops parallel_rationale"); failed += 1

    # Owner ruling 2026-09-09: the ordered_sequence_member precondition is
    # withdrawn - neither relation on labeled_row_stack asks for a sequence
    sec6 = [dict(sec[0], allowed_layouts=["labeled_row_stack"])]
    for rel in ("ordered_member", "single_subject_profile"):
        a5 = alloc("labeled_row_stack", cite)
        a5["pages"][0]["relation"] = rel
        hits = check_allocation(a5, sec6, registry, mapping_doc)
        if any("sequence decoration" in h for h in hits):
            print("FALSE-POSITIVE: %s on labeled_row_stack asked for sequence" % rel)
            failed += 1

    # never_with_page (owner 2026-09-01, Derichebourg dual-basis): two
    # claims declaring page-scope exclusion must not share an allocation;
    # sentence-scope never_with pairs may still share a page (forvia p04)
    import types as _types
    _fake = _types.SimpleNamespace(claims=dict(registry.claims))
    from schemas.models import ScalarClaim as _SC2, Tier as _T2, Unit as _U2
    _fake.claims["c9a"] = _SC2(id="c9a", type="scalar", text="a", value=1.0,
        unit=_U2.MT, tier=_T2.T2, perimeter="basis A", source=None,
        never_with_page=["c9b"])
    _fake.claims["c9b"] = _SC2(id="c9b", type="scalar", text="b", value=2.0,
        unit=_U2.MT, tier=_T2.T2, perimeter="basis B", source=None)
    a9 = alloc("headed_columns", ["c9a", "c9b"])
    a9["pages"][0]["relation"] = "parallel"
    a9["pages"][0]["parallel_rationale"] = {"not_ordered": "x", "not_profile": "y"}
    hits = check_allocation(a9, sec, _fake, mapping_doc)
    if not any("never_with_page" in h for h in hits):
        print("MISS: page-scope exclusion pair allocated together"); failed += 1
    a9b = alloc("headed_columns", ["c9a"])
    a9b["pages"][0]["relation"] = "parallel"
    a9b["pages"][0]["parallel_rationale"] = {"not_ordered": "x", "not_profile": "y"}
    hits = check_allocation(a9b, sec, _fake, mapping_doc)
    if any("never_with_page" in h for h in hits):
        print("FALSE-POSITIVE: lone never_with_page claim refused"); failed += 1

    # M4 (owner 2026-09-02): table-spec binding
    _specs = {"competitors": {"columns": [{"key": "volume"}, {"key": "origin"}]}}
    tA = alloc("headed_columns", cite)
    tA["pages"][0]["relation"] = "parallel"
    tA["pages"][0]["parallel_rationale"] = {"not_ordered": "x", "not_profile": "y"}
    tA["pages"][0]["table"] = "ghosts"
    hits = check_allocation(tA, sec, registry, mapping_doc, table_specs=_specs)
    if not any("not a confirmed spec" in h for h in hits):
        print("MISS: unknown table spec accepted"); failed += 1
    tA["pages"][0]["table"] = "competitors"
    tA["pages"][0]["table_columns"] = ["volume", "player_type"]
    hits = check_allocation(tA, sec, registry, mapping_doc, table_specs=_specs)
    if not any("not in spec" in h and "player_type" in h for h in hits):
        print("MISS: column divergence not named"); failed += 1
    tA["pages"][0]["table_columns"] = ["volume"]
    hits = check_allocation(tA, sec, registry, mapping_doc, table_specs=_specs)
    if any("table" in h.lower() and "spec" in h.lower() for h in hits):
        print("FALSE-POSITIVE: valid binding refused"); failed += 1
    map2 = {"layouts": dict(mapping_doc["layouts"])}
    map2["layouts"]["headed_columns"] = dict(map2["layouts"]["headed_columns"],
                                             requires_table=True)
    tB = alloc("headed_columns", cite)
    tB["pages"][0]["relation"] = "parallel"
    tB["pages"][0]["parallel_rationale"] = {"not_ordered": "x", "not_profile": "y"}
    hits = check_allocation(tB, sec, registry, map2, table_specs=_specs)
    if not any("requires a table-spec binding" in h for h in hits):
        print("MISS: requires_table layout without binding accepted"); failed += 1
    outT = assemble([{"section": "context", "class": "A", "role": "open"}],
                    {"pages": [{"section": "context", "layout": "headed_columns",
                                "thesis": "t", "claims": ["c101"],
                                "relation": "parallel", "table": "competitors",
                                "table_columns": ["volume"]}]})
    if outT[0].get("table") != "competitors" or outT[0].get("table_columns") != ["volume"]:
        print("MISS: assemble drops the table binding"); failed += 1

    # pack:true exemption (A-table batch 2): an adjacent run of a layout
    # that declares pack must NOT warn; the same run without pack must.
    # Added 2026-08-31 when the BCM checks round found the exemption had
    # no test and no live data had exercised it.
    packed = next((n for n, m in mapping_doc["layouts"].items()
                   if m.get("pack")), None)
    unpacked = next((n for n, m in mapping_doc["layouts"].items()
                     if not m.get("pack") and n != "tc_agenda_object"), None)
    if packed and unpacked:
        wp = cross_page_warnings(
            [{"no": 1, "layout": packed, "section": "s"},
             {"no": 2, "layout": packed, "section": "s"}], mapping_doc)
        if any("run the same layout" in w for w in wp):
            print("FALSE-POSITIVE: pack layout run warned"); failed += 1
        wu = cross_page_warnings(
            [{"no": 1, "layout": unpacked, "section": "s"},
             {"no": 2, "layout": unpacked, "section": "s"}], mapping_doc)
        if not any("run the same layout" in w for w in wu):
            print("MISS: unpacked layout run not warned"); failed += 1
    else:
        print("MISS: mapping has no pack/unpacked pair to test"); failed += 1

    # A/B cross-class layout use (owner ruling 2026-08-31): warn when one
    # layout carries both classes; same layout within one class stays quiet
    wx = cross_page_warnings(
        [{"no": 1, "layout": "headed_columns", "section": "s", "class": "A"},
         {"no": 2, "layout": "cover_title", "section": "s", "class": "B"},
         {"no": 3, "layout": "headed_columns", "section": "t", "class": "B"}],
        mapping_doc)
    if not any("page-class boundary unclear" in w for w in wx):
        print("MISS: A/B shared layout not warned"); failed += 1
    wx = cross_page_warnings(
        [{"no": 1, "layout": "headed_columns", "section": "s", "class": "B"},
         {"no": 2, "layout": "cover_title", "section": "s", "class": "B"},
         {"no": 3, "layout": "headed_columns", "section": "t", "class": "B"}],
        mapping_doc)
    if any("page-class boundary unclear" in w for w in wx):
        print("FALSE-POSITIVE: same-class layout reuse warned as A/B"); failed += 1

    # A-table batch 1: gantt count and agenda deck-size
    gp = [{"no": 1, "layout": "gantt_timeline"}, {"no": 2, "layout": "gantt_timeline"}]
    pr, _ = deck_shape_findings(gp, mapping_doc)
    if not any("exactly ONE" in x for x in pr):
        print("MISS: double gantt accepted"); failed += 1
    pr, wn = deck_shape_findings(
        [{"no": 1, "layout": "tc_agenda_object"}] +
        [{"no": i, "layout": "cover_title"} for i in range(2, 6)], mapping_doc)
    if not any("~10+" in w for w in wn):
        print("MISS: agenda in tiny deck not warned"); failed += 1
    pr, wn = deck_shape_findings(
        [{"no": 1, "layout": "gantt_timeline"}], mapping_doc)
    if pr:
        print("FALSE-POSITIVE: single gantt refused"); failed += 1

    # CJ6 relation matching: two_plus_one and chain against headed_columns
    # (the p04/p05 live cases) must be refused naming both sides; reading
    # against column_simple (p07/p08) passes; a missing relation blocks
    def rel_alloc(layout, relation):
        a2 = alloc(layout, series if "column" in layout else cite)
        a2["pages"][0]["thesis"] = "One idea " + str(relation)
        if relation is not None:
            a2["pages"][0]["relation"] = relation
        return a2
    sec4 = [dict(sec[0], allowed_layouts=["headed_columns",
                                          "column_simple_with_insights"])]
    hits = check_allocation(rel_alloc("headed_columns", "two_plus_one"),
                            sec4, registry, mapping_doc)
    if not any("presumes" in h for h in hits):
        print("MISS: two_plus_one on headed_columns accepted"); failed += 1
    hits = check_allocation(rel_alloc("headed_columns", "chain"),
                            sec4, registry, mapping_doc)
    if not any("presumes" in h for h in hits):
        print("MISS: chain on headed_columns accepted"); failed += 1
    hits = check_allocation(rel_alloc("column_simple_with_insights", "reading"),
                            sec4, registry, mapping_doc)
    if any("presumes" in h or "relation missing" in h for h in hits):
        print("FALSE-POSITIVE: reading on column_simple refused"); failed += 1
    hits = check_allocation(rel_alloc("headed_columns", None),
                            sec4, registry, mapping_doc)
    if not any("relation missing" in h for h in hits):
        print("MISS: missing relation accepted"); failed += 1

    # 2026-09-09 (owner ruling): the "no sequence field, refuse" check is
    # deleted, so table_block passes with or without a sequence field
    tb_sec = [dict(sec[0], allowed_layouts=["table_block"])]
    for seq in (None, "1/3"):
        tb = alloc("table_block", cite)
        tb["pages"][0]["relation"] = "parallel_same_metric"
        if seq:
            tb["pages"][0]["sequence"] = seq
        hits = check_allocation(tb, tb_sec, registry, mapping_doc)
        if any("sequence: i/N" in h for h in hits):
            print("FALSE-POSITIVE: table_block asked for a sequence (seq=%s)" % seq)
            failed += 1
    # process_chain's live select_warning was withdrawn 2026-09-02 (the
    # zero circle was deleted in the master session), so the mechanism is
    # tested on a SYNTHETIC entry - a select_warning must surface when
    # its layout is picked
    wmap = dict(mapping_doc)
    wmap["layouts"] = dict(mapping_doc["layouts"])
    wmap["layouts"]["process_chain"] = dict(
        mapping_doc["layouts"]["process_chain"],
        select_warning="synthetic warning for the selftest")
    wpages = [{"no": 1, "layout": "process_chain", "class": "B"}]
    if not any("synthetic warning" in w
               for w in cross_page_warnings(wpages, wmap)):
        print("MISS: select_warning does not surface on selection"); failed += 1
    if any("warning" in w.lower()
           for w in cross_page_warnings(wpages, mapping_doc)):
        print("FALSE-POSITIVE: withdrawn warning still fires"); failed += 1

    # thesis-carries-no-figures rule (found live: the architect wrote
    # "6.5 Mt" into a thesis and the page died at the build gate)
    bad = alloc("headed_columns", cite)
    bad["pages"][0]["thesis"] = "The pool runs at roughly 6.5 Mt a year"
    hits = check_allocation(bad, sec, registry, mapping_doc)
    if not any("bare figure" in h for h in hits):
        print("MISS: figure-bearing thesis accepted"); failed += 1
    ok_case = alloc("headed_columns", cite)
    ok_case["pages"][0]["thesis"] = "The pool has held its size and mix"
    hits = check_allocation(ok_case, sec, registry, mapping_doc)
    if any("bare figure" in h for h in hits):
        print("FALSE-POSITIVE: clean thesis refused"); failed += 1
    # style rules run on theses (the p07 'far above' case)
    bad2 = alloc("headed_columns", cite)
    bad2["pages"][0]["thesis"] = "Bursts run far above the continuous draw"
    hits = check_allocation(bad2, sec, registry, mapping_doc)
    if not any("house rule" in h for h in hits):
        print("MISS: vague-quantifier thesis accepted"); failed += 1
    print("storyline selftest:", "PASS" if not failed else "%d FAILURE(S)" % failed)
    return failed


if __name__ == "__main__":
    if "--selftest" in sys.argv:
        sys.exit(selftest())
    sys.exit(main())
