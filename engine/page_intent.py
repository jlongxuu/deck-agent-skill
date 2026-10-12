#!/usr/bin/env python3
"""page_intent -> a private claims registry + a spec.yaml for build_page.

Owner ruling 2026-09-10: the consultant's side of the contract is one file
(docs/PAGE_INTENT.md) - what the page says, what shape the argument has,
the content units with their words, numbers and sources. This module
turns it into what build_page needs, deterministically, with no model
call. Slots are filled by ROLE from the layout's mapping entry (owner
ruling 2026-09-10, second revision: no per-layout hand code), so every
layout whose text roles the three unit kinds can fill is available; the
others are listed as not yet supported.

    from engine.page_intent import generate
    generate("build/standalone/p/page_intent.yaml", "build/standalone/p")
"""
import re
from datetime import datetime
import sys
from pathlib import Path

import yaml

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

KINDS = {"series", "number", "text", "table", "cover", "waterfall"}
TOKEN = re.compile(r"\{([a-z_0-9]+)\}")

# Text-element roles the generator can fill, and from what. Roles outside
# this map need a unit kind that does not exist yet (people, steps, logos,
# table cells, cover fields) - a layout carrying one is not yet supported.
FILLABLE_ROLES = {
    "page_title": "conclusion", "section_statement": "conclusion",
    "section_label": "headers.label or the section name",
    "chart_column_header": "headers.chart or the series words",
    "insights_column_header": "headers.rail",
    "page_subhead": "headers.subhead", "case_subhead": "headers.subhead",
    "insights_body": "units with a head (head + body entries)",
    "column_header": "one unit with a head per column", "column_body": "that unit's words",
    "row_label": "one unit with a head per row", "row_body": "that unit's words",
    "deliverable_outline": "units with a head (head + body entries)",
    "priorities_sidebar": "text units without a head (bullets)",
    "sources_and_notes": "assembled from the sources", "footnote": "assembled from the sources",
    # cover_title (owner ruling 2026-09-14): filled from ONE cover unit
    "study_title": "the cover unit's title", "genre_line": "the cover unit's subtitle, with the client",
    "cover_date": "the cover unit's date, else the current month and year",
}
# standalone tables (owner ruling 2026-09-11): a table unit is built as a
# native PowerPoint table on the data_table layout, geometry from content;
# table_block's shape grid is the deck path's and is not a standalone candidate
TABLE_LAYOUT = "data_table"

# content size rule (owner ruling 2026-09-15): 14 pt by default; 13, then 12,
# then 11 when the page does not fit; below 11 the page is refused with the
# slot that overflows and by how much. Whitespace no longer moves the size.
SIZE_DEFAULT, SIZE_MIN, SIZE_MAX = 14, 11, 14
THIN_PAGE_EMPTY = 0.50  # the hint line's threshold: body elements cover less than half of the body area


def body_whitespace(used_emu, avail_emu):
    """Share of the body area (title box bottom to the footer rule) not
    occupied by body elements; only the thin-page hint reads it."""
    if not avail_emu:
        return 0.0
    return max(0.0, 1.0 - float(used_emu) / float(avail_emu))


def choose_content_size(measure):
    """measure(size) -> (fits, used_emu, avail_emu, overflow_lines).
    Returns (size or None, note, refusal or None, thin_hint or None)."""
    reasons = {}
    chosen = None
    for size in range(SIZE_MAX, SIZE_MIN - 1, -1):
        fits, used, avail, over = measure(size)
        if fits:
            chosen = (size, used, avail)
            break
        reasons[size] = over
    if chosen is None:
        over11 = reasons.get(SIZE_MIN) or ["the body does not fit"]
        return None, "", ("the copy does not fit even at %dpt, the smallest content size:\n- %s\nShorten the copy (short bullets fit "
                          "better than a paragraph), split the page in two, or choose a layout with more room. A consultant may still "
                          "set a smaller size on a finished page with edit_page." % (SIZE_MIN, "\n- ".join(over11))), None
    size, used, avail = chosen
    if size == SIZE_MAX:
        note = "content size: %dpt" % size
    else:
        larger = [str(x) for x in range(SIZE_MAX, size, -1)]
        first_reason = (reasons.get(SIZE_MAX) or reasons.get(size + 1) or ["does not fit"])[0]
        note = "content size: %dpt (%s do%s not fit: %s)" % (size, " and ".join(larger) if len(larger) <= 2 else ", ".join(larger),
                                                          "es" if len(larger) == 1 else "", first_reason)
    empty = body_whitespace(used, avail)
    hint = ("page is thin: the body area is about %d percent empty" % round(100 * empty)) if empty >= THIN_PAGE_EMPTY else None
    return float(size), note, None, hint
STANDALONE_EXCLUDED = {"table_block": "shape-grid table; standalone tables are native tables on data_table"}
UNIT_KIND_FOR_ROLE = {  # what a layout would need before it can be supported
    "person_name_role": "person", "profile_relevance_bullets": "person", "experience_entries": "person",
    "name_and_link": "person", "person_card": "person", "expert_row": "person", "rail_header": "person",
    "case_number": "case numbering", "sector_label": "case numbering", "case_intro": "case",
    "half_header": "logo wall", "step_duration": "step", "step_objective": "step", "step_how": "step",
    "premise_band": "step", "chart_header": "retired",
    "rail_category": "rating grid", "rail_number": "rating grid", "row_cell": "rating grid",
    "rating_legend": "rating grid",
}
RETIRED = {"chart_full"}
NOT_CHOOSABLE = {"tc_agenda_object", "gantt_timeline"}  # think-cell managed, no text payload

# The format, compact, so a caller that cannot read docs/PAGE_INTENT.md
# (Claude Desktop's sandbox does not see this machine) gets it with every
# refusal and in the tool description. Keep in step with the doc.
FORMAT_SUMMARY = """page_intent format (docs/PAGE_INTENT.md):
required: conclusion (one sentence; every figure as {number_id}), argument_shape
  (parallel|contrast|causal_chain|ranking|matrix|trend|single_message_with_evidence|sequence|bridge), units (list)
optional: notes (what a reader has to know to read the page right: [{text: the note, at: {unit: <unit id>} |
  {row: <row label>} | {cell: [row, column]}}]. The footnote numbers them 1. 2. 3. and the page raises the
  matching number at that spot. A raised number on a page means a note and never a source. Write one only
  where a reader who skips it would misread the page: method, perimeter, definition, assumption, data gap.
  Never a source), section (the deck section this page belongs to; the table of contents groups pages by it, a page
  without one stays out of it), scope (REQUIRED on every page but a cover: one line on what the figures cover and over
  what period; it becomes every claim's perimeter), headers {chart, rail, subhead, label}, sources {key: {label, url} | {label, kind: model|document}},
  page, verbatim (sentences kept in an outside author's wording: [{text: the sentence as they wrote it, source:
  the key of the source that says it}]; the house style is not applied to them, the gate report names each one,
  and the source must be cited by a unit on the page so the footnote says whose wording it is),
  layout (names one layout when several candidates fit), series (the name of the SET this page belongs
  to: pages sharing it keep the layout of the first one, because the repeated layout is what tells the reader
  they are parallel; leave it out unless the consultant said these pages are a set)
unit kinds:
  series: id, words, unit (Mt|kt|kg|units|count|share|GWh|EUR|EUR_M|EUR_bn|USD|USD_M|USD_bn|MAD|MAD_M|MAD_bn|kW|kWh|...;
          the header and every token print the abbreviation: %, GWh, MAD bn), columns [category labels along the
          axis, e.g. years or names], rows {series name: [one number per column]}, source;
          optional parts_of_one_total: true (segments stack to a real total), note, colors {category label:
          theme role} to colour the chart by category at build time (roles tx2, accent1..accent6, dk1, dk2,
          lt1, lt2, bg1, bg2; no hex values), or a LIST of categories to colour in the brand's emphasis order;
          optional forecast_from (a column name: from it on the points are forecast, drawn in the series colour at
          40 percent with dk1 labels, and the unit line says "forecast from <column>");
          optional line_rows [row names drawn as a line on a shared axis; the other rows are columns: the page takes
          the combination layout, one line row]; on a trend or contrast page a series unit plus a table unit takes
          the chart_with_table layout (chart on the left two thirds, native table on the right, no rail);
          optional chart label fields: decimals (auto | 0 | 1; auto prints no decimals when every value is an
          integer), percentages (true | false; default on for parts of one total, off for a base plus range
          construction or one series), series_names (true | false | legend; default beside the first column
          when the chart has two or more rows, none for a single series)
  number: id, head, words (sentence with {number_id} tokens), numbers {number_id: {value, unit, words}}, source;
          head: null keeps the unit off the page as a block: its tokens are cited from the conclusion, the
          title and the cells of a table unit (a table page carries its figures this way)
  text:   id, head, words, and either source (a sourced statement, cited in the footnote)
          or reads (id of the unit whose data the sentence reads); on a table page, aside: right makes the
          unit the comment card right of the table (one per page; head and words required; form paragraph
          or bullets)
  waterfall: id, words (chart caption), unit, steps [ordered {label, value}: the first and the last are the end
          columns, the ones between are signed steps; the last value may be the word total, which think-cell then
          computes as start plus steps], source; optional note, decimals, colors {ends, up, down: theme roles}
          (default from the mapping: end columns tx2, increases accent3, decreases accent6). Shape bridge; layout
          waterfall_with_insights with the insights rail on the right.
  cover:  id, title (study name, up to 110 characters), optional subtitle (genre line, up to 60), date (up to
          20; default the current month and year), client (appended to the subtitle as "... for <client>").
          A cover unit stands alone: no conclusion, no argument_shape, no other unit; the page is cover_title.
  table:  id, words (table caption), row_labels [up to 8], col_labels [up to 8; an entry may be a group
          {group: "Local mastery", cols: ["China", "Europe"]} for a two-layer header], cells [[one fragment, a
          list of 1-4 fragments (a fragment may cite a {number_id} token: value and unit abbreviation, with no
          source marker after it),
          or a RATING strong / partial / none (2 / 1 / 0) per column] per row, empty
          allowed], source (ONE key, or a LIST of keys when the whole table rests on several); optional
          row_sources [one entry per row: a key, a list of keys, or empty for the table's own], cell_sources
          [the same shape as cells, for a cell that cites something its row does not]. Every key named this
          way reaches the footnote, in the order a reader meets it going down the table; NOTHING is printed
          beside the row or the cell, because a raised number on a page means a note (Seb 2026-10-08);
          optional polarity: negative when a strong rating is a BAD thing (a risk, a gap, an
          exposure): strong prints in the template grey (accent6) and none in the brand green, and the legend reads
          High / Moderate / Low, instead of green on strong and Strong / Partial / None. ONE COLUMN may take its
          own direction with a col_labels entry {label: "Difficulty", polarity: negative} - a table where a high
          Value is good and a high Difficulty is bad prints both, and the legend names each column; optional rating_labels {strong: "Primary driver", partial: "Limited driver"} (the
          legend words; default Strong / Partial / None), row_header (over the
          row labels, default empty), note, numbered: true (headers print "1. 2. 3."), highlight_col
          {col: 3, label: "Focus on this proposal"} (brand-green frame around that column, the label as a
          tag on top), shade_row: 3 (light-green row), axis: dots | arrows | gradient (an axis drawn above the
          table in place of the green header row: a grey line with one brand-green dot per column [with axis: dots a
          col_labels entry may be {label, sub}: the stage name bold over a second regular line; the row-label column is
          1114750 EMU, regular; band_last_row: true draws a light gradient band under the last row], one arrow
          block per column carrying the text of axis_labels [one per column, e.g. year ranges], or a gradient
          wedge across the columns; the column names print above it), spans: [{label, from, to}] (cross-column
          bars, each a row of its own after the last data row or after the row named by an optional after;
          from and to are 1-based data columns, from <= to), bullets: false (cells default to one bullet per
          fragment, the three-column page's glyph; row labels never carry one). The page is a native table
          whose geometry follows the content; there is no rail. Cells, bullets and row labels are TELEGRAPHIC fragments: no subject,
          no article, no closing punctuation, one to four per cell ("Automotive quality systems", "Low to
          moderate", "Bosch, June 2026"); full sentences belong to the conclusion and the chart rail only.
          No slot explains how to read the page ("read each column", "what we compare" are blocked).
          Columns repeating the same set of labels (Scope / Approach / Trade-off) ARE a matrix: use one
          table unit, labels once as row_labels.
words may be ONE string or a LIST of strings; each list item renders as one bullet in a column body. In the
  chart rail and the main body the list becomes indented bullets under the head (form: bullets, the default:
  two to four telegraphic items) or ONE paragraph (form: paragraph); bare parallel lines are not a form.
  The rail says what the chart cannot show (why, what it means, scope and confidence) and never repeats a
  figure or a category name already printed on the chart.
the title prints on at most two lines at 22pt across the title box (tokens counted as they print); a longer
  title is refused with the overflow in characters. Profile label boxes are tx2 unless label_color says otherwise.
a {token} prints the value with its unit as an ABBREVIATION (share -> "30%", Mt -> "6.48 Mt", EUR_bn -> "\u20ac1.2bn",
  MAD_bn -> "MAD 72.1bn", USD -> "$3.5M"); count and units tokens print the bare number, so the sentence carries
  the noun: "{sites} German sites" prints "2 German sites". A share is a FRACTION between 0 and 1: 0.5 prints
  "50%"; 50 is refused. Units are never spelled out on the page (percent, gigawatt hours, million euro are
  blocked by the unit-spelled-out rule; "3.5 million vehicles" is a count and stays a word).
source labels: at most three words - the organisation and a year ("DWDG study 2026", "KED Global");
  the footnote prints the label only, a URL becomes its hyperlink, description text never prints.
chart value-label precision (e.g. "250.0") is a think-cell setting on the template chart, not controllable here.
layouts the generator builds: trend -> stacked_column_with_insights; contrast -> column_simple_with_insights;
  parallel -> headed_columns (2 to 3 columns, one per unit with a head; the master draws three) or main_with_sidebar (headed units
  in the main body, headless text units in the sidebar) or data_table (when the page_intent carries a
  table unit); matrix -> data_table (one table unit, up to 8 rows x 8 columns, built as a native table
  sized from the content, the largest size in the band at which it fits its region);
  single_message_with_evidence -> single_text_block (the conclusion as the statement plus ONE text unit as the body
    line under it; a placeholder page is a conclusion, one text unit and the section name) or profile_row_stack (2 to 4
  units with a head, one per row: a case, a company or a deployment on fixed dimensions; the label boxes take
  the emphasis colours in order or label_color; words may be sections {head, style: bullet | check | cross, items}).
content size: chosen by the generator, one size for the page: 14pt by default; 13, then 12, then 11 when
  the page does not fit (refused when 11 does not fit either, naming the slot that overflows and by how
  much). The return prints the size; a page whose body elements cover less than half of the body area
  gets a hint line ("page is thin"). A consultant can change sizes afterwards with edit_page (any size; the footer stays 8pt).
subheads describe, the title judges: the subhead, the chart header and the rail header name the object and
  its dimension in one phrase (no comma clauses, no already / proven / strong / leading / best / ready /
  built for / in place / why / therefore / shows that / means that); units, years, year ranges, regions and
  scope qualifiers go in round brackets ("Pack capacity (kilowatt hours)", "Announced routes (2025 to 2026)"),
  aspects are joined with "and"; the subhead-asserts and subhead-clause gates block the rest.
chart header: two lines in one element - headers.chart (or the series words) as the title, 14pt bold, then the
  unit's abbreviation (config/unit_names.yaml) at 12pt regular; never type the unit into the title - a bracketed
  unit in headers.chart is refused with the title to write instead.
column order: a category axis prints its columns by value, largest first (a stacked column by the column
  total); order: asc | as_given on the series unit changes that; a time axis keeps time order.
not yet supported (need a unit kind that does not exist): bio_profile, person_grid (person), cover_title
  (cover), labeled_row_stack (case numbering), left_rail_menu (case), logo_wall (logos), process_chain
  (steps); table_block (rating grid, deck path only); chart_full retired; gantt_timeline,
  tc_agenda_object think-cell managed.
Anything else (tier, type, row_vocabulary, language, ...) is ignored and reported back.
emphasis colours, in this order (mapping emphasis_order, set by the brand owner): tx2 (the brand green
  00C259), then accent1, accent5, accent4, then the other theme colours. Table headers and highlight frames
  take the first; a chart category without a named role takes the next unused one. Never a hex value.
house style the renderer blocks on: say what a thing IS - never "X, not Y", "rather than",
  "instead of"; no vague quantifiers; every figure a {token}; no closing punctuation on the conclusion."""

KNOWN_TOP = {"page", "section", "deck_type", "conclusion", "argument_shape", "scope",
             "headers", "sources", "units", "layout", "series", "verbatim", "notes"}
THEME_ROLES = ("tx1", "tx2", "bg1", "bg2", "accent1", "accent2", "accent3", "accent4", "accent5", "accent6", "dk1", "dk2", "lt1", "lt2")
KNOWN_UNIT = {"series": {"id", "kind", "words", "unit", "columns", "rows", "source", "colors", "order",
                         "parts_of_one_total", "note", "decimals", "percentages", "series_names", "line_rows", "forecast_from"},
              "number": {"id", "kind", "head", "words", "numbers", "source", "form"},
              "text": {"id", "kind", "head", "words", "reads", "source", "label_color", "form", "aside"},
              "table": {"id", "kind", "words", "row_labels", "col_labels", "cells", "source",
                        "row_sources", "cell_sources",
                        "row_header", "note", "numbered", "highlight_col", "shade_row", "bullets", "rating_labels",
                        "axis", "axis_labels", "spans", "band_last_row", "polarity"},
              "cover": {"id", "kind", "title", "subtitle", "date", "client"},
              # owner order 2026-09-15: a bridge from one level to another (master page 19)
              "waterfall": {"id", "kind", "words", "unit", "steps", "source", "note", "decimals", "colors"}}


# ---------------------------------------------------------------------------
# field types, checked once at the entrance (owner order 2026-10-09)
# ---------------------------------------------------------------------------
# A field given the wrong SHAPE used to reach code that assumed the right one
# and crash there. Two real page_intents in build/standalone carry a unit
# whose `source` is a list of keys, and both died 500 lines later on
# `TypeError: unhashable type: 'list'`; a Desktop run on 2026-10-08 hit the
# same thing and the tool call came back failed rather than refused. The
# shapes are declared here and checked before anything reads them, so the
# answer is always a sentence naming the field, what it takes and what came.
#
# Deliberately narrow: a str field refuses a list or a mapping but accepts a
# number (YAML reads `date: 2026` as an int and str() is the right answer),
# and an absent field is never a problem. The point is to catch the three
# confusions that actually happen, not to re-type the whole format.
STR, LIST, DICT, BOOL, INT, STR_OR_LIST, DICT_OR_LIST = (
    "text", "a list", "a mapping", "true or false", "a whole number",
    "a source key, or a list of source keys", "a mapping or a list")

TOP_TYPES = {"page": STR, "section": STR, "deck_type": STR, "conclusion": STR,
             "argument_shape": STR, "scope": STR, "layout": STR, "series": STR,
             "headers": DICT, "sources": DICT, "units": LIST, "verbatim": LIST,
             "notes": LIST}

UNIT_TYPES = {"id": STR, "kind": STR, "head": STR, "unit": STR, "form": STR,
              "aside": STR, "label_color": STR, "order": STR, "axis": STR,
              "row_header": STR, "note": STR, "title": STR, "subtitle": STR,
              "date": STR, "client": STR, "reads": STR, "polarity": STR,
              "source": STR_OR_LIST,
              "row_sources": LIST, "cell_sources": LIST,
              "numbers": DICT, "colors": DICT_OR_LIST, "highlight_col": DICT,
              "columns": LIST, "rows": DICT_OR_LIST, "series_names": STR_OR_LIST,
              "line_rows": LIST, "steps": LIST, "row_labels": LIST,
              "col_labels": LIST, "cells": LIST, "axis_labels": LIST,
              "spans": LIST,
              "numbered": BOOL, "percentages": BOOL, "parts_of_one_total": BOOL,
              "bullets": BOOL, "band_last_row": BOOL,
              "decimals": INT, "shade_row": INT,
              "rating_labels": DICT_OR_LIST}


def source_keys(value):
    """A `source` field as the list of keys it names. One key is a list of
    one; a list of keys comes back as it is; nothing comes back empty.

    A table rests on more than one source more often than not: five rows of
    risk, four sources (the live run of 2026-10-08). Everywhere else a unit
    is ONE statement and takes one key."""
    if value is None or value == "":
        return []
    if isinstance(value, list):
        return [str(x).strip() for x in value if str(x or "").strip()]
    return [str(value).strip()]


def ordered_notes(intent):
    """The page's notes, in the order a READER meets them, numbered from 1.

    A note is numbered and the page raises that number where the note
    applies (Seb, 2026-10-08). The order is the page's own, not the order
    they happen to be typed in: units in the order they stand in the
    intent, and inside a table unit, row by row and column by column. Two
    notes on the same spot keep the order they were written in.

    Returns [{text, at, no, key}] where key is the sort key used.
    """
    units = intent.get("units") or []
    pos_of_unit = {u.get("id"): i for i, u in enumerate(units) if isinstance(u, dict)}
    table = next((u for u in units if isinstance(u, dict) and u.get("kind") == "table"), None)
    rows_of_table = [str(x) for x in ((table or {}).get("row_labels") or [])]
    t_pos = pos_of_unit.get((table or {}).get("id"), len(units))
    out = []
    for i, n in enumerate(intent.get("notes") or []):
        at = (n or {}).get("at") or {}
        if "unit" in at:
            key = (pos_of_unit.get(at["unit"], len(units)), 0, 0, i)
        elif "row" in at:
            ri = rows_of_table.index(str(at["row"])) if str(at["row"]) in rows_of_table else len(rows_of_table)
            key = (t_pos, ri + 1, 0, i)
        elif "cell" in at:
            c = list(at["cell"]) + [0, 0]
            key = (t_pos, int(c[0]), int(c[1]), i)
        else:
            key = (len(units) + 1, 0, 0, i)
        out.append({"text": str((n or {}).get("text") or ""), "at": at, "key": key})
    out.sort(key=lambda x: x["key"])
    for j, n in enumerate(out, 1):
        n["no"] = j
    return out


def table_row_source_keys(u):
    """The source keys each ROW of a table prints, after the fallback.

    A row that names none of its own stands on the table's `source`, so that
    a table where three rows of five carry their own is still readable: every
    row gets a marker, the row's own or the table's. A table that names no
    row_sources and no cell_sources at all returns nothing, and the page is
    exactly what it was before 2026-10-09.
    """
    rows = u.get("row_sources") or []
    cells = u.get("cell_sources") or []
    if not rows and not cells:
        return []
    own = source_keys(u.get("source"))
    out = []
    for ri in range(len(u.get("row_labels") or [])):
        keys = source_keys(rows[ri]) if ri < len(rows) else []
        out.append(keys or own)
    return out


def table_cell_source_keys(u):
    """The source keys each CELL prints, where a cell names its own. A cell
    that names none prints nothing: its row's marker already stands."""
    cells = u.get("cell_sources") or []
    if not cells:
        return []
    return [[source_keys(e) for e in (row if isinstance(row, list) else [])] for row in cells]


def table_source_keys(u):
    """Every source key a table unit names, once each, in the order a READER
    meets it: row by row, each row's own marker before the markers inside its
    cells, and anything the table names but never prints at the end. That is
    the order assign_source_numbers gives the footnote numbers in, so a
    reader meeting marker 2 has already met marker 1."""
    rows = table_row_source_keys(u)
    cells = table_cell_source_keys(u)
    out = []

    def add(keys):
        for k in keys:
            if k not in out:
                out.append(k)

    for ri in range(len(u.get("row_labels") or [])):
        add(rows[ri] if ri < len(rows) else [])
        for entry in (cells[ri] if ri < len(cells) else []):
            add(entry)
    add(source_keys(u.get("source")))     # named but never printed: still cited
    return out


def _collect_keys(value):
    """Every source key inside a source field, however deeply it nests
    (source, row_sources, cell_sources all reduce to the same keys)."""
    if value is None:
        return []
    if isinstance(value, list):
        out = []
        for x in value:
            out += _collect_keys(x)
        return out
    return [value]


def _shape_of(value):
    """What the writer actually sent, in the words the expectations use."""
    if isinstance(value, bool):
        return "true or false"
    if isinstance(value, dict):
        return "a mapping"
    if isinstance(value, list):
        return "a list"
    if isinstance(value, (int, float)):
        return "a number"
    return "text"


def _type_ok(value, want):
    if want is STR:
        return not isinstance(value, (list, dict))
    if want is LIST:
        return isinstance(value, list)
    if want is DICT:
        return isinstance(value, dict)
    if want is BOOL:
        return isinstance(value, bool)
    if want is INT:
        if isinstance(value, bool) or isinstance(value, (list, dict)):
            return False
        try:
            int(value)
        except (TypeError, ValueError):
            return False
        return True
    if want is STR_OR_LIST:
        return (not isinstance(value, (dict,))) and (
            not isinstance(value, list) or all(not isinstance(x, (list, dict)) for x in value))
    if want is DICT_OR_LIST:
        return isinstance(value, (dict, list))
    return True


def type_problems(intent):
    """Every field whose SHAPE is wrong, in plain sentences. Runs before any
    other check, so nothing downstream has to guess."""
    out = []
    for key, want in TOP_TYPES.items():
        if key not in intent or intent[key] is None:
            continue
        if not _type_ok(intent[key], want):
            out.append("%s takes %s; got %s" % (key, want, _shape_of(intent[key])))
    srcs = intent.get("sources")
    if isinstance(srcs, dict):
        for k, v in srcs.items():
            if v is not None and not isinstance(v, dict):
                out.append("sources[%r] takes a mapping (label, kind, url, tier); got %s" % (k, _shape_of(v)))
    units = intent.get("units")
    if not isinstance(units, list):
        return out
    for i, u in enumerate(units):
        if not isinstance(u, dict):
            out.append("units[%d] takes a mapping (one unit); got %s" % (i, _shape_of(u)))
            continue
        where = "unit %r" % u["id"] if u.get("id") else "units[%d]" % i
        for key, want in UNIT_TYPES.items():
            if key not in u or u[key] is None:
                continue
            if not _type_ok(u[key], want):
                out.append("%s: %s takes %s; got %s" % (where, key, want, _shape_of(u[key])))
    return out


class IntentError(ValueError):
    """The page_intent does not follow docs/PAGE_INTENT.md, or does not fit."""


def looks_like_path(s):
    """A page_intent argument is a PATH only when it is one short line
    naming a .yaml/.yml file; anything else is YAML text."""
    s = str(s).strip()
    if "\n" in s or len(s) > 240 or not s.lower().endswith((".yaml", ".yml")):
        return False
    try:
        return Path(s).is_file()
    except OSError:
        return False


def _words_list(words):
    """words as the list of items it stands for (one string -> one item);
    an item is a string or a section dict (profile rows, 2026-09-14)."""
    if words is None:
        return []
    return list(words) if isinstance(words, list) else [str(words)]


ITEM_STYLES = ("bullet", "check", "cross")


def _words_item_ok(w):
    if isinstance(w, str):
        return True
    if not isinstance(w, dict) or not w:
        return False
    if "head" in w or "items" in w:
        if set(w) - {"head", "items", "style"}:
            return False
        if w.get("style") is not None and str(w["style"]) not in ITEM_STYLES:
            return False
        return (w.get("head") is None or isinstance(w["head"], str)) and \
            all(isinstance(it, str) or (isinstance(it, dict) and len(it) == 1 and next(iter(it)) in ITEM_STYLES
                                         and isinstance(next(iter(it.values())), str)) for it in (w.get("items") or []))
    return len(w) == 1 and next(iter(w)) in ITEM_STYLES and isinstance(next(iter(w.values())), str)


def _words_texts(words):
    """every text string inside words, sections flattened (for the token
    and style scans)."""
    out = []
    for w in _words_list(words):
        if isinstance(w, dict):
            if w.get("head"):
                out.append(str(w["head"]))
            for it in (w.get("items") or []):
                out.append(str(next(iter(it.values()))) if isinstance(it, dict) else str(it))
            if "head" not in w and "items" not in w:
                out.append(str(next(iter(w.values()))))
        else:
            out.append(str(w))
    return out


def load_intent(source):
    """A path or YAML text -> dict, checked against the format. Unknown
    fields are collected under intent['_ignored'] for the caller to report."""
    if isinstance(source, dict):
        intent = dict(source)
    else:
        text = Path(str(source)).read_text(encoding="utf-8") if looks_like_path(source) else str(source)
        try:
            intent = yaml.safe_load(text)
        except yaml.YAMLError as exc:
            raise IntentError("page_intent is not valid YAML: %s\n\n%s" % (exc, FORMAT_SUMMARY))
    if not isinstance(intent, dict):
        raise IntentError("page_intent must be a YAML mapping\n\n%s" % FORMAT_SUMMARY)
    problems_pre = []
    for key, src in (intent.get("sources") or {}).items() if isinstance(intent.get("sources"), dict) else []:
        label = str((src or {}).get("label") or "")
        if len(label.split()) > 3:
            problems_pre.append("source %r: label %r has %d words; a source label is at most THREE "
                                "words - the organisation and a year, e.g. \"DWDG study 2026\", "
                                "\"KED Global\", \"ACEA 2025\". Description goes nowhere on the page."
                                % (key, label, len(label.split())))
    from schemas.models import Unit
    units_ok = {u.value for u in Unit}
    ignored = ["top-level %r" % k for k in intent if k not in KNOWN_TOP]
    problems = list(problems_pre) + type_problems(intent)
    if problems:
        # a field of the wrong shape makes every later check read
        # something that is not there, so the answer stops here
        raise IntentError("page_intent format problems:\n- " + "\n- ".join(problems)
                          + "\n\n" + FORMAT_SUMMARY)
    _units0 = intent.get("units") if isinstance(intent.get("units"), list) else []
    cover_units = [u for u in _units0 if isinstance(u, dict) and u.get("kind") == "cover"]
    if cover_units:
        # a cover page (owner ruling 2026-09-14): the title IS the page; no
        # argument shape, no conclusion sentence, no other unit
        cu = cover_units[0]
        if len(_units0) != 1:
            problems.append("a cover unit stands alone on its page; this page_intent has %d unit(s)" % len(_units0))
        if not str(cu.get("title") or "").strip():
            problems.append("cover unit %r: needs a title (the study name)" % cu.get("id"))
        for k, lim in (("title", 110), ("subtitle", 60), ("date", 20), ("client", 40)):
            if cu.get(k) is not None and (not isinstance(cu[k], str) or len(cu[k]) > lim):
                problems.append("cover unit %r: %s is a string of at most %d characters" % (cu.get("id"), k, lim))
        intent.setdefault("conclusion", str(cu.get("title") or ""))
        intent["argument_shape"] = "cover"
    else:
        _asides = [u for u in _units0 if isinstance(u, dict) and u.get("kind") == "text" and u.get("aside") is not None]
        if len(_asides) > 1:
            problems.append("one aside per page: %d text units carry aside (%s); keep one, fold the rest into it"
                            % (len(_asides), ", ".join(repr(u.get("id")) for u in _asides)))
        for k in ("conclusion", "argument_shape", "units"):
            if not intent.get(k):
                problems.append("missing required field %r" % k)
    shapes = yaml.safe_load((REPO / "config/argument_shapes.yaml").read_text(encoding="utf-8"))["shapes"]
    if intent.get("argument_shape") and intent["argument_shape"] != "cover" and intent["argument_shape"] not in shapes:
        problems.append("argument_shape %r is not in config/argument_shapes.yaml (%s)"
                        % (intent["argument_shape"], ", ".join(sorted(shapes))))
    if intent.get("series") is not None:
        # owner order 2026-09-22: pages that carry the same series name are a
        # set the reader is meant to read as parallel, so they keep one layout
        _sv = intent["series"]
        if not isinstance(_sv, str) or not _sv.strip() or "\n" in _sv or len(_sv) > 60:
            problems.append("series must be the set's name in one line, at most 60 characters (e.g. \"case studies\", "
                            "\"workstreams\"); pages sharing it keep the layout of the first one")
        else:
            intent["series"] = _sv.strip()
    if intent.get("verbatim") is not None:
        # sentences an outside author signed off on, kept in their wording
        # (owner order 2026-09-22): each one names the source the footnote
        # will carry, because a quote nobody is named for is just prose that
        # skipped the rules
        _vb = intent["verbatim"]
        if not isinstance(_vb, list) or not _vb:
            problems.append("verbatim is a list of quoted sentences, each {text: the sentence, source: the key of "
                            "the source that says it}; leave the field out when the page quotes nobody")
        else:
            for _i, _q in enumerate(_vb):
                if not isinstance(_q, dict):
                    problems.append("verbatim[%d]: a quoted sentence needs an attribution: write {text: %r, "
                                    "source: <the source key whose author said it>}. The house style is not "
                                    "applied to it, so the page must say whose wording it is." % (_i, str(_q)[:60]))
                    continue
                if not str(_q.get("text") or "").strip():
                    problems.append("verbatim[%d]: text is the sentence to keep, word for word" % _i)
                if not str(_q.get("source") or "").strip():
                    problems.append("verbatim[%d] %r: source is required - the key of the source that says it, "
                                    "and that key must be cited by a unit on this page so the footnote carries it"
                                    % (_i, str(_q.get("text") or "")[:60]))
                for _k in _q:
                    if _k not in ("text", "source"):
                        problems.append("verbatim[%d]: unknown field %r (a quote takes text and source)" % (_i, _k))
    # notes (Seb, 2026-10-08): a raised figure on a page points at a note and
    # never at a source, so a note has to say WHERE it applies
    _nts = intent.get("notes")
    if _nts is not None:
        _uids = {u.get("id") for u in (intent.get("units") or []) if isinstance(u, dict)}
        _tbl0 = next((u for u in (intent.get("units") or [])
                      if isinstance(u, dict) and u.get("kind") == "table"), None)
        _rlabs = {str(x) for x in ((_tbl0 or {}).get("row_labels") or [])}
        for _i, _n in enumerate(_nts if isinstance(_nts, list) else []):
            if not isinstance(_n, dict):
                problems.append("notes[%d] is {text: the note, at: where it applies}" % _i); continue
            if not str(_n.get("text") or "").strip():
                problems.append("notes[%d]: text is the note itself" % _i)
            for _k in _n:
                if _k not in ("text", "at"):
                    problems.append("notes[%d]: unknown field %r (a note takes text and at)" % (_i, _k))
            _at = _n.get("at")
            if not isinstance(_at, dict) or not _at:
                problems.append("notes[%d] %r: at says where the note applies: {unit: <unit id>}, "
                                "{row: <row label>} or {cell: [row, column]}. A note with nowhere to "
                                "point belongs in the unit's own `note` field."
                                % (_i, str(_n.get("text") or "")[:50]))
                continue
            if len(_at) != 1 or next(iter(_at)) not in ("unit", "row", "cell"):
                problems.append("notes[%d]: at names exactly one of unit, row, cell (got %s)"
                                % (_i, ", ".join(sorted(_at)) or "nothing"))
                continue
            _kind, _val = next(iter(_at.items()))
            if _kind == "unit" and _val not in _uids:
                problems.append("notes[%d]: at.unit %r names no unit on this page (units are %s)"
                                % (_i, _val, ", ".join(sorted(str(x) for x in _uids)) or "none"))
            if _kind == "row":
                if _tbl0 is None:
                    problems.append("notes[%d]: at.row needs a table unit on the page; this page has none" % _i)
                elif str(_val) not in _rlabs:
                    problems.append("notes[%d]: at.row %r is no row label of table %r (rows are %s)"
                                    % (_i, _val, _tbl0.get("id"), ", ".join(sorted(_rlabs))))
            if _kind == "cell":
                if _tbl0 is None:
                    problems.append("notes[%d]: at.cell needs a table unit on the page; this page has none" % _i)
                elif not (isinstance(_val, (list, tuple)) and len(_val) == 2
                          and all(str(x).lstrip("-").isdigit() for x in _val)):
                    problems.append("notes[%d]: at.cell is [row, column], both 1-based whole numbers" % _i)
                else:
                    _r, _c = int(_val[0]), int(_val[1])
                    _cells = _tbl0.get("cells") or []
                    if not (1 <= _r <= len(_cells)) or not (1 <= _c <= len(_cells[_r - 1] if _r <= len(_cells) else [])):
                        problems.append("notes[%d]: at.cell [%d, %d] is outside table %r (%d row(s))"
                                        % (_i, _r, _c, _tbl0.get("id"), len(_cells)))

    units = intent.get("units") or []
    if not isinstance(units, list):
        problems.append("units must be a list"); units = []
    number_ids = set()
    for i, u in enumerate(units):
        if not isinstance(u, dict) or not u.get("id"):
            problems.append("units[%d]: needs an id" % i); continue
        kind = u.get("kind")
        if kind not in KINDS:
            problems.append("unit %r: kind must be one of %s" % (u["id"], sorted(KINDS))); continue
        if kind == "cover":
            continue  # validated above (title, lengths, alone on its page)
        ignored += ["unit %r: %r" % (u["id"], k) for k in u if k not in KNOWN_UNIT[kind]]
        if kind != "series" and u.get("words") is not None:
            if not (isinstance(u["words"], str) or
                    (isinstance(u["words"], list) and all(_words_item_ok(w) for w in u["words"]))):
                problems.append("unit %r: words must be a string, a list of strings (bullets), or a list of sections "
                                "{head, style: bullet | check | cross, items: [text | {check: text} | {cross: text}]}" % u["id"])
        if kind in ("text", "number") and u.get("form") is not None and str(u["form"]) not in ("paragraph", "bullets"):
            problems.append("unit %r: form is bullets (default: indented bullets under the head, two to four telegraphic items) or paragraph (the words become one paragraph)" % u["id"])
        if kind == "text" and u.get("aside") is not None:
            # the comment card right of a table (owner order 2026-09-15, reference page 47)
            if str(u["aside"]) != "right":
                problems.append("unit %r: aside is right (the only place: a comment card right of the table)" % u["id"])
            if not u.get("head") or u.get("words") is None:
                problems.append("unit %r: an aside needs a head and words (its bullets or paragraph)" % u["id"])
            if not any(isinstance(v, dict) and v.get("kind") == "table" for v in intent.get("units") or []):
                problems.append("unit %r: aside goes with a table unit on the same page; this page has none" % u["id"])
        if kind == "text" and u.get("label_color") is not None:
            lc = str(u["label_color"])
            from engine.build_table import THEME_ROLES as _TR
            if not (lc in _TR or (lc.startswith("emphasis") and lc[8:].isdigit())):
                problems.append("unit %r: label_color is a theme role (%s) or emphasisN" % (u["id"], ", ".join(_TR)))
        if kind == "series" and u.get("order") is not None and str(u["order"]) not in ("desc", "asc", "as_given"):
            problems.append("series unit %r: order is desc (default on a category axis: largest first), asc, or as_given" % u["id"])
        if kind == "series":
            _hc = str((intent.get("headers") or {}).get("chart") or "")
            _m = re.search(r"\(([^)]*)\)", _hc)
            if _m:
                _inside = _m.group(1).strip().lower()
                _units = {k.lower() for k in unit_names()} | {v.lower() for v in unit_names().values()}
                if _inside in _units:
                    _fixed = re.sub(r"\s*\([^)]*\)", "", _hc).strip()
                    problems.append("headers.chart %r carries the unit in brackets; the chart header's second line prints the unit "
                                    "automatically from the series unit (%s), so write the title without it: %r"
                                    % (_hc, unit_names().get(str(u.get("unit")), u.get("unit")), _fixed))
        # how many sources a unit may rest on (owner order 2026-10-09)
        if kind != "table" and isinstance(u.get("source"), list):
            problems.append("unit %r: source is ONE source key. A %s unit is one statement, and a statement that "
                            "needs two sources is two statements: split it into two units, each citing its own key. "
                            "Only a table unit takes several (source: [a, b] for the table, row_sources for one per "
                            "row, cell_sources for one per cell)." % (u["id"], kind))
        if kind == "table":
            _rl_n = len(u.get("row_labels") or [])
            _rs = u.get("row_sources")
            if _rs is not None:
                if len(_rs) != _rl_n:
                    problems.append("table unit %r: row_sources has %d entry(ies), row_labels has %d rows; "
                                    "one entry per row, each a source key, a list of keys, or empty for the "
                                    "table's own source" % (u["id"], len(_rs), _rl_n))
                for _i, _e in enumerate(_rs):
                    if isinstance(_e, dict) or (isinstance(_e, list) and any(isinstance(x, (list, dict)) for x in _e)):
                        problems.append("table unit %r: row_sources[%d] is a source key or a list of source keys"
                                        % (u["id"], _i))
            _cs = u.get("cell_sources")
            if _cs is not None:
                _cells = u.get("cells") or []
                if len(_cs) != len(_cells):
                    problems.append("table unit %r: cell_sources has %d row(s), cells has %d; cell_sources mirrors "
                                    "cells, one entry per cell, empty where the row's source stands"
                                    % (u["id"], len(_cs), len(_cells)))
                for _i, _row in enumerate(_cs):
                    if not isinstance(_row, list):
                        problems.append("table unit %r: cell_sources[%d] is a list, one entry per cell of that row"
                                        % (u["id"], _i))
                        continue
                    if _i < len(_cells) and len(_row) > len(_cells[_i]):
                        problems.append("table unit %r: cell_sources[%d] has %d entry(ies), row %d of cells has %d"
                                        % (u["id"], _i, len(_row), _i + 1, len(_cells[_i])))
            for _f, _v in (("source", u.get("source")), ("row_sources", _rs), ("cell_sources", _cs)):
                for _k in _collect_keys(_v):
                    if not isinstance(_k, str) or not _k.strip():
                        problems.append("table unit %r: %s names an empty source key" % (u["id"], _f))
            for _ci, _c in enumerate(u.get("col_labels") or []):
                if isinstance(_c, dict) and _c.get("polarity") is not None:
                    if "group" in _c:
                        problems.append("table unit %r: col_labels[%d] is a group; put polarity on the columns inside it, "
                                        "not on the group" % (u["id"], _ci))
                    elif str(_c["polarity"]) not in ("positive", "negative"):
                        problems.append("table unit %r: col_labels[%d] polarity is positive or negative" % (u["id"], _ci))
        if kind == "table" and u.get("polarity") is not None:
            # owner order 2026-10-05: ratings that measure something BAD are
            # not printed in the brand's positive green
            if str(u["polarity"]) not in ("positive", "negative"):
                problems.append("table unit %r: polarity is positive (the default: a strong rating is a good thing, "
                                "printed in the brand green) or negative (a strong rating is a bad thing: a risk, a "
                                "gap, an exposure)" % u["id"])
        if kind == "waterfall":
            # owner order 2026-09-15: a bridge - end columns and signed steps
            for k in ("words", "unit", "steps", "source"):
                if k not in u:
                    problems.append("waterfall unit %r: missing %r" % (u["id"], k))
            if u.get("unit") is not None and str(u["unit"]) not in unit_names():
                problems.append("waterfall unit %r: unit %r has no full name in config/unit_names.yaml (the chart header prints it)" % (u["id"], u["unit"]))
            st = u.get("steps")
            if st is not None:
                if not (isinstance(st, list) and len(st) >= 3 and all(isinstance(x, dict) for x in st)):
                    problems.append("waterfall unit %r: steps is an ordered list of at least three {label, value}: a start column, one or more signed steps, an end column" % u["id"])
                else:
                    for i, x in enumerate(st, 1):
                        if not (isinstance(x.get("label"), (str, int)) and str(x.get("label")).strip()):
                            problems.append("waterfall unit %r: step %d needs a label" % (u["id"], i))
                        v = x.get("value")
                        if isinstance(v, bool) or not (isinstance(v, (int, float)) or (isinstance(v, str) and v.strip().lower() == "total")):
                            problems.append("waterfall unit %r: step %d value must be a number (signed) or, on the last step only, the word total" % (u["id"], i))
                        elif isinstance(v, str) and i != len(st):
                            problems.append("waterfall unit %r: step %d says total but only the last step may be the computed total" % (u["id"], i))
                    from engine.chart_labels import field_problems as _wf_label_problems
                    problems += _wf_label_problems("waterfall unit %r" % u["id"], u.get("decimals"))
            if u.get("colors") is not None:
                from engine.chart_colors import THEME_ROLES as _roles
                if not isinstance(u["colors"], dict) or set(u["colors"]) - {"ends", "up", "down"} or not u["colors"]:
                    problems.append("waterfall unit %r: colors takes the keys ends, up, down (theme roles); the defaults are the mapping's chart_points.waterfall" % u["id"])
                else:
                    for k, v in u["colors"].items():
                        if str(v) not in _roles:
                            problems.append("waterfall unit %r: colors.%s %r is not a theme role; accepted: %s" % (u["id"], k, v, ", ".join(_roles)))
        if kind == "series" and u.get("line_rows") is not None:
            # owner order 2026-09-15: the combination layout draws these rows as a line on the shared axis
            lr = u.get("line_rows"); rows_k = list((u.get("rows") or {}).keys()) if isinstance(u.get("rows"), dict) else []
            if not (isinstance(lr, list) and lr and all(isinstance(x, str) for x in lr)):
                problems.append("series unit %r: line_rows is a list of row names drawn as a line (the other rows are columns)" % u["id"])
            else:
                missing = [x for x in lr if x not in rows_k]
                if missing:
                    problems.append("series unit %r: line_rows names %s, which are not rows of the unit %s" % (u["id"], missing, rows_k))
                elif rows_k and len(lr) >= len(rows_k):
                    problems.append("series unit %r: every row is a line; a plain line page is not built, use a series without line_rows on a column layout" % u["id"])
                elif len(lr) != 1:
                    problems.append("series unit %r: line_rows holds %d rows; the combination template draws ONE line series (measured 2026-09-15); "
                                    "name one row" % (u["id"], len(lr)))
        if kind == "series" and u.get("unit") is not None and str(u["unit"]) not in unit_names():
            problems.append("series unit %r: unit %r has no full name in config/unit_names.yaml (the chart header prints it); add the line or use a listed unit"
                            % (u["id"], u["unit"]))
        if kind == "series" and u.get("forecast_from") is not None:
            # owner order 2026-09-16: from this column on the points are forecast
            _fcols = [str(c) for c in (u.get("columns") or [])] if isinstance(u.get("columns"), list) else []
            if str(u["forecast_from"]) not in _fcols:
                problems.append("series unit %r: forecast_from %r is not one of its columns %s" % (u["id"], u["forecast_from"], _fcols))
            elif _fcols.index(str(u["forecast_from"])) == 0:
                problems.append("series unit %r: forecast_from names the first column, so nothing is history; drop the field or start later" % u["id"])
        if kind == "series" and u.get("colors") is not None:
            cols = u.get("colors")
            if isinstance(cols, list):
                cols = {str(c): None for c in cols}  # roles follow the emphasis order
                u["colors"] = cols
            if not isinstance(cols, dict):
                problems.append("series unit %r: colors is a map of category label -> theme role, or a list of categories "
                                "to colour in the brand's emphasis order" % u["id"])
            else:
                cats = [str(c) for c in (u.get("columns") or [])]
                for k, v in cols.items():
                    if str(k) not in cats:
                        problems.append("series unit %r: colors names %r, which is not one of its columns %s" % (u["id"], k, cats))
                    if v is not None and v not in THEME_ROLES:
                        problems.append("series unit %r: colors[%r] = %r; only theme roles are accepted: %s (no hex values); "
                                        "leave the role empty to take the next emphasis colour" % (u["id"], k, v, ", ".join(THEME_ROLES)))
        if kind == "series":
            for k in ("words", "unit", "columns", "rows", "source"):
                if k not in u:
                    problems.append("series unit %r: missing %r" % (u["id"], k))
            # chart label fields (owner ruling 2026-09-15): rewritten after the fill, engine/chart_labels
            from engine.chart_labels import field_problems as _label_problems
            problems += _label_problems("series unit %r" % u["id"], u.get("decimals"), u.get("percentages"), u.get("series_names"))
            if u.get("unit") is not None and str(u["unit"]) not in units_ok:
                problems.append("series unit %r: unit %r not in %s" % (u["id"], u["unit"], sorted(units_ok)))
            cols = u.get("columns")
            if cols is not None and not (isinstance(cols, list) and cols
                                         and all(isinstance(c, (str, int, float)) for c in cols)):
                problems.append("series unit %r: columns must be a list of category labels "
                                "(years or names), e.g. [2023, 2024, 2025]" % u["id"])
            rows = u.get("rows")
            if rows is not None:
                if not (isinstance(rows, dict) and rows):
                    problems.append("series unit %r: rows must be a map {series name: [numbers]}, "
                                    "one number per column" % u["id"])
                else:
                    for rn, vals in rows.items():
                        if not (isinstance(vals, list) and all(isinstance(v, (int, float)) for v in vals)):
                            problems.append("series unit %r: row %r must be a list of numbers" % (u["id"], rn))
                        elif isinstance(cols, list) and len(vals) != len(cols):
                            problems.append("series unit %r: row %r has %d values, columns has %d"
                                            % (u["id"], rn, len(vals), len(cols)))
        if kind == "number":
            if not isinstance(u.get("numbers"), dict) or not u.get("numbers"):
                problems.append("number unit %r: needs a numbers map {number_id: {value, unit, words}}" % u["id"])
            for nid, num in (u.get("numbers") or {}).items() if isinstance(u.get("numbers"), dict) else []:
                number_ids.add(nid)
                for k in ("value", "unit", "words"):
                    if k not in (num or {}):
                        problems.append("number %r of unit %r: missing %r" % (nid, u["id"], k))
                if isinstance(num, dict):
                    if "value" in num and not isinstance(num["value"], (int, float)):
                        problems.append("number %r of unit %r: value must be numeric" % (nid, u["id"]))
                    if "unit" in num and str(num["unit"]) not in units_ok:
                        problems.append("number %r of unit %r: unit %r not in %s" % (nid, u["id"], num["unit"], sorted(units_ok)))
                    if str(num.get("unit")) == "share" and isinstance(num.get("value"), (int, float)) \
                            and not 0 <= num["value"] <= 1:
                        problems.append("number %r of unit %r: a share is a fraction between 0 and 1 "
                                        "(0.5 prints as 50 percent); %r is out of range - write %r"
                                        % (nid, u["id"], num["value"], num["value"] / 100.0))
            if "source" not in u:
                problems.append("number unit %r: missing source" % u["id"])
        if kind == "table":
            for k in ("words", "row_labels", "col_labels", "cells", "source"):
                if k not in u:
                    problems.append("table unit %r: missing %r" % (u["id"], k))
            rl0 = u.get("row_labels") if isinstance(u.get("row_labels"), list) else []
            cl0 = u.get("col_labels") if isinstance(u.get("col_labels"), list) else []
            if len(set(map(str, rl0))) != len(rl0):
                problems.append("table unit %r: row_labels repeat; each row label names its row once" % u["id"])
            if "numbered" in u and not isinstance(u["numbered"], bool):
                problems.append("table unit %r: numbered is true or false" % u["id"])
            if "bullets" in u and not isinstance(u["bullets"], bool):
                problems.append("table unit %r: bullets is true or false (default true)" % u["id"])
            hc = u.get("highlight_col")
            if hc is not None:
                if not (isinstance(hc, dict) and isinstance(hc.get("col"), int) and isinstance(hc.get("label"), str)):
                    problems.append("table unit %r: highlight_col is {col: <1-based data column>, label: <short text>}" % u["id"])
                else:
                    if not 1 <= hc["col"] <= max(1, len(cl0)):
                        problems.append("table unit %r: highlight_col.col %d is outside the %d data column(s)" % (u["id"], hc["col"], len(cl0)))
                    if not hc["label"].strip() or len(hc["label"]) > 40:
                        problems.append("table unit %r: highlight_col.label is one short phrase (up to 40 characters)" % u["id"])
            sr = u.get("shade_row")
            if sr is not None and not (isinstance(sr, int) and 1 <= sr <= max(1, len(rl0))):
                problems.append("table unit %r: shade_row is a 1-based row number within the %d row(s)" % (u["id"], len(rl0)))
            # axis header (owner order 2026-09-15): dots | arrows | gradient above the table in place of the header row
            ax = u.get("axis")
            n_leaf = sum(len(c["cols"]) if isinstance(c, dict) and isinstance(c.get("cols"), list) else 1 for c in cl0)
            if ax is not None:
                if ax not in ("dots", "arrows", "gradient"):
                    problems.append("table unit %r: axis is dots, arrows or gradient (got %r); leave it out for the green header row" % (u["id"], ax))
                if any(isinstance(c, dict) and "group" in c for c in cl0):
                    problems.append("table unit %r: axis and a two-layer header (col_labels groups) exclude each other" % u["id"])
                if hc is not None:
                    problems.append("table unit %r: axis and highlight_col exclude each other (both draw above the table)" % u["id"])
            if u.get("band_last_row") is not None:
                if not isinstance(u["band_last_row"], bool):
                    problems.append("table unit %r: band_last_row is true or false (default false)" % u["id"])
                elif u["band_last_row"] and str(u.get("axis") or "") != "dots":
                    problems.append("table unit %r: band_last_row (the gradient band under the last row) goes with axis: dots" % u["id"])
            al = u.get("axis_labels")
            if al is not None:
                if ax != "arrows":
                    problems.append("table unit %r: axis_labels goes with axis: arrows only (the text inside each arrow block)" % u["id"])
                elif not (isinstance(al, list) and al and all(isinstance(x, (str, int)) and str(x).strip() for x in al)):
                    problems.append("table unit %r: axis_labels is a list of short texts, one per data column, e.g. [\"1760 to 1850\", \"1900 to 1970\"]" % u["id"])
                elif len(al) != n_leaf:
                    problems.append("table unit %r: axis_labels has %d entries, col_labels has %d columns" % (u["id"], len(al), n_leaf))
            elif ax == "arrows":
                problems.append("table unit %r: axis: arrows needs axis_labels (one short text per data column, printed inside the arrow blocks)" % u["id"])
            # cross-column span bars (owner order 2026-09-15): [{label, from, to, after?}], each a row of its own
            sps = u.get("spans")
            if sps is not None:
                if not (isinstance(sps, list) and sps and all(isinstance(x, dict) for x in sps)):
                    problems.append("table unit %r: spans is a list of {label, from, to} (from and to are 1-based data columns, from <= to; optional after: the data row the bar follows, default the last)" % u["id"])
                else:
                    for i, sp in enumerate(sps, 1):
                        f, t = sp.get("from"), sp.get("to")
                        if not (isinstance(f, int) and isinstance(t, int) and 1 <= f <= t <= max(1, n_leaf)):
                            problems.append("table unit %r: span %d: from %r to %r must be data columns within 1 to %d with from <= to" % (u["id"], i, f, t, n_leaf))
                        if not (isinstance(sp.get("label"), str) and sp["label"].strip() and len(sp["label"]) <= 40):
                            problems.append("table unit %r: span %d: label is one short phrase (up to 40 characters)" % (u["id"], i))
                        if sp.get("after") is not None and not (isinstance(sp["after"], int) and 1 <= sp["after"] <= max(1, len(rl0))):
                            problems.append("table unit %r: span %d: after is a 1-based data row within the %d row(s)" % (u["id"], i, len(rl0)))
            rl, cl, cells = u.get("row_labels"), u.get("col_labels"), u.get("cells")
            if isinstance(rl, list) and not 1 <= len(rl) <= 8:
                problems.append("table unit %r: %d row_labels, a native table holds 1 to 8 rows" % (u["id"], len(rl)))
            leaves = None
            if isinstance(cl, list):
                leaves = []
                for ci, c in enumerate(cl):
                    if isinstance(c, dict) and "label" in c and "group" not in c:
                        # a stage name with a second line (owner order 2026-09-16, VF p28): axis: dots only
                        if not (isinstance(c.get("label"), str) and c["label"].strip()) or (c.get("sub") is not None and not isinstance(c["sub"], str)):
                            problems.append("table unit %r: col_labels entry %d is {label: <column name>} with sub (a second line, axis: dots only) "
                                            "or polarity (this column's rating direction)" % (u["id"], ci + 1))
                        elif c.get("sub") and str(u.get("axis") or "") != "dots":
                            problems.append("table unit %r: col_labels entry %d has a second line (sub); that goes with axis: dots" % (u["id"], ci + 1))
                        elif not any(k in c for k in ("sub", "polarity")):
                            problems.append("table unit %r: col_labels entry %d is a plain {label: ...} with nothing on it; write the label "
                                            "as a string, or add sub (axis: dots) or polarity" % (u["id"], ci + 1))
                        else:
                            leaves.append(str(c["label"]))
                    elif isinstance(c, dict):
                        if not (isinstance(c.get("group"), str) and c["group"].strip() and isinstance(c.get("cols"), list)
                                and c["cols"] and all(isinstance(x, (str, int)) for x in c["cols"])):
                            problems.append("table unit %r: col_labels entry %d is a group: {group: <label over the columns>, cols: [<column label>, ...]}" % (u["id"], ci + 1))
                        else:
                            leaves += [str(x) for x in c["cols"]]
                    elif isinstance(c, (str, int)):
                        leaves.append(str(c))
                    else:
                        problems.append("table unit %r: col_labels entry %d is a label or a {group, cols} group" % (u["id"], ci + 1))
                if not 1 <= len(leaves) <= 8:
                    problems.append("table unit %r: %d columns, a native table holds 1 to 8 columns" % (u["id"], len(leaves)))
            if isinstance(cells, list) and isinstance(rl, list) and leaves is not None:
                if len(cells) != len(rl):
                    problems.append("table unit %r: cells has %d rows, row_labels has %d" % (u["id"], len(cells), len(rl)))
                for ri, row in enumerate(cells):
                    if not isinstance(row, list) or len(row) != len(leaves):
                        problems.append("table unit %r: cells row %d must be a list of %d values (text, a list of fragments, or a rating strong / partial / none or 2 / 1 / 0)" % (u["id"], ri + 1, len(leaves)))
                        continue
                    for ci, c in enumerate(row):
                        ok_cell = c is None or isinstance(c, str) or (isinstance(c, list) and all(isinstance(x, (str, int, float)) for x in c)) \
                            or (isinstance(c, int) and not isinstance(c, bool) and 0 <= c <= 2)
                        if not ok_cell:
                            problems.append("table unit %r: cell row %d column %d is neither text, a list of fragments, nor a rating (strong / partial / none, 2 / 1 / 0)" % (u["id"], ri + 1, ci + 1))
            rlab = u.get("rating_labels")
            if rlab is not None:
                ok_r = (isinstance(rlab, dict) and rlab and all(k in ("strong", "partial", "none") and isinstance(v, str) for k, v in rlab.items())) \
                    or (isinstance(rlab, list) and 1 <= len(rlab) <= 3 and all(isinstance(v, str) for v in rlab))
                if not ok_r:
                    problems.append("table unit %r: rating_labels is {strong: <word>, partial: <word>, none: <word>} or a list of up to three words in that order" % u["id"])
        if kind == "text":
            if not u.get("words"):
                problems.append("text unit %r: needs words" % u["id"])
            if not u.get("source") and not u.get("reads"):
                problems.append("text unit %r: needs a source (sourced statement) or reads "
                                "(the unit it reads)" % u["id"])
            if u.get("reads") and u["reads"] not in {x.get("id") for x in units if isinstance(x, dict)}:
                problems.append("text unit %r: reads %r names no unit" % (u["id"], u["reads"]))
    if not any(isinstance(u, dict) and u.get("kind") == "cover" for u in units) and not str(intent.get("scope") or "").strip():
        problems.append("scope is required: one line saying what the figures cover and over what period (for example "
                        "\"EU27 vehicle assembly scrap, 2023 to 2025; model output\"). Every claim on the page carries it as its "
                        "perimeter, which the claim model and the scope gates need; without it the build would fail later with "
                        "a validator dump (owner ruling 2026-09-14: refused here, in plain words)")
    unit_ids = {u.get("id") for u in units if isinstance(u, dict)}
    texts = [("conclusion", intent.get("conclusion"))]
    for u in units:
        if isinstance(u, dict):
            for w in _words_texts(u.get("words")):
                texts.append(("unit %r words" % u.get("id"), w))
            for row in (u.get("cells") or []) if u.get("kind") == "table" else []:
                for c in (row if isinstance(row, list) else []):
                    texts.append(("unit %r cells" % u.get("id"), c))
    for where, text in texts:
        for tok in TOKEN.findall(str(text or "")):
            if tok not in number_ids and tok not in unit_ids:
                problems.append("%s: token {%s} names no number id" % (where, tok))
    if problems:
        raise IntentError("page_intent format problems:\n- " + "\n- ".join(problems)
                          + "\n\n" + FORMAT_SUMMARY)
    intent["_ignored"] = ignored
    return intent


# --------------------------------------------------------------------------
# layout capability, from the mapping alone
# --------------------------------------------------------------------------

def layout_capability(mapping_doc):
    """For every layout: the text roles it declares, which the generator can
    fill, and the unit kind a missing role would need. Data, not opinion."""
    out = {}
    for name, lay in mapping_doc["layouts"].items():
        els = lay.get("elements") or {}
        roles = [(k, e.get("role") or e.get("kind")) for k, e in els.items() if isinstance(e, dict)]
        text_roles = [r for k, r in roles if (els[k].get("kind") == "text")]
        has_chart = any(els[k].get("kind") == "chart" for k, _ in roles)
        has_table = any(els[k].get("kind") == "table_region" for k, _ in roles)
        missing = set()
        for r in text_roles:
            key = r if r in FILLABLE_ROLES else (r + "@" + name if (r + "@" + name) in UNIT_KIND_FOR_ROLE else r)
            if key not in FILLABLE_ROLES and r not in FILLABLE_ROLES:
                missing.add(UNIT_KIND_FOR_ROLE.get(key, UNIT_KIND_FOR_ROLE.get(r, "unit kind for role %r" % r)))
        if name in STANDALONE_EXCLUDED:
            missing = {STANDALONE_EXCLUDED[name]}
        if name in RETIRED:
            missing = {"retired"}
        if name in NOT_CHOOSABLE:
            missing = {"think-cell managed, no text payload"}
        out[name] = {"text_roles": text_roles, "has_chart": has_chart, "has_table": has_table,
                     "missing": sorted(missing), "supported": not missing}
    return out


def supported_layouts(mapping_doc):
    return sorted(n for n, c in layout_capability(mapping_doc).items() if c["supported"])


# --------------------------------------------------------------------------
# generation
# --------------------------------------------------------------------------

def _fit(layout, intent, mapping_doc):
    """(fits: bool, facts: str) - whether this layout can take the intent's
    units, by count and by the presence of a series. Pure bookkeeping."""
    els = mapping_doc["layouts"][layout].get("elements") or {}
    units = intent["units"]
    series = [u for u in units if u["kind"] == "series"]
    tables = [u for u in units if u["kind"] == "table"]
    headed = [u for u in units if u["kind"] not in ("series", "table", "waterfall") and u.get("head") and not u.get("aside")]
    headless = [u for u in units if u["kind"] == "text" and not u.get("head") and not u.get("aside")]
    asides = [u for u in units if u["kind"] == "text" and u.get("aside")]
    roles = [e.get("role") for e in els.values() if isinstance(e, dict) and e.get("kind") == "text"]
    has_chart = any(isinstance(e, dict) and e.get("kind") == "chart" for e in els.values())
    has_table_region = any(isinstance(e, dict) and e.get("kind") == "table_region" for e in els.values())
    waterfalls = [u for u in units if u["kind"] == "waterfall"]
    chart_el = next((e for e in els.values() if isinstance(e, dict) and e.get("kind") == "chart"), None)
    chart_type = str((chart_el or {}).get("chart_type") or "")
    if has_chart:
        # owner order 2026-09-15: the chart object on the template decides the unit it takes
        if chart_type == "waterfall":
            if len(waterfalls) != 1 or series:
                return False, "%s carries a waterfall and takes exactly one waterfall unit (page_intent: %d waterfall, %d series)" % (layout, len(waterfalls), len(series))
        else:
            if waterfalls:
                return False, "%s carries a column chart, the waterfall unit needs waterfall_with_insights" % layout
            if not series:
                return False, "%s carries a chart and the page_intent has no series unit" % layout
            if len(series) != 1:
                return False, "%s takes one series unit, the page_intent has %d" % (layout, len(series))
            has_line = bool(series[0].get("line_rows"))
            if chart_type == "combo_column_line" and not has_line:
                return False, "%s draws one row as a line; the series unit names no line_rows" % layout
            if chart_type != "combo_column_line" and has_line:
                return False, "%s draws columns only; a series with line_rows takes combo_column_line_with_insights" % layout
    if not has_chart and (series or waterfalls):
        return False, "%s has no chart slot for the %s unit" % (layout, "series" if series else "waterfall")
    if has_table_region:
        if len(tables) != 1:
            return False, "%s needs exactly one table unit, the page_intent has %d" % (layout, len(tables))
        if has_chart and (headed or headless or asides):
            return False, "%s has no rail: the chart and the table carry the page, %d text unit(s) have no place" % (layout, len(headed) + len(headless) + len(asides))
        if has_chart:
            t = tables[0]
            n_leaf = sum(len(c["cols"]) if isinstance(c, dict) and isinstance(c.get("cols"), list) else 1 for c in t["col_labels"])
            return True, "series -> chart on the left, native table %d rows x %d columns on the right" % (len(t["row_labels"]), n_leaf)
        if headed or headless:
            _blocked = headed + headless
            _kinds = ", ".join("%s (%s unit)" % (u["id"], u["kind"]) for u in _blocked)
            _numbers = [u for u in _blocked if u["kind"] == "number"]
            _way_out = (" A number unit does not need a place on the page: write head: null and the table cells "
                        "cite its {tokens}, which is how a table page carries figures."
                        if _numbers else
                        " A text unit with aside: right becomes the comment card beside the table.")
            return False, ("%s has no place for %d unit(s) beside the table: %s; the table unit carries the page.%s"
                           % (layout, len(_blocked), _kinds, _way_out))
        t = tables[0]
        n_leaf = sum(len(c["cols"]) if isinstance(c, dict) and isinstance(c.get("cols"), list) else 1 for c in t["col_labels"])
        return True, "native table, %d rows x %d columns from the table unit%s%s" % (
            len(t["row_labels"]), n_leaf, " (header in two layers)" if any(isinstance(c, dict) for c in t["col_labels"]) else "",
            " with an aside card on the right" if asides else "")
    if asides:
        return False, "%s has no table for the aside text unit to sit beside" % layout
    if tables:
        return False, "%s has no table slots for the table unit" % layout
    if "insights_body" in roles and has_chart and chart_type == "waterfall":
        if not headed:
            return False, "%s needs units with a head for the insights rail" % layout
        return True, "waterfall -> chart, %d headed unit(s) -> rail" % len(headed)
    if "column_header" in roles:
        p = (mapping_doc.get("params") or {}).get(layout) or {}
        lo, hi = int(p.get("min_n", roles.count("column_header"))), int(p.get("max_n", roles.count("column_header")))
        if not lo <= len(headed) <= hi:
            return False, "%s holds %d to %d columns, the page_intent has %d units with a head" % (layout, lo, hi, len(headed))
        if headless:
            return False, "%s has no place for %d headless text unit(s)" % (layout, len(headless))
        if has_chart:
            return True, "series -> chart, %d headed units -> %d cards under it" % (len(headed), len(headed))
        return True, "%d headed units -> %d columns" % (len(headed), len(headed))
    if "row_label" in roles:
        n = roles.count("row_label")
        if len(headed) > n:
            return False, ("%s holds up to %d rows (four on the master, a fifth cloned from the fourth), the page_intent has %d units with a head; "
                           "merge two rows or drop one" % (layout, n, len(headed)))
        if len(headed) < 2:
            return False, "%s needs 2 to %d units with a head (one per row), the page_intent has %d" % (layout, n, len(headed))
        if headless:
            return False, "%s has no place for %d headless text unit(s)" % (layout, len(headless))
        return True, "%d headed units -> %d of %d rows%s" % (len(headed), len(headed), n,
                                                              "" if len(headed) == n else " (unused rows removed; the rows that stay share the height and fill the body)")
    if "deliverable_outline" in roles:
        if not headed:
            return False, "%s needs at least one unit with a head for the main body" % layout
        return True, "%d headed unit(s) in the main body, %d headless text unit(s) in the sidebar" % (len(headed), len(headless))
    if "section_statement" in roles:
        # owner order 2026-09-17: the layout takes the conclusion as the
        # statement and EXACTLY ONE text unit as the body line under it (the
        # placeholder page: a title and one line). Zero was unreachable -
        # units is a required non-empty list - and two have nowhere to go.
        _body_units = headed + headless
        if len(_body_units) != 1:
            return False, ("%s carries the conclusion as its statement and exactly ONE text unit as the body under it; "
                           "the page_intent has %d text unit(s)" % (layout, len(_body_units)))
        return True, "conclusion as the statement, 1 text unit as the body under it"
    if "insights_body" in roles:
        if not headed:
            return False, "%s needs units with a head for the insights rail" % layout
        return True, "series -> chart, %d headed unit(s) -> rail" % len(headed)
    return False, "%s: no fill rule for roles %s" % (layout, roles)


PREFERENCE = ["stacked_column_with_insights", "column_simple_with_insights", "combo_column_line_with_insights",
              "chart_with_table", "chart_over_cards", "waterfall_with_insights", "headed_columns",
              "main_with_sidebar", "data_table", "profile_row_stack", "single_text_block"]


def candidate_layouts(intent, deck_type, mapping_doc):
    """(every candidate for this page's shape, the ones the generator builds).
    ONE derivation: choose_layout picks from it and fitting_layouts reads it,
    so the deck-level rules can never see a different candidate set than the
    choice itself."""
    from engine.storyline import layout_candidates
    shape = intent["argument_shape"]
    cands = layout_candidates([shape], deck_type, mapping_doc)
    has_table_unit = any(u["kind"] == "table" for u in intent["units"])
    if has_table_unit and shape == "parallel" and TABLE_LAYOUT not in cands \
            and TABLE_LAYOUT in (deck_type.get("allowed_layouts") or [TABLE_LAYOUT]):
        # owner ruling 2026-09-10: a parallel page written as a table unit
        # may take the table layout even though its shape is matrix
        cands = cands + [TABLE_LAYOUT]
    sup = set(supported_layouts(mapping_doc))
    return cands, [c for c in cands if c in sup]


def fitting_layouts(intent, deck_type, mapping_doc):
    """The candidates whose slots this page's units actually fit, in
    PREFERENCE order - the first of them is what choose_layout returns.
    The deck rule "vary the layout when two candidates fit equally well"
    (owner order 2026-09-22) reads this; it does NOT say anything about
    content size, which only generate can measure."""
    if any(u.get("kind") == "cover" for u in intent["units"]):
        return ["cover_title"]
    _, usable = candidate_layouts(intent, deck_type, mapping_doc)
    out = []
    for c in sorted(usable, key=lambda x: PREFERENCE.index(x) if x in PREFERENCE else 99):
        ok, _facts = _fit(c, intent, mapping_doc)
        if ok:
            out.append(c)
    return out


def choose_layout(intent, deck_type, mapping_doc):
    """Candidates = shape match x deck pool x generator support; then the
    first candidate whose slots the units fit, in PREFERENCE order. The
    reason names every candidate and why the others were passed over."""
    if any(u.get("kind") == "cover" for u in intent["units"]):
        return "cover_title", "cover unit -> cover_title (the deck's first page: study title, genre line, date)"
    shape = intent["argument_shape"]
    cands, usable = candidate_layouts(intent, deck_type, mapping_doc)
    sup = set(supported_layouts(mapping_doc))
    if intent.get("layout"):
        lay = intent["layout"]
        ok, facts = _fit(lay, intent, mapping_doc)
        if lay not in sup:
            raise IntentError("layout %r is not built by the generator yet (%s)" % (lay, ", ".join(layout_capability(mapping_doc)[lay]["missing"])))
        if not ok:
            raise IntentError("layout %r named in page_intent does not fit: %s" % (lay, facts))
        return lay, ("layout named in the page_intent (human ruling); %s. Candidates for %s were %s"
                     % (facts, shape, cands))
    verdicts = []
    for c in sorted(usable, key=lambda x: PREFERENCE.index(x) if x in PREFERENCE else 99):
        ok, facts = _fit(c, intent, mapping_doc)
        verdicts.append((c, ok, facts))
    fitting = [v for v in verdicts if v[1]]
    if not fitting:
        if not usable:
            # Nothing the generator builds expresses this shape at all, which
            # is a different problem from "the candidates did not fit" and
            # used to read as "Candidates [] - none" (owner order 2026-10-07).
            # Say so, name the nearest shapes that DO have a layout, and send
            # the question to the consultant.
            from engine.deck_plan import shape_problem as _shape_problem
            trouble = _shape_problem(shape, deck_type, mapping_doc)
            raise IntentError("%s\n\nNothing was built. Put the choice of argument shape to the "
                              "consultant and build what they settle on." % trouble)
        raise IntentError("no layout for argument_shape %r fits this page_intent. Candidates %s "
                          "(generator builds %s):\n- %s" % (shape, cands, usable,
                          "\n- ".join("%s: %s" % (c, f) for c, _, f in verdicts) or "none"))
    chosen, _, facts = fitting[0]
    others = ["%s: %s" % (c, f) for c, ok, f in verdicts if c != chosen]
    reason = "%s chosen among %d candidate(s) for %s %s: %s" % (chosen, len(usable), shape, usable, facts)
    if others:
        reason += "; passed over: " + "; ".join(others)
    unsup = [c for c in cands if c not in sup and c not in STANDALONE_EXCLUDED]
    if unsup:
        reason += "; not buildable by the generator yet: %s" % unsup
    excl = [c for c in cands if c in STANDALONE_EXCLUDED]
    if excl:
        reason += "; not a standalone candidate: %s" % ", ".join("%s (%s)" % (c, STANDALONE_EXCLUDED[c]) for c in excl)
    return chosen, reason


def generate(source, out_dir, force_layout=None, force_note=None, force_reason=None,
             series_strip=None):
    """Write <out_dir>/claims/{sources,page}.yaml and <out_dir>/spec.yaml.
    Returns a dict: spec, claims_dir, layout, layout_reason, candidates, ids,
    supplied, ignored, page.

    force_layout (owner order 2026-09-22): the layout the page MUST take,
    whatever it would have chosen - the series rule passes the layout the
    first page of the series took, and the variety rule passes the layout it
    settled on. force_note is the sentence that opens the refusal when the
    forced layout cannot hold the page ("page 3 in series 'cases'"); the
    content-size loop still runs, so a forced page shrinks 14 -> 11pt before
    it is refused."""
    intent = load_intent(source)
    out_dir = Path(out_dir); out_dir.mkdir(parents=True, exist_ok=True)
    scope = intent.get("scope")
    supplied = ["genre: proposal", "audience: client", "footnote: auto",
                "source verification depth from the source kind, and url-verified for a url the consultant has verified (model -> "
                "internal-model, url -> research-text, document -> owner-attested)"]
    supplied.append("perimeter: the page scope on every claim" if scope else "perimeter: none (no scope given)")
    ignored = list(intent.get("_ignored") or [])

    # quoted sentences (owner order 2026-09-22): checked BEFORE anything is
    # written, because both refusals are about the page_intent, not the page.
    # A quote must really be on the page, and the source that says it must be
    # cited by a unit, which is what puts the attribution in the footnote.
    verbatim = []
    if intent.get("verbatim"):
        _page_text = " ".join(" ".join(_words_texts(u.get("words"))) + " " + str(u.get("head") or "")
                              for u in intent["units"] if u.get("kind") != "cover")
        _page_text = " ".join(_page_text.split())
        _cited = {str(u.get("source")) for u in intent["units"] if u.get("source")}
        for q in intent["verbatim"]:
            text = " ".join(str(q.get("text") or "").split())
            src = str(q.get("source") or "").strip()
            if text not in _page_text:
                raise IntentError("verbatim %r is not on this page. A quote is exempt from the house style only "
                                  "where it actually stands: write it into a unit's words, word for word, or "
                                  "drop it from the verbatim list." % text[:80])
            if src not in _cited:
                raise IntentError("verbatim %r names source %r, which no unit on this page cites, so the footnote "
                                  "would not say whose wording it is. Cite it from the unit that carries the "
                                  "sentence (sources on this page: %s)."
                                  % (text[:60], src, ", ".join(sorted(_cited)) or "none"))
            verbatim.append({"text": str(q["text"]), "source": src})
        supplied.append("house style not applied to %d quoted sentence(s), each attributed in the footnote: %s"
                        % (len(verbatim), ", ".join("%r -> %s" % (v["text"][:40], v["source"]) for v in verbatim)))

    ids, claims, n = {}, [], 901
    chart_labels = None
    for u in intent["units"]:
        if u["kind"] == "waterfall":
            # owner order 2026-09-15: one datasheet row; the last step may be
            # think-cell's computed total (the `e` cell); start plus steps
            # stays the claim's number for the text
            ids[u["id"]] = "c%d" % n; n += 1
            _steps = list(u["steps"])
            _labels = [str(x["label"]) for x in _steps]
            _vals = [x["value"] for x in _steps]
            _is_total = isinstance(_vals[-1], str)
            _walk = float(_vals[0]) + sum(float(v) for v in _vals[1:-1])
            if _is_total:
                _vals[-1] = _walk
                supplied.append("waterfall: the end column is think-cell's computed total (start %s plus steps = %s)" % (_fmt_num(_vals[0]), _fmt_num(_walk)))
            elif abs(float(_vals[-1]) - _walk) > 1e-9:
                supplied.append("waterfall: the end column %s differs from start plus steps %s by %s (kept as written)"
                                % (_fmt_num(_vals[-1]), _fmt_num(_walk), _fmt_num(float(_vals[-1]) - _walk)))
            _row_name = str(u.get("words") or u["id"])
            from engine.chart_labels import plan_from_series
            chart_labels = plan_from_series({_row_name: [abs(float(v)) for v in _vals]}, _labels, False,
                                            decimals=u.get("decimals", 0), percentages=False, series_names=False)
            chart_labels["notes"] = [chart_labels["notes"][0], "labels are the chart's own data labels on this layout (number format on the chart, no percentages)"]
            supplied.append("chart labels: " + "; ".join(chart_labels["notes"]))
            c = {"id": ids[u["id"]], "type": "series", "series_kind": "comparison",
                 "text": u["words"], "unit": u["unit"], "columns": _labels,
                 "rows": {_row_name: [float(v) for v in _vals]}, "source": u["source"], "tier": "UNKNOWN",
                 "waterfall_total": bool(_is_total)}
            if scope: c["perimeter"] = scope
            if u.get("note"): c["note"] = u["note"]
            claims.append(c)
            continue
        if u["kind"] == "series":
            ids[u["id"]] = "c%d" % n; n += 1
            _cols, _rows, _order_note = order_series_columns(u)
            supplied.append(_order_note)
            if u.get("line_rows"):
                # the combination template draws the LAST datasheet row as the
                # line (master page 20, measured 2026-09-15): columns first, the line row last
                _line = [k for k in _rows if k in u["line_rows"]]
                _rows = {**{k: v for k, v in _rows.items() if k not in _line}, **{k: _rows[k] for k in _line}}
                supplied.append("combination chart: %s drawn as a line on the shared axis, %s as columns"
                                % (" / ".join(_line), " / ".join(k for k in _rows if k not in _line)))
            # chart labels (owner ruling 2026-09-15): decimals, percentages and
            # series names are think-cell settings on the master and per-page
            # judgements; the plan is decided here and applied to the label
            # text shapes after the fill (engine/chart_labels, build_page).
            from engine.chart_labels import plan_from_series
            # the plan matches the labels think-cell prints, which are the CELL
            # values: a share unit goes into percentage cells scaled by 100 (0.41
            # prints 41), so the plan sees the scaled rows; a share stack already
            # prints percentages, so the bracketed share is off unless asked
            from schemas.models import SCALE_BY_UNIT as _SBU
            _scale = float(_SBU.get(str(u.get("unit")), 1.0))
            _rows_plan = {k: [None if v is None else round(v * _scale, 6) for v in vals] for k, vals in _rows.items()} if _scale != 1.0 else _rows
            _pct_default = u.get("percentages")
            if _pct_default is None and (u.get("line_rows") or str(u.get("unit")) == "share"):
                _pct_default = False
            chart_labels = plan_from_series(_rows_plan, _cols, bool(u.get("parts_of_one_total")) and not u.get("line_rows"),
                                            decimals=u.get("decimals", 0 if u.get("line_rows") else "auto"),  # owner ruling 2026-09-16: zero decimals on the combination layout
                                            percentages=_pct_default,
                                            series_names=u.get("series_names", len(u["rows"]) > 1),
                                            share_stack=bool(u.get("parts_of_one_total")) and str(u.get("unit")) == "share" and not u.get("line_rows"))
            if str(u.get("unit")) == "share" and u.get("percentages") is None:
                chart_labels["notes"] = [x.replace("percentages off (set in the intent)", "percentages off (the values are shares already)") for x in chart_labels["notes"]]
            if u.get("line_rows"):
                chart_labels["notes"] = [x.replace("percentages off (set in the intent)", "percentages off (a combination chart carries none)") for x in chart_labels["notes"]]
                chart_labels["notes"].append("labels are the chart's own data labels on this layout (number format on the chart, no percentages)")
            supplied.append("chart labels: " + "; ".join(chart_labels["notes"]))
            # think-cell prints the series names beside the FIRST column. A
            # series whose first-column segment is empty gets its name printed
            # on nothing; a legend (series_names: legend) has no such spot.
            _empty_first = [k for k, v in _rows.items() if v and (v[0] is None or v[0] == 0)]
            if _empty_first and len(_cols) > 1 and chart_labels["series_names"] is True:
                supplied.append("series label(s) %s sit on an empty first-column segment (%r has no %s): think-cell places series names "
                                "beside the first column; set series_names: legend on the unit (or drag the label in PowerPoint)"
                                % (", ".join(repr(k) for k in _empty_first), _cols[0], " / ".join(_empty_first)))
            c = {"id": ids[u["id"]], "type": "series",
                 "series_kind": "decomposition" if u.get("parts_of_one_total") else "comparison",
                 "text": u["words"], "unit": u["unit"], "columns": _cols,
                 "rows": _rows, "source": u["source"], "tier": "UNKNOWN"}
            if scope: c["perimeter"] = scope
            if u.get("note"): c["note"] = u["note"]
            claims.append(c)
        if u["kind"] == "text" and u.get("source"):
            ids[u["id"]] = "c%d" % n; n += 1
            c = {"id": ids[u["id"]], "type": "statement", "text": " ".join(_words_texts(u["words"])),
                 "source": u["source"], "tier": "UNKNOWN"}
            if scope: c["perimeter"] = scope
            claims.append(c)
        if u["kind"] == "table":
            # A table rests on as many sources as it has rows (owner order
            # 2026-10-09). The table's own claim takes the first key; every
            # other key named by source, row_sources or cell_sources gets a
            # claim of its own, in READING ORDER - the table, then row by
            # row, each row's own source before its cells' - because that is
            # the order assign_source_numbers gives the footnote numbers in.
            _keys = table_source_keys(u)
            ids[u["id"]] = "c%d" % n; n += 1
            c = {"id": ids[u["id"]], "type": "statement", "text": u["words"],
                 "source": _keys[0] if _keys else None, "tier": "UNKNOWN"}
            if scope: c["perimeter"] = scope
            if u.get("note"): c["note"] = u["note"]
            claims.append(c)
            for _k in _keys[1:]:
                # one statement per further source, so the footnote lists it
                # and the numbering follows the reader down the table
                _cid = "c%d" % n; n += 1
                _c2 = {"id": _cid, "type": "statement",
                       "text": "%s (source %s)" % (u["words"], _k), "source": _k, "tier": "UNKNOWN"}
                if scope: _c2["perimeter"] = scope
                claims.append(_c2)
        for nid, num in (u.get("numbers") or {}).items():
            ids[nid] = "c%d" % n; n += 1
            c = {"id": ids[nid], "type": "scalar", "text": num["words"],
                 "value": num["value"], "unit": num["unit"],
                 "source": (source_keys(u.get("source")) or [None])[0], "tier": "UNKNOWN"}
            if scope: c["perimeter"] = scope
            claims.append(c)

    # deck-level source store (owner order 2026-09-17): the active deck's
    # research/sources.yaml is merged under the page's own sources, field by
    # field, the page winning by key; only keys the page cites are taken.
    # The store's tier travels onto every claim citing that source; a
    # source without a tier leaves its claims UNKNOWN. No active deck: page
    # sources only, said in the return. build_page and load_registry read
    # the merged private claims directory exactly as before.
    from engine.source_store import active_store_path, load_store, as_intent_source, normalise_tier
    page_src = dict(intent.get("sources") or {})
    cited_keys = [k for u in intent["units"]
                  for k in (source_keys(u.get("source"))
                            + _collect_keys(u.get("row_sources"))
                            + _collect_keys(u.get("cell_sources")))]
    store_map, store_note = {}, ""
    try:
        _sp = active_store_path()
        if _sp is None:
            store_note = "no active deck: page sources only, no deck source store consulted"
        else:
            store_map = {r["key"]: as_intent_source(r) for r in load_store(_sp) if r.get("key")}
            store_note = "deck source store %s: %d record(s)" % (_sp, len(store_map))
    except Exception as exc:  # noqa: BLE001 - a broken store is reported, never a silent skip
        store_note = "deck source store unreadable (%s: %s): page sources only" % (type(exc).__name__, exc)
    src_map = {}
    for k in list(page_src) + [k for k in cited_keys if k not in page_src]:
        if k in src_map:
            continue
        merged = dict(store_map.get(k) or {})
        merged.update({kk: vv for kk, vv in (page_src.get(k) or {}).items() if vv is not None})
        if merged:
            src_map[k] = merged
    from_store = [k for k in src_map if k in store_map]
    supplied.append(store_note + ((": %s" % ", ".join(k + (" (page fields win)" if k in page_src else "") for k in from_store)) if from_store else ""))
    for u in intent["units"]:
        for k in (source_keys(u.get("source")) + _collect_keys(u.get("row_sources"))
                  + _collect_keys(u.get("cell_sources"))):
            if k and k not in src_map:
                src_map[k] = {"label": k, "kind": "document"}
                supplied.append("source %r declared from the unit (no sources entry, not in the deck store)" % k)
    tier_of_source = {k: normalise_tier(s.get("tier")) for k, s in src_map.items() if s.get("tier")}
    for c in claims:
        if c.get("source") in tier_of_source:
            c["tier"] = tier_of_source[c["source"]]
    _tier_count = {}
    for c in claims:
        _tier_count[c.get("tier", "UNKNOWN")] = _tier_count.get(c.get("tier", "UNKNOWN"), 0) + 1
    supplied.append("claim tiers: " + ", ".join("%s %d" % (t, n) for t, n in sorted(_tier_count.items())) if claims else "claim tiers: no claims")
    sources = []
    for key, s in src_map.items():
        kind = s.get("kind", "url" if s.get("url") else "document")
        entry = {"key": key, "label": s["label"],
                 "citation": s["label"] + (" - " + s["url"] if s.get("url") else ""),
                 # the depth follows the KIND, except that a url a person has
                 # opened and recorded is url-verified (owner order 2026-10-09;
                 # the stamp is the consultant's word, never the agent's reading)
                 "verification": ("url-verified" if (kind == "url" and s.get("verified"))
                                  else {"model": "internal-model", "url": "research-text",
                                        "document": "owner-attested"}.get(kind, "research-text"))}
        if s.get("url"): entry["url"] = s["url"]
        if key in tier_of_source: entry["tier_hint"] = tier_of_source[key]
        sources.append(entry)
    # tiers on this page (owner order 2026-09-17, render_page reports them):
    # every number id and cited unit with its tier, source label and where it prints
    tiers_report = []
    _label_of = {k: s.get("label", k) for k, s in src_map.items()}
    _conclusion = str(intent.get("conclusion") or "")
    for u in intent["units"]:
        for nid in (u.get("numbers") or {}):
            where = []
            if "{%s}" % nid in _conclusion:
                where.append("title")
            for v in intent["units"]:
                if v is u and u.get("head") and "{%s}" % nid in " ".join(_words_texts(u.get("words"))):
                    where.append("rail entry %r" % u["head"])
                elif v is not u and "{%s}" % nid in " ".join(_words_texts(v.get("words"))):
                    where.append("rail entry %r" % v["head"] if v.get("head") else "unit %r" % v["id"])
                if v.get("kind") == "table" and any("{%s}" % nid in str(f) for row in (v.get("cells") or []) for cell in row for f in (cell if isinstance(cell, list) else [cell])):
                    where.append("table %r cell" % v["id"])
            _nk = (source_keys(u.get("source")) or [None])[0]
            tiers_report.append({"id": nid, "claim": ids.get(nid), "tier": next((c["tier"] for c in claims if c["id"] == ids.get(nid)), "UNKNOWN"),
                                 "source": _nk, "label": _label_of.get(_nk, _nk), "where": where or ["conclusion only" if u.get("head") is None else "unit %r" % u["id"]]})
        if u.get("kind") == "table":
            # one line per source the table rests on, with the rows that
            # print it (owner order 2026-10-09: a table may rest on many)
            _rowk = table_row_source_keys(u)
            _labels = [str(x) for x in (u.get("row_labels") or [])]
            for _k in table_source_keys(u):
                _rows_with = [_labels[ri] for ri in range(len(_rowk)) if _k in (_rowk[ri] or [])]
                tiers_report.append({"id": u["id"], "claim": next((c["id"] for c in claims if c.get("source") == _k), ids.get(u["id"])),
                                     "tier": next((c["tier"] for c in claims if c.get("source") == _k), "UNKNOWN"),
                                     "source": _k, "label": _label_of.get(_k, _k),
                                     "where": ["table row(s) %s" % ", ".join(_rows_with)] if _rows_with else ["table"]})
        elif u.get("kind") in ("series", "waterfall") or (u.get("kind") == "text" and u.get("source")):
            _uk = (source_keys(u.get("source")) or [None])[0]
            tiers_report.append({"id": u["id"], "claim": ids.get(u["id"]), "tier": next((c["tier"] for c in claims if c["id"] == ids.get(u["id"])), "UNKNOWN"),
                                 "source": _uk, "label": _label_of.get(_uk, _uk),
                                 "where": [{"series": "chart", "waterfall": "chart",
                                            "text": ("rail entry %r" % u["head"]) if u.get("head") else ("text unit %r" % u["id"])}[u["kind"]]]})
    cdir = out_dir / "claims"; cdir.mkdir(exist_ok=True)
    (cdir / "sources.yaml").write_text(yaml.safe_dump(sources, sort_keys=False, allow_unicode=True), encoding="utf-8")
    (cdir / "page.yaml").write_text(yaml.safe_dump(
        {"sections": [{"name": "page_intent %s" % intent.get("page", "page"), "claims": claims}]},
        sort_keys=False, allow_unicode=True), encoding="utf-8")

    def refs(text):
        def sub(m):
            if m.group(1) not in ids:
                raise IntentError("token {%s} names no unit or number id" % m.group(1))
            return "{{%s}}" % ids[m.group(1)]
        return TOKEN.sub(sub, text or "")

    # notes (Seb, 2026-10-08): numbered in the order a reader meets them, and
    # the page raises that number where each one applies
    _notes = ordered_notes(intent)
    note_of_unit = {n["at"]["unit"]: n["no"] for n in _notes if "unit" in n["at"]}
    note_of_row = {str(n["at"]["row"]): n["no"] for n in _notes if "row" in n["at"]}
    note_of_cell = {(int(n["at"]["cell"][0]), int(n["at"]["cell"][1])): n["no"]
                    for n in _notes if "cell" in n["at"]}

    def mark_last(blocks, uid):
        """The unit's note number, raised at the end of its last sentence."""
        no = note_of_unit.get(uid)
        if no and blocks:
            blocks[-1]["note_mark"] = no
        return blocks

    def cited_for(u):
        return (ids.get(u["id"]) if u["kind"] == "text" and u.get("source") else None) \
            or ids.get(u.get("reads")) or (ids[next(iter(u["numbers"]))] if u.get("numbers") else None)

    def body_blocks(u):
        """one body block per bullet; the citation rides on the first block
        that carries no figure token"""
        if any(isinstance(w, dict) for w in _words_list(u.get("words"))):
            return row_body_blocks(u)
        blocks = [{"style": "body", "text": refs(w)} for w in _words_list(u.get("words"))]
        cited = cited_for(u)
        if cited and blocks and not any("{{" in b["text"] for b in blocks):
            blocks[0]["claim"] = cited
        return mark_last(blocks, u.get("id"))

    def row_body_blocks(u):
        """profile row body (owner ruling 2026-09-14): words may be plain
        bullets, or sections {head, items, style} - the head a bold subhead,
        each item a bullet, a check or a cross (section style, or per item
        {check: text} / {cross: text} / {bullet: text})."""
        blocks = []
        for w in _words_list(u.get("words")):
            if isinstance(w, dict) and ("head" in w or "items" in w):
                if w.get("head"):
                    blocks.append({"style": "sub", "text": refs(str(w["head"]))})
                style = str(w.get("style") or "bullet")
                for it in (w.get("items") or []):
                    st_, txt = style, it
                    if isinstance(it, dict):
                        st_, txt = next(iter(it.items()))
                    blocks.append({"style": st_, "text": refs(str(txt))})
            elif isinstance(w, dict):
                st_, txt = next(iter(w.items()))
                blocks.append({"style": str(st_), "text": refs(str(txt))})
            else:
                blocks.append({"style": "bullet", "text": refs(str(w))})
        cited = cited_for(u)
        if cited and blocks and not any("{{" in b["text"] for b in blocks):
            blocks[0]["claim"] = cited
        return mark_last(blocks, u.get("id"))

    mapping_doc = yaml.safe_load((REPO / "brand/dwdg/mapping.yaml").read_text(encoding="utf-8"))
    from engine.storyline import load_deck_type
    dt = load_deck_type(intent.get("deck_type", "rfp_response"), str(REPO / "config/deck_types.yaml"))
    if force_layout:
        _ok, _facts = _fit(force_layout, intent, mapping_doc)
        if force_layout not in set(supported_layouts(mapping_doc)):
            raise IntentError("%s: the generator does not build %r" % (force_note or "forced layout", force_layout))
        if not _ok:
            raise IntentError("%s does not fit the series layout %s: %s" % (force_note or "this page", force_layout, _facts)
                              if force_note else "layout %r does not fit: %s" % (force_layout, _facts))
        layout = force_layout
        reason = "%s; %s" % (force_reason or force_note or "layout held fixed", _facts)
    else:
        layout, reason = choose_layout(intent, dt, mapping_doc)
    from engine.storyline import layout_candidates
    cands = layout_candidates([intent["argument_shape"]], dt, mapping_doc)

    units = intent["units"]
    series = [u for u in units if u["kind"] in ("series", "waterfall")]  # the chart unit (a waterfall is one row)
    tables = [u for u in units if u["kind"] == "table"]
    aside_unit = next((u for u in units if u["kind"] == "text" and u.get("aside")), None)
    headed = [u for u in units if u["kind"] not in ("series", "table", "waterfall") and u.get("head") and not u.get("aside")]
    headless = [u for u in units if u["kind"] == "text" and not u.get("head") and not u.get("aside")]
    cover_unit = next((u for u in units if u["kind"] == "cover"), None)
    headers = intent.get("headers") or {}
    els = mapping_doc["layouts"][layout].get("elements") or {}
    table = tables[0] if tables else None

    # ---- fill by role
    slots, layout_params = {}, None
    shape_fills, remove_shapes, clone_shapes, header_heights = {}, [], [], {}
    from engine.text_metrics import line_emu as _le_head
    col_i = row_i = 0
    entries = []
    def rail_blocks(u):
        """a rail entry under its head: indented bullets by default (owner
        order 2026-09-16 after Esther's review: a head line, then two to four
        telegraphic second-level bullets), or ONE paragraph of running text
        when the unit says form: paragraph; never bare parallel lines"""
        items = _words_list(u.get("words"))
        if any(isinstance(w, dict) for w in items):
            return row_body_blocks(u)
        form = str(u.get("form") or "bullets")
        if form == "bullets":
            blocks = [{"style": "bullet", "text": refs(str(w)), "level": 1} for w in items]
        else:
            parts = []
            for w in items:
                t = str(w).strip()
                if t and t[-1] not in ".!?:;":
                    t += "."
                parts.append(t)
            blocks = [{"style": "body", "text": refs(" ".join(parts))}] if parts else []
        cited = cited_for(u)
        if cited and blocks and not any("{{" in b["text"] for b in blocks):
            blocks[0]["claim"] = cited
        return blocks

    for i, u in enumerate(headed):
        if i:
            entries.append({"style": "gap"})
        head = {"style": "head", "text": u["head"]}
        bl = rail_blocks(u)
        if bl and bl[0].get("claim"):
            head["claim"] = bl[0].pop("claim")
        entries += [head] + bl
    for key, e in els.items():
        if not isinstance(e, dict):
            continue
        if e.get("kind") == "chart":
            slots[key] = {"claim": ids[series[0]["id"]]}
            if series[0]["kind"] == "waterfall":
                # colours by meaning (owner order 2026-09-16): the mapping's
                # chart_points.waterfall roles, overridden by the unit's colors
                _wf_roles = dict((mapping_doc.get("chart_points") or {}).get("waterfall") or {"ends": "tx2", "up": "accent3", "down": "accent6"})
                _wf_roles.update({k: str(v) for k, v in (series[0].get("colors") or {}).items()})
                _sv = [x["value"] for x in series[0]["steps"]]
                _signs = ["start"] + [("-" if (isinstance(v, (int, float)) and v < 0) else "+") for v in _sv[1:-1]] + ["end"]
                _wf_labels = {str(k): str(v) for k, v in ((mapping_doc.get("chart_points") or {}).get("waterfall_labels") or {}).items()}
                slots[key]["waterfall_colors"] = {"roles": _wf_roles, "signs": _signs,
                                                  "categories": [str(x["label"]) for x in series[0]["steps"]],
                                                  "label_roles": _wf_labels}
                supplied.append("waterfall colours by meaning: end columns %s, %d increase(s) %s, %d decrease(s) %s%s"
                                % (_wf_roles["ends"], _signs.count("+"), _wf_roles["up"], _signs.count("-"), _wf_roles["down"],
                                   "" if not series[0].get("colors") else " (unit colors override the mapping defaults)"))
                if _wf_labels:
                    supplied.append("waterfall labels: %s" % ", ".join("%s columns take %s text" % (
                        {"up": "increase", "down": "decrease", "ends": "end"}.get(k, k), v) for k, v in _wf_labels.items()))
            if series[0].get("forecast_from") is not None:
                slots[key]["forecast_from"] = str(series[0]["forecast_from"])
                supplied.append("forecast columns from %s: lighter fill (the series colour at 40 percent), value labels dk1, the unit line says forecast from %s"
                                % (series[0]["forecast_from"], series[0]["forecast_from"]))
            if series[0].get("colors"):
                order = list(mapping_doc.get("emphasis_order") or ["tx2", "accent1", "accent5", "accent4", "accent2", "accent3", "accent6"])
                resolved, i = {}, 0
                for k, v in series[0]["colors"].items():
                    if not v:
                        if i >= len(order):
                            raise IntentError("series unit %r: more uncoloured categories than emphasis colours (%d)" % (series[0]["id"], len(order)))
                        v = order[i]; i += 1
                    resolved[str(k)] = v
                slots[key]["colors"] = resolved
                supplied.append("chart colours%s: %s" % (" (emphasis order where no role was given)" if i else "",
                                                          ", ".join("%s -> %s" % kv for kv in resolved.items())))
            continue
        if e.get("kind") != "text":
            continue
        role = e.get("role")
        if role in ("page_title", "sources_and_notes", "footnote", "study_title"):
            continue  # title from the spec, footnote assembled
        if role == "genre_line":
            cu = cover_unit or {}
            line = str(cu.get("subtitle") or "").strip()
            if cu.get("client"):
                line = ("%s for %s" % (line, cu["client"])) if line else ("For %s" % cu["client"])
            slots[key] = line
            continue
        if role == "cover_date":
            cu = cover_unit or {}
            slots[key] = str(cu.get("date") or "").strip() or datetime.now().strftime("%B %Y")
            if not cu.get("date"):
                supplied.append("cover date from the system clock: %s" % slots[key])
            continue
        if role == "section_statement":
            # the statement box is this layout's whole body area: the
            # conclusion, then the one text unit under it (2026-09-17)
            _blocks = [{"style": "body", "text": refs(intent["conclusion"])}]
            _bu = headed + headless
            if _bu:
                _u0 = _bu[0]
                _blocks.append({"style": "gap"})
                if _u0.get("head"):
                    _blocks.append({"style": "head", "text": refs(str(_u0["head"]))})
                _blocks += body_blocks(_u0)
                supplied.append("statement: the conclusion, then text unit %r as the body under it" % _u0["id"])
            slots[key] = _blocks
        elif role == "section_label":
            slots[key] = headers.get("label") or intent.get("section") or ""
            if not headers.get("label"):
                supplied.append("section label from the section name" if intent.get("section") else "section label left empty")
        elif role == "chart_column_header":
            # two lines, one element (owner ruling 2026-09-15): the chart title
            # bold at the subhead's size, the unit's full name one size smaller
            _title = str(headers.get("chart") or series[0]["words"])
            _unit_name = unit_names().get(str(series[0]["unit"]), str(series[0]["unit"]))
            if series[0].get("forecast_from") is not None:
                # one line, brackets for the qualifier (subhead rule): the unit and the forecast note
                _unit_name = "%s (forecast from %s)" % (_unit_name, series[0]["forecast_from"])
            slots[key] = [{"style": "sub", "text": _title, "size_pt": 14, "bold": True},
                          {"style": "body", "text": _unit_name, "size_pt": 12, "bold": False}]
            header_heights[e["shape_name"]] = int(_le_head(14) + _le_head(12))
            supplied.append("chart header: %r (14pt bold) over the unit line %r (12pt)%s" % (
                _title, _unit_name, "" if headers.get("chart") else "; title from the series words"))
        elif role == "insights_column_header":
            slots[key] = headers.get("rail") or "What the data shows"
            if not headers.get("rail"):
                supplied.append("rail header 'What the data shows'")
        elif role in ("page_subhead", "case_subhead"):
            slots[key] = headers.get("subhead") or ""
            if not headers.get("subhead"):
                supplied.append("subhead left empty (headers.subhead not given)")
        elif role in ("insights_body", "deliverable_outline"):
            slots[key] = entries
        elif role == "priorities_sidebar":
            side = []
            for u in headless:
                side += body_blocks(u)
            slots[key] = side or [{"style": "body", "text": ""}]
            if not side:
                supplied.append("sidebar left empty (no headless text unit)")
        elif role == "column_header":
            slots[key] = headed[col_i]["head"] if col_i < len(headed) else None
        elif role == "column_body":
            slots[key] = body_blocks(headed[col_i]) if col_i < len(headed) else None
            col_i += 1
        elif role == "row_label":
            if row_i < len(headed):
                # a note on a row unit is raised on the LABEL, where the table
                # pages raise theirs, so one deck reads one way (2026-10-08)
                _rno = note_of_unit.get(headed[row_i].get("id"))
                slots[key] = ([{"style": "body", "text": headed[row_i]["head"], "note_mark": _rno}]
                              if _rno else headed[row_i]["head"])
                # owner ruling 2026-09-15: every label box is tx2 unless the unit names a label_color
                fill_role = str(headed[row_i].get("label_color") or "tx2")
                shape_fills[e["shape_name"]] = fill_role
                if e.get("clone_of"):
                    clone_shapes.append({"from": els[e["clone_of"]]["shape_name"], "to": e["shape_name"]})
            elif not e.get("clone_of"):
                slots[key] = None; remove_shapes.append(e["shape_name"])
            else:
                slots[key] = None
        elif role == "row_body":
            if row_i < len(headed):
                slots[key] = row_body_blocks(headed[row_i])
                if e.get("clone_of"):
                    clone_shapes.append({"from": els[e["clone_of"]]["shape_name"], "to": e["shape_name"]})
            elif not e.get("clone_of"):
                slots[key] = None; remove_shapes.append(e["shape_name"])
            else:
                slots[key] = None
            row_i += 1
        else:
            raise IntentError("layout %s has a slot the generator cannot fill: %s (role %s)" % (layout, key, role))
    slots = {k: v for k, v in slots.items() if v is not None}
    if shape_fills:
        supplied.append("row label colours%s: %s" % (
            " (tx2 where no label_color was given)" if any(not u.get("label_color") for u in headed) else "",
            ", ".join("%s -> %s" % (k, v) for k, v in shape_fills.items())))
    if remove_shapes:
        supplied.append("unused rows removed: %s; the rows that stay share the leftover height and the group fills the body" % ", ".join(remove_shapes))
    if clone_shapes:
        supplied.append("fifth row: %s cloned from the master's row 4 at build time" % ", ".join(c["to"] for c in clone_shapes))
    # table_block row structure (mapping table_rows): unused rows and their
    # separators go, the rail ends at the last used row, data cells are plain
    # native content table (owner ruling 2026-09-11): the spec carries the
    # unit's words, engine/build_table computes the geometry from them
    content_table = None
    if table is not None and any(isinstance(e, dict) and e.get("kind") == "table_region" for e in els.values()):
        from engine.build_table import rating_legend_labels as _rating_legend, rating_of as _rating_of
        leaves, groups, col_subs, col_pol = [], [], [], []
        # a column may carry its own rating direction (owner order 2026-10-05):
        # on the four-opportunities page a high Value is good and a high
        # Difficulty is bad, in one table
        _tbl_pol = str(table.get("polarity") or "") or None
        for c in table["col_labels"]:
            if isinstance(c, dict) and "label" in c and "group" not in c:
                leaves.append(str(c["label"])); groups.append({"label": None, "span": 1}); col_subs.append(str(c.get("sub") or ""))
                col_pol.append(str(c.get("polarity")) if c.get("polarity") else None)
            elif isinstance(c, dict):
                leaves += [str(x) for x in c["cols"]]
                groups.append({"label": str(c["group"]), "span": len(c["cols"])}); col_subs += [""] * len(c["cols"])
                col_pol += [str(c.get("polarity")) if c.get("polarity") else None] * len(c["cols"])
            else:
                leaves.append(str(c)); groups.append({"label": None, "span": 1}); col_subs.append("")
                col_pol.append(None)

        def _cell(c):
            lvl = _rating_of(c)
            if lvl is not None and not (isinstance(c, str) and c.strip().lower() not in ("strong", "partial", "none", "0", "1", "2")):
                return {"rating": lvl}
            # a cell fragment may cite a number token (owner order 2026-09-17,
            # the s9 item): {name} becomes {{cNNN}} exactly as in prose; a
            # fragment without a token is returned unchanged
            if isinstance(c, list):
                return [refs(str(f)) for f in c]
            return [refs(str(c))] if c is not None and str(c).strip() else []
        rlab = table.get("rating_labels")
        if isinstance(rlab, list):
            rlab = dict(zip(("strong", "partial", "none"), rlab))
        content_table = {
            "id": table["id"], "claim": ids[table["id"]],
            # the claims the table's OTHER sources hang on (2026-10-09). The
            # gates walk claims_used, and claims_used is collected from the
            # slots and this table; a source reaching the footnote through a
            # claim nothing collects skips every gate that reads a source.
            **({"source_claims": [c["id"] for c in claims
                                  if c.get("source") in table_source_keys(table)
                                  and c["id"] != ids[table["id"]]]}
               if len(table_source_keys(table)) > 1 else {}),
            "row_header": table.get("row_header") or "",
            "col_labels": leaves,
            **({"col_groups": groups} if any(g["label"] for g in groups) else {}),
            "row_labels": [str(x) for x in table["row_labels"]],
            "cells": [[_cell(c) for c in row] for row in table["cells"]],
            **({"rating_labels": {k: str(v) for k, v in rlab.items()}} if rlab else {}),
            **({"polarity": str(table["polarity"])} if table.get("polarity") else {}),
            **({"col_polarity": col_pol} if any(col_pol) else {}),
            # per-row and per-cell sources (owner order 2026-10-09): the KEYS
            # travel, and build_table turns them into footnote numbers, because
            # the numbers are only known once claims_used is assembled
            # a note's number, raised on the row label or at the end of the
            # cell (Seb, 2026-10-08). The row and cell SOURCES are still
            # declared and still reach the footnote; they no longer print
            # anything on the page, because a raised figure means a note.
            **({"row_note_marks": [note_of_row.get(str(x)) for x in table["row_labels"]]}
               if any(note_of_row.get(str(x)) for x in table["row_labels"]) else {}),
            **({"cell_note_marks": [[note_of_cell.get((ri + 1, ci + 1))
                                     for ci in range(len(row))]
                                    for ri, row in enumerate(table["cells"])]}
               if note_of_cell else {}),
            "numbered": bool(table.get("numbered")),
            "highlight_col": ({"col": int(table["highlight_col"]["col"]), "label": str(table["highlight_col"]["label"])}
                              if table.get("highlight_col") else None),
            "shade_row": int(table["shade_row"]) if table.get("shade_row") else None,
            "bullets": bool(table.get("bullets", True)),
            **({"axis": str(table["axis"])} if table.get("axis") else {}),
            **({"col_subs": col_subs} if any(col_subs) else {}),
            **({"band_last_row": True} if table.get("band_last_row") else {}),
            **({"axis_labels": [str(x) for x in table["axis_labels"]]} if table.get("axis_labels") else {}),
            **({"spans": [{"label": str(sp["label"]), "from": int(sp["from"]), "to": int(sp["to"]),
                           **({"after": int(sp["after"])} if sp.get("after") is not None else {})} for sp in table["spans"]]}
               if table.get("spans") else {}),
        }
        if aside_unit is not None:
            # the comment card (owner order 2026-09-15): head plus the words as a
            # paragraph (sentences joined) or bullets, plain text, no markers
            _items = [str(w) for w in _words_list(aside_unit.get("words"))]
            _form = str(aside_unit.get("form") or "paragraph")
            if _form != "bullets":
                _parts = [(t + ".") if t and t[-1] not in ".!?:;" else t for t in (x.strip() for x in _items) if t]
                _items = [" ".join(_parts)] if _parts else []
            content_table["aside"] = {"head": str(aside_unit["head"]), "items": _items, "form": _form,
                                      **({"claim": ids[aside_unit["id"]]} if aside_unit["id"] in ids else {})}
        n_rating = {lvl: sum(1 for row in content_table["cells"] for c in row if isinstance(c, dict) and c.get("rating") == lvl)
                    for lvl in ("strong", "partial", "none")}
        supplied.append("table: native table %d rows x %d columns, geometry from the content%s%s%s%s%s%s%s%s" % (
            len(content_table["row_labels"]), len(content_table["col_labels"]),
            ", headers numbered" if content_table["numbered"] else "",
            ", column %d framed" % content_table["highlight_col"]["col"] if content_table["highlight_col"] else "",
            ", row %d shaded" % content_table["shade_row"] if content_table["shade_row"] else "",
            ", %s axis in place of the header row" % content_table["axis"] if content_table.get("axis") else "",
            ", %d cross-column span bar(s) as rows of their own" % len(content_table["spans"]) if content_table.get("spans") else "",
            ", an aside card on the right (%s)" % content_table["aside"]["head"] if content_table.get("aside") else "",
            (", header in two layers (%s)" % "; ".join(g["label"] for g in groups if g["label"])) if any(g["label"] for g in groups) else "",
            (", rating cells %d (strong %d, partial %d, none %d) with a legend row%s" % (
                sum(n_rating.values()), n_rating["strong"], n_rating["partial"], n_rating["none"],
                " labelled " + " / ".join(_rating_legend(content_table).values())
                + (", negative scale: a strong rating is a bad thing, printed in the warning colour"
                   if str(content_table.get("polarity") or "positive") == "negative" else "")))
            if sum(n_rating.values()) else ""))
    p = (mapping_doc.get("params") or {}).get(layout)
    if p and p.get("kind") == "columns" and headed and len(headed) != int(p.get("factory_n", len(headed))):
        layout_params = {"columns": len(headed)}
    if headers and not any(e.get("role") in ("chart_column_header", "insights_column_header") for e in els.values() if isinstance(e, dict)):
        if headers.get("chart") or headers.get("rail"):
            ignored.append("headers.chart / headers.rail (this layout has no chart or rail header)")

    # ---- capacity, with the renderer's own arithmetic, before anything runs
    from engine.layout_params import effective_mapping
    from engine.render import _blocks_from_value, check_capacity, RenderError
    from schemas.models import BrandPack
    brand = BrandPack(**mapping_doc)
    eff = brand.require(layout)
    if layout_params:
        eff = effective_mapping(eff, layout, mapping_doc.get("params") or {}, layout_params["columns"])
    over = []
    title_el = eff.elements.get("title")
    title_text = refs(intent["conclusion"])
    # title length by what PRINTS (owner ruling 2026-09-15): tokens replaced by
    # their house-format values, then a word wrap at the title's size across
    # the title box; two lines is the cap, the character count is retired
    from engine.text_metrics import (TITLE_MAX_LINES, TITLE_PT, chars_that_fit, theme_typefaces,
                                     title_cpl, title_lines, title_lines_measured)
    from engine.resolve import format_value as _fmt_value
    from schemas.models import Unit as _Unit
    printed = {}
    for u in units:
        for nid, num in (u.get("numbers") or {}).items() if u.get("kind") == "number" else []:
            try:
                printed[nid] = _fmt_value(float(num["value"]), _Unit(num["unit"]))
            except Exception:  # noqa: BLE001 - an unformattable number prints as typed
                printed[nid] = str(num.get("value"))
    printed_title = TOKEN.sub(lambda m: printed.get(m.group(1), m.group(0)), str(intent.get("conclusion") or ""))
    tpl_path = REPO / "brand/dwdg" / mapping_doc["layouts"][layout]["template_file"]
    tgeo = _template_geometry(tpl_path)
    shift_shapes = []  # furniture that must travel with the text blocks it belongs to
    title_w = tgeo.get(getattr(title_el, "shape_name", "slot_title"), (0, 0, 11125200, 0))[2] if title_el is not None else 11125200
    if title_el is not None and layout not in ("cover_title", "single_text_block"):
        # the title is measured on the THEME's title face (owner order
        # 2026-10-06): majorFont, read from the template's own theme, across
        # the title box less its text insets. Futura Medium sets about six
        # percent wider than Arial, which the character model stood for.
        _title_face = theme_typefaces(tpl_path).get("major")
        _tname = getattr(title_el, "shape_name", "slot_title")
        _tl, _tr = _template_text_insets(tpl_path).get(_tname, (91440, 91440))
        _title_text_w = max(1, title_w - _tl - _tr)
        n_lines, _measured = title_lines_measured(printed_title, _title_text_w, TITLE_PT, _title_face)
        if not _measured:
            supplied.append("WARNING the title face %r could not be read on this machine, so the title is counted on "
                            "the character model instead of the font" % (_title_face or "(the theme names none)"))
            n_lines = title_lines(printed_title, title_w, TITLE_PT)
        if n_lines > TITLE_MAX_LINES:
            cap = (chars_that_fit(printed_title, _title_text_w, TITLE_PT, TITLE_MAX_LINES, _title_face) if _measured
                   else title_cpl(title_w, TITLE_PT) * TITLE_MAX_LINES)
            over.append("title runs to %d lines at %dpt in the title box (%d characters as printed; two lines hold about %d), "
                        "shorten it by about %d characters" % (n_lines, TITLE_PT, len(printed_title), cap, max(1, len(printed_title) - cap)))
        supplied.append("title: %d line(s) at %dpt, %d characters as printed (%s)"
                        % (n_lines, TITLE_PT, len(printed_title),
                           ("measured on %s" % _title_face) if _measured else "character model"))
    # ---- standalone geometry (owner ruling 2026-09-15): the first body element
    # sits title_to_body_gap_emu under the title box on every layout; the rail
    # (header and body) ends at the content frame's right edge minus the
    # chart area's left margin. Written as spec.geometry, verified on the way back.
    geometry = {}
    for _n, _h in header_heights.items():
        geometry.setdefault(_n, {})["height"] = _h  # the two-line chart header
    sg = mapping_doc.get("standalone_geometry") or {}
    if sg and layout not in ("cover_title", "single_text_block", TABLE_LAYOUT) and tgeo:
        title_shape = getattr(title_el, "shape_name", "slot_title")
        tl, tt, tw, th = tgeo.get(title_shape, (550800, 349199, 11125200, 631875))
        skip = {title_shape}
        for key, e in els.items():
            if isinstance(e, dict) and e.get("role") in ("sources_and_notes", "footnote"):
                skip.add(e.get("shape_name"))
        for r in ((mapping_doc["layouts"][layout].get("manual") or {}).get("remove_on_build") or []):
            skip.add(r.get("shape_name") if isinstance(r, dict) else r)
        if layout_params:
            # a column layout at fewer units than the factory (chart_over_cards
            # at 3 cards, headed_columns at 2 columns): the units above the
            # count are removed from the template copy, so they take no
            # geometry (2026-09-17: the text pass refused the unknown name)
            from engine.layout_params import _slot_prefix as _pre2
            _pblock = (mapping_doc.get("params") or {}).get(layout) or {}
            _upat = re.compile(r"^slot_(?:%s|icon_?)(\d+)" % re.escape(_pre2(_pblock)))
            for _n in list(tgeo):
                _m = _upat.match(_n)
                if _m and int(_m.group(1)) > int(layout_params["columns"]):
                    skip.add(_n)
        # text slots only: the think-cell chart frame is renamed by the fill
        # (Chart 7 becomes Chart 9) so it cannot be addressed by template name,
        # and it is never the first body element - the headers above it are
        body_names = [n for n in tgeo if n.startswith("slot_") and n not in skip]
        if body_names:
            first = min(body_names, key=lambda n: tgeo[n][1])
            delta = (tt + th + int(sg.get("title_to_body_gap_emu", 455011))) - tgeo[first][1]
            if delta:
                for n in body_names:
                    geometry.setdefault(n, {})["top"] = tgeo[n][1] + delta
            # the furniture that belongs to those text blocks takes the SAME
            # delta (owner order 2026-09-22). It cannot ride in `geometry`:
            # that is keyed by shape name and the master gives all three
            # hairlines one name, so the dict would move one of them. The
            # spec names each shape by name AND its template top instead, and
            # every shape matching the pair moves.
            _deco = body_decorations(_template_shapes(tpl_path), {n: tgeo[n] for n in body_names}, skip)
            if _deco and delta:
                _seen = set()
                for _n, _l, _t, _w, _h in _deco:
                    if (_n, _t) in _seen:
                        continue
                    _seen.add((_n, _t))
                    shift_shapes.append({"name": _n, "was_top": int(_t), "top": int(_t + delta)})
            supplied.append("title to body gap: %d EMU (%s%s)" % (
                int(sg.get("title_to_body_gap_emu", 455011)), first,
                (" and %d other body shape(s) moved %+d EMU%s" % (
                    len(body_names) - 1, delta,
                    (", with %d decoration(s) of those blocks: %s" % (len(_deco), ", ".join(
                        sorted({d[0] for d in _deco})))) if (_deco and delta) else "")) if delta else " already in place"))
        right = int(sg.get("content_right_emu", 11676000)) - int(sg.get("rail_right_margin_emu", 13348))
        for n in ("slot_right_header", "slot_right_body"):
            if n in tgeo:
                l_, t_, w_, h_ = tgeo[n]
                if l_ + w_ != right:
                    geometry.setdefault(n, {})["width"] = right - l_
                    supplied.append("%s right edge %d -> %d (content right %d minus the %d chart-side margin)"
                                    % (n, l_ + w_, right, int(sg.get("content_right_emu", 11676000)), int(sg.get("rail_right_margin_emu", 13348))))
    # ---- content size by space (owner ruling 2026-09-10): one size for the
    # page, the largest in the typography band at which every body slot fits;
    # capacities scale from the template's own size (cpl and lines both
    # shrink as the size grows). Declared-size slots keep their declaration.
    from engine.render import BODY_ROLES
    typo = mapping_doc.get("typography") or {}
    band_lo = int((typo.get("content_pt") or {}).get("min", 11))
    band_hi = int((typo.get("content_pt") or {}).get("max", 14))
    template_sizes = _template_run_sizes(REPO / "brand/dwdg" / mapping_doc["layouts"][layout]["template_file"])
    # the content band as the typography gate censuses it: body roles, plus
    # any undeclared text slot outside the title and footer bands and outside
    # a role band whose template runs ship an explicit size inside the band
    # (the table_block headers and rail; an inherited header size is left as
    # the template has it)
    footer_roles = set(typo.get("footer_roles") or ["footnote"])
    role_bands = set((mapping_doc["layouts"][layout].get("role_bands") or {}).keys())
    # a header joins the band only when EVERY template run carries the same
    # explicit size (an inherited or mixed header keeps the template's look)
    uniform_sizes = _template_run_sizes(REPO / "brand/dwdg" / mapping_doc["layouts"][layout]["template_file"], uniform=True)
    content_keys = []
    for key, el in eff.elements.items():
        if getattr(el, "kind", "") != "text" or key in ("title", "footnote") \
                or getattr(el, "font_size", None) or getattr(el, "font_sizes", None):
            continue
        role = el.role or ""
        if "title" in role or "footnote" in role or role in footer_roles or role in role_bands:
            continue
        tsz = uniform_sizes.get(el.shape_name)
        if tsz is None and (els.get(key) or {}).get("clone_of"):
            # a cloned slot has no shape on the template (the fifth profile
            # row is copied from the fourth at build time), so it takes its
            # source's template size - without this it sat outside the
            # content band and printed at the template size while the rest of
            # the page moved to the page's content size (2026-09-17)
            _src = els.get((els.get(key) or {}).get("clone_of")) or {}
            tsz = uniform_sizes.get(_src.get("shape_name"))
        if role in BODY_ROLES or (tsz is not None and band_lo <= tsz <= band_hi):
            content_keys.append(key)
    # the measured text is what PRINTS (owner order 2026-09-16): a number
    # reference takes its house-format value ("50 percent", "64 GWh"), any
    # other reference the five-character stand-in
    printed_refs = {}
    for c in claims:
        if c.get("type") == "scalar" and c.get("value") is not None:
            try:
                printed_refs[c["id"]] = _fmt_value(float(c["value"]), _Unit(c["unit"]))
            except Exception:  # noqa: BLE001 - an unformattable value keeps the stand-in
                pass
    _REF = re.compile(r"\{\{(c\d+)\}\}")

    def _measured_blocks(val):
        out = []
        for b in _blocks_from_value(val):
            text = _REF.sub(lambda m: printed_refs.get(m.group(1), "00000"), b.get("text") or "")
            out.append(dict(b, text=TOKEN.sub("00000", text)))
        return out

    body = []
    for key, val in slots.items():
        el = eff.elements.get(key)
        if key not in content_keys or not el.max_lines:
            continue
        blocks = _measured_blocks(val)
        if not any((b.get("text") or "").strip() for b in blocks):
            continue
        base = template_sizes.get(el.shape_name) or 12.0
        body.append((key, el, blocks, base))
    content_pt, size_note = None, ""
    # ---- one content size per page (owner ruling 2026-09-14): 12 pt by
    # default; 11 when 12 does not fit; 13 only when 12 leaves more than
    # 40 percent of the body band empty, 14 only when 13 still does. The
    # whitespace is ONE definition for every layout (body_whitespace):
    # used height / available height summed over the page's body slots -
    # text bodies as lines x line pitch against the box, tables as row
    # heights against the table region; title, headers, footnote excluded.
    from engine.text_metrics import line_emu as _le
    table_plans = {}
    if content_table:
        from engine.build_table import plan_content_table
        geo = _template_geometry(REPO / "brand/dwdg" / mapping_doc["layouts"][layout]["template_file"])
        region_el = next(e for e in els.values() if isinstance(e, dict) and e.get("kind") == "table_region")
        rl, rt, rw, rh = geo[region_el["shape_name"]]
        style = ((mapping_doc["layouts"][layout].get("table_style") or {}).get("content")) or {}
        top = int(style.get("top_emu") or rt)
        rh_eff = (rt + rh) - top
        title_el = next((e for e in els.values() if isinstance(e, dict) and e.get("role") == "page_title"), None)
        title_bottom = None
        if title_el and title_el.get("shape_name") in geo:
            tl, tt, tw, th = geo[title_el["shape_name"]]
            title_bottom = tt + th
        _cm = style.get("cell_margin_emu", 36000)
        top_default = top
        top_floor = int(style.get("top_floor_emu") or top)

        _sg0 = mapping_doc.get("standalone_geometry") or {}
        body_bottom = _footer_rule_y(REPO / "brand/dwdg" / mapping_doc["layouts"][layout]["template_file"], geo, els) - int(_sg0.get("bottom_margin_emu", 455011))
        content_table["bottom_emu"] = int(body_bottom)  # symmetric margins (owner ruling 2026-09-15): same distance above the footer rule as under the title

        # measured as it PRINTS: a cell fragment citing a number is planned
        # at the printed value's length (2026-09-17); a table without
        # references is planned on the same object as before
        _ct_measure = content_table
        if any("{{" in f for row in content_table.get("cells") or [] for cell in row
               for f in (cell if isinstance(cell, list) else [cell]) if isinstance(f, str)):
            import copy as _copy
            _ct_measure = _copy.deepcopy(content_table)
            _ct_measure["cells"] = [[([_REF.sub(lambda m: printed_refs.get(m.group(1), "00000"), f) for f in cell]
                                      if isinstance(cell, list) else cell) for cell in row] for row in _ct_measure["cells"]]

        def plan_at(size, top_at):
            avail_h = body_bottom - top_at
            if content_table.get("highlight_col"):
                tag_h = _le(size) + 2 * _cm
                if title_bottom is None or top_at - tag_h < title_bottom:
                    avail_h -= tag_h
            return plan_content_table(_ct_measure, style, size, rw, avail_h), avail_h

        for size in range(SIZE_MIN, SIZE_MAX + 1):
            # the default top first (owner ruling 2026-09-14); when the content
            # does not fit under it the top may rise, no higher than the floor
            # read off reference page 24, by just what the content needs.
            # A table with an AXIS header never rises (owner ruling 2026-09-15):
            # the axis is the first body element right under the title, so a
            # raised top would push it into the title; the size drops instead
            pl, avail_h = plan_at(size, top_default)
            top_at = top_default
            if not pl["fits"] and top_floor < top_default and not content_table.get("axis"):
                short = max(0, pl["need"] - avail_h)
                top_at = max(top_floor, top_default - short)
                pl, avail_h = plan_at(size, top_at)
                if not pl["fits"] and top_at > top_floor:
                    top_at = top_floor
                    pl, avail_h = plan_at(size, top_at)
            table_plans[size] = (pl, avail_h, top_at)

    rs_cfg = mapping_doc["layouts"][layout].get("row_stack")
    stack_keys = set()
    stack_geo = None
    if rs_cfg:
        # profile rows (owner ruling 2026-09-14): the template boxes are not
        # the limit, the stack is - rows grow with their content and the
        # stack must end above the footnote, exactly as build_page lays it
        geo = _template_geometry(REPO / "brand/dwdg" / mapping_doc["layouts"][layout]["template_file"])
        first = els[rs_cfg["rows"][0][0]]["shape_name"]
        fn_el = next((e for e in els.values() if isinstance(e, dict) and e.get("role") in ("sources_and_notes", "footnote")), None)
        top0 = geometry.get(first, {}).get("top", geo[first][1])
        fn_top = geo[fn_el["shape_name"]][1] if fn_el and fn_el.get("shape_name") in geo else 6549877
        # the stack's limit is the one build_page enforces (owner ruling
        # 2026-09-15: the footer rule minus the bottom margin); until
        # 2026-09-16 the plan measured against the footnote top minus the
        # gap, 386100 EMU lower, so a size the plan accepted could be refused
        # at build (skanska trim at 14pt)
        _rule_y = _footer_rule_y(REPO / "brand/dwdg" / mapping_doc["layouts"][layout]["template_file"], geo, els)
        _limit_y = _rule_y - int((mapping_doc.get("standalone_geometry") or {}).get("bottom_margin_emu", 455011)) if _rule_y else fn_top - int(rs_cfg.get("gap_emu", 165600))
        stack_geo = {"top": top0, "limit": _limit_y,
                     "gap": int(rs_cfg.get("gap_emu", 165600)), "inset": int(rs_cfg.get("inset_emu", 178500)),
                     "headroom": int(rs_cfg.get("headroom_lines", 1)), "font_pt": float(rs_cfg.get("font_pt", 12))}
        for pair in rs_cfg["rows"]:
            stack_keys |= set(pair)

    # ---- whitespace, page level (owner ruling 2026-09-15): the denominator
    # is the body band of the page - title box bottom to the footer rule -
    # on every layout; the numerator is what the body elements occupy
    # (text as lines x pitch, a table as its content rows, a chart as its
    # frame) plus the necessary spacing between consecutive elements of one
    # column; parallel columns count once, through the tallest. Space
    # outside the elements (the gap under the title, the run-out under the
    # last element, slack inside a box) is whitespace.
    tgeo_all = _template_geometry(REPO / "brand/dwdg" / mapping_doc["layouts"][layout]["template_file"])
    footer_line = _footer_rule_y(REPO / "brand/dwdg" / mapping_doc["layouts"][layout]["template_file"], tgeo_all, els)
    _tshape = getattr(title_el, "shape_name", "slot_title")
    _tb = tgeo_all[_tshape][1] + tgeo_all[_tshape][3] if _tshape in tgeo_all else 981074
    page_band = max(1, footer_line - _tb)
    shifted = {n: (g[0], geometry.get(n, {}).get("top", g[1]), geometry.get(n, {}).get("width", g[2]), g[3]) for n, g in tgeo_all.items()}
    slot_of_shape = {e.get("shape_name"): k for k, e in els.items() if isinstance(e, dict) and e.get("shape_name")}
    # chars per line from the slot's own text width (owner order 2026-09-16):
    # the shape's width as the page will have it (standalone geometry
    # included) minus the template's text insets; a parameterised column
    # count takes the column width of the params block
    from engine.text_metrics import cpl_for_width as _cpl_w, block_lines as _block_lines
    _insets = _template_text_insets(REPO / "brand/dwdg" / mapping_doc["layouts"][layout]["template_file"])
    _marl = _template_bullet_marl(REPO / "brand/dwdg" / mapping_doc["layouts"][layout]["template_file"])
    _spacing_all = _template_block_spacing(REPO / "brand/dwdg" / mapping_doc["layouts"][layout]["template_file"])
    _col_w_emu = None
    _col_pat = r"slot_col\d+_(body|head)$"
    if layout_params and (mapping_doc.get("params") or {}).get(layout, {}).get("kind") == "columns":
        from engine.layout_params import _column_width as _colw, _slot_prefix as _pre
        _col_w_emu = int(_colw(mapping_doc["params"][layout], layout_params["columns"]) * 914400)
        _col_pat = r"slot_%s\d+_(body|head)$" % re.escape(_pre(mapping_doc["params"][layout]))

    def _text_width(shape_name):
        if _col_w_emu and re.match(_col_pat, shape_name or ""):
            w = _col_w_emu
        else:
            src = shape_name
            if src not in shifted and src not in tgeo_all:
                # a shape cloned at build time (the fifth profile row) has
                # its source's width and insets
                src = next((c["from"] for c in (clone_shapes or []) if c.get("to") == shape_name), shape_name)
            w = shifted.get(src, tgeo_all.get(src, (0, 0, 0, 0)))[2]
            shape_name = src
        li, ri = _insets.get(shape_name, (91440, 91440))
        return max(0, w - li - ri)

    def _cpl(shape_name, size):
        return _cpl_w(_text_width(shape_name), size)

    def _lines(blocks, shape_name, size):
        """block lines at the shape's width. A paragraph loses its indent from
        the width: the template's own marL where the shape's paragraph carries
        one (the rail 171450, a chart_over_cards card body 399600 - read, not
        assumed), else 171450 for a bullet block and nothing for plain body;
        a second-level bullet sits one 228600 EMU tab further in (400050 on
        the rail, as before)."""
        w = _text_width(shape_name)
        tmpl = _marl.get(shape_name)
        total = 0
        for b in blocks:
            bullet = b.get("style") in ("bullet", "check", "cross")
            ind = 0
            if tmpl is not None:
                ind = tmpl + (228600 if int(b.get("level") or 0) >= 1 else 0)
            elif bullet:
                ind = 400050 if int(b.get("level") or 0) >= 1 else 171450
            total += _block_lines([b], _cpl_w(max(0, w - ind), size))
        return total
    # a slot may declare the size its template spacing was set for; below
    # that size the spacing scales with the text (owner order 2026-10-06)
    _spacing_ref = {e.shape_name: float(e.spacing_ref_pt)
                    for e in eff.elements.values()
                    if getattr(e, "spacing_ref_pt", None) and getattr(e, "shape_name", None)}

    def _spacing(blocks, shape_name, size=None):
        """EMU of paragraph spacing the template adds to these blocks."""
        per = _spacing_all.get(shape_name)
        if not per:
            src = next((c["from"] for c in (clone_shapes or []) if c.get("to") == shape_name), None)
            per = _spacing_all.get(src) if src else None
        if not per:
            return 0
        default = per.get("body", 0)
        total = sum(per.get(b.get("style") or "body", default) for b in blocks)
        ref = _spacing_ref.get(shape_name)
        if ref and size:
            total = int(total * float(size) / ref)
        return total

    footer_shapes = {e.get("shape_name") for e in els.values() if isinstance(e, dict) and e.get("role") in ("sources_and_notes", "footnote")}
    removed = {(r.get("shape_name") if isinstance(r, dict) else r) for r in ((mapping_doc["layouts"][layout].get("manual") or {}).get("remove_on_build") or [])}
    element_names = [n for n in shifted if (n.startswith("slot_") or n.startswith("Chart ")) and n != _tshape
                     and n not in footer_shapes and n not in removed and n not in stack_keys_shapes(els, rs_cfg)
                     and (not n.startswith("slot_") or slot_of_shape.get(n) in slots or n.startswith("Chart "))]

    def _columns(names):
        """group shapes into vertical columns by x overlap; a shape spanning
        most of the content width joins every column"""
        cols = []
        wide = [n for n in names if shifted[n][2] > 0.6 * 11125200]
        for n in sorted([x for x in names if x not in wide], key=lambda x: shifted[x][0]):
            l, w = shifted[n][0], shifted[n][2]
            for col in cols:
                cl, cw = col["l"], col["w"]
                ov = min(l + w, cl + cw) - max(l, cl)
                if ov > 0.5 * min(w, cw):
                    col["names"].append(n); col["l"], col["w"] = min(l, cl), max(l + w, cl + cw) - min(l, cl)
                    break
            else:
                cols.append({"l": l, "w": w, "names": [n]})
        for col in cols:
            col["names"] += wide
        return cols or [{"l": 0, "w": 0, "names": list(wide)}]

    def _text_height(name, size):
        key = slot_of_shape.get(name)
        el = eff.elements.get(key) if key else None
        val = slots.get(key)
        if el is None or not val:
            return 0
        blocks = _measured_blocks(val)
        in_band = key in content_keys and content_pt_applies(el)
        pt = float(size) if in_band else float(template_sizes.get(name) or 14.0)
        return _lines(blocks, name, pt) * _le(pt)

    def content_pt_applies(el):
        return not getattr(el, "font_size", None) and not getattr(el, "font_sizes", None)

    def page_used(size, table_need=None, stack_h=None):
        """the tallest column's occupied height at this size"""
        if table_need is not None:
            return table_need
        cols = _columns(element_names)
        best = 0
        for col in cols:
            items = []
            for n in col["names"]:
                l, t, w, h = shifted[n]
                if n.startswith("Chart "):
                    items.append((t, h, h))
                else:
                    items.append((t, h, _text_height(n, size)))
            if stack_h is not None and stack_geo and col is cols[0]:
                items.append((stack_geo["top"], stack_h, stack_h))
            items.sort()
            total, prev_bottom = 0, None
            for t, h, content in items:
                if prev_bottom is not None and t > prev_bottom:
                    total += t - prev_bottom  # necessary spacing between consecutive elements
                total += content
                prev_bottom = max(prev_bottom or 0, t + h) if content else prev_bottom
            best = max(best, total)
        return best

    GROW_ROLES = ("column_body", "insights_body", "deliverable_outline", "priorities_sidebar")
    # top + bottom text insets of a growing body box, read off the template
    # (2026-09-17): the rail and column bodies ship 45700 each, a
    # chart_over_cards card body ships 0; the OOXML default 45720 each when
    # a box sets none. Until this round one constant (91400) stood for all.
    _vins_all = _template_text_vinsets(REPO / "brand/dwdg" / mapping_doc["layouts"][layout]["template_file"])

    def _vins(shape_name):
        t_, b_ = _vins_all.get(shape_name, (45720, 45720))
        return t_ + b_
    body_limit = footer_line - int((mapping_doc.get("standalone_geometry") or {}).get("bottom_margin_emu", 455011))
    grow_keys = {key for key, el, _, _ in body if getattr(el, "role", None) in GROW_ROLES and key not in stack_keys}

    def grow_heights(size):
        """content height per growing slot at this size; a row of columns
        (one role) takes the tallest"""
        out = {}
        for key, el, blocks, base in body:
            if key not in grow_keys:
                continue
            out[key] = _lines(blocks, el.shape_name, size) * _le(size) + _vins(el.shape_name) + _spacing(blocks, el.shape_name, size)
        for key in list(out):
            role = getattr(eff.elements[key], "role", None)
            same = [out[k] for k in out if getattr(eff.elements[k], "role", None) == role]
            out[key] = max(same) if role == "column_body" else out[key]
        return out

    def measure(size):
        """(fits, used_emu, avail_emu, overflow lines) at one size."""
        used = avail = 0
        over_lines = []
        stack_h = None
        if stack_geo:
            rows_used = []
            for pair in rs_cfg["rows"]:
                if not any(k in slots and slots[k] for k in pair):
                    continue  # a row the page does not use (removed on build)
                lines = 1
                for k in pair:
                    el = eff.elements.get(k)
                    val = slots.get(k)
                    if el is None or not val:
                        continue
                    lines = max(lines, _block_lines(_measured_blocks(val), _cpl(el.get("shape_name") if isinstance(el, dict) else el.shape_name, size)))
                rows_used.append((pair, lines))
            stack = sum((ln + stack_geo["headroom"]) * _le(size) + stack_geo["inset"] for _, ln in rows_used) \
                + stack_geo["gap"] * max(0, len(rows_used) - 1)
            band = stack_geo["limit"] - stack_geo["top"]
            stack_h = stack
            if stack > band:
                over_lines.append("the %d row(s) need %d EMU at %dpt as a stack (label or body lines: %s), the band above the footnote holds %d"
                                  % (len(rows_used), stack, size, ", ".join("%s %d" % (p_[1], ln) for p_, ln in rows_used), band))
        for key, el, blocks, base in body:
            if key in stack_keys:
                continue  # measured as part of the stack above
            lines = _lines(blocks, el.shape_name, size)
            if key in grow_keys:
                # owner ruling 2026-09-15: the box grows with the content; the
                # limit is the body area (footer rule minus the margin)
                top_here = shifted.get(el.shape_name, (0, 0, 0, 0))[1]
                # the template's own paragraph spacing comes off the room
                # before the pitch model counts lines (2026-09-17)
                cap = max(1, int((body_limit - top_here - _vins(el.shape_name) - _spacing(blocks, el.shape_name, size)) // _le(size)))
                where = "the body area holds"
            else:
                cap = max(1, int(el.max_lines * base / size))
                where = "the box holds"
            if lines > cap:
                over_lines.append("slot %r needs %d line(s) at %dpt, %s %d" % (key, lines, size, where, cap))
        table_need = None
        if content_table:
            pl, avail_h, top_at = table_plans[size]
            table_need = pl["need"]
            if content_table.get("highlight_col"):
                table_need += _le(size) + 2 * _cm  # the tag above the framed column is part of the table element
            table_need += int(pl.get("axis_h") or 0)  # the axis header stands above the table
            if not pl["fits"]:
                _why = pl["tallest"][:3] + [t for t in pl["tallest"][3:]
                                        if "minimum column width" in t or "aside needs" in t or "is never split" in t]
                over_lines.append("the table needs %d EMU at %dpt, the region holds %d %s (rows set by: %s)"
                                  % (pl["need"], size, avail_h - int(pl.get("axis_h") or 0) - int(pl.get("growth_allowance") or 0),
                                     "under the axis header, whose top stays 455011 under the title" if content_table.get("axis")
                                     else "with its top raised to the floor", "; ".join(_why)))
        used = page_used(size, table_need=table_need, stack_h=stack_h)
        avail = page_band
        return (not over_lines), used, avail, over_lines

    if body or content_table:
        content_pt, size_note, refusal, thin_hint = choose_content_size(measure)
        if refusal:
            # a forced layout is never swapped for a different one: it shrank
            # to 11pt and still does not hold, so the page is refused with the
            # sentence that says which page of which series (owner 2026-09-22)
            raise IntentError(("%s does not fit the series layout %s: %s" % (force_note, layout, refusal))
                              if force_note else refusal)
        supplied.append(size_note)
        if thin_hint:
            supplied.append(thin_hint)
        for key, h in grow_heights(int(content_pt)).items():
            el = eff.elements[key]
            geometry.setdefault(el.shape_name, {})["height"] = int(h)
        if grow_keys:
            supplied.append("body heights follow the content: %s" % ", ".join(
                "%s %d" % (eff.elements[k].shape_name, geometry[eff.elements[k].shape_name]["height"]) for k in sorted(grow_keys)))
        if content_table:
            _, _, top_at = table_plans[int(content_pt)]
            if top_at != top_default:
                content_table["top_emu"] = int(top_at)
                supplied.append("table top raised by %d EMU (from the default %d to %d; the floor is %d, the header top of reference page 24)"
                                % (top_default - top_at, top_default, top_at, top_floor))
    for key, val in slots.items():
        el = eff.elements.get(key)
        if el is None or getattr(el, "kind", "") != "text" or key == "footnote":
            continue
        if content_pt and any(k == key for k, _, _, _ in body):
            continue  # fitted above at the chosen size
        try:
            blocks = _blocks_from_value(val)
            blocks = [dict(b, text=TOKEN.sub("00000", b.get("text") or "")) for b in blocks]
            warns = check_capacity(key, el, blocks)
        except RenderError as exc:
            warns = [str(exc)]
        over += warns
    if over:
        raise IntentError("the copy does not fit %s%s:\n- %s\nShorten the copy (short bullets fit better than a paragraph), split the page in two, "
                          "or choose a layout with more room."
                          % (layout, " at %d columns" % layout_params["columns"] if layout_params else "",
                             "\n- ".join(over)))

    # a row the page does not use is REMOVED; asking for its geometry too
    # made the text pass die on the write-back read (2026-09-17, the two and
    # three row profile pages). The remove list wins.
    if remove_shapes and geometry:
        _gone = set(remove_shapes)
        _dropped = sorted(k for k in geometry if k in _gone)
        geometry = {k: v for k, v in geometry.items() if k not in _gone}
        if _dropped:
            supplied.append("geometry dropped for the removed row(s): %s" % ", ".join(_dropped))

    spec = {
        "layout": layout, "argument_shape": intent["argument_shape"], "layout_reason": reason,
        **({"layout_params": layout_params} if layout_params else {}),
        **({"content_pt": content_pt, "content_slots": content_keys} if content_pt else {}),
        **({"content_table": content_table} if content_table else {}),
        **({"shape_fills": shape_fills} if shape_fills else {}),
        **({"chart_labels": chart_labels} if chart_labels else {}),
        **({"geometry": geometry} if geometry else {}),
        **({"footer_rule_emu": int(footer_line), "bottom_margin_emu": int((mapping_doc.get("standalone_geometry") or {}).get("bottom_margin_emu", 455011))} if rs_cfg else {}),
        **({"remove_shapes": remove_shapes} if remove_shapes else {}),
        **({"clone_shapes": clone_shapes} if clone_shapes else {}),
        **({"shift_shapes": shift_shapes} if shift_shapes else {}),
        **({"verbatim": verbatim} if verbatim else {}),
        **({"numbered_notes": [n["text"] for n in _notes]} if _notes else {}),
        **({"series_strip": dict(series_strip,
                                 band=dict(mapping_doc["layouts"][layout]["series_strip"]))}
           if series_strip and (mapping_doc["layouts"][layout].get("series_strip")) else {}),
        "genre": "proposal", "audience": "client",
        "claims": [c["id"] for c in claims],
        # a cover has no thesis: the footnote gate then reports instead of
        # blocking (a structural page cites nothing by design)
        **({"thesis": refs(intent["conclusion"])} if cover_unit is None else {}),
        "title": refs(intent["conclusion"]),
        "slots": slots, "footnote": "auto",
    }
    spec_path = out_dir / "spec.yaml"
    spec_path.write_text(yaml.safe_dump(spec, sort_keys=False, allow_unicode=True, width=88), encoding="utf-8")
    return {"spec": spec_path, "claims_dir": cdir, "layout": layout, "layout_reason": reason,
            "section": intent.get("section"), "series": intent.get("series"),
            "content_pt": content_pt, "kind": "cover" if cover_unit is not None else "page",
            "candidates": cands, "ids": ids, "supplied": supplied, "ignored": ignored,
            "content_size": size_note, "page": intent.get("page", "page"), "tiers": tiers_report}


def generate_in_deck(source, out_dir, context=None, series_strip=None):
    """generate() with the deck's two layout rules applied (owner order
    2026-09-22). Continuing with one layout is a statement when the pages are
    a set and laziness when they are not, so the two cases are separated:

      a page with a `series` name takes the layout the FIRST page of that
      series took, whatever it would have chosen on its own. It shrinks
      14 -> 11pt like any page; it is never swapped for another layout.

      a page with no series name, whose natural choice is the layout the
      PREVIOUS SLIDE used, takes another candidate instead - but only one
      that holds the page at the SAME content size. A candidate that would
      need a smaller size loses: variety never costs the page a font size.

    context comes from live_deck.layout_context (None on the standalone path,
    where there is no previous slide): prev_no / prev_layout, and for a
    series, series_layout / series_no / series_count.

    Returns generate()'s dict plus layout_note (the sentence render_page
    prints, or None) and layout_alternatives (candidates that also hold the
    page, which the note offers).
    """
    import shutil as _sh
    import tempfile as _tf
    ctx = dict(context or {})
    intent = load_intent(source)
    name = intent.get("series")

    def _trial(layout):
        """(gen dict, None) for a layout that holds this page, else (None, refusal)."""
        d = Path(_tf.mkdtemp(prefix="layout_trial_"))
        try:
            return generate(source, d, force_layout=layout), None
        except IntentError as exc:
            return None, str(exc)
        finally:
            _sh.rmtree(d, ignore_errors=True)

    if name and ctx.get("series_layout"):
        pos = int(ctx.get("series_pos") or (int(ctx.get("series_count") or 0) + 1))
        if intent.get("layout") and intent["layout"] != ctx["series_layout"]:
            raise IntentError("page %d in series %r names layout %r, but the first page of the series (slide %s) is %s. "
                              "A series keeps one layout: drop the layout field to follow the series, or drop the series "
                              "name to let this page stand on its own."
                              % (pos, name, intent["layout"], ctx.get("series_no"), ctx["series_layout"]))
        gen = generate(source, out_dir, force_layout=ctx["series_layout"],
                       force_note="page %d in series %r" % (pos, name),
                       force_reason="page %d in series %r keeps the layout of the first page in the series (slide %s)"
                                    % (pos, name, ctx.get("series_no")),
                       series_strip=series_strip)
        gen["layout_note"] = ("same layout as slide %s (series %r)" % (ctx["series_no"], name)) if ctx.get("series_no") else None
        gen["layout_alternatives"] = []
        return gen

    prev_layout, prev_no = ctx.get("prev_layout"), ctx.get("prev_no")
    if not prev_layout:
        # first page of the deck, or the slide before it was added by hand:
        # nothing to vary from and nothing to report
        gen = generate(source, out_dir, series_strip=series_strip)
        gen["layout_note"] = None
        gen["layout_alternatives"] = []
        return gen

    if intent.get("layout"):
        # the consultant named the layout: a human ruling is never varied away
        gen = generate(source, out_dir, series_strip=series_strip)
        gen["layout_note"] = ("same layout as slide %s (named in the page_intent)" % prev_no) if gen["layout"] == prev_layout \
            else "layout %s; slide %s used %s" % (gen["layout"], prev_no, prev_layout)
        gen["layout_alternatives"] = []
        return gen

    natural, refusal = _trial(None)
    if natural is None:
        generate(source, out_dir, series_strip=series_strip)  # raises the same refusal, in the caller's own terms
        raise IntentError(refusal)
    if natural["layout"] != prev_layout:
        gen = generate(source, out_dir, series_strip=series_strip)
        gen["layout_note"] = "layout %s; slide %s used %s" % (gen["layout"], prev_no, prev_layout)
        gen["layout_alternatives"] = []
        return gen

    # the natural choice repeats the previous slide: look for an equal one
    others = [c for c in fitting_layouts(intent, _deck_type_of(intent), _mapping_doc())
              if c != natural["layout"]]
    holds, equal = [], []
    for c in others:
        alt, _why = _trial(c)
        if alt is None:
            continue
        holds.append(c)
        if (alt.get("content_pt") or 0) >= (natural.get("content_pt") or 0):
            equal.append(c)
    if equal:
        pick = equal[0]
        gen = generate(source, out_dir, series_strip=series_strip, force_layout=pick,
                       force_reason="varied from slide %s, which used %s; %s holds this page at the same content size (%spt)"
                                    % (prev_no, prev_layout, pick, int(natural.get("content_pt") or 0)))
        gen["layout_note"] = "layout %s; slide %s used %s" % (pick, prev_no, prev_layout)
        gen["layout_alternatives"] = [c for c in holds if c != pick]
        return gen
    gen = generate(source, out_dir, series_strip=series_strip)
    rest = [c for c in holds if c != gen["layout"]]
    gen["layout_note"] = ("same layout as slide %s; %s also fit%s, tell me if you want one"
                          % (prev_no, " and ".join(rest), "s" if len(rest) == 1 else "")) if rest \
        else "same layout as slide %s" % prev_no
    gen["layout_alternatives"] = rest
    return gen


def _mapping_doc():
    return yaml.safe_load((REPO / "brand/dwdg/mapping.yaml").read_text(encoding="utf-8"))


def _deck_type_of(intent):
    """The deck type generate() uses for this page_intent - the same call, so
    the candidate set the variety rule reads is the one generate() chose from."""
    from engine.storyline import load_deck_type
    return load_deck_type(intent.get("deck_type", "rfp_response"), str(REPO / "config/deck_types.yaml"))


def _template_run_sizes(template_path, uniform=False):
    """shape name -> the explicit run size the template ships (the size its
    mapping capacities were measured at); missing when inherited. With
    uniform=True a shape is listed only when every run carries that one
    explicit size (a mixed or inherited shape is left out)."""
    try:
        from pptx import Presentation
        prs = Presentation(str(template_path))
    except Exception:  # noqa: BLE001 - a missing template is reported downstream
        return {}
    out = {}
    for sh in prs.slides[0].shapes:
        if not getattr(sh, "has_text_frame", False):
            continue
        sizes = [float(run.font.size.pt) if run.font.size else None
                 for para in sh.text_frame.paragraphs for run in para.runs]
        explicit = [x for x in sizes if x is not None]
        if not explicit:
            continue
        if uniform and (len(explicit) != len(sizes) or len(set(explicit)) != 1):
            continue
        out[sh.name] = explicit[0]
    return out


def unit_names():
    """Unit value -> full name for the chart header's unit line (config/unit_names.yaml)."""
    try:
        return {str(k): str(v) for k, v in (yaml.safe_load((REPO / "config/unit_names.yaml").read_text(encoding="utf-8")) or {}).items()}
    except FileNotFoundError:
        return {}


def _fmt_num(v):
    v = float(v)
    return ("%d" % round(v)) if v.is_integer() else ("%.2f" % v).rstrip("0").rstrip(".")


def order_series_columns(u):
    """Owner ruling 2026-09-15: a category axis (write_spec.series_shape says
    category_levels) prints its columns by value, largest first - a stacked
    column by the column total; `order: asc | as_given` changes that; a time
    axis (time_series / two_point) keeps time order. Returns (columns, rows,
    note)."""
    from types import SimpleNamespace
    from engine.write_spec import series_shape
    cols = list(u["columns"]); rows = {str(k): list(v) for k, v in (u.get("rows") or {}).items()}
    shape = series_shape(SimpleNamespace(columns=cols))
    order = str(u.get("order") or "desc")
    if shape != "category_levels":
        return cols, rows, "chart columns as given (%s: a time axis is never sorted)" % shape.replace("_", " ")
    if order == "as_given":
        return cols, rows, "chart columns as given (order: as_given)"
    totals = [sum(float(v[i] or 0) for v in rows.values() if i < len(v)) for i in range(len(cols))]
    idx = sorted(range(len(cols)), key=lambda i: totals[i], reverse=(order == "desc"))
    if idx == list(range(len(cols))):
        return cols, rows, "chart columns by value, %s (category axis; the given order already was)" % ("largest first" if order == "desc" else "smallest first")
    new_cols = [cols[i] for i in idx]
    new_rows = {k: [v[i] if i < len(v) else None for i in idx] for k, v in rows.items()}
    return new_cols, new_rows, "chart columns by value, %s (category axis): %s" % ("largest first" if order == "desc" else "smallest first", ", ".join(str(c) for c in new_cols))


def stack_keys_shapes(els, rs_cfg):
    """shape names of the row-stack slots (measured as one stack, not as boxes)"""
    if not rs_cfg:
        return set()
    return {els[k]["shape_name"] for pair in rs_cfg["rows"] for k in pair if k in els and isinstance(els[k], dict)}


def _footer_rule_y(template_path, geo, els):
    """the footer rule's y on the page's layout (the horizontal line above
    the sources line: 6453188 EMU on every DWDG layout, read from the
    layout shapes); the footnote top when the layout has no such line."""
    try:
        from pptx import Presentation
        prs = Presentation(str(template_path))
        lay = prs.slides[0].slide_layout
        lines = [sh.top for sh in lay.shapes if sh.top is not None and 6000000 < sh.top < 6700000
                 and (sh.height or 0) < 100000 and (sh.width or 0) > 5000000]
        if lines:
            return min(lines)
    except Exception:  # noqa: BLE001 - fall back to the footnote
        pass
    fn = next((e.get("shape_name") for e in els.values() if isinstance(e, dict) and e.get("role") in ("sources_and_notes", "footnote")), None)
    return geo[fn][1] if fn in geo else 6453188


def _template_block_spacing(template_path):
    """shape name -> {style: EMU of spcBef + spcAft} on the paragraph that
    serves as that style's prototype in the text pass.

    The line model counts line pitch only. A template whose body paragraphs
    carry space AFTER them (main_with_sidebar's main body: 12 pt after every
    body paragraph, 2 pt after a head) needs that space counted too, or the
    page is judged to fit and renders past the footer rule (2026-09-17).
    Only spcPts (an absolute size) is read; a percentage spacing would scale
    with the line and is left to the pitch model.
    """
    try:
        from pptx import Presentation

        from engine.postprocess import StylePalette
    except Exception:  # noqa: BLE001 - a missing template is reported downstream
        return {}
    A = "{http://schemas.openxmlformats.org/drawingml/2006/main}"
    try:
        prs = Presentation(str(template_path))
    except Exception:  # noqa: BLE001
        return {}
    out = {}
    for sh in prs.slides[0].shapes:
        if not (getattr(sh, "has_text_frame", False) and sh.has_text_frame):
            continue
        try:
            palette = StylePalette(sh.text_frame._txBody)
        except Exception:  # noqa: BLE001 - an unreadable shape contributes nothing
            continue
        per = {}
        for style, para in palette.paragraphs.items():
            ppr = para.find(A + "pPr")
            emu = 0
            if ppr is not None:
                for tag in ("spcBef", "spcAft"):
                    el = ppr.find(A + tag)
                    if el is not None and len(el) and el[0].tag == A + "spcPts" and el[0].get("val"):
                        emu += int(el[0].get("val")) * 12700 // 100
            per[style] = emu
        if any(per.values()):
            out[sh.name] = per
    return out


def _template_bullet_marl(template_path):
    """shape name -> marL (EMU) of the first paragraph on the template that
    sets one; shapes whose paragraphs set no marL are absent."""
    try:
        from pptx import Presentation
        prs = Presentation(str(template_path))
    except Exception:  # noqa: BLE001 - a missing template is reported downstream
        return {}
    out = {}
    for sh in prs.slides[0].shapes:
        if getattr(sh, "has_text_frame", False) and sh.has_text_frame:
            for para in sh.text_frame.paragraphs:
                ppr = para._p.pPr
                if ppr is not None and ppr.get("marL") is not None:
                    out[sh.name] = int(ppr.get("marL"))
                    break
    return out


def _template_text_vinsets(template_path):
    """shape name -> (top inset, bottom inset) in EMU of the text frame as the
    template ships it (the OOXML default 45720 when unset)."""
    try:
        from pptx import Presentation
        prs = Presentation(str(template_path))
    except Exception:  # noqa: BLE001 - a missing template is reported downstream
        return {}
    out = {}
    for sh in prs.slides[0].shapes:
        if getattr(sh, "has_text_frame", False) and sh.has_text_frame:
            tf = sh.text_frame
            out[sh.name] = (int(tf.margin_top if tf.margin_top is not None else 45720),
                            int(tf.margin_bottom if tf.margin_bottom is not None else 45720))
    return out


def _template_text_insets(template_path):
    """shape name -> (left inset, right inset) in EMU of the text frame as the
    template ships it (the OOXML default 91440 when unset)."""
    try:
        from pptx import Presentation
        prs = Presentation(str(template_path))
    except Exception:  # noqa: BLE001 - a missing template is reported downstream
        return {}
    out = {}
    for sh in prs.slides[0].shapes:
        if getattr(sh, "has_text_frame", False) and sh.has_text_frame:
            tf = sh.text_frame
            out[sh.name] = (int(tf.margin_left if tf.margin_left is not None else 91440),
                            int(tf.margin_right if tf.margin_right is not None else 91440))
    return out


def _template_shapes(template_path):
    """[(name, left, top, width, height, kind)] for slide 1, IN ORDER and
    WITHOUT collapsing duplicate names - the three hairlines of
    headed_columns are all called "Straight Connector 56", so the name-keyed
    _template_geometry can only ever see one of them."""
    try:
        from pptx import Presentation
        prs = Presentation(str(template_path))
    except Exception:  # noqa: BLE001 - a missing template is reported downstream
        return []
    out = []
    for sh in prs.slides[0].shapes:
        if sh.top is None or sh.height is None:
            continue
        out.append((sh.name, int(sh.left), int(sh.top), int(sh.width), int(sh.height),
                    str(sh.shape_type).split(" (")[0]))
    return out


DECO_TOL = 9525  # one screen pixel at 96 dpi: the hairline is 1 EMU wider than its body slot


def body_decorations(shapes, moved, skip=()):
    """The template shapes that are PART OF a text block and must travel with
    it when the body moves (owner order 2026-09-22).

    The page moves its text slots and nothing else, so on headed_columns the
    green check groups and the hairlines under the column heads stayed at
    their template height while the columns rose 798892 EMU: 44 of the 78
    headed_columns pages built so far have them in the wrong place.

    Belonging is decided by geometry, never by a shape name (the names in the
    master are "Group 57" and "Straight Connector 56", three shapes each,
    and a brand edit can rename them at any time). A shape travels when all
    four hold:

      it is not a text slot, not skipped furniture (title, footnote, slide
      number, anything the layout removes on build), and not a chart or the
      think-cell data object;
      it fits HORIZONTALLY inside one of the slots that is moving, which is
      what "belongs to that column" means on a page laid out in columns;
      it sits VERTICALLY inside the band those slots occupy;
      no chart on the page shares its horizontal span - the labels think-cell
      draws beside its own frame sit up to 843000 EMU outside it, and they
      belong to the chart, which never moves (the fill renames the frame, so
      its position cannot be addressed by template name at all).

    moved: {slot name: (left, top, width, height)} for the slots being moved.
    Returns [(name, left, top, width, height)] in template order.
    """
    if not moved:
        return []
    charts = [s for s in shapes if s[5].startswith("CHART")]
    top_min = min(v[1] for v in moved.values())
    bot_max = max(v[1] + v[3] for v in moved.values())
    out = []
    for name, l, t, w, h, kind in shapes:
        if name in moved or name.startswith("slot_") or name in skip:
            continue
        if kind.startswith("CHART") or kind.startswith("EMBEDDED"):
            continue
        if not (top_min - DECO_TOL <= t and t + h <= bot_max + DECO_TOL):
            continue
        if not any(sl - DECO_TOL <= l and l + w <= sl + sw + DECO_TOL for sl, _st, sw, _sh in moved.values()):
            continue
        if any(cl < l + w and l < cl + cw for _cn, cl, _ct, cw, _ch, _ck in charts):
            continue
        out.append((name, l, t, w, h))
    return out


def _template_geometry(template_path):
    """shape name -> (left, top, width, height) in EMU as the template ships them."""
    try:
        from pptx import Presentation
        prs = Presentation(str(template_path))
    except Exception:  # noqa: BLE001 - a missing template is reported downstream
        return {}
    return {sh.name: (int(sh.left), int(sh.top), int(sh.width), int(sh.height)) for sh in prs.slides[0].shapes
            if sh.top is not None and sh.height is not None}


if __name__ == "__main__":
    if len(sys.argv) == 2 and sys.argv[1] == "--capability":
        m = yaml.safe_load((REPO / "brand/dwdg/mapping.yaml").read_text(encoding="utf-8"))
        for name, c in sorted(layout_capability(m).items()):
            print("%-30s %-9s roles=%s%s" % (name, "OK" if c["supported"] else "missing", ", ".join(dict.fromkeys(c["text_roles"])),
                                             "" if c["supported"] else "  -> needs: " + ", ".join(c["missing"])))
        sys.exit(0)
    if len(sys.argv) != 3:
        sys.exit("usage: page_intent.py <page_intent.yaml> <out_dir>  |  page_intent.py --capability")
    r = generate(sys.argv[1], sys.argv[2])
    print("spec:", r["spec"], "| layout:", r["layout"], "| ids:", r["ids"])
    print("reason:", r["layout_reason"])
