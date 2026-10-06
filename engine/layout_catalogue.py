"""The layout catalogue the agent reads before it starts (owner order
2026-09-22).

An agent used to find out what a layout can hold by trying it: the five-box
page on wp_part2 cost three failed layouts before it landed on the fourth,
and a scatter chart, a threshold line and a locator map were each discovered
to be impossible half way through a page. An intern says "I cannot do that,
here is what I can do" before starting.

EVERY NUMBER HERE IS READ, never written down: the layouts come from
brand/dwdg/mapping.yaml (which the generator can fill: page_intent
.supported_layouts), the column and row counts from the params blocks and the
row_stack declaration that layout_params and the fit rule actually use, the
common misuse from the mapping's own `not_for` line. Two documents drifted
from the master this month by being hand-written (headed_columns "five
columns" while the master draws three, profile_row_stack "four rows" while
the engine clones a fifth), which is why this file derives instead.

What the tool set CANNOT draw is the one hand-written part: it names things
that do not exist in the mapping, so it lives in docs/LAYOUT_LIMITS.md and is
read in verbatim.
"""
import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))
LIMITS_DOC = REPO / "docs" / "LAYOUT_LIMITS.md"

# how a chart element's chart_type reads in one phrase
CHART_WORDS = {
    "stacked_column": "stacked columns",
    "column": "plain columns",
    "combo_column_line": "columns plus one line",
    "waterfall": "a waterfall",
}


def _mapping():
    import yaml
    return yaml.safe_load((REPO / "brand/dwdg/mapping.yaml").read_text(encoding="utf-8"))


def _counts(name, lay, params):
    """(low, high, what is counted) for a layout that repeats a slot, else None."""
    block = (params or {}).get(name) or {}
    if block.get("kind") == "columns":
        word = "cards" if str(block.get("slot_prefix") or "col") == "card" else "columns"
        return int(block.get("min_n", 2)), int(block.get("max_n", block.get("factory_n", 2))), word
    if block.get("kind") == "rows":
        return int(block.get("min_n", 2)), int(block.get("max_n", block.get("factory_n", 2))), "rows"
    rows = ((lay.get("row_stack") or {}).get("rows")) or []
    if rows:
        # the fit rule takes 2 as the floor and the declared rows as the ceiling
        return 2, len(rows), "rows"
    return None


def _structure(name, lay, els, counts):
    """The page in one phrase: what a reader sees, not what the code calls it."""
    roles = {e.get("role") for e in els.values() if isinstance(e, dict)}
    kinds = {e.get("kind") for e in els.values() if isinstance(e, dict)}
    has_chart = "chart" in kinds
    has_table = "table_region" in kinds
    if "cover" in name or "study_title" in roles:
        return "cover page, title and one genre line"
    if "section_statement" in roles:
        return "section divider: a band on the left, one statement across the top"
    if has_chart and has_table:
        return "chart on the left two thirds, a table on the right third"
    if has_chart and "column_header" in roles:
        return "chart across the top, a row of cards under it"
    if has_chart and "insights_body" in roles:
        return "chart on the left, a reading rail on the right"
    if has_chart:
        return "one chart across the body"
    if has_table:
        return "one table across the body"
    if "deliverable_outline" in roles:
        return "body on the left, a narrow sidebar on the right"
    if "row_label" in roles:
        return "%s stacked rows, a coloured label left of each" % (("%d to %d" % counts[:2]) if counts else "several")
    if "column_header" in roles:
        return "%s columns side by side, a header over each" % (("%d to %d" % counts[:2]) if counts else "several")
    return "text page"


def _takes(name, lay, els, counts):
    """What the page_intent must carry, in the units a writer knows."""
    roles = [e.get("role") for e in els.values() if isinstance(e, dict)]
    chart = next((e for e in els.values() if isinstance(e, dict) and e.get("kind") == "chart"), None)
    has_table = any(isinstance(e, dict) and e.get("kind") == "table_region" for e in els.values())
    out = []
    if chart:
        ct = str(chart.get("chart_type"))
        if ct == "waterfall":
            out.append("one waterfall unit (a start column, signed steps, an end column)")
        else:
            out.append("one series unit drawn as %s" % CHART_WORDS.get(ct, ct))
    if "insights_body" in roles:
        out.append("1+ headed text units in the rail")
    if counts and "column_header" in roles:
        out.append("%d to %d headed text units, one per %s" % (counts[0], counts[1], counts[2].rstrip("s")))
    if counts and "row_label" in roles:
        out.append("%d to %d headed text units, one per row" % (counts[0], counts[1]))
    if has_table:
        out.append("one table unit, 1 to 8 rows and up to 3 column labels, cells of text or a rating")
        # what the cells may cite (owner order 2026-09-22): the capability has
        # been on this path since 2026-09-17, but nothing the agent reads said
        # so, and an agent building two table pages concluded the pages could
        # carry no figures at all
        out.append("a cell may cite a {number} token carried by a number unit with head: null, "
                   "and prints the value with its footnote marker")
        out.append("rating cells are the brand green for a strong rating; when a strong rating is a BAD thing "
                   "(a risk register, an exposure) the table unit says polarity: negative and they print grey "
                   "for strong, green for none, with a High / Moderate / Low legend; one column may differ from "
                   "the rest with {label: \"Difficulty\", polarity: negative} in col_labels")
        if not chart:
            out.append("optional comment card on the right (a text unit with aside: right)")
    if "deliverable_outline" in roles:
        out.append("headed text units in the body, headless ones in the sidebar")
    if "section_statement" in roles:
        out.append("the conclusion as the statement and exactly one text unit under it")
    if "study_title" in roles:
        out.append("one cover unit, alone on the page")
    if "sources_and_notes" in roles or "footnote" in roles:
        out.append("footnote with the sources")
    else:
        out.append("NO footnote slot: use only for pages with no sourced figures")
    return "; ".join(out)


def usable_misuse(text, supported, known_layouts):
    """The mapping's `not_for` line with any bracket that points at a layout
    the generator cannot build stripped out (owner order 2026-09-22).

    The mapping writes its misuse lines for a human: "aspects with an order or
    causal chain (process_chain)". Copied into the catalogue verbatim, that
    bracket reads as a recommendation, and an agent building page 5.6 of
    battery_wp_part4_5 took it as one - process_chain is drawn on the master
    but the generator does not build it. The mapping text is left alone; only
    the copy the agent reads loses the name. A bracket naming several layouts
    keeps the ones that ARE buildable, and a bracket that names no layout at
    all (a plain aside) is left as it is.
    """
    def _fix(mo):
        names = [x.strip() for x in re.split(r"[,/]|\bor\b", mo.group(1)) if x.strip()]
        named = [n for n in names if n in known_layouts]
        if not named:
            return mo.group(0)          # a plain aside, not a recommendation
        keep = [n for n in named if n in supported]
        return (" (%s)" % ", ".join(keep)) if keep else ""
    return re.sub(r"\s*\(([^)]*)\)", _fix, text).strip()


def catalogue_lines(mapping_doc=None):
    """One block per layout the generator can actually fill."""
    from engine.page_intent import supported_layouts
    m = mapping_doc or _mapping()
    params = m.get("params") or {}
    lines = ["LAYOUT CATALOGUE (generated from brand/dwdg/mapping.yaml: these are the pages that exist)"]
    for name in supported_layouts(m):
        lay = m["layouts"][name]
        els = lay.get("elements") or {}
        counts = _counts(name, lay, params)
        shapes = ", ".join(lay.get("shapes") or []) or "no argument shape"
        lines.append("- %s [%s]: %s" % (name, shapes, _structure(name, lay, els, counts)))
        lines.append("    takes: %s" % _takes(name, lay, els, counts))
        misuse = (lay.get("not_for") or [None])[0]
        if misuse:
            lines.append("    not for: %s" % usable_misuse(misuse, set(supported_layouts(m)), set(m["layouts"])))
    return lines


def limits_lines():
    """The hand-written list of what cannot be drawn, verbatim from
    docs/LAYOUT_LIMITS.md (its headings and bullets, without the notes to
    ourselves at the top)."""
    if not LIMITS_DOC.exists():
        return ["CANNOT BE DRAWN: docs/LAYOUT_LIMITS.md is missing, so this list could not be read"]
    out, keep = [], False
    for raw in LIMITS_DOC.read_text(encoding="utf-8").splitlines():
        line = raw.rstrip()
        if line.startswith("## "):
            keep = True
            out.append(line[3:].upper() + ":")
            continue
        if not keep:
            continue
        if line.startswith("- ") or line.startswith("  "):
            out.append("  " + line.strip())
    return ["CANNOT BE DRAWN AT ALL (say so before building, never discover it half way):"] + out


def catalogue_text(mapping_doc=None):
    """The catalogue and the limits, as the tool description carries them."""
    return "\n".join(catalogue_lines(mapping_doc) + [""] + limits_lines())


if __name__ == "__main__":
    print(catalogue_text())
