# David & Sulaiman — 投资研究工作区

本仓库是一个面向 Cursor 的个人投资研究工作区，核心功能包括：

- **Daily Watchlist** — 每日监控简报 + Hypothesis Tracker（假设与交易跟踪）
- **ETF Tracker** — ETF 池近一周涨幅 + 前十大持仓（申万行业）周报

工作方式：Python 脚本拉取行情与宏观数据 → Cursor Agent 通过 WebSearch 补充新闻 → 输出 Markdown 报告。

---

## 快速开始

### 1. Python 环境

```bash
conda activate AssetManagement
cd daily-watchlist
pip install -r requirements-optional.txt   # yfinance / akshare / tushare
```

### 2. API 密钥

```bash
cp config/daily-watchlist.env.example config/daily-watchlist.env
# 编辑 daily-watchlist.env，填入 FMP_API_KEY 等
```

`daily-watchlist.env` 已在 `.gitignore` 中，不会提交到 Git。

### 3. 环境检查

```bash
python scripts/check_setup.py
```

### 4. 在 Cursor 中使用

在 Chat 中说触发词即可，例如：

| 你说 | 做什么 |
|------|--------|
| `/dw-today` 或「生成今日监控」 | 生成今日日报 |
| `/dw-import AAPL,NVDA` | 导入 ticker 到监控池 |
| `/ht-new` | 新建投资假设 |
| `/ht-status` | 查看假设与交易概览 |
| `/ht-trade` | 记录一笔交易 |
| `/etf-weekly` | 生成 ETF 近一周涨幅 + 持仓周报 |
| `/etf-commentary 159801` | 单只 ETF 行业点评 |
| `/industry-research copper` | 行业深度研究初稿 |

---

## ETF Tracker（周报 + 行业点评）

```bash
cd etf-tracker
cp config/etf-tracker.env.example config/etf-tracker.env   # ENABLE_AKSHARE=1（默认），Tushare 可选
python scripts/check_setup.py
python scripts/generate_weekly_report.py    # 近一周涨幅 + 前十大持仓
```

行情数据源：**AKShare 新浪**（主）→ 东财（备）→ Tushare（`ENABLE_TUSHARE=1` 时可选回退）。  
持仓与行业：**AKShare 东财 F10** + 申万行业映射缓存（`data/cache/`）。

| 你说 | 做什么 |
|------|--------|
| `/etf-weekly` | 生成涨幅 + 前十大持仓周报 |
| `/etf-commentary 159801` | 单只 ETF 行业点评（7 条检索 → 3 条成文） |

| 区域 | 路径 | 你可修改？ |
|------|------|-----------|
| ETF 池 | `etf-tracker/config/etf-tracker-pool.md` | **主要个性化** |
| 周报规则 | `etf-tracker/config/etf-tracker-weekly.rules.md` | 周报内容边界 |
| 检索规则 | `etf-tracker/config/etf-tracker-research.rules.md` | 原 research prompt |
| 写作规则 | `etf-tracker/config/etf-tracker-writing.rules.md` | 原 writing rules |
| 点评模板 | `etf-tracker/templates/etf-tracker-commentary-template.md` | 结构与范例 |
| 行为配置 | `etf-tracker/config/etf-tracker.yaml` | 回看天数、持仓条数 |
| 工作流 | `.cursor/skills/etf-weekly/`、`etf-commentary/` | 步骤与触发词 |

---

## Industry Research（行业深度研究）

```bash
conda activate AssetManagement
cd industry-research
pip install -r requirements-optional.txt   # marker-pdf（首次运行会下载模型，M2 使用 MPS）
python scripts/check_setup.py
python scripts/prepare_research.py --topic copper
python scripts/generate_report_skeleton.py --topic copper
```

| 你说 | 做什么 |
|------|--------|
| `/industry-research copper` | 基于知识库 + WebSearch 生成研报初稿（七节含观点演进） |
| `/industry-research`（无 topic） | Agent 会先询问研究主题 |

知识库分层：
- **expert-pdf**：`notes/{topic}/expert-pdf/` 专家 PDF（建议 `YYYY.MM.DD.标题.pdf`）
- **expert-md**：`notes/{topic}/expert-md/` Marker 自动转换 MD
- **expert**：`notes/{topic}/expert/` 手写专家摘要（可选）
- **self**：每次报告后 `append_kb_entry.py` 追加的核心观点摘录

**时序阅读**：manifest 中 `latest_expert_md` 定调核心观点；`expert_timeline`（旧→新）供观点演进复盘。

| 区域 | 路径 | 你可修改？ |
|------|------|-----------|
| 专家 PDF | `industry-research/notes/{topic}/expert-pdf/` | **主要输入** |
| 转换 MD | `industry-research/notes/{topic}/expert-md/` | Marker 脚本输出 |
| 专家笔记 | `industry-research/notes/{topic}/expert/` | 手动维护 |
| 自有累积 | `industry-research/notes/{topic}/self/` | 脚本自动追加 |
| 检索/写作规则 | `industry-research/config/industry-research-*.rules.md` | 工作流约束 |
| 行为配置 | `industry-research/config/industry-research.yaml` | Marker、搜索模板、读取上限 |
| 工作流 | `.cursor/skills/industry-research/` | Step-by-step SOP |

**跨 Session**：新 Agent 无记忆，每次须重读 manifest（含 `expert_timeline`、`latest_expert_md`）；PDF 不会重复转换。

---

## 目录地图

```
.
├── README.md                 # 本文件
├── .gitignore
├── .cursor/
│   ├── rules/                # Cursor 全局与领域规则
│   └── skills/               # Cursor 工作流（分步 SOP）
└── daily-watchlist/          # 业务数据与脚本
    └── ...
└── etf-tracker/              # ETF 周报
    └── ...
└── industry-research/        # 行业深度研究
    ├── notes/
    ├── scripts/
    ├── templates/
    └── reports/
```

### 各区域说明

| 区域 | 路径 | 内容 | 你可修改？ |
|------|------|------|-----------|
| Cursor 全局规则 | `.cursor/rules/workspace.mdc` | 工作区路由、conda 环境、触发词映射 | 路由、环境名 |
| Daily Watchlist 规则 | `.cursor/rules/daily-watchlist.mdc` | 脚本/配置扩展约定 | 开发约定 |
| Cursor 工作流 | `.cursor/skills/*/SKILL.md` | 各功能的 Step-by-step SOP | 工作流步骤、触发词 |
| 监控池 | `daily-watchlist/config/daily-watchlist-watchlist.md` | 股票列表表格 | **主要个性化** |
| 行为配置 | `daily-watchlist/config/daily-watchlist.yaml` | 异动阈值、主题 focus_areas、模块开关 | **主要个性化** |
| 假设跟踪配置 | `daily-watchlist/config/hypothesis-tracker.yaml` | 假设 ID 规则、交易文件路径 | 按需调整 |
| 投资规则 | `daily-watchlist/config/hypothesis-tracker.rules.md` | 硬规则（止损、可证伪）与软提醒 | **主要个性化** |
| API 密钥 | `daily-watchlist/config/daily-watchlist.env` | FMP、Tushare 等密钥（本地） | 必填，勿提交 |
| 密钥模板 | `daily-watchlist/config/daily-watchlist.env.example` | env 结构示例 | 仅作参考 |
| Python 脚本 | `daily-watchlist/scripts/` | 行情抓取、日报生成、假设同步 | 加新功能时扩展 |
| 模板 | `daily-watchlist/templates/` | 日报、假设、日志 Markdown 结构 | 输出格式 |
| 假设 | `daily-watchlist/hypothesis/H*.md` | 投资假设文件 | 日常写入 |
| 持仓/交易 | `daily-watchlist/portfolio/*.csv` | 交易与持仓记录 | 日常写入 |
| 交易日志 | `daily-watchlist/portfolio/journal/` | 按日交易笔记 | 日常写入 |
| 日报输出 | `daily-watchlist/daily-watchlist-reports/` | 生成的 Markdown 日报 | 只读输出 |
| 行业研究 | `.cursor/skills/industry-research/` | PDF 知识库 + 研报初稿 | 已实现 |

---

## 两大子系统

### Daily Watchlist

1. 读取 `config/daily-watchlist-watchlist.md` 中的监控池
2. `scripts/generate_daily_report.py` 拉行情、宏观数据，生成日报骨架
3. Cursor Agent 通过 WebSearch 补充新闻与主题分析
4. 输出到 `daily-watchlist-reports/YYYY-MM/YYYY-MM-DD.md`

### Hypothesis Tracker

1. 用 `/ht-new` 在 `hypothesis/` 创建 `H{N}-{slug}.md`
2. 用 `/ht-trade` 记录交易到 `portfolio/trades.csv`
3. 用 `/ht-status` 汇总假设确定性与交易统计
4. 遵守 `config/hypothesis-tracker.rules.md` 中的投资规则

---

## 如何添加 daily-watchlist 新功能

四步模式：

1. **配置** — 在 `daily-watchlist/config/` 增加 YAML 项或新配置文件
2. **脚本** — 在 `daily-watchlist/scripts/` 编写 Python 逻辑，路径解析用 `workspace_paths.py`
3. **模板** — 如需新输出格式，在 `daily-watchlist/templates/` 添加 Markdown 模板
4. **Skill** — 在 `.cursor/skills/` 新建目录与 `SKILL.md`，写清 Step-by-step 工作流

示例：新增「周报」功能 → `config/weekly.yaml` + `scripts/generate_weekly_report.py` + `templates/weekly-template.md` + `.cursor/skills/dw-weekly/SKILL.md`

---

## 如何添加新领域 Skill

在 `.cursor/skills/` 下新建目录，例如 `my-research/SKILL.md`：

```markdown
---
name: my-research
description: 简要说明用途与触发场景
disable-model-invocation: true
---

# My Research

## 工作流
...
```

参考 `.cursor/skills/industry-research/SKILL.md` 占位结构。新领域暂不需要在 `daily-watchlist/` 下建目录，除非有独立的数据或脚本需求。

---

## 备用行情源

在 `config/daily-watchlist.env` 中：

- `ENABLE_YFINANCE=1` — 个股回退 + 宏观 ETF/期货
- `ENABLE_AKSHARE=1` — 外盘期货（WTI/布伦特等，映射见 `daily-watchlist.yaml` → `macro_fallback.akshare_futures`）

---

## 安全提示

若本仓库曾 push 到远程且 `daily-watchlist.env` 曾被跟踪，建议在 [FMP](https://site.financialmodelingprep.com/) 和 Tushare 控制台**轮换 API 密钥**。`.gitignore` 仅阻止未来提交，不清理 Git 历史。
