from __future__ import annotations

import re
from dataclasses import dataclass


_OPTION_PREFIX = re.compile(r"^\s*((?:--[A-Za-z0-9][A-Za-z0-9_-]*|-[A-Za-z0-9][A-Za-z0-9_-]*)(?:,\s*(?:--[A-Za-z0-9][A-Za-z0-9_-]*|-[A-Za-z0-9][A-Za-z0-9_-]*))*)\s*(.*)$")
_VALUE_HINT = re.compile(r"^(<[^>]+>|\[[^]]+\]|=[^\s]+|[A-Z][A-Z0-9_-]*|[a-z]+(?:\|[a-z]+)+)(?:\s+|$)")


@dataclass(frozen=True)
class ParameterOption:
    canonical: str
    aliases: tuple[str, ...]
    takes_value: bool
    value_hint: str
    description: str


def parse_help_options(help_text: str) -> list[ParameterOption]:
    """Extract option rows from conventional CLI --help output.

    Parsing is intentionally conservative. The executable's help is evidence that
    a flag exists, not a complete type/range/dependency schema.
    """
    options: dict[str, ParameterOption] = {}
    for raw_line in help_text.splitlines():
        match = _OPTION_PREFIX.match(raw_line)
        if not match:
            continue
        flags_text, remainder = match.groups()
        aliases = tuple(dict.fromkeys(
            re.findall(r"--[A-Za-z0-9][A-Za-z0-9_-]*|-[A-Za-z0-9][A-Za-z0-9_-]*", flags_text)
        ))
        if not aliases:
            continue
        hint_match = _VALUE_HINT.match(remainder.strip())
        takes_value = bool(hint_match)
        hint = hint_match.group(1) if hint_match else ""
        description = remainder.strip()[hint_match.end():].strip() if hint_match else remainder.strip()
        canonical = next((flag for flag in aliases if flag.startswith("--")), aliases[0])
        options.setdefault(canonical, ParameterOption(
            canonical=canonical,
            aliases=aliases,
            takes_value=takes_value,
            value_hint=hint,
            description=description,
        ))
    return sorted(options.values(), key=lambda item: item.canonical.casefold())
