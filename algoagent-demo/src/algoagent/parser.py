"""Bounded domain grammar. Unknown or mixed write commands are never guessed."""
from dataclasses import dataclass
import re

@dataclass(frozen=True)
class Intent:
    name: str
    query: str
    quantity: int = 0
    sizes: tuple[str, ...] = ()
    each: bool = False
    days: int | None = None

WRITE = re.compile(r"\b(add|increase|receive|remove|deduct|decrease|subtract)\b")
DAY_COUNT = re.compile(r"(?<!\w)([+-]?\d+(?:[.,]\d+)?)\s*days?\b")
SIZE_SUFFIX = re.compile(
    r"\bsize(?:s)?\s*:?\s+([\w-]+(?:\s*(?:,|\band\b)\s*[\w-]+)*)$"
)


def split_sizes(target: str) -> tuple[str, tuple[str, ...]]:
    match = SIZE_SUFFIX.search(target)
    if not match:
        return target, ()
    sizes = tuple(dict.fromkeys(re.split(r"\s*(?:,|\band\b)\s*", match[1])))
    name = re.sub(r"\s+\b(?:of|with|in)$", "", target[:match.start()].strip())
    return name, sizes

def parse(text: str) -> Intent:
    q = " ".join(text.lower().split()).rstrip(".!?").rstrip()
    if not q:
        return Intent("unknown", q)
    if WRITE.search(q):
        m = re.fullmatch(r"(add|increase|receive|remove|deduct|decrease|subtract)\s+(\d+)\s*(?:units?\s+)?(?:to\s+|from\s+|of\s+|in\s+)?(.+)", q)
        if not m or len(WRITE.findall(q)) != 1 or re.search(r"\b(?:then|but|not|except|or|and add|and remove)\b",q):
            return Intent("unsupported_write", q)
        verb, number, target = m.groups()
        each = bool(re.search(r"\b(?:each|per size)\b", target))
        target = re.sub(r"\b(?:each|per size)\b", "", target).strip()
        target, sizes = split_sizes(target)
        digits = number.lstrip("0")
        qty = int(digits) if 0 < len(digits) <= 6 else 0
        if not target or not 0 < qty <= 100000:
            return Intent("unsupported_write", q)
        return Intent("add" if verb in {"add","increase","receive"} else "remove", target, qty, sizes, each)
    days = None
    days_match = DAY_COUNT.search(q)
    if days_match:
        digits = days_match[1].lstrip("0")
        if not re.fullmatch(r"\d{1,3}", digits) or int(digits) > 365:
            return Intent("unknown", q)
        days = int(digits)
    for pattern, name in [
        (r"dead stock|unsold|not sold", "dead"),
        (r"slow.mov|low sales", "slow"),
        (r"stock.?out|run out|running out|low stock", "stockout"),
        (r"reorder|replenish", "reorder"),
        (r"forecast|predict demand", "forecast"),
        (r"abc analysis|abc classification", "abc"),
        (r"days (?:of )?(?:stock|cover)|stock coverage", "cover"),
        (r"sales velocity", "velocity"),
        (r"stock value|inventory value|valuation|total value|money.*stock", "value"),
        (r"inventory|stock|products|list|show", "list"),
    ]:
        if re.search(pattern, q):
            return Intent(name, q, days=days)
    return Intent("unknown", q)
