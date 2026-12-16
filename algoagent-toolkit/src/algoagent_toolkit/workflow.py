from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass

from .retrieval import Document


@dataclass(frozen=True)
class Context:
    text: str
    source_ids: tuple[str, ...]


def pack_context(
    documents: Iterable[Document], *, max_chars: int, max_sources: int | None = None,
) -> Context:
    """Pack whole chunks in input order, with source numbers tied to source_ids."""
    if type(max_chars) is not int or max_chars < 0:
        raise ValueError("max_chars must be a nonnegative integer.")
    if max_sources is not None and (type(max_sources) is not int or max_sources < 1):
        raise ValueError("max_sources must be a positive integer.")
    blocks = []
    source_ids = []
    seen_ids = set()
    seen_text = set()
    remaining = max_chars
    for document in documents:
        text = document.text.strip()
        if not text or document.id in seen_ids or text in seen_text:
            continue
        block = f"[Source {len(source_ids) + 1}]\n{text}"
        size = len(block) + (2 if blocks else 0)
        if size > remaining:
            continue
        blocks.append(block)
        source_ids.append(document.id)
        seen_ids.add(document.id)
        seen_text.add(text)
        remaining -= size
        if len(source_ids) == max_sources:
            break
    return Context("\n\n".join(blocks), tuple(source_ids))


@dataclass(frozen=True)
class Rule:
    destination: str
    matches: Callable[[Mapping[str, object]], bool]


def route(
    fields: Mapping[str, object], rules: Iterable[Rule], *, default: str | None = None
) -> str | None:
    """Select the first matching destination using caller-defined rule priority."""
    return next((rule.destination for rule in rules if rule.matches(fields)), default)
