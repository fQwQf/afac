# AFAC 金融长文档问答系统

基于 Qwen 系列模型的金融长文档问答 Agent，支持 A/B 榜统一流程。

## 快速开始

```bash
# 1. 创建并激活虚拟环境
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate

# 2. 安装依赖
pip install -r requirements.txt

# 3. 配置 API Key
cp .env.example .env
# 编辑 .env，填入 DASHSCOPE_API_KEY

# 4. 离线预处理
python scripts/preprocess.py

# 5. 运行 A 榜评测
python scripts/run_a.py

# 6. 运行 B 榜评测
python scripts/run_b.py
```

## 输出

- `output/answer.csv`：提交文件
- `output/evidence.json`：证据链
- `logs/afac.log`：结构化日志

## 架构文档

详见 [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)。

## 重要约束

- 推理阶段仅使用 Qwen 系列模型。
- 不使用 embedding 模型参与正式检索、重排、答案投票。
- 预处理可使用 MinerU/PyMuPDF 等非 Qwen 工具。
