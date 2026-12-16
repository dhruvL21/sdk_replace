# AlgoAgent public release

AlgoAgent has two separate deliverables. The Streamlit inventory app is a browser demo. The general-purpose toolkit is an installable Python package for RAG applications, agents, and backend workflows.

| Deliverable | Public destination | How users access it |
| --- | --- | --- |
| [Inventory demo](algoagent-demo/README.md) | Streamlit Community Cloud | Open the app URL and try the sample inventory and reorder decision. |
| [AlgoAgent Toolkit](algoagent-toolkit/README.md) | GitHub and PyPI | After publication, run `python -m pip install algoagent-toolkit` and import `algoagent_toolkit`. |

## Toolkit scope

Version 0.2.0 includes typed tool calls, multi-turn input forms, local session memory, text extraction and masking, retrieval with source offsets, extractive summaries, policy decisions, workflow planning, and data reconciliation. The [SDK guide](algoagent-toolkit/README.md) includes runnable examples and describes the privacy boundaries. The inventory demo shows which rule produced a reorder recommendation.

Run `python -m algoagent_toolkit` after installation to try the offline support example. The toolkit exports tool input schemas for integrations. A transport adapter for MCP remains a future extension.

## Release checklist

1. Choose a license and push the source to a public GitHub repository. Keep local environment files, credentials, and real inventory data out of the repository.
2. Deploy `algoagent-demo/app.py` to Streamlit Community Cloud. Leave database and write settings unset to serve the read-only sample inventory. Share the generated app URL. [Streamlit deployment guide](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/deploy)
3. Confirm the distribution name, build the wheel and source distribution, and test a clean install from TestPyPI. Publish the checked artifacts to production PyPI, then verify the public install command. [Python packaging guide](https://packaging.python.org/en/latest/tutorials/packaging-projects/)

## Status

The toolkit is available from source and local package builds. Public deployment and PyPI publication are pending.

See the [root README](README.md) for the exact build, installation, deployment, and publishing commands.
