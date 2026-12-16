from collections.abc import Iterable
from dataclasses import dataclass
from graphlib import CycleError, TopologicalSorter
from heapq import heappop, heappush
from itertools import count


@dataclass(frozen=True)
class Step:
    id: str
    requires: tuple[str, ...] = ()
    requires_approval: bool = False


def plan(steps: Iterable[Step], *, goals: Iterable[str]) -> tuple[Step, ...]:
    """Order the prerequisites of the requested goals for review."""
    steps_by_id = {}
    for step in steps:
        if not step.id or step.id in steps_by_id:
            raise ValueError("Step IDs must be nonempty and unique.")
        steps_by_id[step.id] = step

    graph = TopologicalSorter()
    if isinstance(goals, str):
        raise ValueError("Pass a collection of goal IDs.")
    remaining = list(dict.fromkeys(goals))
    visited = set()
    for step_id in remaining:
        if step_id in visited:
            continue
        if step_id not in steps_by_id:
            raise ValueError(f"Unknown step: {step_id!r}")
        step = steps_by_id[step_id]
        graph.add(step.id, *step.requires)
        remaining.extend(step.requires)
        visited.add(step_id)

    try:
        return tuple(steps_by_id[step_id] for step_id in graph.static_order())
    except CycleError as error:
        raise ValueError("Requested steps have a dependency cycle.") from error


@dataclass(frozen=True)
class Action:
    """A possible change in available facts. Cost is a nonnegative integer."""

    name: str
    provides: tuple[str, ...]
    requires: tuple[str, ...] = ()
    removes: tuple[str, ...] = ()
    cost: int = 1
    requires_approval: bool = False


@dataclass(frozen=True)
class Plan:
    actions: tuple[Action, ...]
    cost: int
    facts: frozenset[str]


def find_plan(
    actions: Iterable[Action], *, initial: Iterable[str], goals: Iterable[str], max_states: int = 10_000,
) -> Plan | None:
    """Find a least-cost sequence of actions by uniform-cost search over fact sets."""
    if type(max_states) is not int or max_states < 1:
        raise ValueError("max_states must be a positive integer.")
    if isinstance(initial, str) or isinstance(goals, str):
        raise ValueError("Pass collections of facts.")
    options = tuple(actions)
    if len({action.name for action in options}) != len(options):
        raise ValueError("Action names must be unique.")
    for action in options:
        if not action.name or type(action.cost) is not int or action.cost < 0:
            raise ValueError("Provide a name and nonnegative integer cost for each action.")
        if any(isinstance(values, str) for values in (action.requires, action.provides, action.removes)):
            raise ValueError("Action facts must be collections of strings.")
        if set(action.provides).intersection(action.removes):
            raise ValueError("An action cannot both provide and remove the same fact.")

    start, target = frozenset(initial), frozenset(goals)
    sequence = count()
    queue = [(0, next(sequence), start)]
    costs = {start: 0}
    parents = {}
    while queue:
        cost, _, facts = heappop(queue)
        if cost != costs[facts]:
            continue
        if target <= facts:
            path = []
            cursor = facts
            while cursor != start:
                cursor, action = parents[cursor]
                path.append(action)
            return Plan(tuple(reversed(path)), cost, facts)
        for action in options:
            if not facts.issuperset(action.requires):
                continue
            after = facts.difference(action.removes).union(action.provides)
            candidate = cost + action.cost
            if after in costs and costs[after] <= candidate:
                continue
            if after not in costs and len(costs) >= max_states:
                raise RuntimeError("Plan search exceeded max_states.")
            costs[after] = candidate
            parents[after] = (facts, action)
            heappush(queue, (candidate, next(sequence), after))
    return None
