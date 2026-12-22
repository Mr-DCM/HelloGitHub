<p align="center">
  <strong>FinancialEarlyNews</strong>
  <br>A 股金融早报 · 每个交易日开盘前，读懂市场的七个切面
  <br>中文 | <a href="README_en.md">English</a>
</p>

<p align="center">
  <a href="https://github.com/Mr-DCM/HelloGitHub/stargazers"><img src="https://img.shields.io/github/stars/Mr-DCM/HelloGitHub.svg?style=popout-square" alt="GitHub stars"></a>
  <a href="https://github.com/Mr-DCM/HelloGitHub/commits/master"><img src="https://img.shields.io/github/last-commit/Mr-DCM/HelloGitHub.svg?style=popout-square" alt="Last commit"></a>
  <img src="https://img.shields.io/badge/Trading%20Days-Mon--Fri-0a7d5a.svg?style=popout-square" alt="Trading days">
  <img src="https://img.shields.io/badge/Format-Markdown-lightgrey.svg?style=popout-square" alt="Format">
</p>

## 简介

**FinancialEarlyNews** 在每个交易日开盘前，把过去两个交易日到当日 09:00 之间的重要财经信息，整理成一份结构固定的 A 股金融早报。宏观政策、隔夜外盘、盘面复盘、机会与风险、热门个股、公司要闻与操盘策略，一份看清。

- **交易日更新** — 仅在 A 股开市日发布，休市跳过
- **结构固定** — 七大板块，读一次就知道去哪里找
- **标注严谨** — 方向与重要度双标签，数据双源交叉，口径差异显式说明
- **纯文本归档** — Markdown 存储，按月份分目录（如 `FinancialEarlyNews/2026-12/`），可检索、可对比、可长期回溯

## 内容板块

| # | 板块 | 内容 |
| --- | --- | --- |
| 一 | 宏观经济新闻 | 国内政策与经济数据、国际要闻与地缘动态 |
| 二 | 隔夜全球市场走势 | 美股、港股、中概股、期货汇率与商品 |
| 三 | 国内股市 | 大盘回顾、短线情绪周期、板块轮动、ETF 与资金流向 |
| 四 | 机会方面 | 政策驱动、产业趋势、事件驱动与题材主线 |
| 五 | 热门股票 | 连板梯队、首板、反包、跌停弱势股与龙虎榜动向 |
| 六 | 公司要闻 | 业绩经营数据与重大公告 |
| 七 | 操盘策略 | 核心逻辑、关注方向、风险提示、仓位与时间窗口 |

## 阅读约定

- 🟢 利好 · 🔴 利空 · ⚪ 中性
- 🔥 重点 · ⭐ 关注 · 📌 一般
- `[陈旧]` 数据非当日 · `[数据缺失]` 无法获取

## 数据说明

数据以财联社、金十、同花顺、彭博、巨潮资讯、沪深交易所等公开渠道为主，关键指数与成交额至少双源交叉验证；市场情绪与连板原因区分已确证事实与推测；北向资金采用成交额口径。存在口径差异或数据缺失时均显式标注，不以推测替代事实。

## 自动化与校验

仅依赖 Python 3 标准库，无需安装第三方包。

```bash
# 1. 采集行情（指数/涨跌分布/涨停池/行业资金/两融/北向/期货汇率），默认复用 6 小时内缓存
python3 scripts/fetch_market.py

# 2. 生成当日早报骨架：定量表格自动填好，只需补写分析段落与新闻
python3 scripts/run_daily.py draft

# 3. 严格校验（零 ERROR 零 WARN）→ 提交推送
python3 scripts/run_daily.py finalize

# 日常检查：严格校验全部早报
python3 scripts/run_daily.py check

# 4. 本地预览：构建离线 HTML 阅读站点（可加 --open 直接打开）
python3 scripts/run_daily.py site --open
```

- `scripts/fetch_market.py`：并发抓取并缓存到 `.cache/`，支持 `--date`、`--refresh`、`--max-age`、`--json`
- `scripts/run_daily.py`：`draft` / `finalize` / `check` / `site`，一键串联采集、校验、发布与预览
- `scripts/check_report.py`：七大板块、标签、表格、来源标注、占位符、月份目录与体量校验，支持 `--all`、`--strict`
- `scripts/build_site.py`：把 `FinancialEarlyNews/*/*.md` 渲染成离线 HTML 站点，产物在 `FinancialEarlyNews/_site/`（已 `.gitignore`，不入库）
- `templates/早报模板.md`：固定板块与写作约束模板

早报按发布月份归档：`FinancialEarlyNews/YYYY-M/金融早报-YYYYMMDD.md`（月份不补零，如 `2026-12`、`2027-1`）。

### 本地预览

```bash
python3 scripts/build_site.py --open      # 或 python3 scripts/run_daily.py site --open
```

打开 `FinancialEarlyNews/_site/index.html`：按月份列出全部早报，支持关键字过滤；点进去是排版好的阅读页（表格、标签、上下期导航，自适应深色模式），**纯本地文件，不依赖网络或服务器**。`finalize` 推送后会自动重建一次站点。

## 免责声明

本仓库内容来源于公开信息，仅供研究参考，不构成投资建议。市场有风险，决策需谨慎。
