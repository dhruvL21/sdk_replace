# AlgoAgent SDK capabilities and use cases

AlgoAgent can power local search assistants, customer support tools, business-rule engines, approval workflows, reconciliation tools, and inventory apps. The general-purpose Python toolkit (`algoagent_toolkit`) runs on Python 3.10+ using the standard library. Its core operations run offline without a model or API key. The repository also includes the `algoagent-inventory` package (`algoagent`) and a Streamlit inventory demo.

## What you can build with the general toolkit

| Product or workflow | What the SDK provides |
| --- | --- |
| Internal knowledge assistant | Index help articles, handbooks, product docs, or SOPs. Search with BM25 keyword ranking, expand aliases such as “invoice” to “receipt,” filter by source or metadata, and return original passages with document IDs and character offsets. |
| Model-free document question answering or retrieval backend | Rank original sentences with BM25, require configurable query-term coverage, and return cited excerpts within a character budget. For custom pipelines, split text into overlapping passages, combine ranked results, diversify matches, and pack evidence. |
| Customer support or operations assistant | Register Python functions as tools. Call them through configured text commands or with structured inputs from a form, API, or webhook. Validate typed arguments, flag unknown or ambiguous commands, preview calls, require approval for selected tools, and export tool input schemas for integrations. |
| Ticket triage and intake | Classify known phrases or train an intent classifier with labeled requests. Route requests using rules, extract fields with text patterns, validate dates and other inputs, and fill response templates. Collect missing inputs across turns and store temporary session data with expiration. |
| Document review and masking tool | Extract keywords, select original sentences for general or query-focused summaries, and mask common email and phone patterns, custom patterns, or exact strings. |
| Policy and eligibility engine | Apply rules for returns, warranties, discounts, or internal approvals. Give exceptions priority, report matched rules and evidence references, and abstain when data is missing, rules conflict, or no rule matches. |
| Workflow planner | Order dependencies, such as verifying an invoice before preparing a payment. Find the lowest-cost path using actions, prerequisites, and costs you define. The host application executes the plan and enforces approvals. |
| Reconciliation and data cleanup tool | Parse CSVs, group rows, and calculate counts, totals, means, minimums, and maximums. Compare expected and actual amounts with a tolerance, combine split payments, flag missing or unexpected records, suggest fuzzy record matches for review, and identify numeric outliers. |
| Search and decision evaluation | Measure recall and mean reciprocal rank at a chosen result cutoff. Replay labeled policy cases to count correct decisions, abstentions, and mismatches. |

See the [toolkit developer guide](algoagent-toolkit/README.md) for API examples and [installation instructions](INSTRUCTIONS.md) to run the offline support demo.

## What the inventory package already does

- **Catalog lookup and chat.** Look up inventory by product name, size, or SKU, scope analysis to specific variants, and ask follow-ups such as “What is their total value?”
- **Stock and sales analysis.** Find dead stock and its value, flag slow movers, calculate average daily sales and days of stock coverage, estimate stockouts, forecast demand, value inventory at cost, and group SKUs with ABC analysis based on cost throughput.
- **Replenishment recommendations.** Calculate reorder points and suggested quantities from sales velocity, lead time, and safety stock.
- **Stock adjustments.** Preview additions or removals, clarify quantities across multiple sizes, and confirm or cancel pending changes. When writes are enabled, the included stores support atomic stock updates with expected-stock checks and operation IDs.
- **Application integration.** Run the Streamlit demo, call inventory operations directly from Python, add your own read handlers, or connect a custom inventory store. In-memory and PostgreSQL adapters are included.

The demand forecast uses a constant rate based on trailing 30-day sales. Stockout and reorder estimates assume no inbound purchase orders. These calculations can support a baseline replenishment dashboard or a buyer’s review queue. See the [inventory guide](algoagent-demo/README.md) for example commands, data assumptions, and integration details.

## Example product ideas

- **Returns desk assistant.** Find and quote the return policy, collect order details, check eligibility against the policy and its exceptions, then preview the next action. Your app connects to the order system, checks permissions, and supplies the refund handler.
- **Buyer’s replenishment dashboard.** Show which SKUs are likely to run out, surface slow-moving and dead stock, and present suggested order quantities for review.
- **Payment reconciliation dashboard.** Compare order and payment exports, combine split payments by order and currency, and flag missing, unexpected, or mismatched totals for review.

The bundled support demo runs with `python -m algoagent_toolkit` after installation. It retrieves a shipping answer and evaluates two return requests. The capability review verified 29 toolkit tests and 16 inventory tests, all passing.
