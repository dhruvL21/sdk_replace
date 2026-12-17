"""Source-backed answer patterns for structured and plain-text documents."""

import re
from dataclasses import dataclass

from algoagent_toolkit import render
from algoagent_toolkit.knowledge import Passage


def clean(text):
    text = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", text)
    return " ".join(text.replace("**", "").replace("`", "").split())


@dataclass
class Block:
    kind: str
    heading: str
    depth: int
    source: Passage

    @property
    def text(self):
        return clean(self.source.text)


def parse(doc):
    headings = []
    pending = []
    fence = ""
    front = re.match(r"\A---\s*?\r?\n.*?\r?\n---[ \t]*(?:\r?\n|$)", doc.text, re.S)

    def block(kind, start, end):
        heading = headings[-1][1] if headings else ""
        return Block(kind, heading, headings[-1][0] if headings else 0,
                     Passage(doc.id, start, end, doc.text[start:end]))

    for m in re.compile(r"[^\r\n]*\r?\n|[^\r\n]+$").finditer(doc.text, front.end() if front else 0):
        raw = m.group().rstrip("\r\n")
        line = raw.strip()
        start = m.start() + len(raw) - len(raw.lstrip())
        end = start + len(line)
        marker = line[:3]
        if fence:
            if marker == fence:
                fence = ""
            continue
        heading = re.match(r"^(#{1,6})\s+(.+)", line)
        kind = "prose"
        if marker in ("~~~", "```"):
            fence = marker
            kind = "skip"
        elif heading:
            kind = "heading"
        elif not line or re.fullmatch(r"[-:|\s]+", line):
            kind = "skip"
        elif line.startswith("|") or re.search(r"\S[ \t]{2,}\S", line):
            kind = "row"
        elif re.match(r"^(?:\d+[.)]|[-*])\s", line):
            kind = "step"
        if pending and kind != "prose":
            yield block("prose", pending[0], pending[-1])
            pending.clear()
        if heading:
            depth = len(heading[1])
            headings = [(d,h) for d,h in headings if d < depth]
            headings.append((depth, heading[2]))
        if kind == "prose":
            pending.extend((start, end))
        elif kind != "skip":
            yield block(kind, start, end)
    if pending:
        yield block("prose", pending[0], pending[-1])


def terms(text):
    return set(re.findall(r"\w+", text.lower())) - {"the", "a", "an", "of", "to", "and", "is"}


class AnswerWriter:
    def __init__(self, docs):
        self.blocks = [b for doc in docs for b in parse(doc)]

    def overview(self):
        heads = [b for b in self.blocks if b.kind == "heading"]
        title = heads[0] if heads else None
        subject = title.heading if title else ""
        prose = [b for b in self.blocks if b.kind == "prose" and len(b.text.split()) >= 5
                 and not re.match(r"^.{1,45}:", b.text) and not b.text.endswith(":")]
        # Prefer an explicit description of the document's subject.
        candidates = []
        for b in prose:
            definition = re.match(r"^(.{2,65}?) (?:is|provides|helps|describes|explains)\b", b.text, re.I)
            if definition and (terms(definition[1]) - {"guide", "document", "report"}) & terms(subject):
                candidates.append(b)
        primary = next(iter(candidates), None)
        if not primary:
            primary = next((b for b in prose if not title or b.heading == subject or
                            re.search(r"^(?:\d+\.\s*)?(introduction|abstract|purpose|overview)$", b.heading, re.I)), None)
        if primary:
            sentences = re.split(r"(?<=[.!?])\s+", primary.text)
            return " ".join(sentences[:3]), [primary.source]
        topics = [b for b in heads[1:] if b.depth == title.depth + 1][:4] if title else []
        if topics:
            labels = [re.sub(r"^\d+[.)]\s*", "", b.heading) for b in topics]
            return render("{title} covers {topics}.", {"title": subject, "topics": ", ".join(labels)}), [b.source for b in [title, *topics]]
        if title:
            return f'The document is titled “{subject}”.', [title.source]
        return None

    def feature_status(self, question):
        q = clean(question).casefold().strip(" ?!.")
        match = re.fullmatch(
            r"(?:does (?:it|this|the \w+) (?:support|integrate with)|can (?:it|this) connect to) (.+)"
            r"|is (.+?) (?:actually |really )?(?:connected|available|enabled|supported)", q)
        if not match:
            return None
        feature = match[1] or match[2]
        mentions = []
        for i, block in enumerate(self.blocks):
            if not terms(feature) <= terms(block.text):
                continue
            mentions.append(block)
            if block.kind == "heading" and i + 1 < len(self.blocks):
                following = self.blocks[i + 1]
                if following.kind == "prose" and re.match(r"(?:Yes|No)[., ]", following.text, re.I):
                    return following.text, [block.source, following.source]
                status = re.search(r":\s*(simulated|partial prototype|planned|payment prototype|implemented)\s*$", block.heading, re.I)
                if status:
                    label = block.heading.split(":")[0]
                    return f'The document lists {label} as “{status[1]}”.', [block.source]
            if block.kind == "prose" and re.search(
                rf"(?:\b{re.escape(feature)}\s+is\s+(?:not\s+)?(?:supported|available|enabled|planned|simulated)|"
                rf"\b(?:supports?|does not support)\s+{re.escape(feature)}\b)", block.text, re.I):
                return block.text, [block.source]
        if mentions:
            return f'The document mentions {feature}, but its support status is unclear.', [mentions[0].source]
        return None

    def specialized(self, question):
        q = clean(question).casefold().replace("’", "'").strip(" ?!./")
        if re.search(r"who.*(?:for|users|use|audience)|(?:intended|target) (?:users|audience)", q):
            for b in self.blocks:
                m = re.match(r"^(?:module users|target audience|intended users|audience):\s*(.+)", b.text, re.I)
                if m:
                    users = m[1].rstrip(".").split(", ")
                    names = ", ".join(users[:-1]) + " and " + users[-1] if len(users) > 1 else users[0]
                    return render("The intended users are {users}.", {"users": names}), [b.source]
        definition = re.fullmatch(r"(?:what does (.+?) mean|(?:what is|what's|define|explain) (.+))", q)
        if definition:
            term = definition[1] or definition[2]
            for b in self.blocks:
                if b.kind != "row":
                    continue
                cells = re.split(r"\s*\|\s*|[ \t]{2,}", b.source.text.strip(" |"))
                if len(cells) == 2 and clean(cells[0]).casefold() == term:
                    meaning = clean(cells[1])
                    if meaning[:2].istitle() and not meaning.split()[0].isupper():
                        meaning = meaning[:1].lower() + meaning[1:]
                    return render("{term} means {meaning}.", {"term": clean(cells[0]), "meaning": meaning.rstrip(".")}), [b.source]
        if re.search(r"\bhow (?:do|can|to|should)|\bsteps\b", q):
            def roots(s):
                return {re.sub(r"(?:ing|e)$", "", t) for t in terms(s) - {"how","do","can","i","we","should","steps","for","this"}}
            wanted = roots(q)
            for i,b in enumerate(self.blocks):
                if wanted and b.kind == "heading" and wanted <= roots(b.heading):
                    steps = []
                    for item in self.blocks[i+1:]:
                        if item.kind == "step":
                            steps.append(item)
                        elif steps or item.kind == "heading":
                            break
                    if steps:
                        return "\n\n".join(s.text for s in steps), [s.source for s in steps]
        return None
