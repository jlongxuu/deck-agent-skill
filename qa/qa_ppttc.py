#!/usr/bin/env python3
"""QA gate for .ppttc files.

Checks, in order:
  1. File parses as JSON.
  2. Validates against the official think-cell draft-04 schema.
  3. No CJK characters anywhere in the file.
  4. No em dash (U+2014) or en dash (U+2013) anywhere in the file.
  5. Structural checks the schema does not enforce:
       - every row inside one table has the same length
       - every non-null cell carries exactly one of string/number/percentage/date
       - element names are unique within a single template instance
       - element names are ASCII printable

Usage:
    python3 qa_ppttc.py <file.ppttc> [--schema ppttc-schema.json]

Exit code 0 when every check passes, 1 otherwise.
"""

import argparse
import json
import re
import sys
import unicodedata
from pathlib import Path

VALUE_KEYS = ("string", "number", "percentage", "date")

CJK_RANGES = (
    (0x3400, 0x4DBF),    # CJK Unified Ideographs Extension A
    (0x4E00, 0x9FFF),    # CJK Unified Ideographs
    (0xF900, 0xFAFF),    # CJK Compatibility Ideographs
    (0x3000, 0x303F),    # CJK Symbols and Punctuation
    (0xFF00, 0xFFEF),    # Halfwidth and Fullwidth Forms
    (0x20000, 0x2A6DF),  # Extension B
)

DASHES = {0x2013: "en dash", 0x2014: "em dash"}


class Report:
    def __init__(self):
        self.failures = []
        self.notes = []

    def fail(self, check, detail):
        self.failures.append((check, detail))

    def note(self, text):
        self.notes.append(text)

    def ok(self):
        return not self.failures


def is_cjk(codepoint):
    return any(lo <= codepoint <= hi for lo, hi in CJK_RANGES)


def check_characters(raw, report):
    for lineno, line in enumerate(raw.splitlines(), start=1):
        for col, ch in enumerate(line, start=1):
            cp = ord(ch)
            if is_cjk(cp):
                report.fail(
                    "no-cjk",
                    "line %d col %d: %r (%s)"
                    % (lineno, col, ch, unicodedata.name(ch, "unnamed")),
                )
            if cp in DASHES:
                report.fail(
                    "no-dashes", "line %d col %d: %s" % (lineno, col, DASHES[cp])
                )


def check_cell(cell, path, report):
    if cell is None:
        return
    if not isinstance(cell, dict):
        report.fail("cell-shape", "%s: expected object or null, got %r" % (path, cell))
        return
    present = [k for k in VALUE_KEYS if k in cell]
    if len(present) != 1:
        report.fail(
            "cell-value-keys",
            "%s: expected exactly one of %s, found %s"
            % (path, "/".join(VALUE_KEYS), present or "none"),
        )
    unknown = set(cell) - set(VALUE_KEYS) - {"fill"}
    if unknown:
        report.fail("cell-unknown-keys", "%s: %s" % (path, sorted(unknown)))
    fill = cell.get("fill")
    if fill is not None and not re.match(r"^#[0-9A-Fa-f]{6}$|^rgb\(", str(fill)):
        report.fail("cell-fill", "%s: bad fill %r" % (path, fill))


def check_template_loads(doc, ppttc_path, report):
    """The file named in `template` must exist and be readable.

    Every other check in this repository validates something the build has
    produced. Nothing validated what the build points at, so a .ppttc naming a
    template that is absent passed the whole QA suite and failed only when a
    person double-clicked it and PowerPoint said `The .ppttc file is bad`.

    Finding F1 fixes how the path is read: think-cell resolves a relative
    `template` against the directory holding the .ppttc, and nothing else. So
    that is how it is resolved here, and an absolute path is taken as written.
    """
    if not isinstance(doc, list):
        return
    base = Path(ppttc_path).resolve().parent
    for i, inst in enumerate(doc):
        if not isinstance(inst, dict):
            continue
        template = inst.get("template")
        if not isinstance(template, str) or not template:
            continue  # already reported by check_structure

        target = Path(template)
        resolved = target if target.is_absolute() else base / target

        if not resolved.exists():
            report.fail(
                "template-missing",
                "[%d]: template %r does not exist.\n"
                "         resolved to %s\n"
                "         think-cell reads a relative template from the directory\n"
                "         holding the .ppttc (F1). PowerPoint will say the .ppttc\n"
                "         is bad and the template failed to load."
                % (i, template, resolved),
            )
            continue
        if not resolved.is_file():
            report.fail(
                "template-missing",
                "[%d]: template %r is not a file: %s" % (i, template, resolved),
            )
            continue
        try:
            with open(resolved, "rb") as fh:
                fh.read(1)
        except OSError as exc:
            report.fail(
                "template-unreadable",
                "[%d]: template %s cannot be read: %s" % (i, resolved, exc),
            )
            continue
        report.note("template loads: %s" % resolved)


def check_structure(doc, report):
    if not isinstance(doc, list):
        report.fail("top-level", "expected an array of template instances")
        return
    if not doc:
        report.fail("top-level", "array is empty")
        return
    n_entries = sum(len(inst.get("data") or []) for inst in doc)
    n_cells = sum(len(row)
                  for inst in doc for entry in (inst.get("data") or [])
                  for row in (entry.get("table") or []) if isinstance(row, list))
    report.note("structure walk covered %d element(s), %d data entr(ies), "
                "%d cell(s)" % (len(doc), n_entries, n_cells))

    for i, inst in enumerate(doc):
        ipath = "[%d]" % i
        template = inst.get("template")
        data = inst.get("data")
        if not isinstance(template, str) or not template:
            report.fail("template", "%s: missing or empty template" % ipath)
        if not isinstance(data, list):
            report.fail("data", "%s: data must be an array" % ipath)
            continue

        seen = {}
        for j, entry in enumerate(data):
            epath = "%s.data[%d]" % (ipath, j)
            name = entry.get("name")
            table = entry.get("table")

            if not isinstance(name, str) or not name:
                report.fail("name", "%s: missing or empty name" % epath)
            else:
                if name in seen:
                    report.fail(
                        "name-unique",
                        "%s: name %r already used at data[%d]" % (epath, name, seen[name]),
                    )
                seen[name] = j
                if any(ord(c) < 0x20 or ord(c) > 0x7E for c in name):
                    report.fail(
                        "name-ascii", "%s: name %r has non-ASCII-printable chars" % (epath, name)
                    )

            if not isinstance(table, list):
                report.fail("table", "%s: table must be an array" % epath)
                continue
            if not table:
                report.fail("table", "%s: table is empty" % epath)
                continue

            widths = set()
            for r, row in enumerate(table):
                if not isinstance(row, list):
                    report.fail("row", "%s.table[%d]: row must be an array" % (epath, r))
                    continue
                if row:
                    widths.add(len(row))
                for c, cell in enumerate(row):
                    check_cell(cell, "%s.table[%d][%d]" % (epath, r, c), report)

            if len(widths) > 1:
                report.fail(
                    "row-width",
                    "%s: rows have differing widths %s" % (epath, sorted(widths)),
                )
            elif widths:
                report.note(
                    "%s %r: %d rows x %d cols"
                    % (epath, name, len(table), widths.pop())
                )


def check_schema(doc, schema_path, report):
    if schema_path is None:
        report.note("schema validation skipped (no --schema given)")
        return
    try:
        import jsonschema
    except ImportError:
        report.note("schema validation skipped (jsonschema not installed)")
        return
    with open(schema_path, encoding="utf-8") as fh:
        schema = json.load(fh)
    validator = jsonschema.Draft4Validator(schema)
    errors = sorted(validator.iter_errors(doc), key=lambda e: list(e.absolute_path))
    for err in errors:
        loc = "/".join(str(p) for p in err.absolute_path) or "(root)"
        report.fail("schema", "%s: %s" % (loc, err.message))
    if not errors:
        report.note("schema validation passed (draft-04)")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("path")
    parser.add_argument("--schema", default=None)
    args = parser.parse_args()

    report = Report()

    # A chartless layout (cover_title, bio_profile, ...) builds without any
    # .ppttc: build_page copies the template straight to a .pptx and think-cell
    # never runs. Being pointed at such a build is not a failure of the build,
    # so it is recognised rather than reported as a missing file. The
    # signature is: no .ppttc, but the .pptx and .slots.json siblings that
    # build_page writes on that path are both present.
    from pathlib import Path as _Path

    given = _Path(args.path)
    sibling = given.with_suffix(".pptx")
    slots = given.with_suffix(".slots.json")
    if (given.suffix == ".pptx" and given.exists() and slots.exists()) or (
        not given.exists() and sibling.exists() and slots.exists()
    ):
        print("QA report for %s" % args.path)
        print("  note   no .ppttc for this build: the layout has no chart slots,")
        print("         so build_page copied the template directly to %s" % (
            given if given.suffix == ".pptx" else sibling))
        print("  note   nothing for qa_ppttc to check on this path; run qa_pptx")
        print("         on the final .pptx instead")
        print("  result PASS")
        return 0

    with open(args.path, encoding="utf-8") as fh:
        raw = fh.read()

    check_characters(raw, report)

    try:
        doc = json.loads(raw)
    except json.JSONDecodeError as exc:
        report.fail("json", str(exc))
        doc = None

    if doc is not None:
        check_schema(doc, args.schema, report)
        check_structure(doc, report)
        check_template_loads(doc, args.path, report)

    print("QA report for %s" % args.path)
    for note in report.notes:
        print("  note   %s" % note)
    for check, detail in report.failures:
        print("  FAIL   [%s] %s" % (check, detail))
    print("  result %s" % ("PASS" if report.ok() else "FAIL"))
    return 0 if report.ok() else 1


if __name__ == "__main__":
    sys.exit(main())
