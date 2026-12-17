# Document Q&A

Run the following commands from the repository root with your Python environment active.

```powershell
python -m pip install -r document-qa/requirements.txt
python -m streamlit run document-qa/app.py
```

Upload a UTF-8 text file, Markdown file or PDF containing selectable text. Ask a question using terms from the document. For example, if it contains “The submission deadline is Friday,” ask “When is the submission deadline?”

Ask for an overview, audience, definition, procedure, feature status or specific fact. The app uses document structure and sentence templates for recognized questions, with SDK BM25 retrieval for other lookups. Open **View source** to see the original text, its location and the page for PDFs. Scanned pages require a text layer. Uploaded content and indexes are processed in memory on the Streamlit server. The app uses no LLM, embedding service or API key.
