# AlgoAgent Toolkit

A Python SDK for deterministic steps in agent and RAG pipelines. The toolkit
runs locally with no model, API key, or runtime dependencies. The inventory
SDK in `../algoagent-demo` is a separate domain example.

## Install from source

From the workspace root, run `python -m pip install ./algoagent-toolkit`.
The package has not been published to PyPI.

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

## Where to use each function

| Step | SDK API | Example replacement |
| --- | --- | --- |
| Retrieve candidate evidence | `BM25Index.search()` | Find policy chunks or runbooks by error code, identifier, or keyword. |
| Combine retrievers | `fuse_rankings()` | Merge results from a keyword search and an existing retriever using shared document IDs. |
| Assemble bounded context | `pack_context()` | Remove duplicate chunks and include whole, source-labeled passages within a character budget. |
| Choose a workflow | `route()` with ordered `Rule` predicates | Route a structured event to the correct handler using explicit fields and priorities. |
| Apply a policy | `Policy.evaluate()` | Return a decision, winning rule IDs and references, or a reason to abstain. |
| Compare against labeled decisions | `replay()` | Measure exact matches, abstentions, mismatched cases, and elapsed time for the SDK and an existing evaluator. |
| Reconcile record candidates | `match_records()` | Find normalized field matches and flag duplicates or fuzzy suggestions for review. |
| Preview a workflow | `plan()` | List the dependencies of a requested action in execution order, with approval markers. |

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

## Scope to expand next

1. **Field extraction and validation.** Add explicit parsers for known record
   formats, schema checks, unit normalization, and structured error reasons.
2. **Retrieval quality.** Add chunking with source offsets, metadata filters,
   domain aliases, and offline evaluation against labeled relevance fixtures.
3. **Agent execution.** Add validated tool contracts, decision traces, and
   optional adapters for tool protocols that consume JSON schemas.
4. **Retrieval evaluation.** Add labeled retrieval fixtures and recall metrics
   alongside the existing policy decision replay.

For a public release, choose a license, verify the distribution name, and
publish a wheel and source distribution from a public repository. Keep optional
integrations outside the dependency-free core.
