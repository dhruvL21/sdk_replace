# AlgoAgent Inventory SDK — v0.1

A Python SDK and minimal Streamlit inventory chatbot that use local deterministic
natural-language parsing, inventory algorithms, structured session memory and
PostgreSQL tools. No LLM, embeddings, external inference API or API key needed.

For domain-independent retrieval and agent workflow utilities, see the separate
[AlgoAgent Toolkit](../algoagent-toolkit/README.md).

## Quick start (Windows PowerShell)

Install Python 3.10+ and run these commands from the folder containing `app.py`.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[demo]"
.\.venv\Scripts\python.exe -m streamlit run app.py
```

On macOS/Linux, replace `.\.venv\Scripts\python.exe` with `.venv/bin/python`.
Open **http://localhost:8501**. With `DATABASE_URL` unset, the app starts with
sample inventory in memory. Set `ALLOW_STOCK_WRITES=true` to try the approval
flow in that session. Close the session to discard changes to the sample data.

### Persistent demo with Docker

Install Docker Desktop and start it. If you don't already have a `.env`, create
one from `.env.example`, then start the database before launching the app.

```powershell
Copy-Item .env.example .env
docker compose up -d
docker compose ps
```

Use `cp .env.example .env` on macOS/Linux. The database seed loads when Docker
first initializes the volume. Compose publishes port **15432** to localhost.
If that host port is occupied, change it in `compose.yaml` and `.env` together.

### Existing PostgreSQL instead of Docker

Create a dedicated demo database, execute schema.sql with psql or pgAdmin,
and set DATABASE_URL in .env. Do not run the seed against a production schema.
For example:

```bash
psql -d algoagent -f schema.sql
```

Use your own database URL and credentials. Never commit .env. Change the
example demo password for anything beyond a local disposable demonstration.

## Try it

| Command                                   | SDK workflow                          |
| ----------------------------------------- | ------------------------------------- |
| Show dead stock and its total value       | Dead-stock filter + valuation         |
| Show dead stock for 120 days              | Custom inactivity threshold           |
| Show slow-moving products                 | At most 3 units sold in 30 days       |
| Show stockouts within 7 days              | Sales rate + days of coverage         |
| Show products I should reorder            | Reorder point + target quantity       |
| Forecast demand for 30 days               | Constant-velocity baseline            |
| Show stock coverage                       | Days of stock remaining               |
| Show sales velocity                       | Units sold per day                    |
| Show ABC analysis                         | 30-day cost throughput ranking        |
| Show total inventory value                | Quantity × unit cost                 |
| Show denim jackets                        | Catalog filter                        |
| What is their total value?                | Previous result set + valuation       |
| Add 50 units to Denim Jacket size S and M | Ask for allocation, then preview      |
| 50 each                                   | Resolve multi-size quantity           |
| confirm                                   | Execute the pending atomic adjustment |
| Remove 5 units from Denim Jacket size S   | Preview a deduction                   |
| cancel                                    | Discard pending operation             |

Review the SKU and quantities, then select **Confirm stock change** or type
`confirm`. Multiple sizes without an explicit allocation require clarification.
To split a total, issue separate commands with exact quantities. Use `for`
with a catalog name or SKU to scope an analysis, as in `Show stock coverage
for DJ-S`. A `size` suffix can select simple catalog labels such as `S` or
`42`. Use the exact SKU for variant labels with spaces or punctuation.

## Use the SDK without Streamlit

Install `algoagent-inventory` from this source directory with `python -m pip
install .`, or build a wheel with `python -m pip wheel . --no-deps` and share
it with other Python projects. The core SDK has no runtime dependencies.
Install `.[postgres]` to use the included PostgreSQL adapter.

```python
from datetime import date
from decimal import Decimal

from algoagent import InventoryAgent, MemoryStore, Product

products = [
    Product(sku="TEE-S", name="Basic Tee", size="S", stock=8,
            unit_cost=Decimal("12.50"), created_on=date(2026, 1, 1),
            last_sale=None, sold_30=90, lead_days=5, safety_stock=10),
]
agent = InventoryAgent(MemoryStore(products), currency_symbol="$")
result = agent.query("forecast", skus=["TEE-S"], days=14)
assert result.rows[0]["forecast units"] == 42
print(result.trace)
```

Use `query()` for application inputs such as form fields, scheduled jobs, or
existing LLM tool arguments. The built-in read operations are `list`, `dead`,
`slow`, `stockout`, `reorder`, `forecast`, `abc`, `cover`, `velocity`, and
`value`. Set `days` for `dead`, `stockout`, or `forecast`. Omit `skus` for the
full inventory, pass `[]` for an empty selection, or supply exact SKU strings.
Invalid day counts, unknown operations, and unknown SKUs raise `ValueError`.
Consume `result.rows` for data and `result.trace` for execution steps. For
accounting calculations, `algoagent.algorithms.value()` returns `Decimal`.

Use `agent.run()` for supported chat commands. Each chat session should have
its own `InventoryAgent` because `run()` remembers the last result and holds
pending stock changes. A `query()` call leaves that session state alone.
Use `writes_enabled=True` only when the application has authorized the
current user to modify stock. The Streamlit app is a single-user local demo.

The algorithm library can also be imported directly:

```python
from algoagent.algorithms import dead_stock, reorder_point, forecast
```

For existing databases or ERP systems, map inventory records to `Product`
through `InventoryStore.products()`. If your application enables writes,
implement `InventoryStore.adjust()` with atomic expected-stock checks and
idempotency. Use `agent.register(name, handler)` to add a callable read
operation or override a built-in handler. Registering a new operation makes
it available through `query()`. Chat aliases are defined in `parser.py`.

## Architecture

```
Streamlit chat → InventoryAgent → grammar/intent parser
                               → registered read handlers → algorithms
                               → exact SKU resolver → preview/confirm
                               → InventoryStore → PostgreSQL
```

The SDK uses a bounded rule-based intent parser and templates, not a trained
intent classifier. Registry-based routing and a few composable workflows
are in place; general dynamic planning (GOAP/STRIPS), semantic matching,
custom training and multi-agent systems are future work.

## Data and calculation assumptions

Seeded records are fictional. Currency uses INR. Each product variant is a
unique SKU. sold_30 is a precomputed trailing 30-day sales count rather than
a live transaction ledger. Stockout and reorder estimates assume constant
demand and no incoming purchase orders; forecasts do not model seasonality.
Reorder point uses lead-time demand and configurable safety stock. Suggested
quantity targets 30 days of stock after lead time. Slow moving means <=3
units sold per 30 days; dead stock uses the last sale or creation date.
ABC uses cost throughput as a proxy, not annual revenue. These are
transparent starter algorithms, not production inventory policies.

## Tests

```bash
python -m unittest discover -s tests -v
```

The SDK tests use an in-memory adapter and require no third-party packages.
The demo runs with Streamlit and python-dotenv. Persistent mode also uses
PostgreSQL and psycopg.
See tests for safety/confirmation, read analytics, ambiguity and atomicity.

## Privacy and deployment

No code sends business data to a third-party inference service. Streamlit
telemetry is disabled and its server binds localhost. Database credentials
remain in environment variables. For real deployments, enforce network
egress policy, database least privilege, user authentication, authorization,
CSRF/session controls where relevant, TLS, secure log retention and reviewed
inventory workflows. The demo's local-only configuration is not a formal
security guarantee. Docker/package installation needs network access
initially; runtime can operate offline with installed dependencies.

The operations table records idempotent write requests and before/after
results. Stock changes use a single transaction with expected-stock checks.
Its starter audit design does not record an authenticated employee identity.

## Future SDK roadmap

1. Define JSON schemas for operation inputs and results. Publish a versioned
   wheel and a migration example that replaces an LLM inventory tool callback
   with `query()`. Add explicit result fields for units, currency, and the
   observation date so consumers can build stable reports.
2. Add a CSV adapter and a scheduled reorder example. Spreadsheet-based teams
   can compute stock coverage and export purchase-order candidates without
   setting up a database or prompting an LLM.
3. Add a transaction-ledger adapter with warehouse-level availability,
   inbound purchase orders, and lead times. Replenishment can then use net
   availability and produce a structured reason for each recommendation.
4. Expose typed stock-change previews and commits with write authorization,
   operation IDs, and an audit trail. Existing approval screens could use
   the same stock safeguards as the demo's chat flow.

Start adoption with arithmetic, ranking, filtering, and policy checks whose
inputs already exist as fields. Compare current and SDK results on anonymized
fixtures, and record correctness, latency, and cost before changing callers.

This is a local source package; it has not been published to PyPI.
