import hashlib
"""Load a claim registry from a claims directory.

    registry = load_registry("claims")
    registry.require("c215").value        # 0.3
    registry.source_of("c215").label      # "ACEA"

Replaces the Phase 1 stand-in engine/claims.py. The on-disk format is one YAML
file per research.md chapter, each holding section blocks:

    sections:
      - name: "4.3 Country split, 2025"
        digest: "a1bf091f"
        defaults:
          source: acea25
          tier: T2
          scope: "..."
        claims:
          - {id: c215, type: scalar, text: "...", value: 0.30, unit: share}

A claim inherits source, tier, the scope fields, date and do_not_cite from its
section and writes them itself only when they differ. That keeps the reviewer's
attention on the overrides, which is where the judgement lives, and it is why
merging happens here rather than in the YAML.

Sources live in claims/sources.yaml and are referenced by key. A claim stores
the key; the label a client actually reads and the URL behind it belong to the
source, so changing a link updates every page that cites it.
"""

from pathlib import Path
from typing import Dict, List, Optional, Union

import yaml
from pydantic import BaseModel, TypeAdapter, ValidationError

import sys as _sys
from pathlib import Path as _PP
_sys.path.insert(0, str(_PP(__file__).resolve().parents[1]))
from schemas.models import Claim, SeriesClaim, Tier

INHERITED = (
    "source",
    "tier",
    "scope",
    "perimeter",
    "caveats",
    "note",
    "never_with",
    "date",
    "do_not_cite",
)

# Scope fields inherit together or not at all. See _merge.
SCOPE_FIELDS = ("scope", "perimeter", "caveats", "note")
SPLIT_FIELDS = ("perimeter", "caveats", "note")

_CLAIM_ADAPTER = TypeAdapter(Claim)


class Source(BaseModel):
    key: str
    label: str
    citation: str
    url: Optional[str] = None
    tier_hint: Optional[Tier] = None
    retrieval: Optional[str] = None
    # Verification depth (owner ruling 2026-09-07): url-verified |
    # research-text | owner-attested | internal-model. See the
    # registry header for the semantics; research-text blocks on
    # client-facing use (page gate + storyline allocation gate).
    verification: Optional[str] = None


class RegistryError(Exception):
    pass


KNOWN_CLAIM_TYPES = ("scalar", "series", "statement", "table")


class ClaimRegistry:
    def __init__(self):
        self.claims: Dict[str, Claim] = {}
        self.sources: Dict[str, Source] = {}
        self.section_of: Dict[str, str] = {}
        self.digest_of: Dict[str, Optional[str]] = {}
        # N30 (owner 2026-09-01): claims whose TYPE this code version does
        # not know - quarantined singly instead of failing the whole
        # registry, so two registries never need a can't-fail upgrade
        # order when a new type lands. Rows: {id, type, section, file}.
        self.quarantined: List[Dict[str, str]] = []

    def __contains__(self, claim_id: str) -> bool:
        return claim_id in self.claims

    def __len__(self) -> int:
        return len(self.claims)

    def __iter__(self):
        return iter(self.claims.values())

    def get(self, claim_id: str) -> Optional[Claim]:
        return self.claims.get(claim_id)

    def require(self, claim_id: str) -> Claim:
        if claim_id not in self.claims:
            raise RegistryError(
                "claim %r not found. Registry holds %d claims, ids %s to %s"
                % (
                    claim_id,
                    len(self.claims),
                    min(self.claims, default="none"),
                    max(self.claims, default="none"),
                )
            )
        return self.claims[claim_id]

    def source_of(self, claim_id: str) -> Optional[Source]:
        claim = self.require(claim_id)
        return self.sources.get(claim.source)

    def ids(self) -> List[str]:
        return sorted(self.claims)


def _merge(section_defaults: dict, raw_claim: dict) -> dict:
    """Fill a claim's blanks from its section, and resolve the scope split.

    Ordinary fields inherit one by one. The scope fields cannot, because a
    claim that writes a bare `scope` is a registry written before perimeter and
    caveats existed, and it means "all of this replaces what the section said".
    Letting `perimeter` inherit underneath it would silently put the claim back
    inside the section's coverage: c111 is the French legal entity and would
    inherit the group perimeter from section 3.1, which is precisely the
    contradiction the perimeter field exists to catch.

    So a claim that writes `scope` and neither of the split fields inherits no
    scope field at all, and the model derives its perimeter from that string.
    A claim that writes either split field inherits the other two normally, so
    `caveats` alone still sits under the section's perimeter.
    """
    merged = dict(raw_claim)
    replaces_scope = "scope" in raw_claim and not any(
        f in raw_claim for f in SPLIT_FIELDS
    )
    for field in INHERITED:
        if field in merged:
            continue
        if replaces_scope and field in SCOPE_FIELDS:
            continue
        if field in section_defaults:
            merged[field] = section_defaults[field]
    return merged


MAGNITUDE_WORD = None  # compiled below


# Stopwords for entity-token extraction: articles, units, currencies -
# and METRIC words (Ferrous, Volumes, Sites...), which are capitalised
# at sentence starts and pollute entity confirmation (found live
# 2026-09-01: c457's token "Ferrous" tied Galloo's line with a
# Derichebourg line whose sentence began "Ferrous volumes minus...").
# Entity confirmation means COMPANIES, PLACES, PRODUCTS - never metrics.
_LOC_STOP = {"The","A","An","And","Or","EUR","USD","GBP","SEK","Mt","FY",
             "Group","Revenue","Staff","Roughly","Stated","More","Value",
             "Values","Source","Combined","In","Its","It","This","No","Not",
             "Ferrous","Volume","Volumes","Sites","Countries","Employees",
             "Capacity","Turnover","EBIT","EBITDA","Enterprise","Recycling",
             "Steel","Scrap","Metal","Metals","Share","Shares","Margin"}


def locate_source_line(claim_dict, body, base_line):
    """Deterministic source-line locator (owner ruling 2026-09-01).

    Finds the single body line carrying the claim's value(s), requiring
    entity confirmation from the line or its markdown block head (a bold
    paragraph or table row above it - bullets inherit the company of
    their block). Returns a 1-based FILE line (base_line = file line of
    the body's first line), or None when no single line can be confirmed
    - a wrong line is worse than no line (panel v2 lesson, s27 variant).
    """
    import re as _re
    lines = body.splitlines()
    lits = set()

    def variants(v):
        out = {"%g" % v}
        # trailing-zero decimal forms: the text may write 0.70 for 0.7
        # (the c419 case) - one and two decimals cover the registry
        out |= {"%.1f" % v, "%.2f" % v}
        if float(v).is_integer():
            i = int(v)
            out |= {"%d" % i, "{:,}".format(i)}
        for k, suf in ((1e6, "m"), (1e9, "bn")):
            q = v / k
            if 0.01 <= q < 10000 and round(q, 2) == q:
                out |= {"%g%s" % (q, suf), "%g" % q}
        if 0 < v < 1:
            out |= {"%g" % (v * 100), "%g percent" % (v * 100)}
        return out

    for f in ("value", "value_high"):
        if isinstance(claim_dict.get(f), (int, float)):
            lits |= variants(claim_dict[f])
    for cells in (claim_dict.get("rows") or {}).values():
        for v in cells:
            if isinstance(v, (int, float)):
                lits |= variants(v)
    if not lits:
        return None  # statements carry no locatable value
    # boundary: block digit continuation, decimal continuation (.5) and
    # thousands continuation (,383) - "1" must not match inside "1,383"
    # (found live 2026-09-01) - while "3." at a sentence end still matches
    pats = {l: _re.compile(r"(?<![\d.,])" + _re.escape(l)
                           + r"(?!\d|[.,]\d)") for l in lits}
    toks = {w for w in _re.findall(
        r"[A-Z][A-Za-z]{2,}",
        str(claim_dict.get("text") or "") + " "
        + str(claim_dict.get("perimeter") or "")) if w not in _LOC_STOP}
    stems = {t[:5] for t in toks}

    def context_of(idx):
        for k in range(idx, -1, -1):
            ls = lines[k].strip()
            if ls.startswith("#"):
                break
            if (ls.startswith("**") and not ls.startswith("- ")) \
                    or ls.startswith("| "):
                return lines[k]
        return ""

    hits = []
    for idx, line in enumerate(lines):
        matched = [l for l, p_ in pats.items() if p_.search(line)]
        if not matched:
            continue
        ctx = line + " " + context_of(idx)
        score = sum(1 for st in stems if st in ctx)
        # single-character digits are too common to nominate a line by
        # themselves (owner ruling 2026-09-01, the c457 case: a bare "1"
        # hit four lines): they only count when the entity context
        # confirms the line. Longer literals may nominate on their own.
        if all(len(l) == 1 for l in matched) and score == 0:
            continue
        hits.append((score, len(matched), idx))
    if not hits:
        return None
    hits.sort(key=lambda h: (-h[0], -h[1], h[2]))
    best = hits[0]
    ties = [h for h in hits if h[0] == best[0] and h[1] == best[1]]
    if len(ties) > 1:
        return None
    if best[0] == 0 and len(hits) > 1:
        return None
    return base_line + best[2]


def p2_requires_source(claim_dict):
    """Owner rule 2026-09-01: P2 MEANS company self-reported or public
    announcement AND a registered source key. "tier: P2, source: null"
    is an impossible state - a traceable-but-unregistered source is
    UNKNOWN. Hard-refused at extract and confirm; at LOAD it is reported
    loudly but not yet fatal, because claims/forvia_provisional carries
    three legacy rows (c227/c228/c230) the owner deferred (2026-09-01,
    "another discussion"). Flip load to fatal when that lib is cleaned -
    one line in load_registry, marked N33.
    Returns a problem string or None."""
    if str(claim_dict.get("tier")) in ("T2", "P2") and not claim_dict.get("source"):
        return ("%s: tier T2 with source null - T2 requires a registered "
                "source key (owner definition 2026-09-01); an unregistered "
                "source makes the claim UNKNOWN, not T2"
                % claim_dict.get("id", "?"))
    return None


def magnitude_mismatch(claim_dict):
    """b6's mirror image (owner ruling 2026-09-01, the c421 case): b6
    polices text '650m' against a stored 650000000; this polices the
    OPPOSITE failure - a value stored already scaled DOWN (480) while the
    magnitude ('millions') rides in prose. Such a claim passes
    value-in-source (480 is in the text) and every gate, and only the
    RENDER is wrong ('EUR 480' for what should be 'EUR 480m').

    Deterministic rule: on a claim whose unit is one of the
    auto-scaling currencies (EUR, USD - render prints m/bn from the raw
    value), a magnitude word or currency-suffix in text/caveats/note
    implies a minimum scale; every numeric value on the claim must reach
    it. Scoped to those units on purpose: a magnitude word next to a
    non-currency value describes some OTHER quantity in the prose (the
    c409 share vs '$1.1bn valuation' shape) and is not machine-judgeable.

    Returns a problem string, or None."""
    import re as _re
    global MAGNITUDE_WORD
    if MAGNITUDE_WORD is None:
        MAGNITUDE_WORD = (
            _re.compile(r"\b(thousand|million|billion|trillion)s?\b", _re.I),
            _re.compile(r"\b(?:EUR|USD)\s?[\d.,]+\s?(k|m|bn)\b"),
        )
    unit = str(claim_dict.get("unit") or "")
    if unit not in ("EUR", "USD", "GBP"):
        return None
    prose = " ".join(str(claim_dict.get(k) or "")
                     for k in ("text", "caveats", "note"))
    scales = {"thousand": 1e3, "k": 1e3, "million": 1e6, "m": 1e6,
              "billion": 1e9, "bn": 1e9, "trillion": 1e12}
    found = [w.lower().rstrip("s") for w in MAGNITUDE_WORD[0].findall(prose)]
    found += [w.lower() for w in MAGNITUDE_WORD[1].findall(prose)]
    if not found:
        return None
    implied = min(scales[w] for w in found)
    values = [claim_dict.get(f) for f in ("value", "value_high")
              if isinstance(claim_dict.get(f), (int, float))]
    for cells in (claim_dict.get("rows") or {}).values():
        values += [v for v in cells if isinstance(v, (int, float))]
    small = [v for v in values if abs(v) < implied]
    if small:
        return ("%s: magnitude word %r rides in the prose but value(s) %s "
                "sit below the implied scale (%.0e) - store the FULL value "
                "(the render auto-scales to m/bn); magnitude must never be "
                "carried by caveats (the c421 case)"
                % (claim_dict.get("id", "?"), found[0], small, implied))
    return None


def table_reference_problems(registry):
    """Reference cells (design s4 case 7) checked ACROSS claims, which only
    the loaded registry can do: the ref must exist, and must match the
    column's unit and comparability_basis - a reference is not a loophole
    around the column contract."""
    problems = []
    for cid, c in sorted(registry.claims.items()):
        if getattr(c, "type", "") != "table":
            continue
        cols = {col.key: col for col in c.columns}
        for row in c.rows:
            for ck, cell in row.cells.items():
                if cell.kind != "reference":
                    continue
                target = registry.claims.get(cell.ref)
                if target is None:
                    problems.append("%s row %s col %r: reference %r does "
                                    "not exist" % (cid, row.key, ck, cell.ref))
                    continue
                col = cols[ck]
                tunit = getattr(target, "unit", None)
                if col.domain == "unit" and (tunit is None
                                             or tunit != col.unit):
                    problems.append(
                        "%s row %s col %r: reference %s carries unit %s, "
                        "column wants %s" % (cid, row.key, ck, cell.ref,
                                             getattr(tunit, "value", None),
                                             col.unit.value))
                tb = getattr(target, "comparability_basis", None)
                if col.comparability_basis is not None                         and tb != col.comparability_basis:
                    problems.append(
                        "%s row %s col %r: reference %s has basis %r, "
                        "column declares %r" % (cid, row.key, ck, cell.ref,
                                                tb, col.comparability_basis))
    return problems


def parent_fingerprint(claim):
    """Short digest of the content a derivation consumes: text plus the
    numeric payload. Deliberately EXCLUDES tier/source - a tier lift
    alone does not invalidate an intersection computed over the same
    words."""
    import hashlib
    basis = "%s|%s|%s" % (getattr(claim, "text", ""),
                          getattr(claim, "value", None),
                          getattr(claim, "value_high", None))
    return hashlib.sha256(basis.encode("utf-8")).hexdigest()[:8]


def derived_inheritance_problems(registry):
    """Owner rule 2026-09-01 (third item with the c123 lineage): a derived
    claim inherits its parents' comparability_basis and never_with_page -
    nobody should rediscover them by hand (c123's lock was caught by a
    whole-registry sweep, i.e. by luck). Parents disagreeing, or a child
    whose basis differs from its single parental basis, BLOCK for a human
    ruling - never merged silently. A child missing inherited page locks
    blocks with instructions (locks are materialised in the file with a
    caveat note, not conjured at load)."""
    problems = []
    for cid, c in sorted(registry.claims.items()):
        pids = c.derived_parents() if hasattr(c, "derived_parents") else []
        if not pids:
            continue
        parents = [(pid, registry.claims.get(pid)) for pid in pids]
        # lineage snapshot (owner 2026-09-03): parent changed -> child
        # must be re-derived or re-confirmed; a stale derivation is a
        # precise-looking number computed against text that no longer
        # exists. This BLOCKS the load (same strength as drift: the
        # number is wrong until a human re-derives and restamps).
        snap = getattr(c, "parents_snapshot", None)
        if snap is not None:
            for pid, parent in parents:
                if parent is None:
                    continue
                cur = parent_fingerprint(parent)
                want = snap.get(pid)
                if want is None:
                    problems.append(
                        "%s: parents_snapshot misses parent %s - stamp "
                        "all parents or none" % (cid, pid))
                elif cur != want:
                    problems.append(
                        "%s: parent %s CHANGED since derivation "
                        "(fingerprint %s -> %s) - re-derive the child or "
                        "re-confirm and restamp" % (cid, pid, want, cur))
        missing_p = [pid for pid, p in parents if p is None]
        if missing_p:
            problems.append("%s: derived_from names missing claim(s) %s"
                            % (cid, missing_p))
            continue
        bases = {getattr(p, "comparability_basis", None)
                 for _, p in parents} - {None}
        if len(bases) > 1:
            problems.append(
                "%s: parents disagree on comparability_basis %s - a human "
                "rules this; inheritance never merges"
                % (cid, sorted(bases)))
        elif bases:
            b = next(iter(bases))
            if getattr(c, "comparability_basis", None) != b:
                problems.append(
                    "%s: comparability_basis %r but parental basis is %r - "
                    "a derived value inherits its parents' basis; set it "
                    "explicitly (with a caveat note) or rule the exception"
                    % (cid, getattr(c, "comparability_basis", None), b))
        want = set()
        for _, p in parents:
            want |= set(getattr(p, "never_with_page", []) or [])
        want -= {cid} | set(pids)
        missing = want - set(getattr(c, "never_with_page", []) or [])
        if missing:
            problems.append(
                "%s: never_with_page misses inherited lock(s) %s from its "
                "parents - materialise them in the claim file with a "
                "caveat note saying they are inherited"
                % (cid, sorted(missing)))
    return problems


def load_sources(path: Union[str, Path]) -> Dict[str, Source]:
    path = Path(path)
    if not path.exists():
        return {}
    raw = yaml.safe_load(path.read_text(encoding="utf-8")) or []
    out: Dict[str, Source] = {}
    for entry in raw:
        source = Source(**entry)
        if source.key in out:
            raise RegistryError("duplicate source key %r in %s" % (source.key, path))
        out[source.key] = source
    return out


def section_digest(body_text: str) -> str:
    """Canonical digest of one research.md section body.

    Defined 2026-08-28 (BV1): sha256 of the stripped section body, first 8 hex
    chars. The digests written at the original extraction used a formula that
    was never committed; they are stale against every later revision of
    research_master.md anyway. Sections re-reviewed from now on use this one.
    Compute with:  python3 -c "from engine.research import print_digests; print_digests()"
    """
    return hashlib.sha256(body_text.strip().encode("utf-8")).hexdigest()[:8]


def print_digests(md_path: str = "qa/fixtures/research_demo.md") -> None:
    """Section digests of a research markdown file.

    The default is the de-identified fixture, because the repository
    carries no client research (owner order 2026-10-07). A real project
    passes its own file: `print_digests("research/<project>_master.md")`,
    or from the shell
    `python3 -c "from engine.research import print_digests; print_digests('research/x.md')"`.
    """
    from engine.review import split_markdown

    for name, lines in split_markdown(md_path).items():
        print("%s  %s" % (section_digest("\n".join(lines)), name))


def total_in_components(rows: dict):
    """Name of a row equal to the element-wise sum of all other rows, or None.

    The series-structure invariant (owner, 2026-08-31, the c301 case): a
    total living INSIDE rows doubles a stacked column silently - every
    number is present, chart-data-applied passes, the drawn total is 2x.
    Same silent family as s22 and s27, this time deceiving the deliverable
    itself. Checked with >= 3 rows: below that, "total plus components"
    is indistinguishable from two legitimately equal rows.

    Enforcement lives in TWO places, not at registry load: extract blocks
    it on new drafts (the model splits the total out), and write_spec
    blocks such a series from being PICKED AS A CHART. The registry itself
    stays tolerant because c241 (EAF/BOF/Total) is a legitimate registered
    source shape - its chartable cut is the derived c242, which is exactly
    how the total was handled before this invariant existed.

    Distinct from revision_01 s18's Other-aggregation rule: that one
    governs derived claims; this one governs series-internal structure.
    """
    names = list(rows)
    if len(names) < 3:
        return None
    # Two-factor, a same-day narrowing of the structural rule: after c301's
    # Average row was split out, its REMAINING components tripped the pure
    # structural test (Legs 250 = 120+80+30+20, a genuine coincidence in
    # legitimate composition data - single-column series cannot tell a
    # total from such a collision structurally). A row is flagged only
    # when the sum matches AND its label carries total vocabulary. The
    # word list is maintained here, style-rules fashion, with positive
    # tests in qa/selftest_extract.py.
    TOTALISH = ("total", "sum", "average", "aggregate", "overall",
                "combined", "all ")
    for cand in names:
        if not any(w in cand.lower() for w in TOTALISH):
            continue
        others = [rows[n] for n in names if n != cand]
        sums = [sum(vals) for vals in zip(*others)]
        # tolerance 1e-3 relative: published totals and their components
        # are rounded independently (c241: Total 150.24 vs summed 150.25),
        # and a total that matches every column to 0.1 percent is a total
        if len(sums) == len(rows[cand]) and all(
                abs(a - b) <= max(1e-9, 1e-3 * max(abs(a), abs(b)))
                for a, b in zip(rows[cand], sums)):
            return cand
    return None


def load_registry(claims_dir: Union[str, Path]) -> ClaimRegistry:
    claims_dir = Path(claims_dir)
    registry = ClaimRegistry()
    registry.sources = load_sources(claims_dir / "sources.yaml")

    bases_path = claims_dir / "comparability_bases.yaml"
    known_bases = set()
    if bases_path.exists():
        known_bases = set((yaml.safe_load(
            bases_path.read_text(encoding="utf-8")) or {}).get("bases") or {})

    for path in sorted(claims_dir.glob("*.yaml")):
        if path.name in ("sources.yaml", "chapters.yaml",
                         "comparability_bases.yaml"):
            # registry metadata, not claim files. Anything ELSE without a
            # sections list still errors: the loader stays strict
            continue
        doc = yaml.safe_load(path.read_text(encoding="utf-8"))
        if not isinstance(doc, dict) or "sections" not in doc:
            raise RegistryError("%s: expected a top-level `sections` list" % path)

        for section in doc["sections"]:
            name = section.get("name", "(unnamed section)")
            defaults = section.get("defaults", {}) or {}
            for raw_claim in section.get("claims", []):
                merged = _merge(defaults, raw_claim)
                claim_id = merged.get("id", "(missing id)")
                # N30 boundary, VERBATIM (owner 2026-09-01): quarantine
                # covers ONE case only, a type vocabulary newer than the
                # code; a data error under a KNOWN type still refuses the
                # whole registry. This mechanism attracts abuse - the lazy fix
                # for any failing claim is to route it here. Do not: a
                # known type that fails validation is BROKEN DATA and
                # must keep failing the whole registry loudly.
                if merged.get("type") not in KNOWN_CLAIM_TYPES:
                    registry.quarantined.append(
                        {"id": str(claim_id), "type": str(merged.get("type")),
                         "section": name, "file": path.name})
                    continue
                # TableClaim tier is DERIVED READ-ONLY (owner ruling
                # 2026-09-06): the container asserts nothing of its own -
                # its tier = min over the reference cells' target tiers,
                # computed below after all claims load. A hand-filled
                # tier on a table claim is inexpressible (the
                # intersection_members road: error cannot be written).
                if merged.get("type") == "table" and "tier" in merged:
                    raise RegistryError(
                        "%s, section %r, claim %s: a TableClaim tier is "
                        "derived read-only (min over reference-cell "
                        "target tiers, owner ruling 2026-09-06) - remove "
                        "the hand-filled tier" % (path.name, name, claim_id))
                if merged.get("type") == "table":
                    merged = dict(merged)
                    merged["tier"] = "UNKNOWN"  # placeholder; derived below

                try:
                    claim = _CLAIM_ADAPTER.validate_python(merged)
                except ValidationError as exc:
                    raise RegistryError(
                        "%s, section %r, claim %s failed validation:\n%s"
                        % (path.name, name, claim_id, exc)
                    ) from exc

                if claim.id in registry.claims:
                    raise RegistryError(
                        "duplicate claim id %r: %s and %s"
                        % (claim.id, registry.section_of[claim.id], name)
                    )
                cb = merged.get("comparability_basis")
                if cb is not None and cb not in known_bases:
                    raise RegistryError(
                        "%s, section %r, claim %s: comparability_basis %r "
                        "is not in %s (M2: the enum is human-defined per "
                        "project - a new project starts empty and a human "
                        "adds each value on first need; never copied "
                        "between projects)"
                        % (path.name, name, claim_id, cb,
                           bases_path if bases_path.exists()
                           else "a comparability_bases.yaml that does not "
                                "exist yet - define the enum first"))
                mm = magnitude_mismatch(merged)
                if mm:
                    raise RegistryError(
                        "%s, section %r: %s" % (path.name, name, mm))
                registry.claims[claim.id] = claim
                registry.section_of[claim.id] = name
                registry.digest_of[claim.id] = section.get("digest")

    _check_source_keys(registry)
    p2_null = [cid for cid, c in sorted(registry.claims.items())
               if getattr(c, "tier", None) is not None
               and c.tier.value == "T2" and not getattr(c, "source", None)]
    # derive TableClaim tiers (owner ruling 2026-09-06): min over the
    # reference cells' target tiers. Harvested cells (categorical atoms,
    # sets, prose) stay OUT of the min - their credibility carrier is
    # verbatim evidence plus human review, a parallel mechanism, not a
    # low score on the P scale; judging them by a never-filled field
    # would punish evidenced cells for a missing datum and make every
    # board UNKNOWN forever. Precondition for that exclusion (owner):
    # the harvested cell carries origin evidence AND passed review -
    # cells failing it are reported for a separate ruling, never
    # silently absorbed.
    _torder = {"T1": 1, "T2": 2, "T3": 3, "T4": 4, "UNKNOWN": 9}
    for c in registry.claims.values():
        if getattr(c, "type", "") != "table":
            continue
        worst = None
        for row in c.rows:
            for cell in row.cells.values():
                if cell.kind != "reference":
                    continue
                tgt = registry.claims.get(cell.ref)
                tv = (tgt.tier.value if tgt is not None
                      and getattr(tgt, "tier", None) else "UNKNOWN")
                if worst is None or _torder[tv] > _torder[worst]:
                    worst = tv
        from schemas.models import Tier as _Tier
        object.__setattr__(c, "tier", _Tier(worst or "UNKNOWN"))

    tref = table_reference_problems(registry)
    if tref:
        raise RegistryError(
            "table reference-cell violations:\n"
            + "\n".join("  " + x for x in tref))
    inh = derived_inheritance_problems(registry)
    if inh:
        raise RegistryError(
            "derived-claim inheritance violations (owner rule 2026-09-01):\n"
            + "\n".join("  " + x for x in inh))
    if p2_null:
        # N33: report-only at load until forvia_provisional's three
        # legacy rows are ruled; extract/confirm already hard-refuse
        print("T2-WITHOUT-SOURCE: %d claim(s) violate the T2 definition "
              "(owner 2026-09-01): %s - impossible state, clean before "
              "any further confirmation round" % (len(p2_null), p2_null))
    if registry.quarantined:
        # s27 denominators: the count is HALF the defence; the other half
        # is `python3 engine/research.py <dir> --quarantined` listing them
        # after the fact - one line in a long log equals unseen.
        print("loaded %d claim(s), QUARANTINED %d with unknown type(s) %s "
              "- list them: python3 engine/research.py %s --quarantined"
              % (len(registry.claims), len(registry.quarantined),
                 sorted({q["type"] for q in registry.quarantined}),
                 claims_dir))
    return registry


def _check_source_keys(registry: ClaimRegistry) -> None:
    if not registry.sources:
        return
    unknown = sorted(
        {
            c.source
            for c in registry.claims.values()
            if c.source is not None and c.source not in registry.sources
        }
    )
    if unknown:
        raise RegistryError(
            "claims reference source keys not in sources.yaml: %s. Known keys: %s"
            % (unknown, sorted(registry.sources))
        )


def series_shape_report(registry: ClaimRegistry) -> List[str]:
    """Row and column widths per series claim, for the load report."""
    out = []
    for claim in registry.claims.values():
        if isinstance(claim, SeriesClaim):
            out.append(
                "%s: %d rows x %d cols, %s"
                % (claim.id, len(claim.rows), len(claim.columns), claim.unit.value)
            )
    return out


def main():
    import argparse
    ap = argparse.ArgumentParser(description="registry inspection")
    ap.add_argument("claims_dir")
    ap.add_argument("--quarantined", action="store_true",
                    help="list claims quarantined at load (unknown type): "
                         "id / type / section / file. Empty output with "
                         "exit 0 means nothing is quarantined.")
    args = ap.parse_args()
    reg = load_registry(args.claims_dir)
    if args.quarantined:
        if not reg.quarantined:
            print("0 quarantined (of %d claims loaded)" % len(reg.claims))
            return 0
        print("%d quarantined (of %d rows read):"
              % (len(reg.quarantined), len(reg.claims) + len(reg.quarantined)))
        for q in reg.quarantined:
            print("  %-8s type=%-12s %s :: %s"
                  % (q["id"], q["type"], q["file"], q["section"]))
        return 0
    print("%d claims, %d sources, %d quarantined"
          % (len(reg.claims), len(reg.sources), len(reg.quarantined)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
