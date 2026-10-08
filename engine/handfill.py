#!/usr/bin/env python3
"""Hand-fill protection v1 (owner approved 2026-09-02, queue-jumped).

Every successful page build writes an AS-BUILT MANIFEST beside
final.pptx: the rendered text of every PIPELINE-RENDERED shape (exactly
the shapes the postprocess payload filled - tc-managed zones, manual
asset drops, page-number fields and chart shapes are never in that
payload, so they are excluded by construction and an analyst working in
the tc UI is never mistaken for a hand-editor).

Identity (owner's v1 addition): a manifest must PROVE which build it
describes. The build stamps a build id into the pptx core properties
(comments field); the manifest carries the same id plus the file's
sha256, the page line_hash and a timestamp. On check, an id mismatch is
reported as "this pptx is not the one this manifest describes" with
both identities - NEVER treated as hand edits: false positives would
teach people to distrust and bypass the mechanism, which is worse than
no mechanism.

Detection -> harvest -> block: differing slots are harvested into
build/hand_fills/<pid>.yaml and the page's rebuild blocks until a human
rules each item (confirm = the value enters the claim layer through
review; discard = recorded). There is no keep-in-pptx-only option.
"""
import hashlib
import json
import uuid
from datetime import datetime
from pathlib import Path

from pptx import Presentation

MANIFEST = "as_built.json"
BUILD_ID_PREFIX = "dwdg-build:"


def manifest_path(pdir, final_path):
    """Per-stem manifest name (owner 2026-09-03): direct runs sharing one
    directory were overwriting each other's manifests - the later build
    ERASED the earlier build's evidence, the file-verification family
    again. Deck pages (final.pptx in their own page dir) get
    final.as_built.json; a legacy plain as_built.json is still READ as a
    fallback so existing pages stay guarded until their next build."""
    from pathlib import Path as _P
    stem = _P(final_path).name
    if stem.endswith(".pptx"):
        stem = stem[:-len(".pptx")]
    return _P(pdir) / ("%s.as_built.json" % stem)


def _sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()[:16]


def _slot_texts_from_pptx(pptx_path, slot_names, table_expected=None):
    """Texts of the rendered slots, read back from the file. Two address
    forms (owner amendment 2026-09-02): plain shape names, and table-cell
    addresses that hang on STABLE names - entity and column - never on
    grid positions, so inserting a band between two entities does not
    shift every address below it:

        table:<spec>:<entity>:<colkey>   data cell
        table:<spec>:row:<entity>        the entity-label cell (col 0)
        table:<spec>:header:<colkey>     header cell (grid row 0 - the
                                         one position that IS stable)
        table:<spec>:legend              the merged marker-legend row
        band:<value>                     a merged grouping band

    Column lookup goes through the as-built header LABELS
    (table_expected carries them: the payload at stamp time, the
    manifest's own slots at check time). An address that no longer
    resolves - entity gone from column 0, header label gone from row 0 -
    reads back as the sentinel below, so a structural hand edit is
    reported rather than silently skipped."""
    prs = Presentation(str(pptx_path))
    out = {}
    for sh in prs.slides[0].shapes:
        if sh.name in slot_names and sh.has_text_frame:
            out[sh.name] = sh.text_frame.text
    taddrs = [n for n in slot_names
              if n.startswith("table:") or n.startswith("band:")]
    if taddrs:
        out.update(_table_texts(prs, taddrs, table_expected or {}))
    return out


UNRESOLVED = "(address unresolvable - table structure changed)"


def _table_texts(prs, addresses, expected):
    tables = [sh for sh in prs.slides[0].shapes if sh.has_table]
    out = {a: UNRESOLVED for a in addresses}
    if len(tables) != 1:
        return out  # zero or ambiguous - every address unresolvable
    tbl = tables[0].table
    n_cols = len(tbl.columns)

    def full_band_rows():
        for r in range(1, len(tbl.rows)):
            c0 = tbl.cell(r, 0)
            if c0.is_merge_origin and c0.span_width == n_cols:
                yield r, c0

    header_pos = {tbl.cell(0, c).text: c for c in range(n_cols)}
    # a two-layer header (rating matrices, 2026-09-14): the corner cell
    # spans both rows, the leaf labels sit on row 1 - read them too
    if len(tbl.rows) > 1 and tbl.cell(1, 0).is_spanned:
        for c in range(n_cols):
            t = tbl.cell(1, c).text
            if t and t not in header_pos:
                header_pos[t] = c
    # colkey -> col index, via the as-built header labels
    col_of = {}
    for a, txt in expected.items():
        parts = a.split(":")
        if len(parts) == 4 and parts[2] == "header":
            col_of[parts[3]] = header_pos.get(txt)
    # axis header (owner order 2026-09-15): a table whose header row was
    # replaced by an axis has NO header row - the payload carries no
    # header address, the column keys are positional (c1..cN) and the
    # entity rows start on grid row 0
    headerless = bool(expected) and not any(a.split(":")[2:3] == ["header"] for a in expected)
    if headerless:
        col_of = {"c%d" % c: c for c in range(1, n_cols)}
    band_rows = list(full_band_rows())
    ent_row = {}
    band_idx = {r for r, _ in band_rows}
    for r in range(0 if headerless else 1, len(tbl.rows)):
        if r not in band_idx:
            ent_row.setdefault(tbl.cell(r, 0).text, r)

    # a row label may PRINT with a source marker after it (owner order
    # 2026-10-09: a table whose rows name their own sources). The address
    # keeps the stable label; the saved cell reads label + marker, so the
    # row is found through the expected text exactly as a header column is.
    row_text = {}
    for a, txt in expected.items():
        parts = a.split(":")
        if len(parts) == 4 and parts[2] == "row":
            row_text[parts[3]] = txt

    def row_of(label):
        r = ent_row.get(row_text.get(label, label))
        return r if r is not None else ent_row.get(label)

    for a in addresses:
        parts = a.split(":")
        if parts[0] == "band" and len(parts) == 2:
            hit = [c0 for r, c0 in band_rows if c0.text == parts[1]]
            if len(hit) == 1:
                out[a] = hit[0].text
        elif parts[0] == "table" and len(parts) == 3 and parts[2] == "legend":
            if band_rows:
                r, c0 = band_rows[-1]
                if r == len(tbl.rows) - 1:
                    out[a] = c0.text
        elif parts[0] == "table" and len(parts) == 4:
            _, spec, p2, p3 = parts
            if p2 == "group":
                # upper header layer (2026-09-14): the group label sits in a
                # merge-origin cell of row 0
                hit = [tbl.cell(0, c).text for c in range(n_cols)
                       if tbl.cell(0, c).text == expected.get(a) and not tbl.cell(0, c).is_spanned]
                if len(hit) == 1:
                    out[a] = hit[0]
            elif p2 == "header":
                c = header_pos.get(expected.get(a))
                if c is not None:
                    hr = 1 if (len(tbl.rows) > 1 and tbl.cell(1, 0).is_spanned and tbl.cell(0, c).text != expected.get(a)) else 0
                    out[a] = tbl.cell(hr, c).text
            elif p2 == "row":
                r = row_of(p3)
                if r is not None:
                    out[a] = tbl.cell(r, 0).text
            else:
                r, c = row_of(p2), col_of.get(p3)
                if r is not None and c is not None:
                    out[a] = tbl.cell(r, c).text
    return out


def stamp_and_manifest(pdir, final_path, rendered_slot_names, line_hash,
                       table_cells=None):
    """Stamp a build id into the pptx, then write the manifest. Called
    after postprocess, BEFORE qa (qa sees the stamped file)."""
    pdir = Path(pdir)
    build_id = uuid.uuid4().hex[:12]
    prs = Presentation(str(final_path))
    prs.core_properties.comments = BUILD_ID_PREFIX + build_id
    prs.save(str(final_path))
    slots = _slot_texts_from_pptx(final_path, set(rendered_slot_names),
                                  table_expected=table_cells)
    manifest = {
        "build_id": build_id,
        "built_at": datetime.now().isoformat(timespec="seconds"),
        "line_hash": line_hash,
        "pptx_sha256": _sha(final_path),
        "slots": slots,
    }
    manifest_path(pdir, final_path).write_text(
        json.dumps(manifest, ensure_ascii=False, indent=1),
        encoding="utf-8")
    return build_id


def check_hand_edits(pdir, final_path):
    """Returns (status, payload):
    ("no-manifest", None)   - legacy page, nothing to check
    ("clean", None)         - untouched since the manifested build
    ("identity-mismatch", {expected, found}) - NOT hand edits
    ("hand-edits", [{slot, as_built, current}, ...])
    """
    pdir = Path(pdir)
    mpath = manifest_path(pdir, final_path)
    if not mpath.exists():
        legacy = pdir / MANIFEST
        if legacy.exists():
            mpath = legacy   # pre-2026-09-03 manifest; replaced next build
        else:
            return "no-manifest", None
    manifest = json.loads(mpath.read_text(encoding="utf-8"))
    if _sha(final_path) == manifest["pptx_sha256"]:
        return "clean", None
    prs = Presentation(str(final_path))
    comments = prs.core_properties.comments or ""
    found_id = comments[len(BUILD_ID_PREFIX):] \
        if comments.startswith(BUILD_ID_PREFIX) else None
    if found_id != manifest["build_id"]:
        return "identity-mismatch", {
            "manifest_build_id": manifest["build_id"],
            "manifest_built_at": manifest["built_at"],
            "pptx_build_id": found_id or "(no dwdg-build stamp)"}
    current = _slot_texts_from_pptx(final_path, set(manifest["slots"]),
                                    table_expected=manifest["slots"])
    edits = []
    for slot, as_built in manifest["slots"].items():
        cur = current.get(slot)
        if cur is None:
            # DELETION is a hand-edit form too (owner 2026-09-03): the
            # manifest has the slot, the pptx no longer does. A
            # consultant deleting a note is exercising judgement - the
            # detection feeds the SAME review flow (confirm the deletion
            # -> handled at the claim layer / page exception per the
            # pending ruling; discard -> restored), never an error
            # thrown back at them.
            cur = "(deleted - shape or cell no longer in the pptx)"
        if cur != as_built:
            edits.append({"slot": slot, "as_built": as_built, "current": cur})
    if not edits:
        return "clean", None  # non-slot change (e.g. tc relayout) - not ours
    return "hand-edits", edits


def harvest(pdir, pid, edits):
    """Write the review queue. Never overwrites unruled items."""
    import yaml
    out = Path("build/hand_fills") / ("%s.yaml" % pid)
    out.parent.mkdir(parents=True, exist_ok=True)
    doc = {"page": pid,
           "detected_at": datetime.now().isoformat(timespec="seconds"),
           "ruling": None,  # a human writes confirm/discard per item
           "items": edits,
           "note": "Rule each item: CONFIRM = the value enters the claim "
                   "layer through review (then rebuild reproduces it); "
                   "DISCARD = recorded and dropped. No keep-in-pptx-only."}
    if out.exists():
        return out, False
    out.write_text(yaml.safe_dump(doc, sort_keys=False, allow_unicode=True,
                                  width=78), encoding="utf-8")
    return out, True
