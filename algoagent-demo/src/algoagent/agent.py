from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import date
from uuid import uuid4
import re
from .models import InventoryStore, Product
from .parser import Intent, parse, split_sizes
from . import algorithms as a

@dataclass
class Response:
    message: str
    rows: list[dict] = field(default_factory=list)
    trace: list[str] = field(default_factory=list)

def normalized_name(name: str) -> str:
    return " ".join(name.lower().split())

def catalog_terms(products: list[Product]) -> dict[str, set[str]]:
    names: dict[str, set[str]] = {}
    plurals: dict[str, set[str]] = {}
    skus: dict[str, set[str]] = {}
    for product in products:
        name = normalized_name(product.name)
        if name:
            names.setdefault(name, set()).add(product.sku)
            if not name.endswith("s"):
                plurals.setdefault(name + "s", set()).add(product.sku)
        skus.setdefault(product.sku.lower(), set()).add(product.sku)
    return plurals | names | skus

def base(p):
    return {"sku":p.sku,"product":p.name,"size":p.size,"stock":p.stock}

EXPLICIT_SCOPE = re.compile(
    r"\bfor\s+(?!\d+\s*days?\b)(.+?)(?:\s+(?:within|for|over|in)\s+\d+\s*days?)?$"
)
REFERENCE = re.compile(r"\b(their|those|these|them)\b")
REFERENCE_SCOPE = re.compile(r"(?:them|(?:these|those)(?: (?:products|variants|items|skus))?)")
GENERAL_LOOKUP = re.compile(
    r"(?:(?:show|list|display|view)\s+(?:me\s+)?(?:the\s+|all\s+|current\s+)*"
    r"(?:inventory|stock|products|variants|items)?|inventory|stock|products|what(?:'s| is) in stock)"
)


def product_filter(query: str, products: list[Product], *, lookup: bool) -> list[Product]:
    scope = EXPLICIT_SCOPE.search(query)
    target = scope[1] if scope else re.sub(r"\s+(?:within|for|over|in)\s+\d+\s*days?$", "", query)
    target, sizes = split_sizes(target)
    terms = catalog_terms(products)
    if scope:
        skus = terms.get(target, terms.get(target.removeprefix("the ")))
        if skus is None:
            requested = re.split(r"\s+and\s+|\s*,\s*", target)
            if any(term not in terms for term in requested):
                raise ValueError("No matching product. Use a catalog name or exact SKU after 'for'.")
            skus = {sku for term in requested for sku in terms[term]}
    else:
        alternatives = "|".join(map(re.escape, sorted(terms, key=len, reverse=True)))
        matches = re.findall(rf"(?<![\w-])(?:{alternatives})(?![\w-])", target) if alternatives else []
        sku_terms = {product.sku.lower() for product in products}
        exact_matches = [term for term in matches if term in sku_terms]
        skus = {sku for term in exact_matches or matches for sku in terms[term]}
        if not skus and lookup and not GENERAL_LOOKUP.fullmatch(target):
            raise ValueError("No matching product. Try 'show inventory' or use a catalog name or exact SKU.")
        if not skus:
            skus = {product.sku for product in products}
    selected = [product for product in products if product.sku in skus]
    if not sizes:
        return selected
    selected = [product for product in selected if product.size.lower() in sizes]
    if set(sizes) != {product.size.lower() for product in selected}:
        raise ValueError("No match for one or more requested sizes.")
    return selected

class InventoryAgent:
    def __init__(self, store: InventoryStore, *, writes_enabled=False, currency_symbol: str = "₹"):
        self.store=store
        self.writes_enabled=writes_enabled
        self.currency_symbol = currency_symbol
        self.pending=None
        self.ambiguous=None
        self.last_skus=None
        self.registry={
            "dead": self._dead, "slow": self._slow, "stockout": self._stockout,
            "reorder": self._reorder, "forecast": self._forecast, "abc": self._abc,
            "cover": self._cover, "velocity": self._velocity, "value": self._value,
            "list": self._list,
        }

    def register(self, intent, algorithm):
        """Register a read handler: (products, intent) -> Response."""
        self.registry[intent]=algorithm

    def query(
        self, operation: str, *, skus: Iterable[str] | None = None, days: int | None = None
    ) -> Response:
        """Run a read handler without parsing text or changing chat session state.

        ``skus=None`` selects the full catalog. An empty iterable selects no
        variants. Unknown exact SKUs, operations, and invalid day counts raise
        ValueError. Days applies to dead, stockout, and forecast by default.
        """
        if operation not in self.registry:
            raise ValueError(f"Unknown read operation: {operation!r}")
        if days is not None and (type(days) is not int or not 1 <= days <= 365):
            raise ValueError("Days must be an integer from 1 to 365.")
        if isinstance(skus, str):
            raise ValueError("Pass SKUs as an iterable of identifiers, such as ['DJ-S'].")
        requested = tuple(skus) if skus is not None else ()
        if any(not isinstance(sku, str) for sku in requested):
            raise ValueError("SKU identifiers must be strings.")
        products = self.store.products()
        if skus is not None:
            selected = set(requested)
            missing = selected - {product.sku for product in products}
            if missing:
                raise ValueError(f"Unknown SKU(s): {', '.join(sorted(missing))}")
            products = [product for product in products if product.sku in selected]
        return self._read(products, Intent(operation, "", days=days))

    def _read(self, products: list[Product], intent: Intent) -> Response:
        result = self.registry[intent.name](products, intent)
        return Response(result.message, result.rows, [f"intent: {intent.name}", *result.trace])

    def run(self, text):
        q=text.lower().strip().rstrip(".!")
        if q in {"cancel","no"}:
            self.pending=self.ambiguous=None
            return Response("Cancelled. No inventory changes made.")
        if q in {"confirm","yes"}:
            if not self.pending:
                return Response("No pending operation. Nothing changed.")
            if not self.writes_enabled:
                self.pending = None
                return Response("Writes are disabled.")
            changes, key=self.pending
            try:
                rows=self.store.adjust(changes,key)
            except ValueError as e:
                self.pending=None
                return Response(str(e),trace=["transaction rejected"])
            self.pending=None
            return Response("Inventory updated successfully.",rows,["confirmed","atomic stock adjustment","committed"])
        if self.ambiguous and q in {"each","per size","each size", f"{self.ambiguous.quantity} each"}:
            intent=self.ambiguous
            self.ambiguous=None
            return self._prepare(Intent(intent.name,intent.query,intent.quantity,intent.sizes,True))
        # Any new request invalidates a stale approval.
        self.pending=self.ambiguous=None
        intent=parse(text)
        if intent.name in {"add","remove"}:
            return self._prepare(intent)
        if intent.name not in self.registry:
            return Response("Unsupported or ambiguous command. Try 'show dead stock', 'forecast demand for 30 days', or 'add 50 units to denim jacket size S'. No changes made.")
        products=self.store.products()
        scope = EXPLICIT_SCOPE.search(intent.query)
        refers_to_previous = REFERENCE_SCOPE.fullmatch(scope[1]) if scope else REFERENCE.search(intent.query)
        if refers_to_previous:
            if self.last_skus is None:
                return Response("Run an inventory query before referring to its results.")
            products = [p for p in products if p.sku in self.last_skus]
        else:
            try:
                products = product_filter(intent.query, products, lookup=intent.name == "list")
            except ValueError as error:
                return Response(str(error))
        result = self._read(products, intent)
        self.last_skus={r["sku"] for r in result.rows if "sku" in r}
        return result

    def _prepare(self,intent):
        if not self.writes_enabled:
            return Response("Stock modifications are disabled for this agent.")
        catalog = self.store.products()
        if sum(p.sku.lower() == intent.query for p in catalog) > 1:
            return Response("Multiple SKUs differ only by case. Use the inventory system to select a variant.")
        matching_skus = catalog_terms(catalog).get(intent.query, set())
        products = [p for p in catalog if p.sku in matching_skus and (not intent.sizes or p.size.lower() in intent.sizes)]
        if not products or (intent.sizes and set(intent.sizes)!={p.size.lower() for p in products}):
            return Response("Product or requested size not found. Use an exact catalog name or SKU.")
        if len({p.name for p in products})!=1 or (not intent.sizes and len(products)>1):
            return Response("Multiple variants match. Specify size(s) or exact SKU.")
        if len({p.size.lower() for p in products})!=len(products):
            return Response("More than one SKU per size. Specify exact SKU.")
        if len(products)>1 and not intent.each:
            self.ambiguous=intent
            return Response(f"Do you mean {intent.quantity} units per size or in total? Reply '{intent.quantity} each' or cancel and issue separate commands for an exact split.")
        delta=intent.quantity*(1 if intent.name=="add" else -1)
        if any(p.stock+delta<0 for p in products):
            return Response("Insufficient stock. No changes made.")
        self.pending=([(p.sku,delta,p.stock) for p in products],str(uuid4()))
        rows=[{**base(p),"change":delta,"after":p.stock+delta} for p in products]
        return Response("Preview only. Reply 'confirm' to apply, or 'cancel'.",rows,["intent resolved","exact SKU match","await confirmation"])

    def _list(self,ps,i):
        return Response(f"{len(ps)} inventory variants.",[base(p) for p in ps],["inventory lookup"])
    def _dead(self,ps,i):
        days=i.days or 90
        today = date.today()
        selected=[p for p in ps if a.dead_stock(p,today,days)]
        rows=[{**base(p),"days without sale":(today-(p.last_sale or p.created_on)).days,"cost value":float(a.value(p))} for p in selected]
        total=sum((a.value(p) for p in selected),0)
        return Response(f"{len(rows)} dead stock variants ({days}+ days without sale); cost value {self.currency_symbol}{total:,.2f}.",rows,["dead stock filter","inventory valuation"])
    def _slow(self,ps,i):
        selected=[p for p in ps if a.slow_moving(p)]
        return Response(f"{len(selected)} slow-moving variants (at most 3 sales in 30 days).",[ {**base(p),"sold 30 days":p.sold_30} for p in selected],["sales velocity filter"])
    def _stockout(self,ps,i):
        days=i.days or 7
        return Response(f"Stockout candidates within {days} days (constant demand, no inbound stock).",[{**base(p),"days cover":round(a.days_cover(p),2) if a.days_cover(p) is not None else None} for p in ps if a.stockout(p,days)],["sales velocity","days coverage","risk filter"])
    def _reorder(self,ps,i):
        rows=[{**base(p),"reorder point":a.reorder_point(p),"suggested units":a.reorder_quantity(p)} for p in ps if p.stock<=a.reorder_point(p) and a.reorder_quantity(p)>0]
        return Response("Reorder candidates (30-day target after lead time; no inbound stock assumed).",rows,["velocity","reorder point","target stock calculation"])
    def _forecast(self,ps,i):
        days=i.days or 30
        return Response(f"{days}-day baseline forecast using trailing 30-day sales rate.",[{**base(p),"forecast units":a.forecast(p,days)} for p in ps],["constant velocity forecast"])
    def _abc(self,ps,i):
        return Response("ABC analysis by 30-day cost throughput, not sales revenue.",a.abc_analysis(ps),["rank by cost throughput"])
    def _cover(self,ps,i):
        return Response("Estimated stock coverage; blank means no recorded demand.",[{**base(p),"days cover":round(a.days_cover(p),2) if a.days_cover(p) is not None else None} for p in ps],["sales velocity","stock coverage"])
    def _velocity(self,ps,i):
        return Response("Average daily units sold over 30 days.",[{**base(p),"units/day":round(a.velocity(p),2)} for p in ps],["sales velocity"])
    def _value(self,ps,i):
        total=sum((a.value(p) for p in ps),0)
        return Response(f"Total inventory at cost: {self.currency_symbol}{total:,.2f}.",[{**base(p),"cost value":float(a.value(p))} for p in ps],["inventory valuation"])
