from __future__ import annotations

import hashlib
import re
from pathlib import Path
from typing import Protocol

import fitz

from afac.models import Document, Paragraph, SectionNode, Table


class DocumentParser(Protocol):
    async def parse(self, source_path: Path, doc_id: str, domain: str) -> Document: ...
    def supports(self, source_path: Path) -> bool: ...


class MinerUParser:
    async def parse(self, source_path: Path, doc_id: str, domain: str) -> Document:
        raise NotImplementedError

    def supports(self, source_path: Path) -> bool:
        return source_path.suffix.lower() == ".pdf"


class PyMuPDFParser:
    TABLE_KEYWORDS = {"表", "table", "附表", "明细表", "对照表"}

    async def parse(self, source_path: Path, doc_id: str, domain: str) -> Document:
        doc = fitz.open(str(source_path))
        paragraphs: list[Paragraph] = []
        tables: list[Table] = []

        for page_idx in range(len(doc)):
            page = doc.load_page(page_idx)
            page_num = page_idx + 1

            text_blocks = page.get_text("blocks")
            text_blocks.sort(key=lambda b: (b[1], b[0]))

            for block_idx, block in enumerate(text_blocks):
                text = block[4].strip()
                if not text or self._is_noise(text):
                    continue

                pid = f"{doc_id}_p{page_num}_b{block_idx}"
                paragraphs.append(
                    Paragraph(
                        pid=pid,
                        text=text,
                        page=page_num,
                    )
                )

            for tab_idx, table in enumerate(page.find_tables()):
                tid = f"{doc_id}_p{page_num}_t{tab_idx}"
                rows = table.extract()
                if not rows:
                    continue

                caption = self._extract_table_caption(paragraphs, page_num)
                headers = [str(h) if h is not None else "" for h in (rows[0] if rows else [])]
                data_rows = [
                    [str(c) if c is not None else "" for c in row]
                    for row in (rows[1:] if len(rows) > 1 else [])
                ]
                tables.append(
                    Table(
                        tid=tid,
                        caption=caption,
                        headers=headers,
                        rows=data_rows,
                        page=page_num,
                    )
                )

        self._attach_tables_to_paragraphs(paragraphs, tables)
        title = self._extract_title(doc, paragraphs)

        return Document(
            doc_id=doc_id,
            domain=domain,
            title=title,
            source_path=source_path,
            paragraphs=paragraphs,
            tables=tables,
        )

    def supports(self, source_path: Path) -> bool:
        return source_path.suffix.lower() in {".pdf", ".PDF"}

    def _is_noise(self, text: str) -> bool:
        if len(text) < 3:
            return True
        if re.fullmatch(r"\d+", text):
            return True
        if text.count("\n") > len(text) * 0.5:
            return True
        return False

    def _extract_title(self, doc: fitz.Document, paragraphs: list[Paragraph]) -> str:
        metadata = doc.metadata or {}
        title = metadata.get("title", "")
        if title:
            return title
        if paragraphs:
            first = paragraphs[0].text.strip()
            if len(first) < 200 and "\n" not in first:
                return first
        return ""

    def _extract_table_caption(self, paragraphs: list[Paragraph], page_num: int) -> str:
        candidates = [
            p for p in paragraphs
            if p.page == page_num and any(kw in p.text for kw in self.TABLE_KEYWORDS)
        ]
        if candidates:
            return candidates[-1].text.strip()
        return ""

    def _attach_tables_to_paragraphs(
        self, paragraphs: list[Paragraph], tables: list[Table]
    ) -> None:
        for table in tables:
            nearby = [p.pid for p in paragraphs if p.page == table.page][:10]
            table.source_paragraphs = nearby
            for para in paragraphs:
                if para.page == table.page:
                    para.nearby_tables.append(table.tid)


class TxtParser:
    async def parse(self, source_path: Path, doc_id: str, domain: str) -> Document:
        raw = source_path.read_bytes()
        text = raw.decode("utf-8-sig", errors="replace")
        lines = text.splitlines()
        paragraphs: list[Paragraph] = []

        buffer_lines: list[str] = []
        start_line = 0
        buffer_len = 0

        def flush(end_line: int) -> Paragraph | None:
            nonlocal buffer_lines, start_line, buffer_len
            if not buffer_lines:
                return None
            content = "\n".join(buffer_lines).strip()
            buffer_lines = []
            buffer_len = 0
            if not content:
                return None
            pid = f"{doc_id}_l{start_line}"
            return Paragraph(
                pid=pid,
                text=content,
                line_start=start_line,
                line_end=end_line,
            )

        for line_idx, raw_line in enumerate(lines):
            line = raw_line.strip()
            if not line:
                para = flush(line_idx)
                if para:
                    paragraphs.append(para)
                    start_line = line_idx + 1
                continue

            is_clause_start = bool(
                re.match(r"^(第[一二三四五六七八九十百千万零\d]+[章节条款])\s*[、.．]?", line)
            )

            if is_clause_start and buffer_lines:
                para = flush(line_idx)
                if para:
                    paragraphs.append(para)
                start_line = line_idx

            buffer_lines.append(line)
            buffer_len += len(line)

            if buffer_len > 500 or line_idx == len(lines) - 1:
                para = flush(line_idx)
                if para:
                    paragraphs.append(para)
                start_line = line_idx + 1

        return Document(
            doc_id=doc_id,
            domain=domain,
            title=source_path.stem,
            source_path=source_path,
            paragraphs=paragraphs,
            tables=[],
        )

    def supports(self, source_path: Path) -> bool:
        return source_path.suffix.lower() == ".txt"


class HtmlParser:
    async def parse(self, source_path: Path, doc_id: str, domain: str) -> Document:
        from bs4 import BeautifulSoup

        html = source_path.read_text(encoding="utf-8")
        soup = BeautifulSoup(html, "lxml")
        paragraphs: list[Paragraph] = []

        for tag in soup.find_all(["p", "div", "h1", "h2", "h3", "h4", "h5", "h6"]):
            text = tag.get_text(strip=True)
            if not text or len(text) < 2:
                continue
            pid = f"{doc_id}_{self._tag_hash(tag)}"
            paragraphs.append(
                Paragraph(
                    pid=pid,
                    text=text,
                    line_start=tag.sourceline if tag.sourceline else None,
                )
            )

        return Document(
            doc_id=doc_id,
            domain=domain,
            title=soup.title.get_text(strip=True) if soup.title else source_path.stem,
            source_path=source_path,
            paragraphs=paragraphs,
            tables=[],
        )

    def supports(self, source_path: Path) -> bool:
        return source_path.suffix.lower() in {".html", ".htm"}

    def _tag_hash(self, tag) -> str:
        raw = f"{tag.name}_{tag.sourceline}_{tag.sourcepos}"
        return hashlib.md5(raw.encode("utf-8")).hexdigest()[:12]


class CompositeParser:
    def __init__(self) -> None:
        self.parsers: list[DocumentParser] = [
            TxtParser(),
            HtmlParser(),
            PyMuPDFParser(),
        ]

    async def parse(self, source_path: Path, doc_id: str, domain: str) -> Document:
        for parser in self.parsers:
            if parser.supports(source_path):
                return await parser.parse(source_path, doc_id, domain)
        raise ValueError(f"No parser supports {source_path}")

    def supports(self, source_path: Path) -> bool:
        return any(parser.supports(source_path) for parser in self.parsers)
