# Two-path mechanism wiring inventory (2026-09-06)
47 mechanisms; SAME 23 / DIVERGES 24. Full agent output retained in the
session task log; this file carries the DIVERGES register for per-line
rulings. Hand-verified items marked [HV].

DIVERGES:
1. staged-promote: B pages write the final name directly (build_deck:282,381), unstaged
2. typography gate: B pages never checked
3. internal-language gate: B pages never scanned
4. numfmt gate: B pages unchecked (number_without_brief is provenance, not format)
5. brand warn: B pages never read
6. fonts stamping: B slots.json carries no "fonts" key - inheritance hole open on B
7. --expect-footnote-overflow: deck wired 2026-09-06; direct side has no auto qa (by nature)
8. --expect-zwsp: deck-only
9. --require-slidenum: deck-only
10. --require-structure: deck-only
11. --tc-managed-text: deck-only (manual runs must remember)
12. --expect-shapes: wired in NEITHER chain (demo scripts only)
13. tc fingerprint --reference: deck A-chart only
14. --ppttc chart checks (+stacked-decomposition): deck-only; assembled-level recheck is advisory (rc ignored)
15. qa_pptx baseline scans: whole layer deck-only
16. [HV] manifest re-stamp drops table_cells on A-CHART path (build_deck:653) - LATENT (no live chart+table page; data_table is chartless)
17. [HV] --table-rows: deck chain cannot express row projection AT ALL (4th family case; board page will hit at relock)
18. [HV] hand-fill guard: absent on direct path AND missing from the --direct-run bypass stamp list
19. direct no-fill two-step ("next" hint): gate-free, unstamped finish path
20. warn_on_build standing warnings: direct never prints
21-24. by-design deck-layer (drift/frame lock/remove_on_relation/rank labels) - acknowledged in the bypass stamp
Also flagged though SAME-in-absence: qa_heatmap wired into NEITHER chain.
