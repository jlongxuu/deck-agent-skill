#!/usr/bin/env python3
"""The deck plan: what the pages will say, settled before any page is built.

Owner order 2026-10-07. A consultant who asks for one page gets that page.
A consultant who asks for two or more gets a PLAN first - one row per page,
with the argument that page carries, where it sits, which layouts the engine
could build it on and which evidence it needs - and the agent stops and waits
for them to agree. Nothing is rendered until they do.

This revives the storyline path of engine/storyline.py rather than starting
again. What was rule computation there is moved here unchanged in substance:

    cross_page_warnings      layout runs, shared claims, page-class blur
    deck_shape_findings      one gantt per deck, agenda needs ~10 pages
    lock_hash                a digest over the pages, so an edited plan
                             cannot pass as a confirmed one
    layout_candidates        candidates from argument_shape x deck pool

What was a call to an external model there (the architect writing theses and
allocating claims, the deck critic reading for contradictions, the gaps and
unused lists) does NOT come across: this tool adds no API key and makes no
network request. The agent in Claude Desktop writes the theses, and the tool
tells it which judgements it must make and how to report them. The split is
deliberate: the engine states facts it can compute, the agent states
judgements, and the consultant settles both.

The plan lives with the deck, next to deck_settings.yaml, so another machine
opening the same deck reads the same plan.
"""
import hashlib
from pathlib import Path

import yaml

REPO = Path(__file__).resolve().parents[1]

# The nine argument shapes a page_intent may declare (engine/page_intent.py
# FORMAT_SUMMARY is the single source; repeated here only as a check list).
SHAPES = ("parallel", "contrast", "causal_chain", "ranking", "matrix", "trend",
          "single_message_with_evidence", "sequence", "bridge")

PAGE_FIELDS = ("no", "section", "thesis", "why_here", "argument_shape",
               "series", "short_name", "evidence", "sources", "gaps")
SERIES_MAX = 6          # how many entries the strip above the title can hold


class PlanRefused(Exception):
    """A refusal a consultant should read, in plain words."""


def as_list(value):
    """A field that holds several things, whatever the agent sent.

    `list("Tariff timeline")` is fifteen one-letter items, and that is what
    the plan stored and printed on 2026-10-08: the consultant was shown an
    evidence column spelled out a letter at a time. A bare string is ONE
    item; a list is itself; nothing is nothing.
    """
    if value is None or value == "":
        return []
    if isinstance(value, (list, tuple)):
        return [x for x in value if x is not None and str(x).strip() != ""]
    return [value]


def plan_path(deck_path):
    """build/pp_io/<deck name>/deck_plan.yaml - beside deck_settings.yaml,
    so the plan travels with the deck exactly as the settings do."""
    from engine.deck_paths import deck_dir
    return deck_dir(deck_path) / "deck_plan.yaml"


def load_plan(deck_path):
    """The deck's plan, or None when it has none."""
    p = Path(plan_path(deck_path))
    if not p.exists():
        return None
    doc = yaml.safe_load(p.read_text(encoding="utf-8")) or {}
    return doc if isinstance(doc, dict) else None


def save_plan(deck_path, doc):
    p = Path(plan_path(deck_path))
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(yaml.safe_dump(doc, sort_keys=False, allow_unicode=True, width=100),
                 encoding="utf-8")
    return p


def plan_hash(pages):
    """A digest over the pages as written. Confirming stamps it; changing a
    page afterwards changes the digest, so the confirmation no longer
    matches and the plan has to go back to the consultant (the lock idea of
    engine/storyline.py, kept)."""
    canon = yaml.safe_dump([{k: p.get(k) for k in PAGE_FIELDS} for p in pages],
                           sort_keys=True, allow_unicode=True)
    return hashlib.sha256(canon.encode("utf-8")).hexdigest()[:12]


# ---------------------------------------------------------------------------
# what the engine can say about one planned page
# ---------------------------------------------------------------------------

def candidates_for(shape, deck_type, mapping_doc):
    """The layouts the engine could build this page on, and the ones that
    exist on the master but cannot be built. Reuses the selection functions
    so a plan can never promise a layout render_page would refuse."""
    from engine.page_intent import layout_capability
    from engine.storyline import layout_candidates
    cap = layout_capability(mapping_doc)
    allowed = layout_candidates([shape] if shape else [], deck_type, mapping_doc)
    buildable = [n for n in allowed if cap[n]["supported"]]
    blocked = [n for n in allowed if not cap[n]["supported"]]
    return sorted(buildable), sorted(blocked)


def nearest_alternatives(shape, deck_type, mapping_doc):
    """For a shape with nothing buildable: the shapes that DO have a
    buildable layout, with one of their layouts named, so the agent can put a
    real alternative in front of the consultant instead of guessing."""
    out = []
    for other in SHAPES:
        if other == shape:
            continue
        build, _ = candidates_for(other, deck_type, mapping_doc)
        if build:
            out.append((other, build))
    return out


def shape_problem(shape, deck_type, mapping_doc):
    """One sentence when an argument shape has no buildable layout at all,
    else None. The wording is the same in the plan and in the refusal a
    page_intent gets, so an agent meets one explanation, not two."""
    if shape not in SHAPES:
        return ("argument_shape %r is not one of the nine: %s"
                % (shape, ", ".join(SHAPES)))
    build, blocked = candidates_for(shape, deck_type, mapping_doc)
    if build:
        return None
    alts = nearest_alternatives(shape, deck_type, mapping_doc)
    alt_text = "; ".join("%s -> %s" % (s, ", ".join(ls)) for s, ls in alts)
    drawn = (" The master draws %s for it, but the generator cannot build %s yet."
             % (", ".join(blocked), "them" if len(blocked) > 1 else "it")) if blocked else ""
    return ("argument_shape %r has NO layout this tool can build.%s "
            "The nearest shapes that do: %s. "
            "Take this to the consultant and let them choose the shape; "
            "do not pick one yourself."
            % (shape, drawn, alt_text))


# ---------------------------------------------------------------------------
# the checks the engine runs over a whole plan
# ---------------------------------------------------------------------------

def layout_run_warnings(pages):
    """Adjacent pages that would take the same layout, EXCEPT inside one
    series: pages the consultant called a set are supposed to look alike,
    and that is what the series name says. engine/storyline.py warned about
    every run, which reported the intended ones as problems (owner order
    2026-10-07).

    A planned page carries no layout yet, so the run is read over the
    page's first candidate: that is what choose_layout would take.
    """
    out = []
    run_key, run_start, run_series = None, 0, None
    rows = [(p.get("no"), (p.get("candidates") or [None])[0], p.get("series")) for p in pages]
    for i, (_no, lay, series) in enumerate(rows + [(None, None, object())]):
        same = lay is not None and lay == run_key and series == run_series
        if same:
            continue
        length = i - run_start
        if run_key and length >= 2 and not run_series:
            out.append("pages %s-%s would all take %s; nothing marks them as a set, so the reader "
                       "reads a repeat rather than a parallel. Give them a series name if they ARE "
                       "a set, or vary the argument."
                       % (rows[run_start][0], rows[i - 1][0], run_key))
        run_key, run_start, run_series = lay, i, series
    return out


def series_warnings(pages):
    """A series whose pages do not share one buildable layout cannot keep
    the promise the series makes."""
    out = []
    groups = {}
    for p in pages:
        if p.get("series"):
            groups.setdefault(p["series"], []).append(p)
    for name, rows in sorted(groups.items()):
        shared = set(rows[0].get("candidates") or [])
        for r in rows[1:]:
            shared &= set(r.get("candidates") or [])
        if not shared:
            out.append("series %r: pages %s share no buildable layout, so they cannot be built as a "
                       "set. Either their argument shapes differ, or one of them is a shape with no "
                       "layout." % (name, [r.get("no") for r in rows]))
        shapes = {r.get("argument_shape") for r in rows}
        if len(shapes) > 1:
            out.append("series %r mixes argument shapes %s; pages in one set normally argue the same "
                       "way." % (name, sorted(x for x in shapes if x)))
    return out


def evidence_warnings(pages, source_keys):
    """Every source key a page cites must already be in the deck's store, and
    a page with neither sources nor a declared gap is not ready to build."""
    out = []
    have = set(source_keys or [])
    for p in pages:
        unknown = [k for k in as_list(p.get("sources")) if k not in have]
        if unknown:
            out.append("page %s cites source key(s) %s that the deck store does not hold; "
                       "save_source records them first, or they are gaps."
                       % (p.get("no"), ", ".join(sorted(unknown))))
        if not (as_list(p.get("sources")) or as_list(p.get("gaps"))):
            out.append("page %s names neither a source key nor a gap: say what evidence it stands on."
                       % p.get("no"))
    return out


def shared_claim_warnings(pages):
    """The same source on several pages: fine for a citation, a smell for a
    chart. Carried over from engine/storyline.cross_page_warnings."""
    out = []
    seen = {}
    for p in pages:
        for k in as_list(p.get("sources")):
            seen.setdefault(k, []).append(p.get("no"))
    for key, nos in sorted(seen.items()):
        if len(nos) > 2:
            out.append("source %r is cited on pages %s - legitimate for citations, a smell when two "
                       "of them are charts of the same numbers" % (key, nos))
    return out


def deck_shape_warnings(pages):
    """The counting preconditions from engine/storyline.deck_shape_findings,
    expressed over planned pages."""
    out = []
    if len(pages) < 2:
        out.append("a plan is for two pages or more; one page goes straight to render_page")
    nos = [p.get("no") for p in pages]
    if len(set(nos)) != len(nos):
        out.append("page numbers repeat: %s" % nos)
    return out


_FOOTNOTE_ROOM = {}


def footnote_room(layout):
    """(usable width in EMU, how many lines the page has room for) for a
    layout's footnote, read off the layout template, or None when the layout
    carries no footnote slot.

    The room is measured to the BOTTOM OF THE SLIDE, not to the box: the
    build extends the box downward before it gives up, so what finally
    decides is the page edge.
    """
    if layout in _FOOTNOTE_ROOM:
        return _FOOTNOTE_ROOM[layout]
    from pptx import Presentation
    from engine.resolve import FOOTNOTE_LINE_EMU
    path = REPO / "brand" / "dwdg" / "layouts" / ("%s.pptx" % layout)
    out = None
    if path.exists():
        try:
            prs = Presentation(str(path))
            slide_h = int(prs.slide_height)
            sh = next((x for x in prs.slides[0].shapes if x.name == "slot_footnote"), None)
            if sh is not None:
                out = (int(sh.width), max(1, int((slide_h - int(sh.top)) // FOOTNOTE_LINE_EMU)))
        except Exception:  # noqa: BLE001 - a template that cannot be read reports nothing
            out = None
    _FOOTNOTE_ROOM[layout] = out
    return out


def footnote_problems(pages, source_labels):
    """Pages whose sources will not fit the footnote, measured on the theme
    font before anything is built (owner order 2026-10-09).

    render_page refuses a page whose footnote runs off the slide, and until
    now the consultant found that out after confirming the plan. The count
    of source keys and their labels are both in the plan, so the same
    measurement runs here. The footnote line is the one build_footnote
    writes, so what is measured is what would print.
    """
    from engine.text_metrics import measured_lines, theme_typefaces
    face = (theme_typefaces(REPO / "brand" / "dwdg" / "layouts" / "data_table.pptx") or {}).get("minor")
    out = []
    for p in pages:
        keys = as_list(p.get("sources"))
        cands = as_list(p.get("candidates"))
        if len(keys) < 2 or not cands:
            continue
        room = next((r for r in (footnote_room(c) for c in cands) if r), None)
        if room is None:
            continue
        width, lines_room = room
        text = "Sources: " + ";  ".join("%d. %s" % (i + 1, source_labels.get(k, k))
                                        for i, k in enumerate(keys))
        need = measured_lines(text, max(width - 182880, 457200), 8.0, typeface=face)
        if need > lines_room:
            out.append("page %s cites %d sources; their footnote needs %d line(s) and the page has room for "
                       "%d. Cite fewer on this page, or split it in two, or shorten the labels in the deck "
                       "store (at most three words each). The line measured was: %s"
                       % (p.get("no"), len(keys), need, lines_room, text))
    return out


def strip_cell_emu(mapping_doc, layout, members):
    """How wide one entry of the series locator strip is on this layout: the
    title box split into equal cells. None when the layout draws no strip."""
    from pptx import Presentation
    cfg = ((mapping_doc.get("layouts") or {}).get(layout) or {}).get("series_strip")
    if not cfg or not members:
        return None
    path = REPO / "brand" / "dwdg" / "layouts" / ("%s.pptx" % layout)
    if not path.exists():
        return None
    try:
        title = next((s for s in Presentation(str(path)).slides[0].shapes if s.name == "slot_title"), None)
    except Exception:  # noqa: BLE001 - a template that cannot be read measures nothing
        return None
    return (int(title.width) // len(members)) if title is not None else None


def series_strip_problems(pages, mapping_doc):
    """What would stop a series locator strip being drawn (owner order
    2026-10-12), said at the plan rather than at the build.

    Three things: a page in a series with no short_name; a series with more
    entries than the strip holds; and a short_name too wide for its own cell,
    measured on the font it prints in. The size is never reduced to make one
    fit, so the only answer is a shorter word, and the consultant is the one
    who picks it.
    """
    from engine.text_metrics import text_width_emu
    out = []
    groups = {}
    for p in pages:
        if p.get("series"):
            groups.setdefault(str(p["series"]), []).append(p)
    for name, members in groups.items():
        missing = [str(p.get("no")) for p in members if not str(p.get("short_name") or "").strip()]
        if missing:
            out.append("series %r: page(s) %s carry no short_name. Every page of a series needs one: it is "
                       "the word that stands for the page in the strip above the title, two or three words at "
                       "most, and the consultant chooses it." % (name, ", ".join(missing)))
        if len(members) > SERIES_MAX:
            out.append("series %r has %d pages; the strip above the title holds %d. Split the series, or drop "
                       "the series name from the pages that do not belong in the run."
                       % (name, len(members), SERIES_MAX))
            continue
        cands = as_list(members[0].get("candidates"))
        layout = next((c for c in cands
                       if ((mapping_doc.get("layouts") or {}).get(c) or {}).get("series_strip")), None)
        if layout is None:
            continue
        cell = strip_cell_emu(mapping_doc, layout, members)
        if not cell:
            continue
        room = cell - 91440          # the cell's own side margins, as the eyebrow has
        for p in members:
            short = str(p.get("short_name") or "").strip()
            if not short:
                continue
            w = text_width_emu(short, 12.0, bold=True, typeface="Arial")
            if w > room:
                out.append("series %r: short_name %r on page %s needs %d EMU and its cell on %s holds %d, "
                           "%.1f pt too wide. Shorten it; the strip never prints below 12pt."
                           % (name, short, p.get("no"), w, layout, room, (w - room) / 12700.0))
    return out


def check_plan(pages, deck_type, mapping_doc, source_keys=(), source_labels=None):
    """Everything the ENGINE can say about a plan. Returns a dict of lists:
    blocking problems (the plan cannot be confirmed), warnings (the
    consultant should see them), and the per-page shape verdicts."""
    problems, warnings, per_page = [], [], []
    for p in pages:
        shape = p.get("argument_shape")
        build, blocked = candidates_for(shape, deck_type, mapping_doc)
        p["candidates"] = build
        if shape and shape not in SHAPES:
            problems.append("page %s: argument_shape %r is not one of the nine. They are: %s."
                            % (p.get("no"), shape, ", ".join(SHAPES)))
        trouble = shape_problem(shape, deck_type, mapping_doc)
        per_page.append({"no": p.get("no"), "argument_shape": shape,
                         "candidates": build, "not_buildable": blocked,
                         "problem": trouble})
        if trouble:
            problems.append("page %s: %s" % (p.get("no"), trouble))
    for row in (p for p in pages if not p.get("thesis")):
        problems.append("page %s has no thesis: one sentence, a judgement, not a number"
                        % row.get("no"))
    for row in (p for p in pages if not p.get("why_here")):
        warnings.append("page %s has no why_here: say why it sits at this point" % row.get("no"))
    problems += deck_shape_warnings(pages)
    warnings += layout_run_warnings(pages)
    warnings += series_warnings(pages)
    warnings += evidence_warnings(pages, source_keys)
    warnings += shared_claim_warnings(pages)
    problems += footnote_problems(pages, source_labels or {})
    problems += series_strip_problems(pages, mapping_doc)
    return {"problems": problems, "warnings": warnings, "pages": per_page}


# ---------------------------------------------------------------------------
# the judgements the ENGINE cannot make
# ---------------------------------------------------------------------------

AGENT_CHECKS = [
    ("contradiction", "Read every thesis against every other. Two pages that cannot both be true, "
                      "or one that denies what another asserts, is a contradiction. Name the page "
                      "numbers and say which wording has to change."),
    ("order", "Read the theses in page order. A page that states the conclusion of an argument "
              "before the pages carrying its evidence is out of order. Name the pages and say "
              "which should move."),
    ("evidence gap", "For each page, say whether the evidence named is enough to carry its thesis. "
                     "Where it is not, say what is missing and at what tier it would have to be."),
    ("so what", "Read each thesis and ask 'so what'. A thesis that only states a figure, a share or "
                "a growth rate is evidence, not a conclusion; say so and propose the judgement."),
    # owner order 2026-10-09, out of the live run: a page titled "trade rules
    # are the risk" carried five rows of which three were trade rules
    ("coverage", "Read each thesis against everything that page will hold: every row, every column, "
                 "every card. A thesis that covers only part of what is on the page is the wrong "
                 "thesis for it. Say which items the thesis leaves out, and propose either a thesis "
                 "that covers them all or a page that carries only what the thesis claims."),
]


def agent_check_text():
    """What the tool tells the agent to do with its own head, and how to
    report it. The engine computes none of these."""
    out = ["The engine cannot read meaning. Before you show the plan to the consultant, make these "
           "judgements yourself and write them under the table, one line each, in this form:",
           "    <kind> (pages N, M): <what is wrong and what you propose>"]
    for kind, what in AGENT_CHECKS:
        out.append("  %-14s %s" % (kind, what))
    out.append("Write 'none' against a kind you find nothing for. A plan shown to a consultant "
               "without a line for every kind above is not finished.")
    return "\n".join(out)
