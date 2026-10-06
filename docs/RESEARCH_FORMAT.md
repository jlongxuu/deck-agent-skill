# What research.md has to look like

## The standing constraint (owner, 2026-09-01; above everything else in this file)

**What this pipeline demands of the structure of a research.md may never be
more than what handing the same document straight to a general model to make
slides would demand.** The reason: the first hard constraint is the
consultant's cost of adoption, and asking a consultant to write research notes
in a particular format is exactly the kind of demand that gets refused. The
moment the pipeline is fussier than "throw it at a model", a consultant has no
reason to use the pipeline.

Derived rules:

1. Any NEW format requirement on research.md is an **optional bonus**, and
   failing it **degrades the result, it never refuses the document**. Example:
   if record extraction only supports a table form, a competitor study written
   as prose still yields its scalars and statements; it simply yields no
   records, and the rest of the document still produces pages.
2. Every requirement in this file is marked **[bonus]** or **[hard]**, and a
   hard one must state the exact failure form when it is not met. The same
   applies to anything added later.

Verifiable test (N31, recorded as a to-do): take a badly structured
research.md and run the pipeline against "hand it to a general model for one
page" side by side. The pipeline may be slower, more conservative and lighter
on charts, but it may not refuse the document for non-compliant format. Run it
once after every new format requirement.

## What the document's author is asked for (CI3 s2.1, implemented at step b; each item re-checked 2026-09-01)

1. **[bonus] Markdown, with `##` for chapters and `###` for sections.** The
   parser reads those two levels only. **Degradation:** a `####` heading or a
   bold line used as a heading is folded into the section above it; the content
   is still extracted, but the origin address lands under the previous section
   name, so traceability gets coarser. A document with no `##` at all becomes
   one chapter and takes the over-long-chapter degradation (item 2).
   diagnose/propose name it; neither refuses it.
2. **[bonus] A chapter of about 2500 words or less** (the measured comfortable
   ceiling for one extraction call). **Degradation:** extraction from an
   over-long chapter may be incomplete (the risk is facts at the tail being
   missed); where the chapter has `###` subsections, extracting section by
   section dissolves the problem. The proposal file names chapters over the
   line; it does not refuse them.
3. **[bonus] Numbers appear as numerals in the body text.** A number inside a
   picture cannot be read by a machine (and cannot be read by a general text
   model either, so this asks no more than the comparison line). **Degradation:**
   that number is not extracted and never enters the claim layer; the rest of
   the document is unaffected. Magnitude suffixes are legal ("EUR 650m",
   "21bn") and the validator knows the scaling.
4. **[bonus] Sources named in the text**, in any format. **Degradation:** a
   fact with no named source is still extracted with `source: null`, and a gate
   demands the attribution at the point of use (the c122 precedent).

## Optional conventions (extract knows them; it runs without them. All [bonus])

5. **A fact table** `| fact | grade | source |`: one fact per row. Where the
   author graded a row P1-P5, that grade enters the source's `tier_hint` as a
   note for the human review (never converted automatically; ruling
   2026-08-31). A row with no grade is marked "author gave no grade"
   explicitly, with no implicit default.
6. **A grading legend** (a P1-P5 definition table at the top of the document):
   the "may this go on a slide" column enters the source's `hint_note` for the
   human review.
7. **An inline correction block** `> **Correction on record.** ...`: the
   corrected reading is what gets extracted, and what it corrects goes into
   `caveats`.

## The two steps before extraction on a new project - [hard], but hard on the operator, not on the author

    python3 engine/diagnose_research.py research/<file>.md
    python3 engine/extract.py research/<file>.md --claims claims/<project> --propose

The second step writes `chapters.yaml.proposed`: one row per h2, every `skip`
set to null. **[hard] A human fills each skip in as true or false and renames
the file to chapters.yaml. If any null is left, the failure form is that
extraction refuses to run and lists the undecided chapters** (M4: the test is a
heuristic, and pre-filling a default would degrade the human review into a
glance at that default). This item is not limited by the standing constraint:
it is hard on the **operator** of the pipeline, and asks nothing of the
document's author. Handing the document to a general model does not escape the
same question of who decides which chapters stay out of the deliverable.
