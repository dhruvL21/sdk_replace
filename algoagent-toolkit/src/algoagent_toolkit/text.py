"""Pattern extraction, text masking and explainable phrase matching."""

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from datetime import date
import re

from .retrieval import _tokens


@dataclass(frozen=True)
class Entity:
    label: str
    value: str
    start: int
    end: int


_CONTACTS = {
    "email": r"(?<![\w.+%-])[\w.+%-]+@[\w-]+(?:\.[\w-]+)+",
    "phone": r"(?<!\w)(?:\+?\d[\s().-]*){8,14}\d(?!\w)",
}
_DEFAULTS = {
    **_CONTACTS,
    "date": r"(?<!\d)\d{4}-\d{2}-\d{2}(?!\d)",
    "url": r"https?://[^\s<>]+",
}


def extract(text: str, patterns: Mapping[str, str] | None = None) -> tuple[Entity, ...]:
    """Find full matches or a named 'value' subgroup. Offsets refer to the original."""
    found = []
    for label, pattern in (_DEFAULTS if patterns is None else patterns).items():
        compiled = re.compile(pattern, re.IGNORECASE)
        group = "value" if "value" in compiled.groupindex else 0
        for match in compiled.finditer(text):
            start, end = match.span(group)
            if start < end:
                found.append(Entity(label, text[start:end], start, end))
    return tuple(sorted(found, key=lambda item: (item.start, -item.end, item.label)))


def redact(
    text: str, *, patterns: Mapping[str, str] | None = None, literals: Iterable[str] = (),
    replacement: str = "[REDACTED]",
) -> str:
    """Mask phone/email patterns plus supplied expressions and exact literal substrings."""
    spans = [(entity.start, entity.end) for entity in extract(text, _CONTACTS)]
    if patterns:
        spans.extend((entity.start, entity.end) for entity in extract(text, patterns))
    for literal in literals:
        if not literal:
            raise ValueError("Redaction literals must be nonempty.")
        # Lookahead includes overlapping copies, e.g. ABA in ABABA.
        for match in re.finditer(f"(?={re.escape(literal)})", text, re.IGNORECASE):
            spans.append((match.start(), match.start() + len(literal)))
    result = []
    cursor = 0
    for start, end in sorted(spans):
        if start >= cursor:
            result.extend((text[cursor:start], replacement))
        cursor = max(cursor, end)
    result.append(text[cursor:])
    return "".join(result)


@dataclass(frozen=True)
class Classification:
    label: str | None
    matches: dict[str, tuple[str, ...]]
    reason: str


def classify(
    text: str, phrases: Mapping[str, Iterable[str]], *, min_matches: int = 1,
) -> Classification:
    """Count distinct configured phrases per label and abstain on ties."""
    if type(min_matches) is not int or min_matches < 1:
        raise ValueError("min_matches must be a positive integer.")
    normalized = " " + " ".join(_tokens(text)) + " "
    matches = {}
    for label, options in phrases.items():
        if isinstance(options, str):
            raise ValueError("Supply a collection of phrases for each label.")
        found = {}
        for phrase in options:
            key = " ".join(_tokens(phrase))
            if key and f" {key} " in normalized:
                found.setdefault(key, phrase)
        if found:
            matches[label] = tuple(found.values())
    highest = max((len(values) for values in matches.values()), default=0)
    if highest < min_matches:
        return Classification(None, matches, "insufficient_matches")
    best = [label for label, values in matches.items() if len(values) == highest]
    if len(best) != 1:
        return Classification(None, matches, "ambiguous")
    return Classification(best[0], matches, "matched")


def parse_date(text: str) -> date:
    """Parse an unambiguous YYYY-MM-DD calendar date."""
    if not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", text):
        raise ValueError("Expected YYYY-MM-DD.")
    return date.fromisoformat(text)


def render(template: str, fields: Mapping[str, object]) -> str:
    """Fill {name} placeholders without evaluating expressions or traversing attributes."""
    def substitute(match: re.Match) -> str:
        return str(fields[match[1]])

    return re.sub(r"\{([a-zA-Z_]\w*)\}", substitute, template)
