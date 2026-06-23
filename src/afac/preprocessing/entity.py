from __future__ import annotations

import re
from typing import ClassVar

from afac.models import Document, Entity


class EntityExtractor:
    AMOUNT_RE: ClassVar[re.Pattern] = re.compile(
        r"\d{1,3}(?:,\d{3})*\.?\d*\s*(?:亿元|万元|千元|元|万美元|万美元|USD|CNY|美元)"
    )
    RATIO_RE: ClassVar[re.Pattern] = re.compile(
        r"\d{1,3}(?:\.\d+)?\s*%|百分之[一二三四五六七八九十百千万零]+"
    )
    DATE_RE: ClassVar[re.Pattern] = re.compile(
        r"\d{4}年\d{1,2}月\d{1,2}日|\d{4}年\d{1,2}月|\d{4}年"
    )
    CLAUSE_RE: ClassVar[re.Pattern] = re.compile(
        r"第[一二三四五六七八九十百千万零\d]+[条款项]"
    )
    LAW_RE: ClassVar[re.Pattern] = re.compile(r"《[^《》]+》")
    COMPANY_RE: ClassVar[re.Pattern] = re.compile(
        r"(?:比亚迪|宁德时代|中国移动|招商银行|中国建筑|美的集团)"
    )

    def extract(self, doc: Document) -> Document:
        for para in doc.paragraphs:
            para.entities = self._extract_from_text(para.text)
        for table in doc.tables:
            text = table.caption + " " + " ".join(
                " ".join(row) for row in ([table.headers] + table.rows)
            )
            table_entities = self._extract_from_text(text)
            for pid in table.source_paragraphs:
                for p in doc.paragraphs:
                    if p.pid == pid:
                        p.entities.extend(table_entities)
        return doc

    def _extract_from_text(self, text: str) -> list[Entity]:
        entities: list[Entity] = []
        seen: set[tuple[int, int]] = set()

        for label, pattern in [
            ("amount", self.AMOUNT_RE),
            ("ratio", self.RATIO_RE),
            ("date", self.DATE_RE),
            ("clause", self.CLAUSE_RE),
            ("law", self.LAW_RE),
            ("company", self.COMPANY_RE),
        ]:
            for match in pattern.finditer(text):
                key = (match.start(), match.end())
                if key in seen:
                    continue
                seen.add(key)
                entities.append(
                    Entity(
                        text=match.group(0),
                        label=label,
                        start=match.start(),
                        end=match.end(),
                    )
                )

        entities.sort(key=lambda e: e.start)
        return entities
