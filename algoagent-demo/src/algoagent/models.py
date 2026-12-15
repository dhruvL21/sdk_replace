from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Protocol

@dataclass(frozen=True)
class Product:
    sku: str
    name: str
    size: str
    stock: int
    unit_cost: Decimal
    created_on: date
    last_sale: date | None
    sold_30: int
    lead_days: int
    safety_stock: int

class InventoryStore(Protocol):
    def products(self) -> list[Product]: ...
    def adjust(self, changes: list[tuple[str, int, int]], operation_id: str) -> list[dict]:
        """Apply (sku, delta, expected stock) atomically and idempotently."""
        ...
