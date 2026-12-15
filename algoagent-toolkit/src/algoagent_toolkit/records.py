from collections import defaultdict
from collections.abc import Mapping
from dataclasses import dataclass
from difflib import SequenceMatcher
import unicodedata


@dataclass(frozen=True)
class RecordMatch:
    query_id: str
    candidate_ids: tuple[str, ...]
    method: str


def _normalize(value: str) -> str:
    return " ".join(unicodedata.normalize("NFKC", value).casefold().split())


def match_records(
    queries: Mapping[str, str], candidates: Mapping[str, str], *, review_threshold: float | None = None
) -> tuple[RecordMatch, ...]:
    """Find exact field matches and optionally suggest fuzzy candidates for review."""
    if review_threshold is not None and not 0 < review_threshold <= 1:
        raise ValueError("review_threshold must be greater than zero and at most one.")
    index: dict[str, list[str]] = defaultdict(list)
    for candidate_id, value in candidates.items():
        normalized = _normalize(value)
        if normalized:
            index[normalized].append(candidate_id)

    results = []
    for query_id, value in queries.items():
        normalized = _normalize(value)
        exact = index.get(normalized, [])
        if exact:
            method = "exact" if len(exact) == 1 else "ambiguous"
            results.append(RecordMatch(query_id, tuple(sorted(exact)), method))
        elif normalized and review_threshold is not None:
            scores = []
            for key, candidate_ids in index.items():
                score = SequenceMatcher(None, normalized, key, autojunk=False).ratio()
                if score >= review_threshold:
                    scores.extend((score, candidate_id) for candidate_id in candidate_ids)
            ordered = tuple(candidate_id for _, candidate_id in sorted(scores, key=lambda item: (-item[0], item[1])))
            results.append(RecordMatch(query_id, ordered, "review" if ordered else "missing"))
        else:
            results.append(RecordMatch(query_id, (), "missing"))
    return tuple(results)
