"""Pydantic models for the DWDG deck agent.

This module is the single source of truth for the spec format. Every other
module imports from here rather than restating field names.

Four structures:

    Claim          an atomic research fact: scalar, series or statement
    PageSpec       the human editing surface for one page
    LayoutMapping  the brand pack entry binding a layout to a template file
    Origin         where in research.md a claim came from

The pipeline splits a page across two passes. Elements the .ppttc schema can
address (charts, tables, Harvey balls, checkboxes) carry a `tc_name` and are
rendered by render.py. Ordinary PowerPoint shapes carry a `shape_name` and are
filled by postprocess.py. Which pass owns an element is a property of the
mapping, so the spec never has to know.
"""

from enum import Enum
from typing import Any, Dict, List, Literal, Optional, Union

from pydantic import BaseModel, Field, model_validator


# ---------------------------------------------------------------------------
# 6.1 Claim
# ---------------------------------------------------------------------------


class Tier(str, Enum):
    """Evidence grade (definitions formalised 2026-09-01, owner ruling;
    renamed P -> T 2026-09-17 by owner order, definitions unchanged).

    T1: audited filings and official registers only.
    T2: company self-reported figures or public announcements, AND the
        registry carries a source key (owner completion 2026-09-01:
        traceable-but-unregistered is UNKNOWN, not T2 - "T2 with
        source: null" is an impossible state; extract and confirm
        refuse it, load reports it loudly). No T3 downgrade condition
        applies.
    T3: an inference or a derivation that needed judgement, or a value
        the source text itself distrusts. Client-audience pages block
        T3/T4 as CITED CLAIMS; the page's thesis may still carry the
        judgement in words, backed by T1/T2 claims (the c445 pattern).
    T4: no definition yet (owner 2026-09-17: not defined this round, not
        used); the value exists so files carrying it still load.
    UNKNOWN: the source document stated no grade and the source is not
        traceable; extraction refused to guess, and the gates treat it
        as blocking for client material rather than as a quiet default.

    Files written before the rename carry P1..P4: they load as the T
    value of the same rank (the alias below); everything written from
    now on says T."""

    T1 = "T1"
    T2 = "T2"
    T3 = "T3"
    T4 = "T4"
    UNKNOWN = "UNKNOWN"

    @classmethod
    def _missing_(cls, value):
        # P1..P4 (the grade names before 2026-09-17) map to T1..T4
        if isinstance(value, str) and len(value) == 2 and value[0] == "P" and value[1] in "1234":
            return cls("T" + value[1])
        return None


class Unit(str, Enum):
    """Units carry their think-cell cell type. See CELL_TYPE_BY_UNIT below."""

    SHARE = "share"
    MT = "Mt"
    KT = "kt"
    UNITS = "units"
    EUR = "EUR"
    KG = "kg"
    COUNT = "count"
    # CI3 step (b), from the a0 inventory of the Forvia document. C (rate)
    # and h are DEFERRED on the owner's ruling: C names two physical
    # quantities in battery text (charge rate and Celsius), so it enters
    # only when a real extraction forces the disambiguation.
    V = "V"
    W = "W"
    KW = "kW"
    KWH = "kWh"
    MWH = "MWh"      # 2026-09-15: the Morocco battery page charted GWh as "count"
    GWH = "GWh"      #   because no such unit existed; energy units up to TWh now
    TWH = "TWh"
    WH_PER_KG = "Wh/kg"
    S = "s"
    # CJ2 batch (2026-08-31), from the CJ1 demoted-unit table:
    H = "h"          # duration in hours (robot endurance); NOT planck
    C_RATE = "C"     # charge/discharge rate, 1C = full charge in 1h.
    #                  SEMANTIC GUARD: in battery text C is ALWAYS the
    #                  rate here. Celsius exists in the wild ("runaway
    #                  ~270 C") - a Celsius reading must NOT take this
    #                  unit; leave it in a statement until a CELSIUS
    #                  member is added deliberately. Mixing them silently
    #                  was the reason C was deferred at M5.
    A = "A"          # current, amperes
    BPS = "bps"      # basis points; NOT a share (120 bps != 1.2 percent
    #                  in how it is quoted - render keeps bps)
    USD = "USD"      # renders with m/bn magnitude scaling like EUR
    GBP = "GBP"      # added 2026-09-01 (c455: a real figure - EMR revenue
    #                  more than GBP 4bn - sat in caveats prose because the
    #                  unit did not exist; the exact situation that added
    #                  USD). Renders with m/bn scaling like EUR/USD.
    # 2026-09-16 (owner order after Esther's review): the Moroccan dirham,
    # and fixed-magnitude currency units so a chart's unit line can say
    # "MAD bn" and a token prints "MAD 72.1bn" without auto-scaling
    MAD = "MAD"
    MAD_M = "MAD_M"
    MAD_BN = "MAD_bn"
    EUR_M = "EUR_M"
    EUR_BN = "EUR_bn"
    USD_M = "USD_M"
    USD_BN = "USD_bn"
    # carbon intensity and vehicle counts (owner order 2026-09-17): a carbon
    # intensity chart printed its unit line as "Count" and a vehicle-count
    # page as "Units" because no member said what the figures were. The
    # VALUE is the abbreviation the page prints, as for every member here.
    GCO2E_PER_KWH = "gCO2e/kWh"   # cell or pack carbon intensity
    GCO2_PER_KWH = "gCO2/kWh"     # the same without the equivalence basket
    KGCO2E_PER_T = "kgCO2e/t"     # material carbon intensity
    TCO2E = "tCO2e"               # an absolute quantity of emissions
    VEHICLES = "vehicles"
    K_VEHICLES = "thousand vehicles"   # the figure is already in thousands
    M_VEHICLES = "million vehicles"    # and in millions; a count keeps its
    #                  word (the unit-spelled-out rule covers abbreviable
    #                  units, never a count: "3.5 million vehicles")
    KW_PER_L = "kW/L"  # power density
    DAYS = "days"
    SETS = "sets"    # piece counts quoted as sets; k/m scaled like units
    # RULED OUT (owner, CJ2 2026-08-31): no ratio unit for "1.5x" figures.
    # A dimensionless multiple without its basis is more dangerous than
    # the statement that keeps the sentence; and a mandatory basis field
    # would have no machine consumer (render, gates and footnotes read
    # none of it) - a better-dressed caveat that LOOKS structured while
    # nothing validates it invites more misplaced trust than caveats do.
    # Multiples stay statements. Revisit only when a deck's chart material
    # IS ratios (valuation multiples), then with a consumed basis field.


# A share is stored as a fraction in the claim and rendered as a think-cell
# percentage cell, which expects the number in percent units. Verified in
# Phase 0: the sample datasheet segments sum to 100, not to 1.
CELL_TYPE_BY_UNIT: Dict[str, str] = {
    Unit.SHARE.value: "percentage",
    Unit.MT.value: "number",
    Unit.KT.value: "number",
    Unit.UNITS.value: "number",
    Unit.EUR.value: "number",
    Unit.KG.value: "number",
    Unit.COUNT.value: "number",
    Unit.V.value: "number",
    Unit.W.value: "number",
    Unit.KW.value: "number",
    Unit.KWH.value: "number",
    Unit.MWH.value: "number",
    Unit.GWH.value: "number",
    Unit.TWH.value: "number",
    Unit.WH_PER_KG.value: "number",
    Unit.S.value: "number",
    Unit.H.value: "number",
    Unit.C_RATE.value: "number",
    Unit.A.value: "number",
    Unit.BPS.value: "number",
    Unit.USD.value: "number",
    Unit.GBP.value: "number",
    Unit.MAD.value: "number",
    Unit.MAD_M.value: "number",
    Unit.MAD_BN.value: "number",
    Unit.EUR_M.value: "number",
    Unit.EUR_BN.value: "number",
    Unit.USD_M.value: "number",
    Unit.USD_BN.value: "number",
    Unit.GCO2E_PER_KWH.value: "number",
    Unit.GCO2_PER_KWH.value: "number",
    Unit.KGCO2E_PER_T.value: "number",
    Unit.TCO2E.value: "number",
    Unit.VEHICLES.value: "number",
    Unit.K_VEHICLES.value: "number",
    Unit.M_VEHICLES.value: "number",
    Unit.KW_PER_L.value: "number",
    Unit.DAYS.value: "number",
    Unit.SETS.value: "number",
}

SCALE_BY_UNIT: Dict[str, float] = {
    Unit.SHARE.value: 100.0,
}


class Origin(BaseModel):
    """Where in research.md this claim came from.

    `digest` is a hash of the source section's text. Re-running extraction
    after research.md changes compares digests, so review effort tracks the
    size of the edit rather than the size of the document.
    """

    section: str
    digest: Optional[str] = None
    note: Optional[str] = None
    # 1-based line in the research file where the claim's value(s) sit,
    # recorded AT EXTRACTION by a deterministic locator (owner ruling
    # 2026-09-01: source snippets come from stored offsets, never from
    # build-time value search - panel v2 misattributed 18+ lines that
    # way). None when the locator could not confirm a single line.
    line: Optional[int] = None


def _join_scope(*parts: Optional[str]) -> str:
    """One readable string from the qualification fields, for review and gates."""
    out = ""
    for part in parts:
        if not part:
            continue
        if not out:
            out = part.rstrip()
            continue
        out += (" " if out.endswith((".", "!", "?", ":", ";")) else ". ") + part.rstrip()
    return out


class ClaimBase(BaseModel):
    """One extracted figure, with the metadata that decides how it may be used.

    Scope is split in two, because the two halves answer different questions
    and only one of them can create a contradiction.

    `perimeter` is what the figure covers and over what period. Two claims with
    different perimeters cannot share a sentence: group revenue and French
    entity revenue differ by a factor of four and nothing in the numbers says
    so. This is what conflict detection reads.

    `caveats` is how the figure was arrived at and what not to conclude from
    it. c215 carries "passenger-car production shares applied to all vehicle
    types, order of magnitude, not market share". That warns about how the pool
    is cut, not about what the pool covers, so it is a caveat. Detection never
    reads this field. It still reaches the footnote and the review sheet.

    The test is what the text is about, never what the classification would let
    through. Deciding a field by the result you want from the gate is how a
    check stops meaning anything.

    Getting the distinction wrong is not theoretical. c213's 2025 column sums
    to exactly c201, and c215 is c213's Germany row over that sum. All three
    are facets of one model, and treating a methodology note as a perimeter
    made the gate refuse the most accurate sentence available.

    `note` is the part of the qualification that has to reach the reader. The
    test is whether the figure is misread without it. c211 says the scrap rate
    is per tonne of metal in the vehicle, where the published literature figure
    of 40 to 45 percent is per tonne of strip entering the body shop. A client
    who sees 29 percent without that line concludes the model is wrong.
    research.md marks such lines MANDATORY FOOTNOTE; `note` is the machine
    readable form, and a gate refuses a page that drops one.

    So the three qualification fields differ by audience:

        note      printed on the page, for the client
        caveats   not printed, for the reviewer and the model
        note_internal   not printed, not sent to the model - analyst
                        workflow reminders only (owner ruling 2026-09-07,
                        after three analyst-directives shipped inside
                        `note`: the split makes "internal reminder on a
                        client page" structurally inexpressible, the
                        make-errors-unrepresentable principle)

    The caveats / note_internal boundary (owner ruling 2026-09-07, plan A):
    a sentence that tells someone to DO something is note_internal; a
    sentence that qualifies what the number means is caveats. The test is
    machine-checkable (the discourse gate's directive patterns) and the
    boundary is unique. Wording constraints for the filler do not get an
    instruction channel: rewrite them as a caveats-style qualification or
    put the required wording in claim.text itself.
        never_with / perimeter   read by the gates, printed nowhere

    `never_with` is the explicit override for the case the perimeter rule
    cannot express: same coverage, still must not be stated together.
    """

    id: str
    text: str
    # A missing source is surfaced by a gate rather than filled with a
    # placeholder key. research.md sometimes states a figure without naming
    # where it came from, and inventing an attribution would hide that.
    source: Optional[str] = None
    tier: Tier
    # scope stays as the single human-readable string that reaches footnotes,
    # the review sheet and the model payload. It is composed from the two
    # fields below when they are given, and splits into them when it is not.
    scope: Optional[str] = None
    perimeter: Optional[str] = None
    caveats: Optional[str] = None
    note: Optional[str] = None
    # Never rendered, never in the model payload; no renderer or footnote
    # code path reads it - by construction, not by check.
    note_internal: Optional[str] = None
    never_with: List[str] = Field(default_factory=list)
    # Page-scope exclusion (owner ruling 2026-09-01, the Derichebourg
    # dual-basis case): two claims that must not appear ON ONE PAGE even
    # in separate sentences, because citing both assembles a mixed-basis
    # company picture no sentence-level rule can see. A SEPARATE field
    # from never_with on evidence: never_with's same-page different-
    # sentence use is legitimate and built (forvia p04 cites c504+c505,
    # one definition per sentence), so page-scoping never_with itself
    # would break a correct page. Enforced at storyline allocation AND
    # as a build gate.
    never_with_page: List[str] = Field(default_factory=list)
    url: Optional[str] = None
    date: Optional[Union[int, str]] = None
    origin: Optional[Origin] = None
    # BN1: set on derived claims - reshaped views of a named parent claim
    # (transpose, aggregation, selection). Values must be traceable to the
    # parent verbatim or by arithmetic stated in scope. Criteria in
    # ROADMAP_v2_revision_01.md section 18.
    # single parent as a string (the original s18 form) or several as a
    # list (2026-09-01, the c123 case: a derivation with three inputs -
    # an incomplete chain is no chain)
    derived_from: Optional[Union[str, List[str]]] = None
    # Lineage snapshot (owner order 2026-09-03, the Stena/Paprec linkage
    # gap): a derivation is computed against a parent AS IT READ THEN;
    # nothing re-triggered children when a parent's content changed (the
    # confirmation round turned counts into rosters and no derivation
    # noticed). parents_snapshot stores a short digest of each parent's
    # content at derivation time; the loader recomputes and warns loudly
    # on mismatch - the M5/drift pattern applied to lineage. Optional:
    # legacy derivations without it are listed by the loader as
    # unguarded, not failed.
    parents_snapshot: Optional[Dict[str, str]] = None

    def derived_parents(self) -> List[str]:
        if self.derived_from is None:
            return []
        return [self.derived_from] if isinstance(self.derived_from, str) \
            else list(self.derived_from)
    do_not_cite: bool = False

    @model_validator(mode="after")
    def _reconcile_scope(self):
        if self.perimeter is None:
            if self.scope is None:
                raise ValueError(
                    "claim %s needs a perimeter, or a scope to derive one from" % self.id
                )
            # Backward compatibility: a registry written before the split says
            # everything in one string, so the whole string is the perimeter.
            # Conservative in the right direction, since it can only over-fire.
            self.perimeter = self.scope
        if self.scope is None:
            self.scope = _join_scope(self.perimeter, self.note, self.caveats)
        return self


class UnitMixin(BaseModel):
    unit: Unit

    def cell_type(self) -> str:
        return CELL_TYPE_BY_UNIT[self.unit.value]

    def scale(self) -> float:
        return SCALE_BY_UNIT.get(self.unit.value, 1.0)


class ScalarClaim(ClaimBase, UnitMixin):
    """A single number used inside a sentence.

    `value_high` carries the upper end of a stated range. research.md states
    plenty of figures as ranges, for example a volume of 1.6 to 1.8 Mt/yr.
    Collapsing a range to a midpoint at extraction time would discard the
    uncertainty the researcher recorded on purpose.
    """

    type: Literal["scalar"] = "scalar"
    value: float
    value_high: Optional[float] = None
    # Derived-intersection family (owner ruling 2026-09-03, overlap
    # display): when a scalar COUNTS an enumerated intersection, this
    # carries the enumeration itself as ISO 3166-1 alpha-2 codes. The
    # display layer shows the codes; the count stays the claim's value;
    # the validator makes them inseparable (len == value) so display and
    # colouring can never diverge from the counted set.
    intersection_members: Optional[List[str]] = None
    # comparability_basis (owner approved 2026-09-01, revisions M1-M3):
    # the measurement basis class of this value (e.g. steel_only /
    # all_waste), drawn from the PROJECT's own enum file
    # claims/<project>/comparability_bases.yaml - the enum is
    # human-defined per project and NEVER copied between projects (M2);
    # the per-claim value is drafted at extraction and human-confirmed,
    # tier-style; no evidence -> null, never guessed. Columns that
    # compare entities enforce it: two DIFFERENT known bases in one
    # column BLOCK; a null among them WARNS for the frame-locker (M1).
    comparability_basis: Optional[str] = None

    # N27 (owner approved 2026-09-01): a one-sided open bound. "more than
    # 3 Mt" is a FLOOR, not a point value - storing it bare renders a
    # false point ("3 Mt"). floor renders "more than X", ceiling renders
    # "up to X". Mutually exclusive with value_high: a range and a
    # one-sided bound are different things (owner's words), and a claim
    # carrying both is contradictory data, not a modelling choice.
    bound: Optional[Literal["floor", "ceiling"]] = None
    # N32 (activated 2026-09-02 - the live c475 sighting: "roughly 5 Mt"
    # rendered as a precise point on the FINAL artifact): an
    # approximation is the third qualifier category. Distinct from bound
    # (an approximation is not a floor - giving c454's "roughly 10 Mt"
    # bound=floor would fabricate "more than 10 Mt"). Renders "~".
    approx: bool = False

    @model_validator(mode="after")
    def _members_match_value(self):
        if self.intersection_members is not None:
            if len(self.intersection_members) != int(self.value):
                raise ValueError(
                    "claim %s: intersection_members has %d codes but value "
                    "is %s - the display list and the counted set must be "
                    "the same set" % (self.id,
                                      len(self.intersection_members),
                                      self.value))
            bad = [c for c in self.intersection_members
                   if not (len(c) == 2 and c.isalpha() and c.isupper())]
            if bad:
                raise ValueError(
                    "claim %s: intersection_members must be ISO 3166-1 "
                    "alpha-2 codes, got %s" % (self.id, bad))
        return self

    @model_validator(mode="after")
    def _bound_excludes_range(self):
        if self.bound is not None and self.value_high is not None:
            raise ValueError(
                "claim %s carries both bound=%s and value_high - a range "
                "and a one-sided bound are different things; pick one"
                % (self.id, self.bound))
        return self

    def is_range(self) -> bool:
        return self.value_high is not None


class SeriesClaim(ClaimBase, UnitMixin):
    type: Literal["series"] = "series"
    # same field and rules as ScalarClaim.comparability_basis (M1-M3)
    comparability_basis: Optional[str] = None
    columns: List[Union[int, float, str]]
    rows: Dict[str, List[float]]
    # P0 ruling 2026-08-31 (the p08/p10 phantom-total case): rows are either
    # a DECOMPOSITION (parts of one quantity - may stack, a drawn total is
    # real) or a COMPARISON (parallel measurements of peers - may never
    # stack, a drawn total is a number that exists nowhere). None means
    # undeclared: loading stays legal, CHARTING blocks (no default - the
    # sum of five robots' packs looks exactly like a real total).
    series_kind: Optional[Literal["decomposition", "comparison"]] = None
    # waterfall (owner order 2026-09-15, standalone): the last column is a
    # think-cell total - the renderer sends the `e` cell (equals) instead of
    # the number, think-cell computes and draws the total to the baseline.
    # The number itself (start plus steps) stays in rows for the claim text.
    waterfall_total: bool = False

    @model_validator(mode="after")
    def _rows_match_columns(self):
        width = len(self.columns)
        bad = {k: len(v) for k, v in self.rows.items() if len(v) != width}
        if bad:
            raise ValueError(
                "claim %s: rows must have %d values to match columns, got %r"
                % (self.id, width, bad)
            )
        if not self.rows:
            raise ValueError("claim %s: series has no rows" % self.id)
        return self


class StatementClaim(ClaimBase):
    """A sourced assertion that carries no number.

    Section 8 of research.md is full of these. They need a source and a tier
    for the same reasons a number does, and they must reach the footnote when
    a page uses them, so they belong in the registry even though decision 3.6
    speaks only about numbers.
    """

    type: Literal["statement"] = "statement"


# ---------------------------------------------------------------------------
# 6.1b TableClaim - the full matrix (design docs/design_table_type.md,
# approved 2026-09-01; TYPES AND VALIDATION ONLY - the extraction path
# waits for the table-spec ruling, M2)
# ---------------------------------------------------------------------------

# The closed value-structure axis (design s4; M1 split 1a/1b)
CELL_KINDS = ("atom_ordered", "atom_categorical", "interval", "bound",
              "approximation", "set", "prose", "reference", "empty")

EMPTY_REASONS = ("unknown", "not_applicable", "to_be_verified")


class TableCell(BaseModel):
    """One cell. Exactly the fields its kind needs, everything else None -
    validated below, because a permissive cell is how a ninth value
    structure sneaks in without a ruling."""

    kind: Literal["atom_ordered", "atom_categorical", "interval", "bound",
                  "approximation", "set", "prose", "reference", "empty"]
    value: Optional[float] = None          # atom_ordered / interval /
    #                                        bound / approximation
    value_high: Optional[float] = None     # interval only
    bound: Optional[Literal["floor", "ceiling"]] = None  # bound only
    date: Optional[str] = None             # atom_ordered on a date domain
    label: Optional[str] = None            # atom_categorical
    members: Optional[List[str]] = None    # set
    text: Optional[str] = None             # prose
    ref: Optional[str] = None              # reference -> another claim id
    reason: Optional[Literal["unknown", "not_applicable",
                             "to_be_verified"]] = None  # empty
    # per-cell provenance (the table's own origin covers the section;
    # cells carry their line the way scalar claims do)
    origin_line: Optional[int] = None
    # per-cell evidence grade and source; None = inherit the table's
    # (approved sketch: "where applicable, per-cell source/tier" - an
    # EMR-grade cell must not ride a P2 table silently)
    tier: Optional[Tier] = None
    source: Optional[str] = None

    @model_validator(mode="after")
    def _fields_match_kind(self):
        need = {
            "atom_ordered": {"value", "date"},   # exactly one of the two
            "atom_categorical": {"label"},
            "interval": {"value", "value_high"},
            "bound": {"value", "bound"},
            "approximation": {"value"},
            "set": {"members"},
            "prose": {"text"},
            "reference": {"ref"},
            "empty": {"reason"},
        }[self.kind]
        payload = {f for f in ("value", "value_high", "bound", "date",
                               "label", "members", "text", "ref", "reason")
                   if getattr(self, f) is not None}
        if self.kind == "atom_ordered":
            if len(payload & {"value", "date"}) != 1 or payload - {"value", "date"}:
                raise ValueError(
                    "atom_ordered carries exactly one of value/date, got %s"
                    % sorted(payload))
            return self
        if payload != need:
            raise ValueError(
                "cell kind %r needs exactly %s, got %s"
                % (self.kind, sorted(need), sorted(payload)))
        if self.kind == "set" and not self.members:
            raise ValueError("set cell with no members is an EMPTY cell - "
                             "use kind empty with a reason")
        return self


class TableColumn(BaseModel):
    key: str
    label: Optional[str] = None
    # C1: the domain types the column
    domain: Literal["unit", "date", "scale", "entity_set", "prose"]
    unit: Optional[Unit] = None            # required iff domain == unit
    scale: Optional[List[str]] = None      # required iff domain == scale
    comparability_basis: Optional[str] = None
    # Owner ruling 2026-09-02 (the c465 case): a single-value column whose
    # reference target is a SERIES must declare which point it takes -
    # "latest" / "earliest" / an explicit period literal ("FY2025").
    # No declaration + series target = block, never a default. This is
    # the single-value-column rule; showing SEVERAL periods is the
    # metric x period composite-column TODO (C1), a different thing.
    series_point: Optional[str] = None
    # Owner order 2026-09-02: deterministic value-to-shade cell fill.
    # The column declares only the VALUE DOMAIN {min, max}; the hue and
    # its light/dark anchors are brand assets in mapping table_style
    # (single hue, owner-selected from the template palette). Unit
    # domain only - a shade encodes a number, nothing else.
    heatmap: Optional[Dict[str, float]] = None
    # Owner rule 2026-09-03: the display header strips the label's
    # trailing parenthetical (spec documentation, not slide copy), but a
    # READER-facing qualifier must not vanish - it moves to the
    # table-foot notes line. display_note is that qualifier: text =
    # rendered "<Header>: <note>" in the foot row; "" = deliberately
    # nothing shown (internal-pointer parentheticals); absent while the
    # label HAS a parenthetical = build warning naming the column.
    display_note: Optional[str] = None
    value_structures_allowed: List[Literal[
        "atom_ordered", "atom_categorical", "interval", "bound",
        "approximation", "set", "prose", "reference", "empty"]]

    # which kinds a domain can host at all (design s4: the two closure
    # halves - ordered-domain region forms vs unordered-domain forms)
    _DOMAIN_KINDS = {
        # Owner ruling 2026-09-03 (GAP 1+2 of the design-doc audit): a
        # direct numeric cell is a figure with NO claim lineage - it
        # bypasses tier, source, basis, magnitude AND the drift
        # snapshot, not just the magnitude check. Numbers on a table
        # reach the page as REFERENCES; date atoms are not numeric and
        # date columns are untouched.
        "unit": {"reference", "empty"},
        "date": {"atom_ordered", "interval", "bound", "reference", "empty"},
        # a SET of scale labels is legal (owner ruling 2026-09-02, the
        # Derichebourg L507 case: "runs all three modes" - axis values
        # are not mutually exclusive for diversified players; forcing an
        # atom picks whichever label appears first, a silent lie)
        "scale": {"atom_categorical", "set", "reference", "empty"},
        "entity_set": {"set", "reference", "empty"},
        "prose": {"prose", "reference", "empty"},
    }

    @model_validator(mode="after")
    def _coherent(self):
        if self.heatmap is not None:
            if self.domain != "unit":
                raise ValueError("column %r: heatmap lives on unit domains "
                                 "only - a shade encodes a number" % self.key)
            if set(self.heatmap) != {"min", "max"} \
                    or self.heatmap["min"] >= self.heatmap["max"]:
                raise ValueError("column %r: heatmap needs {min, max} with "
                                 "min < max" % self.key)
        if (self.domain == "unit") != (self.unit is not None):
            raise ValueError("column %r: unit is required exactly when "
                             "domain is 'unit'" % self.key)
        if (self.domain == "scale") != (self.scale is not None):
            raise ValueError("column %r: scale is required exactly when "
                             "domain is 'scale'" % self.key)
        bad = set(self.value_structures_allowed) - self._DOMAIN_KINDS[self.domain]
        if bad:
            if self.domain == "unit":
                raise ValueError(
                    "column %r: %s barred on a unit column - a number in "
                    "a table must have a claim; it reaches the page as a "
                    "reference, never as a direct value (owner ruling "
                    "2026-09-03)" % (self.key, sorted(bad)))
            raise ValueError(
                "column %r (domain %s) cannot host value structures %s"
                % (self.key, self.domain, sorted(bad)))
        return self


class TableRow(BaseModel):
    key: List[str]                         # C2: composite keys allowed
    cells: Dict[str, TableCell] = Field(default_factory=dict)


class TableInvariant(BaseModel):
    # C3: declared invariants; known kinds only, never free-form
    kind: Literal["sum_to_parent", "ordered_by"]
    column: str
    parent_column: Optional[str] = None    # sum_to_parent: self-referencing
    #                                        key column naming each row's parent
    descending: bool = False               # ordered_by


class TableClaim(ClaimBase):
    type: Literal["table"] = "table"
    row_vocabulary: str                    # named entity vocabulary (C2)
    row_arity: int = 1
    grouping: Optional[str] = None         # grouping column key -> bands
    columns: List[TableColumn]
    rows: List[TableRow] = Field(default_factory=list)
    invariants: List[TableInvariant] = Field(default_factory=list)
    # M5: which table SPEC this claim was extracted against, and the
    # spec's digest at extraction time - spec changes are detected the
    # chapters.yaml way (digest comparison), and the impact reporter
    # names affected entities/attributes instead of anyone rediscovering
    # them by hand
    spec_name: Optional[str] = None
    spec_digest: Optional[str] = None
    # s40 evidence-boundary note (owner 2026-09-03, GAP 4 of the audit):
    # rendered as the last segment of the table-foot notes row - what
    # scope the evidence covers, what the tiers grade, and whose
    # taxonomy the grouping bands are. No new mechanism: the foot row
    # is the carrier.
    scope_note: Optional[str] = None

    @model_validator(mode="after")
    def _table_valid(self):
        keys = [c.key for c in self.columns]
        if len(keys) != len(set(keys)):
            raise ValueError("%s: duplicate column keys" % self.id)
        cols = {c.key: c for c in self.columns}
        if self.grouping is not None and self.grouping not in cols:
            raise ValueError("%s: grouping %r is not a column"
                             % (self.id, self.grouping))
        seen_rows = set()
        for row in self.rows:
            if len(row.key) != self.row_arity:
                raise ValueError("%s: row key %s has arity %d, table "
                                 "declares %d" % (self.id, row.key,
                                                  len(row.key), self.row_arity))
            rk = tuple(row.key)
            if rk in seen_rows:
                raise ValueError("%s: duplicate row key %s" % (self.id, row.key))
            seen_rows.add(rk)
            for ck, cell in row.cells.items():
                col = cols.get(ck)
                if col is None:
                    raise ValueError("%s: row %s cites unknown column %r"
                                     % (self.id, row.key, ck))
                if cell.kind not in col.value_structures_allowed:
                    raise ValueError(
                        "%s: row %s column %r: cell kind %r not allowed "
                        "(column allows %s)"
                        % (self.id, row.key, ck, cell.kind,
                           col.value_structures_allowed))
                if cell.kind == "atom_categorical"                         and col.scale is not None                         and cell.label not in col.scale:
                    raise ValueError(
                        "%s: row %s column %r: label %r outside the "
                        "declared scale %s"
                        % (self.id, row.key, ck, cell.label, col.scale))
                if cell.kind == "set" and col.scale is not None:
                    off = sorted(set(cell.members or []) - set(col.scale))
                    if off:
                        raise ValueError(
                            "%s: row %s column %r: set member(s) %s outside "
                            "the declared scale %s"
                            % (self.id, row.key, ck, off, col.scale))
                if cell.kind == "atom_ordered" and col.domain == "date"                         and cell.date is None:
                    raise ValueError(
                        "%s: row %s column %r: date-domain atom needs date"
                        % (self.id, row.key, ck))
        for inv in self.invariants:
            if inv.column not in cols:
                raise ValueError("%s: invariant on unknown column %r"
                                 % (self.id, inv.column))
            if inv.kind == "sum_to_parent":
                if inv.parent_column is None or inv.parent_column not in cols:
                    raise ValueError(
                        "%s: sum_to_parent needs an existing parent_column"
                        % self.id)
                self._check_sum_to_parent(inv, cols)
            if inv.kind == "ordered_by":
                self._check_ordered_by(inv)
        return self

    def _numeric(self, row, colkey):
        cell = row.cells.get(colkey)
        return cell.value if cell is not None             and cell.kind in ("atom_ordered", "interval") else None

    def _check_sum_to_parent(self, inv, cols):
        # parent_column holds, per row, the row KEY (arity-1 string) of its
        # parent; a parent's value must equal the sum of its children
        # within the house tolerance (1e-3 relative, the c241 precedent)
        by_key = {tuple(r.key): r for r in self.rows}
        children: Dict[tuple, List[float]] = {}
        for r in self.rows:
            pcell = r.cells.get(inv.parent_column)
            if pcell is None or pcell.kind == "empty":
                continue
            if pcell.kind != "atom_categorical" and pcell.kind != "prose":
                # the parent pointer is a key label
                pass
            parent_label = pcell.label if pcell.kind == "atom_categorical"                 else (pcell.text if pcell.kind == "prose" else None)
            v = self._numeric(r, inv.column)
            if parent_label is None or v is None:
                continue
            children.setdefault((parent_label,), []).append(v)
        for pkey, vals in children.items():
            parent = by_key.get(pkey)
            if parent is None:
                raise ValueError(
                    "%s: sum_to_parent points at missing parent row %s"
                    % (self.id, list(pkey)))
            pv = self._numeric(parent, inv.column)
            if pv is None:
                continue
            tot = sum(vals)
            if pv and abs(tot - pv) / max(abs(pv), 1e-12) > 1e-3:
                raise ValueError(
                    "%s: sum_to_parent violated on column %r: parent %s "
                    "= %g but children sum to %g"
                    % (self.id, inv.column, list(pkey), pv, tot))

    def _check_ordered_by(self, inv):
        vals = [self._numeric(r, inv.column) for r in self.rows]
        vals = [v for v in vals if v is not None]
        ordered = all(a >= b for a, b in zip(vals, vals[1:]))             if inv.descending else all(a <= b for a, b in zip(vals, vals[1:]))
        if not ordered:
            raise ValueError(
                "%s: ordered_by violated on column %r (descending=%s)"
                % (self.id, inv.column, inv.descending))


Claim = Union[ScalarClaim, SeriesClaim, StatementClaim, TableClaim]


# ---------------------------------------------------------------------------
# 6.2 PageSpec
# ---------------------------------------------------------------------------


class ClaimRef(BaseModel):
    """A slot whose content comes from a claim rather than from prose."""

    claim: str
    # category label -> theme colour role (accent1..6, dk1, dk2, lt1, lt2);
    # the chart's cells of that category carry the colour into the .ppttc
    # (owner ruling 2026-09-13, standalone series colors)
    colors: Optional[Dict[str, str]] = None
    # forecast columns (owner order 2026-09-16): from this category on the
    # points print lighter and their labels turn dk1 (build_page, standalone)
    forecast_from: Optional[str] = None
    # waterfall colours by meaning (owner order 2026-09-16): roles {ends, up,
    # down} and one sign per step ("start", "+", "-", "end"); build_page
    # writes them on the chart's data points (standalone)
    waterfall_colors: Optional[Dict[str, Any]] = None


class TextRun(BaseModel):
    """One run inside a paragraph.

    `href` turns it into a hyperlink. `superscript` raises the run's baseline,
    which is how a footnote marker is rendered: the marker has to be its own
    run because baseline is a run-level property in OOXML.
    """

    text: str
    href: Optional[str] = None
    superscript: bool = False


class TextBlock(BaseModel):
    """One paragraph in a structured text slot.

    `style` names a paragraph prototype that postprocess harvests from the
    template shape: `head` carries a bullet, `body` does not, `gap` is empty.
    Row bodies (profile_row_stack, owner ruling 2026-09-14) use four more:
    `sub` (bold subhead, no bullet), `bullet` (regular bullet), `check`
    (Wingdings tick), `cross` (x glyph); postprocess synthesises a missing
    prototype from the shape's own paragraphs.
    """

    style: Literal["head", "body", "gap", "sub", "bullet", "check", "cross"] = "body"
    # list level of a bullet (2026-09-16): 1 = a second-level bullet under a
    # head, indented one step further than the head's own glyph (the chart
    # rail); None or 0 = the template's first level (column bodies, row bodies)
    level: Optional[int] = None
    # run size and weight the block sets (the chart header's two lines, 2026-09-15)
    size_pt: Optional[float] = None
    bold: Optional[bool] = None
    text: Optional[str] = None
    runs: Optional[List[TextRun]] = None
    claim: Optional[str] = None

    @model_validator(mode="after")
    def _one_content_source(self):
        if self.style == "gap":
            return self
        if self.text is None and self.runs is None:
            raise ValueError("block with style %r needs text or runs" % self.style)
        if self.text is not None and self.runs is not None:
            raise ValueError("block carries both text and runs, pick one")
        return self


SlotValue = Union[str, ClaimRef, List[TextBlock]]


class Genre(str, Enum):
    PROPOSAL = "proposal"
    PITCH = "pitch"
    REPORT = "report"
    UPDATE = "update"


class Audience(str, Enum):
    """Who reads the output. Decides whether the P3 gate blocks or warns."""

    CLIENT = "client"
    INTERNAL = "internal"


class SuppressNote(BaseModel):
    """Page-level exception to a mandatory-print note (owner ruling (c),
    2026-09-03): the consultant's judgement is usually about THIS page's
    context, so the default carrier is the page, not the claim. Audit
    fields are required - especially note_text, the VERBATIM note as it
    read when the judgement was made: qualifications get rewritten, and
    six months later nobody knows which wording was suppressed. A
    mismatch with the claim's current note BLOCKS (the judgement was
    about a different sentence - re-confirm or drop the exception)."""
    claim: str
    reason: str
    by: str
    at: str          # date of the ruling, human-written
    note_text: str   # the note VERBATIM at suppression time


class PageSpec(BaseModel):
    # Element-count parameters for layouts that support them (BE4/BG1):
    # {"columns": 2} on headed_columns, {"rows": 3} on labeled_row_stack.
    # Validated by engine/layout_params.py against the layout's params block
    # in mapping.yaml; absent means the template's factory count (no-op).
    layout_params: Optional[Dict[str, int]] = None
    # BQ2-4: the one idea this page argues, set before anything was
    # written. Stored for audit and as the anchor for a future gate that
    # checks the rendered title has not drifted from the thesis.
    thesis: Optional[str] = None
    # Owner ruling 2026-09-09: the layout choice is recorded with the page -
    # the argument shape it was chosen for (config/argument_shapes.yaml
    # vocabulary, or chart_picker's thesis_shape on A pages) and the
    # one-sentence reason. Record only; no gate reads them.
    argument_shape: Optional[str] = None
    layout_reason: Optional[str] = None
    # Content font size chosen for the page (owner ruling 2026-09-10,
    # standalone): the largest size in the typography band at which every
    # body slot fits; stamped on body slots that declare no size of their
    # own. None = template inheritance (the deck path never sets it).
    content_pt: Optional[float] = None
    # The slot keys that size applies to: the page's content band as the
    # typography gate censuses it - body roles plus any undeclared text
    # slot whose template runs ship an explicit size inside the band
    # (table_block headers and rail). None = body roles only.
    content_slots: Optional[List[str]] = None
    # Template shapes this page does not use (table_block rows beyond the
    # table's row count and their separators); removed on build.
    remove_shapes: List[str] = Field(default_factory=list)
    # Shape geometry the page sets (EMU, keys left/top/width/height) -
    # the table_block rail shrinks to the last used row.
    geometry: Dict[str, Dict[str, int]] = Field(default_factory=dict)
    # Per-shape text formatting the page sets (table_block cells, 2026-09-11):
    # plain (bold off, text colour tx1, no fill), no_bullet, anchor ("t").
    text_format: Dict[str, Dict[str, Any]] = Field(default_factory=dict)
    # A page_intent table unit rendered as a native PowerPoint table on a
    # table_region layout (standalone, 2026-09-11): id, row_header,
    # col_labels, row_labels, cells (fragments per cell), numbered,
    # highlight_col {col, label}, shade_row, claim. Geometry is computed
    # from the content at build time. None on every deck-path page.
    content_table: Optional[Dict[str, Any]] = None
    # The page's notes, in the order a reader meets them (Seb, 2026-10-08).
    # The footnote prints them "1. 2. 3." after the sources line and the page
    # raises the matching figure where each one applies. A raised figure on a
    # DWDG page means a note and never a source.
    numbered_notes: List[str] = Field(default_factory=list)
    # The series locator strip (owner order 2026-10-12): {members: [short
    # names in plan order], current: 1-based index of this page}. Set only
    # for a page built with plan_page against a CONFIRMED plan whose row
    # carries a series. The layout's own series_strip block in the mapping
    # gives the band; the title box gives the left edge and the width.
    series_strip: Optional[Dict[str, Any]] = None
    # think-cell chart labels rewritten after the fill (standalone, 2026-09-15):
    # decimals, percentages, series_names, series, columns, values, totals,
    # notes - the plan engine/page_intent decided from the series unit; applied
    # and read back by engine/chart_labels in build_page. None on deck-path pages.
    chart_labels: Optional[Dict[str, Any]] = None
    # Solid fills the page sets on template shapes, by theme role
    # (profile_row_stack row labels in emphasis order, 2026-09-14).
    shape_fills: Dict[str, str] = Field(default_factory=dict)
    # The footer rule's y on the page's layout and the margin body groups
    # keep above it (standalone geometry, 2026-09-15); the row stack ends
    # footer_rule_emu - bottom_margin_emu.
    footer_rule_emu: Optional[int] = None
    bottom_margin_emu: Optional[int] = None
    # Template shapes cloned for a page that needs more of them than the
    # master carries (a fifth profile row): [{"from": name, "to": name}].
    clone_shapes: List[Dict[str, str]] = Field(default_factory=list)
    # Template furniture that belongs to a text block and travels with it when
    # the body moves (owner order 2026-09-22): [{name, was_top, top}]. Keyed by
    # name AND the template top because the master gives all three hairlines of
    # headed_columns one name; every shape matching the pair takes the move.
    shift_shapes: List[Dict[str, Any]] = Field(default_factory=list)
    # Sentences kept in an outside author's wording (owner order 2026-09-22):
    # [{text, source}]. The house-style rules are not applied to them and the
    # gate report says so; the page_intent refuses any quote whose source is
    # not cited on the page, so the footnote always carries the attribution.
    verbatim: List[Dict[str, str]] = Field(default_factory=list)

    layout: str
    genre: Genre
    title: str
    slots: Dict[str, SlotValue]
    footnote: Union[Literal["auto"], str] = "auto"
    # The page's declared claim list (write_spec's --use). Ruled 2026-08-31:
    # the footnote derives from this list as well as from inline {{}}
    # references, because text layouts carry plain-string slots that cannot
    # declare a claim per block. The cost, accepted and documented: a
    # declared-only claim gets a page-level sources entry, not a
    # sentence-level marker.
    claims: List[str] = Field(default_factory=list)
    audience: Audience = Audience.CLIENT
    # page-level mandatory-note exceptions, owner ruling (c) 2026-09-03
    suppress_notes: List[SuppressNote] = Field(default_factory=list)


# ---------------------------------------------------------------------------
# 6.3 LayoutMapping
# ---------------------------------------------------------------------------


class StackFrom(str, Enum):
    """Where the first claim row lands in a stacked chart.

    Phase 0 finding F3: think-cell renders datasheet row 1 at the top of the
    stack. Analysts write claim rows largest first, which should sit at the
    bottom. `bottom` therefore reverses the row order on the way out.
    """

    TOP = "top"
    BOTTOM = "bottom"


class ChartElement(BaseModel):
    kind: Literal["chart"] = "chart"
    tc_name: str
    chart_type: str
    order: Optional[int] = None
    # A think-cell chart regenerates its own labels, so a marker cannot be
    # placed inside it. This names the text slot that carries the chart's
    # marker instead, normally the header sitting above it.
    marker_slot: Optional[str] = None
    stack_from: StackFrom = StackFrom.TOP
    # AS-BUILT series capacity of the template's placeholder chart, where
    # measured. Found live (Forvia p07, 2026-08-31): think-cell does not
    # grow chart_full's charts beyond their placeholder series count and
    # DROPS overflow rows silently - chart-data-applied catches it after
    # the fill, this field blocks it before. None = capacity unmeasured
    # (growth observed to work on column_simple, so absence is not a cap).
    max_series: Optional[int] = None
    role: Optional[str] = None


class TextElement(BaseModel):
    kind: Literal["text"] = "text"
    shape_name: str
    # Reading order on the finished slide. Footnote numbers are assigned in
    # this order, so that a reader meeting marker 2 has already met marker 1.
    order: Optional[int] = None
    max_chars: Optional[int] = None
    max_lines: Optional[int] = None
    chars_per_line: Optional[int] = None
    role: Optional[str] = None
    # Box width the standalone path writes and fits against (owner ruling
    # 2026-09-10: the footnote's right edge must stop before the copyright
    # line; the mapping carries the corrected width, the master is not touched).
    width_emu: Optional[int] = None
    # Free-text guidance that rides into the writer payload for this slot
    # (A5: the rank-label instruction on labeled_row_stack's row labels).
    # Machine-checkable consequences of a note belong in a gate; the note
    # itself is how the writer learns the rule BEFORE the gate fires.
    note: Optional[str] = None
    # Explicit run size stamped by postprocess AFTER filling (owner
    # 2026-09-03: the footer must be WRITTEN 8pt, never inherited from a
    # placeholder that happens to be 8pt).
    font_size: Optional[float] = None
    # Element key of a sibling slot whose bulleted-head prototype donates
    # bullet properties when THIS slot's own paragraphs offer none (owner
    # order 2026-08-31, the p15 slot_main case: the template marks main's
    # hierarchy by size only, and the correct bullet form lives on the
    # sidebar). Declared per slot in the mapping - postprocess never
    # guesses a donor.
    bullets_from: Optional[str] = None
    # the element's shape is cloned at build time from another element's
    # (a fifth profile row, 2026-09-15); absent from the template otherwise
    clone_of: Optional[str] = None
    # The size the template's paragraph spacing was set for (owner order
    # 2026-10-06). main_with_sidebar's main body carries 12 pt after every
    # paragraph at 14 pt text; held fixed, a step down the size ladder
    # bought almost no room and the ladder collapsed to its two ends. Where
    # this is declared the spacing scales with the content size, in the
    # line model and on the page, so 13 pt text carries 11.1 pt of spacing.
    spacing_ref_pt: Optional[float] = None


class TableRegionElement(BaseModel):
    # data_table layout (design_table_layout.md s1): a rectangle in the
    # master that only DECLARES the table's area. The builder reads its
    # xfrm, deletes it, and constructs a native table in its place -
    # geometry lives in the master where a hand can tune it.
    kind: Literal["table_region"] = "table_region"
    shape_name: str
    role: Optional[str] = None


Element = Union[ChartElement, TextElement, TableRegionElement]


class LayoutMapping(BaseModel):
    template_file: str
    elements: Dict[str, Element] = Field(default_factory=dict)
    # documentation-plus block (shapes no pipeline pass FILLS); one key is
    # machine-read: manual.blank_on_build lists shape names postprocess
    # clears on every build (P1 ruling 2026-08-31)
    manual: Optional[Dict] = None
    # Content-driven row-stack geometry (owner ruling 2026-09-07, plan
    # 1+3 for profile_row_stack): rows = [[label_key, body_key], ...],
    # gap_emu, headroom_lines, font_pt, inset_emu. build_page recomputes
    # each row's height from the line estimate and re-stacks; overflow
    # past the footnote band refuses loudly.
    row_stack: Optional[Dict] = None
    # table_block row structure (2026-09-10/11): rows -> cells/separator,
    # rail_group, rail_separator, label_column, plain_columns; read by the
    # page_intent generator only
    table_rows: Optional[Dict] = None

    def blank_on_build(self) -> List[str]:
        rows = (self.manual or {}).get("blank_on_build") or []
        return [r["shape_name"] if isinstance(r, dict) else r for r in rows]

    def remove_on_build(self) -> List[str]:
        """Shape names postprocess DELETES on every build (owner ruling
        2026-08-31): template decoration with semantic content that no
        pipeline pass selects (the headed_columns icons - chip/person/
        cloud regardless of what the columns say). Blanking cannot help,
        these are pictures; carrying them ships wrong meaning. Deletion
        stands until an icon library with selection criteria exists
        (a wrong icon is worse than none)."""
        rows = (self.manual or {}).get("remove_on_build") or []
        return [r["shape_name"] if isinstance(r, dict) else r for r in rows]

    def chart_elements(self) -> Dict[str, ChartElement]:
        return {k: v for k, v in self.elements.items() if isinstance(v, ChartElement)}

    def text_elements(self) -> Dict[str, TextElement]:
        return {k: v for k, v in self.elements.items() if isinstance(v, TextElement)}

    def table_region(self) -> Optional["TableRegionElement"]:
        for v in self.elements.values():
            if isinstance(v, TableRegionElement):
                return v
        return None


class BrandPack(BaseModel):
    layouts: Dict[str, LayoutMapping]

    def require(self, layout: str) -> LayoutMapping:
        if layout not in self.layouts:
            raise KeyError(
                "layout %r not in brand pack; known layouts: %s"
                % (layout, sorted(self.layouts))
            )
        return self.layouts[layout]


# ---------------------------------------------------------------------------
# Gate reporting
# ---------------------------------------------------------------------------


class Severity(str, Enum):
    BLOCK = "block"
    WARNING = "warning"


class Finding(BaseModel):
    rule: str
    severity: Severity
    message: str
    where: Optional[str] = None


class Report(BaseModel):
    findings: List[Finding] = Field(default_factory=list)

    def blocks(self) -> List[Finding]:
        return [f for f in self.findings if f.severity is Severity.BLOCK]

    def warnings(self) -> List[Finding]:
        return [f for f in self.findings if f.severity is Severity.WARNING]

    def ok(self) -> bool:
        return not self.blocks()

    def add(self, rule: str, severity: Severity, message: str, where: Optional[str] = None):
        self.findings.append(
            Finding(rule=rule, severity=severity, message=message, where=where)
        )
