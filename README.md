# AlgoAgent

AlgoAgent is a Python SDK for building offline agents and document question-answering pipelines without an LLM. Combine trainable intent classification, cited document search, validated tool calls, policies, and workflow planning for the tasks your application supports.

| Project | Purpose | Distribution |
| --- | --- | --- |
| [`algoagent-toolkit`](algoagent-toolkit/README.md) | Offline agents, trainable intent routing, cited question answering, validated tools, policies, planning, and data reconciliation | Standalone Python package |
| [`algoagent-demo`](algoagent-demo/README.md) | Streamlit inventory example with sample data, inventory-specific calculations, and a toolkit-powered reorder decision | Hosted browser demo |

## Try the toolkit

The [model-free document assistant example](algoagent-toolkit/README.md#build-a-model-free-document-assistant) combines a trained intent router, a registered tool, and question answering with source citations.

Follow the [installation and usage instructions](INSTRUCTIONS.md) to install the wheel offline, build a local search agent, and connect it to an existing app.

Run the included support agent from the workspace root with Python 3.10 or newer.

```powershell
python -m pip install ./algoagent-toolkit
python -m algoagent_toolkit
```

The demo retrieves shipping information and evaluates two return requests
using fictional data. See the [developer guide](algoagent-toolkit/README.md)
for custom tools, evaluation, and local data handling.

## Algorithms included

| Algorithm | What it does in the SDK |
| --- | --- |
| Multinomial naïve Bayes with Laplace smoothing | Learns intents from labeled requests and ranks possible intents for a new message. |
| Normalized phrase matching | Counts distinct configured phrases and abstains when labels tie. |
| BM25 | Ranks documents, passages, and sentences by relevance to a query. |
| Reciprocal Rank Fusion (RRF) | Combines multiple ranked search results into a single list. |
| Greedy maximal marginal relevance (MMR) with Jaccard similarity | Selects relevant passages while reducing repetition. |
| Query-term coverage | Checks how many distinct query terms a source sentence covers before returning it as a cited excerpt. |
| Term-frequency scoring | Extracts keywords and selects original sentences for extractive summaries. |
| Topological sorting | Places workflow prerequisites before the steps that depend on them. |
| Uniform-cost search | Finds a lowest-cost sequence of actions that achieves a defined goal. |
| Priority-based rule evaluation | Applies rules and exceptions and abstains when equally ranked rules disagree. |
| Exact matching and `SequenceMatcher` similarity | Matches normalized records and suggests approximate matches for review. |
| Grouped aggregation and tolerance-based reconciliation | Compares expected and actual totals, including split transactions. |
| Interquartile range (IQR) outlier detection | Flags unusually high or low numeric values. |

### Inventory algorithms

- **Demand and stock coverage.** Estimate average daily sales from trailing 30-day sales, project demand at a constant rate, estimate days of stock coverage, and flag stockout candidates.
- **Replenishment.** Calculate reorder points from lead-time demand and safety stock, and suggest quantities for a target coverage period.
- **Inventory analysis.** Classify SKUs with ABC analysis based on cost throughput, identify dead stock and slow movers, and calculate on-hand value from stock quantity and unit cost.

See the [capabilities and use cases guide](SDK_CAPABILITIES.md) for examples of what you can build with these algorithms.

## Run the combined demo locally

From the repository root, use an active virtual environment and run:

```powershell
python -m pip install -r requirements.txt
python -m streamlit run algoagent-demo/app.py
```

Keep `DATABASE_URL` and `ALLOW_STOCK_WRITES` unset and use a checkout without
`algoagent-demo/.env` to preview the public sample mode. A local `.env` file
can enable the separate PostgreSQL example. Deploy from a clean source tree.

## Deploy the inventory example

1. After choosing the project license, create a GitHub repository and push the
   source. The root `requirements.txt` installs both local packages for the demo.
   Keep `.env`, credentials, and real inventory data out of the repository.
2. In Streamlit Community Cloud, choose **Create app** and enter the repository,
   branch, and entrypoint `algoagent-demo/app.py`. Leave database and write
   settings unset for the public sample demo.
3. Open the generated `streamlit.app` URL. Check the inventory table, enter
   `Show stockouts within 7 days`, and open **Toolkit example · Reorder decision**.
   Share that URL with people who want to try the application in a browser.

[Streamlit deployment guide](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/deploy)

## Publish the standalone toolkit

1. Choose a license and include it with the toolkit. Confirm the distribution
   name on PyPI and update `algoagent-toolkit/pyproject.toml` if needed. Python
   imports can keep the name `algoagent_toolkit` even if the distribution name changes.
2. From `algoagent-toolkit/`, create and check both distributions:

   ```powershell
   python -m pip install build twine
   python -m build
   python -m twine check dist/*
   ```

3. Rehearse with TestPyPI, using its own account credentials or Trusted Publisher:

   ```powershell
   python -m twine upload --repository testpypi dist/*
   python -m pip install --index-url https://test.pypi.org/simple/ --no-deps algoagent-toolkit==0.2.0
   python -c "from algoagent_toolkit import Policy, BM25Index; print('import OK')"
   ```

   Install into a clean virtual environment for the smoke test. Use the actual
   distribution name and version if either changed.
4. Publish the checked artifacts to production PyPI with `python -m twine upload
   dist/*`, or configure Trusted Publishing for GitHub Actions. Keep only the
   intended release artifacts in `dist/` when uploading. After publication,
   users can run `python -m pip install algoagent-toolkit` and follow the SDK examples.

[Python packaging guide](https://packaging.python.org/en/latest/tutorials/packaging-projects/) ·
[Trusted Publishing guide](https://packaging.python.org/en/latest/guides/publishing-package-distribution-releases-using-github-actions-ci-cd-workflows/)

## Public release summary

See [PUBLIC_RELEASE.md](PUBLIC_RELEASE.md) for the two deliverables, release checklist, and current verification status.
