"""Train a local multinomial naive Bayes classifier on labeled requests."""

from collections import Counter
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from math import exp, fsum, log
from typing import Literal

from .retrieval import _tokens


@dataclass(frozen=True)
class IntentPrediction:
    label: str | None
    reason: Literal["matched", "no_known_terms", "low_score", "ambiguous"]
    scores: tuple[tuple[str, float], ...] = ()


class IntentClassifier:
    """Learn a fixed set of intents from examples using Laplace smoothing."""

    def __init__(self, examples: Mapping[str, Iterable[str]]):
        if len(examples) < 2:
            raise ValueError("Train with at least two intent labels.")

        vocabulary: set[str] = set()
        documents: dict[str, int] = {}
        counts: dict[str, Counter[str]] = {}
        for label, samples in examples.items():
            if not label.strip() or isinstance(samples, str):
                raise ValueError("Supply a nonblank label and a collection of examples.")
            documents[label] = 0
            counts[label] = Counter()
            for sample in samples:
                terms = _tokens(sample)
                if not terms:
                    raise ValueError("Each training example must contain at least one term.")
                documents[label] += 1
                counts[label].update(terms)
            if not documents[label]:
                raise ValueError(f"No training examples for {label!r}.")
            vocabulary.update(counts[label])

        corpus_size = sum(documents.values())
        self._vocabulary = frozenset(vocabulary)
        self._counts = counts
        self._log_prior = {label: log(count / corpus_size) for label, count in documents.items()}
        self._log_total = {label: log(sum(count.values()) + len(vocabulary)) for label, count in counts.items()}

    def predict(
        self, request: str, *, min_score: float = 0.6, min_margin: float = 0.1,
    ) -> IntentPrediction:
        """Rank trained intents. Scores are relative model estimates, with no calibration."""
        if not 0 <= min_score <= 1 or not 0 <= min_margin <= 1:
            raise ValueError("min_score and min_margin must be in [0, 1].")
        terms = Counter(term for term in _tokens(request) if term in self._vocabulary)
        if not terms:
            return IntentPrediction(None, "no_known_terms")

        log_scores = []
        for label, counts in self._counts.items():
            score = self._log_prior[label] + fsum(
                frequency * (log(counts[term] + 1) - self._log_total[label])
                for term, frequency in sorted(terms.items())
            )
            log_scores.append((label, score))
        log_scores.sort(key=lambda entry: (-entry[1], entry[0]))
        highest = log_scores[0][1]
        weights = [(label, exp(score - highest)) for label, score in log_scores]
        total = fsum(weight for _, weight in weights)
        scores = tuple((label, weight / total) for label, weight in weights)
        label, best = scores[0]
        margin = best - scores[1][1]
        if margin == 0 or margin < min_margin:
            return IntentPrediction(None, "ambiguous", scores)
        if best < min_score:
            return IntentPrediction(None, "low_score", scores)
        return IntentPrediction(label, "matched", scores)
