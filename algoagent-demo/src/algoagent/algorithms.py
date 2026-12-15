"""Pure inventory functions; no network, language models or database access."""
from datetime import date
from decimal import Decimal
from .models import Product

def velocity(p: Product) -> float:
    return p.sold_30 / 30

def days_cover(p: Product) -> float | None:
    return p.stock / velocity(p) if velocity(p) else None

def dead_stock(p: Product, today: date, days: int = 90) -> bool:
    return p.stock > 0 and (today - (p.last_sale or p.created_on)).days >= days

def slow_moving(p: Product, max_sales: int = 3) -> bool:
    return p.stock > 0 and p.sold_30 <= max_sales

def reorder_point(p: Product) -> int:
    return forecast(p, p.lead_days) + p.safety_stock

def reorder_quantity(p: Product, target_days: int = 30) -> int:
    return max(0, forecast(p, p.lead_days + target_days) + p.safety_stock - p.stock)

def stockout(p: Product, days: int = 7) -> bool:
    return p.stock == 0 or (p.sold_30 > 0 and p.stock * 30 <= p.sold_30 * days)

def value(p: Product) -> Decimal:
    return p.unit_cost * p.stock

def forecast(p: Product, days: int = 30) -> int:
    """Simple constant-velocity baseline, not a seasonality-aware forecast."""
    return -(-(p.sold_30 * days) // 30)

def abc_analysis(products: list[Product]) -> list[dict]:
    """Rank by trailing 30-day cost throughput, not revenue."""
    ranked = sorted(products, key=lambda p: p.unit_cost * p.sold_30, reverse=True)
    total = sum((p.unit_cost * p.sold_30 for p in ranked), 0)
    cumulative = 0
    rows = []
    for p in ranked:
        amount = p.unit_cost * p.sold_30
        category = "C"
        if amount and cumulative * 100 < total * 80:
            category = "A"
        elif amount and cumulative * 100 < total * 95:
            category = "B"
        cumulative += amount
        rows.append({"sku": p.sku, "product": p.name, "size": p.size, "class": category, "30-day cost throughput": float(amount)})
    return rows
