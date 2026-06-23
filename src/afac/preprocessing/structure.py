from __future__ import annotations

import re
from typing import ClassVar

from afac.models import Document, Paragraph, SectionNode, Table


class StructureExtractor:
    CHAPTER_RE: ClassVar[re.Pattern] = re.compile(
        r"^(第[一二三四五六七八九十百千万零\d]+[章节篇])\s*[、.．]?\s*(.*)$"
    )
    SECTION_RE: ClassVar[re.Pattern] = re.compile(
        r"^(第[一二三四五六七八九十百千万零\d]+节)\s*[、.．]?\s*(.*)$"
    )
    CLAUSE_RE: ClassVar[re.Pattern] = re.compile(
        r"^(第[一二三四五六七八九十百千万零\d]+条)\s*[、.．]?\s*(.*)$"
    )

    def extract(self, doc: Document) -> Document:
        root, para_to_path = self._build_section_tree(doc.paragraphs, doc.doc_id)
        doc.section_tree = root
        for para in doc.paragraphs:
            path = para_to_path.get(para.pid, [])
            para.section_path = [node.title for node in path]
            self._mark_clause(para)

        doc.tables = self._attach_tables_to_sections(doc.tables, doc.paragraphs)
        return doc

    def _build_section_tree(
        self, paragraphs: list[Paragraph], doc_id: str
    ) -> tuple[SectionNode, dict[str, list[SectionNode]]]:
        root = SectionNode(title=doc_id, level=0)
        stack: list[SectionNode] = [root]
        para_to_path: dict[str, list[SectionNode]] = {}

        for para in paragraphs:
            level, title = self._detect_section_level(para.text)
            if level > 0:
                node = SectionNode(title=title, level=level)
                while stack and stack[-1].level >= level:
                    stack.pop()
                if stack:
                    stack[-1].children.append(node)
                stack.append(node)
                para.is_clause_start = level >= 3

            current_path = stack.copy()
            para_to_path[para.pid] = current_path
            if current_path:
                current_path[-1].paragraph_ids.append(para.pid)

        return root, para_to_path

    def _detect_section_level(self, text: str) -> tuple[int, str]:
        stripped = text.strip()
        if (m := self.CLAUSE_RE.match(stripped)):
            return 3, stripped
        if (m := self.SECTION_RE.match(stripped)):
            return 2, stripped
        if (m := self.CHAPTER_RE.match(stripped)):
            return 1, stripped
        return 0, ""

    def _mark_clause(self, para: Paragraph) -> None:
        text = para.text.strip()
        if (m := self.CLAUSE_RE.match(text)):
            para.clause_number = m.group(1)
            para.is_clause_start = True
        elif (m := self.CHAPTER_RE.match(text)) or (m := self.SECTION_RE.match(text)):
            para.clause_number = m.group(1)
            para.is_clause_start = True

    def _attach_tables_to_sections(
        self, tables: list[Table], paragraphs: list[Paragraph]
    ) -> list[Table]:
        for table in tables:
            best_para = next(
                (p for p in paragraphs if p.pid in table.source_paragraphs),
                None,
            )
            if best_para:
                table.section_path = best_para.section_path.copy()
        return tables
