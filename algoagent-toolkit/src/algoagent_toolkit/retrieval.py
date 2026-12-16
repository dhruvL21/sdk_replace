from collections import Counter, defaultdict
from collections.abc import Iterable
from dataclasses import dataclass
from math import fsum, log1p
import re
import unicodedata


@dataclass(frozen=True)
class Document:
    id: str
    text: str


@dataclass(frozen=True)
class Hit:
    document: Document
    score: float


def _tokens(text: str) -> list[str]:
    return re.findall(r"[^\W_]+", unicodedata.normalize("NFKC", text).casefold())


class BM25Index:
    """In-memory lexical index for text chunks, with stable ties by document ID."""

    def __init__(self, documents: Iterable[Document]):
        self._documents: dict[str, Document] = {}
        self._lengths: dict[str, int] = {}
        self._postings: dict[str, dict[str, int]] = defaultdict(dict)
        for document in documents:
            if not document.id or document.id in self._documents:
                raise ValueError("Document IDs must be nonempty and unique.")
            terms = Counter(_tokens(document.text))
            self._documents[document.id] = document
            self._lengths[document.id] = sum(terms.values())
            for term, count in terms.items():
                self._postings[term][document.id] = count
        total = sum(self._lengths.values())
        self._average_length = total / len(self._documents) if total else 1.0

    def search(
        self, query: str, *, limit: int = 10, allowed_ids: Iterable[str] | None = None,
        min_matches: int = 1,
    ) -> list[Hit]:
        """Return up to limit matching documents in descending BM25 score order."""
        if type(limit) is not int or limit < 0:
            raise ValueError("limit must be a nonnegative integer.")
        if type(min_matches) is not int or min_matches < 1:
            raise ValueError("min_matches must be a positive integer.")
        if isinstance(allowed_ids, str):
            raise ValueError("Pass a collection of document IDs.")
        allowed = None if allowed_ids is None else set(allowed_ids)
        matches: Counter[str] = Counter()
        scores: dict[str, float] = defaultdict(float)
        k1, b = 1.5, 0.75
        for term in sorted(set(_tokens(query))):
            postings = self._postings.get(term, {})
            frequency = len(postings)
            idf = log1p((len(self._documents) - frequency + 0.5) / (frequency + 0.5))
            for document_id, count in postings.items():
                if allowed is not None and document_id not in allowed:
                    continue
                matches[document_id] += 1
                length_factor = 1 - b + b * self._lengths[document_id] / self._average_length
                scores[document_id] += idf * count * (k1 + 1) / (count + k1 * length_factor)
        eligible = (key for key in scores if matches[key] >= min_matches)
        top_ids = sorted(eligible, key=lambda key: (-scores[key], key))[:limit]
        return [Hit(self._documents[document_id], scores[document_id]) for document_id in top_ids]


def fuse_rankings(rankings: Iterable[Iterable[str]], *, k: int = 60) -> list[str]:
    """Combine ordered document IDs by reciprocal rank fusion, deduping each list."""
    if type(k) is not int or k < 1:
        raise ValueError("k must be a positive integer.")
    scores: dict[str, list[float]] = defaultdict(list)
    for ranking in rankings:
        for rank, document_id in enumerate(dict.fromkeys(ranking), start=1):
            scores[document_id].append(1 / (k + rank))
    return sorted(scores, key=lambda document_id: (-fsum(scores[document_id]), document_id))
