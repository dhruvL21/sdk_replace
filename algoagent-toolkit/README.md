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

## Scope to expand next

1. **Field extraction and validation.** Add explicit parsers for known record
   formats, schema checks, unit normalization, and structured error reasons.
2. **Retrieval quality.** Add chunking with source offsets, metadata filters,
   domain aliases, and offline evaluation against labeled relevance fixtures.
3. **Agent execution.** Add validated tool contracts, decision traces, and
   optional adapters for tool protocols that consume JSON schemas.
4. **Evaluation.** Include a harness that compares existing model calls with
   these functions on exact output, retrieval recall, latency, and abstention.

For a public release, choose a license, verify the distribution name, and
publish a wheel and source distribution from a public repository. Keep optional
integrations outside the dependency-free core.
