from collections.abc import Iterable
from dataclasses import dataclass
from graphlib import CycleError, TopologicalSorter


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
