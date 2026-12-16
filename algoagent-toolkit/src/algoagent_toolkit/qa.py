"""Answer local document questions with ranked, cited source sentences."""

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from typing import Literal

from .knowledge import Passage, _sentences
from .retrieval import BM25Index, Document, _tokens
from .workflow import pack_context


_QUESTION_WORDS = frozenset(
    "a an are be can could did do does for how i in is it me of on or please should "
    "tell that the this to was were what when where which who why will with would you".split()
)


@dataclass(frozen=True)
class Answer:
    """Answer text with numbered citations in the same order as sources."""

    status: Literal["answered", "no_match", "empty_query", "budget_exceeded"]
    text: str = ""
    sources: tuple[Passage, ...] = ()


class QuestionAnswerer:
    """Search original sentences and return excerpts that meet a term-coverage threshold."""

    def __init__(
        self,
        documents: Iterable[Document],
        *,
        aliases: Mapping[str, str] | None = None,
        stop_words: Iterable[str] = _QUESTION_WORDS,
    ):
        self._stop_words = frozenset(_tokens(" ".join(stop_words)))
        self._aliases: dict[str, frozenset[str]] = {}
        for word, alias in (aliases or {}).items():
            terms = _tokens(word)
            alternatives = frozenset(_tokens(alias))
            if len(terms) != 1 or len(alternatives) != 1:
                raise ValueError("Question aliases must map one term to one alternative term.")
            term = terms[0]
            self._aliases[term] = self._aliases.get(term, frozenset()) | alternatives

        self._passages: dict[str, Passage] = {}
        self._terms: dict[str, frozenset[str]] = {}
        self._passage_ids: dict[str, list[str]] = {}
        for document in documents:
            if not document.id or document.id in self._passage_ids:
                raise ValueError("Document IDs must be unique and nonempty.")
            passage_ids: list[str] = []
            self._passage_ids[document.id] = passage_ids
            for passage in _sentences(document):
                terms_in_passage = frozenset(_tokens(passage.text))
                if terms_in_passage:
                    passage_id = str(len(self._passages))
                    passage_ids.append(passage_id)
                    self._passages[passage_id] = passage
                    self._terms[passage_id] = terms_in_passage
        self._index = BM25Index(Document(key, passage.text) for key, passage in self._passages.items())

    def answer(
        self,
        question: str,
        *,
        limit: int = 3,
        max_chars: int = 1200,
        min_coverage: float = 1.0,
        source_ids: Iterable[str] | None = None,
    ) -> Answer:
        """Return highest-ranked excerpts, or a status explaining why none were returned."""
        if type(limit) is not int or limit < 1:
            raise ValueError("limit must be a positive integer.")
        if type(max_chars) is not int or max_chars < 0:
            raise ValueError("max_chars must be a nonnegative integer.")
        if not 0 < min_coverage <= 1:
            raise ValueError("min_coverage must be in (0, 1].")
        if isinstance(source_ids, str):
            raise ValueError("Pass a collection of source IDs.")

        terms = set(_tokens(question)) - self._stop_words
        if not terms:
            return Answer("empty_query")

        groups = [self._aliases.get(term, frozenset()) | {term} for term in terms]
        allowed = None if source_ids is None else {
            passage_id for source_id in source_ids for passage_id in self._passage_ids.get(source_id, ())
        }
        expanded = " ".join(sorted(set().union(*groups)))
        hits = self._index.search(expanded, limit=len(self._passages), allowed_ids=allowed)
        ranked = []
        for hit in hits:
            passage_id = hit.document.id
            coverage = sum(not group.isdisjoint(self._terms[passage_id]) for group in groups)
            if coverage / len(groups) >= min_coverage:
                ranked.append((coverage, hit.document))
        if not ranked:
            return Answer("no_match")

        ranked.sort(key=lambda match: -match[0])
        context = pack_context(
            (document for _, document in ranked), max_chars=max_chars, max_sources=limit,
        )
        if not context.source_ids:
            return Answer("budget_exceeded")
        return Answer("answered", context.text, tuple(self._passages[key] for key in context.source_ids))
