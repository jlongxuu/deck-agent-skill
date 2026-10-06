# config/style_rules.md rules (all implemented, prompt+gate dual-feed)

1. no-dashes (block, chars) | 2. negation-contrast (block, regex, !notes)
3. summary-opener (block, regex, !notes) | 4. hedge-stack (warn, regex)
5. noun-chain (warn, regex) | 6. invented-acronym (block, manual, !notes)
7. nominalisation (warn, regex) | 8. vague-quantifier (block, phrase, !notes)
9. mystification (block, manual) | 10. dangling-quantifier (block, regex, !notes)
Plus two meta-rules in the file header: thesis-carries-judgement (c445
pattern, process) and the notes-scope split (assertion rules skip notes,
readability rules bind them).

# Implemented-check roster: 123 distinct checks (2026-09-04 inventory)

Summary by stage lives in RULES_INVENTORY.md Appendix A. Full list by
family: 28 spec-time gates (gates.py); 22 build_page chain refusals;
12 build_table internals; 19 build_deck; 4 b_gates; 7 postprocess;
3 handfill; 37 qa-time (qa_pptx 16, qa_ppttc 7, qa_heatmap 5,
qa_typography 6, qa_language 2, qa_mapping_sync 3, check_isolation 1
family); plus claim-load validators (intersection len==value + ISO,
bound-excl-range, series shape, cell-kind fields, column coherence,
table validity, sum_to_parent, ordered_by, strict loading, duplicate ids,
basis enum, magnitude, source resolution, cross-claim references,
parents_snapshot lineage, P2-no-source flag), table-spec validation,
extraction validation, and render rules (series_kind, NxM refusal,
CA2-B stacking cap, placeholder capacity, ragged tables).
