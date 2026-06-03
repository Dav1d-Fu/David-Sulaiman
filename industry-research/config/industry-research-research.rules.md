# Industry Research — 互联网检索规则

本文件约束 `/industry-research` 工作流中的 WebSearch 步骤。

## 检索目标

围绕用户指定的 **研究主题（topic）**，补充「互联网搜索」材料，与知识库（expert-md、expert/self 笔记）交叉验证。

**优先与 `latest_expert_md`（最新专家报告）中的判断对照**：检索结果用于验证、更新或补充最新观点，而非替代旧版 KB。

## 检索模板

从 `industry-research.yaml` 的 `research.web_search_queries` 读取，将 `{topic}` 替换为实际主题，例如：

- `copper 行业 供需 政策`
- `copper 价格 库存 2026`

## 允许来源

- 官方统计与行业协会
- 主流财经媒体、大宗商品数据平台
- 券商/研究机构公开摘要（非全文转载）

## 禁止事项

1. 不得编造 URL 或未检索到的事实
2. 不得将单次检索结果当作长期结论；需标注检索日期
3. 若 `min_web_sources` 未达标，如实标注缺口，不填充虚假条目

## 输出格式（中间物）

```markdown
## 互联网搜索 — {topic}（{date}）

1. **标题** — 客观摘要（来源：[媒体名](url)）
...
```

写入报告「参考资料」章节的「互联网搜索」小节。
