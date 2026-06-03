# ETF Pool — 广发 ETF 追踪池

Required columns: `Ticker`, `Name`, `Market`, `Category`, `Benchmark`, `Research Topic`, `Display Code`
Optional: `Tier`, `Notes`

- **Ticker**：数据接口用（AKShare 新浪主 / 东财备 / Tushare 可选，如 `159952.SZ`）
- **Research Topic**：资料检索用（指数/行业，禁止在检索结果中出现 ETF 名或成分股）
- **Display Code**：点评输出用（如 `159952.OF`）

## 宽基与主题

| Ticker | Name | Market | Category | Benchmark | Research Topic | Display Code | Tier | Notes |
|--------|------|--------|----------|-----------|----------------|--------------|------|-------|
| 159952.SZ | 广发创业板ETF | CN | 宽基 | 创业板指 | 创业板指数、创业板 | 159952.OF | | |
| 563800.SH | 广发中证A500ETF | CN | 宽基 | 中证A500 | 中证A500指数、A股核心资产 | 563800.OF | | |

## 行业主题

| Ticker | Name | Market | Category | Benchmark | Research Topic | Display Code | Tier | Notes |
|--------|------|--------|----------|-----------|----------------|--------------|------|-------|
| 159801.SZ | 广发国证半导体芯片ETF | CN | 半导体 | 国证半导体芯片 | 国证半导体芯片指数、半导体行业 | 159801.OF | | |
| 560260.SH | 广发中证医疗ETF | CN | 医疗 | 中证医疗 | 中证医疗指数、医疗行业 | 560260 | | |
| 159608.SZ | 广发中证稀有金属ETF | CN | 稀有金属 | 中证稀有金属 | 中证稀有金属指数、稀有金属行业 | 159608.OF | | |
| 512680.SH | 广发中证军工ETF | CN | 军工 | 中证军工 | 中证军工指数、国防军工行业 | 512680.OF | | |
| 518600.SH | 广发上海金ETF | CN | 黄金 | 上海金 | 上海金、黄金现货、贵金属 | 518600.OF | | |
| 159755.SZ | 广发国证新能源电池ETF | CN | 新能源 | 国证新能源电池 | 国证新能源电池指数、动力电池行业 | 159755 | | |
