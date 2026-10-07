#!/usr/bin/env python3
"""Build every page of a locked storyline, then assemble the deck (CH2).

    python3 engine/build_deck.py --deck build/decks/bcm_rfp [--resume]
    python3 engine/build_deck.py --deck ... --page p06_context_2
    python3 engine/build_deck.py --deck ... --confirm-drafts
    python3 engine/build_deck.py --deck ... --accept-drift p06_context_2 c215

The deck directory holds brief.yaml and a LOCKED storyline.yaml. Pages
land in pages/<pid>/ with per-page artefacts; state.yaml records progress
so a failed run resumes from where it stopped (completeness first: a page
failure is recorded and the run continues - except the R3 circuit
breaker: two consecutive pages failing with the SAME fill-layer code stop
the run, because fill failures are environmental and copy themselves onto
every following page).

Page dispatch by class and content source (CH4 design s4.2/s4.3):

  A                write_spec --thesis (the untouched single-page engine),
                   drift gate, build_page --fill, per-page QA
  B fixed/derived  template copy, nothing filled
  B brief/tc_manual  slots from engine/b_content.py, postprocess
  B draft          b_drafter writes pages/<pid>/spec.yaml, run PAUSES until
                   --confirm-drafts: the human confirmation is B's whole
                   defence and is not skippable

PowerPoint I/O honours the pp_io discipline (SETUP s5.1): the fill's
inputs and outputs stage flat in build/pp_io/ and are moved into the deck
tree by Python afterwards.
"""

import argparse
import hashlib
import json
import shutil
import subprocess
import os
import sys
import time
from datetime import datetime
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from engine import b_content
from engine.b_gates import (LIST_ROLES, STRUCTURE_ROLES, b_footnote_contract,
                            b_page_no_claims, check_b_slots,
                            number_without_brief)
from engine.drift import check_drift
from engine.llm import LLMError, load_api_key, load_profile, parse_json_response, _post
from engine.research import load_registry
from engine.storyline import lock_hash
from engine.style import load_style_rules

REPO = Path(__file__).resolve().parents[1]
PP_IO = REPO / "build" / "pp_io"
PYTHON = sys.executable

FILL_CODES = {"no-app", "no-permission", "timeout", "save-refused", "no-file"}


# ---------------------------------------------------------------------------
# deck context and state
# ---------------------------------------------------------------------------


class Deck:
    def __init__(self, root, claims=None, mapping="brand/dwdg/mapping.yaml",
                 profiles="config/profiles.yaml"):
        self.root = Path(root)
        self.mapping_path = mapping
        self.profiles = profiles
        self.brief = yaml.safe_load((self.root / "brief.yaml").read_text(encoding="utf-8"))
        self.storyline = yaml.safe_load((self.root / "storyline.yaml").read_text(encoding="utf-8"))
        # the storyline knows its registry (CI3 s1); the CLI may override
        self.claims = claims or self.storyline.get("claims_dir")
        if not self.claims:
            raise SystemExit("no claims dir: storyline.yaml carries no "
                             "claims_dir and --claims was not given")
        self.mapping = yaml.safe_load(Path(mapping).read_text(encoding="utf-8"))["layouts"]
        self.state_path = self.root / "state.yaml"
        self.state = (yaml.safe_load(self.state_path.read_text(encoding="utf-8"))
                      if self.state_path.exists() else {"pages": {}, "assembled": False})
        deck_types = yaml.safe_load(Path("config/deck_types.yaml").read_text(encoding="utf-8"))
        self.deck_type = deck_types[self.storyline["deck_type"]]
        self.genre = self.deck_type["genre"]
        # One id per build_deck invocation (owner ruling 2026-09-09):
        # every state row and every block record carries it, so a reader
        # can tell "written by the run this row describes" from "left
        # over from an earlier run" by IDENTITY, not by timestamp.
        self.run_id = "%s-%04x" % (datetime.now().strftime("%Y%m%dT%H%M%S"),
                                   os.getpid() & 0xffff)
        global _RUN_ID
        _RUN_ID = self.run_id

    def check_lock(self):
        lock = self.storyline.get("lock")
        if not lock:
            raise SystemExit("storyline.yaml is not frame-locked. Lock it: "
                             "python3 engine/storyline.py --lock %s"
                             % (self.root / "storyline.yaml"))
        now = lock_hash(self.storyline["pages"])
        if now != lock["hash"]:
            raise SystemExit(
                "storyline.yaml changed since the frame lock (%s != %s). "
                "Re-run the checks and lock again (--relock in the entry "
                "flow, or storyline.py --lock after review)."
                % (now, lock["hash"]))

    def line_hash(self, page):
        import yaml as _y
        return hashlib.sha256(_y.safe_dump(page, sort_keys=True)
                              .encode("utf-8")).hexdigest()[:12]

    def page_id(self, page):
        # A pages: the architect's layout. B pages: the ROLE (owner ruling
        # 2026-09-09 - the layout is chosen later, at write_spec time, so
        # it cannot name the page); pre-ruling storylines whose B rows
        # still carry a layout literal keep their old ids.
        if page.get("class") == "A":
            slug = page.get("layout") or page["section"]
        else:
            slug = page.get("role") or page.get("layout") or page["section"]
        slug = slug.replace("tc_agenda_object", "divider")
        return "p%02d_%s" % (page["no"], slug)

    def page_layout(self, page, pid=None):
        """The layout a page HAS: the storyline row's (A pages, brief
        overrides, pre-ruling rows) or the one recorded in its spec.yaml
        by the write_spec-stage choice; None until that choice is made."""
        if page.get("layout"):
            return page["layout"]
        sp = self.root / "pages" / (pid or self.page_id(page)) / "spec.yaml"
        if sp.exists():
            return (yaml.safe_load(sp.read_text(encoding="utf-8")) or {}).get("layout")
        return None

    def page_dir(self, pid):
        d = self.root / "pages" / pid
        d.mkdir(parents=True, exist_ok=True)
        return d

    def status(self, pid):
        return (self.state["pages"].get(pid) or {}).get("status", "pending")

    def set_status(self, pid, status, code=None):
        row = self.state["pages"].setdefault(pid, {"attempts": 0})
        row["status"] = status
        row["at"] = datetime.now().isoformat(timespec="seconds")
        row["run"] = self.run_id
        if code:
            row["code"] = code
        elif "code" in row:
            del row["code"]
        if status.startswith("failed"):
            row["attempts"] = row.get("attempts", 0) + 1
        self.state_path.write_text(yaml.safe_dump(self.state, sort_keys=False),
                                   encoding="utf-8")


_RUN_ID = None  # set by Deck.__init__; one build_deck process = one run
LOG_HEADER = "# dwdg-run run=%s stage=%s at=%s"


def run(cmd, log_to=None, stage=None):
    """Subprocess stage. Its log file's FIRST LINE names the run that wrote
    it (owner ruling 2026-09-09, plan A - same format as block.txt): the
    file is overwritten per stage, so without the header an old passing
    qa.txt reads as the current intercept. Readers match the header's run
    id against the state row's `run`; they never judge by timestamp."""
    t0 = time.time()
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if log_to:
        head = LOG_HEADER % (_RUN_ID, stage or Path(str(cmd[1])).stem,
                             datetime.now().isoformat(timespec="seconds"))
        Path(log_to).write_text(head + "\n" + proc.stdout + proc.stderr,
                                encoding="utf-8")
    if stage:
        print("  [%s %.1fs]" % (stage, time.time() - t0), flush=True)
    return proc


BLOCK_HEADER = "# dwdg-block run=%s code=%s at=%s page=%s"


def block(deck, pid, code, text):
    """An IN-PROCESS intercept: set the failed status, print the text, and
    APPEND it verbatim to pages/<pid>/block.txt under a header naming the
    run, the code and the time (owner ruling 2026-09-09).

    Why a file: of the 16 failed-status sites in this module, 9 are
    in-process gates that until this ruling only print()ed - the block
    reason existed solely in that run's terminal output, and every report
    of it was a retelling nobody could check against a record. Evidence
    that lives only in stdout is not evidence. APPEND, not overwrite: the
    qa.txt overwrite hole (an old passing log read as the current
    intercept) is not to be repeated; the header's run id is what a
    reader matches against the state row's `run`."""
    deck.set_status(pid, "failed", code=code)
    print(text, flush=True)
    rec = "%s\n%s\n" % (BLOCK_HEADER % (deck.run_id, code,
                                        datetime.now().isoformat(timespec="seconds"),
                                        pid), text.rstrip("\n"))
    with open(deck.page_dir(pid) / "block.txt", "a", encoding="utf-8") as fh:
        fh.write(rec)


# ---------------------------------------------------------------------------
# page builders
# ---------------------------------------------------------------------------


def guard_hand_edits(deck, pid, pdir):
    """Pre-rebuild gate (hand-fill protection v1): a page whose final
    carries unruled hand edits, or whose identity does not match its
    manifest, must not be rebuilt. Returns True when the rebuild may
    proceed."""
    from engine.handfill import check_hand_edits, harvest
    final = pdir / "final.pptx"
    if not final.exists():
        return True
    unruled = Path("build/hand_fills") / ("%s.yaml" % pid)
    if unruled.exists():
        block(deck, pid, "hand-fill",
              "  %s BLOCKED: unruled hand-fill queue exists (%s) - a human "
              "confirms each value into the claim layer or discards it "
              "(then delete/archive the file)" % (pid, unruled))
        return False
    status, payload = check_hand_edits(pdir, final)
    if status == "identity-mismatch":
        block(deck, pid, "pptx-identity",
              "  %s BLOCKED: this pptx is not the one this manifest "
              "describes - manifest build %s (%s) vs pptx stamp %s. NOT "
              "treated as hand edits (false positives teach people to "
              "bypass the mechanism). Restore the matching file or rebuild "
              "deliberately after archiving it."
              % (pid, payload["manifest_build_id"],
                 payload["manifest_built_at"], payload["pptx_build_id"]))
        return False
    if status == "hand-edits":
        out, _ = harvest(pdir, pid, payload)
        msg = ["  %s BLOCKED: %d hand-edited slot(s) harvested to %s - "
               "rebuild resumes after each is confirmed into the claim "
               "layer or discarded" % (pid, len(payload), out)]
        for e in payload[:5]:
            msg.append("     - %s: %r -> %r"
                       % (e["slot"], e["as_built"][:40], e["current"][:40]))
        block(deck, pid, "hand-fill", "\n".join(msg))
        return False
    return True


def b_fonts_map(deck, layout):
    """Explicit-size map for B payloads, mirroring render.py's A-side
    logic (two-path inventory find 6: B slots carried no "fonts" key, so
    B text rode template inheritance - the exact hole explicit stamping
    exists to close)."""
    out = {}
    for e in (deck.mapping.get(layout, {}).get("elements") or {}).values():
        if isinstance(e, dict) and e.get("shape_name") and e.get("font_size"):
            out[e["shape_name"]] = e["font_size"]
    return out


def finish_b_page(deck, pid, pdir, layout, slots_json, template, final):
    """B pages now walk THE finishing stack (owner structural ruling
    2026-09-06): postprocess writes a STAGED file, finish_stack runs the
    gates, promotes, and stamps - the same function the direct path and
    A pages use. Returns True/False like the old inline flow."""
    import json as _json
    from engine.build_page import finish_stack
    payload = _json.loads(slots_json.read_text(encoding="utf-8"))
    if "fonts" not in payload:
        payload["fonts"] = b_fonts_map(deck, layout)
        slots_json.write_text(_json.dumps(payload, ensure_ascii=False,
                                          indent=1), encoding="utf-8")
    work = pdir / "template_copy.pptx"
    from engine.verify_stamp import require_template_provenance
    require_template_provenance(template)  # owner ruling 2026-09-07
    shutil.copy(template, work)
    staged_dir = pdir / "_work"
    staged_dir.mkdir(exist_ok=True)
    staged = staged_dir / (pid + ".staging.pptx")
    proc = run([PYTHON, "engine/postprocess.py", str(work), "--slots",
                str(slots_json), "-o", str(staged)],
               log_to=pdir / "build.log")
    work.unlink(missing_ok=True)
    if proc.returncode != 0 or not staged.exists():
        deck.set_status(pid, "failed", code="postprocess")
        print("  %s postprocess failed, see pages/%s/build.log" % (pid, pid))
        return False
    # finish_stack prints its gate verdicts in-process; capture them so
    # the block record carries the WHY, not just the code (owner 2026-09-09)
    import contextlib
    import io
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        rc = finish_stack(staged, final, mapping_path=deck.mapping_path,
                          layout=layout, payload=payload, line_hash=pid)
    captured = buf.getvalue()
    if rc != 0:
        block(deck, pid, "finish%d" % rc,
              "%s  %s finishing stack blocked (code %d) - staged kept"
              % (captured, pid, rc))
        return False
    sys.stdout.write(captured)
    sys.stdout.flush()
    return True


def footnote_overflow_args(slots_payload):
    """The build side records a footnote extension in the page payload
    (footnote_extend); qa_pptx reconciles shapes past the slide edge
    against an EXPECTED count. This is the third direct-path-only
    mechanism the deck chain missed (owner, 2026-09-06) - the flag now
    follows the record on every deck page."""
    return (["--expect-footnote-overflow", "1"]
            if (slots_payload or {}).get("footnote_extend") else [])


def page_quality_args(deck, layout):
    """Extra qa_pptx args every finished page faces (owner rulings
    2026-08-31): the slide-number rule (cover exempt - its layout carries
    no number placeholder by design) and the artifact-level structure rule
    over every body-class slot the layout has."""
    args = []
    if layout != "cover_title":
        args.append("--require-slidenum")
    names = [e.get("shape_name")
             for e in (deck.mapping.get(layout, {}).get("elements") or {}).values()
             if e.get("kind") == "text" and e.get("role") in STRUCTURE_ROLES
             and e.get("shape_name")]
    if names:
        args += ["--require-structure", ",".join(names)]
    return args


def slots_to_blocks(slots, layout_map):
    """{element key: text-or-entry-list} -> postprocess shapes payload.

    A LIST value is the B1 drafter contract: one entry per paragraph,
    {style: head|body|gap, text}. A STRING value is the b_content path
    (statics, brief verbatim), where a newline is a deliberate line break
    - that behaviour predates B1 and stays."""
    shapes = {}
    elements = layout_map.get("elements") or {}
    for key, text in slots.items():
        el = elements.get(key)
        if el is None or not el.get("shape_name"):
            raise SystemExit("no element %r in the layout mapping" % key)
        if isinstance(text, list):
            blocks = []
            for e in text:
                if isinstance(e, str):
                    e = {"style": "body", "text": e}
                if e.get("style") == "gap":
                    blocks.append({"style": "gap"})
                else:
                    blocks.append({"style": e.get("style", "body"),
                                   "runs": [{"text": e.get("text", ""),
                                             "superscript": False}]})
            shapes[el["shape_name"]] = blocks
        else:
            shapes[el["shape_name"]] = [
                {"style": "body", "runs": [{"text": line, "superscript": False}]}
                for line in str(text).split("\n")
            ]
    return shapes


def resolve_b_layout(deck, page, pid):
    """Owner ruling 2026-09-09: a B page's layout is chosen when its
    content exists, not in the skeleton. Order: storyline row (brief
    per-item override or pre-ruling literal) -> spec.yaml already carries
    the choice -> choose now (storyline.select_b_layout: one candidate is
    deterministic, several go to the architect) and record argument_shape,
    layout, layout_reason (and the candidate set) in spec.yaml."""
    if page.get("layout"):
        return page["layout"]
    spec_path = deck.page_dir(pid) / "spec.yaml"
    existing = {}
    if spec_path.exists():
        existing = yaml.safe_load(spec_path.read_text(encoding="utf-8")) or {}
        if existing.get("layout"):
            return existing["layout"]
    from engine.storyline import select_b_layout
    sel = select_b_layout(page, deck.deck_type, {"layouts": deck.mapping},
                          deck.brief, deck.profiles, pid=pid)
    print("  %s layout chosen: %s (argument_shape=%s) - %s"
          % (pid, sel["layout"], sel["argument_shape"], sel["layout_reason"]))
    rec = dict(existing)
    rec.update({"class": "B", "role": page.get("role"),
                "content": page.get("content"),
                "argument_shape": sel["argument_shape"], "layout": sel["layout"],
                "layout_reason": sel["layout_reason"],
                "layout_candidates": sel["candidates"]})
    spec_path.write_text(yaml.safe_dump(rec, sort_keys=False, allow_unicode=True),
                         encoding="utf-8")
    return sel["layout"]


def build_b_page(deck, page, pid):
    content = page.get("content")
    pdir = deck.page_dir(pid)
    if not guard_hand_edits(deck, pid, pdir):
        return False
    layout = resolve_b_layout(deck, page, pid)
    page = dict(page, layout=layout)  # downstream reads page["layout"]
    final = pdir / "final.pptx"
    template = REPO / "brand" / "dwdg" / "layouts" / ("%s.pptx" % layout)

    if content in ("fixed", "derived"):
        # C3 finding (owner 2026-08-31): this branch used to be a bare
        # copy - no postprocess, so blank_on_build/remove_on_build never
        # applied, and NO page QA at all (how a 1-char 'S' stub shipped).
        # Now: postprocess applies the mapping's clearing lists, then the
        # same qa_pptx gate every other page faces.
        man = deck.mapping[layout].get("manual") or {}
        blanks = [r["shape_name"] if isinstance(r, dict) else r
                  for r in man.get("blank_on_build") or []]
        removes = [r["shape_name"] if isinstance(r, dict) else r
                   for r in man.get("remove_on_build") or []]
        shapes = {sn: [{"style": "body",
                        "runs": [{"text": "\u200b", "superscript": False}]}]
                  for sn in blanks}
        # N37 note: NO slot-set reconciliation on fixed/derived pages -
        # for content: fixed the TEMPLATE TEXT IS the content by
        # declaration, so mapped slots are legitimately absent from the
        # payload; reconciliation here would refuse every fixed page.
        slots_json = pdir / "slots.json"
        slots_json.write_text(json.dumps(
            {"shapes": shapes, "warnings": [], "remove": removes},
            ensure_ascii=False, indent=1), encoding="utf-8")
        if not finish_b_page(deck, pid, pdir, layout, slots_json,
                             template, final):
            return False
        qa_cmd = [PYTHON, "qa/qa_pptx.py", str(final),
                  "--expect-zwsp", str(len(blanks))]
        if removes:
            qa_cmd += ["--expect-absent", ",".join(removes)]
        if deck.mapping[layout].get("pipeline_status") == "tc_managed":
            qa_cmd.append("--tc-managed-text")
        qa_cmd += page_quality_args(deck, layout)
        qa = run(qa_cmd, log_to=pdir / "qa.txt", stage="qa")
        if qa.returncode != 0:
            deck.set_status(pid, "failed", code="qa")
            print("  %s QA failed, see pages/%s/qa.txt" % (pid, pid))
            return False
        deck.set_status(pid, "qa_pass")
        return True

    if content == "draft":
        spec_path = pdir / "spec.yaml"
        # the layout-choice record may already sit in spec.yaml without
        # slots (resolve_b_layout writes it first); draft when slots are absent
        if not spec_path.exists() or not (
                yaml.safe_load(spec_path.read_text(encoding="utf-8")) or {}).get("slots"):
            draft_b_spec(deck, page, pid, spec_path)
        row = deck.state["pages"].get(pid) or {}
        if row.get("status") != "draft_confirmed":
            deck.set_status(pid, "draft_pending")
            print("  %s: draft written, awaiting human confirmation "
                  "(--confirm-drafts after reading pages/%s/spec.yaml)"
                  % (pid, pid))
            return False
        slots = yaml.safe_load(spec_path.read_text(encoding="utf-8"))["slots"]
    else:  # brief / tc_manual
        slots = b_content.build_slots(layout, content, deck.brief,
                                      page.get("repeat_item"))

    # A mapped footnote slot on a B page is blanked: B pages cite nothing,
    # and leaving the shape alone ships the template's placeholder sources
    # line (found 2026-08-31 on headed_columns).
    blank_footnote = False
    if "footnote" in (deck.mapping[layout].get("elements") or {}):
        slots.setdefault("footnote", "")
        if not str(slots.get("footnote") or "").strip():
            # B2: an empty footnote placeholder would render its master
            # prompt - blank it the blank_on_build way and COUNT it
            slots["footnote"] = "\u200b"
            blank_footnote = True

    problems = b_page_no_claims({"slots": slots})
    problems += number_without_brief(slots, deck.brief)
    problems += b_footnote_contract(
        slots if not blank_footnote else {})
    if problems:
        block(deck, pid, "b-gates",
              "  %s BLOCKED:\n    %s" % (pid, "\n    ".join(problems)))
        return False

    blocks = slots_to_blocks(slots, deck.mapping[layout])
    for shape_name in ((deck.mapping[layout].get("manual") or {})
                       .get("blank_on_build") or []):
        sn = shape_name["shape_name"] if isinstance(shape_name, dict) else shape_name
        blocks.setdefault(sn, [{"style": "body",
                                "runs": [{"text": "\u200b", "superscript": False}]}])
    removes = [r["shape_name"] if isinstance(r, dict) else r
               for r in ((deck.mapping[layout].get("manual") or {})
                         .get("remove_on_build") or [])]
    els = deck.mapping[layout].get("elements") or {}
    # N37 slot-set reconciliation (owner 2026-09-03: the A-path footnote
    # splice was this hole's live example - same-type holes do not wait
    # for their own). Denominator = the MAPPING's text shape names, a
    # brand file this build never writes, so the payload cannot shrink
    # it. A drafter that silently omits a mapped slot is caught here,
    # not discovered on the page.
    from engine.b_gates import slot_reconcile
    missing_b, declared_n = slot_reconcile(els, blocks)
    if missing_b:
        block(deck, pid, "slot-reconcile",
              "  %s BLOCKED (N37 slot-set reconciliation): mapping "
              "declares text shape(s) %s and the payload does not fill "
              "them; denominator = mapping text elements (%d), filled %d"
              % (pid, missing_b, declared_n, declared_n - len(missing_b)))
        return False
    donors = {e["shape_name"]: els[e["bullets_from"]]["shape_name"]
              for e in els.values()
              if e.get("bullets_from") and e.get("shape_name")
              and els.get(e["bullets_from"], {}).get("shape_name")}
    slots_json = pdir / "slots.json"
    slots_json.write_text(json.dumps({"shapes": blocks, "warnings": [],
                                      "remove": removes,
                                      "bullet_donors": donors},
                                     ensure_ascii=False, indent=1), encoding="utf-8")
    if not finish_b_page(deck, pid, pdir, layout, slots_json,
                         template, final):
        return False
    blanks = len(((deck.mapping[layout].get("manual") or {})
                  .get("blank_on_build") or [])) + (1 if blank_footnote else 0)
    qa_cmd = [PYTHON, "qa/qa_pptx.py", str(final), "--expect-zwsp", str(blanks)]
    if removes:
        qa_cmd += ["--expect-absent", ",".join(removes)]
    qa_cmd += page_quality_args(deck, layout)
    if content == "tc_manual":
        # live tc object text (gantt bars) is out of the prose rules'
        # jurisdiction; structural checks still run
        qa_cmd.append("--tc-managed-text")
    qa = run(qa_cmd, log_to=pdir / "qa.txt", stage="qa")
    if qa.returncode != 0:
        deck.set_status(pid, "failed", code="qa")
        return False
    deck.set_status(pid, "qa_pass")
    return True


def draft_b_spec(deck, page, pid, spec_path):
    """One b_drafter call with the standing retry discipline."""
    profile = load_profile("b_drafter", deck.profiles)
    api_key = load_api_key()
    system = profile.system_prompt()
    layout_map = deck.mapping[page["layout"]]
    caps = {k: {c: v for c, v in el.items()
                if c in ("max_chars", "max_lines", "chars_per_line", "role")}
            for k, el in (layout_map.get("elements") or {}).items()
            if el.get("kind") == "text"}
    # B1: body slots take entry LISTS, everything else a plain string;
    # B2: the footnote is not the drafter's - drop it from the payload so
    # writing it is an unknown-slot error, structurally
    for k, cap in caps.items():
        cap["form"] = ("entry_list" if cap.get("role") in LIST_ROLES
                       else "string")
    caps = {k: c for k, c in caps.items()
            if c.get("role") != "sources_and_notes"}
    rules = load_style_rules("config/style_rules.md")
    payload = {"brief": deck.brief, "page_role": page.get("repeat_item")
               or page["section"], "layout": page["layout"], "slots": caps}
    messages = [{"role": "user", "content": json.dumps(payload, ensure_ascii=False)}]
    result, problems = None, ["no attempt"]
    for _ in range(profile.max_retries):
        text = _post(profile, system, messages, api_key, timeout=300)
        try:
            result = parse_json_response(text)
            slots = result.get("slots") or {}
            problems = []
            unknown = set(slots) - set(caps)
            if unknown:
                problems.append("unknown slots: %s" % sorted(unknown))
            problems += check_b_slots(slots, caps)
            problems += b_footnote_contract(slots)
            def _flat(v):
                if isinstance(v, list):
                    return " ".join(
                        (e.get("text", "") if isinstance(e, dict) else str(e))
                        for e in v)
                return str(v)
            for k, v in slots.items():
                cap = caps.get(k, {}).get("max_chars")
                if cap and len(_flat(v)) > cap:
                    problems.append("slot %r over capacity (%d > %d)"
                                    % (k, len(_flat(v)), cap))
                for hit in rules.check(_flat(v)):
                    if hit.severity == "block":
                        problems.append("style %s in %r: %r"
                                        % (hit.rule, k, hit.matched))
            if "main" in slots and "sidebar" in slots:
                mw = set(_flat(slots["main"]).lower().split())
                sw = [w for w in _flat(slots["sidebar"]).lower().split()
                      if len(w) > 3]
                if sw and sum(1 for w in sw if w in mw) / len(sw) > 0.6:
                    problems.append(
                        "the sidebar repeats the main content (>60 percent "
                        "of its words appear there) - when_to_use forbids a "
                        "sidebar that restates the main body; give it "
                        "discussion priorities instead")
            problems += b_page_no_claims({"slots": slots})
            problems += number_without_brief(slots, deck.brief)
        except LLMError as exc:
            problems = [str(exc)]
        if not problems:
            break
        messages.append({"role": "assistant", "content": text})
        messages.append({"role": "user", "content":
                         "Problems:\n- " + "\n- ".join(problems)
                         + "\nReturn the corrected JSON only."})
    if problems:
        raise SystemExit("b_drafter failed for %s:\n- %s" % (pid, "\n- ".join(problems)))
    # keep the layout-choice record (role / argument_shape / layout_reason /
    # layout_candidates) written by resolve_b_layout before the draft
    prior = (yaml.safe_load(spec_path.read_text(encoding="utf-8")) or {}) \
        if spec_path.exists() else {}
    rec = dict(prior)
    rec.update({"class": "B", "layout": page["layout"], "content": "draft",
                "slots": result["slots"], "notes": result.get("notes") or []})
    spec_path.write_text(yaml.safe_dump(rec, sort_keys=False, allow_unicode=True),
                         encoding="utf-8")


def build_a_page(deck, page, pid):
    pdir = deck.page_dir(pid)
    if not guard_hand_edits(deck, pid, pdir):
        return False
    spec_path = pdir / "spec.yaml"
    if not spec_path.exists():
        cmd = [PYTHON, "engine/write_spec.py", "--claims", deck.claims,
               "--mapping", deck.mapping_path, "--layout", page["layout"],
               "--genre", deck.genre,
               "--use", ",".join(page["claims"]),
               "--thesis", page["thesis"], "-o", str(spec_path)]
        if page.get("relation"):
            cmd += ["--relation", page["relation"]]
        if page.get("layout_reason"):
            cmd += ["--layout-reason", page["layout_reason"]]
        # Title-shape rotation (owner plan C, 2026-09-07): the hint cycles
        # over the deck's A pages in storyline order - deterministic, no
        # cross-page state, so a rebuild of one page keeps its hint.
        _a_pages = [deck.page_id(q) for q in deck.storyline["pages"]
                    if q.get("class") == "A"]
        if pid in _a_pages:
            _hints = ["we-will", "the-work", "open-question", "implicit"]
            cmd += ["--construction-hint", _hints[_a_pages.index(pid) % 4]]
        proc = run(cmd,
                   log_to=pdir / "write_spec.log", stage="spec")
        if proc.returncode != 0 or not spec_path.exists():
            deck.set_status(pid, "failed", code="spec")
            print("  %s write_spec failed, see pages/%s/write_spec.log" % (pid, pid))
            return False
        deck.set_status(pid, "spec_written")

    registry = load_registry(deck.claims)
    spec = yaml.safe_load(spec_path.read_text(encoding="utf-8"))
    # Suppression accumulation (owner (c) 2026-09-03): page-level
    # judgements accumulating into a claim-layer signal, same shape as
    # P2-null feeding data_gaps. THE THRESHOLD (2 pages) IS A TUNABLE
    # HEURISTIC, NOT A CRITERION - set by ruling, not derived. Tuning it
    # should look at the RATIO of suppressing pages to pages citing the
    # claim, not the raw count. Do not let this constant fossilise.
    _mine = {sup["claim"] for sup in (spec.get("suppress_notes") or [])}
    if _mine:
        counts = {c: 1 for c in _mine}
        for other in (deck.root / "pages").glob("*/spec.yaml"):
            if other == spec_path:
                continue
            osup = (yaml.safe_load(other.read_text(encoding="utf-8"))
                    or {}).get("suppress_notes") or []
            for sup in osup:
                if sup.get("claim") in counts:
                    counts[sup["claim"]] += 1
        for cid, n in sorted(counts.items()):
            if n >= 2:
                print("  NOTE-SUPPRESSION ACCUMULATION: %s suppressed on "
                      "%d pages - page-level judgements are adding up; "
                      "review the qualification at the CLAIM layer "
                      "(threshold 2 is a tunable heuristic)" % (cid, n))
    if page.get("relation") == "ordered_member":
        # A5 shim contract (mapping comment made machine-checked, s34):
        # an in-page ordering must SHOW its order - every filled row
        # label starts with its rank numeral (1., 2) in row order.
        labels = [(k, spec.get("slots", {}).get(k))
                  for k in sorted(spec.get("slots") or {})
                  if k.startswith("label_")]
        bad = []
        rank = 0
        for k, v in labels:
            txt = v if isinstance(v, str) else ""
            if not txt.strip():
                continue
            rank += 1
            if not txt.strip().startswith(str(rank)):
                bad.append("%s should start with rank %d, got %r"
                           % (k, rank, txt.strip()[:30]))
        if rank == 0:
            bad.append("no row labels filled on an ordered_member page")
        if bad:
            block(deck, pid, "rank-labels",
                  "  %s BLOCKED (ordered_member rank labels):\n    %s"
                  % (pid, "\n    ".join(bad)))
            return False
    # Denominator rule: drift with nothing snapshotted verifies nothing.
    # An A page always cites claims, so a missing/empty snapshot is a
    # broken input (hand-built or pre-N22 spec), never a pass.
    if not spec.get("snapshot"):
        block(deck, pid, "no-snapshot",
              "  %s BLOCKED: spec has no snapshot, so drift cannot be "
              "checked. Rebuild the spec (delete it and rerun), or add a "
              "snapshot by hand only if you know why it is missing." % pid)
        return False
    drifts = check_drift(spec, registry)
    if drifts:
        block(deck, pid, "drift", "\n".join(
            "  %s DRIFT %s: %r -> %r. Re-read the prose, then either "
            "--accept-drift %s %s or rewrite the page."
            % (pid, cid, old, new, pid, cid) for cid, old, new in drifts))
        return False

    is_chart = any((e or {}).get("kind") == "chart"
                   for e in (deck.mapping[page["layout"]].get("elements") or {}).values())
    if is_chart:
        PP_IO.mkdir(parents=True, exist_ok=True)
        stem = "%s__%s" % (deck.root.name, pid)
        out = PP_IO / (stem + ".ppttc")
        filled = PP_IO / (stem + ".filled.pptx")
        final = PP_IO / (stem + ".final.pptx")
    else:
        out = pdir / "out.pptx"
        filled = final = None

    # --ensure-slidenum withdrawn 2026-09-02 (master TODO item 8's own
    # discipline: transitions retire when the master is fixed): the four
    # content pages carry the placeholder in the master now; the
    # qa-side --require-slidenum guard STAYS.
    cmd = [PYTHON, "engine/build_page.py", str(spec_path), "--claims", deck.claims,
           "--mapping", deck.mapping_path, "-o", str(out), "--fill",
           "--deck-context"]
    if is_chart:
        cmd += ["--filled", str(filled), "--final", str(final)]
    if page.get("table"):
        cmd += ["--table", page["table"]]
        if page.get("table_columns"):
            cmd += ["--table-columns", ",".join(page["table_columns"])]
        if page.get("table_rows"):
            # page-level ROW projection (owner ruling 2026-09-04); the
            # deck chain could not express it until 2026-09-06 - the
            # fourth direct-only mechanism the two-path inventory found,
            # and a hard blocker for the board page at relock
            cmd += ["--table-rows", ",".join(page["table_rows"])]
    proc = run(cmd, log_to=deck.page_dir(pid) / "build.log", stage="build+fill" if is_chart else "build")
    if proc.returncode != 0:
        code = next((c for c in FILL_CODES if "(%s)" % c in proc.stdout + proc.stderr),
                    "build")
        deck.set_status(pid, "failed", code=code)
        print("  %s build failed (%s), see pages/%s/build.log" % (pid, code, pid))
        return False

    man_a = deck.mapping[page["layout"]].get("manual") or {}
    removes = [r["shape_name"] if isinstance(r, dict) else r
               for r in man_a.get("remove_on_build") or []]
    # remove_on_relation (A5 shim, owner 2026-08-31): shapes that are
    # furniture for the layout's normal use but noise (or occluders) when
    # the page carries the named relation. Applied as a second surgical
    # pass on the built page - render does not know the relation.
    cond = [r["shape_name"] if isinstance(r, dict) else r
            for r in (man_a.get("remove_on_relation") or {})
            .get(page.get("relation") or "", [])]
    if cond:
        from engine.postprocess import apply_page as _apply
        # act on the FRESH build product (a stale pages/<pid>/final.pptx
        # from an earlier run would be overwritten by the move below)
        src_final = final if is_chart else out.with_name(out.stem + ".final.pptx")
        _apply(str(src_final), str(src_final), {}, remove=cond)
        print("  removed %d relation-conditional shape(s)" % len(cond))
    removes = removes + cond
    absent_args = ["--expect-absent", ",".join(removes)] if removes else []
    if is_chart:
        for src, dst in ((out, "out.ppttc"), (filled, "filled.pptx"),
                         (final, "final.pptx")):
            if src.exists():
                shutil.move(str(src), pdir / dst)
        slots_src = PP_IO / (out.stem + ".slots.json")
        if slots_src.exists():
            shutil.move(str(slots_src), pdir / "slots.json")
        qa_cmd = [PYTHON, "qa/qa_pptx.py", str(pdir / "final.pptx"),
                  "--ppttc", str(pdir / "out.ppttc"),
                  "--reference", str(pdir / "filled.pptx"),
                  "--expect-zwsp",
                  str(len(((deck.mapping[page["layout"]].get("manual") or {})
                           .get("blank_on_build") or [])))]
        chart_keys = [k for k, e in (deck.mapping[page["layout"]].get("elements") or {}).items()
                      if (e or {}).get("kind") == "chart"]
        charted = [spec["slots"][k]["claim"] for k in chart_keys
                   if isinstance(spec.get("slots", {}).get(k), dict)
                   and spec["slots"][k].get("claim")]
        kinds = {getattr(registry.claims.get(c), "series_kind", None)
                 for c in charted}
        if charted and kinds == {"decomposition"}:
            # drawn totals and percent shares are real quantities here
            qa_cmd.append("--stacked-decomposition")
        from engine.handfill import stamp_and_manifest
        _slots_payload = json.loads((pdir / "slots.json")
                                    .read_text(encoding="utf-8"))
        stamp_and_manifest(pdir, pdir / "final.pptx",
                           list(_slots_payload.get("shapes") or {}),
                           deck.line_hash(page))
        qa = run(qa_cmd + absent_args + page_quality_args(deck, page["layout"])
                 + footnote_overflow_args(_slots_payload),
                 log_to=pdir / "qa.txt", stage="qa")
    else:
        final_chartless = out.with_name(out.stem + ".final.pptx")
        if final_chartless.exists():
            shutil.move(str(final_chartless), pdir / "final.pptx")
        from engine.handfill import stamp_and_manifest
        _sj = out.with_suffix(".slots.json")  # chartless: beside out.pptx
        _sp = json.loads(_sj.read_text(encoding="utf-8")) \
            if _sj.exists() else {"shapes": {}}
        _tc = _sp.get("table_cells") or {}
        stamp_and_manifest(pdir, pdir / "final.pptx",
                           list(_sp.get("shapes") or {}) + list(_tc),
                           deck.line_hash(page), table_cells=_tc)
        qa = run([PYTHON, "qa/qa_pptx.py", str(pdir / "final.pptx"),
                  "--expect-zwsp",
                  str(len(((deck.mapping[page["layout"]].get("manual") or {})
                           .get("blank_on_build") or [])))] + absent_args
                 + page_quality_args(deck, page["layout"])
                 + footnote_overflow_args(_sp),
                 log_to=pdir / "qa.txt", stage="qa")
    if qa.returncode != 0:
        deck.set_status(pid, "failed", code="qa")
        print("  %s QA failed, see pages/%s/qa.txt" % (pid, pid))
        return False
    # heatmap QA on table pages (owner order 2026-09-06: qa_heatmap was
    # wired into NEITHER chain until now)
    if page.get("table"):
        from engine.table_spec import load_table_specs
        _tspec = load_table_specs(deck.claims).get(page["table"]) or {}
        for _col in _tspec.get("columns") or []:
            if _col.get("heatmap"):
                _hq = run([PYTHON, "qa/qa_heatmap.py",
                           str(pdir / "final.pptx"),
                           "--claims", deck.claims,
                           "--spec-name", page["table"],
                           "--column", _col["key"]],
                          log_to=pdir / "qa.txt", stage="qa-heatmap")
                if _hq.returncode != 0:
                    deck.set_status(pid, "failed", code="qa-heatmap")
                    print("  %s heatmap QA failed (column %s)"
                          % (pid, _col["key"]))
                    return False
    deck.set_status(pid, "qa_pass")
    return True


# ---------------------------------------------------------------------------
# the run
# ---------------------------------------------------------------------------


def build_all(deck, only_page=None):
    deck.check_lock()
    pages = deck.storyline["pages"]
    live = {deck.page_id(p) for p in pages}
    for pid in [k for k in deck.state["pages"] if k not in live]:
        print("  dropping orphaned state row %s (page id no longer in the "
              "storyline - a relock changed its layout)" % pid)
        del deck.state["pages"][pid]
    deck.state_path.write_text(yaml.safe_dump(deck.state, sort_keys=False),
                               encoding="utf-8")
    last_fail = (None, 0)  # (code, consecutive count) - R3 breaker
    for page in pages:
        pid = deck.page_id(page)
        if only_page and pid != only_page:
            continue
        status = deck.status(pid)
        # s5.4: a relock that changed this page's storyline line voids its
        # artefacts - the spec on disk was written for the OLD line. The
        # spec is a human-editable file, so it is set aside, never deleted.
        row = deck.state["pages"].get(pid) or {}
        lh = deck.line_hash(page)
        if row.get("line_hash") and row["line_hash"] != lh:
            print("  %s: storyline line changed since it was built - "
                  "superseding its spec and rebuilding" % pid)
            spec_old = deck.root / "pages" / pid / "spec.yaml"
            if spec_old.exists():
                spec_old.rename(spec_old.with_suffix(".yaml.superseded"))
            deck.set_status(pid, "pending")
            status = "pending"
        deck.state["pages"].setdefault(pid, {"attempts": 0})["line_hash"] = lh
        if status == "qa_pass" and not only_page:
            # s7.2: a state row is not trusted on its own - the artefact
            # must exist (no-file philosophy: check the file, not the flag)
            if (deck.root / "pages" / pid / "final.pptx").exists():
                continue
            print("  %s: state says qa_pass but final.pptx is missing - "
                  "demoting to pending and rebuilding" % pid)
            deck.set_status(pid, "pending")
            status = "pending"
        if status == "qa_pass" and only_page:
            deck.set_status(pid, "pending")
        print("== %s (%s %s)" % (pid, page["class"],
                                 deck.page_layout(page, pid) or page.get("role")
                                 or page["section"]))
        # C4 (owner 2026-08-31): standing per-layout warnings declared in
        # mapping manual.warn_on_build print on every build of the layout
        # (e.g. the gantt frame covering the footer band - a tc frame is
        # hand-dragged only, s22, so until the master session the build
        # names the defect instead of hiding it)
        for w in ((deck.mapping.get(deck.page_layout(page, pid) or "", {}) or {})
                  .get("manual") or {}).get("warn_on_build") or []:
            print("  WARNING  %s" % w)
        ok = (build_a_page if page["class"] == "A" else build_b_page)(deck, page, pid)
        code = (deck.state["pages"].get(pid) or {}).get("code")
        if not ok and code in FILL_CODES:
            if code == last_fail[0]:
                last_fail = (code, last_fail[1] + 1)
            else:
                last_fail = (code, 1)
            if last_fail[1] >= 2:
                print("\nCIRCUIT BREAKER (R3): two consecutive pages failed "
                      "with %r. Fill failures are environmental - check for "
                      "an AXModal dialog first, clean PowerPoint up (close "
                      "by name, never kill), see docs/INSTALL.md A2 and A3, then "
                      "resume:\n  python3 engine/build_deck.py --deck %s "
                      "--resume" % (code, deck.root))
                return
        elif ok:
            last_fail = (None, 0)
    summary(deck)


def summary(deck):
    pages = deck.storyline["pages"]
    rows = [(deck.page_id(p), deck.status(deck.page_id(p)),
             (deck.state["pages"].get(deck.page_id(p)) or {}).get("code", ""))
            for p in pages]
    print("\npage status:")
    for pid, status, code in rows:
        print("  %-28s %s %s" % (pid, status, code))
    skip = set(x for x in (getattr(deck, "assemble_skip", "") or "").split(",")
               if x)
    bad = [r for r in rows if r[1] != "qa_pass" and r[0] not in skip]
    if bad:
        print("\n%d page(s) not green. Rerun one: python3 engine/build_deck.py "
              "--deck %s --page <pid>; resume all: --resume" % (len(bad), deck.root))
        return
    if skip:
        # owner-sanctioned PARTIAL assembly (2026-09-07): held pages are
        # assembled OUT, never faked with placeholder or template text.
        # The skip is loud here, in the state file, and in the summary.
        print("\nASSEMBLING WITHOUT %d HELD PAGE(S) (owner ruling - "
              "pending real content, on the manual-finish list):" % len(skip))
        for pid in sorted(skip):
            print("  SKIPPED %s (%s)" % (pid, deck.status(pid)))
    else:
        print("\nall pages green - assembling")
    # Hand-finish guard (owner incident 2026-09-08: F1/F2 tc edits are
    # made ON the assembled deliverable because tc-managed content cannot
    # be filled programmatically - M1 probe, s22. Assembly rebuilds the
    # deliverable from page finals and would WIPE that work). If the
    # state says the current deliverable is hand-finished, assembly
    # refuses unless --overwrite-hand-finish names the cost explicitly.
    hf = deck.state.get("hand_finished")
    if hf and not getattr(deck, "overwrite_hand_finish", False):
        from engine.verify_stamp import sha256 as _sha
        out_p = deck.root / "deck.final.pptx"
        cur = _sha(out_p) if out_p.exists() else None
        match = " (sha matches the stamped hand-finished version)"             if cur == hf.get("sha256") else             " (WARNING: current file sha differs from the stamp - the "             "hand-finished version may already be elsewhere or lost)"
        print("ASSEMBLY REFUSED: deck.final.pptx is stamped hand-finished "
              "(%s by %s)%s. Re-assembling would WIPE the tc-UI work (%s). "
              "If pages changed and assembly is truly needed, rerun with "
              "--overwrite-hand-finish and REDO the manual pass afterwards."
              % (hf.get("date"), hf.get("by"), match,
                 ", ".join(hf.get("items") or [])))
        return
    from engine.assemble import assemble
    pages = [p for p in pages if deck.page_id(p) not in skip]
    finals = [deck.root / "pages" / deck.page_id(p) / "final.pptx" for p in pages]
    out = deck.root / "deck.final.pptx"
    assemble([str(f) for f in finals], out)
    for p in pages:
        pdir = deck.root / "pages" / deck.page_id(p)
        ppttc = pdir / "out.ppttc"
        if ppttc.exists():
            qa = run([PYTHON, "qa/qa_pptx.py", str(out), "--ppttc", str(ppttc)])
            applied = "chart-data-applied OK" if "present in chart values" \
                in qa.stdout else "CHART DATA MISSING"
            print("  %s: %s" % (deck.page_id(p), applied))
    # Deliverable page-number rule (owner 2026-08-31, s27 denominators):
    # every slide except the cover carries a slide-number placeholder with
    # content. Checked on the ASSEMBLED file - the deliverable, not the
    # parts - and a miss refuses the assembly.
    import zipfile as _zf
    from lxml import etree as _et
    _P = "{http://schemas.openxmlformats.org/presentationml/2006/main}"
    _A = "{http://schemas.openxmlformats.org/drawingml/2006/main}"
    _z = _zf.ZipFile(str(out))
    _slides = sorted((n for n in _z.namelist()
                      if n.startswith("ppt/slides/slide") and n.endswith(".xml")),
                     key=lambda n: int("".join(ch for ch in n if ch.isdigit())))
    _missing = []
    for _part in _slides[1:]:  # slide 1 is the cover, exempt by design
        _root = _et.fromstring(_z.read(_part))
        _ok = False
        for _sp in _root.iter(_P + "sp"):
            _ph = _sp.find(".//" + _P + "ph")
            if _ph is not None and _ph.get("type") == "sldNum":
                if "".join(t.text or "" for t in _sp.iter(_A + "t")).strip():
                    _ok = True
        if not _ok:
            _missing.append(_part)
    if _missing:
        print("page-number check FAILED on %d of %d non-cover slide(s): %s"
              % (len(_missing), len(_slides) - 1, ", ".join(_missing)))
        raise SystemExit("assembly refused: pages without a page number")
    print("page-number check: %d of %d non-cover slide(s) carry a number "
          "(cover exempt by design)" % (len(_slides) - 1, len(_slides) - 1))
    # Deliverable QA (owner finding 2026-09-07 #1): the assembled file is the
    # deliverable - a PASS on the parts proves nothing about it. Three gates
    # rerun HERE, on deck.final.pptx itself, and a miss refuses the assembly.
    # zwsp: each page's count was gate-asserted at its own build
    # (--expect-zwsp); the deck must carry exactly the sum - assembly may
    # neither add nor drop an invisible run.
    from pptx import Presentation as _Pres

    def _zwsp_count(path):
        _n = 0
        for _sl in _Pres(str(path)).slides:
            for _sh in _sl.shapes:
                if _sh.has_text_frame:
                    _n += _sh.text_frame.text.count("\u200b")
                if _sh.has_table:
                    for _row in _sh.table.rows:
                        for _c in _row.cells:
                            _n += _c.text_frame.text.count("\u200b")
        return _n

    _expect_z = sum(_zwsp_count(f) for f in finals)
    _deck_z = _zwsp_count(out)
    if _deck_z != _expect_z:
        raise SystemExit("assembly refused: deliverable carries %d U+200B, "
                         "gate-asserted page sum is %d" % (_deck_z, _expect_z))
    print("deliverable zwsp: %d, equals the sum asserted page by page"
          % _deck_z)
    for _script in ("qa/qa_language.py", "qa/qa_numfmt.py"):
        _r = run([PYTHON, _script, str(out)])
        if _r.returncode != 0:
            print(_r.stdout)
            raise SystemExit("assembly refused: %s failed on the assembled "
                             "file" % _script)
    print("deliverable QA: qa_language, qa_numfmt PASS on the assembled file")
    # Title-shape concentration (owner ruling 2026-09-07, plan C): one
    # construction dominating the content titles reads as machine output.
    # REPORT-ONLY by ruling - the writer varies construction via rotating
    # hints; this line is the deck-level eye that says whether it worked.
    # Threshold: any one shape on MORE THAN A THIRD of content titles.
    import re as _re
    _shapes = {
        "we-will": _re.compile(r"\bWe will\b"),
        "the-work": _re.compile(
            r"\bThe (work|forecast|screen|analysis|review)\b"),
        "open-question": _re.compile(
            r"\bWhether\b|\bis (the )?open\b|\bopen question\b|\?"),
    }
    _titles = []
    for _sl in _Pres(str(out)).slides:
        for _sh in _sl.shapes:
            if _sh.has_text_frame and _sh.name == "slot_title":
                _t = _sh.text_frame.text.strip()
                if len(_t) >= 40:  # content titles; labels/dividers exempt
                    _titles.append(_t)
    if _titles:
        _counts = {}
        for _t in _titles:
            _k = next((k for k, rx in _shapes.items() if rx.search(_t)),
                      "implicit")
            _counts[_k] = _counts.get(_k, 0) + 1
        _line = ", ".join("%s %d" % kv for kv in sorted(_counts.items()))
        print("title shapes over %d content title(s): %s" % (len(_titles), _line))
        for _k, _n in _counts.items():
            # "implicit" is the residual bucket (everything unmatched:
            # B-page titles, credential statements) - residual membership
            # is not evidence of sameness; only NAMED shapes flag.
            if _k == "implicit":
                continue
            if _n * 3 > len(_titles):
                print("  NOTE title-shape concentration: %r on %d of %d "
                      "content titles (over a third) - vary the "
                      "construction (report-only by owner ruling)"
                      % (_k, _n, len(_titles)))
    deck.state["assembled"] = ("partial (skipped: %s)" % ", ".join(sorted(skip))) if skip else True
    deck.state_path.write_text(yaml.safe_dump(deck.state, sort_keys=False),
                               encoding="utf-8")
    print("deck assembled: %s" % out)
    # C2/C5 (owner 2026-08-31): the manual finish list is data, not a
    # hardcoded sentence - per-layout rows live in mapping manual.finish
    # (item + mandatory flag) and only layouts present in the deck print.
    # Rulings-unreconciled slice, mechanized (owner 2026-09-07): a layout
    # registered in the brand pack and allowed by this deck type, yet on
    # no page of the locked storyline, gets ONE info line - the variant
    # that cost a master session with no page to carry it must at least
    # announce itself. Report-only.
    _used_layouts = {deck.page_layout(p) for p in deck.storyline["pages"]}
    _dt_path = Path("config/deck_types.yaml")
    _allowed = set()
    if _dt_path.exists():
        _dt = yaml.safe_load(_dt_path.read_text(encoding="utf-8"))
        for _t in (_dt or {}).values():
            if not isinstance(_t, dict):
                continue
            _allowed.update(_t.get("allowed_layouts") or [])  # B pool, 2026-09-09
            for _sec in _t.get("sections") or []:
                _allowed.update(_sec.get("allowed_layouts") or [])
                for _pg in _sec.get("pages") or []:
                    _allowed.add(_pg.get("layout"))
    _idle = sorted((_allowed & set(deck.mapping)) - _used_layouts
                   - {None, "layouts", "typography", "params"})
    for _lay in _idle:
        print("note: layout %r is registered and allowed but carried by no "
              "page of the locked storyline (rulings-reconciliation slice, "
              "owner 2026-09-07)" % _lay)
    print("manual finish list:")
    seen_layouts, rows = set(), []
    for p in pages:
        lay = deck.page_layout(p)
        if not lay or lay in seen_layouts:
            continue
        seen_layouts.add(lay)
        for f in ((deck.mapping.get(lay, {}).get("manual") or {})
                  .get("finish") or []):
            rows.append((lay, f.get("item", str(f)),
                         bool(f.get("mandatory"))))
    for lay, item, mand in rows:
        print("  %s[%s] %s" % ("[required] " if mand else "", lay, item))
    if not rows:
        print("  (none declared for this deck's layouts)")


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--deck", required=True, help="deck directory")
    ap.add_argument("--claims", help="project registry, defaults to the storyline's claims_dir")
    ap.add_argument("--mapping", default="brand/dwdg/mapping.yaml")
    ap.add_argument("--profiles", default="config/profiles.yaml")
    ap.add_argument("--resume", action="store_true")
    ap.add_argument("--page", help="rebuild exactly this page id")
    ap.add_argument("--overwrite-hand-finish", action="store_true",
                    help="assemble even though the deliverable is stamped "
                         "hand-finished - WIPES the tc-UI work; the manual "
                         "pass must be redone")
    ap.add_argument("--assemble-skip", default="",
                    help="comma-separated page ids to assemble WITHOUT "
                         "(owner-sanctioned partial assembly; held pages "
                         "are skipped loudly, never faked)")
    ap.add_argument("--confirm-drafts", action="store_true",
                    help="mark every draft_pending B page as human-confirmed")
    ap.add_argument("--accept-drift", nargs=2, metavar=("PAGE", "CLAIM"),
                    help="after re-reading the prose: refresh the snapshot")
    args = ap.parse_args()

    deck = Deck(args.deck, args.claims, args.mapping, args.profiles)
    deck.assemble_skip = args.assemble_skip
    deck.overwrite_hand_finish = args.overwrite_hand_finish

    if args.confirm_drafts:
        # with --page, confirm ONLY that draft (owner flow 2026-09-07:
        # pages are confirmed one by one as the owner reads them; a
        # blanket confirm would sweep up drafts still under review)
        n = 0
        for pid, row in deck.state["pages"].items():
            if args.page and pid != args.page:
                continue
            if row.get("status") == "draft_pending":
                deck.set_status(pid, "draft_confirmed")
                n += 1
        print("confirmed %d draft(s). Resume the build: --resume" % n)
        return

    if args.accept_drift:
        pid, cid = args.accept_drift
        spec_path = deck.root / "pages" / pid / "spec.yaml"
        spec = yaml.safe_load(spec_path.read_text(encoding="utf-8"))
        registry = load_registry(deck.claims)
        from engine.drift import rendered_now
        spec.setdefault("snapshot", {})[cid] = rendered_now(registry.claims[cid])
        spec_path.write_text(yaml.safe_dump(spec, sort_keys=False,
                                            allow_unicode=True), encoding="utf-8")
        deck.set_status(pid, "pending")
        print("snapshot for %s on %s refreshed; page marked pending" % (cid, pid))
        return

    build_all(deck, only_page=args.page)


if __name__ == "__main__":
    sys.exit(main())
