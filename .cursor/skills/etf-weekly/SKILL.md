---
name: etf-weekly
description: 生成 ETF 池近一周涨幅周报（涨幅 + 前十大持仓 + 申万行业）。用户说 /etf-weekly、ETF 周报、ETF 近一周涨幅 时使用。
disable-model-invocation: true
---

# ETF Tracker Weekly

生成 ETF 池近一周（默认 5 个交易日）周报：每只 ETF 的近一周涨幅 + 前十大持仓（申万一级/二级行业）。

主触发词：
- `/etf-weekly`

兼容别名：
- `/etf-week`
- `/etf-track`

## 工作流

### Step 1: 读取配置

路径相对于 `etf-tracker/`：

- `config/etf-tracker.yaml`
- `config/etf-tracker-pool.md`
- `config/etf-tracker-weekly.rules.md`
- `templates/etf-tracker-report-template.md`

### Step 2: 生成数据报告

```bash
cd etf-tracker && python scripts/generate_weekly_report.py
```

输出：`etf-tracker-reports/YYYY-MM/weekly-YYYY-MM-DD.md`

报告结构：
- 标题 + 追踪区间
- 各 ETF 区块（按近一周涨幅降序）：涨幅、持仓报告期、前十大持仓表

数据来源：
- 涨幅：AKShare 新浪 → 东财 → 可选 Tushare
- 持仓：AKShare `fund_portfolio_hold_em`
- 行业：申万映射缓存 `data/cache/sw_industry_map.json`

### Step 3: 交付

向用户展示涨幅摘要（前几名/后几名），并提示：单只 ETF 行业点评请用 `/etf-commentary {Ticker或名称}`。

## 失败处理

- 单只 ETF 行情失败时跳过涨幅或显示 N/A，不编造涨跌幅
- 单只 ETF 持仓失败时该区块标注「暂无股票持仓数据」，不阻断整份周报
- 首次运行申万行业映射可能较慢（约 2 分钟），后续读取本地缓存
