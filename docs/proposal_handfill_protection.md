# Proposal: hand-fill protection (owner queue-jump, 2026-09-02)

The failure to prevent, in the project's own terms: an analyst fills
three empty cells on a shipped table page; the next rebuild silently
erases them. Silent loss of human work is the failure mode this project
is built against. PLAN ONLY - nothing below is implemented.

## 1. What to detect: as-built manifest + pre-rebuild diff

Not a marker convention (analysts forget markers; a protection that
depends on discipline is not a protection), and not pptx-vs-spec
directly (the spec cannot say what the PIPELINE actually rendered).
Instead: **every successful build writes an as-built manifest** - the
rendered text of every addressable unit on the page (table pages: per
CELL, keyed entity x column; other pages: per SLOT) - beside final.pptx.
Before any rebuild of a page whose final.pptx exists, the current pptx
is read back and diffed against the manifest:

    pptx == manifest            -> no hand edits; rebuild freely
    pptx != manifest (cell/slot) -> HAND EDIT DETECTED, by address

The manifest is what separates "the analyst changed it" from "the
pipeline would render it differently now" - without it the two are
indistinguishable, which is exactly today's silent overwrite.

## 2. What happens on detection: harvest, then block until ruled

Neither "just block" (the hand value rots in a pptx nobody can cite)
nor "keep and mark" (an untraceable number stays on a client page -
the zero-fabrication line forbids exactly this). Instead:

1. Each hand-edited cell is HARVESTED into a review item
   (build/hand_fills/<page>.yaml): address, manifest value, hand value,
   detected-at.
2. The page's rebuild BLOCKS while unruled items exist, naming them.
3. The human rules each item: (a) CONFIRM - the value enters the claim
   layer through the normal review flow (a claim or table cell with
   source/tier the human supplies; the pipeline then REPRODUCES the
   value on rebuild, so it can never be lost again); or (b) DISCARD -
   recorded, rebuild proceeds.
   There is no (c) keep-in-pptx-only: a kept-but-unclaimed number is
   fabrication with extra steps.

## 3. Coverage: cells first, slots at once, prose granularity later

- v1 TABLE pages: cell-level addresses (entity x column) - exact,
  reviewable, and the place analysts will actually fill (the empties).
- v1 ALL OTHER pages, same mechanism at SLOT granularity: coarser
  ("slot_col2_body was hand-edited"), but it converts today's silent
  loss into a loud block everywhere at zero extra machinery - the
  manifest already holds per-slot text.
- Prose-level attribution inside a slot (which sentence changed) is a
  later refinement, not v1.

## 4. Relation to N22 drift: opposite directions, one pivot, no clash

N22 guards registry -> spec (an upstream value moved; the written page
is stale). This guards pptx -> spec (a downstream human added something
the layers above never learned). They meet at the spec/claim layer,
which remains the single book of record. Interaction rule when BOTH
fire on one page: resolve hand-fills FIRST (a confirmed hand value
becomes a claim, which may itself then drift), then N22. The as-built
manifest updates on every successful build - it is the boundary marker
between the two directions.

## Standing consequence

"Regeneration must never overwrite a consultant's hand edit" stops
being a roadmap sentence and becomes: no rebuild while an unruled hand
edit exists, and the only way a hand value survives long-term is to
become a claim. Both halves are the architecture's existing rules
applied in the reverse direction.
