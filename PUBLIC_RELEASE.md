# AlgoAgent public release

AlgoAgent has two separate deliverables. The Streamlit inventory app is a browser demo. The general-purpose toolkit is an installable Python package for RAG applications, agents, and backend workflows.

| Deliverable | Public destination | How users access it |
| --- | --- | --- |
| [Inventory demo](algoagent-demo/README.md) | Streamlit Community Cloud | Open the app URL and try the sample inventory and reorder decision. |
| [AlgoAgent Toolkit](algoagent-toolkit/README.md) | GitHub and PyPI | After publication, run `python -m pip install algoagent-toolkit` and import `algoagent_toolkit`. |

## Toolkit scope

The toolkit includes lexical retrieval, rank fusion, source-labeled context, rule routing, evidence-backed policy decisions, evaluation against labeled cases, record matching, and dependency-ordered workflow previews. The inventory demo uses the toolkit to show which rule produced a reorder recommendation. The SDK guide includes a refund policy example that developers can adapt to other workflows.

Document chunking with source offsets, typed tool contracts, and an MCP adapter remain on the roadmap.

## Release checklist

1. Choose a license and push the source to a public GitHub repository. Keep local environment files, credentials, and real inventory data out of the repository.
2. Deploy `algoagent-demo/app.py` to Streamlit Community Cloud. Leave database and write settings unset to serve the read-only sample inventory. Share the generated app URL. [Streamlit deployment guide](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/deploy)
3. Confirm the distribution name, build the wheel and source distribution, and test a clean install from TestPyPI. Publish the checked artifacts to production PyPI, then verify the public install command. [Python packaging guide](https://packaging.python.org/en/latest/tutorials/packaging-projects/)

## Status

Both packages built successfully, all 25 tests passed, and the packaged demo's reorder panel and chat were verified with sample data. Public deployment and PyPI publication are pending.

See the [root README](README.md) for the exact build, installation, deployment, and publishing commands.
