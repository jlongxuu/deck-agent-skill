# Reference-deck assertions the pipeline cannot support

Standing ledger (owner order 2026-09-02). Each row: the reference
deck's own words, what the research corpus does not contain, and the
verdict. THIS LIST IS THE DIRECT VALUE PROOF: a proposal that actually
shipped contains these, and the pipeline catches every one. Every
future acceptance run against a reference deck appends here.

Source deck: BCM_-_DWDG_Proposal_v2.pptx, page 9 (competitor board),
audited 2026-09-01/02 against research_master.md and claims/bcm.

| # | Reference says (verbatim) | Not found / contradicted | Verdict |
|---|---|---|---|
| 1 | "German auto stamping-scrap heritage" (Scholz row, Business model) | The phrase and the claim appear NOWHERE in research_master.md - the Scholz block (L515) carries volumes, mix, footprint and deal terms, no heritage statement | UNSOURCED - whole-sentence, not a number error |
| 2 | "Dinos (SI) faces BCM's Revoz unit directly" (Scholz row, Business model) | "Dinos" appears in neither the research corpus nor the registry | UNSOURCED - whole-sentence |
| 3 | EMR row: "~6 Mt; GBP 2.9bn (2019)" | Research (L548) says roughly 10 Mt, more than GBP 4bn, 150 sites - AND marks the whole set NOT VERIFIED, never checked against the company's own site | CONFLICTING AND UNVERIFIED - row is do_not_cite (c454-c456) until the parliament-evidence check (data_gaps) |
| 4 | Scholz volume "~5 Mt est." | No 5 Mt anywhere; the sourced figure is MORE THAN 3 Mt (c423, floor, metals+paper+plastics basis) | VALUE CONFLICT - the estimate has no source and overstates a floor |
| 5 | TSR "EUR 2.8bn (2017)" (Revenue) | 2.8bn/2017 exists only as history inside c439's caveats; the registry carries EUR 5.1bn (2022) | STALE - a newer sourced figure exists |

Notes: rows 1-2 were found during the c710 feedstock-evidence review;
rows 3-5 during the manual page-9 rebuild exercise. The pipeline's
behaviour on each: 1-2 cannot be extracted (nothing to extract), 3 is
blocked by do_not_cite + tier gates, 4 is unfillable (value-in-source
finds no 5 Mt; the claimed floor renders "more than 3 Mt"), 5 loses to
the registry's newer claim at review.
