"""Streamlit interface for the local AlgoAgent extractive question answerer."""

import hashlib
import re
from io import BytesIO
from pathlib import Path

import streamlit as st
from pypdf import PdfReader
from pypdf.errors import PdfReadError

from algoagent_toolkit import BM25Index, Document, QuestionAnswerer
from algoagent_toolkit.knowledge import Passage
from answer_writer import AnswerWriter, clean


def wants_overview(question: str) -> bool:
    words = " ".join(re.findall(r"[\w']+", question.casefold().replace("’", "'")))
    words = re.sub(r"^(?:(?:hey|so|please|can you|could you|basically) )+", "", words)
    words = re.sub(r"\b(?:all|basically|actually)\s+", "", words)
    subject = r"(?:(?:this|the|my|uploaded) )*(?:document|doc|file|guide|report|text|pdf|project)"
    return bool(re.fullmatch(
        rf"(?:(?:tell me )?about {subject}|(?:what is|what's|whats) (?:{subject}|this thing|this|it) about|"
        rf"what does (?:it|this|this thing|{subject}) do|(?:give me )?the gist|"
        rf"(?:summari[sz]e|describe|explain)(?: (?:{subject}|this|it))?|"
        rf"(?:give me (?:a |an )?)?(?:summary|overview|main points|key takeaways)(?: of {subject})?)",
        words,
    ))


_FILLER = set("a an the i me we you my our it its this that is are was be been do does did "
              "can could would should really actually so hey please tell about how what when "
              "where which who why for to from on of in and with by any use".split())
_FORMS = dict.fromkeys(("store", "stored", "stores", "storage", "keep", "kept"), "storage")
_FORMS.update(dict.fromkeys(("forecast", "forecasts", "forecasting"), "forecast"))
_FORMS.update(dict.fromkeys(("install", "installation", "installing"), "install"))


def search_terms(text):
    text = text.casefold().replace("’", "'")
    text = re.sub(r"\b(who|what|where|how)'s\b", r"\1 is", text)
    text = re.sub(r"\bwho (?:is|are) .{0,45}?\b(?:for|aimed at)\b|\btarget audience\b", "intended users", text)
    return " ".join(_FORMS.get(t, t) for t in re.findall(r"\w+", text) if t not in _FILLER)


class SectionSearch:
    """Rank prose together with the nearest Markdown section titles."""

    def __init__(self, documents):
        self.entries = {}
        self.sections = []
        records = []
        for doc in documents:
            headings = []
            new_section = False
            fence = ""
            for match in re.finditer(r"[^\r\n]+", doc.text):
                line = match.group().strip()
                if line.startswith(("```", "~~~")):
                    marker = line[:3]
                    if not fence or fence == marker:
                        fence = "" if fence else marker
                    continue
                if fence:
                    continue
                header = re.match(r"^(#{1,6})\s+(.+)", line)
                if header:
                    depth = len(header[1])
                    headings = [(d, h) for d, h in headings if d < depth]
                    headings.append((depth, header[2]))
                    new_section = True
                    continue
                if not headings or len(line.split()) < 2 or line.startswith(("---", "| ---")):
                    continue
                title = " / ".join(h for _, h in headings[-2:])
                offset = match.start() + match.group().index(line)
                key = str(len(records))
                passage = Passage(doc.id, offset, offset + len(line), line)
                self.entries[key] = (title, passage)
                if new_section:
                    for _, heading in reversed(headings):
                        terms = set(search_terms(heading).split())
                        self.sections.append((terms, key))
                    new_section = False
                records.append(Document(key, search_terms(title + " " + line)))
        self.index = BM25Index(records)

    def answer(self, question):
        query = search_terms(question)
        if not query:
            return None
        terms = set(query.split())
        # A question answered by a section title needs its opening paragraph.
        # BM25 alone can prefer a short table label farther down the section.
        sections = [(len(words - terms), position, key)
                    for position, (words, key) in enumerate(self.sections)
                    if terms <= words]
        if sections:
            return self.entries[min(sections)[2]]
        hits = self.index.search(query, limit=15, min_matches=len(set(query.split())))
        if not hits:
            return None
        # Prefer a matching question heading and its first answer paragraph.
        def priority(hit):
            title, passage = self.entries[hit.document.id]
            heading = set(search_terms(title.split(" / ")[-1]).split())
            exact = set(query.split()) == heading
            return (exact, -passage.start if exact else hit.score)
        return self.entries[max(hits, key=priority).document.id]


def read_documents(name: str, data: bytes) -> list[Document]:
    if Path(name).suffix.lower() == ".pdf":
        reader = PdfReader(BytesIO(data))
        if reader.is_encrypted:
            raise ValueError("Upload an unlocked copy of the PDF.")
        documents = []
        for number, page in enumerate(reader.pages, start=1):
            text = page.extract_text() or ""
            if text.strip():
                documents.append(Document(f"{name} · page {number}", text))
    else:
        try:
            text = data.decode("utf-8-sig")
        except UnicodeDecodeError as error:
            raise ValueError("Save the text file as UTF-8 and upload it again.") from error
        documents = [Document(name, text)] if text.strip() else []
    if not documents:
        raise ValueError("No readable text found. For a scanned PDF, upload a copy with a text layer.")
    return documents


def main():
    st.set_page_config(page_title="Document Q&A", page_icon="📄")
    st.title("Document Q&A")
    st.write("Ask for an overview or a specific detail from your document.")
    upload = st.file_uploader("Choose a document", type=["txt", "md", "pdf"])
    if upload is None:
        st.session_state.pop("document_index", None)
        return

    data = upload.getvalue()
    identity = (upload.name, hashlib.sha256(data).hexdigest())
    index = st.session_state.get("document_index")
    if index is None or len(index) != 5 or index[0] != identity:
        st.session_state.pop("document_index", None)
        try:
            with st.spinner("Reading document…"):
                documents = read_documents(upload.name, data)
                index = (identity, QuestionAnswerer(documents), documents, SectionSearch(documents), AnswerWriter(documents))
        except (ValueError, PdfReadError, OSError, KeyError, IndexError, NotImplementedError) as error:
            st.error(f"Could not read the document. {error}")
            return
        st.session_state.document_index = index

    with st.form("question"):
        question = st.text_input("Your question", max_chars=1000)
        submitted = st.form_submit_button("Find answer", type="primary")
    if submitted:
        writer = index[4]
        result = writer.overview() if wants_overview(question) else (writer.specialized(question) or writer.feature_status(question))
        if not result and not wants_overview(question):
            section = index[3].answer(question)
            if section:
                title, passage = section
                result = (clean(passage.text), [passage])
            else:
                answer = index[1].answer(question, limit=1)
                if answer.sources:
                    passage = answer.sources[0]
                    result = (clean(passage.text), [passage])
        if result:
            wording, sources = result
            st.subheader("Document overview" if wants_overview(question) else "Answer")
            st.text(wording)
            with st.expander("View source"):
                for passage in sources:
                    st.text(passage.text)
                    st.caption(f"{passage.source_id} ? characters {passage.start + 1}?{passage.end}")
        else:
            st.info("I couldn't find an answer in this document. Try naming the topic or feature you're asking about.")


if __name__ == "__main__":
    main()
