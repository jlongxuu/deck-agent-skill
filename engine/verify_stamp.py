#!/usr/bin/env python3
"""Human-verification stamps for brand pptx files (owner ruling 2026-09-07).

Born from the master-corruption incident: a programmatic slide clone
corrupted master_all_layouts.pptx while every script-level check passed
(dangling r:ids zero, split verified, mapping-sync PASS, AppleScript
open "clean") - and the standing gate, a HUMAN PowerPoint open-verify
(TODO-11 gate 4), had been silently stood in for by a script. Two rules,
both structural rather than disciplinary:

1. A stamp is created ONLY by a human PowerPoint open-verify. AppleScript
   may pre-screen (catches never-opens / crash-on-open), but a pre-screen
   pass is NOT a stamp - the scripted open of the corrupt master reported
   clean (a queryable presentation, saved=true, no dialog) where a human
   open got a repair prompt and a crash. A stamp row needs verified_by
   AND a non-empty note saying what the verifier saw (slide count,
   dialogs); an empty note is not a stamp.

2. The stamp binds the file's sha256. Any byte change invalidates it and
   the downstream consumers (split_layouts, template loads) refuse -
   "edited the master without re-verifying" is unrepresentable, not
   merely forbidden.

Gate 0 (part-ownership cardinality) also lives here: the corruption class
was "every reference valid, whole structure invalid" - two slides
sharing one tags part and one oleObject part. The single-owner /
shareable split below is NOT a guess: it is measured from PowerPoint's
own behaviour inside this very master, where page 16 (PowerPoint's own
duplicate of page 1) SHARES image15.emf and slideLayout3 but got its OWN
tag parts (tag246-280 vs tag29-73) and its OWN oleObject (oleObject22
vs oleObject7). What PowerPoint never produces, it may refuse to open
(diagnosis 2026-09-07, revision_01).
"""
import hashlib
import json
import re
import zipfile
from datetime import date
from pathlib import Path

import yaml

REGISTRY = Path(__file__).resolve().parents[1] / "brand" / "dwdg" / "verified.yaml"

# Measured TWICE from PowerPoint's own duplication behaviour in this
# master. Page 16 (its duplicate of page 1): fresh tags, fresh oleObject,
# shared image + slideLayout. Page 18 (the owner's hand duplicate of
# page 7, 2026-09-07): fresh tags (tag282) and fresh notesSlide, but
# SHARED oleObject13.bin and image26.emf - and that master passed the
# owner's open-verify with no repair prompt. So oleObject is SHAREABLE
# (the first gate 0 version listed it single-owner and false-blocked the
# owner-verified master - corrected same day), and the corruption
# culprit narrows to TAGS sharing: the only ownership difference left
# between the corrupt zip clone (shared tag172) and the clean hand
# duplicate (fresh tag282).
SINGLE_OWNER_TYPES = ("tags", "notesSlide")
SHAREABLE_TYPES = ("image", "slideLayout", "hyperlink", "oleObject")


class StampError(Exception):
    pass


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def load_stamps(registry=REGISTRY):
    p = Path(registry)
    if not p.exists():
        return {}
    doc = yaml.safe_load(p.read_text(encoding="utf-8")) or {}
    out = {}
    for row in doc.get("stamps") or []:
        sha = (row.get("sha256") or "").strip().lower()
        # verified_by AND a non-empty note are what MAKE a stamp (owner:
        # the registry must answer who stamped and what they saw).
        if sha and (row.get("verified_by") or "").strip() \
                and (row.get("note") or "").strip():
            out[sha] = row
    return out


def require_stamp(path, registry=REGISTRY):
    """Raise unless `path`'s current sha256 carries a valid human stamp."""
    digest = sha256(path)
    row = load_stamps(registry).get(digest)
    if row is None:
        raise StampError(
            "%s (sha256 %s...) carries NO valid human-verification stamp in "
            "%s - a human PowerPoint open-verify must stamp this exact sha "
            "before it is consumed (owner ruling 2026-09-07; script "
            "pre-screens never stamp, empty notes do not count)"
            % (Path(path).name, digest[:12], registry))
    return digest, row


def part_ownership_violations(pptx_path):
    """Gate 0: single-owner parts (tags/oleObject/notesSlide) referenced by
    more than one slide. Returns list of violation strings."""
    owners = {}
    with zipfile.ZipFile(str(pptx_path)) as z:
        for name in z.namelist():
            m = re.match(r"ppt/slides/_rels/(slide\d+)\.xml\.rels$", name)
            if not m:
                continue
            body = z.read(name).decode("utf-8")
            for rel in re.finditer(
                    r'<Relationship[^>]*Type="[^"]*/(\w+)"[^>]*Target="([^"]+)"'
                    r'|<Relationship[^>]*Target="([^"]+)"[^>]*Type="[^"]*/(\w+)"',
                    body):
                typ = rel.group(1) or rel.group(4)
                tgt = rel.group(2) or rel.group(3)
                if typ in SINGLE_OWNER_TYPES and not tgt.startswith("http"):
                    owners.setdefault((typ, tgt), []).append(m.group(1))
    return ["%s %s owned by %s - single-owner part type (measured from "
            "PowerPoint's own page-16 duplication behaviour) referenced by "
            "%d slides" % (typ, tgt, "+".join(slides), len(slides))
            for (typ, tgt), slides in sorted(owners.items())
            if len(slides) > 1]


def slide_list_violations(pptx_path):
    """gate 0, blind-spot class 2 (owner ruling 2026-09-14, after the toc_demo
    repair prompt): every sldIdLst entry names a DIFFERENT, EXISTING slide
    part, and every slide part in the package is referenced by sldIdLst
    exactly once (orphans and double references both reported). The
    2026-09-14 file had two sldIds on one part after a part-name reuse;
    every reference-level scan passed on it."""
    from lxml import etree
    R = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"
    P = "{http://schemas.openxmlformats.org/presentationml/2006/main}"
    problems = []
    with zipfile.ZipFile(str(pptx_path)) as z:
        names = set(z.namelist())
        dup_entries = [n for n, c in __import__("collections").Counter(z.namelist()).items() if c > 1]
        if dup_entries:
            problems.append("duplicate zip entries (two parts with one name): %s" % dup_entries)
        rels = {}
        rel_xml = etree.fromstring(z.read("ppt/_rels/presentation.xml.rels"))
        for rel in rel_xml:
            tgt = rel.get("Target")
            rels[rel.get("Id")] = ("ppt/" + tgt.lstrip("/").replace("ppt/", "", 1)) if not tgt.startswith("/") else tgt.lstrip("/")
        pres = etree.fromstring(z.read("ppt/presentation.xml"))
        listed = []
        for sld in pres.iter(P + "sldId"):
            rid = sld.get(R + "id")
            if rid not in rels:
                problems.append("sldId %s: r:id %s has no relationship" % (sld.get("id"), rid)); continue
            tgt = rels[rid]
            if tgt not in names:
                problems.append("sldId %s -> %s: slide part missing from the package" % (sld.get("id"), tgt))
            listed.append(tgt)
        from collections import Counter
        for tgt, c in Counter(listed).items():
            if c > 1:
                problems.append("%s is listed %d times in sldIdLst (two pages share one slide part)" % (tgt, c))
        slide_parts = sorted(n for n in names if re.fullmatch(r"ppt/slides/slide\d+\.xml", n))
        for sp in slide_parts:
            if sp not in listed:
                problems.append("%s is in the package but not in sldIdLst (orphan slide part)" % sp)
    return problems


def package_structure_violations(pptx_path):
    """gate 0 as a set: part-ownership cardinality, the slide-list checks,
    and part-level XML schema validity (engine/xml_schema, 2026-09-14).
    Every path that writes a .pptx runs this after the write."""
    from engine.xml_schema import xml_schema_violations
    return (part_ownership_violations(pptx_path) + slide_list_violations(pptx_path)
            + xml_schema_violations(pptx_path))


def keep_evidence(pptx_path, reason):
    """Copy a file that failed gate 0 into build/experiments/ with a timestamp
    and a note; the original stays where it is. Returns the copy's path."""
    import shutil
    import time as _t
    from pathlib import Path as _P
    src = _P(pptx_path)
    ts = _t.strftime("%Y%m%d_%H%M%S")
    d = _P(__file__).resolve().parents[1] / "build" / "experiments" / ("structure_fail_%s" % ts)
    d.mkdir(parents=True, exist_ok=True)
    dst = d / ("%s_STRUCTURE_FAIL_%s%s" % (src.stem, ts, src.suffix))
    shutil.copy2(src, dst)
    (d / "README.txt").write_text("gate 0 (package structure) failed on %s at %s:\n%s\nThe original is untouched; this is a byte-for-byte copy.\n"
                                  % (src, ts, reason), encoding="utf-8")
    return dst


def write_provenance(out_dir, master_path, master_sha, files):
    payload = {"master": str(master_path), "master_sha256": master_sha,
               "split_date": str(date.today()),
               "files": {n: sha256(p) for n, p in files.items()}}
    (Path(out_dir) / ".split_provenance.json").write_text(
        json.dumps(payload, indent=1), encoding="utf-8")
    return payload


def require_template_provenance(template_path, registry=REGISTRY):
    """A layout template may be consumed only if (a) its bytes match the
    split provenance sidecar and (b) the master sha it was split from is
    human-stamped."""
    t = Path(template_path)
    side = t.parent / ".split_provenance.json"
    if not side.exists():
        raise StampError(
            "%s has no split provenance sidecar (%s missing) - re-run "
            "split_layouts from a stamped master" % (t.name, side))
    doc = json.loads(side.read_text(encoding="utf-8"))
    want = (doc.get("files") or {}).get(t.name)
    if want is None:
        raise StampError("%s is not in the split provenance sidecar - not a "
                         "split product of the recorded master" % t.name)
    if sha256(t) != want:
        raise StampError(
            "%s differs from the sidecar's recorded sha - the file changed "
            "after the split; re-split from a stamped master" % t.name)
    m_sha = doc.get("master_sha256", "")
    if m_sha not in load_stamps(registry):
        raise StampError(
            "%s was split from master sha %s..., which carries no valid "
            "human stamp - re-verify and re-stamp the master, then re-split"
            % (t.name, m_sha[:12]))
    return True
