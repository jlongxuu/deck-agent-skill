"""Hand-fill protection v1 cases (owner approved 2026-09-02):
manifest round-trip; a hand edit detected by address; identity mismatch
reported as NOT-hand-edits; edits outside the rendered slots ignored
(tc/manual zones are excluded by construction)."""
import shutil, sys, tempfile
from pathlib import Path
sys.path.insert(0, ".")
from pptx import Presentation
from engine.handfill import stamp_and_manifest, check_hand_edits

failed = 0
def check(name, ok):
    global failed
    print(("ok   " if ok else "MISS ") + name)
    failed += 0 if ok else 1

td = Path(tempfile.mkdtemp())
final = td / "final.pptx"
shutil.copy("brand/dwdg/layouts/headed_columns.pptx", final)
rendered = ["slot_col1_head", "slot_col2_head"]
stamp_and_manifest(td, final, rendered, "abc123")

st, _ = check_hand_edits(td, final)
check("untouched build is clean", st == "clean")

# hand edit inside a rendered slot
prs = Presentation(str(final))
for sh in prs.slides[0].shapes:
    if sh.name == "slot_col1_head":
        sh.text_frame.text = "analyst wrote this by hand"
prs.save(str(final))
st, payload = check_hand_edits(td, final)
check("hand edit detected by address",
      st == "hand-edits" and payload[0]["slot"] == "slot_col1_head"
      and "analyst wrote" in payload[0]["current"])

# edit OUTSIDE the rendered slots (a manual/tc zone) is not a hand edit
shutil.copy("brand/dwdg/layouts/headed_columns.pptx", final)
stamp_and_manifest(td, final, rendered, "abc123")
prs = Presentation(str(final))
for sh in prs.slides[0].shapes:
    if sh.name == "slot_col3_body":  # not in the rendered list
        sh.text_frame.text = "tc-zone or manual-drop change"
prs.save(str(final))
st, _ = check_hand_edits(td, final)
check("non-rendered-zone change is not a hand edit", st == "clean")

# identity mismatch: a different file (no matching build stamp)
shutil.copy("brand/dwdg/layouts/headed_columns.pptx", final)  # unstamped copy
st, payload = check_hand_edits(td, final)
check("identity mismatch reported, not hand edits",
      st == "identity-mismatch"
      and payload["pptx_build_id"] == "(no dwdg-build stamp)")

shutil.rmtree(td)
print()

# table-cell addresses (owner amendment 2026-09-02): addresses hang on
# entity and column NAMES, never grid positions - detection survives
# structure around the cell; an unresolvable address is flagged, not
# silently skipped
from pptx.util import Emu
td2 = Path(tempfile.mkdtemp())
f2 = td2 / "t.pptx"
prs = Presentation()
sl = prs.slides.add_slide(prs.slide_layouts[6])
tbl = sl.shapes.add_table(3, 2, Emu(0), Emu(0), Emu(4000000), Emu(2000000)).table
tbl.cell(0, 0).text = ""; tbl.cell(0, 1).text = "Volume"
tbl.cell(1, 0).text = "TSR"; tbl.cell(1, 1).text = "6.5 Mt"
tbl.cell(2, 0).text = "Stena"; tbl.cell(2, 1).text = "n.d."
prs.save(str(f2))
tcells = {"table:board:header:volume": "Volume",
          "table:board:TSR:volume": "6.5 Mt",
          "table:board:Stena:volume": "n.d."}
stamp_and_manifest(td2, f2, list(tcells), "lh", table_cells=tcells)
st, _ = check_hand_edits(td2, f2)
check("table page untouched is clean", st == "clean")
prs = Presentation(str(f2))
tbl = next(sh for sh in prs.slides[0].shapes if sh.has_table).table
tbl.cell(2, 1).text = "merchant purchase"
prs.save(str(f2))
st, edits = check_hand_edits(td2, f2)
check("cell edit detected at stable address",
      st == "hand-edits" and edits[0]["slot"] == "table:board:Stena:volume"
      and edits[0]["current"] == "merchant purchase")
prs = Presentation(str(f2))
tbl = next(sh for sh in prs.slides[0].shapes if sh.has_table).table
tbl.cell(2, 1).text = "n.d."       # restore the cell
tbl.cell(2, 0).text = "Stena AB"   # rename the entity anchor itself
prs.save(str(f2))
st, edits = check_hand_edits(td2, f2)
check("edited entity anchor flagged, not skipped",
      st == "hand-edits"
      and any("unresolvable" in e["current"] for e in edits))


# deletion as a hand-edit form (owner 2026-09-03): the manifest has the
# slot, the pptx lost it - or a note line inside the slot text is gone.
# Both feed the normal review flow; neither is silently clean.
td3 = Path(tempfile.mkdtemp())
f3 = td3 / "d.pptx"
prs = Presentation()
sl = prs.slides.add_slide(prs.slide_layouts[6])
box = sl.shapes.add_textbox(Emu(0), Emu(0), Emu(4000000), Emu(500000))
box.name = "slot_footnote"
box.text_frame.text = ("Sources: 1. TSR Group\nNotes: Both figures are in "
                       "circulation: date whichever is printed.")
prs.save(str(f3))
slots3 = {"slot_footnote": box.text_frame.text}
stamp_and_manifest(td3, f3, list(slots3), "lh")
prs = Presentation(str(f3))
sh = next(x for x in prs.slides[0].shapes if x.name == "slot_footnote")
sh.text_frame.text = "Sources: 1. TSR Group"   # consultant deletes the note
prs.save(str(f3))
st, edits = check_hand_edits(td3, f3)
check("in-slot note deletion detected as a hand edit",
      st == "hand-edits" and edits and "Notes" in edits[0]["as_built"]
      and "Notes" not in edits[0]["current"])
prs = Presentation(str(f3))
sh = next(x for x in prs.slides[0].shapes if x.name == "slot_footnote")
sh._element.getparent().remove(sh._element)   # whole shape deleted
prs.save(str(f3))
st, edits = check_hand_edits(td3, f3)
check("whole-shape deletion detected, not silently clean",
      st == "hand-edits" and edits
      and "deleted" in edits[0]["current"])

print("selftest_handfill:", "PASS" if not failed else "%d FAILURE(S)" % failed)
sys.exit(1 if failed else 0)
