"""Deck settings (owner order 2026-09-17).

Every deck carries rules that are its own and not the house's: which sources
may not be cited, which pages were finished by hand and must not be replaced,
how the client wants the deliverable put together, how one file the consultant
supplied may be used. They used to be retyped into every prompt, so they were
lost the moment a different person opened the conversation.

They live with the deck: build/pp_io/<deck name>/deck_settings.yaml, beside
research/sources.yaml (engine/deck_paths derives both). Two of them are ENFORCED, because they are safety
rather than bookkeeping: a locked page refuses a replace, and a banned source
refuses save_source. The rest is text the agent reads and obeys.
"""
from pathlib import Path

import yaml

FIELDS = ("rules", "locked_pages", "banned_sources", "file_rules")


def settings_path_for_deck(deck_path):
    """build/pp_io/<deck name>/deck_settings.yaml (engine/deck_paths owns the
    derivation; the source store asks the same function)."""
    from engine.deck_paths import settings_path
    return settings_path(deck_path)


def active_settings_path():
    """The settings of the active deck (engine/live_deck state), or None when
    no deck is active."""
    from engine.deck_paths import active_deck_path
    deck = active_deck_path()
    return settings_path_for_deck(deck) if deck else None


def empty():
    return {"rules": [], "locked_pages": [], "banned_sources": [], "file_rules": []}


def load_settings(path):
    """The settings of one deck; a missing file is an empty set."""
    p = Path(path)
    out = empty()
    if not p.exists():
        return out
    raw = yaml.safe_load(p.read_text(encoding="utf-8")) or {}
    if not isinstance(raw, dict):
        raise ValueError("%s: expected a mapping with %s" % (p, ", ".join(FIELDS)))
    for k in FIELDS:
        v = raw.get(k) or []
        if not isinstance(v, list):
            raise ValueError("%s: %s must be a list" % (p, k))
        out[k] = [int(x) for x in v] if k == "locked_pages" else [str(x) for x in v]
    out["locked_pages"] = sorted(set(out["locked_pages"]))
    return out


def save_settings(path, settings):
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    body = {k: (sorted(set(settings.get(k) or [])) if k == "locked_pages" else list(settings.get(k) or []))
            for k in FIELDS}
    p.write_text(yaml.safe_dump(body, sort_keys=False, allow_unicode=True, width=100), encoding="utf-8")
    return p


def banned_match(banned, label=None, url=None, what=None):
    """The banned entry a source matches, or None. An entry matches when it
    appears in the label, the url or `what`, ignoring case: the list holds
    both names ("Benchmark Mineral Intelligence") and domains ("bnef.com").

    `what` is read as well as the label and the url (owner spec said label or
    url; measured 2026-09-17 that a three-word publication name lands in
    `what` while the label carries a two-word short form, so the ban would
    have passed a source it names)."""
    hay = " ".join(x for x in (str(label or ""), str(url or ""), str(what or "")) if x).lower()
    if not hay.strip():
        return None
    for entry in banned or []:
        e = str(entry).strip().lower()
        if e and e in hay:
            return str(entry)
    return None


def summary_line(settings):
    """One line for a tool return: how much this deck declares."""
    s = settings or empty()
    locked = s.get("locked_pages") or []
    return "deck settings: %d rule(s), %d locked page(s)%s, %d banned source(s), %d file rule(s)" % (
        len(s.get("rules") or []), len(locked),
        (" (%s)" % _ranges(locked)) if locked else "",
        len(s.get("banned_sources") or []), len(s.get("file_rules") or []))


def _ranges(nums):
    """[1,2,3,7] -> '1 to 3, 7'."""
    nums = sorted(set(int(n) for n in nums))
    out, start, prev = [], None, None
    for n in nums + [None]:
        if start is None:
            start = prev = n
            continue
        if n is not None and n == prev + 1:
            prev = n
            continue
        out.append(str(start) if start == prev else "%d to %d" % (start, prev))
        start = prev = n
    return ", ".join(out)


def render(settings, path=None):
    """The settings as the agent reads them."""
    s = settings or empty()
    lines = [summary_line(s) + ((" | %s" % path) if path else "")]
    if not any(s.get(k) for k in FIELDS):
        lines.append("  (nothing declared yet: update_deck_settings adds rules, locks pages, bans sources)")
        return lines
    if s.get("rules"):
        lines.append("rules (obey every one of them):")
        lines += ["  - %s" % r for r in s["rules"]]
    if s.get("locked_pages"):
        lines.append("locked pages (render_page with replace REFUSES these; they were finished by hand):")
        lines.append("  %s" % _ranges(s["locked_pages"]))
    if s.get("banned_sources"):
        lines.append("banned sources (save_source REFUSES a label or url that matches):")
        lines += ["  - %s" % b for b in s["banned_sources"]]
    if s.get("file_rules"):
        lines.append("file rules (how a file the consultant supplied may be used):")
        lines += ["  - %s" % f for f in s["file_rules"]]
    return lines
