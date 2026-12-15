import os
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

import streamlit as st
from dotenv import load_dotenv

from algoagent import InventoryAgent, MemoryStore, PostgresStore, Product
from algoagent.algorithms import reorder_point, reorder_quantity, value

try:
    from algoagent_toolkit import DecisionRule, Policy
except ModuleNotFoundError as error:
    if error.name != "algoagent_toolkit":
        raise
    Policy = None


READ_PROMPTS = [
    "Show dead stock and its total value",
    "Show slow-moving products",
    "Show stockouts within 7 days",
    "Forecast demand for 30 days",
    "Which products should I reorder?",
    "Show ABC analysis",
    "Show total inventory value",
    "Show sales velocity",
]
WRITE_PROMPTS = [
    "Add 50 units to Denim Jacket size S and M",
    "Remove 5 units from Denim Jacket size S",
]


def sample_store() -> MemoryStore:
    today = date.today()
    created = today - timedelta(days=200)
    return MemoryStore([
        Product("DJ-S", "Denim Jacket", "S", 120, Decimal("1500"), created, today - timedelta(days=5), 60, 7, 15),
        Product("DJ-M", "Denim Jacket", "M", 80, Decimal("1500"), created, today - timedelta(days=3), 45, 7, 15),
        Product("DJ-L", "Denim Jacket", "L", 35, Decimal("1500"), created, today - timedelta(days=115), 0, 7, 15),
        Product("BT-S", "Basic Tee", "S", 8, Decimal("350"), created, today - timedelta(days=1), 90, 5, 10),
        Product("CH-L", "Chinos", "L", 25, Decimal("850"), created, today - timedelta(days=20), 2, 9, 5),
    ])


def render(item):
    with st.chat_message(item["role"]):
        st.write(item["message"])
        if item.get("rows"):
            st.dataframe(item["rows"], hide_index=True)
        if item.get("trace"):
            with st.expander("Execution trace"):
                st.code(" → ".join(item["trace"]))


load_dotenv(Path(__file__).with_name(".env"))
st.set_page_config(page_title="AlgoAgent Inventory", page_icon="📦", layout="wide")
st.title("AlgoAgent · Inventory")

dsn = os.getenv("DATABASE_URL", "").strip()
writes_enabled = os.getenv("ALLOW_STOCK_WRITES", "false").strip().lower() == "true"
st.caption("PostgreSQL inventory" if dsn else "Sample inventory · Changes last for this session")

if "agent" not in st.session_state or st.session_state.get("inventory_dsn") != dsn:
    store = PostgresStore(dsn) if dsn else sample_store()
    st.session_state.agent = InventoryAgent(store, writes_enabled=writes_enabled)
    st.session_state.inventory_dsn = dsn
    st.session_state.history = []
agent = st.session_state.agent
if not writes_enabled:
    agent.pending = agent.ambiguous = None
agent.writes_enabled = writes_enabled

try:
    products = agent.store.products()
except Exception:
    st.error("Could not load PostgreSQL inventory. Check DATABASE_URL and run schema.sql against the demo database.")
    st.button("Retry connection")
    st.stop()

st.sidebar.header("Try these commands")
suggestions = READ_PROMPTS + WRITE_PROMPTS if writes_enabled else READ_PROMPTS
queued = None
for suggestion in suggestions:
    if st.sidebar.button(suggestion, key=suggestion):
        queued = suggestion
st.sidebar.caption("Writes enabled" if writes_enabled else "Read-only mode")

variants, stock, cost = st.columns(3)
variants.metric("Variants", len(products))
stock.metric("Units in stock", sum(product.stock for product in products))
cost.metric("Inventory cost", f"₹{sum(map(value, products)):,.2f}")
with st.expander("Current inventory"):
    st.dataframe([
        {"SKU": product.sku, "Product": product.name, "Size": product.size,
         "Stock": product.stock, "Cost/unit": float(product.unit_cost)}
        for product in products
    ], hide_index=True)

if Policy is not None and products:
    with st.expander("Toolkit example · Reorder decision"):
        items = {product.sku: product for product in products}
        sku = st.selectbox("SKU", items)
        product = items[sku]
        point = reorder_point(product)
        quantity = reorder_quantity(product)
        policy = Policy([
            DecisionRule("below_reorder_point", "Recommend reorder",
                         lambda facts: facts["stock"] <= facts["reorder_point"] and facts["quantity"] > 0,
                         "Stock is at or below the reorder point and the target requires more units.", priority=1),
            DecisionRule("normal_stock", "No reorder recommended", lambda facts: True,
                         "Current stock does not trigger the reorder rule."),
        ], required_fields=("stock", "reorder_point", "quantity"))
        decision = policy.evaluate({"stock": product.stock, "reorder_point": point, "quantity": quantity})
        st.write(decision.outcome)
        st.caption(" ".join(decision.evidence))
        st.json({"sku": sku, "stock": product.stock, "reorder_point": point,
                 "suggested_units": quantity if decision.outcome == "Recommend reorder" else 0,
                 "rule_ids": decision.rule_ids})

for item in st.session_state.history:
    render(item)
if agent.pending:
    confirm, cancel = st.columns(2)
    if confirm.button("Confirm stock change", type="primary"):
        queued = "confirm"
    if cancel.button("Cancel stock change"):
        queued = "cancel"

prompt = st.chat_input("Ask about inventory or enter a stock command")
prompt = queued or prompt
if prompt:
    st.session_state.history.append({"role": "user", "message": prompt})
    try:
        response = agent.run(prompt)
        item = {"role": "assistant", "message": response.message,
                "rows": response.rows, "trace": response.trace}
    except Exception:
        item = {"role": "assistant", "message": "Could not verify the operation. Check the inventory before submitting a new stock change."}
    st.session_state.history.append(item)
    st.rerun()
