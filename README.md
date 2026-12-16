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
