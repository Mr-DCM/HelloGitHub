#!/usr/bin/env python3
"""每日早报自动化：一键采集 → 生成骨架 → 校验 → 提交推送。

子命令:
    python3 scripts/run_daily.py draft [--date YYYYMMDD] [--bench YYYYMMDD] [--refresh]
        抓取最新行情并生成带占位符的早报骨架（定量表格已自动填好，只需补分析文字）
    python3 scripts/run_daily.py finalize [--date YYYYMMDD] [--no-push] [--message MSG]
        严格校验（零 ERROR 零 WARN）→ commit → push
    python3 scripts/run_daily.py check
        严格校验全部早报（不写文件、不提交）
    python3 scripts/run_daily.py site [--open]
        构建本地离线预览站点 FinancialEarlyNews/_site/index.html

早报按月份归档在 FinancialEarlyNews/YYYY-M/（如 2026-12、2027-1）。
设计目标：每次出报只抓一次数据、只让模型补写分析段落，骨架中的指数/两融/
涨停梯队/行业资金等定量内容自动填充，减少重复输出与 token 消耗。
"""
import argparse
import datetime
import glob
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

import fetch_market as fm  # noqa: E402

REPORT_DIR = os.path.join(ROOT, "FinancialEarlyNews")
WEEK = ["周一", "周二", "周三", "周四", "周五", "周六", "周日"]
TODO = "[待填]"


def weekday_cn(date_str):
    d = datetime.date.fromisoformat(date_str)
    return WEEK[d.weekday()]


def report_path(yyyymmdd):
    """FinancialEarlyNews/YYYY-M/金融早报-YYYYMMDD.md（月份不补零，如 2027-1）。"""
    month_dir = f"{yyyymmdd[:4]}-{int(yyyymmdd[4:6])}"
    return os.path.join(REPORT_DIR, month_dir, f"金融早报-{yyyymmdd}.md")


def find_report(date_arg=None):
    if date_arg:
        p = report_path(date_arg)
        return p if os.path.exists(p) else None
    files = sorted(glob.glob(os.path.join(REPORT_DIR, "*", "金融早报-*.md")))
    return files[-1] if files else None


def pct(v, signed=True):
    if v is None:
        return "—"
    return f"{v:+.2f}%" if signed else f"{v:.2f}%"


def kline_row(data, code, base):
    rows = data["klines"].get(code) or []
    cur = fm.row_on(rows, base) or (rows[-1] if rows else None)
    if not cur:
        return None
    idx = rows.index(cur)
    prev = rows[idx - 1]["close"] if idx > 0 else None
    p = round((cur["close"] / prev - 1) * 100, 2) if prev else None
    return {"date": cur["date"], "close": cur["close"], "pct": p, "row": cur}


def build_draft(base, data, report_date):
    """生成 7 大板块齐全、定量表格已填充、分析处为 [待填] 的骨架 Markdown。"""
    rd = datetime.date.fromisoformat(report_date)
    years, mons, days = rd.year, rd.month, rd.day
    bm, bd = int(base[5:7]), int(base[8:10])
    out = []
    a = out.append

    a(f"# 📅 **【{years}年{mons}月{days}日 金融早报】**\n")
    a(f"> **A股数据基准日：{bm}月{bd}日（{weekday_cn(base)}，最近一个已收盘交易日）**；"
      f"隔夜外盘为美东时间{bm}月{bd}日（{weekday_cn(base)}）收盘数据；"
      f"宏观与公司要闻覆盖{bm}月{bd}日—{mons}月{days}日开盘前。\n")
    a(f"🚀 **市场情绪：{TODO} | 趋势：{TODO}**")
    a(f"原因：{TODO}（来源 日期）。\n")

    # 一
    a("## 一、宏观经济新闻\n")
    a("### 国内政策与经济数据\n")
    a(f"- 🟢⭐ **{TODO}**：{TODO}（来源 日期）。\n")
    a("### 国际要闻与地缘动态\n")
    a(f"- 🟢⭐ **{TODO}**：{TODO}（来源 日期）。\n")

    # 二
    a("## 二、隔夜全球市场走势\n")
    a(f"### 美股收盘（美东时间{bm:02d}-{bd:02d}）\n")
    a("| 指数 | 收盘点位 | 涨跌幅 |")
    a("| --- | --- | --- |")
    for code, label in (("usDJI", "道琼斯工业指数"), ("usIXIC", "纳斯达克综合指数"),
                        ("usINX", "标普500指数")):
        r = kline_row(data, code, base)
        if r:
            a(f"| {label} | **{r['close']}** | **{pct(r['pct'])}** |")
        else:
            a(f"| {label} | [数据缺失] | [数据缺失] |")
    a("\n（来源：行情接口日K线，日期；待补充第二源交叉）\n")
    a(f"点评：{TODO}\n")

    a(f"### 港股收盘（{bm:02d}-{bd:02d}）\n")
    a("| 指数 | 收盘点位 | 涨跌幅 |")
    a("| --- | --- | --- |")
    for code, label in (("hkHSI", "恒生指数"), ("hkHSTECH", "恒生科技指数"),
                        ("hkHSCEI", "恒生中国企业指数")):
        r = kline_row(data, code, base)
        if r:
            a(f"| {label} | **{r['close']}** | **{pct(r['pct'])}** |")
        else:
            a(f"| {label} | [数据缺失] | [数据缺失] |")
    a("\n（来源：行情接口日K线，日期；待补充成交额与第二源）\n")
    a(f"点评：{TODO}\n")

    a(f"### 热门中概股（{bm:02d}-{bd:02d}美股）\n")
    a("| 名称 | 涨跌幅 | 核心催化剂 |")
    a("| --- | --- | --- |")
    a(f"| 纳斯达克中国金龙指数 | [数据缺失] | {TODO}（来源 日期） |")
    a(f"| {TODO} | {TODO} | {TODO}（来源 日期） |\n")
    a("（来源：待补充，日期）\n")

    a("### 期货、汇率与商品\n")
    a("| 品种 | 最新价 | 涨跌幅 | 备注 |")
    a("| --- | --- | --- | --- |")
    fut = data.get("futures") or []
    if fut:
        for f in fut:
            fpct = f"{f['pct']:+.2f}%" if f.get("pct") is not None else "—"
            a(f"| {f['name']} | **{f['price']}** | {fpct} | "
              f"快照 {f.get('time', '—')}，收盘价待核对 |")
    else:
        a("| [数据缺失] | — | — | 行情接口未返回 |")
    a("")

    # 三
    a(f"## 三、国内股市方面（基准日：{bm}月{bd}日）\n")
    a("### 大盘回顾\n")
    a("| 指数 | 收盘点位 | 涨跌幅 | 成交额 |")
    a("| --- | --- | --- | --- |")
    total_amt = 0.0
    for code, label in (("sh000001", "上证指数"), ("sz399001", "深证成指"),
                        ("sz399006", "创业板指"), ("sh000688", "科创50"),
                        ("bj899050", "北证50")):
        r = kline_row(data, code, base)
        if not r:
            a(f"| {label} | [数据缺失] | [数据缺失] | — |")
            continue
        amt = r["row"].get("amount")
        amt_yi = round(amt / 1e4, 2) if amt else None
        if code in ("sh000001", "sz399001") and amt_yi:
            total_amt += amt_yi
        a(f"| {label} | **{r['close']}** | **{pct(r['pct'])}** | "
          f"{f'{amt_yi}亿元' if amt_yi else '—'} |")
    a("\n（来源：行情接口日K线，日期；待补充第二源交叉）\n")
    a(f"- **成交额**：沪深两市**约{round(total_amt)}亿元**（行情接口日K线口径），较上一交易日"
      f"{TODO}（来源，日期）。")
    z = data.get("zdfenbu")
    if z:
        a(f"- **涨跌家数**：上涨**{z['up']}只**、下跌**{z['down']}只**、平盘{z['flat']}只"
          f"（东财涨跌分布接口，{base}）。")
    else:
        a(f"- **涨跌家数**：{TODO}（来源，日期）；[数据缺失] 分布接口非最新交易日不可用。")
    a(f"- **涨停与跌停**：涨停**{data.get('zt_tc')}家**、炸板**{data.get('zb_tc')}家**、"
      f"跌停**{data.get('dt_tc')}家**（东财涨停池接口，{base}）。")
    zt = data.get("zt") or []
    lb = [x for x in zt if x.get("lbc", 1) >= 2]
    a(f"- **连板与炸板**：连板股**{len(lb)}只**，最高**{max([x.get('lbc', 1) for x in zt] or [0])}板**"
      f"（涨停池接口，{base}）。")
    a(f"- **盘面特征**：{TODO}（来源，日期）。")
    m = data.get("margin") or {}
    if m:
        a(f"- **两融**：截至{m.get('DIM_DATE', '')[:10]}，融资余额**{m.get('RZYE', 0) / 1e8:.2f}亿元**，"
          f"单日净买入**{m.get('RZJME', 0) / 1e8:+.2f}亿元**，两融余额**{m.get('RZRQYE', 0) / 1e8:.2f}亿元**"
          f"（东财两融接口，{base}）。\n")
    else:
        a(f"- **两融**：[数据缺失] 两融接口未返回（来源，日期）。\n")

    a("### 短线情绪周期监测\n")
    a(f"- **连板晋级率**：{TODO}（来源，日期）。")
    zt_tc, zb_tc = data.get("zt_tc") or 0, data.get("zb_tc") or 0
    if zt_tc + zb_tc:
        a(f"- **炸板率**：{zb_tc}炸板/（{zt_tc}涨停+{zb_tc}炸板）=**{zb_tc / (zt_tc + zb_tc) * 100:.1f}%**，"
          f"封板率**{zt_tc / (zt_tc + zb_tc) * 100:.1f}%**（涨停池接口，{base}）。")
    a(f"- **空间板高度**：最高**{max([x.get('lbc', 1) for x in zt] or [0])}板**（涨停池接口，{base}）。")
    a(f"- **情绪定性**：{TODO}。\n")

    a(f"### 板块轮动（{bm:02d}-{bd:02d}）\n")
    fl = data.get("industry_flow") or {}
    rows = fl.get("rows") or []
    by_pct = sorted([r for r in rows if r.get("pct") is not None], key=lambda r: -r["pct"])
    a("**领涨板块（东财行业口径）：**\n")
    for r in by_pct[:5]:
        net = f"，主力净流入{r['net_inflow']:+.2f}亿" if r.get("net_inflow") is not None else ""
        a(f"- **{r['name']}（{pct(r['pct'])}）**{net}：**催化确证**——{TODO}（来源，日期）。")
    a("\n**领跌板块：**\n")
    for r in by_pct[-5:][::-1]:
        net = f"，主力净流出{abs(r['net_inflow']):.2f}亿" if r.get("net_inflow") is not None else ""
        a(f"- **{r['name']}（{pct(r['pct'])}）**{net}：{TODO}（来源，日期）。")
    a(f"\n**资金高低切换路径**：{TODO} → {TODO}（来源，日期）。\n")

    a(f"### ETF涨跌幅前三（{bm:02d}-{bd:02d}）\n")
    a("| 方向 | 代表品种 | 表现 | 驱动 |")
    a("| --- | --- | --- | --- |")
    a(f"| 涨幅第一 | {TODO} | **{TODO}** | —（来源 日期） |")
    a(f"| 涨幅第二 | {TODO} | **{TODO}** | —（来源 日期） |")
    a(f"| 涨幅第三 | {TODO} | — | —（来源 日期） |")
    a(f"| 境内股票ETF涨幅前三 | {TODO} | **{TODO}** | —（来源 日期） |")
    a(f"| 跌幅前三 | {TODO} | **{TODO}** | —（来源 日期） |\n")
    a("（来源：待补充，日期）\n")

    a("### 资金流向\n")
    nb = data.get("northbound") or []
    if nb:
        yi = lambda v: (v or 0) / 100  # noqa: E731
        parts = "、".join(f"{'沪' if x['type'] == '001' else '深'}股通**{yi(x['deal_amt']):.2f}亿元**"
                          for x in nb)
        a(f"- **北向资金（注：实时净买卖数据已停止披露，本报告采用成交额口径）**：{nb[0]['date']}"
          f"北向成交额**{sum(yi(x['deal_amt']) for x in nb):.2f}亿元**，其中{parts}"
          f"（交易所披露，{nb[0]['date']}）。")
    else:
        a(f"- **北向资金**：[数据缺失] 接口未返回（来源，日期）。")
    if rows:
        by_net = sorted([r for r in rows if r.get("net_inflow") is not None],
                        key=lambda r: -r["net_inflow"])
        if by_net:
            top = "、".join(f"**{r['name']}{r['net_inflow']:+.2f}亿**" for r in by_net[:5])
            bot = "、".join(f"**{r['name']}{r['net_inflow']:+.2f}亿**" for r in by_net[-5:][::-1])
            a(f"- **行业主力资金**（东财行业资金流接口，{fl.get('date') or base}）："
              f"净流入前五——{top}；净流出前五——{bot}。")
    a(f"- **主力净流入居前个股**（来源 日期）：{TODO}。")
    a(f"- **龙虎榜北向席位动向**（来源 日期）：{TODO}。\n")

    # 四
    a("## 四、机会方面\n")
    a("### 政策驱动机会\n")
    a(f"- 🟢⭐ **{TODO}**：{TODO}（来源 日期）。\n")
    a("### 产业趋势机会\n")
    a(f"- 🟢⭐ **{TODO}**：{TODO}（来源 日期）。\n")
    a("### 事件驱动机会\n")
    a(f"- 🟢📌 **{TODO}**：{TODO}（来源 日期）。\n")
    a("### 题材主线梳理\n")
    a(f"**主线一：{TODO}**")
    a(f"- 龙头与梯队：{TODO}。")
    a(f"- 炒作逻辑演绎：{TODO}（**确证**/ **推测**）。")
    a(f"- 后续催化与风险：{TODO}。\n")

    # 五
    a(f"## 五、热门股票（基准日：{bm}月{bd}日）\n")
    a("### 连板梯队与题材梳理（按高度从高到低）\n")
    a("| 股票 | 连板高度 | 题材归属 | 炒作原因 | 封板质量 |")
    a("| --- | --- | --- | --- | --- |")
    for x in sorted(lb, key=lambda r: (-r.get("lbc", 0), r.get("fbt", 0)))[:12]:
        zj = x.get("zttj") or {}
        a(f"| {x['n']}（{x['c']}） | **{x.get('lbc')}板** | {x.get('hybk', '—')} | "
          f"{TODO}（**确证**/ **推测**） | {fm.fmt_fbt(x.get('fbt'))}封板，"
          f"封单{round((x.get('fund') or 0) / 1e4, 1)}万，换手{(x.get('hs') or 0):.1f}%，"
          f"{zj.get('days', '—')}天{zj.get('ct', '—')}板 |")
    a("")
    a("### 首板股精选\n")
    a("| 股票 | 题材 | 催化剂 | 封板质量 |")
    a("| --- | --- | --- | --- |")
    first = [x for x in zt if x.get("lbc", 1) == 1]
    for x in sorted(first, key=lambda r: r.get("fbt", 0))[:8]:
        a(f"| {x['n']}（{x['c']}） | {x.get('hybk', '—')} | {TODO}（**确证**/ **推测**） | "
          f"{fm.fmt_fbt(x.get('fbt'))}封板，封单{round((x.get('fund') or 0) / 1e4, 1)}万，"
          f"换手{(x.get('hs') or 0):.1f}% |")
    a("")
    a("### 反包股\n")
    a(f"- **{TODO}**：{TODO}（**确证**/ **推测**）。\n")
    a("### 跌停弱势股（风险提示）\n")
    dt = data.get("dt") or []
    if dt:
        for x in dt[:8]:
            a(f"- **{x['n']}（{x['c']}）**：{x.get('hybk', '—')}，跌幅**{(x.get('zdp') or 0):.2f}%**"
              f"（跌停池接口，{base}）。")
        a("")
    else:
        a(f"- {TODO}（来源 日期）。\n")
    a(f"### 龙虎榜机构与游资动向（{bm:02d}-{bd:02d}）\n")
    a(f"- **机构净买入**：{TODO}（来源 日期）。")
    a(f"- **游资/北向席位**：{TODO}（来源 日期）。\n")

    # 六
    a("## 六、公司要闻\n")
    a("### 业绩与经营数据\n")
    a(f"- 🟢⭐ **{TODO}**：{TODO}（业绩预告/快报，日期）。\n")
    a("### 重大公告（以巨潮资讯/交易所披露为准）\n")
    a(f"- 🟢⭐ **{TODO}**：{TODO}（公告，日期）。\n")

    # 七
    a("## 七、操盘策略\n")
    a(f"- **核心逻辑**：{TODO}。")
    a(f"- **关注方向**：1. {TODO}；2. {TODO}；3. {TODO}。")
    a(f"- **风险提示**：① {TODO}；② {TODO}。")
    a(f"- **仓位建议**：{TODO}，整体仓位参考区间**{TODO}成**。")
    a(f"- **重要时间窗口**：{TODO}。\n")
    a("**免责声明：本早报信息来源于公开渠道，仅供研究参考，不构成投资建议，市场有风险，决策需谨慎。**\n")
    return "\n".join(out)


def cmd_draft(args):
    report_date = args.date or time_today_compact()
    rd = datetime.date.fromisoformat(f"{report_date[:4]}-{report_date[4:6]}-{report_date[6:8]}")
    bench = args.bench
    if not bench:
        # 基准日默认取最近一个已收盘交易日
        bench = fm.prev_trade_date()
        if not bench:
            print("无法确定基准交易日", file=sys.stderr)
            return 1
        bench = bench.replace("-", "")
    _, data = fm.load_snapshot(bench, refresh=args.refresh, max_age=args.max_age)
    if not data:
        print("数据抓取失败", file=sys.stderr)
        return 1
    base = data["date"]
    path = report_path(report_date)
    if os.path.exists(path) and not args.force:
        print(f"[skip] 已存在 {os.path.relpath(path, ROOT)}（如需覆盖加 --force）")
        return 0
    os.makedirs(os.path.dirname(path), exist_ok=True)
    md = build_draft(base, data, f"{report_date[:4]}-{report_date[4:6]}-{report_date[6:8]}")
    open(path, "w", encoding="utf-8").write(md)
    lines = md.count("\n") + 1
    print(f"[draft] 已生成 {os.path.relpath(path, ROOT)}  ({lines} 行, 基准日 {base}, 报告日 {rd})")
    print("下一步：仅需替换 [待填] 处并补充新闻/公告文字，然后运行 finalize。")
    return 0


def time_today_compact():
    return datetime.date.today().strftime("%Y%m%d")


def run(cmd, **kw):
    print("$", " ".join(cmd))
    return subprocess.run(cmd, cwd=ROOT, **kw)


def cmd_check(_args):
    return run([sys.executable, "scripts/check_report.py", "--all", "--strict"]).returncode


def cmd_site(args):
    """构建本地离线预览站点（FinancialEarlyNews/_site/index.html）。"""
    cmd = [sys.executable, "scripts/build_site.py"]
    if getattr(args, "open", False):
        cmd.append("--open")
    return run(cmd).returncode


def cmd_finalize(args):
    path = find_report(args.date)
    if not path:
        print("[error] 未找到早报文件", file=sys.stderr)
        return 1
    print(f"[finalize] 目标: {os.path.relpath(path, ROOT)}")

    r1 = run([sys.executable, "scripts/check_report.py", path, "--strict"])
    if r1.returncode != 0:
        print("[abort] 校验未通过（需零 ERROR 零 WARN），已停止提交", file=sys.stderr)
        return 1

    run(["git", "add", "--", os.path.relpath(path, ROOT)])
    if run(["git", "diff", "--cached", "--quiet"]).returncode == 0:
        print("[finalize] 没有需要提交的改动")
    else:
        name = os.path.basename(path)
        msg = args.message or f"docs(report): 新增 {name[:-3]}"
        r3 = run(["git", "-c", "user.name=Mr-DCM",
                  "-c", "user.email=Mr-DCM@users.noreply.github.com",
                  "commit", "-m", msg])
        if r3.returncode != 0:
            print("[abort] git commit 失败", file=sys.stderr)
            return 1
    if args.no_push:
        print("[finalize] 已跳过推送（--no-push）")
    else:
        r4 = run(["git", "push", "origin", "HEAD:master"])
        if r4.returncode != 0:
            print("[abort] git push 失败", file=sys.stderr)
            return 1
        print("[finalize] 完成并已推送")
    run([sys.executable, "scripts/build_site.py"])
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)

    p1 = sub.add_parser("draft", help="抓取数据并生成早报骨架")
    p1.add_argument("--date", help="报告日期 YYYYMMDD（默认今天）")
    p1.add_argument("--bench", help="A股基准日 YYYYMMDD（默认最近已收盘交易日）")
    p1.add_argument("--refresh", action="store_true", help="强制重新抓取，不复用缓存")
    p1.add_argument("--max-age", type=float, default=6, help="缓存有效小时数（默认 6）")
    p1.add_argument("--force", action="store_true", help="覆盖已有早报")
    p1.set_defaults(func=cmd_draft)

    p2 = sub.add_parser("finalize", help="校验→提交→推送")
    p2.add_argument("--date", help="报告日期 YYYYMMDD（默认最新一份）")
    p2.add_argument("--no-push", action="store_true")
    p2.add_argument("--message", "-m", help="自定义 commit message")
    p2.set_defaults(func=cmd_finalize)

    p3 = sub.add_parser("check", help="严格校验全部早报")
    p3.set_defaults(func=cmd_check)

    p4 = sub.add_parser("site", help="构建本地离线预览站点（HTML）")
    p4.add_argument("--open", action="store_true", help="构建后用默认浏览器打开")
    p4.set_defaults(func=cmd_site)

    args = ap.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
