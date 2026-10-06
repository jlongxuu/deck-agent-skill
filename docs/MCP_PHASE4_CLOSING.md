# Phase 4 closing report: the MCP thin layer (wave 1)

Status at close: 2026-09-09. Owner ruling of 2026-09-08 built 10 tools
(6 read, 4 write) over the build main loop; three follow-up rulings on
2026-09-09 fixed block-reason recovery. This document is the handover
into wave 2. Language: English only, per the deliverables rule.

## 1. The ten tools, final form and boundary

Server: mcp/server.py, stdlib-only JSON-RPC over stdio, one process per
Claude Desktop session, deck selected by DWDG_DECK. Selftests:
qa/selftest_mcp.py (13 checks), qa/selftest_block_evidence.py (9 live
failure scenarios + static audit).

| tool | class | what it does | refuses / never does |
|---|---|---|---|
| deck_status | read | Per-page table: status, gate name in plain words plus raw code, then for every non-green page the verbatim intercept text recovered from block.txt or the stage log, matched to the state row by run id. Assembly state and the hand-finished stamp. | Never guesses a reason. When the record is missing, stale, or unrecognised it says which of the three and names build_page as the step that produces it. |
| next_steps | read | Three lists: machine-runnable now / awaiting the owner's ruling / awaiting the owner's content. | Never merges the two human lists. |
| get_draft | read | Title and every slot of a page's spec, for reading before confirmation. | Read only. |
| get_storyline_proposal | read | Lock state, page table, warnings, critic notes, gaps, unused-claim sample of a storyline file. | Read only; does not lock. |
| deck_qa | read | Deliverable QA on deck.final.pptx: zwsp reconciliation, language gate, number-format gate, chart data check per page, non-ASCII scan per character with slide and shape. | Read only. |
| finish_list | read | The manual-finish checklist with the current hand-finished stamp. | Read only. |
| build_page | write | Rebuild one page through every gate. Returns the intercept lines from the run's own output, then the file record. | Refuses a draft_pending page with the "why a human" text. No gate bypass exists in the schema. |
| build_resume | write | Build every non-green page; drafts stop at draft_pending. Returns the run's intercept lines. | Never confirms drafts. |
| confirm_draft | write | Confirm exactly one draft and build it. | No all-pages form (the p03 incident fix). Refuses a page that is not draft_pending. |
| assemble | write | Assemble the deliverable, optionally skipping held pages. | Refuses while the deliverable carries a hand-finished stamp; overwrite requires the explicit flag and returns the cost (manual pass must be redone). |

Boundary, in one sentence: the layer can run builds and read state; it
cannot edit code, the master, the mapping, the claim layer, state.yaml
or verified.yaml, and it has no shell. Sequence-class refusals name the
next runnable step; ruling-class refusals (draft confirmation, assembly
over hand work) explain why a human is needed, in prose that does not
assume the claim layer.

## 2. Known shortfalls

1. **Six subprocess failure sites are audited statically only.** Of the
   16 failed-status sites in build_deck.py, 9 in-process gates now
   append to block.txt (8 exercised live, rank-labels static for want of
   an ordered_member page) and 7 subprocess stages write a run-tagged
   log (spec exercised live; postprocess, qa x3, build/fill, qa-heatmap
   static). Static proves the call is written, not that it runs on the
   failure path - the mirror image of the six phantom-mechanism findings
   (archive said yes, code said no). Owner's instruction: convert one to
   a live scenario whenever a failure path is run for another reason.
2. **Pre-ruling logs are not backfilled.** The 21 green pages carry
   logs without the run header; the next rebuild replaces them. Until
   then deck_status reports such a log as "legacy format, cannot decide
   whether it is this run's" if a page in that state fails.
3. **No concurrency lock.** Two builds on the same deck at once (two
   Desktop sessions, or a retry while a build is still running) corrupt
   state.yaml silently. The terminal era never had this usage; the
   Desktop client's waiting behaviour makes retries tempting.
   PARTLY CLOSED 2026-10-07: the PowerPoint half is now serialised by
   engine/fill_chart.fill_lock, so two builds no longer save each
   other's documents. The deck state file itself still has no lock.
4. **Keyword recognition is a moving target.** The intercept matcher
   is a keyword list; the fallback (this run's log, no hit, last 8
   lines) covers the miss but the list will keep drifting from the
   gates' vocabulary as gates are added.
5. **Natural-language tool selection is untested at scale.** Tool
   descriptions were written for the owner, who knows the tool names.
   The owner is collecting verbatim phrases that pick the wrong tool or
   none; descriptions are to be revised from that batch, not
   speculatively.
6. **Long tools block the client.** build_page, build_resume and
   assemble run for minutes (model calls, PowerPoint fill). The server
   has no progress reporting; a timeout returns "may still be running,
   check deck_status".

## 3. Wave-2 candidates

Deferred by the 2026-09-08 ruling (each maps to an owner-gated CLI act
that already exists):

| candidate | CLI today | class | note |
|---|---|---|---|
| accept_drift(page, claim) | build_deck --accept-drift | ruling | refreshes a snapshot after re-reading the prose |
| storyline_lock() | storyline.py --lock | ruling | frame-locks the proposal into the deck |
| split_layouts() | split_layouts.py | sequence, double-gated | after a master session |
| stamp_verified(file, note) | verified.yaml row | ruling record | note-less stamps already refused |
| upgrade_source(key, note) | sources.yaml verification field | ruling record | research-text -> url-verified after a human check |
| storyline_propose(deck_type, brief) | storyline.py --deck-type --brief -o | sequence | writes a proposal to a staging path, never into the deck |

Also named as candidates, not designed:

- **Extraction chain** (extract --claims / --propose / --confirm):
  writes into research and the claim registry; highest frequency early
  in a project (37 calls in the mined sessions), zero later.
- **Table spec tool** (table_spec.py, --impact): page-level column and
  row projection over a registry table.
- **Archive-page flow**: the dedicated path for profile and board pages
  (single_subject_profile, board relations) that today needs
  hand-written storyline fields.

## 4. Can a consultant who does not know the claim layer run a deck?

No. Today the layer lets such a person **continue** a deck that someone
else has set up - rebuild pages, read and confirm drafts, assemble, run
QA, read the finish checklist - and every refusal they meet is written
for them. It does not let them **start** one, and it does not let them
**finish** one. What is missing, in the order they would hit it:

1. **Starting a deck is terminal-only.** brief.yaml is hand-written;
   claims come from the extraction chain; the storyline is proposed,
   reviewed and locked from the CLI. None of these has a tool, and the
   first two require understanding what a claim is.
2. **The claim layer leaks through the gates.** drift, no-snapshot,
   rank-labels and slot-reconcile refusals are verbatim engine text and
   talk about claims, snapshots and mapping shapes. The layer relays
   them faithfully - the ruling - but a reader without the claim layer
   cannot act on them. Only the two ruling-class refusals were written
   for that reader.
3. **Ruling actions still live in the terminal.** Accepting a drift,
   locking a storyline, stamping a verification, upgrading a source:
   the person can be told a ruling is needed and cannot give it.
4. **Finishing is a PowerPoint session, not a tool.** The hand-finish
   pass (chapter names, step titles, case swap, team assets) is a
   click-level checklist the layer can only display; the stamp that
   protects it is written from the terminal.
5. **Recovery from a bad run is terminal-only.** Hand-fill queues,
   identity mismatches and stale masters are explained by the layer and
   resolved outside it.

The honest reading for wave 2: the thin layer is a faithful window onto
the build loop with the human gates intact. Making it a consultant's
tool means adding the start (brief, extraction, storyline) and the
rulings, and rewriting the sequence-class refusal texts for a reader
who has never seen the registry - the second is a text job, the first
is where the claim layer has to be either taught or hidden, and that is
the design question wave 2 opens with.
