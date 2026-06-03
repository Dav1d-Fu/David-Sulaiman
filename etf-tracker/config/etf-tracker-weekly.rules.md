# ETF Tracker — 周报写作规则

本文件约束 `/etf-weekly` 工作流中的周报内容与结构。

## 必须包含

- 追踪区间（`period_start` ~ `period_end`）
- 每只 ETF 的**近一周涨幅**（以 Python 脚本输出为准）
- 每只 ETF 的**前十大持仓**：持仓名称、仓位占比、申万一级行业、申万二级行业

## 禁止包含

- 概览统计（平均涨幅、涨幅前列/靠后）
- 分类汇总
- 重点异动 / Research Topic 表
- 点评入口引导
- 信息来源附录（除非用户另行要求）

## 数据规则

- 行情：`fetch_etf_data.py`（AKShare 新浪 → 东财 → 可选 Tushare）
- 持仓：`fund_portfolio_hold_em`（东财 F10，取最新报告期）
- 行业：申万一级 + 二级，映射缓存于 `data/cache/sw_industry_map.json`
- Agent **不得**手改涨跌幅、持仓或行业字段

## 排序

- ETF 区块按近一周涨幅**降序**排列

## 缺失处理

- 单只 ETF 行情失败：保留该 ETF，涨幅显示 N/A
- 单只 ETF 无股票持仓（如黄金 ETF）：显示「暂无股票持仓数据」
- 行业映射缺失：一级/二级行业填 `—`
