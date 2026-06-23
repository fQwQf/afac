from __future__ import annotations

import json
import pickle
from pathlib import Path

import jieba
from rank_bm25 import BM25Okapi

from afac.models import Document


class DomainIndex:
    def __init__(self, domain: str) -> None:
        self.domain = domain
        self.paragraphs: list[dict] = []
        self.doc_ids: set[str] = set()
        self.bm25: BM25Okapi | None = None
        self.keyword_index: dict[str, list[int]] = {}
        self.entity_index: dict[str, dict[str, list[int]]] = {}
        self.clause_index: dict[str, list[int]] = {}
        self.section_index: dict[str, list[int]] = {}

    def add_document(self, doc: Document) -> None:
        self.doc_ids.add(doc.doc_id)
        for table in doc.tables:
            table_text = self._table_text(table)
            base_idx = len(self.paragraphs)
            self.paragraphs.append({
                "doc_id": doc.doc_id,
                "pid": table.tid,
                "text": table_text,
                "page": table.page,
                "section_path": table.section_path,
                "is_table": True,
            })
            self._index_text(base_idx, table_text)

        for para in doc.paragraphs:
            base_idx = len(self.paragraphs)
            self.paragraphs.append({
                "doc_id": doc.doc_id,
                "pid": para.pid,
                "text": para.text,
                "page": para.page,
                "line_start": para.line_start,
                "line_end": para.line_end,
                "section_path": para.section_path,
                "clause_number": para.clause_number,
                "is_table": False,
            })
            self._index_text(base_idx, para.text)
            for ent in para.entities:
                self.entity_index.setdefault(ent.label, {}).setdefault(
                    ent.text, []
                ).append(base_idx)
            if para.clause_number:
                self.clause_index.setdefault(para.clause_number, []).append(base_idx)
            if para.section_path:
                last_section = para.section_path[-1]
                self.section_index.setdefault(last_section, []).append(base_idx)

    def build(self) -> None:
        tokenized = [self._tokenize(p["text"]) for p in self.paragraphs]
        self.bm25 = BM25Okapi(tokenized)

    def save(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "wb") as f:
            pickle.dump({
                "domain": self.domain,
                "paragraphs": self.paragraphs,
                "doc_ids": list(self.doc_ids),
                "bm25": self.bm25,
                "keyword_index": self.keyword_index,
                "entity_index": self.entity_index,
                "clause_index": self.clause_index,
                "section_index": self.section_index,
            }, f)

    def load(self, path: Path) -> "DomainIndex":
        with open(path, "rb") as f:
            data = pickle.load(f)
        self.domain = data["domain"]
        self.paragraphs = data["paragraphs"]
        self.doc_ids = set(data["doc_ids"])
        self.bm25 = data["bm25"]
        self.keyword_index = data["keyword_index"]
        self.entity_index = data["entity_index"]
        self.clause_index = data["clause_index"]
        self.section_index = data["section_index"]
        return self

    def search_keywords(self, query: str, top_k: int = 20) -> list[tuple[int, float]]:
        if self.bm25 is None:
            return []
        tokenized = self._tokenize(query)
        scores = self.bm25.get_scores(tokenized)
        top = sorted(enumerate(scores), key=lambda x: x[1], reverse=True)[:top_k]
        return [(idx, float(score)) for idx, score in top if score > 0]

    def search_entity(self, label: str, value: str) -> list[int]:
        return self.entity_index.get(label, {}).get(value, [])

    def search_clause(self, clause_number: str) -> list[int]:
        return self.clause_index.get(clause_number, [])

    def search_section(self, section_title: str) -> list[int]:
        return self.section_index.get(section_title, [])

    def get_paragraph(self, idx: int) -> dict:
        return self.paragraphs[idx]

    def _index_text(self, idx: int, text: str) -> None:
        tokens = self._tokenize(text)
        for token in set(tokens):
            self.keyword_index.setdefault(token, []).append(idx)

    def _tokenize(self, text: str) -> list[str]:
        return [t.strip().lower() for t in jieba.lcut(text) if len(t.strip()) > 1]

    def _table_text(self, table) -> str:
        parts = [table.caption]
        if table.headers:
            parts.append(" ".join(str(h) for h in table.headers))
        for row in table.rows:
            parts.append(" ".join(str(c) for c in row))
        return " ".join(parts)


class IndexBuilder:
    def build_all(self, documents: list[Document], output_dir: Path) -> dict[str, DomainIndex]:
        output_dir.mkdir(parents=True, exist_ok=True)
        by_domain: dict[str, list[Document]] = {}
        for doc in documents:
            by_domain.setdefault(doc.domain, []).append(doc)

        result: dict[str, DomainIndex] = {}
        for domain, docs in by_domain.items():
            index = DomainIndex(domain)
            for doc in docs:
                index.add_document(doc)
            index.build()
            index.save(output_dir / f"{domain}.index.pkl")
            result[domain] = index

        doc_meta = {
            doc.doc_id: {
                "domain": doc.domain,
                "title": doc.title,
                "paragraph_count": len(doc.paragraphs),
                "table_count": len(doc.tables),
            }
            for doc in documents
        }
        with open(output_dir / "doc_meta.json", "w", encoding="utf-8") as f:
            json.dump(doc_meta, f, ensure_ascii=False, indent=2)

        return result
