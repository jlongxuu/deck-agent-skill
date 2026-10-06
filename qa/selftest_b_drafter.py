"""B1/B2 contract cases (owner 2026-08-31). One must-catch per observed
pathology - the three live cases were p12 (markdown dashes over the
slot's own bullets), p13 (soft newlines, one bullet per line), p14 (one
unbroken paragraph per column) - plus the p15 capacity overflow and the
footnote contract."""
import sys
sys.path.insert(0, ".")
from engine.b_gates import b_footnote_contract, check_b_slots

CAPS = {
    "col1_body": {"role": "column_body", "max_lines": 11,
                  "chars_per_line": 32},
    "col1_head": {"role": "column_header", "max_lines": 2,
                  "chars_per_line": 22},
    "sidebar": {"role": "priorities_sidebar", "max_lines": 29,
                "chars_per_line": 29},
}

failed = 0
def check(name, ok):
    global failed
    print(("ok   " if ok else "MISS ") + name)
    failed += 0 if ok else 1

# p12 pathology: dash-prefixed entries
hits = check_b_slots({"col1_body": ["- Size steel demand to 2035"]}, CAPS)
check("dash-prefixed entry caught", any("bullet glyph" in h for h in hits))

# p13 pathology: newline inside an entry
hits = check_b_slots({"col1_body": ["Rebuild the bridge\nfrom volume"]}, CAPS)
check("newline inside entry caught", any("newline" in h for h in hits))

# p14 pathology: free text where a list is required
hits = check_b_slots({"col1_body": "We set out six archetypes, each on the same terms."}, CAPS)
check("free text for list slot caught", any("must be a LIST" in h for h in hits))

# p15 pathology: over the line budget
hits = check_b_slots({"sidebar": ["word " * 12 for _ in range(20)]}, CAPS)
check("line-budget overflow caught", any("exceeds max_lines" in h for h in hits))

# entry word cap
hits = check_b_slots({"col1_body": ["w " * 40]}, CAPS)
check("entry word cap caught", any("words, cap" in h for h in hits))

# must-pass: clean structured slots
hits = check_b_slots({
    "col1_head": "Market and scrap flows",
    "col1_body": [{"style": "body", "text": "Size steel demand to 2035"},
                  {"style": "gap"},
                  {"style": "body", "text": "Trace scrap to the mills"}],
}, CAPS)
check("clean structured slots pass", not hits)

# B2 footnote contract
check("prose footnote caught",
      any("free text" in h for h in b_footnote_contract(
          {"footnote": "Stream 1 of three. Runs over five weeks."})))
check("status word in footnote caught",
      any("status word" in h for h in b_footnote_contract(
          {"footnote": "Notes: Preliminary, September 2026."})))
check("Notes form passes",
      not b_footnote_contract({"footnote": "Notes: scope agreed at kick-off."}))
check("empty footnote passes", not b_footnote_contract({"footnote": ""}))

print()

# N37 slot-set reconciliation (owner 2026-09-03): a drafter that omits
# a mapped text slot is caught against the MAPPING-side denominator
from engine.b_gates import slot_reconcile
_els = {"title": {"kind": "text", "shape_name": "slot_title"},
        "body": {"kind": "text", "shape_name": "slot_body"},
        "region": {"kind": "table_region", "shape_name": "slot_region"}}
missing, n = slot_reconcile(_els, {"slot_title": [], "slot_body": []})
if missing or n != 2:
    print("MISS: complete payload flagged (%s, n=%d)" % (missing, n)); failed += 1
missing, n = slot_reconcile(_els, {"slot_title": []})
if missing != ["slot_body"] or n != 2:
    print("MISS: omitted slot not caught (%s)" % missing); failed += 1

print("selftest_b_drafter:", "PASS" if not failed else "%d FAILURE(S)" % failed)
sys.exit(1 if failed else 0)
