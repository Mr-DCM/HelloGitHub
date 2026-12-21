<p align="center">
  <strong>FinancialEarlyNews</strong>
  <br>A-share Financial Morning Brief · Seven angles on the market before the opening bell
  <br><a href="README.md">中文</a> | English
</p>

<p align="center">
  <a href="https://github.com/Mr-DCM/HelloGitHub/stargazers"><img src="https://img.shields.io/github/stars/Mr-DCM/HelloGitHub.svg?style=popout-square" alt="GitHub stars"></a>
  <a href="https://github.com/Mr-DCM/HelloGitHub/commits/master"><img src="https://img.shields.io/github/last-commit/Mr-DCM/HelloGitHub.svg?style=popout-square" alt="Last commit"></a>
  <img src="https://img.shields.io/badge/Trading%20Days-Mon--Fri-0a7d5a.svg?style=popout-square" alt="Trading days">
  <img src="https://img.shields.io/badge/Format-Markdown-lightgrey.svg?style=popout-square" alt="Format">
</p>

## Intro

**FinancialEarlyNews** publishes a structured A-share morning brief before the opening bell on every trading day, covering key financial information from the previous two sessions up to 09:00 that morning. Macro policy, overnight overseas markets, session review, opportunities and risks, hot stocks, company news and trading strategy — the whole market at a glance.

- **Trading-day updates** — published only on A-share trading days, skipped on holidays
- **Fixed structure** — seven sections, so you know where to look
- **Strict attribution** — dual direction and importance tags, cross-checked data points, explicit notes on conflicting figures
- **Plain-text archive** — stored in Markdown, searchable, comparable and traceable over the long run

## Sections

| # | Section | Content |
| --- | --- | --- |
| 1 | Macro & Economic News | Domestic policy and data, international headlines and geopolitics |
| 2 | Overnight Global Markets | US and Hong Kong equities, China ADRs, futures, FX and commodities |
| 3 | Domestic Market | Index review, short-term sentiment cycle, sector rotation, ETFs and flows |
| 4 | Opportunities | Policy drivers, industry trends, events and themes |
| 5 | Hot Stocks | Consecutive limit-ups, first limit-ups, reversals, laggards and top-trade moves |
| 6 | Company News | Earnings, operations and major announcements |
| 7 | Trading Strategy | Core logic, focus areas, risk warnings, position sizing and time windows |

## Archive

| Date | Session | Brief |
| --- | --- | --- |
| 2026-12-21 | Monday | [金融早报-20261221](FinancialEarlyNews/金融早报-20261221.md) |
| 2026-10-16 | Friday | [金融早报-20261016](FinancialEarlyNews/金融早报-20261016.md) |
| 2026-10-14 | Wednesday | [金融早报-20261014](FinancialEarlyNews/金融早报-20261014.md) |
| 2026-10-13 | Tuesday | [金融早报-20261013](FinancialEarlyNews/金融早报-20261013.md) |
| 2026-10-12 | Monday | [金融早报-20261012](FinancialEarlyNews/金融早报-20261012.md) |

## Reading Guide

- 🟢 Bullish · 🔴 Bearish · ⚪ Neutral
- 🔥 Key · ⭐ Watch · 📌 Minor
- `[Stale]` non-current data · `[Missing]` unavailable data

## Data Notes

Sources are primarily public channels including Cailian Press, Jinshi, Tonghuashun, Bloomberg, CNINFO, and the Shanghai and Shenzhen exchanges. Key indices and turnover figures are cross-checked against at least two sources. Sentiment calls and reasons for consecutive limit-ups distinguish confirmed facts from speculation. Northbound flows are reported on a turnover basis. Any conflicting or missing figures are flagged explicitly rather than replaced with guesses.

## Automation & Validation

Python 3 standard library only — no third-party packages required.

```bash
# 1. Fetch market data (indices / breadth / limit-up pools / sector flows / margin / northbound / futures & FX)
#    Reuses the cache when it is younger than 6 hours
python3 scripts/fetch_market.py

# 2. Build the daily skeleton: quantitative tables are filled in, only analysis text remains
python3 scripts/run_daily.py draft

# 3. Strict validation (zero ERROR, zero WARN) -> refresh index -> commit & push
python3 scripts/run_daily.py finalize

# Routine check: validate all briefs and verify the index is up to date
python3 scripts/run_daily.py check
```

- `scripts/fetch_market.py`: parallel fetch with caching in `.cache/`; supports `--date`, `--refresh`, `--max-age`, `--json`
- `scripts/run_daily.py`: `draft` / `finalize` / `check` to chain fetch, validation, indexing and publishing
- `scripts/check_report.py`: validates sections, tags, tables, source attribution, placeholders and size; supports `--all`, `--strict`
- `scripts/update_index.py`: regenerates the Chinese and English index tables in reverse chronological order
- `templates/早报模板.md`: fixed section layout and writing rules

## Disclaimer

All content is compiled from public information and is for research reference only. It does not constitute investment advice. Markets carry risk; decisions require caution.
