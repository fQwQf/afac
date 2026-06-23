# AFAC 金融长文档问答系统架构设计

> 版本：v1.0
> 目标：A/B 榜统一、Qwen-only 推理、零 embedding 参与正式流程、5M Token 预算内高准确率

---

## 1. 设计哲学

### 1.1 核心原则

| 原则 | 说明 |
|------|------|
| **Offline-Online 分离** | 预处理（PDF 解析、结构化、建索引）完全离线，不计入 Token；在线只调用 Qwen 做推理。 |
| **检索优先，长上下文兜底** | 不轻易全文塞入模型，而是通过分层检索把相关证据段送入推理窗口。 |
| **无 Embedding 正式召回** | 检索层仅使用 BM25、TF-IDF、关键词倒排、规则实体匹配、章节层级等符号化方法。 |
| **Token 预算即资源** | 每个模块都感知剩余预算，支持动态降级与自适应压缩。 |
| **证据可追溯** | 每道题的答案必须附带 doc_id 与原文片段，满足比赛 evidence.json 要求。 |
| **A/B 榜同构** | 同一套 Agent 状态机与推理流程；A 榜走「给定 doc_ids」分支，B 榜走「候选文档召回」分支。 |

### 1.2 架构总览

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                              OFFLINE 预处理层                                │
│  PDF/TXT 解析 → 结构化文本 → 表格还原 → 实体抽取 → 多级索引构建              │
└─────────────────────────────────────────────────────────────────────────────┘
                                      │
                                      ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│                              ONLINE 推理层                                   │
│  Question → DocSelector → ChunkRetriever → EvidencePool → Compressor       │
│       │                                                                         │
│       ▼                                                                         │
│  ReasoningAgent → Verifier → AnswerNormalizer → CSV/Evidence Output          │
└─────────────────────────────────────────────────────────────────────────────┘
                                      │
                                      ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│                              基础设施                                        │
│  Config · TokenAccounting · StateMachine · Cache · Logging · Metrics         │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## 2. 领域模型（Pydantic）

### 2.1 核心数据结构

```python
class Question(BaseModel):
    qid: str
    domain: str            # insurance / regulatory / financial_contracts / financial_reports / research
    split: str             # A / B
    question_text: str
    options: dict[str, str]
    answer_format: str     # mcq / multi / tf
    type: str
    doc_ids: list[str] | None   # A 榜提供；B 榜为 None

class Paragraph(BaseModel):
    pid: str
    text: str
    section_path: list[str]   # 章节层级，如 ["第一章","第一节","第一条"]
    page: int | None
    entities: list[Entity]
    is_table: bool

class Table(BaseModel):
    tid: str
    caption: str
    headers: list[str]
    rows: list[list[str]]
    page: int | None

class Document(BaseModel):
    doc_id: str
    domain: str
    title: str
    source_path: str
    paragraphs: list[Paragraph]
    tables: list[Table]
    section_tree: SectionNode

class Evidence(BaseModel):
    doc_id: str
    pid: str
    quoted_clause: str
    section_path: str
    retrieval_score: float
    qwen_evidence_score: float | None
    reasoning: str

class AgentState(BaseModel):
    question: Question
    stage: Stage             # 状态机当前阶段
    candidate_docs: list[str]
    evidence_pool: list[Evidence]
    working_memory: dict     # 中间结论、数值、日期等
    compressed_context: str
    raw_answer: str
    normalized_answer: str
    confidence: float
    usage: TokenUsage
    retries: int

class TokenUsage(BaseModel):
    prompt_tokens: int
    completion_tokens: int

class SubmissionRow(BaseModel):
    qid: str
    answer: str
    prompt_tokens: int
    completion_tokens: int
    total_tokens: int
```

---

## 3. 离线预处理层

### 3.1 文档解析（DocumentParser）

```
DocumentParser (Protocol)
├── MinerUParser      # 主解析器，效果最好，依赖重
├── PyMuPDFParser     # 轻量 fallback
├── HtmlParser        # 监管法规 html
└── TxtParser         # 监管法规 txt
```

- 输出统一 `Document` 结构。
- 保留标题层级、页码、段落顺序、表格位置。
- 监管法规优先使用已提供的 txt/html，避免 OCR 误差。

### 3.2 结构化抽取（StructureExtractor）

| 抽取项 | 方法 | 用途 |
|--------|------|------|
| 章节树 | 正则匹配「第 X 章/条/节」+ 标题 | 法规、合同条款定位 |
| 条款编号 | 正则 + 层级拼接 | 选项中常引用的「第 X 条」 |
| 表格 | MinerU / Camelot / pdfplumber | 财报指标、保险给付表 |
| 阅读顺序 | MinerU 自带 | 多栏、脚注归位 |

### 3.3 实体抽取（EntityExtractor）

规则驱动的领域实体识别：

- **金额**：`\d+(\.\d+)?\s*(亿元|万元|元|美元|USD|CNY)`
- **比例**：`\d+(\.\d+)?\s*%|百分之[一二三四五六七八九十]+`
- **日期**：`\d{4}年\d{1,2}月\d{1,2}日|自\d{4}年\d{1,2}月\d{1,2}日起施行`
- **法规名**：书名号内文本
- **产品/公司名**：内置词典 + 首字母大写/全称匹配
- **条款号**：章节编号

### 3.4 索引构建（IndexBuilder）

```
IndexBuilder
├── LexicalIndex      # 全文分词 BM25
├── KeywordIndex      # 关键词倒排（含同义词扩展）
├── EntityIndex       # 实体 → 段落 倒排
├── SectionIndex      # 章节标题 → 段落
├── TableIndex        # 表格标题/表头 → 表格
└── DomainIndex       # 以上索引按 domain 聚合
```

- 所有索引均为符号化，不生成向量。
- 支持增量构建与缓存加载。
- 为 B 榜候选文档召回提供基础。

---

## 4. 在线推理层：Agent 状态机

```mermaid
stateDiagram-v2
    [*] --> PARSE: 输入问题
    PARSE --> SELECT_DOCS: 提取关键词/实体
    SELECT_DOCS --> RETRIEVE: A 榜直接给 doc_ids<br/>B 榜召回候选
    RETRIEVE --> EVALUATE: 得到候选段落
    EVALUATE --> COMPRESS: 证据评分
    COMPRESS --> REASON: 上下文压缩
    REASON --> VERIFY: 生成答案
    VERIFY --> FINALIZE: 格式/一致性校验
    VERIFY --> RETRIEVE: 置信度低，扩展检索
    COMPRESS --> RETRIEVE: 证据不足
    FINALIZE --> [*]: 输出 answer + evidence
```

### 4.1 阶段说明

| 阶段 | 负责模块 | 主要动作 | 使用模型 |
|------|----------|----------|----------|
| `PARSE` | `QuestionParser` | 题型识别、关键词提取、实体识别 | 规则 + qwen-plus-lite |
| `SELECT_DOCS` | `DocSelector` | A 榜直接选；B 榜用索引召回 top-K | 索引 + qwen-plus |
| `RETRIEVE` | `ChunkRetriever` | 文档内段落级检索 | 索引 |
| `EVALUATE` | `EvidenceRanker` | 对候选段落做证据评分 | qwen-plus |
| `COMPRESS` | `Compressor` | 按预算压缩证据上下文 | 规则 + qwen-plus |
| `REASON` | `ReasoningAgent` | CoT 推理，逐项判断 | **qwen3.6-plus** |
| `VERIFY` | `VerifierAgent` | 格式校验、一致性检查 | qwen-plus |
| `FINALIZE` | `SubmissionBuilder` | 输出 answer.csv / evidence.json | 规则 |

---

## 5. 检索层设计

### 5.1 文档选择器（DocSelector）

```python
class DocSelector(Protocol):
    async def select(self, question: Question) -> list[str]: ...

class GivenDocSelector(DocSelector):
    """A 榜：直接使用 question.doc_ids。"""

class BlindDocSelector(DocSelector):
    """B 榜：基于索引召回候选文档，再用轻量 Qwen 做二分类筛选。"""
```

**B 榜召回策略**：
1. 从问题中提取所有实体（公司、法规、产品、金额、年份）。
2. 在对应 domain 内用 EntityIndex + KeywordIndex 召回候选 doc_id。
3. 对 top-15 候选，用 qwen-plus 做「该文档是否与问题相关」二分类。
4. 保留正例文档；若不足 3 个，扩展关键词再召回。

### 5.2 段落检索器（ChunkRetriever）

```python
class ChunkRetriever:
    async def retrieve(
        self,
        question: Question,
        doc_ids: list[str],
        top_k: int = 20
    ) -> list[EvidenceCandidate]
```

检索信号融合：

```
score = α·BM25(question, chunk)
      + β·keyword_overlap(question_options, chunk)
      + γ·entity_overlap(question_entities, chunk_entities)
      + δ·section_title_match(question_keywords, section_path)
      + ε·numeric_match(question_numbers, chunk_numbers)
```

- 对法规文档，额外提升「条款号匹配」权重。
- 对财报，额外提升「表格相关」权重。
- 对保险，额外提升「责任/保险金/现金价值」关键词权重。

### 5.3 证据评分器（EvidenceRanker）

对 top-K 段落，使用 qwen-plus 评分：

```
Prompt: 给定问题与选项，判断以下段落是否包含判断各选项真假的直接证据。
输出 JSON: {"A": 0.9, "B": 0.1, "C": 0.0, "D": 0.8, "overall": 0.85}
```

- 评分高的段落进入 `evidence_pool`。
- 每个选项至少保留 1 条证据；没有证据的选项标记为「需扩展检索」。

---

## 6. 记忆流与上下文压缩

### 6.1 记忆分层

| 层级 | 内容 | 生命周期 |
|------|------|----------|
| **长期记忆 L1** | 解析后的 `Document`、索引文件 | 离线持久化 |
| **长期记忆 L2** | 文档级摘要、章节摘要 | 离线/在线按需生成，可缓存 |
| **工作记忆** | 每道题的候选文档、证据池、中间结论 | 题级别，推理结束可丢弃 |
| **上下文窗口** | 最终送入模型的压缩证据文本 | 单次调用 |

### 6.2 压缩策略

```python
class Compressor(Protocol):
    async def compress(
        self,
        question: Question,
        evidence_pool: list[Evidence],
        budget: int
    ) -> str: ...
```

**多级压缩器**（按预算从低到高）：

1. **`MinimalCompressor`**：只保留证据评分 top-N 的段落，拼接原文。
2. **`ExtractiveCompressor`**：从段落中抽取含关键词/数值/条款号的句子。
3. **`HierarchicalCompressor`**：先生成段落级摘要，再合并为上下文。
4. **`BudgetAwareCompressor`**：动态选择压缩器，优先保证每个选项都有证据。

### 6.3 上下文组织格式

```text
【问题】
...

【选项】
A. ...
B. ...
...

【证据】
[doc_id=xxx, section=第一章第一条]
原文：...

[doc_id=yyy, section=第二章第三条]
原文：...

【推理要求】
1. 逐项说明每个选项为真/假的依据。
2. 输出最终答案字母。
```

---

## 7. 推理 Agent 设计

### 7.1 分领域 Prompt 模板

每个 domain 维护独立的 system prompt + few-shot：

- `regulatory_agent.jinja`
- `insurance_agent.jinja`
- `financial_contracts_agent.jinja`
- `financial_reports_agent.jinja`
- `research_agent.jinja`

System prompt 核心约束：

```text
你是金融法律文档问答专家。请严格依据【证据】中的原文作答，禁止依赖常识。
你必须：
1. 对每个选项引用具体原文片段。
2. 先判断每个选项的真假，再给出最终答案。
3. 多选题答案按字母顺序拼接，无分隔符。
4. 单选题/判断题只输出一个大写字母。
```

### 7.2 Few-shot 示例

每个 domain 提供 1~2 个带标准答案与证据链的示例，教会模型输出格式。

### 7.3 推理输出 Schema

```json
{
  "option_analysis": {
    "A": {"verdict": "true", "citation": "doc_id:xxx 第一章第一条", "reasoning": "..."},
    "B": {"verdict": "false", "citation": "doc_id:yyy 第二章第三条", "reasoning": "..."}
  },
  "final_answer": "AC",
  "confidence": 0.92
}
```

---

## 8. 校验与自纠

### 8.1 答案规范化

```python
class AnswerNormalizer:
    def normalize(self, raw: str, fmt: str) -> str:
        # mcq -> 首个字母
        # multi -> 去重排序，如 "BCA" -> "ABC"
        # tf -> 首个字母
```

### 8.2 一致性校验

- 多选题：`final_answer` 中字母必须在 options 中。
- 单选题：只能有一个字母。
- 判断题：只能有 A/B（或题目指定字母）。

### 8.3 Self-Correction

当校验失败或 confidence < threshold 时：

1. 将错误原因反馈给 `ReasoningAgent`，要求重新生成。
2. 若证据不足，触发 `RETRIEVE` 扩展检索（放宽 top_k 或加同义词）。
3. 最多 2 轮重试。

---

## 9. Token 预算与成本控制

### 9.1 全局预算

```python
TOTAL_BUDGET = 5_000_000
SAFETY_MARGIN = 0.85   # 预留 15% 给重试
EFFECTIVE_BUDGET = 4_250_000
PER_QUESTION_BUDGET = EFFECTIVE_BUDGET / 200  # ~21K
```

### 9.2 动态分配

```python
class TokenAllocator:
    def allocate(self, question: Question, remaining: int) -> dict[str, int]:
        # 根据题型、domain、历史平均消耗动态分配
        return {
            "parse": 500,
            "doc_selection": 2000 if question.split == "B" else 0,
            "evidence_ranking": 2000,
            "compression": 1000,
            "reasoning": 12000,
            "verification": 2000,
            "buffer": 1500
        }
```

### 9.3 预算不足时的降级

| 剩余预算 | 策略 |
|----------|------|
| < 50% | 减少 evidence ranker 调用，依赖符号分数 |
| < 30% | 降低 reasoning 上下文长度，用 qwen-plus 替代 qwen3.6-plus 处理简单题 |
| < 15% | 跳过 self-correction，直接输出最高置信答案 |

---

## 10. 缓存与复用

| 缓存内容 | 键 | 有效期 |
|----------|-----|--------|
| 解析后 Document | doc_id + parser_version | 持久 |
| 文档摘要 | doc_id + summary_config | 持久 |
| 压缩后上下文 | qid + evidence_pool_hash | 题级别 |
| 检索结果 | question_hash + top_k | 题级别 |

缓存大幅减少重复解析与重复检索开销，但 Token 统计只计实际 API 调用。

---

## 11. 可观测性

- **结构化日志**：每道题记录 stage 转换、检索结果、压缩率、模型调用、Token 消耗。
- **指标面板**：domain 级别准确率、每题 Token、stage 平均耗时。
- **失败案例保存**：便于赛后 error analysis。

---

## 12. 目录结构

```
afac/
├── docs/
│   └── ARCHITECTURE.md
├── src/
│   └── afac/
│       ├── __init__.py
│       ├── config.py              # Pydantic Settings + .env 占位
│       ├── models.py              # 核心 Pydantic 模型
│       ├── pipeline.py            # AgentStateMachine + 主流程
│       ├── preprocessing/         # 离线解析与结构化
│       │   ├── parser.py
│       │   ├── structure.py
│       │   ├── entity.py
│       │   └── indexer.py
│       ├── retrieval/             # 检索层
│       │   ├── doc_selector.py
│       │   ├── chunk_retriever.py
│       │   └── evidence_ranker.py
│       ├── compression/           # 压缩层
│       │   └── compressor.py
│       ├── reasoning/             # 推理 Agent
│       │   ├── agent.py
│       │   └── prompts/           # jinja2 模板
│       ├── verification/          # 校验与自纠
│       │   ├── normalizer.py
│       │   └── verifier.py
│       ├── memory/                # 状态与缓存
│       │   ├── state.py
│       │   └── cache.py
│       ├── token_accounting/      # Token 统计
│       │   └── accounting.py
│       ├── submission/            # 输出
│       │   └── writer.py
│       └── utils/                 # 工具函数
├── scripts/
│   ├── preprocess.py              # 离线预处理入口
│   ├── run_a.py                   # A 榜评测入口
│   └── run_b.py                   # B 榜评测入口
├── tests/
├── processed_data/                # 离线产出
├── output/                        # answer.csv / evidence.json
├── logs/                          # 运行日志
├── requirements.txt
├── pyproject.toml
├── .env.example
└── README.md
```

---

## 13. 关键技术选型

| 模块 | 选型 | 理由 |
|------|------|------|
| PDF 解析 | MinerU + PyMuPDF fallback | MinerU 版面/表格效果最佳；fallback 保证可运行 |
| 索引 | rank-bm25 / Whoosh / 自研倒排 | 无需 embedding，符号检索 |
| Prompt 模板 | Jinja2 | 领域化、可维护 |
| 配置 | Pydantic Settings + python-dotenv | 类型安全、.env 占位 |
| HTTP 客户端 | httpx / openai SDK | 支持异步、重试、流式 |
| 数据验证 | Pydantic v2 | 全链路类型安全 |
| 日志 | loguru + JSON 格式 | 结构化、易分析 |

---

## 14. 下一步工作

1. 安装依赖并配置 `.env`（填入 API Key 占位符）。
2. 实现 `preprocessing` 模块并跑通 A 榜数据。
3. 实现 `retrieval` + `compression` 模块，在少量题目上验证召回质量。
4. 实现 `reasoning` + `verification`，跑通完整流程。
5. A 榜全量评测，做错误分析与 Token 优化。
6. 接入 B 榜流程，验证盲测召回。
