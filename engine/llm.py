"""Call a model for one role and get a validated structured result back.

    result = call("filler", payload, registry=registry, rules=rules)

The retry loop is the substance of this module. A model that returns malformed
JSON, invents a claim id, or breaks house style is not a failure to report to
the user; it is a draft to send back with the specific errors attached. Only
after `max_retries` does the run stop.

What gets checked between attempts, in order:

    1. the response parses as JSON
    2. it has the shape the role promised
    3. every {{reference}} names a claim that was actually supplied
    4. no figure is typed rather than referenced
    5. no unit word repeats what the reference already renders
    6. no sentence mixes claims with different perimeters
    7. house style, from config/style_rules.md

Checks 3 and 4 use the claims passed into this call, not the whole registry. A
model handed six claims should not reach for a seventh, and catching that here
is cheaper than catching it in the gates after a page is assembled.

The API key is read from ANTHROPIC_API_KEY, or from a .env file beside the
project root if the variable is not set.
"""

import json
import os
import re
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence

import yaml

from engine.resolve import detect_conflicts, duplicated_units, unreferenced_numbers
from engine.style import StyleRuleSet, load_style_rules

API_URL = "https://api.anthropic.com/v1/messages"
API_VERSION = "2023-06-01"

# Model aliases. profiles.yaml names a tier, not a version, because the model
# version is not a variable this project needs to reproduce: nobody is going to
# re-run a 2025 build and require the same weights. Pinning a version there only
# guarantees the config goes stale.
#
# The alias cannot go on the wire. The Messages API takes exact model ids and
# answers 404 for `sonnet`, and for `claude-sonnet-latest` too, so the mapping
# has to live somewhere. Here is the cheapest place: one table, one edit when a
# generation lands, and profiles.yaml never mentions a version at all.
MODEL_ALIASES = {
    "opus": "claude-opus-5",
    "sonnet": "claude-sonnet-5",
    "haiku": "claude-haiku-4-5",
}


def resolve_model(name: str) -> str:
    """An alias becomes an id. Anything else is passed through untouched.

    Pass-through is deliberate. Pinning a specific version stays available for
    the case the aliases exist to avoid, which is wanting one exact model and
    meaning it.
    """
    return MODEL_ALIASES.get(name, name)


# Models that reject `temperature` outright, with a 400 rather than a warning.
# Sampling controls were removed across this generation. Sending the field to
# one of these fails the whole call, so it has to be dropped rather than
# clamped.
#
# What this costs: the two roles were tuned apart by temperature, the filler
# cold at 0.0 so it deletes rather than rewrites, the title writer at 0.3 so it
# has room to find a phrasing. On these models that distinction has no
# mechanism behind it, and the separation survives only through the prompts.
# Watch the filler for rewriting rather than deleting; the retry loop's style
# and reference checks are what catch it if it does.
NO_TEMPERATURE = {
    "claude-fable-5",
    "claude-mythos-5",
    "claude-opus-5",
    "claude-opus-4-8",
    "claude-opus-4-7",
    "claude-sonnet-5",
}


def accepts_temperature(model: str) -> bool:
    return model not in NO_TEMPERATURE


# Models that reject `output_config.effort`. Effort replaced temperature as the
# quality dial on the generation that removed sampling, but it did not arrive
# everywhere at once, so a profile naming a tier that predates it must not send
# the field.
NO_EFFORT = {
    "claude-haiku-4-5",
}


def accepts_effort(model: str) -> bool:
    return model not in NO_EFFORT


REFERENCE = re.compile(r"\{\{\s*([A-Za-z][A-Za-z0-9_]*)\s*\}\}")
class LLMError(Exception):
    pass


# ---------------------------------------------------------------------------
# configuration
# ---------------------------------------------------------------------------


def load_api_key(project_root: Optional[Path] = None) -> str:
    key = os.environ.get("ANTHROPIC_API_KEY")
    if key:
        return key.strip()

    root = Path(project_root) if project_root else Path(__file__).resolve().parent.parent
    env_file = root / ".env"
    if env_file.exists():
        for line in env_file.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            name, value = line.split("=", 1)
            if name.strip() == "ANTHROPIC_API_KEY":
                return value.strip().strip('"').strip("'")

    raise LLMError(
        "no API key. Either export ANTHROPIC_API_KEY, or put this line in "
        "%s:\n    ANTHROPIC_API_KEY=sk-ant-..." % env_file
    )


@dataclass
class Profile:
    role: str
    model: str
    prompt_path: Path
    temperature: float = 0.0
    max_tokens: int = 2000
    max_retries: int = 3
    effort: Optional[str] = None
    style_rules_path: Optional[Path] = None

    def system_prompt(self, rules: Optional[StyleRuleSet] = None) -> str:
        text = self.prompt_path.read_text(encoding="utf-8")
        if rules is None and self.style_rules_path and self.style_rules_path.exists():
            rules = load_style_rules(self.style_rules_path)
        if rules is not None:
            text = text.rstrip() + "\n\n---\n\n" + rules.prompt_text() + "\n"
        return text


def load_profile(role: str, path: str = "config/profiles.yaml") -> Profile:
    doc = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    defaults = doc.get("defaults", {}) or {}
    roles = doc.get("roles", {}) or {}
    if role not in roles:
        raise LLMError("role %r not in %s. Known roles: %s" % (role, path, sorted(roles)))
    merged = {**defaults, **roles[role]}
    style = merged.get("style_rules")
    return Profile(
        role=role,
        model=resolve_model(merged["model"]),
        prompt_path=Path(merged["prompt"]),
        temperature=float(merged.get("temperature", 0.0)),
        max_tokens=int(merged.get("max_tokens", 2000)),
        max_retries=int(merged.get("max_retries", 3)),
        effort=merged.get("effort"),
        style_rules_path=Path(style) if style else None,
    )


# ---------------------------------------------------------------------------
# transport
# ---------------------------------------------------------------------------


def _post(profile: Profile, system: str, messages: Sequence[dict], api_key: str,
          timeout: int = 600) -> str:
    # 600, not 120: a table_block filler call (29 slots) and a dense
    # extraction section both legitimately generate for minutes. The old
    # 120 was incidental and killed both (rehearsal p10, extract 6.3).
    import os, time as _time
    _t0 = _time.time()
    payload_body = {
        "model": profile.model,
        "max_tokens": profile.max_tokens,
        "system": system,
        "messages": list(messages),
    }
    if accepts_temperature(profile.model):
        payload_body["temperature"] = profile.temperature
    if profile.effort and accepts_effort(profile.model):
        payload_body["output_config"] = {"effort": profile.effort}
    body = json.dumps(payload_body).encode("utf-8")

    request = urllib.request.Request(
        API_URL,
        data=body,
        headers={
            "content-type": "application/json",
            "x-api-key": api_key,
            "anthropic-version": API_VERSION,
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", "replace")[:400]
        raise LLMError("API returned %s: %s" % (exc.code, detail)) from exc
    except urllib.error.URLError as exc:
        raise LLMError("could not reach the API: %s" % exc.reason) from exc

    log = os.environ.get("DWDG_LLM_LOG")
    if log:
        with open(log, "a", encoding="utf-8") as fh:
            fh.write("%s\t%s\t%s\t%.1fs\n" % (
                _time.strftime("%H:%M:%S"), profile.role, profile.model,
                _time.time() - _t0))
    return "".join(
        block.get("text", "") for block in payload.get("content", []) if block.get("type") == "text"
    )


def parse_json_response(text: str) -> dict:
    stripped = text.strip()
    if stripped.startswith("```"):
        stripped = re.sub(r"^```[a-zA-Z]*\n", "", stripped)
        stripped = re.sub(r"\n```\s*$", "", stripped)
    try:
        return json.loads(stripped)
    except json.JSONDecodeError as exc:
        raise LLMError("response was not valid JSON: %s" % exc) from exc


# ---------------------------------------------------------------------------
# validation between attempts
# ---------------------------------------------------------------------------


def is_note(path: str) -> bool:
    """Is this field the model's explanation rather than slide copy?

    Notes never reach PowerPoint. They exist so the operator can see what the
    model left out and why, which means a note has to be able to name a figure
    no claim carries in order to say it was left off the page. The checks that
    police what the page asserts therefore skip notes; see the `notes` section
    of config/style_rules.md for the full split and the measurement behind it.
    """
    return path == "notes" or path.startswith("notes[") or path.startswith("notes.")


def _walk_strings(value: Any, path: str = "") -> List[tuple]:
    out: List[tuple] = []
    if isinstance(value, str):
        out.append((path or "value", value))
    elif isinstance(value, dict):
        for key, item in value.items():
            out.extend(_walk_strings(item, "%s.%s" % (path, key) if path else key))
    elif isinstance(value, list):
        for index, item in enumerate(value):
            out.extend(_walk_strings(item, "%s[%d]" % (path, index)))
    return out


def validate_result(
    result: dict,
    allowed_claim_ids: Sequence[str],
    rules: Optional[StyleRuleSet],
    required_keys: Sequence[str],
    rendered: Optional[Dict[str, str]] = None,
    perimeters: Optional[Dict[str, str]] = None,
    never_with: Optional[Dict[str, Sequence[str]]] = None,
    required_slots: Sequence[str] = (),
) -> List[str]:
    """Return a list of problems. Empty means the draft is usable."""
    problems: List[str] = []
    if required_slots:
        # A layout's fixed slots are all-or-nothing: render_page hard-fails
        # on a missing one AFTER the model call is spent (the table_block
        # r5 case, twice in a row). Caught here, the retry loop fixes it.
        slots_got = result.get("slots") or {}
        missing = [k for k in required_slots
                   if not str(slots_got.get(k, "")).strip()]
        if missing:
            problems.append(
                "missing required slot(s): %s - this layout has no row "
                "parameterisation, every listed slot must be filled"
                % ", ".join(missing))

    for key in required_keys:
        if key not in result:
            problems.append("the response has no %r key" % key)
    if problems:
        return problems

    allowed = set(allowed_claim_ids)
    for where, text in _walk_strings(result):
        # A block's `claim` field carries the page's citation exactly as a
        # {{reference}} does, so an id typed there has to be checked the same
        # way. Without this the gate catches it after a whole draft is spent.
        if where.endswith(".claim") and text not in allowed:
            problems.append(
                "%s declares claim %r, which was not among the claims supplied. "
                "Use only these ids: %s" % (where, text, ", ".join(sorted(allowed)))
            )
        for claim_id in REFERENCE.findall(text):
            if claim_id not in allowed:
                problems.append(
                    "%s references {{%s}}, which was not among the claims supplied. "
                    "Use only these ids: %s" % (where, claim_id, ", ".join(sorted(allowed)))
                )
            elif rendered is not None and claim_id not in rendered:
                # In the payload, `rendered` is present exactly for the claims
                # that have an inline value. A reference to any other allowed
                # claim is a multi-cell series and would ship as literal
                # braces (the BL1 page proved it). Caught here so the model
                # fixes it in a retry rather than the gate failing the page.
                problems.append(
                    "%s references {{%s}}, which has no inline value (it is a "
                    "multi-cell series). Cite it with a claim field on the "
                    "block, or state the reading in words without a figure"
                    % (where, claim_id)
                )
        # Everything below this line judges what the page asserts, so it does
        # not apply to the model's own explanation. An unknown claim id above
        # is still an error in a note, because a wrong id is wrong anywhere.
        if is_note(where):
            continue
        # unreferenced_numbers rather than a local scan, so the draft check and
        # the gate cannot drift apart. It catches figures written in words too.
        for figure in unreferenced_numbers(text):
            problems.append(
                "%s contains the typed figure %r. Every number must be a "
                "{{claim_id}} reference" % (where, figure)
            )
        # The same check gates.py runs, brought forward so the model fixes it
        # in a retry rather than the page failing after it is assembled.
        for claim_id, word, value in duplicated_units(text, rendered or {}):
            problems.append(
                "%s writes %r after {{%s}}, which already renders as %r. "
                "Drop the unit word" % (where, word, claim_id, value)
            )
        for first, second, reason, declared_by in detect_conflicts(
            text, perimeters or {}, never_with
        ):
            if reason == "never_with":
                problems.append(
                    "%s puts {{%s}} and {{%s}} in one sentence, and %s. Split "
                    "the sentence" % (where, first, second, declared_by)
                )
            else:
                problems.append(
                    "%s puts {{%s}} and {{%s}} in one sentence, but they cover "
                    "different perimeters:\n    %s: %s\n    %s: %s\nSplit the "
                    "sentence so each perimeter is stated once"
                    % (
                        where,
                        first,
                        second,
                        first,
                        (perimeters or {}).get(first, ""),
                        second,
                        (perimeters or {}).get(second, ""),
                    )
                )

    if rules is not None:
        hits = []
        for where, text in _walk_strings(result):
            hits.extend(rules.check(text, slot=where))
        blocking = [h for h in hits if h.severity == "block"]
        if blocking:
            problems.append(rules.retry_text(blocking))

    return problems


# ---------------------------------------------------------------------------
# the call
# ---------------------------------------------------------------------------


@dataclass
class CallResult:
    data: dict
    attempts: int = 1
    problems_seen: List[str] = field(default_factory=list)


def call(
    role: str,
    payload: dict,
    allowed_claim_ids: Sequence[str],
    required_keys: Sequence[str] = ("slots",),
    required_slots: Sequence[str] = (),
    profiles_path: str = "config/profiles.yaml",
    rules: Optional[StyleRuleSet] = None,
    api_key: Optional[str] = None,
    transport=None,
    rendered: Optional[Dict[str, str]] = None,
    perimeters: Optional[Dict[str, str]] = None,
    never_with: Optional[Dict[str, Sequence[str]]] = None,
) -> CallResult:
    """Run one role to a validated result, retrying with the errors attached.

    `transport` exists so the loop can be tested without network access. It
    takes (profile, system, messages) and returns the model's raw text.
    """
    profile = load_profile(role, profiles_path)
    system = profile.system_prompt(rules)
    if rules is None and profile.style_rules_path and profile.style_rules_path.exists():
        rules = load_style_rules(profile.style_rules_path)

    send = transport
    if send is None:
        key = api_key or load_api_key()
        send = lambda p, s, m: _post(p, s, m, key)  # noqa: E731

    messages: List[dict] = [
        {"role": "user", "content": json.dumps(payload, ensure_ascii=False, indent=2)}
    ]
    seen: List[str] = []

    for attempt in range(1, profile.max_retries + 1):
        raw = send(profile, system, messages)
        try:
            result = parse_json_response(raw)
            problems = validate_result(
                result,
                allowed_claim_ids,
                rules,
                required_keys,
                rendered,
                perimeters,
                never_with,
                required_slots=required_slots,
            )
        except LLMError as exc:
            result = None
            problems = [str(exc)]

        if not problems:
            return CallResult(data=result, attempts=attempt, problems_seen=seen)

        seen.extend(problems)
        if attempt == profile.max_retries:
            raise LLMError(
                "role %r failed after %d attempts. Last problems:\n  %s"
                % (role, attempt, "\n  ".join(problems))
            )

        messages.append({"role": "assistant", "content": raw})
        messages.append(
            {
                "role": "user",
                "content": "Your response has problems. Fix all of them and return "
                "the complete JSON again.\n\n" + "\n\n".join(problems),
            }
        )

    raise LLMError("unreachable")
