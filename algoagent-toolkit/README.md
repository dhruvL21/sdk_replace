# AlgoAgent Toolkit 0.2.0

Build a Python agent that runs on your own data using explicit rules, lexical
search and ordinary functions. The core uses only the Python standard library
on Python 3.10+. It has no model files, network clients, telemetry or API keys.

## Install and try it

From the workspace root, run `python -m pip install ./algoagent-toolkit`.
From a folder containing the built wheel, install offline with
`python -m pip install --no-index --no-deps ./algoagent_toolkit-0.2.0-py3-none-any.whl`.

Run `python -m algoagent_toolkit` for three sample support requests. The demo
finds shipping information, checks a return window and applies an exception.
For the standalone toolkit tests run `python -m unittest discover -s algoagent-toolkit/tests -v`
from the workspace root after installing. The inventory app is a separate example.

## Build an agent in a few lines

```python
from algoagent_toolkit import Agent, Document, Field, KnowledgeBase, Tool

kb = KnowledgeBase([
    Document("help/receipt", "Download receipts from the billing page."),
    Document("help/returns", "Return unopened items within 30 days."),
], aliases={"invoice": "receipts"})

agent = Agent([
    Tool("lookup", kb.evidence, {"query": Field(max_length=100)},
         commands=(r"find (?P<query>.+)",), description="Look up help articles"),
])

result = agent.run("find invoice")
assert result.status == "ok"
assert result.output.sources[0].source_id == "help/receipt"
print(result.output.text)
assert agent.call("lookup", {"query": "invoice"}).output == result.output
```

Use `run()` for a developer-defined command language. A command must match
one complete pattern. Named captures become arguments. Use `call()` for an
existing event, function-call callback, or form. `schemas()` returns tool names,
descriptions, approval flags and JSON-compatible input schemas. A non-matching
command returns `unknown`. Overlap returns `ambiguous`. Invalid fields return
`invalid` and an error code per field. Exceptions from a handler propagate to
its caller so the host can apply its own logging and retry policies.

## Choose an API

| Need | Use |
| --- | --- |
| Match known phrases, identify ties | `classify`, `route` |
| Learn a fixed set of intents from labeled requests | `IntentClassifier` |
| Parse a form, validate fields, display a template | `extract`, `extract_fields`, `Field`, `validate`, `parse_date`, `render` |
| Mask known patterns and hold temporary state | `redact`, `SessionMemory` |
| Dispatch typed tools, get schemas, collect missing arguments | `Agent`, `Tool`, `Agent.form` |
| Index documents and cite verbatim passages | `KnowledgeBase`, `chunk`, `BM25Index`, `pack_context` |
| Answer questions with original source sentences | `QuestionAnswerer` |
| Combine rankings, extract important sentences, check search quality | `fuse_rankings`, `keywords`, `summarize`, `evaluate_search` |
| Apply exceptions and compare against historical outcomes | `Policy`, `DecisionRule`, `replay` |
| Order fixed dependencies or choose a least-cost path | `plan`, `Step`, `find_plan`, `Action` |
| Compare records, sum split transactions and flag outliers | `match_records`, `read_csv`, `aggregate`, `reconcile`, `outlier_indices` |

## Build a model-free document assistant

Train the router on examples of the requests your app handles. Each predicted
label can select an approved tool. This example sends shipping questions to
an extractive question-answering tool and leaves other requests for review.

```python
from algoagent_toolkit import Agent, Document, Field, IntentClassifier, QuestionAnswerer, Tool

router = IntentClassifier({
    "shipping": ["standard delivery time", "delivery shipping estimate"],
    "returns": ["return item refund", "return refund deadline"],
})
shipping = QuestionAnswerer([
    Document("policy/shipping", "Standard delivery takes five business days."),
], aliases={"shipping": "delivery"})
agent = Agent([Tool("shipping", shipping.answer, {"question": Field(max_length=300)})])

question = "What is standard delivery?"
prediction = router.predict(question)
if prediction.label == "shipping":
    result = agent.call(prediction.label, {"question": question})
    if result.status == "ok" and result.output.status == "answered":
        print(result.output.text)
    else:
        print("Could not find a matching excerpt. Try a more specific question.")
else:
    print("Please clarify your request or contact support.")
```

`IntentClassifier` uses multinomial naive Bayes to rank the labels from your
examples. It abstains for unseen vocabulary, ties, a small lead over the second
label, or a low top score. Scores are relative to your trained labels. Evaluate
the thresholds on held-out examples, including requests outside your labels.
The application still chooses which tools it may dispatch and supplies any
required arguments or authorization.

`QuestionAnswerer` ranks original sentences with BM25 and checks how many
distinct query terms each sentence covers. Aliases count as alternative terms.
The default requires coverage of all query terms after removing common English
question words. Provide `stop_words` when you need domain-specific or other
language filtering. Set `min_coverage` below `1.0` to allow partial matches.
Term coverage measures relevance. It cannot establish that a passage answers a
question or resolve contradictory sources. `answer.sources` contains the original
document IDs and character offsets. Use `source_ids` to restrict the search to
particular documents, and separate indexes for isolated corpora. `limit` and
`max_chars` bound the response. The result distinguishes `no_match`, `empty_query`,
and `budget_exceeded` so the application can handle them independently.

## Extract fields, route a message and mask contact details

```python
from algoagent_toolkit import Field, classify, extract_fields, redact, render

message = "Return order=AB-42 days=18 contact=customer@example.com"
intent = classify(message, {"returns": ["return", "refund"], "delivery": ["track"]})
assert intent.label == "returns"
parsed = extract_fields(message,
    {"order": Field(), "days": Field(int, minimum=0)},
    {"order": r"\border=(?P<value>\S+)", "days": r"\bdays=(?P<value>\S+)"})
assert parsed.status == "ok"
assert parsed.output["days"] == 18
print(render("Review request for {order}", parsed.output))
print(redact(message, literals=["AB-42"]))
```

The phrase classifier counts distinct normalized phrases. Ties and insufficient
evidence yield `label=None`. Use it for triage. Negation and intent can require
additional context. `extract()` returns matched text and offsets. Its defaults
find email, phone, URL and ISO-style date candidates. A custom pattern uses the
whole match or a named `value` group. `parse_date()` checks calendar validity.
Repeated fields with different parsed values produce `conflicting_values`.
`render()` substitutes simple field names into plain text.

## Collect missing inputs before approval

```python
from algoagent_toolkit import Agent, Field, Tool

queue = []
def enqueue(ticket, level):
    queue.append((ticket, level))
    return len(queue)

agent = Agent([Tool("escalate", enqueue, {
    "ticket": Field(max_length=32),
    "level": Field(choices=("urgent", "normal")),
}, requires_approval=True)])

form = agent.form("escalate")
assert form.update({"ticket": "T-27"}).errors == {"level": "missing"}
preview = form.update({"level": "urgent"})
assert preview.status == "preview" and not queue
request = agent.call(preview.tool, preview.arguments)
assert request.status == "approval_required" and not queue
```

After the host verifies authorization and the exact reviewed arguments, it can
call `agent.call(request.tool, request.arguments, approved=True)`. Keep the flag
under host control. The handler owns idempotency and transactions. Set
`preview=True` to inspect any valid call. A form stores only validated updates.
Create a separate form per interaction and call `clear()` on cancellation.

`Field` accepts strings, integers, floats or booleans. Use `required=False` for
omittable arguments and provide defaults in the handler. Commands convert
captured strings, including explicit true/false values. Direct calls expect
typed values. Numeric bounds, maximum string lengths and allowed string choices
are available. Unknown keys are rejected.

## Retrieve exact evidence and measure it

```python
from algoagent_toolkit import Document, KnowledgeBase, evaluate_search, summarize

docs = [Document("a", "Refunds take five days. Keep the receipt."),
        Document("b", "Orders ship every Tuesday.")]
kb = KnowledgeBase(docs, size=120, overlap=15, metadata={"a": {"region": "IN"}})
evidence = kb.evidence("refunds", where={"region": "IN"}, max_chars=200)
source = evidence.sources[0]
assert source.text == docs[0].text[source.start:source.end]
assert summarize(docs[0], query="refunds")[0].text == "Refunds take five days."
report = evaluate_search(lambda q: [p.source_id for p in kb.search(q)],
                         {"refunds": ["a"], "ship": ["b"]}, k=2)
assert report.recall == 1 and report.mean_reciprocal_rank == 1
```

`KnowledgeBase.search()` expands single-word aliases once, scores BM25 matches,
then balances relevance and diversity using token-set overlap. Set `diversity=0`
to preserve relevance order. `min_matches` counts distinct matching terms,
including expanded words. `source_ids` and `where` intersect before selection.
The index computes frequency statistics over the whole corpus. For isolated
tenants, build one index per permitted corpus. `evidence()` keeps whole passages
within the character budget, including source labels. An empty set of excerpts
can mean no match or insufficient room.

`summarize()` selects verbatim sentences using term frequency or a focused query.
Sentence boundaries use punctuation and whitespace. Review quotations in their
source context. `evaluate_search()` computes macro recall and mean reciprocal
rank over distinct source IDs, with a list of queries that had no hit at k.

Algorithm references include [Goldstein and Carbonell on diversity in summarization](https://aclanthology.org/X98-1025/)
and the [JSON Schema object reference](https://json-schema.org/understanding-json-schema/reference/object).

## Choose a workflow by cost

```python
from algoagent_toolkit import Action, find_plan

workflow = find_plan([
    Action("read_cache", ("record",), requires=("cache_fresh",), cost=1),
    Action("read_archive", ("record",), cost=5),
    Action("check_policy", ("decision",), requires=("record",), cost=1),
], initial=["cache_fresh"], goals=["decision"])
assert [action.name for action in workflow.actions] == ["read_cache", "check_policy"]
assert workflow.cost == 2
```

Actions declare facts they require, provide or remove. Uniform-cost search
returns a minimum-cost preview, an empty plan for satisfied goals, or `None`
for unreachable goals. Costs are nonnegative integers. For small finite
workflows use `max_states` to bound memory. Exceeding it raises `RuntimeError`.
Approval markers are for the hosting application to enforce during execution.

## Reconcile split records locally

```python
from algoagent_toolkit import read_csv, reconcile, outlier_indices

orders = read_csv("id,currency,total\nA,USD,10.00\nB,USD,20.00")
payments = read_csv("id,currency,total\nA,USD,4.50\nA,USD,5.50")
report = reconcile(orders, payments, by=["id", "currency"], value="total")
assert [row.status for row in report] == ["matched", "missing"]
assert outlier_indices([2, 3, 3, 4, 100]) == [4]
```

Group by every key that matters, including currency or unit. Totals use Python
`Decimal` and its active precision. The delta is actual minus expected.
`aggregate()` reports count, total, mean, minimum and maximum for each group.
Outliers use inclusive quartiles and the interquartile range. Review flagged
rows before acting.

## Local data and trust boundaries

- Use one `SessionMemory(capacity=100, ttl=900)` per session. `put()` and `get()`
  copy values. Expired entries are purged on access. `forget(key)` and `clear()`
  remove entries. Memory is process-local and ephemeral.
- Data stays inside these Python operations. Application callbacks can access
  files and services with the host's privileges. Register trusted handlers,
  rules and patterns. Limit input sizes for your own regular expressions.
- `redact()` covers common email and phone patterns plus custom patterns and
  literals. It can miss sensitive information and mask ordinary numbers.
  Previews, evidence, tool outputs and form state may contain raw values.
  The host controls access, logs, encryption and retention.
- The toolkit works best with known fields, vocabulary and decision criteria.
  Unsupported free-form questions need clarification or review. Test a sample
  of your own historical cases before using automatic decisions.

## Retrieve evidence and assemble context

```python
from algoagent_toolkit import BM25Index, Document, pack_context

index = BM25Index([
    Document("policy/returns", "Standard returns are accepted within 30 days."),
    Document("policy/shipping", "Tracking numbers appear after dispatch."),
])
hits = index.search("returns window", limit=3)
context = pack_context((hit.document for hit in hits), max_chars=500)
assert context.source_ids == ("policy/returns",)
print(context.text)
```

Display the evidence directly in a search app or pass it to a separate answer
generator. `source_ids[0]` identifies `[Source 1]`. The budget counts Python
characters, including source labels and separators. Split oversized chunks
before indexing when they need to fit in context. BM25 ranks lexical matches.
For queries with little vocabulary overlap, consider domain aliases or a
second retriever.

```python
from algoagent_toolkit import Rule, route

rules = [
    Rule("human_review", lambda event: event.get("requires_approval") is True),
    Rule("returns_lookup", lambda event: event.get("type") == "return_requested"),
]
assert route({"type": "return_requested"}, rules, default="manual_triage") == "returns_lookup"
```

Route selection returns a destination string. The caller owns authorization
and execution. Return no route or supply a default when the fields are missing
or unknown. These primitives replace bounded search and decision steps. Open-ended
answer synthesis and semantic interpretation remain separate capabilities.

## Evaluate a refund policy and replay sample cases

Use policy references from your own versioned source documents. This example
uses a fictional returns policy with an exception for opened items.

```python
from algoagent_toolkit import DecisionRule, Policy, ReplayCase, replay

policy = Policy([
    DecisionRule("opened", "ineligible", lambda order: order["opened"] is True,
                 "returns/v1#opened-items", priority=10),
    DecisionRule("within_window", "eligible", lambda order: 0 <= order["days"] <= 30,
                 "returns/v1#return-window"),
    DecisionRule("outside_window", "ineligible", lambda order: order["days"] > 30,
                 "returns/v1#return-window"),
], required_fields=("opened", "days"))

decision = policy.evaluate({"opened": False, "days": 18})
assert decision.outcome == "eligible"
assert decision.evidence == ("returns/v1#return-window",)

cases = [
    ReplayCase("standard", {"opened": False, "days": 18}, "eligible"),
    ReplayCase("exception", {"opened": True, "days": 4}, "ineligible"),
    ReplayCase("incomplete", {"days": 4}, None),
]
report = replay(cases, policy.evaluate)
assert report.correct == 3 and report.abstained == 1
```

Use typed, validated inputs with predicates you control. `outcome=None` means
the engine abstained. The `reason` identifies missing fields, a conflict at the
highest matching priority, or the absence of a matching rule. To compare a
previous tool with the SDK, wrap its result in `Decision` and run `replay()`
on the same audited cases. Use representative cases before changing live callers.

## Match records and preview a dependent workflow

```python
from algoagent_toolkit import Step, match_records, plan

matches = match_records({"invoice-1": "Acme Ltd"}, {"vendor-12": "acme ltd"})
assert matches[0].candidate_ids == ("vendor-12",) and matches[0].method == "exact"

steps = plan([
    Step("verify_invoice"),
    Step("prepare_payment", requires=("verify_invoice",)),
    Step("approve_payment", requires=("prepare_payment",), requires_approval=True),
], goals=["approve_payment"])
assert [step.id for step in steps] == ["verify_invoice", "prepare_payment", "approve_payment"]
```

Record matching compares one caller-selected field. Treat ambiguous and fuzzy
candidates as review items. A plan is a dependency-ordered preview. The host
application enforces approvals and executes actions.
