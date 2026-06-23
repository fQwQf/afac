from __future__ import annotations

from enum import Enum
from pathlib import Path

from pydantic import BaseModel, Field


class AnswerFormat(str, Enum):
    MCQ = "mcq"
    MULTI = "multi"
    TF = "tf"


class Stage(str, Enum):
    PARSE = "parse"
    SELECT_DOCS = "select_docs"
    RETRIEVE = "retrieve"
    EVALUATE = "evaluate"
    COMPRESS = "compress"
    REASON = "reason"
    VERIFY = "verify"
    FINALIZE = "finalize"


class Entity(BaseModel):
    text: str
    label: str
    start: int
    end: int


class Paragraph(BaseModel):
    pid: str
    text: str
    section_path: list[str] = Field(default_factory=list)
    page: int | None = None
    line_start: int | None = None
    line_end: int | None = None
    entities: list[Entity] = Field(default_factory=list)
    is_table: bool = False
    is_clause_start: bool = False
    clause_number: str | None = None
    nearby_tables: list[str] = Field(default_factory=list)


class Table(BaseModel):
    tid: str
    caption: str = ""
    headers: list[str] = Field(default_factory=list)
    rows: list[list[str]] = Field(default_factory=list)
    page: int | None = None
    section_path: list[str] = Field(default_factory=list)
    source_paragraphs: list[str] = Field(default_factory=list)


class SectionNode(BaseModel):
    title: str
    level: int
    paragraph_ids: list[str] = Field(default_factory=list)
    children: list[SectionNode] = Field(default_factory=list)


class Document(BaseModel):
    doc_id: str
    domain: str
    title: str = ""
    source_path: Path | str
    paragraphs: list[Paragraph] = Field(default_factory=list)
    tables: list[Table] = Field(default_factory=list)
    section_tree: SectionNode | None = None


class Question(BaseModel):
    qid: str
    domain: str
    split: str
    question_text: str
    options: dict[str, str]
    answer_format: AnswerFormat
    type: str
    doc_ids: list[str] | None = None

    @property
    def all_text(self) -> str:
        opts = "\n".join(f"{k}. {v}" for k, v in self.options.items())
        return f"{self.question_text}\n{opts}"


class Evidence(BaseModel):
    doc_id: str
    pid: str
    quoted_clause: str
    section_path: str = ""
    lexical_score: float = 0.0
    qwen_score: float | None = None
    reasoning: str = ""


class TokenUsage(BaseModel):
    prompt_tokens: int = 0
    completion_tokens: int = 0

    @property
    def total(self) -> int:
        return self.prompt_tokens + self.completion_tokens


class AgentState(BaseModel):
    question: Question
    stage: Stage = Stage.PARSE
    candidate_docs: list[str] = Field(default_factory=list)
    evidence_pool: list[Evidence] = Field(default_factory=list)
    working_memory: dict = Field(default_factory=dict)
    compressed_context: str = ""
    raw_answer: str = ""
    normalized_answer: str = ""
    confidence: float = 0.0
    usage: TokenUsage = Field(default_factory=TokenUsage)
    retries: int = 0


class SubmissionRow(BaseModel):
    qid: str
    answer: str
    prompt_tokens: int
    completion_tokens: int
    total_tokens: int


class EvidenceRecord(BaseModel):
    qid: str
    answer: str
    evidence_retrieval: list[dict]
