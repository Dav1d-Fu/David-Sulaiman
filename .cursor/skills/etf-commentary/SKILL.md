---
name: etf-commentary
description: 为单只 ETF 撰写近一周行业点评（检索7条事件→选3条→300字内成文）。用户说 /etf-commentary、ETF点评、写ETF周报 时使用。
disable-model-invocation: true
---

# ETF Tracker Commentary

为 ETF 池中的单只产品撰写**行业/指数层面**的一周点评（非个股、非基金营销文案）。

主触发词：
- `/etf-commentary {Ticker或ETF名称}`

兼容别名：
- `/etf-write`
- `ETF点评`

示例：`/etf-commentary 159801`、`/etf-commentary 广发半导体`

## 工作流

### Step 1: 定位 ETF 与区间

1. 读取 `etf-tracker/config/etf-tracker-pool.md`，匹配用户指定的 Ticker / Display Code / Name
2. 读取 `config/etf-tracker.yaml` 中 `research`、`writing` 段
3. 读取 **`config/etf-tracker-research.rules.md`** 与 **`config/etf-tracker-writing.rules.md`**
4. 获取近一周涨跌幅与日期区间（优先读最新 `etf-tracker-reports/YYYY-MM/weekly-*.md`；若无则运行 `python scripts/generate_weekly_report.py` 或 `fetch_etf_data.py --json`）

记录：
- `Research Topic`（用于检索，**禁止**在检索 query 和结果中使用 ETF 名）
- `Display Code`、`Name`（仅用于文末「相关产品」行）
- `period_start` ~ `period_end`
- `weekly_change_pct`

### Step 2: 资料检索（7 条独立事件）

通过 WebSearch，严格遵循 **`config/etf-tracker-research.rules.md`**：

检索意图模板：

```
{period_start} 至 {period_end} {Research Topic} 行业 政策 宏观 事件
```

要求：
- 找出 **7 条**彼此独立、能解释**整指数/行业**本周波动的事件
- 禁止成分股、禁止 ETF/基金名、禁止单日单票描述、禁止月/年度数据堆砌
- 每条含：标题、客观摘要、来源链接

输出中间物（可写入报告目录或仅在上下文中保留）：

```markdown
## 资料检索 — {Research Topic}（{period_start} ~ {period_end}）

1. **...** — ...（来源：[...](url)）
...
7. ...
```

### Step 3: 选材（7 → 3）

从 7 条中选出 **3 条**作为材料 A / B / C：
- 与本周波动方向可解释
- 维度尽量不重复（政策 / 行业 / 宏观）
- 事实可核对

### Step 4: 撰写点评

严格遵循 **`config/etf-tracker-writing.rules.md`** 与 **`templates/etf-tracker-commentary-template.md`**：

结构：
```markdown
# {标题}

## 总点
{含美化后的一周行情表述，引用 weekly_change_pct，禁止「跌」字}

### 本周热点1
{两分句对称总结 + 材料A}

### 本周热点2
{材料B}

### 本周热点3
{材料C}

# 相关产品：{Name}{Display Code}
```

约束：
- **300 字以内**
- **不得出现任何公司名**
- 仅客观陈述，不主观判断
- 非专有名词换表述，不照抄材料

### Step 5: 保存

写入：

`etf-tracker/etf-tracker-reports/YYYY-MM/commentaries/{ticker}-commentary-YYYY-MM-DD.md`

（`commentaries/` 目录不存在则创建）

## 批量说明

默认每次处理 **1 只** ETF。用户要求「全部点评」时，按 pool 顺序逐只执行完整 Step 2–5，每只独立成文件。

## 失败处理

- WebSearch 不足 7 条时：如实标注缺口，用已核实条目继续；不足 3 条材料则不写作，提示用户补充
- 不得编造事件或涨跌幅
