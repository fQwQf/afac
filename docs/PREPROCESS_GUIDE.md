# 第一阶段：离线预处理使用手册

## 1. 第一阶段是否需要 API Key？

**不需要。**

预处理阶段只进行本地计算，不调用任何大模型 API：

| 模块 | 操作 | 是否联网/调 API |
|------|------|----------------|
| PDF 解析 | PyMuPDF / MinerU 提取文本和表格 | 否 |
| TXT/HTML 解析 | 本地文件读取与清洗 | 否 |
| 结构化抽取 | 正则识别章节、条款、页码 | 否 |
| 实体抽取 | 正则识别金额、日期、比例、条款号 | 否 |
| 索引构建 | BM25 + jieba 分词 + 倒排索引 | 否 |

API Key 仅在第二阶段（检索评分、CoT 推理、答案校验）使用。

## 2. PDF 是否需要 OCR？

**当前数据不需要 OCR。**

已对所有 60 个 PDF 进行文本层检测：

| 领域 | 文件数 | 有文本层页数占比 | 是否需要 OCR |
|------|--------|------------------|--------------|
| financial_contracts | 14 | >95% | 否 |
| financial_reports | 10 | 100% | 否 |
| insurance | 16 | 100% | 否 |
| research | 20 | 100% | 否 |

监管法规直接提供 `.txt` / `.html`，无需解析 PDF。

> 建议保留 OCR fallback：若后续数据出现扫描版 PDF，可在 `CompositeParser` 中接入 MinerU 的 OCR 模式。

## 3. 环境准备

```bash
cd /home/fq/project/afac
source .venv/bin/activate
```

如果尚未创建 venv：

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## 4. 运行命令

### 4.1 预处理单个领域

```bash
python scripts/preprocess.py --domain regulatory
```

可选领域：`regulatory`、`financial_contracts`、`financial_reports`、`insurance`、`research`。

### 4.2 预处理所有领域

```bash
python scripts/preprocess.py --domain all
```

## 5. 输出产物

运行后生成以下结构：

```
processed_data/
├── regulatory/
│   ├── strict_v3_008.json
│   ├── strict_v3_009.json
│   └── ...
├── financial_contracts/
│   ├── text01.json
│   └── ...
├── financial_reports/
│   ├── annual_byd_2024_report.json
│   └── ...
├── insurance/
│   ├── 1.json
│   └── ...
├── research/
│   ├── pack2_text01.json
│   └── ...
└── index/
    ├── regulatory.index.pkl
    ├── financial_contracts.index.pkl
    ├── financial_reports.index.pkl
    ├── insurance.index.pkl
    ├── research.index.pkl
    └── doc_meta.json
```

### 产物说明

| 文件 | 内容 |
|------|------|
| `{domain}/{doc_id}.json` | 结构化后的文档，包含段落、表格、章节树、实体 |
| `{domain}.index.pkl` | 该领域的 BM25 索引 + 倒排索引 |
| `doc_meta.json` | 所有文档的元信息（标题、段落数、表格数） |

## 6. doc_id 映射说明

预处理脚本会尝试读取 `data/public_dataset_upload/doc_id_map.json` 来将文件名映射到问题文件中的 `doc_id`。

当前该文件不存在，脚本会默认使用**文件名（不含扩展名）**作为 `doc_id`，例如：

| 原始文件 | 生成的 doc_id |
|----------|---------------|
| `annual_byd_2024_report.PDF` | `annual_byd_2024_report` |
| `strict_v3_008_...txt` | `strict_v3_008_...` |
| `1.pdf` | `1` |

这与 A 榜 `questions/group_a/*.json` 中的 `doc_ids` 基本一致，除了监管法规主文件的命名需要额外处理。

## 7. 验证预处理结果

```bash
source .venv/bin/activate
PYTHONPATH=src python - <<'PY'
from pathlib import Path
import json
from afac.preprocessing.indexer import DomainIndex

idx = DomainIndex("regulatory").load(Path("processed_data/index/regulatory.index.pkl"))
print(f"Paragraphs: {len(idx.paragraphs)}")

results = idx.search_keywords("受益所有人 识别", top_k=3)
for r_idx, score in results:
    p = idx.get_paragraph(r_idx)
    print(f"[{score:.3f}] {p['clause_number'] or ''} {p['text'][:60]}...")
PY
```

## 8. 常见问题

### Q: 预处理很慢怎么办？
A: 目前使用 PyMuPDF 解析 PDF，速度较快。若后续启用 MinerU 或 OCR，可改用多进程并行处理。

### Q: 可以只更新某个文档吗？
A: 当前脚本按领域全量处理。后续可扩展增量模式：比较文件修改时间，只处理变更文档。

### Q: 表格提取不完整怎么办？
A: PyMuPDF 的表格提取对简单表格效果较好。复杂表格可启用 MinerU 或 Camelot 作为替代。
