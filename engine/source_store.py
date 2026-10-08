"""Deck-level source store (owner order 2026-09-17).

A consultant asks the agent in Claude Desktop to look a number up; the
number and where it came from used to live only in that conversation and
had to be retyped into every page_intent. The store keeps them with the
deck: build/pp_io/<deck>/research/sources.yaml, next to the active deck
that engine/live_deck tracks. page_intent.generate merges the store into a
page's own `sources` (page fields win by key) and carries each source's
tier onto every claim that cites it; build_page and research.load_registry
are untouched and read the merged private claims directory as before.

One record = the Source model's fields (key, label, kind, url, tier) plus
three fields for a human to check with, which no gate reads: `what` (what
the number or source says), `as_of` (data cut-off or publication date),
`evidence` (the sentence or figures read at the time, one or two lines).

VERIFICATION (owner order 2026-10-09). Two more fields record that a PERSON
opened the source and confirmed it says what the page claims: `verified_at`
(when) and `verified_by_words` (what the consultant actually wrote when they
said so). Absent means not verified, which is where every record starts and
where every record stays until someone says otherwise; nothing was migrated.
A url record with them set is treated as `url-verified` by the verification
gate, which is the 2026-09-07 ruling applied to this path: a human browser
check is the stamp, and a machine fetch is a pre-screen and never the stamp.
Neither the agent nor this code may set them from its own reading.
"""
import re
from pathlib import Path

import yaml

FIELDS = ("key", "label", "kind", "url", "tier", "what", "as_of", "evidence",
          "verified_at", "verified_by_words")
KINDS = ("model", "document", "url")
TIERS = ("T1", "T2", "T3", "T4", "UNKNOWN")
KEY_RE = re.compile(r"^[a-z][a-z0-9_]*$")


def store_path_for_deck(deck_path):
    """build/pp_io/<deck name>/research/sources.yaml (engine/deck_paths owns
    the derivation; the deck settings ask the same function)."""
    from engine.deck_paths import source_store_path
    return source_store_path(deck_path)


def active_store_path():
    """The store of the active deck (engine/live_deck state), or None when
    no deck is active."""
    from engine.deck_paths import active_deck_path
    deck = active_deck_path()
    return store_path_for_deck(deck) if deck else None


def load_store(path):
    """The records as a list of dicts; a missing file is an empty store."""
    p = Path(path)
    if not p.exists():
        return []
    raw = yaml.safe_load(p.read_text(encoding="utf-8")) or []
    if not isinstance(raw, list):
        raise ValueError("%s: expected a list of source records" % p)
    return [dict(r) for r in raw if isinstance(r, dict)]


def save_store(path, records):
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(yaml.safe_dump([{k: r.get(k) for k in FIELDS if r.get(k) not in (None, "")} for r in records],
                                sort_keys=False, allow_unicode=True, width=120), encoding="utf-8")
    return p


def normalise_tier(value):
    """T1..T4 / UNKNOWN; the pre-rename P1..P4 map to the same rank; empty
    means UNKNOWN. Anything else comes back unchanged for the validator."""
    if value in (None, ""):
        return "UNKNOWN"
    v = str(value).strip().upper()
    if len(v) == 2 and v[0] == "P" and v[1] in "1234":
        v = "T" + v[1]
    return v


def validate_record(rec):
    """Problems with one full record, in plain words; empty when it is fine.
    Owner rules 2026-09-17: kind url needs a URL; kind document needs the
    file or publication named in `what` (an organisation name alone is
    not a source)."""
    problems = []
    key = str(rec.get("key") or "")
    if not KEY_RE.match(key):
        problems.append("key %r: lowercase letters, digits and underscores, starting with a letter (it is the token the page_intent cites)" % key)
    label = str(rec.get("label") or "").strip()
    if not label:
        problems.append("label is required (what the footnote prints, at most three words)")
    elif len(label.split()) > 3:
        problems.append("label %r has %d words; at most three (the organisation and a year)" % (label, len(label.split())))
    kind = str(rec.get("kind") or "")
    if kind not in KINDS:
        problems.append("kind %r: one of %s" % (kind, " | ".join(KINDS)))
    url = str(rec.get("url") or "").strip()
    if url and not re.match(r"^https?://", url):
        problems.append("url %r must start with http:// or https://" % url)
    if kind == "url" and not url:
        problems.append("kind url needs the url")
    if kind == "document" and not str(rec.get("what") or "").strip():
        problems.append("kind document needs `what` naming the file or publication and what it says (an organisation name alone is not a source)")
    if bool(rec.get("verified_at")) != bool(str(rec.get("verified_by_words") or "").strip()):
        problems.append("verified_at and verified_by_words go together: a verification is WHEN it happened "
                        "and WHAT the consultant said; one without the other is not a record of anything")
    tier = normalise_tier(rec.get("tier"))
    if tier not in TIERS:
        problems.append("tier %r: one of %s" % (rec.get("tier"), " | ".join(TIERS)))
    for k in rec:
        if k not in FIELDS:
            problems.append("unknown field %r (the record takes %s)" % (k, ", ".join(FIELDS)))
    return problems


def clean_record(rec):
    """A record with its tier normalised and empty fields dropped."""
    out = {k: rec.get(k) for k in FIELDS if rec.get(k) not in (None, "")}
    out["tier"] = normalise_tier(rec.get("tier"))
    return out


def upsert(records, rec):
    """Replace the record with the same key, or append. Returns (records, existed)."""
    out, existed = [], False
    for r in records:
        if r.get("key") == rec.get("key"):
            out.append(rec); existed = True
        else:
            out.append(r)
    if not existed:
        out.append(rec)
    return out, existed


def copy_records(from_deck, to_deck, keys=None):
    """Copy source records from one deck's store into another's (owner order
    2026-10-05). A white paper split into three decks had COBCO, Gotion and
    BTR drifting in three places; this makes the second deck start from the
    first one's facts.

    A COPY, not a reference: the two stores are independent afterwards, so a
    later correction in one is not silently carried by the other. A key the
    target already has with DIFFERENT content is a conflict: nothing is
    written and every conflicting key is named, because only a person knows
    which version is right. The same content is skipped.

    Returns {copied, skipped, conflicts, missing}.
    """
    src_path, dst_path = store_path_for_deck(from_deck), store_path_for_deck(to_deck)
    if not Path(src_path).exists():
        raise ValueError("%s has no source store yet (%s)" % (Path(from_deck).stem, src_path))
    src = {r.get("key"): r for r in load_store(src_path)}
    dst_list = load_store(dst_path)
    dst = {r.get("key"): r for r in dst_list}
    wanted = [str(k) for k in keys] if keys else list(src)
    missing = [k for k in wanted if k not in src]
    copied, skipped, conflicts = [], [], []
    for k in wanted:
        if k in missing:
            continue
        rec = clean_record(src[k])
        if k in dst:
            if clean_record(dst[k]) == rec:
                skipped.append(k)
            else:
                conflicts.append(k)
            continue
        copied.append(k)
    if conflicts:
        return {"copied": [], "skipped": skipped, "conflicts": conflicts, "missing": missing, "written": False}
    for k in copied:
        dst_list.append(clean_record(src[k]))
    if copied:
        save_store(dst_path, dst_list)
    return {"copied": copied, "skipped": skipped, "conflicts": [], "missing": missing, "written": bool(copied),
            "store": str(dst_path), "total": len(dst_list)}


def is_verified(rec):
    """True when a person opened this source and said so, on the record."""
    return bool(rec.get("verified_at")) and bool(str(rec.get("verified_by_words") or "").strip())


def as_intent_source(rec):
    """The store record in page_intent `sources` shape: label, kind, url,
    tier, and whether a person verified it (the three human fields stay in
    the store)."""
    out = {"label": rec.get("label")}
    for k in ("kind", "url"):
        if rec.get(k):
            out[k] = rec[k]
    out["tier"] = normalise_tier(rec.get("tier"))
    if is_verified(rec):
        out["verified"] = True
    return out
