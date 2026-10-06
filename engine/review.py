#!/usr/bin/env python3
"""Build a review sheet for an extracted claim registry.

    python engine/review.py research_master.md \
        --claims claims/ --out build/review.html

The YAML files are what the engine reads. They are a poor review surface: a
reviewer has to hold the section defaults in their head while scrolling, and
nothing connects a claim back to the sentence it came from.

This produces the review surface instead. For each research.md subsection the
sheet places the source text beside the claims extracted from it, and marks
every number in the source text:

    captured    a claim carries this value
    uncaptured  no claim carries it, so extraction may have missed it

Coverage marking is the check the YAML cannot give you. Reading a claim list
tells you whether what was extracted is right. Reading the source text with
captured numbers marked tells you whether anything was left behind.

Claim cards show only what differs from the section defaults, so the reviewer's
attention lands on the overrides, which is where the judgement is.
"""

import argparse
import html
import re
import sys
from pathlib import Path

import yaml

INHERITED = ("source", "tier", "scope", "date", "do_not_cite")


# ---------------------------------------------------------------------------
# loading
# ---------------------------------------------------------------------------


def load_sections(claims_dir):
    sections = []
    for path in sorted(Path(claims_dir).glob("*.yaml")):
        doc = yaml.safe_load(path.read_text(encoding="utf-8"))
        if not isinstance(doc, dict) or "sections" not in doc:
            continue
        for section in doc["sections"]:
            section["_file"] = path.name
            sections.append(section)
    return sections


def load_sources(claims_dir):
    path = Path(claims_dir) / "sources.yaml"
    if not path.exists():
        return {}
    return {s["key"]: s for s in yaml.safe_load(path.read_text(encoding="utf-8"))}


def split_markdown(md_path):
    """Return {heading text: [body lines]} for every level 2 and 3 heading."""
    lines = Path(md_path).read_text(encoding="utf-8").splitlines()
    heads = [(i, l) for i, l in enumerate(lines) if re.match(r"^#{2,3} ", l)]
    out = {}
    for idx, (start, title) in enumerate(heads):
        end = heads[idx + 1][0] if idx + 1 < len(heads) else len(lines)
        out[title.lstrip("# ").strip()] = lines[start + 1:end]
    return out


# ---------------------------------------------------------------------------
# value coverage
# ---------------------------------------------------------------------------


NUMBER = re.compile(r"(?<![\w.])(\d[\d,]*(?:\.\d+)?)(?![\w])")

# Coverage marking is only useful if an orange number means "extraction may
# have missed a fact". Four kinds of number are never facts, and marking them
# buries the real signal:
#
#   years          2024, 2025, 2035 read as dates, not as quantities
#   identifiers    filing numbers, company registration numbers, patents
#   references     "section 9.2", "Note 12.4"
#   small ordinals bare 1 to 9 used to number a list or a discount step
#
# The first three are recognised by shape, the last by context.

YEAR = re.compile(r"^(19|20)\d{2}$")
LONG_ID = re.compile(r"^\d{5,}$")
REFERENCE = re.compile(
    r"(?:section|sections|note|notes|no\.|case|patent|siren|tier|grade|figure)\s*$",
    re.I,
)


def _is_noise(raw_value, preceding_text):
    stripped = raw_value.replace(",", "")
    if YEAR.match(stripped):
        return True
    if LONG_ID.match(stripped):
        return True
    if REFERENCE.search(preceding_text[-24:]):
        return True
    try:
        as_float = float(stripped)
    except ValueError:
        return True
    if as_float == int(as_float) and 0 < as_float < 10 and "." not in stripped:
        return True
    return False


def claim_values(claim):
    """Every number a claim asserts, as strings a reader would recognise."""
    out = set()

    def add(v):
        if not isinstance(v, (int, float)):
            return
        out.add(_fmt(v))
        if 0 < abs(v) < 1:
            out.add(_fmt(v * 100))
        if abs(v) >= 1000:
            out.add(_fmt(v / 1000))
        if abs(v) >= 1000000:
            out.add(_fmt(v / 1000000))

    add(claim.get("value"))
    add(claim.get("value_high"))
    for row in (claim.get("rows") or {}).values():
        for v in row:
            add(v)
    for col in claim.get("columns") or []:
        add(col)
    return out


def _fmt(v):
    if v == int(v):
        return str(int(v))
    return ("%.4f" % v).rstrip("0").rstrip(".")


def mark_numbers(text, captured):
    def repl(m):
        raw = m.group(1)
        norm = raw.replace(",", "")
        try:
            norm = _fmt(float(norm))
        except ValueError:
            return html.escape(raw)
        if norm in captured:
            return '<mark class="hit">%s</mark>' % html.escape(raw)
        if _is_noise(raw, text[:m.start()]):
            return html.escape(raw)
        return '<mark class="miss">%s</mark>' % html.escape(raw)

    return NUMBER.sub(repl, text)


def render_source(lines, captured):
    """Light markdown rendering, enough to read a research section."""
    out = []
    for raw in lines:
        line = raw.rstrip()
        if not line.strip():
            continue
        if line.strip().startswith("|"):
            cells = [c.strip() for c in line.strip().strip("|").split("|")]
            if set(line.strip()) <= set("|-: "):
                continue
            row = "".join(
                "<td>%s</td>" % _inline(c, captured) for c in cells
            )
            out.append("<tr>%s</tr>" % row)
            continue
        if line.strip().startswith("```"):
            continue
        if line.strip().startswith("- "):
            out.append("<li>%s</li>" % _inline(line.strip()[2:], captured))
            continue
        out.append("<p>%s</p>" % _inline(line, captured))

    # wrap consecutive table rows and list items
    body = "\n".join(out)
    body = re.sub(r"(?:<tr>.*?</tr>\n?)+", lambda m: "<table>%s</table>" % m.group(0), body, flags=re.S)
    body = re.sub(r"(?:<li>.*?</li>\n?)+", lambda m: "<ul>%s</ul>" % m.group(0), body, flags=re.S)
    return body


def _inline(text, captured):
    text = mark_numbers(text, captured)
    text = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", text)
    text = re.sub(r"`(.+?)`", r"<code>\1</code>", text)
    return text


# ---------------------------------------------------------------------------
# html
# ---------------------------------------------------------------------------


CSS = """
:root {
  --ink: #14181d;
  --ink-soft: #5b6672;
  --rule: #d8dde3;
  --paper: #fbfaf8;
  --panel: #ffffff;
  --hit: #cfe9d4;
  --miss: #ffd9c2;
  --flag: #b4341f;
  --warn: #9a6b12;
}
* { box-sizing: border-box; }
body {
  margin: 0;
  background: var(--paper);
  color: var(--ink);
  font: 15px/1.55 "Iowan Old Style", "Palatino Linotype", Palatino, Georgia, serif;
}
header.sheet {
  padding: 28px 32px 20px;
  border-bottom: 2px solid var(--ink);
}
header.sheet h1 { margin: 0 0 6px; font-size: 26px; letter-spacing: -0.01em; }
header.sheet p { margin: 0; color: var(--ink-soft); font-size: 14px; }
.legend { margin-top: 14px; display: flex; gap: 18px; flex-wrap: wrap; font-size: 13px; }
.legend span { display: inline-flex; align-items: center; gap: 6px; }
.swatch { width: 15px; height: 15px; border-radius: 3px; display: inline-block; }
.counts { margin-top: 10px; font-size: 13px; color: var(--ink-soft); }
.counts b { color: var(--ink); }

section.sec { border-bottom: 1px solid var(--rule); }
.sec-head {
  padding: 18px 32px 10px;
  display: flex; align-items: baseline; gap: 14px; flex-wrap: wrap;
}
.sec-head h2 { margin: 0; font-size: 19px; }
.sec-head .digest {
  font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
  font-size: 12px; color: var(--ink-soft);
}
.defaults {
  margin: 0 32px 14px;
  padding: 10px 14px;
  background: #f2f4f6;
  border-left: 3px solid var(--ink-soft);
  font-size: 13px;
}
.defaults dl { margin: 0; display: grid; grid-template-columns: 88px 1fr; gap: 3px 12px; }
.defaults dt { color: var(--ink-soft); }
.defaults dd { margin: 0; }

.cols { display: grid; grid-template-columns: 1fr 1fr; gap: 0; }
.col { padding: 0 32px 26px; }
.col + .col { border-left: 1px solid var(--rule); }
.col h3 {
  margin: 0 0 12px; font-size: 12px; letter-spacing: 0.09em;
  text-transform: uppercase; color: var(--ink-soft); font-weight: 600;
}
.source p, .source li { margin: 0 0 9px; }
.source table { border-collapse: collapse; margin: 0 0 12px; font-size: 13px; width: 100%; }
.source td { border-bottom: 1px solid var(--rule); padding: 4px 8px 4px 0; }
.source code { font-size: 12px; background: #eef0f2; padding: 1px 4px; border-radius: 3px; }
mark { padding: 0 2px; border-radius: 3px; }
mark.hit { background: var(--hit); }
mark.miss { background: var(--miss); }

.claim {
  border: 1px solid var(--rule);
  background: var(--panel);
  border-radius: 5px;
  padding: 11px 13px;
  margin: 0 0 10px;
}
.claim.flagged { border-color: var(--flag); border-width: 2px; }
.claim-top { display: flex; align-items: baseline; gap: 9px; flex-wrap: wrap; }
.cid {
  font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
  font-size: 12px; font-weight: 700;
}
.ctype { font-size: 11px; text-transform: uppercase; letter-spacing: 0.06em; color: var(--ink-soft); }
.badge {
  font-size: 11px; padding: 1px 7px; border-radius: 10px;
  letter-spacing: 0.04em; text-transform: uppercase;
}
.badge.stop { background: var(--flag); color: #fff; }
.badge.check { background: #f3e2b8; color: var(--warn); }
.ctext { margin: 5px 0 0; }
.cval {
  margin: 5px 0 0;
  font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
  font-size: 13px;
}
.overrides { margin: 8px 0 0; font-size: 13px; border-top: 1px dashed var(--rule); padding-top: 7px; }
.overrides dl { margin: 0; display: grid; grid-template-columns: 88px 1fr; gap: 3px 12px; }
.overrides dt { color: var(--warn); font-weight: 600; }
.overrides dd { margin: 0; }
a.src { color: #1a4f8a; text-decoration: underline; text-underline-offset: 2px; }
a.src:hover { background: #e4eefb; }
.src-nolink { color: var(--ink-soft); }
.src-nolink em { font-style: normal; font-size: 11px; opacity: 0.7; }
.src-bad { color: var(--flag); font-weight: 600; }
@media (max-width: 900px) { .cols { grid-template-columns: 1fr; } .col + .col { border-left: 0; border-top: 1px solid var(--rule); } }
"""



def _source_html(key, sources):
    """Render a source key as its label, linked to the source URL.

    A reviewer checking an extracted figure needs to reach the document it came
    from. Printing only the label leaves them searching for it by keyword,
    which is slower than the manual check this sheet is meant to replace.
    Sources with no URL, such as audited accounts and shareholder calls, render
    as plain text with their citation on hover.
    """
    source = sources.get(key)
    if source is None:
        return '<span class="src-bad">%s (key not in sources.yaml)</span>' % html.escape(str(key))
    label = html.escape(source.get("label", key))
    citation = html.escape(source.get("citation", ""))
    url = source.get("url")
    if url:
        return '<a class="src" href="%s" title="%s" target="_blank" rel="noopener">%s</a>' % (
            html.escape(url), citation, label,
        )
    return '<span class="src src-nolink" title="%s">%s <em>no link</em></span>' % (citation, label)


def claim_card(claim, defaults, sources):
    flags = []
    tier = claim.get("tier", defaults.get("tier"))
    if str(tier) == "UNKNOWN":
        flags.append('<span class="badge stop">tier unknown</span>')
    if claim.get("do_not_cite", defaults.get("do_not_cite")):
        flags.append('<span class="badge stop">do not cite</span>')

    overrides = {k: claim[k] for k in INHERITED if k in claim}
    if overrides:
        flags.append('<span class="badge check">%d override%s</span>'
                     % (len(overrides), "" if len(overrides) == 1 else "s"))

    bits = []
    if "value" in claim:
        v = _fmt(claim["value"])
        if claim.get("value_high") is not None:
            v += " to " + _fmt(claim["value_high"])
        bits.append("%s %s" % (v, claim.get("unit", "")))
    if "rows" in claim:
        bits.append("%d rows x %d cols, %s"
                    % (len(claim["rows"]), len(claim.get("columns", [])), claim.get("unit", "")))

    ov_html = ""
    if overrides:
        rows = []
        for k, v in overrides.items():
            if k == "source":
                rows.append("<dt>%s</dt><dd>%s</dd>" % (k, _source_html(v, sources)))
                continue
            rows.append("<dt>%s</dt><dd>%s</dd>" % (k, html.escape(str(v))))
        ov_html = '<div class="overrides"><dl>%s</dl></div>' % "".join(rows)

    return (
        '<div class="claim%s">'
        '<div class="claim-top"><span class="cid">%s</span>'
        '<span class="ctype">%s</span>%s</div>'
        '<p class="ctext">%s</p>%s%s</div>'
    ) % (
        " flagged" if any("stop" in f for f in flags) else "",
        claim["id"],
        claim.get("type", "scalar"),
        "".join(flags),
        html.escape(claim.get("text", "")),
        '<p class="cval">%s</p>' % html.escape(" | ".join(bits)) if bits else "",
        ov_html,
    )


def build(md_path, claims_dir, out_path):
    sections = load_sections(claims_dir)
    sources = load_sources(claims_dir)
    md = split_markdown(md_path)

    total = sum(len(s["claims"]) for s in sections)
    unknown = sum(
        1 for s in sections for c in s["claims"]
        if str(c.get("tier", s.get("defaults", {}).get("tier"))) == "UNKNOWN"
    )
    dnc = sum(
        1 for s in sections for c in s["claims"]
        if c.get("do_not_cite", s.get("defaults", {}).get("do_not_cite"))
    )

    parts = []
    registry_values = set()
    for section in sections:
        for c in section["claims"]:
            registry_values |= claim_values(c)

    for section in sections:
        defaults = section.get("defaults", {})
        captured = set()
        for c in section["claims"]:
            captured |= claim_values(c)
        # A figure claimed in a neighbouring section is captured, just not here.
        # Marking it orange would send the reviewer looking for a claim that
        # already exists, so treat the registry as a whole.
        captured |= registry_values

        body = md.get(section["name"])
        if body is None:
            match = [k for k in md if k.startswith(section["name"].split(" ")[0])]
            body = md[match[0]] if match else ["(section not found in research.md)"]

        def_rows = "".join(
            "<dt>%s</dt><dd>%s</dd>"
            % (k, _source_html(v, sources) if k == "source" else html.escape(str(v)))
            for k, v in defaults.items()
        )

        parts.append(
            '<section class="sec">'
            '<div class="sec-head"><h2>%s</h2><span class="digest">%s | %s | %d claims</span></div>'
            '<div class="defaults"><dl>%s</dl></div>'
            '<div class="cols">'
            '<div class="col source"><h3>research.md</h3>%s</div>'
            '<div class="col"><h3>extracted</h3>%s</div>'
            '</div></section>'
            % (
                html.escape(section["name"]),
                section.get("digest", "no digest"),
                section.get("_file", ""),
                len(section["claims"]),
                def_rows,
                render_source(body, captured),
                "".join(claim_card(c, defaults, sources) for c in section["claims"]),
            )
        )

    doc = (
        '<!doctype html><html lang="en"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width, initial-scale=1">'
        "<title>Claim review sheet</title><style>%s</style></head><body>"
        '<header class="sheet"><h1>Claim review sheet</h1>'
        "<p>Source text on the left, extracted claims on the right. "
        "Check the flagged cards first, then scan the left column for orange numbers.</p>"
        '<div class="legend">'
        '<span><i class="swatch" style="background:var(--hit)"></i>captured by a claim</span>'
        '<span><i class="swatch" style="background:var(--miss)"></i>not captured, check whether it should be</span>'
        '<span><i class="swatch" style="background:var(--flag)"></i>needs a decision</span>'
        "</div>"
        '<p class="counts"><b>%d</b> claims across <b>%d</b> sections. '
        '<b>%d</b> need a tier. <b>%d</b> are blocked from client use.</p>'
        "</header>%s</body></html>"
    ) % (CSS, total, len(sections), unknown, dnc, "".join(parts))

    Path(out_path).parent.mkdir(parents=True, exist_ok=True)
    Path(out_path).write_text(doc, encoding="utf-8")
    return total, len(sections), unknown, dnc


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("research")
    parser.add_argument("--claims", required=True, help="project registry directory, e.g. qa/fixtures/claims_demo")
    parser.add_argument("--out", default="build/review.html")
    args = parser.parse_args()

    total, secs, unknown, dnc = build(args.research, args.claims, args.out)
    print("claims       %d across %d sections" % (total, secs))
    print("tier unknown %d" % unknown)
    print("do not cite  %d" % dnc)
    print("out          %s" % args.out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
