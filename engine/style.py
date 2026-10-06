"""Compile config/style_rules.md into two things at once.

    rules = load_style_rules("config/style_rules.md")
    rules.prompt_text()              # goes into the filler prompt
    rules.check(text)                # runs after the model writes

One file, two consumers, no code change when a rule is added. That is the whole
point: an analyst who spots a tic in generated copy edits the markdown and both
the instruction and the check update together.

A rule with `match: manual` compiles to no checker. It still reaches the model
through the prompt. Keeping undetectable rules in the same file is deliberate:
"do not invent acronyms" cannot be regexed, but leaving it out of the file
would leave it out of the prompt too.
"""

import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import List, Optional, Sequence, Union

SEVERITIES = ("block", "warn")
MATCH_KINDS = ("chars", "regex", "phrase", "manual")

_KEY_LINE = re.compile(r"^(severity|match|pattern|scope|why|allow)\s*:\s*(.*)$", re.I)
_EXAMPLE_LINE = re.compile(r"^(bad|good)\s*:\s*(.*)$", re.I)


class StyleRuleError(Exception):
    pass


@dataclass
class Hit:
    rule: str
    severity: str
    matched: str
    why: str
    where: Optional[str] = None

    def message(self) -> str:
        return "%r breaks rule %s. %s" % (self.matched, self.rule, self.why)


@dataclass
class StyleRule:
    rule_id: str
    severity: str = "warn"
    match: str = "manual"
    pattern: str = ""
    scope: Optional[List[str]] = None
    why: str = ""
    bad: Optional[str] = None
    good: Optional[str] = None
    # abbreviations the rule does not apply to (owner ruling 2026-09-15):
    # listed in the rules file under `allow:`, one line, comma separated
    allow: Optional[str] = None
    _compiled: Optional[re.Pattern] = field(default=None, repr=False)

    def compile(self) -> None:
        if self.match == "manual":
            return
        if self.match == "chars":
            chars = _unescape(self.pattern)
            if not chars:
                raise StyleRuleError("rule %s: chars pattern is empty" % self.rule_id)
            self._compiled = re.compile("[%s]" % re.escape(chars))
        elif self.match == "regex":
            try:
                self._compiled = re.compile(_unescape(self.pattern), re.I)
            except re.error as exc:
                raise StyleRuleError("rule %s: bad regex, %s" % (self.rule_id, exc)) from exc
        elif self.match == "phrase":
            phrases = [p.strip() for p in self.pattern.splitlines() if p.strip()]
            if not phrases:
                raise StyleRuleError("rule %s: phrase list is empty" % self.rule_id)
            # Longest first so "it is important to note" wins over "note"
            phrases.sort(key=len, reverse=True)
            self._compiled = re.compile(
                r"(?<!\w)(?:%s)(?!\w)" % "|".join(re.escape(p) for p in phrases), re.I
            )
        else:
            raise StyleRuleError(
                "rule %s: match must be one of %s" % (self.rule_id, ", ".join(MATCH_KINDS))
            )

    def applies_to(self, slot: Optional[str]) -> bool:
        """Does this rule run against the field at `slot`?

        `slot` is a path into the draft, such as `slots.insights[0].text` or
        `notes[1]`. A scope entry matches the whole path or any prefix of it
        that ends on a boundary, so `insights` covers every block inside it and
        `notes` covers every note.

        An entry may be negated with a leading `!`. Negation exists because the
        useful statement is almost always "everywhere except one field": an
        allowlist of slide slots has to be updated whenever a layout gains a
        slot, and the rule silently stops running on the new one.
        """
        if not self.scope or slot is None:
            return True
        allow = [s for s in self.scope if not s.startswith("!")]
        deny = [s[1:] for s in self.scope if s.startswith("!")]
        if any(_path_matches(slot, entry) for entry in deny):
            return False
        if not allow:
            return True
        return any(_path_matches(slot, entry) for entry in allow)

    def find(self, text: str) -> List[str]:
        if self._compiled is None:
            return []
        return [m.group(0) for m in self._compiled.finditer(text)]


def _path_matches(path: str, entry: str) -> bool:
    """`slots.insights[0].text` matches `insights`, `slots` and the full path.

    Matching on segments rather than on a substring keeps `note` from matching
    a slot called `notes_header`.
    """
    if path == entry:
        return True
    segments = re.split(r"[.\[]", path)
    return entry in [seg.rstrip("]") for seg in segments if seg]


def _unescape(value: str) -> str:
    """Turn \\uXXXX escapes into characters.

    Patterns are written escaped so the rules file stays readable, and so that
    a rule banning a dash does not itself contain one.
    """
    return re.sub(
        r"\\u([0-9a-fA-F]{4})", lambda m: chr(int(m.group(1), 16)), value
    )


def mask_quotes(text: str, quotes: Sequence[str]):
    """(the text with every quoted sentence blanked out, the quotes found).

    A sentence an outside expert signed off on is checked by the expert, not
    by the house style (owner order 2026-09-22): Hamza's closing line for the
    battery study is his wording, and the storyline keeps it. The rules still
    run on everything around it, so a page cannot smuggle its own prose past
    them by listing it.

    Blanked with spaces of the same length: the words on either side stay
    apart, so no rule can match across the hole that could not match before.
    Whitespace is matched loosely because the spec joins runs with single
    spaces while the page_intent may wrap the line.
    """
    found = []
    out = text
    for quote in quotes or []:
        q = " ".join(str(quote).split())
        if not q:
            continue
        pattern = re.compile(r"\s+".join(re.escape(w) for w in q.split()), re.I)
        hit = pattern.search(out)
        while hit:
            found.append(quote)
            out = out[:hit.start()] + (" " * (hit.end() - hit.start())) + out[hit.end():]
            hit = pattern.search(out)
    return out, found


class StyleRuleSet:
    def __init__(self, rules: Sequence[StyleRule]):
        self.rules = list(rules)

    def __len__(self) -> int:
        return len(self.rules)

    def __iter__(self):
        return iter(self.rules)

    def blocking(self) -> List[StyleRule]:
        return [r for r in self.rules if r.severity == "block"]

    def check(self, text: str, slot: Optional[str] = None) -> List[Hit]:
        hits: List[Hit] = []
        for rule in self.rules:
            if not rule.applies_to(slot):
                continue
            for matched in rule.find(text):
                hits.append(
                    Hit(
                        rule=rule.rule_id,
                        severity=rule.severity,
                        matched=matched.strip(),
                        why=_flatten(rule.why),
                        where=slot,
                    )
                )
        return hits

    def prompt_text(self) -> str:
        """The rules as instructions, for injection into a prompt."""
        lines = ["House style. Every rule below is checked after you write."]
        for rule in self.rules:
            marker = "MUST" if rule.severity == "block" else "SHOULD"
            lines.append("")
            lines.append("%s %s" % (marker, _flatten(rule.why)))
            # Examples are written with escapes so the rules file itself stays
            # free of the punctuation it bans. The model needs the character.
            if rule.bad:
                lines.append("  Avoid: %s" % _unescape(_flatten(rule.bad)))
            if rule.good:
                lines.append("  Write: %s" % _unescape(_flatten(rule.good)))
            if rule.allow:
                lines.append("  Known abbreviations, used as they are, no expansion needed: %s" % _flatten(rule.allow))
        return "\n".join(lines)

    def retry_text(self, hits: Sequence[Hit]) -> str:
        """What to send back when a draft breaks rules, for the retry loop."""
        lines = ["Your draft breaks house style. Fix these and return the whole draft again."]
        seen = set()
        for hit in hits:
            key = (hit.rule, hit.matched.lower())
            if key in seen:
                continue
            seen.add(key)
            location = " in %s" % hit.where if hit.where else ""
            lines.append("")
            lines.append("- %r%s breaks %s." % (hit.matched, location, hit.rule))
            lines.append("  %s" % hit.why)
        return "\n".join(lines)


def _flatten(text: str) -> str:
    return " ".join(text.split())


def parse_style_rules(markdown: str) -> StyleRuleSet:
    rules: List[StyleRule] = []
    blocks = re.split(r"^##\s+", markdown, flags=re.M)[1:]

    for block in blocks:
        lines = block.splitlines()
        rule_id = lines[0].strip()
        # The file's own header sections are documentation, not rules
        if rule_id.lower() in ("format",) or " " in rule_id:
            continue

        rule = StyleRule(rule_id=rule_id)
        why_parts: List[str] = []
        current_key: Optional[str] = None

        for raw in lines[1:]:
            line = raw.rstrip()
            if line.startswith("---"):
                break

            example = _EXAMPLE_LINE.match(line)
            if example:
                current_key = None
                name, value = example.group(1).lower(), example.group(2)
                if name == "bad":
                    rule.bad = value
                else:
                    rule.good = value
                continue

            keyed = _KEY_LINE.match(line)
            if keyed:
                key, value = keyed.group(1).lower(), keyed.group(2)
                current_key = key
                if key == "severity":
                    rule.severity = value.strip().lower()
                elif key == "match":
                    rule.match = value.strip().lower()
                elif key == "pattern":
                    rule.pattern = value.strip()
                elif key == "scope":
                    rule.scope = [s.strip() for s in value.split(",") if s.strip()]
                elif key == "why":
                    why_parts.append(value)
                elif key == "allow":
                    rule.allow = value.strip()
                continue

            if current_key == "pattern" and line.strip():
                # Indented continuation lines belong to a phrase list
                rule.pattern = (rule.pattern + "\n" + line.strip()).strip()
                continue
            if current_key == "why" and line.strip():
                why_parts.append(line.strip())
                continue
            if current_key == "allow" and line.strip() and not _EXAMPLE_LINE.match(line):
                rule.allow = (rule.allow + " " + line.strip()).strip()
                continue
            if line.strip() and rule.bad is None and not why_parts and current_key is None:
                continue
            if not line.strip():
                if current_key in ("why", "pattern") and rule.pattern.strip():
                    current_key = None
                continue

        rule.why = _flatten(" ".join(why_parts))
        if rule.severity not in SEVERITIES:
            raise StyleRuleError(
                "rule %s: severity must be block or warn, got %r" % (rule_id, rule.severity)
            )
        if not rule.why:
            raise StyleRuleError("rule %s: needs a why, it is what the prompt shows" % rule_id)
        rule.compile()
        rules.append(rule)

    if not rules:
        raise StyleRuleError("no rules parsed. Check the ## headings")
    return StyleRuleSet(rules)


def load_style_rules(path: Union[str, Path]) -> StyleRuleSet:
    return parse_style_rules(Path(path).read_text(encoding="utf-8"))
