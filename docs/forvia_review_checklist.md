# Forvia formal human review - standing checklist items

(Collected ahead of the review; the review itself is owner-scheduled.)

1. c227 / c228 / c230 (section 2.6, "Forvia does not make cells"):
   graded P2 with source null BEFORE the P2 definition was completed
   (2026-09-01: P2 requires a registered source key). The section text
   names no document for any of the three - these are TRUE no-source
   rows, not registration gaps. Under the current definition they are
   UNKNOWN unless the review attaches sources. Load reports them on
   every run (N33); confirm-side refuses new ones; flip the load check
   to fatal once these three are ruled.

2. c230 separately (owner, 2026-09-01): "no cell manufacturing appears
   in the six business groups" is an ABSENCE-OF-EVIDENCE inference -
   its pedigree is "we did not find it", while every row in the claim
   model presumes a positive source. The review should weigh whether
   this class of assertion can be a claim at all. Not to be solved now;
   weigh at review.

3. 29 of 165 claims carry source: null overall - after the BCM
   source-index round completes, run the same pass over section 8
   (role: source_index is already the mechanism; section 8's 24 URLs
   are all registered already, so this is back-linking, not
   registration).

- Series-grouping pass (CI3 s2.3b, 2026-08-31; found unrecorded by the
  2026-09-03 design-doc constraint audit): besides per-claim value/tier/
  perimeter checks, sweep once for "a group of numbers from one table
  split into independent claims" - same metric across categories or
  periods should be ONE series (extractor criteria apply); heterogeneous
  metrics sharing a unit do not count. Human reviewers miss this the
  same way models do (the BCM comparison run proved it).

