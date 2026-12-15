"""Evaluate explicit policies and replay them against labeled cases."""

from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass
from time import perf_counter


@dataclass(frozen=True)
class DecisionRule:
    id: str
    outcome: str
    matches: Callable[[Mapping[str, object]], bool]
    evidence: str
    priority: int = 0


@dataclass(frozen=True)
class Decision:
    outcome: str | None
    reason: str
    rule_ids: tuple[str, ...] = ()
    evidence: tuple[str, ...] = ()
    missing_fields: tuple[str, ...] = ()


class Policy:
    """Evaluate rules with explicit priority and abstain on conflicting outcomes."""

    def __init__(self, rules: Iterable[DecisionRule], *, required_fields: Iterable[str] = ()):
        self._rules = tuple(rules)
        ids = {rule.id for rule in self._rules}
        if "" in ids or len(ids) != len(self._rules):
            raise ValueError("Decision rule IDs must be nonempty and unique.")
        self._required_fields = tuple(dict.fromkeys(required_fields))

    def evaluate(self, fields: Mapping[str, object]) -> Decision:
        missing = tuple(name for name in self._required_fields if fields.get(name) is None)
        if missing:
            return Decision(None, "missing_fields", missing_fields=missing)

        # Evaluate only the highest matching priority so lower rules cannot
        # override exceptions or require fields irrelevant to the outcome.
        priorities = sorted({rule.priority for rule in self._rules}, reverse=True)
        for priority in priorities:
            matches = tuple(rule for rule in self._rules if rule.priority == priority and rule.matches(fields))
            if matches:
                outcomes = {rule.outcome for rule in matches}
                outcome = matches[0].outcome if len(outcomes) == 1 else None
                return Decision(
                    outcome,
                    "matched" if outcome is not None else "conflicting_rules",
                    tuple(rule.id for rule in matches),
                    tuple(dict.fromkeys(rule.evidence for rule in matches)),
                )
        return Decision(None, "no_matching_rule")


@dataclass(frozen=True)
class ReplayCase:
    id: str
    fields: Mapping[str, object]
    expected: str | None


@dataclass(frozen=True)
class ReplayResult:
    total: int
    correct: int
    abstained: int
    mismatches: tuple[str, ...]
    elapsed_seconds: float


def replay(cases: Iterable[ReplayCase], evaluate: Callable[[Mapping[str, object]], Decision]) -> ReplayResult:
    """Score a policy or an existing tool adapter against the same labeled cases."""
    total = correct = abstained = 0
    mismatches = []
    started = perf_counter()
    for case in cases:
        result = evaluate(case.fields)
        total += 1
        abstained += result.outcome is None
        if result.outcome == case.expected:
            correct += 1
        else:
            mismatches.append(case.id)
    return ReplayResult(total, correct, abstained, tuple(mismatches), perf_counter() - started)
