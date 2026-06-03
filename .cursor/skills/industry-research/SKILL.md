---
name: industry-research
description: 行业深度研究：PDF 转 MD 知识库、WebSearch 补充、生成结构化研报初稿。用户说 /industry-research、行业研究、报告梳理 时使用。
disable-model-invocation: true
---

# Industry Research

基于分层知识库（专家 PDF / 自有笔记）与互联网搜索，生成行业研究初稿。

主触发词：
- `/industry-research {topic}`

兼容别名：
- `/ir {topic}`
- `行业研究`

无 topic 参数时：**询问用户研究主题**（如 `copper`），再进入后续步骤。

## 知识库目录

```
notes/{topic}/
  expert-pdf/   # 你放入的专家 PDF
  expert-md/    # 脚本自动转换（Marker，勿手改）
  expert/       # 可选：手写专家摘要
  self/         # 报告后自动追加的核心观点
```

## 知识库时序原则（必读）

同一主题下有多份专家报告时：

1. **`latest_expert_md`**（manifest 字段）= **定调当前判断**，核心观点须以其为主（≥50% bullets 引用该文件）
2. **`expert_timeline`** = 按 `report_date` **旧→新**排列，用于撰写「观点演进」
3. **`suggested_reading`** = 阅读优先级（self 最新 → latest_expert_md 优先 → 其余 expert-md 降序 → expert/）
4. **冲突处理**：同一事实多期表述不一致时，**以 report_date 最新者为准**；旧观点写入「观点演进」

每个新 Agent **必须重新读取**磁盘上的 manifest 与 MD（无跨会话记忆）。

## 工作流

### Step 1: 读取配置

路径相对于 `industry-research/`：

- `config/industry-research.yaml`
- `config/industry-research-research.rules.md`
- `config/industry-research-writing.rules.md`
- `templates/industry-research-report-template.md`

### Step 2: 确定研究主题

- 若用户已提供 topic，使用该 slug（与 `notes/{topic}/` 一致）
- 否则用 AskQuestion 询问

### Step 3: 准备知识库

```bash
cd industry-research && python scripts/prepare_research.py --topic {topic}
```

PDF 由 Marker（`marker-pdf`）转换；M2 Mac 默认使用 MPS，首次运行会下载模型。

### Step 3.5: 生成报告骨架（必须）

```bash
cd industry-research && python scripts/generate_report_skeleton.py --topic {topic}
```

读取 stdout 中的 `report_path`、`kb_files`、`expert_timeline`、`latest_expert_md`、`section_outlines`。

### Step 4: 读取知识库

1. 先读 **`latest_expert_md` 全文**（定调）
2. 再按 **`expert_timeline` 从旧到新**浏览各期报告（演进叙事）
3. 补充 `self/`、`expert/` 与 manifest `suggested_reading` 其余文件
4. 用 `entries[].sections` 定位章节与行号

正文引用格式（硬性）：

```
〔KB: {filename} §「{章节标题}」L{start}-L{end}〕
```

### Step 5: 互联网搜索

严格遵循 `config/industry-research-research.rules.md`，至少 `min_web_sources` 条；与 **最新 KB** 交叉验证。

### Step 6: 撰写初稿

在骨架上**逐节替换**所有 `<!-- TODO -->` 与「待补充」，严格遵循 writing.rules：

- **七节完整**：核心观点 → **观点演进** → 供需分析 → 估值测算 → 推荐标的 → 风险监控 → 参考资料
- 核心观点：≥50% 引用 `latest_expert_md`
- 观点演进：按 `expert_timeline` 旧→新，每阶段 ≥80 字 + inline 引用
- 供需/估值/标的：以最新观点为基准；分歧须标注「何期 → 何期修正」
- 成稿后**删除**「知识库阅读清单」内部章节

输出：`reports/{YYYY-MM}/{topic}-{YYYY-MM-DD}.md`

### Step 7: 追加自有知识库

```bash
cd industry-research && python scripts/append_kb_entry.py --topic {topic} --report reports/{YYYY-MM}/{topic}-{date}.md
```

## 用户维护

- 专家 PDF → `notes/{topic}/expert-pdf/`（文件名建议 `YYYY.MM.DD.标题.pdf` 以便解析 report_date）
- 手写摘要 → `notes/{topic}/expert/`
- 自有累积 → Step 7 自动写入 `notes/{topic}/self/`

## 失败处理

- 无 PDF：依赖 expert 笔记与 WebSearch
- PDF 转换失败：记录 error，不阻断（已有 expert-md 则继续）
- 材料不足：标注缺口，不编造
