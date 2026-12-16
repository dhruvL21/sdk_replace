"""Local tabular analysis. Inputs are dictionaries, so callers can use CSV or database rows."""

from collections import defaultdict
from collections.abc import Iterable, Mapping
import csv
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from io import StringIO
from statistics import quantiles


def read_csv(text: str) -> list[dict[str, str]]:
    """Read a headered CSV string. Reject ragged rows and ambiguous headers."""
    reader = csv.reader(StringIO(text.removeprefix("\ufeff"), newline=""), strict=True)
    headers = [name.strip() for name in next(reader, [])]
    if not headers or not all(headers) or len(headers) != len(set(headers)):
        raise ValueError("Expected unique nonempty column headers.")
    rows = []
    for values in reader:
        if not values:
            continue
        if len(values) != len(headers):
            raise ValueError(f"Column count mismatch at CSV line {reader.line_num}.")
        rows.append(dict(zip(headers, values)))
    return rows


def _number(value: object) -> Decimal:
    try:
        number = Decimal(str(value))
    except InvalidOperation as exc:
        raise ValueError("Expected a decimal value.") from exc
    if not number.is_finite():
        raise ValueError("Expected a finite decimal value.")
    return number


@dataclass(frozen=True)
class Group:
    key: tuple
    count: int
    total: Decimal
    mean: Decimal
    minimum: Decimal
    maximum: Decimal


def aggregate(rows: Iterable[Mapping], *, by: Iterable[str], value: str) -> list[Group]:
    """Compute per-group descriptive statistics in first-seen order."""
    if isinstance(by, str):
        raise ValueError("Pass a collection of column names.")
    columns = tuple(by)
    groups = defaultdict(list)
    for row in rows:
        key = tuple(row[name] for name in columns)
        groups[key].append(_number(row[value]))
    results = []
    for key, values in groups.items():
        total = sum(values, Decimal(0))
        results.append(Group(key, len(values), total, total / len(values), min(values), max(values)))
    return results


@dataclass(frozen=True)
class Difference:
    key: tuple
    expected: Decimal | None
    actual: Decimal | None
    delta: Decimal | None
    status: str


def reconcile(
    expected: Iterable[Mapping], actual: Iterable[Mapping], *, by: Iterable[str],
    value: str, tolerance: Decimal = Decimal(0),
) -> list[Difference]:
    """Compare summed amounts by exact composite keys, including split records."""
    if isinstance(by, str):
        raise ValueError("Pass a collection of column names.")
    keys = tuple(by)
    threshold = _number(tolerance)
    if not keys or threshold < 0:
        raise ValueError("Specify grouping keys and a nonnegative tolerance.")
    left = {group.key: group.total for group in aggregate(expected, by=keys, value=value)}
    right = {group.key: group.total for group in aggregate(actual, by=keys, value=value)}
    differences = []
    for key in left | right:
        if any(part is None or (isinstance(part, str) and not part.strip()) for part in key):
            raise ValueError("Reconciliation keys cannot contain missing values.")
        before, after = left.get(key), right.get(key)
        delta = None
        if before is None:
            status = "unexpected"
        elif after is None:
            status = "missing"
        else:
            delta = after - before
            status = "matched" if abs(delta) <= threshold else "mismatch"
        differences.append(Difference(key, before, after, delta, status))
    return differences


def outlier_indices(values: Iterable[object], *, multiplier: float = 1.5) -> list[int]:
    """Return positions outside the inclusive quartiles extended by multiplier times IQR."""
    numbers = [_number(value) for value in values]
    scale = _number(multiplier)
    if scale < 0 or len(numbers) < 4:
        raise ValueError("Require at least four values and a nonnegative multiplier.")
    low, _, high = quantiles(numbers, n=4, method="inclusive")
    margin = (high - low) * scale
    return [i for i, value in enumerate(numbers) if value < low - margin or value > high + margin]
