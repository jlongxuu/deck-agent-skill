"""Slot content for B-class pages (CH4 design s4.3).

deck_types.yaml declares WHERE a B page's content comes from (fixed /
brief / draft / derived / tc_manual); this module implements the
layout-specific mapping for the sources that fill slots without a model:

  brief     verbatim fields from brief.yaml into named slots
  derived   structural pages (toc, dividers): nothing to fill - the
            agenda body is tc-managed and its slot_title is a tc field
            (revision_01 s25), so the page is a plain template copy;
            chapter NAMING is the listed tc-UI human step
  tc_manual gantt: the title is an ordinary text shape and takes a
            fixed heading; activities/dates are the tc-UI human step

`draft` content comes from the b_drafter role (build_deck owns that
call); `fixed` pages are template copies with no slots touched.

Every builder returns {slot_name: text} - the postprocess block form is
assembled by the caller. Numbers in these strings must satisfy
number-without-brief (engine/b_gates.py); the builders only move brief
values, so that holds by construction.
"""

from typing import Dict


def _member_lines(member) -> str:
    if isinstance(member, dict):
        return "\n".join(str(v) for v in (member.get("name"),
                                          member.get("role")) if v)
    return str(member)


def cover_title(brief, item=None) -> Dict[str, str]:
    return {
        "title": brief.get("title") or brief.get("goal", ""),
        "subtitle": "Proposal for %s" % brief.get("client", ""),
        "date": str(brief.get("date", "")),
    }


def person_grid(brief, item=None) -> Dict[str, str]:
    slots = {"title": "The team", "rail_head": "Network experts"}
    for i, member in enumerate((brief.get("team") or [])[:8], 1):
        slots["p%d_text" % i] = _member_lines(member)
    # unfilled cards and expert rows are BLANKED, not left alone: the
    # template exemplar carries real people from another engagement
    # (rehearsal finding 2026-08-31), and fixture names must never ride
    # into a deliverable
    for i in range(len((brief.get("team") or [])[:8]) + 1, 9):
        slots["p%d_text" % i] = ""
    for i in range(1, 9):
        slots["x%d_text" % i] = ""
    return slots


def bio_profile(brief, item=None) -> Dict[str, str]:
    name = item.get("name") if isinstance(item, dict) else str(item)
    role = item.get("role", "") if isinstance(item, dict) else ""
    return {
        "title": "%s, %s" % (name, role) if role else str(name),
        "name_link": str(name),
    }


def gantt_timeline(brief, item=None) -> Dict[str, str]:
    return {"title": "Work plan"}


BUILDERS = {
    ("cover_title", "brief"): cover_title,
    ("person_grid", "brief"): person_grid,
    ("bio_profile", "brief"): bio_profile,
    ("gantt_timeline", "tc_manual"): gantt_timeline,
}


def build_slots(layout: str, content: str, brief: dict, item=None):
    """Slots for a non-draft B page, or None when the page is a plain
    template copy (fixed / derived)."""
    if content in ("fixed", "derived"):
        return None
    fn = BUILDERS.get((layout, content))
    if fn is None:
        raise KeyError("no B-content builder for layout=%r content=%r - "
                       "add one to engine/b_content.py" % (layout, content))
    return fn(brief, item)
