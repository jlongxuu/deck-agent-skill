"""s21 cases for gate-side text assembly (the p06 case, 2026-08-31).

The scope-conflict rule's unit is the SENTENCE (engine/llm.py contract
line 6). The writer retry loop checks each authored string; the gate
checks _slot_texts. If the gate joins separate block entries into one
un-terminated string, it manufactures a "sentence" the writer never
wrote and the retry loop can never fix - the page fails the same way on
every rerun. These cases pin the ruled semantics on both sides.
"""
import sys
from types import SimpleNamespace

sys.path.insert(0, ".")
from engine.gates import _slot_texts
from engine.resolve import detect_conflicts, SENTENCE_SPLIT

# The client registry and research file this suite used to open are not in
# the repository (owner order 2026-10-07): they carry a real project's
# companies, people and deal terms. qa/fixtures/claims_demo and
# qa/fixtures/research_demo.md are the same files with the organisations
# renamed Company A, B, C..., the people removed and the deal detail
# neutralised; every field, level and entry count is identical, so this
# suite checks exactly what it checked before.
FIXTURE_CLAIMS = "qa/fixtures/claims_demo"
FIXTURE_RESEARCH = "qa/fixtures/research_demo.md"

PERIMETERS = {
    "c218": "Kenitra plant only",
    "c130": "Metalimpex Maroc volumes",
}


def conflicts_in(text):
    out = []
    for sentence in SENTENCE_SPLIT.split(text):
        out.extend(detect_conflicts(sentence, PERIMETERS))
    return out


def main():
    failed = 0

    # must-pass: two separate block entries (head, then body), each with
    # one perimeter, no trailing period on the head - the live p06 shape
    spec = SimpleNamespace(title="t", thesis=None, slots={"insights": [
        {"style": "head", "text": "Kenitra takes Morocco to {{c218}} units"},
        {"style": "body", "text": "Tangier already handles {{c130}} a year."},
    ]})
    if conflicts_in(_slot_texts(spec)["insights"]):
        print("FALSE-POSITIVE: separate blocks merged into one sentence")
        failed += 1

    # must-catch: both references genuinely in one entry's sentence
    spec = SimpleNamespace(title="t", thesis=None, slots={"insights": [
        {"style": "body",
         "text": "Kenitra reaches {{c218}} while Tangier does {{c130}}."},
    ]})
    if not conflicts_in(_slot_texts(spec)["insights"]):
        print("MISS: one-sentence perimeter mix not caught"); failed += 1

    # must-catch: runs of ONE block are fragments of one visual line -
    # a mix across runs is a mix within one sentence
    spec = SimpleNamespace(title="t", thesis=None, slots={"insights": [
        {"style": "body", "runs": [
            {"text": "Kenitra reaches {{c218}} while"},
            {"text": "Tangier does {{c130}}"},
        ]},
    ]})
    if not conflicts_in(_slot_texts(spec)["insights"]):
        print("MISS: perimeter mix across runs of one block not caught")
        failed += 1

    # must-pass: plain-string slot untouched by the join
    spec = SimpleNamespace(title="t", thesis=None,
                           slots={"body": "One perimeter {{c218}} only."})
    if conflicts_in(_slot_texts(spec)["body"]):
        print("FALSE-POSITIVE: plain slot"); failed += 1

    
# column comparability (owner plan approved 2026-09-01, M1 grades).
    # Must-catch = the reference deck page-9 Revenue column replayed.
    from engine.gates import run_gates
    from engine.research import load_registry as _lr9
    from schemas.models import (PageSpec as _PS9, Audience as _Aud9,
                                ScalarClaim as _SC9, Tier as _T9,
                                Unit as _U9)
    _reg9 = _lr9(FIXTURE_CLAIMS)
    def _mk(cid, value, unit, basis):
        return _SC9(id=cid, type="scalar", text="t", value=value, unit=unit,
                    tier=_T9.T2, perimeter="p", source="k",
                    comparability_basis=basis)
    _reg9.claims["c9x"] = _mk("c9x", 5.11, _U9.MT, "ferrous_plus_nf")
    _reg9.claims["c9y"] = _mk("c9y", 6.5, _U9.MT, "steel_only")
    _reg9.claims["c9y2"] = _mk("c9y2", 1.0, _U9.MT, "steel_only")
    _reg9.claims["c9z"] = _mk("c9z", 15.0, _U9.MT, "all_waste")
    _reg9.claims["c9n"] = _mk("c9n", 1.18, _U9.MT, None)
    _reg9.claims["c9e"] = _mk("c9e", 2.8e9, _U9.EUR, None)
    def _spec9(cells):
        slots = {"h1": "x", "rail": "r"}
        slots.update(cells)
        return _PS9(layout="table_block", genre="proposal",
                    audience=_Aud9.CLIENT, title="t", thesis=None,
                    slots=slots, claims=[])
    _rep = run_gates(_spec9({"r1_mat1": "{{c9x}}", "r2_mat1": "{{c9y}}",
                             "r3_mat1": "{{c9z}}"}), _reg9)
    if not any(f.rule == "column-basis-conflict" for f in _rep.blocks()):
        print("MISS: mixed bases in one column not blocked"); failed += 1
    _rep = run_gates(_spec9({"r1_mat1": "{{c9x}}", "r2_mat1": "{{c9e}}"}), _reg9)
    if not any(f.rule == "column-unit-mix" for f in _rep.blocks()):
        print("MISS: mixed units in one column not blocked"); failed += 1
    _rep = run_gates(_spec9({"r1_mat1": "{{c9y}}", "r2_mat1": "{{c9y2}}"}), _reg9)
    if any(f.rule.startswith("column-") for f in _rep.blocks()):
        print("FALSE-POSITIVE: single-basis column blocked"); failed += 1
    _rep = run_gates(_spec9({"r1_mat1": "{{c9y}}", "r2_mat1": "{{c9y2}}",
                             "r3_mat1": "{{c9n}}"}), _reg9)
    _w = [f for f in _rep.warnings() if f.rule == "column-basis-unknown"]
    if not (_w and "r3_mat1=c9n" in _w[0].message):
        print("MISS: null basis did not warn naming the cell"); failed += 1
    if any(f.rule == "column-basis-conflict" for f in _rep.blocks()):
        print("MISS: null treated as a conflict (M1 says warn)"); failed += 1

    if failed:
        print("selftest_gates: FAIL (%d)" % failed); return 1
    # mandatory-note suppression, owner ruling (c) 2026-09-03: a page
    # exception with matching note_text silences the gate; a stale or
    # uncited exception BLOCKS instead of silently applying
    from engine.gates import gate_mandatory_notes
    from schemas.models import PageSpec, Report, SuppressNote

    def check(name, ok):
        nonlocal failed
        print(("ok   " if ok else "MISS ") + name)
        failed += 0 if ok else 1

    class _FReg:
        def __init__(self, claims): self._c = claims
        def get(self, cid): return self._c.get(cid)
    note = "Both figures are in circulation: date whichever is printed"
    reg = _FReg({"c416": SimpleNamespace(note=note)})
    def mkspec(sups):
        return PageSpec(layout="data_table", genre="proposal",
                        title="t", slots={}, footnote="no notes here",
                        audience="internal", suppress_notes=sups)
    r = Report()
    gate_mandatory_notes(mkspec([]), reg, ["c416"], r)
    check("mandatory note absent from footnote blocks",
          any(f.rule == "mandatory-note-missing" for f in r.blocks()))
    r = Report()
    gate_mandatory_notes(mkspec([SuppressNote(
        claim="c416", reason="page context", by="jialong",
        at="2026-09-03", note_text=note)]), reg, ["c416"], r)
    check("valid suppression silences the gate", r.ok())
    r = Report()
    gate_mandatory_notes(mkspec([SuppressNote(
        claim="c416", reason="page context", by="jialong",
        at="2026-09-03", note_text="an OLD wording of the note")]),
        reg, ["c416"], r)
    check("stale note_text blocks (judgement was about another sentence)",
          any(f.rule == "suppress-note-stale" for f in r.blocks()))
    r = Report()
    gate_mandatory_notes(mkspec([SuppressNote(
        claim="c999", reason="x", by="j", at="2026-09-03",
        note_text=note)]), reg, ["c416"], r)
    check("suppressing an uncited claim blocks",
          any(f.rule == "suppress-note-invalid" for f in r.blocks()))

    # title meta prohibition mechanized (owner 2026-09-03: the verbally
    # forbidden phrase survived ~15 rebuilds - verbal rules need gates)
    from engine.gates import gate_title_no_meta
    r = Report()
    bad = mkspec([]); bad.title = ("European competitor board "
                                   "(mechanism check, not a deliverable)")
    gate_title_no_meta(bad, reg, r)
    check("meta commentary in a title blocks",
          any(f.rule == "title-carries-status" for f in r.blocks()))
    r = Report()
    ok2 = mkspec([]); ok2.title = "European competitor board, rebuilt from confirmed claims"
    gate_title_no_meta(ok2, reg, r)
    check("clean title passes the meta gate", r.ok())

    # typography gate (owner 2026-09-03: sizes were a spoken rule while
    # 8.5/9/8 shipped for rounds). Synthetic cases per s21.
    import tempfile as _tf
    from pptx import Presentation as _P
    from pptx.util import Emu as _E, Pt as _Pt
    from qa.qa_typography import check_typography
    import yaml as _yaml
    _map = _tf.mktemp(suffix=".yaml")
    open(_map, "w").write(_yaml.safe_dump({
        "typography": {"content_pt": {"min": 11, "max": 14}, "footer_pt": 8},
        "layouts": {"lay": {"elements": {
            "title": {"kind": "text", "shape_name": "slot_title",
                      "role": "page_title"},
            "footnote": {"kind": "text", "shape_name": "slot_footnote",
                         "role": "footnote"}}}}}))
    def _mkpage(content_pts, footer_pt, explicit=True):
        prs = _P(); sl = prs.slides.add_slide(prs.slide_layouts[6])
        y = 0
        for ptv in content_pts:
            bx = sl.shapes.add_textbox(_E(0), _E(y), _E(3000000), _E(400000))
            bx.name = "body%d" % y; y += 500000
            r = bx.text_frame.paragraphs[0].add_run(); r.text = "content"
            if explicit: r.font.size = _Pt(ptv)
        fx = sl.shapes.add_textbox(_E(0), _E(6000000), _E(3000000), _E(300000))
        fx.name = "slot_footnote"
        r = fx.text_frame.paragraphs[0].add_run(); r.text = "Sources: x"
        if footer_pt: r.font.size = _Pt(footer_pt)
        f = _tf.mktemp(suffix=".pptx"); prs.save(f); return f
    pr, n, sz, unres = check_typography(_mkpage([12], 8), _map, "lay")
    check("clean page passes typography", not pr and n >= 2)
    pr, n, sz, unres = check_typography(_mkpage([8.5], 8), _map, "lay")
    check("content below the band blocks",
          any("outside the 11-14pt band" in x for x in pr))
    pr, n, sz, unres = check_typography(_mkpage([12, 13], 8), _map, "lay")
    check("mixed content sizes block",
          any("mixes 2 content sizes" in x for x in pr))
    pr, n, sz, unres = check_typography(_mkpage([12], None), _map, "lay")
    check("inherited (unset) footer size blocks",
          any("NO explicit size" in x for x in pr))
    pr, n, sz, unres = check_typography(_mkpage([12], 9), _map, "lay")
    check("wrong footer size blocks",
          any("footer is fixed at" in x for x in pr))

    # jurisdiction (owner ruling 2026-09-04): scope = pipeline-written
    # slots only; tc-internal / template-fixed text exempt
    pr, n, sz, unres = check_typography(
        _mkpage([8.5], 8), _map, "lay", scope={"slot_footnote"})
    check("out-of-scope violation is NOT blocked (jurisdiction)",
          not [x for x in pr if "outside" in x])
    pr, n, sz, unres = check_typography(
        _mkpage([8.5], 8), _map, "lay", scope={"body0", "slot_footnote"})
    check("in-scope violation still blocks under jurisdiction",
          any("outside the 11-14pt band" in x for x in pr))

    # a U+200B clearing run carries no typography
    from pptx import Presentation as _P2
    prs = _P2(); sl = prs.slides.add_slide(prs.slide_layouts[6])
    bx = sl.shapes.add_textbox(_E(0), _E(0), _E(3000000), _E(400000))
    bx.name = "cleared"; r = bx.text_frame.paragraphs[0].add_run()
    r.text = "\u200b"; r.font.size = _Pt(8)
    fx = sl.shapes.add_textbox(_E(0), _E(6000000), _E(3000000), _E(300000))
    fx.name = "slot_footnote"
    r = fx.text_frame.paragraphs[0].add_run(); r.text = "Sources: x"
    r.font.size = _Pt(8)
    f = _tf.mktemp(suffix=".pptx"); prs.save(f)
    pr, n, sz, unres = check_typography(f, _map, "lay")
    check("U+200B clearing run carries no typography", not pr)

    # mapping-declared size: a run without the declared explicit size
    # is a stamping failure; inherited content with NO declaration is
    # counted, not blocked (blocking it would be a false positive)
    _map2 = _tf.mktemp(suffix=".yaml")
    open(_map2, "w").write(_yaml.safe_dump({
        "typography": {"content_pt": {"min": 11, "max": 14}, "footer_pt": 8},
        "layouts": {"lay": {"elements": {
            "body": {"kind": "text", "shape_name": "body0",
                     "role": "body", "font_size": 12},
            "footnote": {"kind": "text", "shape_name": "slot_footnote",
                         "role": "footnote"}}}}}))
    pr, n, sz, unres = check_typography(
        _mkpage([12], 8, explicit=False), _map2, "lay")
    check("declared size but unstamped run blocks",
          any("stamping failed" in x for x in pr))
    pr, n, sz, unres = check_typography(
        _mkpage([12], 8, explicit=False), _map, "lay")
    check("inherited content w/o declaration counts, not blocks",
          unres == 1 and not [x for x in pr if "body0" in x])

    # a DECLARED second size is design, not an accidental mix: it is
    # verified against the declaration + band but leaves the census
    _map3 = _tf.mktemp(suffix=".yaml")
    open(_map3, "w").write(_yaml.safe_dump({
        "typography": {"content_pt": {"min": 11, "max": 14}, "footer_pt": 8},
        "layouts": {"lay": {"elements": {
            "chip": {"kind": "text", "shape_name": "body0",
                     "role": "case_number", "font_size": 11},
            "footnote": {"kind": "text", "shape_name": "slot_footnote",
                         "role": "footnote"}}}}}))
    pr, n, sz, unres = check_typography(_mkpage([11, 12], 8), _map3, "lay")
    check("declared second size passes (design, not accidental mix)",
          not pr and sz == [12.0])
    pr, n, sz, unres = check_typography(_mkpage([9, 12], 8), _map3, "lay")
    check("declared-size mismatch still blocks",
          any("mapping declares" in x for x in pr))

    # footnote sentence-level dedup (owner order 2026-09-07, p05 triple)
    from engine.resolve import build_footnote as _bf
    from schemas.models import ScalarClaim as _SCn, Tier as _Tn, Unit as _Un
    import types as _tn
    def _mkn(cid, note):
        return _SCn(id=cid, type="scalar", text="t", value=1.0, unit=_Un.MT,
                    tier=_Tn.T2, perimeter="p", source="k", note=note)
    _regn = _tn.SimpleNamespace(
        claims={"n1": _mkn("n1", "Shared boilerplate sentence. Tail one"),
                "n2": _mkn("n2", "Shared boilerplate sentence. Tail two"),
                "n3": _mkn("n3", "Shared boilerplate sentence")},
        sources={"k": _tn.SimpleNamespace(key="k", label="K", url=None)},
        get=lambda cid: _regn.claims.get(cid))
    _regn.get = _regn.claims.get
    try:
        _blocks = _bf(["n1", "n2", "n3"], _regn)
        _txt = " ".join(b.get("text", "") for b in _blocks if isinstance(b, dict))
        check("shared sentence prints once",
              _txt.count("Shared boilerplate sentence") == 1)
        check("distinct tails both survive",
              "Tail one" in _txt and "Tail two" in _txt)
    except Exception as e:
        check("footnote dedup harness runs (%s)" % e, False)

    # role bands (owner ruling 2026-09-06, p24): a role may declare its
    # own exact size; verified against the declaration, out of the
    # content census; anything outside the role stays under 11-14
    _map5 = _tf.mktemp(suffix=".yaml")
    open(_map5, "w").write(_yaml.safe_dump({
        "typography": {"content_pt": {"min": 11, "max": 14}, "footer_pt": 8},
        "layouts": {"lay": {
            "role_bands": {"person_card": 10},
            "elements": {
                "card": {"kind": "text", "shape_name": "body0",
                         "role": "person_card"},
                "footnote": {"kind": "text", "shape_name": "slot_footnote",
                             "role": "footnote"}}}}}))
    pr, n, sz, unres = check_typography(_mkpage([10], 8), _map5, "lay")
    check("role-band 10pt passes on its role's shape", not pr)
    pr, n, sz, unres = check_typography(_mkpage([12], 8), _map5, "lay")
    check("role-band shape at a NON-declared size blocks",
          any("declares exactly" in x for x in pr))
    _map6 = _tf.mktemp(suffix=".yaml")
    open(_map6, "w").write(_yaml.safe_dump({
        "typography": {"content_pt": {"min": 11, "max": 14}, "footer_pt": 8},
        "layouts": {"lay": {
            "role_bands": {"person_card": 10},
            "elements": {
                "other": {"kind": "text", "shape_name": "body0",
                          "role": "plain_body"},
                "footnote": {"kind": "text", "shape_name": "slot_footnote",
                             "role": "footnote"}}}}}))
    pr, n, sz, unres = check_typography(_mkpage([10], 8), _map6, "lay")
    check("10pt OUTSIDE the declared role still blocks (band scoped)",
          any("outside the 11-14pt band" in x for x in pr))

    # footer-family roles + in-table note row (owner ruling 2026-09-04)
    _map4 = _tf.mktemp(suffix=".yaml")
    open(_map4, "w").write(_yaml.safe_dump({
        "typography": {"content_pt": {"min": 11, "max": 14}, "footer_pt": 8,
                       "footer_roles": ["footnote", "rating_legend"]},
        "layouts": {"lay": {"elements": {
            "legend": {"kind": "text", "shape_name": "body0",
                       "role": "rating_legend", "font_size": 8},
            "footnote": {"kind": "text", "shape_name": "slot_footnote",
                         "role": "footnote"}}}}}))
    pr, n, sz, unres = check_typography(_mkpage([8], 8), _map4, "lay")
    check("footer-family role at explicit 8pt passes", not pr)
    pr, n, sz, unres = check_typography(_mkpage([11], 8), _map4, "lay")
    check("footer-family role not at 8pt blocks",
          any("footer is fixed at" in x for x in pr))

    def _mktable(note_pt):
        prs = _P(); sl = prs.slides.add_slide(prs.slide_layouts[6])
        gf = sl.shapes.add_table(3, 3, _E(0), _E(0), _E(4000000), _E(1200000))
        gf._element.graphic.graphicData.tbl  # touch
        tb = gf.table
        for c in range(3):
            r = tb.cell(0, c).text_frame.paragraphs[0].add_run()
            r.text = "h%d" % c; r.font.size = _Pt(11)
            r = tb.cell(1, c).text_frame.paragraphs[0].add_run()
            r.text = "d%d" % c; r.font.size = _Pt(11)
        tb.cell(2, 0).merge(tb.cell(2, 2))
        r = tb.cell(2, 0).text_frame.paragraphs[0].add_run()
        r.text = "note: unit basis"; r.font.size = _Pt(note_pt)
        gf.name = "table_x"
        fx = sl.shapes.add_textbox(_E(0), _E(6000000), _E(3000000), _E(300000))
        fx.name = "slot_footnote"
        r = fx.text_frame.paragraphs[0].add_run(); r.text = "Sources: x"
        r.font.size = _Pt(8)
        f = _tf.mktemp(suffix=".pptx"); prs.save(f); return f
    pr, n, sz, unres = check_typography(_mktable(8), _map, "lay",
                                        scope={"table_x", "slot_footnote"})
    check("in-table note row at 8pt passes as footer-class", not pr)
    pr, n, sz, unres = check_typography(_mktable(11), _map, "lay",
                                        scope={"table_x", "slot_footnote"})
    check("in-table note row not at 8pt blocks",
          any("footer is fixed at" in x for x in pr))

    # internal-process language gate (owner hard rule, 2026-09-04)
    from qa.qa_language import check_internal_language
    def _mktext(*texts):
        prs = _P(); sl = prs.slides.add_slide(prs.slide_layouts[6])
        for i, t in enumerate(texts):
            bx = sl.shapes.add_textbox(_E(0), _E(i * 500000),
                                       _E(6000000), _E(400000))
            bx.name = "t%d" % i
            r = bx.text_frame.paragraphs[0].add_run(); r.text = t
        f = _tf.mktemp(suffix=".pptx"); prs.save(f); return f
    pr, n = check_internal_language(_mktext(
        "European supply is fragmented", "Sources: 1. Eurofer"))
    check("clean reader copy passes the language gate", not pr and n == 2)
    pr, n = check_internal_language(_mktext(
        "footprint sources registered per company in the claim registry"))
    check("the shipped offender blocks", len(pr) >= 1)
    pr, n = check_internal_language(_mktext("Provenance: P2 source"))
    check("provenance blocks", any("provenance" in x for x in pr))
    pr, n = check_internal_language(_mktext("volume per c465, tier P2"))
    check("bare claim id and tier notation block",
          any("c465" in x for x in pr) and any("tier p2" in x.lower() for x in pr))
    pr, n = check_internal_language(_mktext(
        "Tier 1 suppliers dominate the segment"))
    check("automotive Tier 1 language does NOT block", not pr)
    # owner ruling 2026-09-04: note_text is IN scope - a claim note's
    # bare id reaching the footnote Notes must be caught (the c214 case)
    pr, n = check_internal_language(_mktext(
        "Sources: 1. ACEA\nNotes: Other EU as in c213: the 22 EU27 "
        "members not listed separately"))
    check("bare claim id inside footnote Notes blocks (note_text in scope)",
          any("c213" in x for x in pr))

    # brand conformance (inventory A3+A2, batch 2 2026-09-04): authority
    # = the file's own theme + mapping declarations, nothing hardcoded
    from pptx.dml.color import RGBColor as _RGB
    from qa.qa_brand import check_brand, read_theme
    _bmap = _tf.mktemp(suffix=".yaml")
    open(_bmap, "w").write(_yaml.safe_dump({
        "layouts": {"lay": {
            "table_style": {"data": {"color": "123456",
                                     "font": "DeclaredFace"}},
            "role_colors": {"row_cell": ["FF4335"]},
            "elements": {"cell": {"kind": "text", "shape_name": "slot_x",
                                  "role": "row_cell"}}}}}))
    def _mkbrand(color=None, face=None, name="slot_x"):
        prs = _P(); sl = prs.slides.add_slide(prs.slide_layouts[6])
        bx = sl.shapes.add_textbox(_E(0), _E(0), _E(3000000), _E(400000))
        bx.name = name
        r = bx.text_frame.paragraphs[0].add_run(); r.text = "content"
        if color: r.font.color.rgb = _RGB.from_string(color)
        if face: r.font.name = face
        f = _tf.mktemp(suffix=".pptx"); prs.save(f); return f
    _f0 = _mkbrand()
    _scheme, _tfaces = read_theme(_f0)
    _themecol = sorted(_scheme.values())[0]
    pr, n = check_brand(_mkbrand(color=_themecol), _bmap, "lay")
    check("theme color passes brand check", not pr and n == 1)
    pr, n = check_brand(_mkbrand(color="FF0000"), _bmap, "lay")
    check("off-theme undeclared color flagged",
          any("FF0000" in x for x in pr))
    # scoping (owner ruling 2026-09-04): a declaration authorizes a
    # value only in its declared scope - outside it still warns
    pr, n = check_brand(_mkbrand(color="FF4335"), _bmap, "lay")
    check("role-declared color passes ON its role's shape", not pr)
    pr, n = check_brand(_mkbrand(color="FF4335", name="slot_other"),
                        _bmap, "lay")
    check("role-declared color OUTSIDE its role still warns",
          any("FF4335" in x for x in pr))
    pr, n = check_brand(_mkbrand(color="123456"), _bmap, "lay")
    check("table_style color outside a table shape warns (scoped)",
          any("123456" in x for x in pr))
    def _mkbrandtable(color):
        prs = _P(); sl = prs.slides.add_slide(prs.slide_layouts[6])
        gf = sl.shapes.add_table(1, 1, _E(0), _E(0), _E(2000000), _E(500000))
        gf.name = "table_t"
        r = gf.table.cell(0, 0).text_frame.paragraphs[0].add_run()
        r.text = "v"; r.font.color.rgb = _RGB.from_string(color)
        f = _tf.mktemp(suffix=".pptx"); prs.save(f); return f
    pr, n = check_brand(_mkbrandtable("123456"), _bmap, "lay")
    check("table_style color INSIDE a table passes", not pr)
    pr, n = check_brand(_mkbrand(face="Comic Sans MS"), _bmap, "lay")
    check("off-authority typeface flagged",
          any("Comic Sans" in x for x in pr))
    pr, n = check_brand(_mkbrand(face=_tfaces["body"]), _bmap, "lay")
    check("body-band typeface passes on a body shape", not pr)
    # owner ruling 2026-09-04: titles verify against titleStyle, body
    # against bodyStyle/minor - the bands are separate authorities
    pr, n = check_brand(_mkbrand(face=_tfaces["title"], name="slot_title"),
                        _bmap, "lay")
    check("titleStyle face passes on a title shape", not pr)
    pr, n = check_brand(_mkbrand(face=_tfaces["title"], name="slot_x"),
                        _bmap, "lay")
    check("title face on a BODY shape flagged (bands are scoped)",
          (not pr) if _tfaces["title"] in (_tfaces["body"], _tfaces["minor"])
          else any("body" in x for x in pr))
    pr, n = check_brand(_mkbrand(color="FF0000", name="Rectangle 9"),
                        _bmap, "lay", scope={"slot_x"})
    check("out-of-scope shape exempt (jurisdiction)",
          not [x for x in pr if "FF0000" in x])

    # thousands-separator gate (A4, 2026-09-04)
    from qa.qa_numfmt import check_numfmt
    pr, n = check_numfmt(_mktext("Revenue reached EUR 24500 by 2025"))
    check("ungrouped 5-digit number blocks", any("24500" in x for x in pr))
    pr, n = check_numfmt(_mktext(
        "EUR 24 500 in 2026, case M.12491, pi 3.14159, "
        "see www.x.com/290491"))
    check("grouped numbers, years, ids, decimals, URLs all pass", not pr)
    # years anywhere in a token (owner ruling 2026-09-15): four digits in
    # 1900..2100 with no decimal part pass, a unit after or a currency before
    # makes them a quantity again; other four-digit runs stay flagged
    pr, n = check_numfmt(_mktext("Scrap pool by country (2023 to 2025) and Q1 2025, 2025Q1, since 1900, to 2100, "
                                 "2023 to 2025, million tonnes per year."))
    check("years in brackets, ranges, quarters, before a comma and the 1900 / 2100 bounds pass", not pr)
    pr, n = check_numfmt(_mktext("2025 kt of scrap, EUR 2025 per pack, 1850 t, 2500 units, 2025.5 t, 3.2025 shows"))
    _vals = [v for v in ("2025", "1850", "2500") if any(v in x for x in pr)]
    check("a unit after, a currency before, out-of-range or decimal four-digit runs are flagged",
          _vals == ["2025", "1850", "2500"] and sum("2025" in x for x in pr) >= 3)
    pr, n = check_numfmt(_mktext("total 99999 units", "irrelevant"),
                         scope={"t1"})
    check("numfmt respects jurisdiction scope",
          not [x for x in pr if "99999" in x])
    # chart data-point colours (owner order 2026-09-16): theme roles pass, the declared
    # tint passes, an undeclared tint or a literal colour on a chart fill is reported
    import tempfile as _tf, shutil as _shu
    from pathlib import Path as _Pth
    from pptx import Presentation as _Pr
    from lxml import etree as _et2
    from qa.qa_brand import chart_point_problems, read_theme as _rt
    from engine.chart_colors import tint_points as _tp, set_point_fill as _spf, A as _A, C as _C
    _src = _Pth(__file__).resolve().parents[1] / "build/standalone/germany-supplies-de-of-the-pool/germany-supplies-de-of-the-pool.final.pptx"
    if _src.exists():
        _d = _Pth(_tf.mkdtemp()) / "cp.pptx"; _shu.copy(_src, _d); _prs = _Pr(str(_d)); _sl = _prs.slides[0]
        _ch = [sh for sh in _sl.shapes if getattr(sh, "has_chart", False) and sh.has_chart][0]
        _sch, _ = _rt(str(_d)); _pal = set(_sch.values())
        _pr0, _n0 = chart_point_problems(_sl, "brand/dwdg/mapping.yaml", _pal)
        check("chart points: a page with theme-role series fills passes (%d fills read)" % _n0, _pr0 == [] and _n0 >= 5)
        _tp(_ch.chart, ["2023", "2024", "2025"], "2024")
        _pr1, _ = chart_point_problems(_sl, "brand/dwdg/mapping.yaml", _pal)
        check("chart points: the declared forecast tint (lumMod 40000 / lumOff 60000) passes", _pr1 == [])
        _ser0 = list(_ch.chart.plots[0].series)[0]._element
        _dp = _spf(_ser0, 0, "accent1"); _sc = _dp.find(".//" + _A + "schemeClr"); _et2.SubElement(_sc, _A + "lumMod").set("val", "75000")
        _pr2, _ = chart_point_problems(_sl, "brand/dwdg/mapping.yaml", _pal)
        check("chart points: an undeclared tint is reported", any("not a declared tint" in x for x in _pr2))
        _dp2 = _spf(_ser0, 1, "accent1"); _f = _dp2.find(".//" + _A + "solidFill"); [_f.remove(c) for c in list(_f)]; _et2.SubElement(_f, _A + "srgbClr").set("val", "FF0000")
        _pr3, _ = chart_point_problems(_sl, "brand/dwdg/mapping.yaml", _pal)
        check("chart points: a literal colour on a data point is reported", any("literal colour FF0000" in x for x in _pr3))
    # digit-adjacent citation markers (owner hard rule 2026-09-07):
    # a marker right after a digit reads as an exponent - renderer
    # defers it past a word; the qa check flags any that remain
    from engine.resolve import defer_digit_adjacent_markers as _dfm
    _r1 = _dfm([{"text": "covers 28"}, {"text": "2", "superscript": True},
                {"text": " grades here"}])
    _t1 = "".join(("[%s]" % r["text"]) if r.get("superscript") else r["text"]
                  for r in _r1)
    check("marker defers past the word after a digit",
          _t1 == "covers 28 grades[2] here")
    _r2 = _dfm([{"text": "takes 20 percent"},
                {"text": "1", "superscript": True}, {"text": " of"}])
    check("marker after a WORD stays put",
          _r2[1].get("superscript") and _r2[0]["text"].endswith("percent"))
    # sentence boundary is a wall (owner finding #7, 2026-09-07: the c437
    # marker crossed "~4300. The revenue" and re-attached to the next
    # sentence's subject) - deferral must stop at [.!?] and leave the
    # marker adjacent for the qa digit-adjacency block (rule as archived;
    # a 2026-09-10 variant that moved it past the period was reverted)
    _r3 = _dfm([{"text": "Staff number ~4300"},
                {"text": "2", "superscript": True},
                {"text": ". The revenue figure is older"}])
    check("marker never crosses a sentence boundary",
          _r3[1].get("superscript") and _r3[0]["text"].endswith("4300")
          and _r3[2]["text"].startswith(". The revenue"))
    _r4 = _dfm([{"text": "employs ~4300"},
                {"text": "2", "superscript": True},
                {"text": " staff. The rest follows"}])
    _t4 = "".join(("[%s]" % r["text"]) if r.get("superscript") else r["text"]
                  for r in _r4)
    check("marker still defers within its own sentence",
          _t4 == "employs ~4300 staff[2]. The rest follows")
    # A4 threshold 4 digits (owner finding #7: the standard text has no
    # four-digit exemption), standalone years exempt
    from qa.qa_numfmt import _violations_in as _vio
    check("four unbroken digits now flag", _vio("staff of 4300 people") == ["4300"])
    check("grouped four-digit passes", _vio("staff of 4 300 people") == [])
    check("standalone year exempt", _vio("output to 2035, from 2019.") == [])
    check("year-like quantity with unit still exempt only as token",
          _vio("value 2035x rose") == [])
    # note_internal (owner ruling 2026-09-07): analyst reminders live in a
    # field no renderer or footnote path reads - the leak class of
    # 2026-09-07 finding #2 is structurally inexpressible
    from schemas.models import ClaimBase as _ClaimBase
    import inspect as _ins
    check("note_internal exists on the claim model",
          "note_internal" in _ClaimBase.model_fields)
    import engine.resolve as _rs
    _src = _ins.getsource(_rs)
    check("no renderer path reads note_internal", "note_internal" not in _src)
    # max_chars is BLOCKING (owner ruling 2026-09-07: a warning-channel
    # assertion is no assertion - the p09 176/160 pass-through)
    from engine.render import check_capacity as _cap, RenderError as _RErr
    from schemas.models import TextElement as _TEl
    _el = _TEl(kind="text", shape_name="t", max_chars=10)
    try:
        _cap("t", _el, [{"text": "12345678901"}])
        _over_blocked = False
    except _RErr:
        _over_blocked = True
    check("over max_chars raises, not warns", _over_blocked)
    check("under max_chars passes clean",
          _cap("t", _el, [{"text": "123"}]) == [])
    # Verification stamps (owner ruling 2026-09-07, master-corruption
    # incident): no stamp -> refuse; empty note -> not a stamp; gate 0
    # catches single-owner parts gone multi-owner.
    from engine.verify_stamp import (StampError as _StErr, load_stamps as _lst,
                                     require_stamp as _rst,
                                     part_ownership_violations as _pov)
    import tempfile as _tmpf, os as _os, yaml as _y
    _td = _tmpf.mkdtemp()
    _f = _os.path.join(_td, "x.pptx"); open(_f, "wb").write(b"bytes")
    _reg = _os.path.join(_td, "verified.yaml")
    try:
        _rst(_f, _reg); _unstamped_refused = False
    except _StErr:
        _unstamped_refused = True
    check("unstamped file refused", _unstamped_refused)
    from engine.verify_stamp import sha256 as _sha
    _y.safe_dump({"stamps": [{"sha256": _sha(_f), "verified_by": "x",
                              "note": ""}]}, open(_reg, "w"))
    check("empty note is not a stamp", _sha(_f) not in _lst(_reg))
    _y.safe_dump({"stamps": [{"sha256": _sha(_f), "verified_by": "x",
                              "note": "1 slide, no dialogs"}]}, open(_reg, "w"))
    check("noted human stamp accepted", _rst(_f, _reg)[1]["verified_by"] == "x")
    # gate 0 on a synthetic two-owner tags part
    import zipfile as _z2
    _pp = _os.path.join(_td, "m.pptx")
    with _z2.ZipFile(_pp, "w") as z:
        rel = ('<Relationships><Relationship Id="rId1" Type="http://x/tags" '
               'Target="../tags/tag1.xml"/></Relationships>')
        z.writestr("ppt/slides/_rels/slide1.xml.rels", rel)
        z.writestr("ppt/slides/_rels/slide2.xml.rels", rel)
    check("gate 0 flags a shared tags part", len(_pov(_pp)) == 1)
    with _z2.ZipFile(_pp, "w") as z:
        z.writestr("ppt/slides/_rels/slide1.xml.rels",
                   '<Relationships><Relationship Id="rId1" Type="http://x/tags" '
                   'Target="../tags/tag1.xml"/></Relationships>')
        z.writestr("ppt/slides/_rels/slide2.xml.rels",
                   '<Relationships><Relationship Id="rId1" Type="http://x/tags" '
                   'Target="../tags/tag2.xml"/></Relationships>')
    check("gate 0 passes single-owner tags", _pov(_pp) == [])
    # A raised number means a NOTE and never a source (Seb, 2026-10-08).
    # These two fixtures used to lock the opposite: one source marker per
    # block, distinct markers for distinct sources. Real registry, real
    # resolve.
    from engine.resolve import build_footnote as _bfn, resolve_to_runs as _rtr
    from engine.research import load_registry as _lreg
    _reg = _lreg(FIXTURE_CLAIMS)
    _rr = _rtr("Charlie owns {{c435}} yards. It operates in {{c436}} countries. "
               "It employs {{c437}} staff.", _reg)
    check("a resolved reference prints its value and raises nothing",
          not [r for r in _rr if r.get("superscript")]
          and "yards" in "".join(r["text"] for r in _rr))
    _rr2 = _rtr("Volume {{c438}} and Riverport {{c444}} both stand.", _reg)
    check("two different sources in one block still raise nothing",
          not [r for r in _rr2 if r.get("superscript")])
    _fn = _bfn(["c438", "c444"], _reg)
    _fruns = [r for b in _fn for r in (b.get("runs") or [])]
    check("the sources line carries no 1. 2. 3.",
          not any(__import__("re").fullmatch(r"\s*\d+\.\s*", r.get("text", "")) for r in _fruns))
    check("and still carries one hyperlinked label run per source that has a url",
          any(r.get("href") for r in _fruns))
    _fn2 = _bfn(["c438"], _reg, numbered_notes=["Perimeter is the French sites only.",
                                                "Volumes are nameplate."])
    _ntxt = next((b.get("text", "") for b in _fn2 if (b.get("text") or "").startswith("Notes:")), "")
    check("notes ARE numbered, in the order the page meets them",
          _ntxt.startswith("Notes: 1. Perimeter") and "2. Volumes" in _ntxt)
    # shortening the labels rebuilds the footnote; the notes have to survive
    # that rebuild, or an overflowing page loses what its raised figures
    # point at (caught while wiring this, 2026-10-09)
    from engine.resolve import shorten_source_labels as _ssl
    _sl = _ssl(_reg, ["c438", "c444"], 3000000, 2, numbered_notes=["Perimeter is the French sites only."])
    check("shortening the source labels keeps the numbered notes",
          _sl is not None
          and any((b.get("text") or "").startswith("Notes: 1. Perimeter") for b in _sl[0]))
    # verification-depth gate (owner ruling 2026-09-07): research-text
    # sources block for CLIENT audience, warn otherwise
    from engine.gates import gate_source_verification as _gsv, Report as _Rp2
    from engine.gates import Severity as _Sv2
    from schemas.models import Audience as _Aud
    class _SpecC: audience = _Aud.CLIENT
    class _SpecI: audience = _Aud.INTERNAL
    _cid_rt = next(cid for cid, c in _reg.claims.items()
                   if c.source and getattr(_reg.sources.get(c.source), "verification", None) == "research-text")
    _r = _Rp2(); _gsv(_SpecC, _reg, [_cid_rt], _r)
    check("research-text source blocks for client", len(_r.blocks()) == 1)
    _r = _Rp2(); _gsv(_SpecI, _reg, [_cid_rt], _r)
    check("research-text source warns for internal",
          len(_r.warnings()) == 1 and not _r.blocks())
    _cid_uv = next(cid for cid, c in _reg.claims.items()
                   if c.source and getattr(_reg.sources.get(c.source), "verification", None) == "url-verified")
    _r = _Rp2(); _gsv(_SpecC, _reg, [_cid_uv], _r)
    check("url-verified source passes clean",
          not _r.blocks() and not _r.warnings())
    # p14 false-block class (2026-09-06): a superscript citation marker
    # after a number must not fuse into it at scan time
    def _mkmarker():
        prs = _P(); sl = prs.slides.add_slide(prs.slide_layouts[6])
        bx = sl.shapes.add_textbox(_E(0), _E(0), _E(4000000), _E(400000))
        bx.name = "m0"
        r1 = bx.text_frame.paragraphs[0].add_run(); r1.text = "volume 4300"
        r2 = bx.text_frame.paragraphs[0].add_run(); r2.text = "2"
        r2._r.get_or_add_rPr().set("baseline", "30000")
        r3 = bx.text_frame.paragraphs[0].add_run(); r3.text = " and 24500 raw"
        f = _tf.mktemp(suffix=".pptx"); prs.save(f); return f
    pr, n = check_numfmt(_mkmarker())
    check("superscript marker does not fuse into the number",
          not [x for x in pr if "43002" in x])
    check("genuine violation beside a marker still flags",
          any("24500" in x for x in pr))
    check("digit-adjacent marker flagged by qa (exponent misread)",
          any("exponent" in x for x in pr))

    # A6 language stamp (owner ruling 2026-09-04): scoped runs carry
    # postprocess.TEXT_LANG (en-US); template runs out of scope are free
    def _mklang(lang, name="slot_x"):
        prs = _P(); sl = prs.slides.add_slide(prs.slide_layouts[6])
        bx = sl.shapes.add_textbox(_E(0), _E(0), _E(3000000), _E(400000))
        bx.name = name
        r = bx.text_frame.paragraphs[0].add_run(); r.text = "content"
        r._r.get_or_add_rPr().set("lang", lang)
        f = _tf.mktemp(suffix=".pptx"); prs.save(f); return f
    pr, n = check_brand(_mklang("en-GB"), _bmap, "lay", scope={"slot_x"})
    check("en-GB run under scope flagged", any("en-GB" in x for x in pr))
    pr, n = check_brand(_mklang("en-US"), _bmap, "lay", scope={"slot_x"})
    check("en-US run passes the language stamp", not pr)
    pr, n = check_brand(_mklang("fr-FR", name="Rectangle 2"), _bmap, "lay",
                        scope={"slot_x"})
    check("template-run language out of scope is free",
          not any("fr-FR" in x for x in pr))

    # 2026-09-04: this line used to print PASS and return 0 UNCONDITIONALLY
    # - every MISS above was visible in the log but never failed the suite,
    # and the suite is judged by exit code. Silent-green, the worst class.
    if failed:
        print("selftest_gates: %d MISS" % failed); return 1
    # meta-text (owner ruling 2026-09-11): a sentence about how to read the
    # page is blocked on every slot, notes included
    from engine.style import load_style_rules
    _rules = load_style_rules("config/style_rules.md")
    _meta = [r for r in _rules if r.rule_id == "meta-text"]
    assert _meta and _meta[0].severity == "block" and _meta[0].scope == ["!notes"], "meta-text rule missing or mis-scoped"
    for _t in ("Read each column as a route", "What we compare", "This page shows the routes", "As shown in the table"):
        assert any(h.rule == "meta-text" for h in _rules.check(_t, slot="rail")), "meta-text missed %r" % _t
        assert any(h.rule == "meta-text" for h in _rules.check(_t, slot="title")), "meta-text missed %r on the title" % _t
    assert not any(h.rule == "meta-text" for h in _rules.check("This page leaves the timeline out", slot="notes[0]")), "meta-text must skip notes"
    assert not any(h.rule == "meta-text" for h in _rules.check("Germany holds 30 percent of the pool", slot="rail")), "meta-text false positive"
    print("ok   meta-text blocks how-to-read sentences on every reader-facing slot (notes exempt)")
    print("selftest_gates: PASS"); return 0


if __name__ == "__main__":
    raise SystemExit(main())
