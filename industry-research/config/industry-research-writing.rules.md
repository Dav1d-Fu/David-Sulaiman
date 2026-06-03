# Industry Research — 研报写作规则

本文件约束 `/industry-research` 工作流中的初稿撰写。

## 结构（必须严格遵守）

参照 [`templates/industry-research-report-template.md`](../templates/industry-research-report-template.md)：

1. **核心观点**
2. **观点演进**
3. **供需分析**
4. **估值测算**
5. **推荐标的**
6. **风险监控**
7. **参考资料**（分「知识库」「互联网搜索」）

**禁止**只写核心观点或摘要式短稿；必须完整输出七节。

## 知识库时序原则

manifest（`kb-manifest-{topic}.json`）提供：

| 字段 | 用途 |
|------|------|
| `latest_expert_md` | **定调当前判断**；核心观点须以其为主 |
| `expert_timeline` | 按 `report_date` **升序**（旧→新）；撰写「观点演进」 |
| `suggested_reading` | Agent 阅读优先级 |

规则：

- **核心观点**：5–7 条 bullet；**≥50% 须引用 `latest_expert_md`**；旧报告仅补充已被新版继承或已被修正的背景
- **观点演进**：按 `expert_timeline` 从旧到新；**每一阶段至少 1 段（≥80 字）**：当时核心判断 → 触发因素 → 与后文的承续/修正；每条须 inline KB 引用
- **供需/估值/标的**：以最新观点为基准展开；遇分歧须说明「何期观点 → 何期修正」
- **冲突处理**：同一事实多期不一致 → **以 `report_date` 最新者为准**；旧表述放入观点演进

## 篇幅（每节最低要求）

| 章节 | 最低要求 |
|------|----------|
| 核心观点 | 5–7 条 bullet，每条 1–2 句；≥50% 引用 latest_expert_md |
| 观点演进 | 覆盖 expert_timeline 各期（有日期的全部纳入）；每期 ≥80 字 |
| 供需分析 | 表格 ≥4 行 + 表格后按维度展开论述（每维度 ≥80 字） |
| 估值测算 | 指标表 + 情景假设 2–3 段 + 明确「数据截至」 |
| 推荐标的 | 表格 ≥3 行，逻辑须引用 KB 或 WebSearch |
| 风险监控 | ≥6 条可跟踪指标/事件 |
| 参考资料 | 知识库每条含文件名、章节、行号；互联网含 URL |

## 正文引用格式（硬性）

从知识库引用的**每个关键事实**，正文末尾须标注：

```
〔KB: {filename} §「{章节标题}」L{start}-L{end}〕
```

章节标题与行号从 `kb-manifest-{topic}.json` 的 `entries[].sections` 读取。

## 材料使用

- **expert-md**：Marker 转换的专家研报（`notes/{topic}/expert-md/`）
- **expert**：手动专家笔记（`notes/{topic}/expert/`）
- **self**：历次报告核心观点（`notes/{topic}/self/`）
- **互联网搜索**：Step 5 检索结果，当次有效；与最新 KB 交叉验证

## 工作流

1. 先运行 `generate_report_skeleton.py` 生成骨架
2. 在骨架上**逐节替换**占位内容，不得跳过章节
3. 完成后运行 `append_kb_entry.py`

## 硬性禁令

1. 不得编造知识库与 WebSearch 中不存在的数据
2. 估值测算须写明假设与数据来源时间
3. 推荐标的须与 topic 直接相关；无法确定时标注「待验证」

## 语言

- 简体中文，专业、克制
- 初稿定位：研究笔记，非对外发布文案
