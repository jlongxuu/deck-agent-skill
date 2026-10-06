#!/usr/bin/env python3
"""Write a spec from claim ids by running the model roles.

    python3 engine/write_spec.py \
        --claims qa/fixtures/claims_demo \
        --layout stacked_column_with_insights \
        --genre proposal \
        --use c213,c215,c201,c218 \
        -o build/spec_generated.yaml

Two roles run in order. The filler writes the body from the claims and the slot
capacities. The title writer then sees that body and writes the headline, which
is why it runs second: a headline written before the body often promises
something the body does not deliver.

Output is a spec.yaml in exactly the form build_page.py already consumes, so
the generated page goes through the same gates as a hand-written one. Nothing
here is trusted; the model's output is a draft that still has to pass.
"""

import argparse
import json
import sys
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from engine.llm import LLMError, call  # noqa: E402
from engine.research import load_registry  # noqa: E402
from engine.resolve import render_claim  # noqa: E402
from engine.style import load_style_rules  # noqa: E402
from schemas.models import BrandPack, ChartElement, TextElement  # noqa: E402


def claim_payload(registry, claim_ids):
    out = []
    for claim_id in claim_ids:
        claim = registry.require(claim_id)
        entry = {
            "id": claim.id,
            "type": claim.type,
            "text": claim.text,
            "tier": claim.tier.value,
            # Both halves, named. The model is told which one governs whether
            # two claims may share a sentence, so a caveat cannot be mistaken
            # for a change of coverage.
            "perimeter": claim.perimeter,
        }
        if claim.caveats:
            entry["caveats"] = claim.caveats
        if claim.never_with:
            entry["never_with"] = list(claim.never_with)
        source = registry.sources.get(claim.source) if claim.source else None
        if source:
            entry["source"] = source.label
        if hasattr(claim, "unit"):
            entry["unit"] = claim.unit.value
        if hasattr(claim, "value"):
            entry["value"] = claim.value
            if claim.value_high is not None:
                entry["value_high"] = claim.value_high
        if hasattr(claim, "rows"):
            # SeriesClaim columns are strings; TableClaim columns are
            # TableColumn models - serialize them or json.dumps dies at
            # call time (hit live on the board page 2026-09-07).
            entry["columns"] = [
                c.model_dump(exclude_none=True) if hasattr(c, "model_dump")
                else c for c in claim.columns]
            entry["rows"] = [
                r if not hasattr(r, "model_dump")
                else r.model_dump(exclude_none=True)
                for r in claim.rows] if isinstance(claim.rows, list)                 else claim.rows
        if claim.do_not_cite:
            entry["do_not_cite"] = True
        if claim.derived_from:
            # The model sees lineage mechanically rather than inferring it
            # from text, so it can avoid citing parent and child as if they
            # corroborated each other.
            entry["derived_from"] = claim.derived_from
        # What {{cNNN}} actually prints. Showing the model the rendered string
        # beats describing the rule: it can see that c201 already carries "Mt"
        # and c218 does not, which is not derivable from the unit field alone.
        try:
            entry["rendered"] = render_claim(claim)
        except ValueError:
            pass  # series claims render into a chart, not into prose
        out.append(entry)
    return out


def rendered_by_id(claims):
    """claim id -> rendered string, for the duplicate-unit check in llm.py."""
    return {c["id"]: c["rendered"] for c in claims if "rendered" in c}


def perimeter_by_id(claims):
    """claim id -> perimeter, for the scope-conflict check in llm.py.

    Only the claims this page may use, not the whole registry. The retry loop
    needs no more than that, and passing a registry into the model layer would
    put a research-side object behind an interface that otherwise takes plain
    payloads.
    """
    return {c["id"]: c["perimeter"] for c in claims if c.get("perimeter")}


def never_with_by_id(claims):
    return {c["id"]: c["never_with"] for c in claims if c.get("never_with")}


def layout_payload(mapping):
    """Slot names and capacities, so the model writes to fit."""
    slots = {}
    for name, element in mapping.elements.items():
        if isinstance(element, ChartElement):
            slots[name] = {"kind": "chart", "chart_type": element.chart_type}
            continue
        if not isinstance(element, TextElement):
            continue
        entry = {"kind": "text"}
        if element.max_chars:
            entry["max_chars"] = element.max_chars
        if element.max_lines:
            entry["max_lines"] = element.max_lines
            entry["chars_per_line"] = element.chars_per_line or 45
        if element.role:
            entry["role"] = element.role
        if element.note:
            entry["note"] = element.note
        slots[name] = entry
    return slots


# ---------------------------------------------------------------------------
# Thesis-first ordering (BQ1/BQ3). The argument comes first; the chart claim
# is chosen to carry it; the layout is checked against it; only then does
# anyone write copy - and the writers are told what the chart shows.
# ---------------------------------------------------------------------------

def series_shape(claim):
    """Deterministic data-shape class for the chart filter (BQ3)."""
    cols = claim.columns

    def yearish(c):
        s = str(c)
        return len(s) >= 4 and s[:4].isdigit()

    years = sum(1 for c in cols if yearish(c))
    if years == len(cols) and years >= 3:
        return "time_series"
    if years == len(cols) and years == 2:
        return "two_point"
    return "category_levels"


# Which data shapes may carry which argument shape. two_point appears in no
# row on purpose: two points gesture at a trend, they cannot carry a change
# argument as the page's chart (the EAF page, revision_01 s16-17 era, is the
# precedent).
SHAPES_FOR_THESIS = {
    "change_over_time": ("time_series",),
    "levels_at_moment": ("category_levels",),
    "composition_snapshot": ("category_levels",),
    "single_statement": (),
}


def append_data_gaps(gaps, claim_ids, path="build/data_gaps.md"):
    """BR1: the proposer's gap findings accumulate into a research shopping
    list rather than scrolling away in a terminal."""
    import datetime

    if not gaps:
        return None
    out = Path(path)
    out.parent.mkdir(parents=True, exist_ok=True)
    lines = []
    if not out.exists():
        lines.append("# Data gaps, accumulated by thesis_proposer (BR1)\n")
    lines.append("\n## %s  (claims offered: %s)\n" % (
        datetime.date.today().isoformat(), ", ".join(claim_ids)))
    for g in gaps:
        lines.append("- **%s**\n  missing: %s\n" % (
            g.get("worth_saying", "?"), g.get("missing", "?")))
    with out.open("a", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")
    return out


def log_layout_warning(layout, thesis, reason, path="build/layout_warnings.log"):
    """Revision_01 s20: one line per WARNING so the upgrade decision can be
    counted rather than remembered."""
    import datetime

    out = Path(path)
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("a", encoding="utf-8") as fh:
        fh.write("%s\tlayout=%s\tthesis=%s\treason=%s\n" % (
            datetime.datetime.now().strftime("%Y-%m-%d %H:%M"),
            layout, thesis, reason))


def report_attempts(result):
    """Say how many attempts a role took, and what cost the extra ones.

    A bare attempt count tells an operator that something was rejected without
    saying what, which is how a rule that fires on the wrong field goes
    unnoticed for a long time. Printing the cause makes a misplaced rule
    visible on the run that pays for it.
    """
    n = result.attempts
    print("  done in %d attempt%s" % (n, "" if n == 1 else "s"))
    if n == 1:
        return
    for problem in result.problems_seen:
        for line in problem.strip().splitlines():
            if line.strip():
                print("    retried on: %s" % line.strip())


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--claims", required=True, help="project registry directory, e.g. claims/bcm")
    parser.add_argument("--mapping", default="brand/dwdg/mapping.yaml")
    parser.add_argument("--style", default="config/style_rules.md")
    parser.add_argument("--profiles", default="config/profiles.yaml")
    parser.add_argument("--layout", required=True)
    parser.add_argument("--genre", default="proposal")
    parser.add_argument("--relation", default=None,
                        help="the architect's judged relation for this page; "
                             "reaches the filler payload so structural "
                             "instructions (e.g. ordered_member rank labels) "
                             "can act on it")
    parser.add_argument("--audience", default="internal")
    parser.add_argument("--use", required=True, help="comma separated claim ids")
    parser.add_argument(
        "--thesis",
        help="the one idea this page argues, as a sentence. Omit it and the "
             "thesis_proposer prints candidates plus data gaps and exits; "
             "rerun with the chosen sentence",
    )
    parser.add_argument(
        "--construction-hint",
        help="title construction to favour (we-will / the-work / "
             "open-question / implicit) - rotated per page by the deck "
             "chain so no shape dominates (owner plan C, 2026-09-07)",
    )
    parser.add_argument(
        "--layout-reason",
        help="the architect's one-sentence reason for this layout (storyline "
             "row layout_reason); recorded in spec.yaml (owner ruling 2026-09-09)",
    )
    parser.add_argument("-o", "--out", required=True)
    args = parser.parse_args()
    thesis_shape = None          # chart_picker's argument shape, when it runs
    picker_layout_reason = None  # chart_picker's layout verdict text, always kept

    registry = load_registry(args.claims)
    brand = BrandPack(**yaml.safe_load(Path(args.mapping).read_text(encoding="utf-8")))
    mapping = brand.require(args.layout)
    rules = load_style_rules(args.style) if Path(args.style).exists() else None

    claim_ids = [c.strip() for c in args.use.split(",") if c.strip()]
    missing = [c for c in claim_ids if c not in registry]
    if missing:
        print("unknown claim ids: %s" % ", ".join(missing))
        return 1

    blocked = [c for c in claim_ids if registry.require(c).do_not_cite]
    if blocked:
        print("these claims are marked do_not_cite and cannot be used: %s" % ", ".join(blocked))
        print("remove them from --use, or fix the underlying issue in research.md")
        return 1

    claims = claim_payload(registry, claim_ids)
    renders = rendered_by_id(claims)
    perimeters = perimeter_by_id(claims)
    never_with = never_with_by_id(claims)
    slots = layout_payload(mapping)

    series_ids = [c for c in claim_ids if registry.require(c).type == "series"]
    shape_table = {cid: series_shape(registry.require(cid)) for cid in series_ids}

    print("layout   %s" % args.layout)
    print("genre    %s" % args.genre)
    print("claims   %s" % ", ".join(claim_ids))
    print()

    # ── Thesis first (BQ1/BQ2) ─────────────────────────────────────────
    if not args.thesis:
        print("no --thesis given; running thesis_proposer ...")
        try:
            proposed = call(
                "thesis_proposer",
                {"claims": claims, "genre": args.genre,
                 "series_shapes": shape_table,
                 "shape_rules": SHAPES_FOR_THESIS,
                 # Real library names, so layout_hint cannot be an invention
                 "layouts_available": {
                     name: (lm.get("when_to_use", "") or "").strip()[:200]
                     for name, lm in yaml.safe_load(
                         Path(args.mapping).read_text(encoding="utf-8")
                     )["layouts"].items()
                 }},
                allowed_claim_ids=claim_ids,
                required_keys=("candidates",),
                profiles_path=args.profiles,
                rules=rules,
                rendered=None,  # advisory text, not slide copy: inline-value checks off
                perimeters=perimeters,
                never_with=never_with,
            )
        except LLMError as exc:
            print("model layer failed: %s" % exc)
            return 1
        report_attempts(proposed)
        print()
        for i, c in enumerate(proposed.data.get("candidates", []), 1):
            print("candidate %d  %s" % (i, c.get("thesis", "?")))
            print("             shape:  %s" % c.get("argument_shape", "?"))
            print("             chart:  %s -- %s" % (c.get("chart_claim"), c.get("chart_reason", "")))
            if c.get("layout_hint"):
                print("             layout: %s" % c["layout_hint"])
            print()
        gaps = proposed.data.get("data_gaps", [])
        for g in gaps:
            print("data gap     %s" % g.get("worth_saying", "?"))
            print("             missing: %s" % g.get("missing", "?"))
        gap_path = append_data_gaps(gaps, claim_ids)
        if gap_path:
            print()
            print("gaps appended to %s" % gap_path)
        print()
        print("pick one and rerun, e.g.:")
        for c in proposed.data.get("candidates", [])[:3]:
            print('  python3 engine/write_spec.py --layout %s --genre %s --use %s \\\n'
                  '      --thesis "%s" -o %s'
                  % (c.get("layout_hint") or args.layout, args.genre, args.use,
                     c.get("thesis", ""), args.out))
        return 2

    # ── The thesis is human input; check it before spending model calls
    # (BW2). Same rules as slide copy - it is printed into the title.
    if args.thesis and rules is not None:
        hits = [h for h in rules.check(args.thesis, slot="thesis") if h.severity == "block"]
        if hits:
            print("the --thesis sentence breaks house style; fix it and rerun:")
            for h in hits:
                print()
                print("  rule     %s" % h.rule)
                print("  matched  %r" % h.matched)
                for line in (h.why or "").strip().splitlines():
                    print("  why      %s" % line.strip())
            print()
            print("state the finding directly; the full rule text with bad/good")
            print("examples is in config/style_rules.md")
            return 1

    # ── Chart claim chosen for the thesis, not positionally (BQ3) ──────
    chart_slots = [n for n, e in mapping.elements.items() if isinstance(e, ChartElement)]
    picked = None
    chart_info = None
    if chart_slots and series_ids:
        # shared chartability filter (owner ruling 2026-09-06): the same
        # judgement render enforces, applied BEFORE the picker chooses -
        # an unchartable claim never enters the candidate list (p06/c207:
        # the picker chose a 5x3 comparison the renderer refuses)
        from engine.render import chartability_problem
        _unchartable = {}
        for cid in list(series_ids):
            _prob = chartability_problem(registry.require(cid))
            if _prob:
                _unchartable[cid] = _prob
                series_ids.remove(cid)
        for cid, _prob in _unchartable.items():
            print("excluded from chart candidates (render would refuse): "
                  "%s - %s" % (cid, _prob.split(".")[0]))
        if not series_ids:
            print("no chartable series remain among the page's claims - "
                  "the layout needs a different evidence shape")
            return 1
        raw_mapping = yaml.safe_load(Path(args.mapping).read_text(encoding="utf-8"))
        when_to_use = (raw_mapping.get("layouts", {}).get(args.layout, {}) or {}).get("when_to_use", "")
        print("running chart_picker ...")
        try:
            pick = call(
                "chart_picker",
                {"thesis": args.thesis, "layout": args.layout,
                 "when_to_use": when_to_use,
                 "series": [{"id": cid,
                             "text": registry.require(cid).text,
                             "shape": shape_table[cid],
                             "columns": registry.require(cid).columns,
                             "rows": list(registry.require(cid).rows)}
                            for cid in series_ids],
                 "shape_rules": SHAPES_FOR_THESIS},
                allowed_claim_ids=claim_ids,
                required_keys=("chart_claim", "thesis_shape", "layout_ok"),
                profiles_path=args.profiles,
                rules=rules,
                rendered=None,  # advisory text, not slide copy: inline-value checks off
                perimeters=perimeters,
                never_with=never_with,
            )
        except LLMError as exc:
            print("model layer failed: %s" % exc)
            return 1
        report_attempts(pick)
        picked = pick.data["chart_claim"]
        thesis_shape = pick.data["thesis_shape"]
        allowed = SHAPES_FOR_THESIS.get(thesis_shape, ())
        print("  thesis shape %s -> allowed data shapes %s" % (thesis_shape, list(allowed)))
        for cid in series_ids:
            verdict = "eligible" if shape_table[cid] in allowed else "rejected (%s)" % shape_table[cid]
            mark = " <- picked" if cid == picked else ""
            print("    %s %-16s %s%s" % (cid, shape_table[cid], verdict, mark))
        if picked not in series_ids:
            print("chart_picker chose %r, which is not among the series claims" % picked)
            return 1
        from engine.research import total_in_components
        picked_claim = registry.claims.get(picked)
        tot = total_in_components(dict(picked_claim.rows)) if picked_claim is not None and getattr(picked_claim, "type", "") == "series" else None
        if tot:
            print("chart claim %s carries a total row (%r = sum of the "
                  "others): a stacked chart would draw it DOUBLED and "
                  "chart-data-applied would still pass. Derive a "
                  "components-only cut first (the c241 -> c242 precedent)."
                  % (picked, tot))
            return 1
        if shape_table[picked] not in allowed:
            print("BLOCKED: %s is %s, but a %s thesis needs %s. Pick different "
                  "data or a different thesis" % (picked, shape_table[picked],
                                                  thesis_shape, list(allowed)))
            return 1
        print("  chart: %s -- %s" % (picked, pick.data.get("reason", "")))
        # Owner ruling 2026-09-09: the layout verdict is recorded whether it
        # passes or not (it used to print only on a negative)
        _ok = pick.data.get("layout_ok", True)
        picker_layout_reason = " ".join(str(pick.data.get("layout_reason", "")).split())
        print("  layout: %s %s -- %s" % (args.layout,
              "fits the thesis shape" if _ok else "MAY NOT FIT this thesis",
              picker_layout_reason))
        if not _ok:
            print("WARNING  layout %s may not fit this thesis: %s" % (args.layout, picker_layout_reason))
            log_layout_warning(args.layout, args.thesis, picker_layout_reason)
        chart_info = {
            "claim": picked,
            "text": registry.require(picked).text,
            "columns": registry.require(picked).columns,
            "series_rows": list(registry.require(picked).rows),
            "shows": pick.data.get("reason", ""),
        }
        print()

    try:
        title_max = slots.get("title", {}).get("max_chars", 160)
        print("running title_writer ...")
        # BZ1: the title is written FIRST now. Under thesis-first ordering
        # the title is the thesis sharpened - it no longer needs the body to
        # exist (the original run-second rationale), and writing it first
        # lets the filler see it and not restate its figures.
        titled = call(
            "title_writer",
            {
                "claims": claims,
                "genre": args.genre,
                "thesis": args.thesis,
                "chart": chart_info,
                "max_chars": title_max,
                **({"construction_hint": args.construction_hint}
                   if args.construction_hint else {}),
            },
            allowed_claim_ids=claim_ids,
            required_keys=("title",),
            profiles_path=args.profiles,
            rules=rules,
            rendered=renders,
            perimeters=perimeters,
            never_with=never_with,
        )
        report_attempts(titled)

        print("running filler ...")
        filler_payload = {"claims": claims, "layout": slots, "genre": args.genre,
                          "thesis": args.thesis,
                          "title": titled.data["title"]}
        if args.relation:
            filler_payload["relation"] = args.relation
        if chart_info:
            filler_payload["chart"] = chart_info
        required_slots = [k for k, v in slots.items()
                          if v.get("kind") == "text"
                          and k not in ("title", "footnote")]
        # NOTE: when a layout gains row parameterisation (layout_params),
        # slots of disabled rows must be excluded here. table_block has no
        # parameterisation, so all its slots are required.
        filled = call(
            "filler",
            filler_payload,
            allowed_claim_ids=claim_ids,
            required_keys=("slots",),
            required_slots=required_slots,
            profiles_path=args.profiles,
            rules=rules,
            rendered=renders,
            perimeters=perimeters,
            never_with=never_with,
        )
        report_attempts(filled)

    except LLMError as exc:
        print()
        print("model layer failed: %s" % exc)
        return 1

    spec = {
        "layout": args.layout,
        # owner ruling 2026-09-09: the layout choice travels with the page -
        # argument_shape from chart_picker (None on chartless pages),
        # layout_reason = the architect's reason plus chart_picker's verdict
        "argument_shape": thesis_shape,
        "layout_reason": "; ".join(x for x in (
            ("architect: " + args.layout_reason) if args.layout_reason else None,
            ("chart_picker: " + picker_layout_reason) if picker_layout_reason else None,
        ) if x) or None,
        "genre": args.genre,
        "claims": claim_ids,
        "audience": args.audience,
        "thesis": args.thesis,
        "title": titled.data["title"],
        "slots": dict(filled.data["slots"]),
        "footnote": "auto",
    }
    # The picked claim takes the first chart slot (BQ3); any further chart
    # slots (chart_full has two) take the remaining series in --use order.
    remaining = [c for c in series_ids if c != picked]
    assign = ([picked] if picked else []) + remaining
    for index, slot in enumerate(chart_slots):
        if index < len(assign):
            spec["slots"][slot] = {"claim": assign[index]}

    # A-table batch 2 (owner 2026-08-31): when_to_use preconditions that
    # code can at least coarsely judge. Warnings, not blocks - each names
    # its when_to_use source so the frame-locker can weigh it.
    def _sentences(t):
        import re as _re
        return len(_re.findall(r"[.!?]\s", str(t) + " "))
    if args.layout == "column_simple_with_insights":
        chart_id = next((v.get("claim") for v in spec["slots"].values()
                         if isinstance(v, dict) and v.get("claim")), None)
        cc = registry.claims.get(chart_id) if chart_id else None
        if cc is not None and getattr(cc, "type", "") == "series":
            labels = list(cc.rows) if cc.series_kind != "comparison" else \
                [str(c) for c in (list(cc.rows) if len(cc.columns) == 1 else cc.columns)]
            longest = max(labels, key=len) if labels else ""
            if len(longest) > 24:
                print("WARNING  category label %r is %d chars - when_to_use "
                      "says long labels want the bar variant (backlog); "
                      "logged" % (longest, len(longest)))
                log_layout_warning(args.layout, args.thesis,
                                   "long category label: %r" % longest)
    if args.layout == "table_block":
        for k, v in spec["slots"].items():
            if isinstance(v, str) and _sentences(v) >= 2:
                print("WARNING  cell %r carries %d sentences - when_to_use "
                      "says prose-paragraph cells want headed_columns"
                      % (k, _sentences(v)))
    if args.layout == "single_text_block":
        stmt = spec["slots"].get("statement", "")
        if isinstance(stmt, str) and _sentences(stmt) >= 2:
            # BLOCKING since 2026-09-07 (owner ruling, sweep #13):
            # when_to_use says ONE assertion and a rewrite is cheap.
            # ON RECORD (owner, same day): the understanding/reformulation
            # page had to take headed_columns BECAUSE this block cannot
            # carry several restated questions - the one place a multi-
            # sentence statement page is most at home. Possibly too tight;
            # re-judge when a SECOND live case appears, not before.
            print("BLOCKED  the statement carries %d sentences - "
                  "when_to_use wants ONE assertion; rewrite to one"
                  % _sentences(stmt))
            return 1

    # N22: snapshot the rendered value of every cited claim at write time,
    # so a later registry change can flag the prose written around the old
    # value (drift is checked spec-vs-registry; see engine/drift.py).
    from engine.drift import snapshot as _snapshot
    spec["snapshot"] = _snapshot(spec, registry)

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(
        yaml.safe_dump(spec, allow_unicode=True, sort_keys=False, width=88), encoding="utf-8"
    )

    print()
    print("title    %s" % spec["title"])
    def _notes(result):
        n = result.data.get("notes") or []
        return [n] if isinstance(n, str) else list(n)

    for note in _notes(filled) + _notes(titled):
        print("NOTE     %s" % note)
    print("spec     %s" % out)
    print()
    print("next     python3 engine/build_page.py %s --claims %s -o build/out.ppttc"
          % (out, args.claims))
    return 0


if __name__ == "__main__":
    sys.exit(main())
