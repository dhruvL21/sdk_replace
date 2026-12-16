# AlgoAgent Toolkit 0.2.0 instructions

Use this guide to install the Python SDK, run a local support agent, and connect a search tool to your own application. The toolkit runs on Python 3.10 or newer using the standard library. The examples use fictional data and run without an API key, database, or model.

## 1. Install the SDK

Open a terminal in the project folder containing `algoagent-toolkit` and `algoagent-demo`. Use your project's Python environment. Check the interpreter version with `python --version`. If your system uses `python3`, use it throughout this guide.

Choose one installation method.

**Offline installation from the built wheel**

```shell
python -m pip install --no-index --no-deps ./algoagent-toolkit/dist/algoagent_toolkit-0.2.0-py3-none-any.whl
```

If you received only the wheel, open a terminal in its folder and use `./algoagent_toolkit-0.2.0-py3-none-any.whl` as the path.

**Installation from a source checkout**

```shell
python -m pip install ./algoagent-toolkit
```

The source build may download build tools. For offline distribution, share the wheel. The package name for pip uses a hyphen, while the Python import uses an underscore.

## 2. Verify the installation

```shell
python -m pip show algoagent-toolkit
python -m algoagent_toolkit
```

Check for version `0.2.0`. The built-in demo runs three requests and exits. It should retrieve a shipping article, mark an unopened item eligible for return after 18 days, and mark an opened item ineligible.

## 3. Create a local document search agent

Save this example as `my_agent.py` in your project folder.

```python
from algoagent_toolkit import Agent, Document, Field, KnowledgeBase, Tool

library = KnowledgeBase(
    [
        Document("help/returns", "Return unopened items within 30 days."),
        Document("help/billing", "Download receipts from the billing page."),
    ],
    aliases={"invoice": "receipts"},
)

agent = Agent([
    Tool(
        name="search",
        handler=library.evidence,
        fields={"query": Field(max_length=100)},
        commands=(r"find (?P<query>.+)",),
        description="Search local help articles",
    )
])


def answer(command):
    result = agent.run(command)
    if result.status != "ok":
        return f"Request status: {result.status}. Try 'find invoice'."
    if not result.output.sources:
        return "No matching passage. Try another search term."
    return result.output.text


if __name__ == "__main__":
    print(answer("find invoice"))
```

Run it with `python my_agent.py`. The alias expands “invoice” to “receipts”, so the result should read

```text
[Source 1]
Download receipts from the billing page.
```

Replace the example articles with your own text. Assign a unique ID to each document. For a local UTF-8 file, import `Path` from `pathlib` and use `Document("handbook", Path("handbook.txt").read_text(encoding="utf-8"))`. Rebuild the index when the source documents change.

## 4. Call the tool from an existing application

Save the following code beside `my_agent.py` as `integration.py` and run `python integration.py`. It passes a structured argument directly to the registered tool and prints the original source ID and character offsets.

```python
from my_agent import agent

result = agent.call("search", {"query": "unopened"})
if result.status != "ok":
    print(result.status, result.errors)
elif not result.output.sources:
    print("No matching passage.")
else:
    for source in result.output.sources:
        print(source.source_id, source.start, source.end, source.text)
```

Use `agent.run()` for configured text commands and `agent.call()` for existing application fields. Use `agent.schemas()` to inspect the available tools and their input schemas.

| Result status | How the application should respond |
| --- | --- |
| `ok` | Use the output. For search, handle an empty list of sources. |
| `unknown` or `ambiguous` | Ask the user to clarify the requested operation. |
| `invalid` or `incomplete` | Use `result.errors` to identify fields to correct or collect. |
| `preview` | Display the proposed arguments for review. |
| `approval_required` | Verify authorization and the reviewed arguments in the host application before granting approval. |

## 5. Choose additional capabilities

| Task | API |
| --- | --- |
| Collect inputs across multiple messages | `agent.form()`, `SessionMemory` |
| Extract, validate, or mask text | `extract_fields()`, `validate()`, `redact()` |
| Summarize a document using original sentences | `summarize()`, `keywords()` |
| Route requests and apply business rules | `classify()`, `route()`, `Policy.evaluate()` |
| Preview dependencies or find a least-cost workflow | `plan()`, `find_plan()` |
| Compare CSV records and payments | `read_csv()`, `aggregate()`, `reconcile()` |
| Measure search quality and decision accuracy | `evaluate_search()`, `replay()` |

Use the [SDK developer guide](algoagent-toolkit/README.md) for complete examples. The host application controls access to documents, tool permissions, logs, and data retention. Keep each user's session memory separate. Registered handlers can access external services, and pattern masking can miss sensitive data.

## 6. Run the tests or inventory demo

From a source checkout with the toolkit installed, run the SDK tests.

```shell
python -m unittest discover -s algoagent-toolkit/tests -v
```

For the optional inventory demo, install its additional dependencies from the repository root and start Streamlit.

```shell
python -m pip install -r requirements.txt
python -m streamlit run algoagent-demo/app.py
```

For read-only sample data, leave `DATABASE_URL` and `ALLOW_STOCK_WRITES` unset in both the environment and `algoagent-demo/.env`. Open the URL printed by Streamlit and expand **Toolkit example · Reorder decision**.

## Troubleshooting

| Symptom | Check |
| --- | --- |
| Python cannot import `algoagent_toolkit` | Run `python -m pip show algoagent-toolkit` using the same interpreter that runs your app. |
| The wheel path does not exist | Use the source installation instructions or obtain the wheel from the release owner. |
| Search returns no evidence | Try a term present in the document, check source filters, or increase the character budget to fit a whole passage. |
| A command returns `unknown` | Match the full command pattern. The example expects `find` followed by a search term. |

For distribution, see the [release checklist](PUBLIC_RELEASE.md) and [build and publishing commands](README.md#publish-the-standalone-toolkit).
