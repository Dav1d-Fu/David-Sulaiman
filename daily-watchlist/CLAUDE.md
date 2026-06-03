# Workspace Instructions

## Python 环境

运行本目录下 `scripts/` 中的脚本时，使用 conda 环境 **AssetManagement**：

```bash
conda activate AssetManagement
pip install -r requirements-optional.txt   # yfinance / akshare / tushare
python scripts/check_setup.py
```

备用行情（在 `config/daily-watchlist.env`）：
- `ENABLE_YFINANCE=1` — 个股回退 + 宏观 ETF/期货（如 `CL=F`）
- `ENABLE_AKSHARE=1` — 外盘期货（WTI/布伦特，映射见 `config/daily-watchlist.yaml` → `macro_fallback.akshare_futures`）

## Daily Watchlist

For Daily Watchlist requests, prefer `/dw-today` and `/dw-import`.
For Hypothesis Tracker requests, prefer `/ht-new`, `/ht-status`, and `/ht-trade`.

Read these first:
- `./.claude/commands/dw-today.md`
- `./.claude/commands/dw-import.md`
- `./.claude/commands/ht-new.md`
- `./.claude/commands/ht-status.md`
- `./.claude/commands/ht-trade.md`
- `./.claude/skills/dw-today.md`
- `./.claude/skills/dw-import.md`
- `./.claude/skills/ht-new.md`
- `./.claude/skills/ht-status.md`
- `./.claude/skills/ht-trade.md`
- `./config/daily-watchlist.yaml`
- `./config/daily-watchlist-watchlist.md`
- `./config/hypothesis-tracker.yaml`
- `./config/hypothesis-tracker.rules.md`
- `./templates/daily-watchlist-report-template.md`

Write reports to `./daily-watchlist-reports/YYYY-MM/`. Keep hypotheses in `./hypothesis/`.
