# Mechanism-verification baseline (owner order 2026-09-04)

Scope: every revision_01 standing rule naming a concrete enforcement
mechanism. Denominator: 91 rows verified (the inventory's "86" was the
extraction-side estimate; per-row verification counted 91).

Result: 85 OK / 6 HIT. Hits and dispositions are annotated inline in
revision_01.md (this directory), rows 7, 35, 83, 93, 128, 129:
H1 parents_snapshot test missing -> CLOSED (3 synthetic cases);
H2 supersedes phantom -> re-marked NOT MECHANIZED (prompt-only);
H3 constants multi-sourced -> CLOSED (engine/text_metrics.py, baseline
digit-identical); H4 grid read-back missing -> CLOSED
(qa_heatmap.check_grid); H5 mining detectors -> re-marked methodology-
only; H6 purposes file -> re-marked, function covered by revision_01
s10 + when_to_use entries.

## Standing recheck clause (s34 extension, owner-approved cadence TBD)
s34 polices the current change only. This baseline adds the look-back:
at each STAGE COMPLETION (not on a timer; also after any master
session), re-verify named mechanisms - full check on rows added or
changed since the last baseline, plus a 10-row random sample of
unchanged rows (sample ids recorded). A hit anywhere widens the sample
to the full list. Baseline of record: this file + the annotated
revision_01.md rows, 2026-09-04.
