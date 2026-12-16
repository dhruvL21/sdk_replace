"""Extractive local search with source offsets, query expansion and evaluation."""

from collections import Counter
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass
import re

from .retrieval import BM25Index, Document, _tokens
from .workflow import pack_context


@dataclass(frozen=True)
class Passage:
    source_id: str
    start: int
    end: int
    text: str


@dataclass(frozen=True)
class Evidence:
    text: str
    sources: tuple[Passage, ...]


def chunk(document: Document, *, size: int = 800, overlap: int = 0) -> tuple[Passage, ...]:
    """Prefer whitespace boundaries and retain exact Python string offsets."""
    if type(size) is not int or type(overlap) is not int or not 0 <= overlap < size:
        raise ValueError("Require integer size > overlap >= 0.")
    text = document.text
    start = 0
    pieces = []
    while start < len(text):
        end = min(len(text), start + size)
        if end < len(text) and not text[end].isspace():
            lower = start + max(size // 2, overlap + 1)
            boundary = max(text.rfind(char, lower, end) for char in "\n \t")
            if boundary != -1:
                end = boundary
        first = start
        while first < end and text[first].isspace():
            first += 1
        last = end
        while last > first and text[last - 1].isspace():
            last -= 1
        if last > first:
            pieces.append(Passage(document.id, first, last, text[first:last]))
        if end == len(text):
            break
        start = end - overlap
    return tuple(pieces)


def _diverse(ranked: Iterable[tuple[Passage, float]], limit: int, diversity: float) -> list[Passage]:
    """Greedy maximal marginal relevance with token-set Jaccard overlap."""
    if type(limit) is not int or limit < 0 or not 0 <= diversity <= 1:
        raise ValueError("Require nonnegative integer limit and diversity in [0, 1].")
    candidates = []
    seen = set()
    for passage, score in ranked:
        tokens = tuple(_tokens(passage.text))
        if tokens and passage.text not in seen:
            seen.add(passage.text)
            candidates.append((passage, score, set(tokens)))
    if not candidates or not limit:
        return []
    maximum = max(score for _, score, _ in candidates) or 1
    penalties = [0.0] * len(candidates)
    selected = []
    while candidates and len(selected) < limit:
        def quality(i: int) -> float:
            return (1 - diversity) * candidates[i][1] / maximum - diversity * penalties[i]

        best = max(range(len(candidates)), key=quality)
        passage, _, terms = candidates.pop(best)
        penalties.pop(best)
        selected.append(passage)
        for i, (_, _, other) in enumerate(candidates):
            similarity = len(terms & other) / len(terms | other)
            penalties[i] = max(penalties[i], similarity)
    return selected


class KnowledgeBase:
    """Index local documents once, then return verbatim evidence for each query."""

    def __init__(
        self, documents: Iterable[Document], *, size: int = 800, overlap: int = 0,
        aliases: Mapping[str, str] | None = None,
        metadata: Mapping[str, Mapping[str, str]] | None = None,
    ):
        if type(size) is not int or type(overlap) is not int or not 0 <= overlap < size:
            raise ValueError("Require integer size > overlap >= 0.")
        self._passages: dict[str, Passage] = {}
        self._metadata = {key: dict(values) for key, values in (metadata or {}).items()}
        self._aliases = {}
        for key, value in (aliases or {}).items():
            terms = _tokens(key)
            if len(terms) != 1:
                raise ValueError("Alias keys must be single terms.")
            self._aliases[terms[0]] = value
        ids = set()
        for doc in documents:
            if not doc.id or doc.id in ids:
                raise ValueError("Document IDs must be unique and nonempty.")
            ids.add(doc.id)
            for piece in chunk(doc, size=size, overlap=overlap):
                self._passages[str(len(self._passages))] = piece
        if self._metadata.keys() - ids:
            raise ValueError("Metadata contains an unknown document ID.")
        self._index = BM25Index(Document(key, piece.text) for key, piece in self._passages.items())

    def search(
        self, query: str, *, limit: int = 3, source_ids: Iterable[str] | None = None,
        diversity: float = 0.25, min_matches: int = 1,
        where: Mapping[str, str] | None = None,
    ) -> list[Passage]:
        """Filter by source before ranking. Expand aliases once, then diversify results."""
        if type(min_matches) is not int or min_matches < 1:
            raise ValueError("min_matches must be a positive integer.")
        if isinstance(source_ids, str):
            raise ValueError("Pass a collection of source IDs.")
        allowed = None if source_ids is None else set(source_ids)
        if where:
            matching = {key for key, values in self._metadata.items() if where.items() <= values.items()}
            allowed = matching if allowed is None else allowed & matching
        terms = _tokens(query)
        expanded = " ".join([query, *(self._aliases.get(term, "") for term in terms)])
        matches = self._index.search(
            expanded, limit=len(self._passages), min_matches=min_matches,
            allowed_ids=None if allowed is None else {
                key for key, piece in self._passages.items() if piece.source_id in allowed
            },
        )
        ranked = ((self._passages[hit.document.id], hit.score) for hit in matches)
        return _diverse(ranked, limit, diversity)

    def evidence(
        self, query: str, *, max_chars: int = 2400, limit: int = 5,
        source_ids: Iterable[str] | None = None, where: Mapping[str, str] | None = None,
    ) -> Evidence:
        """Return numbered excerpts with an exact source mapping in a character budget."""
        passages = self.search(query, limit=limit, source_ids=source_ids, where=where)
        numbered = (Document(str(i), piece.text) for i, piece in enumerate(passages))
        context = pack_context(numbered, max_chars=max_chars)
        return Evidence(context.text, tuple(passages[int(i)] for i in context.source_ids))


def keywords(text: str, *, limit: int = 8, ignore: Iterable[str] = ()) -> list[str]:
    """Rank normalized words by occurrence count, then first appearance."""
    if type(limit) is not int or limit < 0:
        raise ValueError("limit must be a nonnegative integer.")
    excluded = set(_tokens(" ".join(ignore)))
    counts = Counter(term for term in _tokens(text) if term not in excluded)
    return [word for word, _ in counts.most_common(limit)]


def _sentences(document: Document) -> Iterable[Passage]:
    for match in re.finditer(r"\S.*?(?:(?<=[.!?。！？])(?=\s)|(?=\n)|$)", document.text):
        text = match.group().rstrip()
        yield Passage(document.id, match.start(), match.start() + len(text), text)


def summarize(
    document: Document, *, limit: int = 3, query: str = "", ignore: Iterable[str] = (),
) -> list[Passage]:
    """Extract original sentences in reading order, optionally focused on query terms."""
    sentences = list(_sentences(document))
    if query.strip():
        index = BM25Index(Document(str(i), sentence.text) for i, sentence in enumerate(sentences))
        hits = index.search(query, limit=len(sentences))
        ranked = [(sentences[int(hit.document.id)], hit.score) for hit in hits]
    else:
        excluded = set(_tokens(" ".join(ignore)))
        counts = Counter(term for term in _tokens(document.text) if term not in excluded)
        ranked = []
        for sentence in sentences:
            terms = _tokens(sentence.text)
            score = sum(counts[term] for term in set(terms)) / max(1, len(terms)) ** 0.5
            if score:
                ranked.append((sentence, score))
    return sorted(_diverse(ranked, limit, 0.35), key=lambda p: p.start)


@dataclass(frozen=True)
class RetrievalReport:
    queries: int
    recall: float
    mean_reciprocal_rank: float
    missed_queries: tuple[str, ...]


def evaluate_search(
    search: Callable[[str], Iterable[str]], expected: Mapping[str, Iterable[str]], *, k: int = 5,
) -> RetrievalReport:
    """Macro recall and reciprocal rank at k distinct document IDs."""
    if type(k) is not int or k < 1 or not expected:
        raise ValueError("Provide labeled queries and a positive cutoff.")
    missed = []
    recall = reciprocal = 0.0
    for query, labels in expected.items():
        relevant = set(labels)
        if not relevant or isinstance(labels, str):
            raise ValueError("Each query needs a collection of relevant IDs.")
        seen = set()
        found = 0
        for candidate in search(query):
            if candidate in seen:
                continue
            seen.add(candidate)
            if candidate in relevant:
                if not found:
                    reciprocal += 1 / len(seen)
                found += 1
            if len(seen) == k:
                break
        recall += found / len(relevant)
        if not found:
            missed.append(query)
    count = len(expected)
    return RetrievalReport(count, recall / count, reciprocal / count, tuple(missed))
