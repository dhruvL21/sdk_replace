from dataclasses import replace
from threading import RLock
from .models import Product

class MemoryStore:
    """Test/demo adapter; no persistence."""
    def __init__(self, products: list[Product]):
        self._products = {p.sku:p for p in products}
        if len(self._products) != len(products):
            raise ValueError("Duplicate SKU in inventory.")
        self._operations = {}
        self._lock = RLock()

    def products(self):
        with self._lock:
            return list(self._products.values())

    def adjust(self, changes, operation_id):
        with self._lock:
            if operation_id in self._operations:
                prior, rows = self._operations[operation_id]
                if prior != changes:
                    raise ValueError("Operation ID already used for different changes.")
                return [row.copy() for row in rows]
            if not changes or len({sku for sku,_,_ in changes}) != len(changes):
                raise ValueError("Invalid or duplicate changes.")
            rows = []
            for sku, delta, expected in changes:
                p = self._products.get(sku)
                if p is None or p.stock != expected or p.stock + delta < 0:
                    raise ValueError("Stock changed or insufficient stock; request a new plan.")
                rows.append({"sku":sku, "before":p.stock, "change":delta, "after":p.stock+delta})
            for row in rows:
                p = self._products[row["sku"]]
                self._products[p.sku] = replace(p, stock=row["after"])
            self._operations[operation_id] = (list(changes), rows)
            return [row.copy() for row in rows]
