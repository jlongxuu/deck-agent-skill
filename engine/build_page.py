#!/usr/bin/env python3
"""Single page entry point.

    python engine/build_page.py examples/spec_cover_test.yaml \
        --claims qa/fixtures/claims_demo \
        --mapping brand/dwdg/mapping.yaml \
        -o build/out.ppttc

Writes two files:

    out.ppttc        the think-cell payload. Open it with the template closed
    out.slots.json   the text payload, consumed by engine/postprocess.py

Template resolution
-------------------
Phase 0 finding F1: think-cell resolves the .ppttc `template` field against the
directory holding the .ppttc, and nothing else. A bare filename therefore only
works when template and .ppttc sit in the same folder, which conflicts with the
rule that output must live apart from the brand pack.

So the template path is rewritten on the way out. `template_file` in
mapping.yaml stays relative to the mapping, and this module converts it into
something think-cell can follow from wherever the .ppttc lands:

    --template-path copy       copy the template into a scratch directory
                               beside the .ppttc and point at the copy
                               (default)
    --template-path relative   a path from the output directory
    --template-path absolute   a fully resolved path

Why `copy` is the default
-------------------------
Finding F9: running a .ppttc while its template is open in PowerPoint makes
think-cell write into the template in place. The template is the brand pack,
and the damage is silent.

Every other defence against F9 is a person remembering to close a window. This
one is structural. When the .ppttc names a throwaway copy, the brand pack is
not the write target and cannot become one, whatever is open at the time. The
copy is deleted when the build finishes.

It goes in a subdirectory rather than beside the .ppttc so that the scratch
file never collides with anything a person put in the output directory, and so
that cleaning up is removing one directory rather than guessing which loose
.pptx was ours. The `template` field names it by absolute path, which survives
the .ppttc being moved and avoids relying on think-cell resolving a relative
path through a subdirectory.

The copy is kept after the build, not deleted. A .ppttc whose template has been
removed loads no better than one that never had it, and the .ppttc outlives the
build: it is what a person opens when the automated path fails. Deleting the
copy produced exactly that failure once, and it is the subject of section 8 of
the revision note. Clearing the copies is the output directory's business, and
`demo_reset.sh` does it along with everything else under `build/`.

`relative` and `absolute` both point at the brand pack itself and reopen the
F9 exposure. They remain for the cases that need them: inspecting exactly what
a template path resolves to, or handing someone a .ppttc that must follow a
template they already have.

The middle step needs PowerPoint, which has no think-cell command line on
macOS. `open out.ppttc` is equivalent to double-clicking, and `--fill` runs
that plus the save through engine/fill_chart.py so no person is involved.
"""

import argparse
import json
import os
import shutil
import sys
import textwrap
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from engine.gates import collect_claims_used, format_report, run_gates  # noqa: E402
from engine.research import load_registry  # noqa: E402
from engine.style import load_style_rules  # noqa: E402


def promote_staged(staged, final):
    """The ONLY write to a .final path (incident 2026-09-03: apply_page
    used to write the text stage straight onto the final name, so a later
    table refusal left a text-only page wearing .final AND clobbered the
    previous green final). Atomic rename, called after the last
    verification passes - a refused build leaves the staged copy in
    _work/ and never touches an existing final."""
    import os
    os.replace(str(staged), str(final))
from engine.render import render_page, to_ppttc  # noqa: E402
from engine.resolve import (  # noqa: E402
    defer_digit_adjacent_markers,
    build_footnote,
    notes_in_use,
    qualifications_in_use,
    resolve_to_runs,
)
from schemas.models import BrandPack, PageSpec  # noqa: E402


def load_spec(path):
    raw = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    return PageSpec(**raw)


def load_brand_pack(path):
    raw = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    return BrandPack(**raw)


# Where a copied template lives, relative to the .ppttc. Named so that it reads
# as disposable to anyone who finds it, and so cleanup removes a directory
# rather than hunting for a loose .pptx among the build output.
SCRATCH_DIR = "_template"


def resolve_template(template_file, mapping_path, out_path, mode):
    """Return (value for the .ppttc `template` field, the copy directory or None).

    In `copy` mode the template is duplicated into a scratch directory next to
    the .ppttc and the field points there, so the brand pack is never the file
    think-cell writes into. See the F9 note in the module docstring.
    """
    source = (Path(mapping_path).resolve().parent / template_file).resolve()
    # Owner ruling 2026-09-07: a template is consumed only if its bytes
    # match the split provenance sidecar AND the master it was split from
    # carries a valid human stamp. Structural, not disciplinary.
    from engine.verify_stamp import require_template_provenance
    require_template_provenance(source)
    if not source.exists():
        raise FileNotFoundError(
            "template not found: %s\n"
            "mapping.yaml template_file is resolved relative to the mapping file"
            % source
        )
    out_dir = Path(out_path).resolve().parent

    if mode == "absolute":
        return str(source), None
    if mode == "copy":
        scratch = out_dir / SCRATCH_DIR
        scratch.mkdir(parents=True, exist_ok=True)
        copied = scratch / source.name
        shutil.copy2(source, copied)
        # copy2 carries extended attributes, including com.apple.quarantine
        # stamped on files written by sandboxed tooling. A quarantined
        # template makes PowerPoint's own sandbox raise "Grant File Access"
        # on the first ppttc that names it - and deny silently after the
        # dialog is dismissed, which reads as a fill timeout. Strip it;
        # best-effort, absence is fine.
        try:
            import subprocess
            subprocess.run(["xattr", "-d", "com.apple.quarantine", str(copied)],
                           capture_output=True)
        except OSError:
            pass
        # Absolute, not `_template/master.pptx`. Two reasons. It survives the
        # .ppttc being moved, and it avoids depending on think-cell resolving a
        # relative path through a subdirectory, which nothing here has tested.
        return str(copied), scratch
    try:
        return str(Path(*[".."] * 0) / source.relative_to(out_dir)), None
    except ValueError:
        import os

        return os.path.relpath(source, out_dir), None



def _slot_order(spec, mapping):
    """Slot names in reading order, for footnote numbering.

    Explicit `order` in the mapping wins. Anything without one falls in after
    the ordered slots, in mapping declaration order, so a brand pack that never
    sets `order` still numbers deterministically.
    """
    named = [s for s in spec.slots if s in mapping.elements]
    with_order = [s for s in named if getattr(mapping.elements[s], "order", None) is not None]
    without = [s for s in named if s not in with_order]
    with_order.sort(key=lambda s: mapping.elements[s].order)
    return ["title"] + with_order + without


def _claims_in_reading_order(spec, mapping, registry):
    """Claim ids in the order a reader meets them on the finished slide."""
    from engine.resolve import REFERENCE

    ordered = []
    for slot in _slot_order(spec, mapping):
        value = spec.title if slot == "title" else spec.slots.get(slot)
        if value is None:
            continue
        if isinstance(value, str):
            ordered.extend(REFERENCE.findall(value))
        elif isinstance(value, dict) and "claim" in value:
            ordered.append(value["claim"])
        elif hasattr(value, "claim"):
            ordered.append(value.claim)
        elif isinstance(value, list):
            for block in value:
                block = block if isinstance(block, dict) else block.model_dump()
                if block.get("claim"):
                    ordered.append(block["claim"])
                if block.get("text"):
                    ordered.extend(REFERENCE.findall(block["text"]))
    # Declared-only claims (spec.claims beyond the inline references) join
    # at the end: they get a sources entry and a number, but no sentence
    # sits under their marker - the page-level cost the 2026-08-31 ruling
    # accepts for text layouts whose slots cannot declare per block.
    for cid in getattr(spec, "claims", None) or []:
        if cid not in ordered:
            ordered.append(cid)
    return ordered


def _resolve_spec_text(spec, registry, title_slot="title"):
    """Substitute references and attach footnote markers, slot by slot.

    Every text slot becomes a run list, because a marker needs its own run.

    `title_slot` is the slot the conclusion PRINTS in, overwritten with the
    resolved conclusion. None means no slot carries it: single_text_block's
    "title" element is the section LABEL and the conclusion prints in the
    statement instead (owner order 2026-09-17). spec.title is resolved
    either way - the gates read it.
    """
    title_runs = resolve_to_runs(spec.title, registry)
    spec.title = "".join(r["text"] for r in title_runs if not r.get("superscript"))
    if title_slot:
        spec.slots[title_slot] = [{"style": "body", "runs": title_runs}]

    for slot, value in list(spec.slots.items()):
        if title_slot and slot == title_slot:
            continue
        if isinstance(value, str):
            spec.slots[slot] = [{"style": "body", "runs": resolve_to_runs(value, registry)}]
        elif isinstance(value, list):
            blocks = []
            for block in value:
                block = block if isinstance(block, dict) else block.model_dump(exclude_none=True)
                if block.get("text"):
                    block["runs"] = resolve_to_runs(block.pop("text"), registry)
                _nm = block.pop("note_mark", None)
                if _nm:
                    # the note's number, raised where the note applies (Seb,
                    # 2026-10-08). defer_digit_adjacent_markers keeps it off
                    # the back of a digit, where it would read as an exponent.
                    block["runs"] = defer_digit_adjacent_markers(
                        list(block.get("runs") or []) + [{"text": str(_nm), "superscript": True}])
                blocks.append(block)
            spec.slots[slot] = blocks
    return spec


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("spec")
    parser.add_argument("--ensure-slidenum", action="store_true",
                        help="clone the layout's slide-number placeholder "
                             "when the slide lacks one (cover layouts have "
                             "none; then this is a no-op)")
    parser.add_argument("--claims", required=True, help="claims directory")
    parser.add_argument("--deck-context", action="store_true",
                        help=argparse.SUPPRESS)  # set by build_deck only
    parser.add_argument("--direct-run", action="store_true",
                        help="acknowledge this run is OUTSIDE a deck: the "
                             "storyline/deck-layer gates (M4 binding, "
                             "relation vocab, footnote-capability, frame "
                             "lock, snapshot/drift, cross-page checks) do "
                             "NOT run here. The bypass is stamped into the "
                             "as-built manifest (owner ruling 2026-09-04, "
                             "mechanizing revision #124's convention)")
    parser.add_argument("--table", help="table-spec binding (M4): build a "
                        "native table from the confirmed table claim "
                        "extracted under this spec (data_table layouts)")
    parser.add_argument("--table-columns", default="",
                        help="comma-separated column keys to show; empty = "
                        "all spec columns except the grouping column")
    parser.add_argument("--table-rows", default="",
                        help="comma-separated entity names to KEEP (page-"
                        "level row projection, owner ruling 2026-09-04); "
                        "empty = every row. The claim keeps all rows - "
                        "moving a row off one page is a display decision")
    parser.add_argument(
        "--ignore-gates",
        action="store_true",
        help="write output even when a gate blocks. For debugging only",
    )
    parser.add_argument(
        "--standalone",
        action="store_true",
        help="one page from a page_intent, outside any deck (owner ruling "
             "2026-09-10): audit-class gates (run-context, tier, client-"
             "audience conditionals, source depth, insight-without-reference, "
             "registry-premised checks) REPORT instead of blocking; brand-"
             "class gates (fonts, footer, number format, internal language, "
             "title rules, brand, chart reconciliation) block as always. "
             "Not --ignore-gates: nothing is silenced, and without this flag "
             "behaviour is unchanged",
    )
    parser.add_argument("--mapping", default="brand/dwdg/mapping.yaml")
    parser.add_argument("-o", "--out", default="build/out.ppttc")
    parser.add_argument("--style", default="config/style_rules.md")
    parser.add_argument(
        "--template-path",
        choices=["copy", "relative", "absolute"],
        default="copy",
        help="how the .ppttc refers to the template. copy is the default and "
             "makes finding F9 unreachable. See module docstring",
    )
    parser.add_argument(
        "--fill",
        action="store_true",
        help="run PowerPoint to fill the chart, then finish the text. Needs "
             "PowerPoint and think-cell on this machine, which is why it is "
             "off by default",
    )
    parser.add_argument(
        "--filled",
        help="where to save the deck think-cell produces. Defaults to "
             "<out>.filled.pptx. Only used with --fill",
    )
    parser.add_argument(
        "--final",
        help="where to write the finished page. Defaults to <out>.final.pptx. "
             "Only used with --fill",
    )
    parser.add_argument(
        "--preview", default=None,
        help="write a PNG of the finished page here (PowerPoint PDF export "
             "rendered, chart bodies drawn, no clipboard; falls back to Quick "
             "Look and says so). Only used with --fill",
    )
    parser.add_argument(
        "--fill-timeout", type=int, default=None,
        help="seconds to wait for think-cell to open the .ppttc (default: "
             "fill_chart's 120). Measured 2026-09-10: 201 s with a user "
             "document already open in PowerPoint. Only used with --fill",
    )
    parser.add_argument(
        "--lang",
        default="en-US",  # A6 ruling 2026-09-04, follows postprocess.TEXT_LANG
        help="language stamped on every generated run, for the text pass. The "
             "template inherits fr-FR on some paragraphs, which makes "
             "PowerPoint underline English copy. Only used with --fill",
    )
    args = parser.parse_args()

    spec = load_spec(args.spec)
    registry = load_registry(args.claims)
    # run-context guard (owner ruling 2026-09-04): for days every
    # acceptance page was built by direct invocation and read as if the
    # full gate stack had passed, while the deck layer never ran. A run
    # outside a deck now requires the explicit acknowledgement flag.
    if not args.deck_context and not args.direct_run and not args.standalone:
        print("this is a DIRECT run (no deck context): the storyline/deck-")
        print("layer gates do not run here. If that is intended, rerun with")
        print("--direct-run - the bypass will be stamped into the as-built")
        print("manifest. build_deck sets its own context flag.")
        return 12
    if args.standalone and not args.deck_context:
        # audit-class (owner 2026-09-10): the run-context guard reports
        print("WARN    [run-context] STANDALONE run, no deck context: the "
              "storyline/deck-layer gates do not run here (audit-class, "
              "standalone: reported, not blocked); stamped into the manifest")

    brand = load_brand_pack(args.mapping)
    mapping = brand.require(spec.layout)

    # A layout with no chart slot never needs think-cell: there is nothing for
    # a .ppttc to fill, and the PowerPoint round trip would only copy the
    # template. Most layouts in the brand pack are like this (cover_title,
    # bio_profile, left_rail_menu, ...), so it is a first-class path, not a
    # special case:
    #
    #     charts   spec -> .ppttc -> think-cell fill -> postprocess -> final
    #     no chart spec -> template copy ------------> postprocess -> final
    #
    # The second line is pure python-pptx and runs without PowerPoint,
    # AppleScript or sandbox grants.
    chartless = not mapping.chart_elements()

    # Element-count parameters (BE4/BG1). The effective mapping carries the
    # scaled capacities so the gates and the renderer judge against the
    # geometry the page will actually have; the template copy is rewritten
    # to match further down.
    from engine.layout_params import (
        apply_geometry, effective_mapping, read_params_config, requested_n,
    )

    params_cfg = read_params_config(args.mapping)
    param_n = requested_n(spec, params_cfg, spec.layout)
    if param_n is not None:
        mapping = effective_mapping(mapping, spec.layout, params_cfg, param_n)

    # Table job (data_table layouts): resolve the binding and validate
    # EVERY cell before anything is rendered - one refusal lists all
    # problems at once (design_table_layout.md s4).
    table_job = None
    content_job = None
    region_el = mapping.table_region()
    if region_el and not args.table and getattr(spec, "content_table", None):
        # standalone content table (owner ruling 2026-09-11): the spec
        # carries the table's words, the builder computes the geometry
        content_job = {
            "region": region_el.shape_name,
            "table": spec.content_table,
            "style": ((yaml.safe_load(Path(args.mapping).read_text(encoding="utf-8"))
                       ["layouts"][spec.layout].get("table_style") or {}).get("content")),
            "size": int(getattr(spec, "content_pt", None) or 12),
            # the table's left edge follows the title on a table-only page; beside a
            # chart (chart_with_table, 2026-09-15) the region's own left edge holds
            "align_left_to": (None if any(getattr(e, "kind", "") == "chart" for e in mapping.elements.values())
                              else getattr(mapping.elements.get("title"), "shape_name", None)),
        }
    elif region_el and not args.table:
        print("layout %r carries a table region but no --table binding "
              "was given (M4: the page line names its spec)" % spec.layout)
        return 1
    if args.table:
        if region_el is None:
            print("--table given but layout %r has no table_region "
                  "element" % spec.layout)
            return 1
        from engine.build_table import (
            find_table_claim, selected_columns, selected_rows,
            table_reference_claims, validate_table,
        )
        try:
            tclaim = find_table_claim(registry, args.table)
            tcols = selected_columns(
                tclaim, [c for c in args.table_columns.split(",") if c])
        except ValueError as exc:
            print("table binding refused: %s" % exc)
            return 1
        # the FULL claim is validated (its integrity is row-independent);
        # the row projection applies after, to what the page shows
        tproblems = validate_table(tclaim, tcols, registry)
        try:
            _rows_kept = selected_rows(
                tclaim, [r.strip() for r in args.table_rows.split(",")
                         if r.strip()])
        except ValueError as exc:
            print("table binding refused: %s" % exc)
            return 1
        if len(_rows_kept) != len(tclaim.rows):
            _off = sorted({row.key[0] for row in tclaim.rows}
                          - {row.key[0] for row in _rows_kept})
            print("table rows   %d of %d shown - off this page: %s "
                  "(claim keeps all rows)"
                  % (len(_rows_kept), len(tclaim.rows), ", ".join(_off)))
            tclaim = tclaim.copy(update={"rows": _rows_kept})
        # tbv audience gate (owner 2026-09-03): to_be_verified markers
        # may not reach a CLIENT deliverable - they are the research's
        # own unverified flags. Internal/acceptance pages show them.
        if str(getattr(spec, "audience", "client")).lower().endswith("client"):
            tbv_cells = ["%s.%s" % (row.key[0], c.key)
                         for row in tclaim.rows for c in tcols
                         for cell in [row.cells.get(c.key)]
                         if cell is not None and cell.kind == "empty"
                         and cell.reason == "to_be_verified"]
            if tbv_cells:
                _tbv_msg = ("tbv on a CLIENT page: %s - to_be_verified is the "
                            "research's own unverified flag and may not ship to "
                            "a client; verify the cells or keep the page internal"
                            % tbv_cells)
                if args.standalone:  # audit-class (owner 2026-09-10)
                    print("WARN    [tbv-client] [audit-class, standalone: "
                          "reported, not blocked] " + _tbv_msg)
                else:
                    tproblems.append(_tbv_msg)
        if tproblems:
            print("table %s refused, %d problem(s):" % (args.table, len(tproblems)))
            for tp in tproblems:
                print("  BLOCK %s" % tp)
            return 1
        table_job = {"claim": tclaim, "columns": tcols,
                     "region": region_el.shape_name,
                     "style": (yaml.safe_load(Path(args.mapping).read_text(
                         encoding="utf-8"))["layouts"][spec.layout]
                         .get("table_style"))}

    # Gates run before rendering. A blocked page should not reach a .ppttc at
    # all, so that a broken build cannot be double-clicked by accident.
    rules = load_style_rules(args.style) if Path(args.style).exists() else None
    report = run_gates(spec, registry, rules, standalone=args.standalone)
    print(format_report(report))
    print()
    if not report.ok() and not args.ignore_gates:
        print("no output written. Fix the blocks above, or pass --ignore-gates")
        return 1

    # Collect before substitution. Resolving {{c201}} into "6.48 Mt" erases the
    # reference, so a later scan would only ever find chart claims and the
    # footnote would silently drop every source cited in prose.
    claims_used = _claims_in_reading_order(spec, mapping, registry)
    if table_job:
        from engine.build_table import table_reference_claims as _trc
        claims_used = claims_used + [
            c for c in _trc(table_job["claim"], table_job["columns"])
            if c not in claims_used]
    if content_job:
        # cell references of a content table (owner order 2026-09-17): they
        # join the numbering after the slots, row-major, so their sources
        # get a footnote number; a table without references adds nothing
        from engine.resolve import REFERENCE as _REF_C
        _cell_refs = [c for row in (content_job["table"].get("cells") or []) for cell in row
                      for f in (cell if isinstance(cell, list) else [cell]) if isinstance(f, str)
                      for c in _REF_C.findall(f)]
        claims_used = claims_used + [c for c in _cell_refs if c not in claims_used]
    if content_job:
        content_job["registry"] = registry

    # the conclusion goes into the slot that PRINTS it. A layout whose
    # "title" element is a section label (single_text_block) keeps the label
    # there and carries the conclusion in its statement slot instead.
    _t_el = (getattr(mapping, "elements", None) or {}).get("title")
    _t_slot = None if getattr(_t_el, "role", None) == "section_label" else "title"
    spec = _resolve_spec_text(spec, registry, title_slot=_t_slot)

    # `footnote: auto` wins. It used to stand aside for a footnote already in
    # the slots, which meant a hand written sources line quietly replaced the
    # numbered markers and the per source hyperlinks with flat text. Nothing
    # reported it, because a footnote was present. The replacement is now
    # announced rather than either silently skipped or silently applied.
    footnote_notices = []
    footnote_extend = None
    footnote_shrunk = None
    suppressed_ids = [sup.claim for sup in
                      (getattr(spec, "suppress_notes", None) or [])]
    for sup in getattr(spec, "suppress_notes", None) or []:
        # printed on EVERY build (owner constraint 2026-09-03): the
        # consequence of suppressing a mandatory note never goes silent
        print("SUPPRESSED  mandatory note suppressed on this page: "
              "%s - %s (by %s, %s)" % (sup.claim, sup.reason, sup.by, sup.at))
    if spec.footnote == "auto":
        auto = build_footnote(claims_used, registry,
                              suppress=suppressed_ids,
                              numbered_notes=list(getattr(spec, "numbered_notes", None) or []))
        if auto:
            # Footnote-zone capacity (owner three-tier ruling 2026-09-03):
            # Sources and MANDATORY notes are the same kind of thing (the
            # reader misreads the figures without them) - never machine-
            # deleted; ordinary notes go first, whole line, reported;
            # if the required set alone exceeds the box, the PAGE refuses.
            fn_el = mapping.elements.get("footnote")
            if fn_el is not None and getattr(fn_el, "shape_name", None):
                from pptx import Presentation as _P

                from engine.resolve import fit_footnote
                _tpl = (Path(args.mapping).resolve().parent
                        / mapping.template_file)
                _sh = next((x for x in _P(str(_tpl)).slides[0].shapes
                            if x.name == fn_el.shape_name), None)
                if _sh is not None:
                    from engine.resolve import (FOOTNOTE_LINE_EMU,
                                                fit_footnote)
                    _req = notes_in_use(claims_used, registry,
                                        suppress=suppressed_ids)
                    # standalone (owner ruling 2026-09-10): fit against the
                    # mapping's corrected width, and write that width later
                    _fn_w = _sh.width
                    _w_override = getattr(fn_el, "width_emu", None) \
                        if getattr(args, "standalone", False) else None
                    if _w_override:
                        _fn_w = int(_w_override)
                    from engine.text_metrics import theme_typefaces as _tt
                    _fn_face = (_tt(_tpl) or {}).get("minor")
                    auto, _lines, verdict = fit_footnote(
                        auto, _fn_w, _sh.height, required_notes=_req, typeface=_fn_face)
                    if _w_override and verdict == "fits":
                        footnote_extend = {"shape": fn_el.shape_name,
                                           "height_emu": int(_sh.height),
                                           "lines": _lines, "overflow_emu": 0,
                                           "width_emu": _fn_w}
                        print("footnote    box width set to %d EMU (right edge %d, clear "
                              "of the copyright line; standalone)" % (_fn_w, _sh.left + _fn_w))
                    if verdict == "extend":
                        _need_h = _lines * FOOTNOTE_LINE_EMU + 24000
                        _bottom = _sh.top + _need_h
                        _over = max(0, _bottom - 6858000)
                        footnote_extend = {"shape": fn_el.shape_name,
                                           "height_emu": _need_h,
                                           "lines": _lines,
                                           "overflow_emu": _over}
                        if _w_override:
                            footnote_extend["width_emu"] = _fn_w
                        if _over > 0 and getattr(args, "standalone", False):
                            # Owner ruling 2026-09-10 (standalone only): after
                            # abbreviate -> extend, an overflow past the slide
                            # edge is absorbed by CUTTING THE NOTES TEXT, the
                            # original goes to the log and the tool return;
                            # sources and links never move. Old path unchanged.
                            from engine.resolve import shrink_footnote_notes
                            # the constraint is the slide edge itself: the
                            # 24000 EMU inner padding yields before a note does
                            # (first run dropped a whole mandatory note over
                            # 0.5 pt of padding - measured 2026-09-10)
                            _room = 6858000 - _sh.top
                            _max_lines = max(1, int(_room // FOOTNOTE_LINE_EMU))
                            _shr = shrink_footnote_notes(auto, _fn_w, _max_lines, typeface=_fn_face)
                            if _shr is not None:
                                auto, _lines, _orig, _kept = _shr
                                _need_h = min(_lines * FOOTNOTE_LINE_EMU + 24000, _room)
                                _over = max(0, _sh.top + _need_h - 6858000)
                                footnote_extend.update({"height_emu": _need_h,
                                                        "lines": _lines,
                                                        "overflow_emu": _over})
                                footnote_shrunk = {"original": _orig, "kept": _kept}
                                print("footnote    note text SHORTENED to fit the "
                                      "page (standalone rule 2026-09-10; sources "
                                      "and links untouched; %d line(s))" % _lines)
                                print("            original: %s" % _orig)
                                print("            kept:     %s" % (_kept or "(notes line dropped)"))
                        if _over > 0 and getattr(args, "standalone", False):
                            # still over the edge with nothing left to cut in
                            # the notes: shorten the SOURCE LABELS (never a
                            # source, never a link) - owner ruling 2026-09-10
                            from engine.resolve import shorten_source_labels
                            _room = 6858000 - _sh.top
                            _max_lines = max(1, int(_room // FOOTNOTE_LINE_EMU))
                            _sl = shorten_source_labels(
                                registry, claims_used, _fn_w, _max_lines,
                                suppress=suppressed_ids, typeface=_fn_face,
                                numbered_notes=list(getattr(spec, "numbered_notes", None) or []))
                            if _sl is not None:
                                auto, _lines, _changes = _sl
                                _need_h = min(_lines * FOOTNOTE_LINE_EMU + 24000, _room)
                                _over = max(0, _sh.top + _need_h - 6858000)
                                footnote_extend.update({"height_emu": _need_h,
                                                        "lines": _lines,
                                                        "overflow_emu": _over})
                                footnote_shrunk = dict(footnote_shrunk or {})
                                footnote_shrunk["labels"] = [
                                    {"source": k, "original": o, "kept": n} for k, o, n in _changes]
                                print("footnote    source labels SHORTENED to fit the page "
                                      "(standalone rule 2026-09-10; no source and no link "
                                      "dropped; %d line(s))" % _lines)
                                for k, o, n in _changes:
                                    print("            %s: %s -> %s" % (k, o, n))
                        if _over > 0 and getattr(args, "standalone", False):
                            # Owner order 2026-10-09: measured on the theme
                            # font, the footnote still runs off the page with
                            # nothing left to shorten. A page whose sources do
                            # not fit is not a page; say by how much and what
                            # the ways out are, and build nothing.
                            print("the footnote does not fit the page. Measured on %s at %gpt it needs %d line(s), "
                                  "%.1f pt more than the room between the footnote box and the bottom of the slide, "
                                  "after the notes and the source labels were already shortened as far as they go."
                                  % (_fn_face or "the character model", 8.0, _lines, _over / 12700))
                            print("Three ways out, all of them the consultant's call: cite fewer sources on this page "
                                  "(a source carried by one row only may belong on the page that argues it); split the "
                                  "table across two pages; or shorten the source labels in the deck store, which the "
                                  "footnote prints verbatim (at most three words each).")
                            print("nothing was built.")
                            return 7
                        if _over > 0 or not getattr(args, "standalone", False):
                            print("WARNING     footnote box EXTENDS to %d "
                                  "line(s) (%d EMU): sources and mandatory "
                                  "notes always stay, font locked 8pt (owner "
                                  "2026-09-03). Bottom exceeds the slide edge "
                                  "by %d EMU (%.1f pt) - page goes on the "
                                  "MANUAL FINISH list; the consultant owns "
                                  "the final layout call."
                                  % (_lines, _need_h, _over, _over / 12700))
                        else:
                            print("footnote    box extended to %d line(s) inside "
                                  "the page" % _lines)
            # --- restored 2026-09-03 after the splice regression: the
            # 2026-09-02 string-splice cut the three blocks below, so the
            # assembled footnote never reached the slots and the template
            # residual shipped. The restore is verified ON THE FILE by
            # postprocess.verify_written (footnote is back in its
            # denominator) and by the marker-reconciliation QA.
            if "footnote" in spec.slots:
                footnote_notices.append(
                    "footnote: auto replaced the footnote written into the "
                    "spec. The assembled line carries numbered markers and "
                    "one hyperlink per source; the written one did not. Set "
                    "footnote to the text itself, not to auto, if the "
                    "written line was intended"
                )
            spec.slots["footnote"] = auto
        elif "footnote" in spec.slots:
            footnote_notices.append(
                "footnote: auto resolved to no sources, so the footnote "
                "written into the spec was kept as written"
            )

    render = render_page(spec, mapping, registry.claims)
    render.slots.setdefault("warnings", []).extend(footnote_notices)
    if getattr(spec, "suppress_notes", None):
        render.slots["suppressed_notes"] = [
            sup.model_dump() for sup in spec.suppress_notes]
    if footnote_extend:
        render.slots["footnote_extend"] = footnote_extend
    if footnote_shrunk:
        render.slots["footnote_shrunk"] = footnote_shrunk
    # the series locator strip travels with the slots, like the row-stack job
    _ss = getattr(spec, "series_strip", None)
    if _ss and _ss.get("members"):
        render.slots["series_strip"] = dict(_ss)
    _rs_cfg = getattr(mapping, "row_stack", None)
    if _rs_cfg:
        # the page's content size, when the spec carries one (standalone,
        # 2026-09-14): the stack is measured at the size the text is set in,
        # chars per line scaled from the mapping's font_pt
        _rs_pt = float(getattr(spec, "content_pt", None) or _rs_cfg.get("font_pt", 12))
        # chars per line come from each row shape's text width at fill time
        # (owner order 2026-09-16, engine/text_metrics.cpl_for_width)
        render.slots["row_stack_job"] = {
            "rows": [[{"shape": mapping.elements[k].shape_name} for k in pair] for pair in _rs_cfg["rows"]],
            "gap_emu": int(_rs_cfg.get("gap_emu", 165600)),
            "headroom_lines": int(_rs_cfg.get("headroom_lines", 1)),
            "font_pt": _rs_pt,
            "inset_emu": int(_rs_cfg.get("inset_emu", 178500)),
            "footnote_shape": getattr(mapping.elements.get("footnote"),
                                      "shape_name", None),
            "footer_rule_emu": getattr(spec, "footer_rule_emu", None),
            "bottom_margin_emu": getattr(spec, "bottom_margin_emu", None) or 455011,
        }
    if footnote_extend:
        # (2026-09-14: this note sat inside the row-stack branch and read a
        # None footnote_extend on every row-stack page without an overflow)
        render.slots.setdefault("manual_finish", []).append(
            "footnote box extends %d line(s), %d EMU past the slide edge "
            "- consultant arranges the final layout (owner rule "
            "2026-09-03; nothing was deleted)"
            % (footnote_extend["lines"], footnote_extend["overflow_emu"]))

    out = Path(args.out)
    if chartless and out.suffix == ".ppttc":
        # The default -o still says .ppttc; the artifact here is a .pptx.
        out = out.with_suffix(".pptx")
    out.parent.mkdir(parents=True, exist_ok=True)

    if chartless:
        # The output IS the template copy. F9 cannot arise: think-cell is
        # never invoked, and the brand pack is only ever the copy source.
        # NAMING-TRAP fix (owner ruling 2026-09-03, plan A+B): the copy
        # lives in a _work/ subdirectory and is DELETED after a verified
        # final - a template copy named like the deliverable made the
        # owner open a blank page. The final and slots.json keep their
        # original flat locations. CHART-chain intermediates (.ppttc,
        # filled.pptx) are NOT moved and must stay FLAT in pp_io:
        # PowerPoint opens those, and macOS sandbox grants are PER
        # DIRECTORY (SETUP s5.1) - moving them re-triggers the grant
        # dialog on every new subdirectory. Do not "tidy" them into
        # _work/ later; this comment is the fence.
        source = (Path(args.mapping).resolve().parent / mapping.template_file).resolve()
        if not source.exists():
            raise FileNotFoundError(
                "template not found: %s\n"
                "mapping.yaml template_file is resolved relative to the mapping file"
                % source
            )
        work_dir = out.parent / "_work"
        work_dir.mkdir(parents=True, exist_ok=True)
        work_copy = work_dir / out.name
        shutil.copy2(source, work_copy)
        template_value = str(source)
        if param_n is not None:
            # regression 2026-09-04: when the chartless copy moved to
            # _work/, this call kept pointing at the OLD flat `out` -
            # geometry was applied to a stale leftover while the chain
            # continued on the untouched work copy. The target is the
            # file the chain actually uses.
            apply_geometry(work_copy, spec.layout, params_cfg, param_n)
            kind = params_cfg[spec.layout]["kind"]
            print("layout_params %s=%d applied to the template copy" % (kind, param_n))
            # verify against the file the chain continues with (standing
            # rule): the requested unit count must actually be there
            from engine.layout_params import verify_geometry
            verify_geometry(work_copy, spec.layout, params_cfg, param_n)
            print("layout_params geometry verified on %s" % work_copy)
    else:
        work_copy = None
        template_value, _template_copy_dir = resolve_template(
            mapping.template_file, args.mapping, out, args.template_path
        )
        if param_n is not None:
            # a chart layout with a unit count (chart_over_cards at 2 or 3
            # cards, 2026-09-17): the geometry goes onto the COPY think-cell
            # fills, never onto the brand file. Only `copy` mode has such a
            # file; the other modes point think-cell at the source itself.
            if _template_copy_dir is None:
                print("layout_params BLOCK %s=%d on a chart layout needs --template-path copy "
                      "(the geometry cannot be written into the brand pack's template)"
                      % (params_cfg[spec.layout]["kind"], param_n))
                return 3
            apply_geometry(Path(template_value), spec.layout, params_cfg, param_n)
            print("layout_params %s=%d applied to the template copy think-cell fills"
                  % (params_cfg[spec.layout]["kind"], param_n))
            from engine.layout_params import verify_geometry
            verify_geometry(Path(template_value), spec.layout, params_cfg, param_n)
            print("layout_params geometry verified on %s" % template_value)
        render.ppttc_element["template"] = template_value

        # the think-cell contract, checked here before the file exists
        # (owner ruling 2026-09-15: a bad cell is refused in our words,
        # never as a think-cell dialog)
        from engine.render import validate_ppttc
        _pp_problems = validate_ppttc(to_ppttc([render]))
        if _pp_problems:
            print("ppttc       BLOCK the .ppttc breaks the think-cell contract, nothing handed over:")
            for _x in _pp_problems[:8]:
                print("  " + _x)
            return 3
        out.write_text(
            json.dumps(to_ppttc([render]), ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        print("ppttc       contract check PASS (every data cell null or one of string / number / percentage / date)")

    # SLOT-SET RECONCILIATION (owner order 2026-09-03, the footnote
    # splice regression): every text element the MAPPING declares must
    # appear in the payload, or the build refuses. The denominator is
    # the mapping - a brand file this build never writes - so it cannot
    # be silently shrunk by the very payload it checks (the footnote
    # fell out of every downstream check's denominator precisely because
    # those checks measured the payload against itself). The only
    # legitimate absence is a footnote that assembled to ZERO sources,
    # and that absence is REPORTED, never silent.
    declared = {el.shape_name for el in mapping.text_elements().values()}
    filled = set(render.slots.get("shapes") or {})
    # a shape the page removes on build (table_block unused rows) is not a
    # slot: it is verified GONE from the file by verify_written instead
    removed = set(render.slots.get("remove") or [])
    # a clone-only element (fifth profile row) is a slot only on the page
    # that clones it; elsewhere its shape does not exist by design
    _cloned_to = {c["to"] for c in (getattr(spec, "clone_shapes", None) or [])}
    clone_only = {el.shape_name for el in mapping.text_elements().values()
                  if getattr(el, "clone_of", None) and el.shape_name not in _cloned_to}
    missing_slots = sorted(declared - filled - removed - clone_only)
    legit = []
    fn_shape = getattr(mapping.elements.get("footnote"), "shape_name", None)
    if spec.footnote == "auto" and fn_shape in missing_slots \
            and not build_footnote(claims_used, registry,
                                   suppress=suppressed_ids):
        missing_slots.remove(fn_shape)
        legit.append("footnote absent: auto assembled zero sources "
                     "(reported, not silent)")
    for note_ln in legit:
        print("note        %s" % note_ln)
    if missing_slots:
        print("BLOCKED     slot-set reconciliation: mapping declares text "
              "element(s) %s but the payload does not fill them - a "
              "declared slot missing from the payload is invisible to "
              "every downstream check (the footnote-splice lesson); "
              "denominator = mapping text elements (%d), filled %d"
              % (missing_slots, len(declared), len(declared & filled)))
        return 9

    slots_path = out.with_suffix(".slots.json")
    slots_path.write_text(
        json.dumps(render.slots, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )

    # Check the .ppttc can actually load before telling anyone it is ready.
    # Nothing else in the pipeline validates what the build points at, which is
    # how a .ppttc naming a deleted template passed every gate once. Relative
    # paths resolve against the .ppttc's own directory, per F1.
    named = Path(template_value)
    resolved_template = named if named.is_absolute() else out.parent / named
    missing_template = (not chartless) and not resolved_template.exists()

    print("layout      %s" % spec.layout)
    if getattr(spec, "layout_reason", None):
        print("layout_why  %s" % spec.layout_reason)  # owner ruling 2026-09-09
    print("template    %s" % template_value)
    if chartless:
        print("ppttc       none: layout has no chart slots, PowerPoint not needed")
        print("pptx        %s (work copy; deleted after a verified final)"
              % work_copy)
    else:
        print("ppttc       %s" % out)
    print("slots       %s" % slots_path)
    print("claims used %s" % (", ".join(dict.fromkeys(claims_used)) or "none"))
    for warning in render.slots.get("warnings", []):
        print("WARNING     %s" % warning)

    # Not a gate. The gates decide what may be built; this tells the person who
    # will present the page what its numbers do not mean. Both halves are
    # shown, marked by whether the reader sees them too.
    qualifications = qualifications_in_use(claims_used, registry)
    if qualifications:
        # Several claims cut from one section share a qualification. Group by
        # the text so it is read once, with the claims that carry it.
        grouped = []
        for claim_id, text, printed in qualifications:
            key = (text, printed)
            existing = next((g for g in grouped if (g[1], g[2]) == key), None)
            if existing:
                existing[0].append(claim_id)
            else:
                grouped.append(([claim_id], text, printed))

        print()
        print("Claims used on this page carry these qualifications:")
        for ids, text, printed in grouped:
            tag = "[printed in footnote]" if printed else "[internal]"
            head = "  %-14s %-21s " % (",".join(ids), tag)
            for index, line in enumerate(textwrap.wrap(text, 78)):
                print((head if index == 0 else " " * len(head)) + line)
    if missing_template:
        print()
        print("STOP        the template this .ppttc names does not exist:")
        print("            %s" % resolved_template)
        print("            PowerPoint would say the .ppttc file is bad. Nothing")
        print("            downstream checks this, so it is checked here.")
        return 4

    if not args.fill:
        print()
        if chartless:
            # the old hint here printed a hand-run postprocess command -
            # a finish path with NO gates and NO manifest (two-path
            # inventory, owner order 2026-09-06: never print an ungated
            # bypass). The supported finish is --fill, which runs the
            # full finishing stack; no PowerPoint is involved on a
            # chartless page either way.
            print("next        rerun with --fill to finish (gates + "
                  "manifest; no PowerPoint on a chartless page)")
            print("            hand-running postprocess directly is "
                  "UNSUPPORTED: it skips every finishing gate and stamp")
        elif args.template_path == "copy":
            # No warning about closing the template. With a copy in the way it
            # is not the write target, which is the whole point of Q4.
            print("next        open %s" % out)
            print("            or rerun with --fill to do both without PowerPoint in front of you")
        else:
            print("next        close the template in PowerPoint, then: open %s" % out)
            print("            or rerun with --fill to do both without PowerPoint in front of you")
        return 0

    print()
    return _fill_and_finish(args, out, slots_path, chartless,
                            table_job=table_job, registry=registry,
                            work_copy=work_copy, layout=spec.layout,
                            content_job=content_job)


def _rail_restates_line(path):
    """Owner order 2026-09-16 (Esther's review): the rail says what the chart
    cannot show, so a figure the chart already prints as a data label is
    reported when it recurs in the rail text. Soft: one WARN line, never a
    block. Years are not figures here; think-cell's own labels and, for a
    chart labelled natively, the series values are the chart's figures."""
    import re as _re
    try:
        from pptx import Presentation as _P
        from engine.chart_labels import tagged_text_shapes, chart_frame
        sl = _P(str(path)).slides[0]
        rail = next((sh for sh in sl.shapes if sh.name == "slot_right_body"), None)
        fr = chart_frame(sl)
        if rail is None or fr is None:
            return
        texts = [sh.text_frame.text for sh in tagged_text_shapes(sl)]
        for pl in fr.chart.plots:
            for ser in pl.series:
                texts += ["%g" % v for v in ser.values if v is not None]
        # the rail's text without its superscript source markers (a marker
        # digit is not a figure)
        _A = "{http://schemas.openxmlformats.org/drawingml/2006/main}"
        rail_text = []
        for para in rail.text_frame.paragraphs:
            for run in para.runs:
                rPr = run._r.find(_A + "rPr")
                base = rPr.get("baseline") if rPr is not None else None
                rail_text.append(" " if base and int(base) > 0 else run.text)
            rail_text.append("\n")
        rail_text = "".join(rail_text)

        def nums(text):
            out = set()
            for m in _re.findall(r"\d[\d ,]*(?:\.\d+)?", text):
                n = _re.sub(r"[ ,]", "", m).rstrip(".")
                if _re.fullmatch(r"(19|20)\d\d", n):
                    continue  # a year
                if n:
                    out.add(n)
            return out
        chart_nums = set().union(*[nums(t) for t in texts]) if texts else set()
        hit = sorted(chart_nums & nums(rail_text), key=lambda x: float(x))
        if hit:
            print("WARN    [rail-restates-chart] [audit-class, standalone: reported, not blocked] the rail repeats figures already on the chart: %s"
                  % ", ".join(hit))
        else:
            print("rail        the rail repeats no figure printed on the chart")
    except Exception as exc:  # noqa: BLE001 - a soft check never stops the build
        print("rail        check skipped: %s" % exc)


def _header_line_from_png(final, png):
    """Owner ruling 2026-09-16: a chart whose value labels are its own data
    labels (no position in the file) is measured on the PowerPoint export:
    the topmost ink inside the chart frame's x range, scanned from the chart
    header's top down, against the header's bottom. Prints one line; a
    collision is reported, never blocked."""
    try:
        from pptx import Presentation as _P
        from engine.chart_labels import chart_frame, header_clearance, ink_run_bottom_in_png, ink_top_in_png
        sl = _P(str(final)).slides[0]
        _cats = []
        for sh in sl.shapes:
            if getattr(sh, "has_chart", False) and sh.has_chart:
                for pl in sh.chart.plots:
                    _cats += [str(c) for c in pl.categories]
        lt, hb, how = header_clearance(sl, exclude_texts=_cats)
        if how != "native" or hb is None:
            return
        fr = chart_frame(sl)
        header = next((sh for sh in sl.shapes if sh.name == "slot_left_header"), None)
        if fr is None or header is None:
            return
        # the header's OWN ink is not the chart's (owner order 2026-10-06):
        # the second line ends in a bracket on three pages and its tail
        # crosses the box edge, which every build reported as a collision.
        # The header's ink run under its own box is walked out first and the
        # chart is measured from where that run ends. A run still going at
        # the cap is the header and the chart drawn as one - the collision
        # this check exists for, so it is still reported.
        px_emu = 6858000 // 900
        _sizes = [r.font.size.pt for p_ in header.text_frame.paragraphs for r in p_.runs
                  if r.font.size is not None] if header.has_text_frame else []
        _hdr_pt = max(_sizes) if _sizes else (header.height / 2.0 / 1.2 / 12700)
        _cap = int(2 * _hdr_pt * 12700)         # two of the header's own lines
        _run_end, _still = ink_run_bottom_in_png(str(png), (header.left, header.left + header.width, header.top, hb),
                                                 cap_emu=_cap)
        if _still:
            print("header      WARNING: ink runs without a break from the chart header's bottom (%d EMU) down past %d EMU; "
                  "the chart touches or crosses the header" % (hb, _run_end))
            return
        _from = max(hb + px_emu, _run_end + px_emu)
        ink = ink_top_in_png(str(png), fr.left, fr.left + fr.width, _from, fr.top + fr.height)
        _own = (" (the header's own ink reaches %d EMU below its box: its descenders, not the chart)" % (_run_end - hb)) \
            if _run_end > hb + px_emu else ""
        if ink is None:
            print("header      no chart ink found under the header on the export%s" % _own)
        elif ink <= _from + px_emu:
            print("header      WARNING: the chart's topmost ink on the export starts at the chart header's bottom (%d EMU); the chart touches or crosses the header" % hb)
        else:
            print("header      clear: the chart's topmost ink on the export (top %d EMU, measured on the PNG because the labels are the chart's own) sits %d EMU under the chart header (bottom %d)%s" % (ink, ink - hb, hb, _own))
    except Exception as exc:  # noqa: BLE001 - a report line, never a block
        print("header      not measured: %s" % exc)


def finish_stack(staged, final, *, mapping_path, layout, payload,
                 direct_run=False, line_hash=None, table_spec_name=None,
                 standalone=False):
    """THE finishing stack, shared by every path that produces a final
    (owner structural ruling 2026-09-06: the two-path inventory found 24
    divergences that were one structure's 24 symptoms - the gates lived
    inside build_page's fill flow and every other path simply never
    passed through them). Order: typography gate (10) -> internal-
    language gate (11) -> numfmt gate (13) -> brand warn -> hand-fill
    guard (14) -> atomic promote -> per-stem manifest (+ direct-run
    bypass marker). Returns 0 or the blocking gate's code; on any block
    the staged file stays in place and the final name is never written.
    """
    # typography gate (owner ruling 2026-09-04): jurisdiction = the
    # slots THIS build wrote (payload shapes + the spec-bound table);
    # tc-internal text and template-fixed hierarchy sizes are exempt -
    # they are not the pipeline's to fix, blocking them would be all
    # false positives. Runs before promote: a violating page never
    # wears the .final name.
    # gate 0 on the written file (owner ruling 2026-09-14): part ownership and
    # the slide list, before any content gate; a miss keeps the staged file,
    # copies it as evidence and refuses
    from engine.verify_stamp import keep_evidence, package_structure_violations
    _sv = package_structure_violations(staged)
    if _sv:
        _copy = keep_evidence(staged, "build_page finishing stack: " + "; ".join(_sv))
        print("gate 0 (package structure) FAILED on the staged page: %s" % "; ".join(_sv))
        print("staged page kept at %s; evidence copy %s - the final name was NOT written" % (staged, _copy))
        return 15
    print("structure   gate 0 (package structure) PASS on the staged page")
    if standalone:
        # owner order 2026-09-15: the tallest value label against the chart
        # header's bottom, reported, never blocked (the frame is the master's)
        from pptx import Presentation as _PrsH
        from engine.chart_labels import header_clearance
        _sl = _PrsH(str(staged)).slides[0]
        if any(getattr(sh, "has_chart", False) and sh.has_chart for sh in _sl.shapes):
            _lt, _hb, _how = header_clearance(_sl, exclude_texts=(payload.get("chart_labels") or {}).get("columns") or ())
            # native data labels have no position in the file: measured on the
            # PowerPoint export after the preview step below (owner ruling 2026-09-16)
            if _lt is not None and _hb is not None:
                if _lt < _hb:
                    print("header      WARNING: the %s (top %d EMU) rises %d EMU into the chart header (bottom %d); the frame is the master's, move it down or shorten the header"
                          % (_how, _lt, _hb - _lt, _hb))
                else:
                    print("header      clear: the %s (top %d EMU) sits %d EMU under the chart header (bottom %d)" % (_how, _lt, _lt - _hb, _hb))
    from qa.qa_typography import check_typography
    _scope = set((payload.get("shapes") or {}).keys())
    if table_spec_name:
        _scope.add("table_%s" % table_spec_name)
    _tprob, _tchk, _tsizes, _tunres = check_typography(
        staged, mapping_path, layout, scope=_scope)
    if _tchk == 0:
        # the pipeline wrote no visible text into its slots (clearing
        # marks only) - nothing in jurisdiction; the s27 zero-denominator
        # FAIL is for a gate whose subject EXISTS but went unchecked
        _tprob = [x for x in _tprob if "zero runs checked" not in x]
    if _tprob:
        print()
        print("typography gate BLOCK (%d problem(s) in %d checked run(s)):"
              % (len(_tprob), _tchk))
        for _x in _tprob[:15]:
            print("  " + _x)
        if len(_tprob) > 15:
            print("  ... and %d more" % (len(_tprob) - 15))
        print("staged page kept at %s - the final name was NOT written"
              % staged)
        return 10
    print("typography  %d run(s) in jurisdiction, content sizes %s%s"
          % (_tchk, _tsizes,
             ", %d inherited content run(s) unverifiable (band check "
             "needs a mapping-declared size)" % _tunres if _tunres else ""))

    # internal-process language gate (owner hard rule, mechanized
    # 2026-09-04): the page talks to the reader; the pipeline's words
    # about itself never belong there, on ANY audience. Whole-page scan
    # (no jurisdiction limit - the phrase class is wrong wherever it
    # renders), vocabulary in config/internal_language.yaml.
    from qa.qa_language import check_internal_language
    _lprob, _lchk = check_internal_language(staged)
    if _lprob:
        print()
        print("internal-language gate BLOCK (%d problem(s) in %d text "
              "block(s)):" % (len(_lprob), _lchk))
        for _x in _lprob[:15]:
            print("  " + _x)
        print("staged page kept at %s - the final name was NOT written"
              % staged)
        return 11
    print("language    %d text block(s) clean of internal-process "
          "vocabulary" % _lchk)

    # thousands-separator gate (A4, owner batch 2026-09-04): 5+ unbroken
    # digits in reader text violates the house number format. Exemption
    # list reported before wiring (years/ids/URLs/decimals/phone-like);
    # corpus survey at wiring time: 19 finals, zero hits - and
    # format_value groups its own output, so a hit here is hand text or
    # a formatter bypass, never the pipeline's normal path. BLOCK.
    from qa.qa_numfmt import check_numfmt
    _nprob, _nchk = check_numfmt(staged, scope=_scope)
    _nprob = [x for x in _nprob if "zero text" not in x] if _nchk == 0 \
        else _nprob
    if _nprob:
        print()
        print("number-format gate BLOCK (%d problem(s) in %d block(s)):"
              % (len(_nprob), _nchk))
        for _x in _nprob[:10]:
            print("  " + _x)
        print("staged page kept at %s - the final name was NOT written"
              % staged)
        return 13
    print("numfmt      %d text block(s) carry house thousands format"
          % _nchk)

    # brand conformance (A3+A2), WARN level (owner ruling 2026-09-04:
    # today every off-authority value enters via template run formatting
    # apply_page preserves - none is the pipeline's act, so a block
    # would be all false positives until the master session cleans the
    # drift herd; flip to block after that cleanup). Same jurisdiction
    # as the typography gate.
    from qa.qa_brand import check_brand
    _bprob, _bchk = check_brand(staged, mapping_path, layout, scope=_scope)
    _bprob = [x for x in _bprob if "zero runs checked" not in x]         if _bchk == 0 else _bprob
    if _bprob:
        # owner ruling 2026-09-15: the single page runs the deck's brand
        # check at the deck's severity - a page that passes here passes
        # the deck; the warn-first period (2026-09-04) is over now that
        # postprocess writes theme colours on every run it produces
        print("brand       BLOCK %d off-authority run(s) in %d checked (the deck gate would refuse this page):"
              % (len(_bprob), _bchk))
        for _x in _bprob[:8]:
            print("  " + _x)
        if len(_bprob) > 8:
            print("  ... and %d more" % (len(_bprob) - 8))
        print("staged page kept at %s for diagnosis - the final name was NOT written" % staged)
        return 6
    else:
        print("brand       %d run(s) conform (theme + declarations)" % _bchk)

    # hand-fill guard (owner order 2026-09-06, two-path inventory find:
    # the direct path promoted onto an existing final WITHOUT checking
    # for hand edits - a silent, irreversible clobber; the deck chain
    # has guarded since the hand-fill round). Same verdicts as the deck
    # guard: clean/no-manifest proceed; identity-mismatch and hand-edits
    # refuse, staged copy kept.
    if final.exists():
        from engine.handfill import check_hand_edits
        _hstatus, _hpayload = check_hand_edits(final.parent, final)
        if _hstatus == "identity-mismatch":
            print()
            print("hand-fill guard: %s is NOT the file its manifest "
                  "describes (expected %s, found %s) - not overwriting; "
                  "staged copy kept at %s"
                  % (final, _hpayload.get("expected"),
                     _hpayload.get("found"), staged))
            return 14
        if _hstatus == "hand-edits":
            print()
            print("hand-fill guard: %s carries %d hand-edited slot(s) - "
                  "a rebuild would silently destroy human work. Review "
                  "them through the hand-fill flow first. Staged copy "
                  "kept at %s" % (final, len(_hpayload or []), staged))
            for _e in (_hpayload or [])[:8]:
                print("  %s: %r -> %r" % (_e.get("slot"),
                      str(_e.get("as_built"))[:40], str(_e.get("current"))[:40]))
            return 14

    promote_staged(staged, final)
    # per-stem manifest for hand-fill protection (2026-09-04: the manual
    # stamp step passed shapes-only names once and shipped a manifest
    # with no table addresses - a clean verdict over a near-empty
    # denominator; stamping is the build's job, with the FULL slot-name
    # union). build_deck re-stamps deck pages after its own postprocess -
    # same manifest file, later write wins, both carry the full union.
    from engine.handfill import stamp_and_manifest
    _mnames = set((payload.get("shapes") or {}).keys()) | set((payload.get("table_cells") or {}).keys())
    _bid = stamp_and_manifest(final.parent, final, _mnames,
                              line_hash or final.stem,
                              table_cells=payload.get("table_cells"))
    print("manifest    %s (%d slot(s))" % (_bid, len(_mnames)))
    # gate 0 again on the FINAL after its last write (the stamp rewrites the
    # file; owner ruling 2026-09-14): a miss keeps the bytes as evidence
    # under a name that is not .final.pptx
    _sv2 = package_structure_violations(final)
    if _sv2:
        _copy2 = keep_evidence(final, "build_page final after the manifest stamp: " + "; ".join(_sv2))
        _bad = final.with_name(final.stem + ".STRUCTURE_FAIL.pptx")
        os.replace(str(final), str(_bad))
        print("gate 0 (package structure) FAILED on the final after the stamp: %s" % "; ".join(_sv2))
        print("final renamed to %s; evidence copy %s - no .final.pptx exists" % (_bad, _copy2))
        return 15
    print("structure   gate 0 (package structure) PASS on the final after the stamp")
    if direct_run or standalone:
        # durable bypass record (owner ruling 2026-09-04): the manifest,
        # not a print line, is what an audit reads later
        from engine.handfill import manifest_path
        _mp = manifest_path(final.parent, final)
        _m = json.loads(_mp.read_text(encoding="utf-8"))
        # bypass list SOURCED FROM the two-path inventory register
        # (docs/rules_inventory_raw/two_path_wiring_20260906.md) since
        # 2026-09-06 - the first issue of this text was hand-written
        # from memory and missed items (the hand-fill guard, since
        # wired into the shared finish stack; the qa_pptx layer;
        # warn_on_build prints; remove_on_relation)
        _m["run_context"] = ("DIRECT RUN - deck-layer machinery bypassed: "
                             "M4 storyline binding, relation vocab + "
                             "remove_on_relation, footnote-capability "
                             "gate, frame lock, snapshot/drift, "
                             "cross-page checks, ordered_member rank "
                             "labels, per-page qa_pptx suite (zwsp/"
                             "slidenum/structure/fingerprint/ppttc), "
                             "warn_on_build standing prints")
        if standalone:
            _m["run_context"] = ("STANDALONE RUN (owner ruling 2026-09-10) - "
                                 "audit-class gates reported, not blocked; " +
                                 _m["run_context"])
        _mp.write_text(json.dumps(_m, ensure_ascii=False, indent=1),
                       encoding="utf-8")
        print("run-context %s stamped into the manifest"
              % ("STANDALONE RUN" if standalone else "DIRECT RUN"))
    print("final       %s" % final)
    return 0


def _fill_and_finish(args, out, slots_path, chartless=False,
                     table_job=None, registry=None, work_copy=None,
                     layout=None, content_job=None):
    """The steps after build: run PowerPoint if there is a chart, then the text.

    Kept here rather than in a shell script so that one failure path is shared,
    and so that a build stopping half way says which of the two steps stopped
    it and what is still usable.

    On a chartless layout `out` is already the template copy, so it goes
    straight to postprocess; there is no PowerPoint step to fail.
    """
    final = Path(args.final) if args.final else out.with_suffix(".final.pptx")
    # every write below lands on the staged copy; promote_staged() at the
    # end is the only write to the final name (incident 2026-09-03)
    _wdir = final.parent / "_work"
    _wdir.mkdir(parents=True, exist_ok=True)
    staged = _wdir / (final.stem + ".staging.pptx")

    if chartless:
        if args.filled:
            print("note        --filled ignored: no chart, so the template copy")
            print("            at %s is already the filled stage" % work_copy)
        filled = work_copy
    else:
        from engine.fill_chart import FillError, fill

        filled = Path(args.filled) if args.filled else out.with_suffix(".filled.pptx")

        print("filling the chart through PowerPoint")
        try:
            _fill_kw = {"timeout": args.fill_timeout} if getattr(args, "fill_timeout", None) else {}
            fill(out, filled, log=lambda message: print("  %s" % message), **_fill_kw)
        except FillError as exc:
            print()
            print(exc.report())
            print()
            # The .ppttc and its template copy are both still on disk, so this
            # is a real instruction rather than a consolation. That is the
            # reason the copy is never deleted: the fallback has to work.
            print("The .ppttc is still at %s and still loads. Open it by hand" % out)
            print("and carry on from the manual path in docs/INSTALL.md appendix A2.")
            return 2

        print("filled      %s" % filled)

    print("writing the text")
    from engine.postprocess import TEXT_LANG, apply_page

    # The slots file carries a warnings list beside the shapes. build_page has
    # already printed those, so only the shapes are handed on.
    payload = json.loads(slots_path.read_text(encoding="utf-8"))
    shapes = payload.get("shapes", payload)

    _clones = payload.get("clone_shapes") or []
    if _clones:
        # a page with more rows than the master carries (a fifth profile
        # row, 2026-09-15): the template's last row shapes are cloned under
        # new names before the text pass; geometry follows from the row stack
        from copy import deepcopy as _dc
        from pptx import Presentation as _PrsC
        _prsc = _PrsC(str(filled)); _sl = _prsc.slides[0]
        _by = {x.name: x for x in _sl.shapes}
        for _c in _clones:
            if _c["from"] not in _by:
                print("clone_shapes: %r is not on the slide" % _c["from"]); return 8
            _el = _dc(_by[_c["from"]]._element)
            _nv = _el.find(".//{http://schemas.openxmlformats.org/presentationml/2006/main}cNvPr")
            _nv.set("name", _c["to"]); _nv.set("id", str(max(int(x._element.find(".//{http://schemas.openxmlformats.org/presentationml/2006/main}cNvPr").get("id")) for x in _sl.shapes) + 1))
            _sl.shapes._spTree.append(_el)
        _prsc.save(str(filled))
        print("clones      %s" % ", ".join("%s -> %s" % (c["from"], c["to"]) for c in _clones))
    if payload.get("shift_shapes"):
        print("furniture   %s moved with the text block(s) they belong to" % ", ".join(
            sorted({"%s %+d EMU" % (m["name"], int(m["top"]) - int(m["was_top"])) for m in payload["shift_shapes"]})))
    try:
        apply_page(str(filled), str(staged), shapes, lang=args.lang,
                   remove=payload.get("remove") or (),
                   ensure_slidenum=args.ensure_slidenum,
                   bullet_donors=payload.get("bullet_donors") or {},
                   fonts=payload.get("fonts") or {},
                   geometry=payload.get("geometry") or None,
                   shift_shapes=payload.get("shift_shapes") or None,
                   text_format=payload.get("text_format") or None,
                   shape_fills=payload.get("shape_fills") or None,
                   para_spacing=payload.get("para_spacing") or None)
    except Exception as exc:
        print()
        print("the chart is filled but the text is not: %s: %s" % (type(exc).__name__, exc))
        print("%s is a usable input to engine/postprocess.py." % filled)
        return 3

    # --- series locator strip (owner order 2026-10-12): the band above the
    # title that shows the whole set with this page's entry highlighted.
    # Drawn before the deliverable checks so the brand gate, the text scan
    # and the deck QA all see the shapes. Colours are THEME ROLES, never hex:
    # the filled cell is tx2 (the scheme's dk2, 00C259, the same role the row
    # labels take), its text lt1, and the other entries dk1 (262626), the
    # scheme's own dark body colour. All of it copied from the one element on
    # the master that does this job, labeled_row_stack's slot_eyebrow_label.
    _strip = payload.get("series_strip")
    if _strip and _strip.get("members"):
        from pptx import Presentation as _PrsS2
        from pptx.dml.color import RGBColor as _RGBS
        from pptx.enum.shapes import MSO_SHAPE as _SHP
        from pptx.enum.text import MSO_ANCHOR as _ANC, PP_ALIGN as _ALG
        from pptx.util import Emu as _EmuS, Pt as _PtS
        from engine.build_table import theme_enum as _tenum
        _cfg = _strip.get("band") or {}
        _prs2 = _PrsS2(str(staged))
        _sl2 = _prs2.slides[0]
        _title = next((x for x in _sl2.shapes if x.name == "slot_title"), None)
        if _title is None:
            print("series strip: no slot_title on the page, nothing drawn")
        else:
            _mem = [str(x) for x in _strip["members"]]
            _cur = int(_strip.get("current") or 0)
            _left, _wide = int(_title.left), int(_title.width)
            _top, _hi = int(_cfg.get("top_emu", 60564)), int(_cfg.get("height_emu", 178200))
            _cell = _wide // len(_mem)
            for _i, _name in enumerate(_mem):
                _x = _left + _i * _cell
                _w = (_left + _wide - _x) if _i == len(_mem) - 1 else _cell
                _box = _sl2.shapes.add_shape(_SHP.RECTANGLE, _EmuS(_x), _EmuS(_top), _EmuS(_w), _EmuS(_hi))
                _box.name = "series_strip_%d" % (_i + 1)
                _box.line.fill.background()
                _box.shadow.inherit = False
                if _i + 1 == _cur:
                    _box.fill.solid(); _box.fill.fore_color.theme_color = _tenum("tx2")
                else:
                    _box.fill.background()
                _tf2 = _box.text_frame
                _tf2.margin_left = _tf2.margin_right = _EmuS(45720)
                _tf2.margin_top = _tf2.margin_bottom = 0
                _tf2.word_wrap = False
                _tf2.vertical_anchor = _ANC.MIDDLE
                _pa = _tf2.paragraphs[0]; _pa.alignment = _ALG.CENTER
                _ru = _pa.add_run(); _ru.text = _name
                _ru.font.name = "Arial"; _ru.font.size = _PtS(12); _ru.font.bold = True
                _ru.font.color.theme_color = _tenum("lt1" if _i + 1 == _cur else "dk1")
            _prs2.save(str(staged))
            print("series strip: %d entr%s above the title (%s), entry %d highlighted; cell %d EMU, "
                  "band top %d height %d"
                  % (len(_mem), "y" if len(_mem) == 1 else "ies", ", ".join(_mem), _cur, _cell, _top, _hi))

    # --- content-driven row-stack geometry (owner ruling 2026-09-07,
    # plan 1+3). Same discipline as the footnote extension: estimate ->
    # write -> read back -> report actuals. Heights come from the line
    # estimate (+headroom, a stopgap not a fix); every row's inputs and
    # written height are logged so estimate drift becomes measurable.
    # Overflow past the footnote band REFUSES loudly (table-capacity
    # discipline) - never a silent shrink.
    rsj = payload.get("row_stack_job")
    if rsj:
        from pptx import Presentation as _PrsR

        from engine.text_metrics import line_emu as _pitch
        _prsr = _PrsR(str(staged))
        _shapes = {x.name: x for x in _prsr.slides[0].shapes}
        _gap = rsj["gap_emu"]
        _head = rsj["headroom_lines"]
        _inset = rsj["inset_emu"]
        _rowpitch = int(_pitch(rsj["font_pt"]))

        def _shape_chars(shape_name):
            blocks = (payload.get("shapes") or {}).get(shape_name) or []
            n = 0
            for b in blocks:
                for r in (b.get("runs") or []):
                    if not r.get("superscript"):
                        n += len(r.get("text", ""))
            return n

        from engine.text_metrics import cpl_for_width as _cpl_w, block_lines as _block_lines

        def _shape_cpl(shape_name):
            """chars per line from the shape's own text width on the slide
            (owner order 2026-09-16), at the size the rows are set in"""
            sh = _shapes[shape_name]; tf = sh.text_frame
            li = tf.margin_left if tf.margin_left is not None else 91440
            ri = tf.margin_right if tf.margin_right is not None else 91440
            return _cpl_w(max(0, sh.width - li - ri), rsj["font_pt"])

        def _shape_lines(shape_name, cpl):
            """Lines paragraph by paragraph (owner ruling 2026-09-14: a row
            body may carry subheads and short check/cross items, each on a
            line of its own; one flow of characters undercounts them), each
            paragraph wrapped by words at the shape's capacity."""
            blocks = (payload.get("shapes") or {}).get(shape_name) or []
            return max(1, _block_lines(blocks, cpl)) if blocks else 1

        # rows whose shapes the page removed (fewer rows than the master,
        # 2026-09-14) leave the stack; the remaining rows share the height
        _rows = [pair for pair in rsj["rows"] if all(c["shape"] in _shapes for c in pair)]
        _dropped = len(rsj["rows"]) - len(_rows)
        if not _rows:
            print("row-stack: no row shape left on the slide; nothing re-stacked")
            _rows = []
        _top = _shapes[_rows[0][0]["shape"]].top if _rows else 0
        _fn = rsj.get("footnote_shape")
        # owner ruling 2026-09-15: the group may end bottom_margin_emu above
        # the footer rule - the same 455011 EMU as the gap under the title
        # box, so the margins are symmetric - whatever the footnote box does
        _rule = rsj.get("footer_rule_emu")
        _limit = (_rule - int(rsj.get("bottom_margin_emu", 455011))) if _rule else ((_shapes[_fn].top - _gap) if _fn in _shapes else 6549877 - _gap)
        _writes = []
        for _pair in _rows:
            _parts = []
            for _cell in _pair:
                _chars = _shape_chars(_cell["shape"])
                _cpl = _shape_cpl(_cell["shape"])
                _lines = _shape_lines(_cell["shape"], _cpl)
                _parts.append((_cell["shape"], _chars, _cpl, _lines))
            _need = max(p_[3] for p_ in _parts) + _head
            _h = _need * _rowpitch + _inset
            for _nm, _chars, _cpl, _lines in _parts:
                print("row-stack est: %-20s chars=%-4d cpl=%-5.1f est_lines=%d "
                      "(+%d headroom) height=%d EMU"
                      % (_nm, _chars, _cpl, _lines, _head, _h))
            _writes.append((_pair, _top, _h))
            _top = _top + _h + _gap
        if len(_writes) > 1:
            # Fill the body, the way the master lays this page out (owner
            # order 2026-10-12). Measured on brand/dwdg/layouts: the four
            # rows run 1496975 to 6352789, the gap between them is a constant
            # 167679, and the rows themselves differ in height because their
            # CONTENT differs. The rule until today did the opposite: rows
            # kept their content height and the leftover widened the gaps,
            # capped at half the mean row. plantest page 1 therefore ended at
            # 4942640 against a limit of 5998177, leaving 1055537 EMU (1.15
            # in) of white at the foot of every page in the series.
            # So: the gap stays as the mapping declares it, and the LEFTOVER
            # HEIGHT is shared out over the rows, the remainder going to the
            # last one so the group lands exactly on the limit. Rows keep
            # their relative sizes, so a row with more text is still the
            # taller one. No font changes and no text changes.
            _bottom0 = _writes[-1][1] + _writes[-1][2]
            if _bottom0 < _limit:
                _extra = _limit - _bottom0
                _share, _rest = divmod(_extra, len(_writes))
                _t, _re = _writes[0][1], []
                for _i, (_pair, _, _h) in enumerate(_writes):
                    _hh = _h + _share + (_rest if _i == len(_writes) - 1 else 0)
                    _re.append((_pair, _t, _hh))
                    _t = _t + _hh + _gap
                _writes = _re
                _bottom1 = _writes[-1][1] + _writes[-1][2]
                print("row-stack: %d row(s) fill the body (master arrangement): gap held at %d EMU, "
                      "%d EMU of leftover height shared out (%d per row, %d to the last); group now ends "
                      "at %d against the limit %d (footer rule minus %d)%s"
                      % (len(_writes), _gap, _extra, _share, _share + _rest, _bottom1, _limit,
                         int(rsj.get("bottom_margin_emu", 455011)),
                         "; %d master row(s) removed" % _dropped if _dropped else ""))
        elif _dropped and _writes:
            print("row-stack: one row at content height; %d master row(s) removed" % _dropped)
        _bottom = _writes[-1][1] + _writes[-1][2] if _writes else 0
        if _bottom > _limit:
            print("row-stack REFUSED: rows end at %d EMU, band limit %d "
                  "(over by %d EMU / %.1f pt). Shorten the text (a review "
                  "act on the spec), or drop a row - never a silent shrink."
                  % (_bottom, _limit, _bottom - _limit,
                     (_bottom - _limit) / 12700))
            return 9
        for _pair, _t, _h in _writes:
            for _cell in _pair:
                _sh = _shapes[_cell["shape"]]
                _sh.top = _t
                _sh.height = _h
        _prsr.save(str(staged))
        # read-back verification (standing rule)
        _prsv = _PrsR(str(staged))
        _byname = {x.name: x for x in _prsv.slides[0].shapes}
        for _pair, _t, _h in _writes:
            for _cell in _pair:
                _sv = _byname[_cell["shape"]]
                if _sv.top != _t or _sv.height != _h:
                    print("row-stack write-back FAILED on %r: wrote t=%d "
                          "h=%d, file says t=%s h=%s"
                          % (_cell["shape"], _t, _h, _sv.top, _sv.height))
                    return 9
        print("row-stack geometry: %d row(s) re-stacked, bottom %d EMU vs "
              "limit %d (slack %.1f pt); write-back verified"
              % (len(_writes), _bottom, _limit, (_limit - _bottom) / 12700))

    fe = payload.get("footnote_extend")
    if fe:
        from pptx import Presentation as _PrsF
        _prsf = _PrsF(str(staged))
        _shf = next((x for x in _prsf.slides[0].shapes
                     if x.name == fe["shape"]), None)
        if _shf is None:
            print("footnote extension FAILED: shape %r not on the final"
                  % fe["shape"])
            return 8
        # capture the shape's EFFECTIVE geometry BEFORE any write
        # (2026-09-07 incident: headed_columns' footnote placeholder has
        # no slide-level xfrm; setting only .height made python-pptx
        # materialize an xfrm with cx=0, and the box rendered as a
        # one-character-wide vertical strip on three pages. Write all
        # four values, sourced from the inheritance-aware getters, and
        # verify width on the way back.)
        _geom = {"left": _shf.left, "top": _shf.top, "width": _shf.width}
        if fe.get("width_emu"):
            _geom["width"] = int(fe["width_emu"])  # standalone: mapping width
        if not _geom["width"]:
            raise RuntimeError(
                "footnote extension: effective width unresolved for %r - "
                "refusing to write a zero-width box" % fe["shape"])
        _shf.left = _geom["left"]
        _shf.top = _geom["top"]
        _shf.width = _geom["width"]
        _shf.height = fe["height_emu"]
        # strip autofit so PowerPoint cannot shrink the locked 8pt text
        _bodyPr = _shf.text_frame._txBody.find(
            "{http://schemas.openxmlformats.org/drawingml/2006/main}bodyPr")
        if _bodyPr is not None:
            for _tag in ("normAutofit", "spAutoFit"):
                _el = _bodyPr.find(
                    "{http://schemas.openxmlformats.org/drawingml/2006/main}"
                    + _tag)
                if _el is not None:
                    _bodyPr.remove(_el)
        _prsf.save(str(staged))
        # write-back verification (standing rule)
        _chk = _PrsF(str(staged))
        _gsh = next(x for x in _chk.slides[0].shapes
                    if x.name == fe["shape"])
        if _gsh.height != fe["height_emu"] or not _gsh.width \
                or _gsh.width != _geom["width"]:
            print("footnote extension write-back FAILED: file has "
                  "h=%s w=%s, wanted h=%d w=%s (width verified since the "
                  "2026-09-07 zero-width incident)"
                  % (_gsh.height, _gsh.width, fe["height_emu"],
                     _geom["width"]))
            return 8
        print("footnote    box extended to %d EMU, width %d EMU (verified on the file)"
              % (fe["height_emu"], _geom["width"]))

    if payload.get("chart_colors") and getattr(args, "standalone", False):
        # owner ruling 2026-09-13: series colors. think-cell ignored the
        # .ppttc "fill" key (measured), so the colour goes on the chart's
        # data points (c:dPt with a theme colour) after the fill; the
        # category index comes from the header row the render built.
        from pptx import Presentation as _PrsC

        from engine.chart_colors import color_chart_points, point_fills
        _prsc = _PrsC(str(staged))
        _charts = [sh for sh in _prsc.slides[0].shapes if getattr(sh, "has_chart", False) and sh.has_chart]
        _done = []
        for job in payload["chart_colors"]:
            for ch in _charts:
                try:
                    _done += color_chart_points(ch.chart, job["categories"], job["colors"])
                except ValueError as exc:
                    print("chart colours refused: %s" % exc)
                    return 5
        if _charts and _done:
            _prsc.save(str(staged))
            _back = sum(len(point_fills(sh.chart)) for sh in _PrsC(str(staged)).slides[0].shapes
                        if getattr(sh, "has_chart", False) and sh.has_chart)
            if _back < len(_done):
                print("chart colours FAILED: %d point fill(s) written, %d read back" % (len(_done), _back))
                return 5
            print("chart       colours by category (theme roles), %d data-point fill(s) read back: %s"
                  % (_back, ", ".join("%s -> %s" % d for d in _done)))
        elif not _charts:
            print("chart colours skipped: no chart on the slide")

    if payload.get("waterfall_colors") and getattr(args, "standalone", False):
        # owner order 2026-09-16: a waterfall's colours follow meaning (end
        # columns, increases, decreases), written on the data points after
        # the fill like the category colours above
        from pptx import Presentation as _PrsW

        from engine.chart_colors import color_waterfall_points, point_fills as _pf_w
        _prsw = _PrsW(str(staged))
        _charts_w = [sh for sh in _prsw.slides[0].shapes if getattr(sh, "has_chart", False) and sh.has_chart]
        _done_w = []
        for job in payload["waterfall_colors"]:
            for ch in _charts_w:
                try:
                    _done_w += color_waterfall_points(ch.chart, job["signs"], job["roles"])
                except ValueError as exc:
                    print("waterfall colours refused: %s" % exc)
                    return 5
        if _charts_w and _done_w:
            _prsw.save(str(staged))
            _back_w = sum(len(_pf_w(sh.chart)) for sh in _PrsW(str(staged)).slides[0].shapes if getattr(sh, "has_chart", False) and sh.has_chart)
            if _back_w < len(_done_w):
                print("waterfall colours FAILED: %d point fill(s) written, %d read back" % (len(_done_w), _back_w))
                return 5
            _r = payload["waterfall_colors"][0]["roles"]; _sg = payload["waterfall_colors"][0]["signs"]
            print("chart       waterfall colours by meaning: end columns %s, %d increase(s) %s, %d decrease(s) %s (%d data-point fill(s) read back)"
                  % (_r["ends"], _sg.count("+"), _r["up"], _sg.count("-"), _r["down"], _back_w))
        # label text colour per role (owner order 2026-09-17): the value labels
        # on the columns whose role is listed in the mapping's waterfall_labels
        # take that theme colour - think-cell's own label shapes and any native
        # per-point data label alike; the rest stay as think-cell drew them
        _lab_jobs = [j for j in payload["waterfall_colors"] if j.get("label_roles")]
        if _charts_w and _lab_jobs:
            from engine.chart_labels import recolour_labels_at
            from engine.chart_colors import recolour_point_labels
            _prsl = _PrsW(str(staged))
            _sl_l = _prsl.slides[0]
            _n_shapes = _n_native = 0
            _sign_of_role = {"start": "ends", "end": "ends", "+": "up", "-": "down"}
            for job in _lab_jobs:
                for role_key, colour in job["label_roles"].items():
                    _sel = [c for c, sg in zip(job["categories"], job["signs"]) if _sign_of_role.get(sg) == role_key]
                    _idx = [i for i, sg in enumerate(job["signs"]) if _sign_of_role.get(sg) == role_key]
                    if not _sel:
                        continue
                    _n_shapes += recolour_labels_at(_sl_l, job["categories"], _sel, colour)
                    for sh_ in _sl_l.shapes:
                        if getattr(sh_, "has_chart", False) and sh_.has_chart:
                            _ser_i = 1 if len(list(sh_.chart.plots[0].series)) > 1 else 0
                            _n_native += recolour_point_labels(sh_.chart, _ser_i if role_key != "ends" else 0, _idx, colour)
            if _n_shapes or _n_native:
                _prsl.save(str(staged))
            print("chart       waterfall labels: %d think-cell label shape(s) and %d native data label(s) recoloured (%s)"
                  % (_n_shapes, _n_native, ", ".join("%s -> %s" % kv for j in _lab_jobs for kv in j["label_roles"].items())))

    if payload.get("chart_forecast") and getattr(args, "standalone", False):
        # owner order 2026-09-16: forecast columns print in the series' own
        # colour at 40 percent (data-point fills), their white labels turn dk1
        from pptx import Presentation as _PrsF
        from engine.chart_colors import point_tints, tint_points
        from engine.chart_labels import recolour_labels_in_columns
        _prsf = _PrsF(str(staged))
        _chartsf = [sh for sh in _prsf.slides[0].shapes if getattr(sh, "has_chart", False) and sh.has_chart]
        _donef, _relab = [], 0
        for job in payload["chart_forecast"]:
            for ch in _chartsf:
                try:
                    _donef += tint_points(ch.chart, job["categories"], job["from"])
                except ValueError as exc:
                    print("forecast columns refused: %s" % exc)
                    return 5
            _relab += recolour_labels_in_columns(_prsf.slides[0], job["categories"], job["from"])
        if _chartsf and _donef:
            _prsf.save(str(staged))
            _backf = sum(len(point_tints(sh.chart)) for sh in _PrsF(str(staged)).slides[0].shapes if getattr(sh, "has_chart", False) and sh.has_chart)
            if _backf < len(_donef):
                print("forecast columns FAILED: %d tinted point(s) written, %d read back" % (len(_donef), _backf))
                return 5
            _fcats = sorted({c for c, _, _ in _donef}, key=lambda c: job["categories"].index(c))
            print("forecast    columns %s at 40 percent of their series colour (%d data-point fill(s) read back), %d value label(s) turned dk1"
                  % (", ".join(_fcats), _backf, _relab))

    if (payload.get("chart_colors") or payload.get("chart_forecast") or payload.get("waterfall_colors")) and getattr(args, "standalone", False):
        # owner rule 2026-09-16 (measured 2026-09-16: think-cell rebuilds the
        # chart on a move and the data-point fills are gone)
        print("colours     the chart's point colours are lost if the chart is moved or edited in PowerPoint; re-render the page instead, or run edit_page recolor on it")

    if payload.get("chart_labels") and getattr(args, "standalone", False):
        # owner ruling 2026-09-15: decimals, percentages and series names are
        # think-cell settings on the master and per-page judgements. After the
        # fill the labels are text shapes; the plan page_intent decided is
        # applied here and read back on the file (engine/chart_labels).
        from engine.chart_labels import ChartLabelError, apply_to_file as _apply_labels
        try:
            for _line in _apply_labels(staged, payload["chart_labels"]):
                print("labels      %s" % _line)
        except ChartLabelError as exc:
            print("chart labels refused: %s" % exc)
            print("staged page kept at %s - the final name was NOT written" % staged)
            return 16
    if getattr(args, "standalone", False):
        _rail_restates_line(staged)

    if content_job:
        from pptx import Presentation as _Prs

        from engine.build_table import build_content_table_on_slide, verify_cells_written
        from qa.qa_brand import read_theme
        _scheme, _ = read_theme(str(staged))
        prs = _Prs(str(staged))
        try:
            cell_payload = build_content_table_on_slide(
                prs.slides[0], content_job["region"], content_job.get("style"),
                content_job["table"], content_job["size"], _scheme,
                align_left_to=content_job.get("align_left_to"),
                registry=content_job.get("registry"))
        except ValueError as exc:
            print()
            print("table refused: %s" % exc)
            print("staged page kept at %s for diagnosis - the final name was NOT written" % staged)
            return 5
        prs.save(str(staged))
        _mism = verify_cells_written(staged, {k: v for k, v in cell_payload.items() if k.startswith("table:")})
        if _mism:
            print()
            print("table write-back verification FAILED - save reported success but the file disagrees "
                  "(owner rule 2026-09-03):")
            for m in _mism:
                print("  " + m)
            return 7
        payload["table_cells"] = cell_payload
        slots_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print("table       %s: %d cell slot(s), written and read back" % (content_job["table"].get("id"), len(cell_payload)))
        # the table's bottom edge against the body bottom, read off the saved
        # file (owner order 2026-09-22). The mapping's footer_clearance_emu
        # measured the TEMPLATE REGION's bottom against the footer separator
        # (region bottom 6353000 vs rule 6453188) and no code ever read it, so
        # nothing checked the table that was actually built; three delivered
        # pages ended 60960 to 106680 EMU below the body bottom. The baseline
        # is now the page's own footer rule minus the body margin, the same
        # number the generator plans against.
        _tbl_limit = int((content_job["table"] or {}).get("bottom_emu") or 0)
        if _tbl_limit:
            _tid = content_job["table"].get("id") or "content"
            _back = [sh for sh in _Prs(str(staged)).slides[0].shapes if sh.name == "table_%s" % _tid]
            if not _back:
                print("table bottom check: no shape named table_%s on the saved page" % _tid)
                return 7
            _b = int(_back[0].top) + int(_back[0].height)
            if _b > _tbl_limit:
                print()
                print("table bottom FAILED: the table ends at %d EMU, %d past the body bottom %d "
                      "(footer rule minus the body margin). The page was NOT written."
                      % (_b, _b - _tbl_limit, _tbl_limit))
                return 7
            print("table bottom %d EMU, body bottom %d, %d EMU clear (kept free for PowerPoint's own render)"
                  % (_b, _tbl_limit, _tbl_limit - _b))

    if table_job:
        from pptx import Presentation as _Prs

        from engine.build_table import build_table_on_slide
        prs = _Prs(str(staged))
        try:
            cell_payload = build_table_on_slide(
                prs.slides[0], table_job["region"], table_job.get("style"),
                table_job["claim"], table_job["columns"], registry)
        except ValueError as exc:
            print()
            print("table refused: %s" % exc)
            print("staged page kept at %s for diagnosis - the final "
                  "name was NOT written" % staged)
            return 5
        prs.save(str(staged))
        from engine.build_table import verify_cells_written
        _mism = verify_cells_written(staged, cell_payload)
        if _mism:
            print()
            print("table write-back verification FAILED - save reported "
                  "success but the file disagrees (owner rule 2026-09-03):")
            for m in _mism:
                print("  " + m)
            return 7
        # cells become first-class slots: into the payload file, so the
        # as-built manifest and hand-fill protection cover them
        payload["table_cells"] = cell_payload
        slots_path.write_text(
            json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8")
        print("table       %s: %d cell slot(s)" % (table_job["claim"].spec_name,
                                                   len(cell_payload)))
        if getattr(table_job["claim"], "scope_note", None):
            print("scope note  (metadata, NOT rendered on the page - owner "
                  "2026-09-03): %s" % table_job["claim"].scope_note)

    # Owner order 2026-10-08: the notes slide the layout template brought
    # with it goes, on every path. It is someone else's speaker notes, and
    # until today it also cost the consultant the append: the package route
    # had no way to move a notes slide and refused the whole page.
    from engine.package_merge import drop_inherited_notes as _drop_notes
    _notes_gone = _drop_notes(staged)
    if _notes_gone:
        print("notes       inherited notes slide dropped from the page (%s), "
              "the layout template carried it" % ", ".join("%d char(s)" % n for _, n in _notes_gone))

    if getattr(args, "standalone", False):
        # Owner ruling 2026-09-10: a standalone page carries no status
        # chip. The chip ("Preliminary") is a shape on the slide LAYOUT
        # inside the page's own file, so it is removed from that layout
        # part of the staged copy - the brand pack is untouched and the
        # deck path never runs this. Verified by reading the file back.
        # 2026-09-13: EVERY layout of the file, not only the page's own -
        # a page pasted into a deck lands on the deck's copy of its layout,
        # and a chip left on any layout resurfaces there (the native-table
        # page in the Desktop test).
        from pptx import Presentation as _PrsS
        _prs = _PrsS(str(staged))
        _gone = []
        for _lay in _prs.slide_layouts:
            for _shp in list(_lay.shapes):
                if _shp.has_text_frame and _shp.text_frame.text.strip().lower() in ("preliminary", "draft", "final"):
                    _gone.append((_lay.name, _shp.name, _shp.text_frame.text.strip()))
                    _shp._element.getparent().remove(_shp._element)
        if _gone:
            _prs.save(str(staged))
            _left = [(l.name, s.name) for l in _PrsS(str(staged)).slide_layouts for s in l.shapes
                     if s.has_text_frame and s.text_frame.text.strip().lower() in ("preliminary", "draft", "final")]
            if _left:
                print("status chip removal FAILED: %s still on a layout" % _left)
                return 8
            print("status      chip removed from %d layout(s) of the page file (standalone): %s"
                  % (len(_gone), ", ".join("%s/%s %r" % g for g in _gone[:3]) + (" ..." if len(_gone) > 3 else "")))
    if chartless and work_copy is not None:
        # plan A+B (owner 2026-09-03): the intermediate is deleted after
        # a verified final; a FAILED build leaves it in _work/ for
        # diagnosis (every failure path above returns before this line)
        Path(work_copy).unlink(missing_ok=True)
        print("work        intermediate cleaned (%s)" % work_copy)
    rc = finish_stack(
        staged, final, mapping_path=args.mapping, layout=layout,
        payload=payload, direct_run=getattr(args, "direct_run", False),
        line_hash=Path(args.spec).stem if getattr(args, "spec", None)
        else None,
        table_spec_name=table_job["claim"].spec_name if table_job
        else (content_job["table"].get("id") if content_job else None),
        standalone=getattr(args, "standalone", False))
    if rc != 0:
        return rc

    # direct-path page QA (owner order 2026-09-06, closing the two-path
    # inventory's qa_pptx layer gap; the deck chain runs its own richer
    # qa per page, so this fires on DIRECT runs only). Cover pages are
    # exempt from the slide-number rule exactly as on the deck side.
    if not getattr(args, "deck_context", False):
        import subprocess
        _qa_cmd = [sys.executable, "qa/qa_pptx.py", str(final)]
        _blanks = len(((yaml.safe_load(Path(args.mapping).read_text(
            encoding="utf-8"))["layouts"].get(layout, {}).get("manual")
            or {}).get("blank_on_build") or []))
        _qa_cmd += ["--expect-zwsp", str(_blanks)]
        if layout != "cover_title":
            _qa_cmd.append("--require-slidenum")
        _fe = payload.get("footnote_extend")
        if _fe and (int(_fe.get("overflow_emu", 1)) > 0
                    or not getattr(args, "standalone", False)):
            # standalone: a shortened footnote sits inside the page, so
            # there is no overflow shape to expect (old path unchanged)
            _qa_cmd += ["--expect-footnote-overflow", "1"]
        _qa = subprocess.run(_qa_cmd, capture_output=True, text=True)
        print(_qa.stdout.strip().splitlines()[-1] if _qa.stdout.strip()
              else "qa_pptx produced no output")
        if _qa.returncode != 0:
            print("direct-path qa_pptx FAILED on the promoted final:")
            for _ln in _qa.stdout.splitlines():
                if "FAIL" in _ln:
                    print("  " + _ln.strip())
            return 15
        if table_job:
            import yaml as _y2
            _spec_cols = (table_job["claim"].columns or [])
            for _col in _spec_cols:
                if getattr(_col, "heatmap", None):
                    _hq = subprocess.run(
                        [sys.executable, "qa/qa_heatmap.py", str(final),
                         "--claims", args.claims,
                         "--spec-name", table_job["claim"].spec_name,
                         "--column", _col.key],
                        capture_output=True, text=True)
                    print("qa_heatmap[%s] %s" % (_col.key,
                          "PASS" if _hq.returncode == 0 else "FAIL"))
                    if _hq.returncode != 0:
                        for _ln in _hq.stdout.splitlines():
                            if "FAIL" in _ln:
                                print("  " + _ln.strip())
                        return 15
    if getattr(args, "preview", None):
        # owner ruling 2026-09-10: the preview shows the chart bodies -
        # PowerPoint draws them; Quick Look is the labelled fallback
        import subprocess as _sp
        _png = Path(args.preview)
        try:
            from engine.fill_chart import export_slide_png
            export_slide_png(final, _png, log=lambda m: print("  %s" % m))
            print("preview     %s (PowerPoint export, chart bodies drawn)" % _png)
            if getattr(args, "standalone", False):
                _header_line_from_png(final, _png)
        except Exception as _exc:  # noqa: BLE001 - fallback is the contract
            _png.parent.mkdir(parents=True, exist_ok=True)
            _sp.run(["qlmanage", "-t", "-s", "1800", "-o", str(_png.parent),
                     str(final)], capture_output=True)
            _ql = _png.parent / (Path(final).name + ".png")
            if _ql.exists():
                _ql.replace(_png)
                print("preview     %s (Quick Look fallback: NO CHART BODIES "
                      "drawn; PowerPoint export failed: %s)" % (_png, _exc))
            else:
                print("preview     FAILED: PowerPoint export (%s) and Quick "
                      "Look both produced nothing" % _exc)
    return 0



if __name__ == "__main__":
    sys.exit(main())
