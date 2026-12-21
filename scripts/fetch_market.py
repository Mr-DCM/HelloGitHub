#!/usr/bin/env python3
"""早报数据采集：一次性拉取指数、涨跌分布、涨停池、行业板块资金、两融、北向、期货汇率并输出 Markdown。

用法:
    python3 scripts/fetch_market.py                # 基准日=最近一个已收盘交易日
    python3 scripts/fetch_market.py --date 20261218
    python3 scripts/fetch_market.py --refresh      # 强制重新抓取
    python3 scripts/fetch_market.py --max-age 6    # 缓存可用时长（小时），0=不复用
    python3 scripts/fetch_market.py --json         # 额外输出 JSON

仅依赖 Python 标准库，数据源均为公开行情接口。
"""
import argparse
import gzip
import io
import json
import os
import sys
import time
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CACHE_DIR = os.path.join(ROOT, ".cache")
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36"
TIMEOUT = 10


def http_get(url, headers=None, timeout=TIMEOUT, retries=2, encoding=None):
    """GET 请求，带重试；返回 str。失败返回 None。"""
    hdrs = {"User-Agent": UA, "Accept-Encoding": "gzip, deflate"}
    if headers:
        hdrs.update(headers)
    last = None
    for i in range(retries + 1):
        try:
            req = urllib.request.Request(url, headers=hdrs)
            with urllib.request.urlopen(req, timeout=timeout) as r:
                raw = r.read()
                if r.headers.get("Content-Encoding") == "gzip":
                    raw = gzip.decompress(raw)
            return raw.decode(encoding or "utf-8", errors="ignore")
        except Exception as e:  # noqa: BLE001
            last = e
            time.sleep(0.3 * (i + 1))
    print(f"[warn] GET failed: {url} ({last})", file=sys.stderr)
    return None


def to_float(v, nd=2):
    try:
        return round(float(v), nd)
    except (TypeError, ValueError):
        return None


# ---------------------------------------------------------------- 行情快照
INDEX_CODES = [
    ("sh000001", "上证指数"), ("sz399001", "深证成指"), ("sz399006", "创业板指"),
    ("sh000688", "科创50"), ("bj899050", "北证50"),
    ("hkHSI", "恒生指数"), ("hkHSTECH", "恒生科技"), ("hkHSCEI", "国企指数"),
    ("usDJI", "道琼斯"), ("usIXIC", "纳斯达克"), ("usINX", "标普500"),
]


def fetch_quotes(codes):
    """腾讯行情接口，批量返回 {code: {name, price, pct, change, time}}。"""
    out = {}
    url = "https://qt.gtimg.cn/q=" + ",".join(codes)
    txt = http_get(url, encoding="gbk")
    if not txt:
        return out
    for line in txt.strip().split("\n"):
        if "=" not in line:
            continue
        left, body = line.split("=", 1)
        code = left.replace("v_", "").strip()
        p = body.strip().strip('";').split("~")
        if len(p) < 33:
            continue
        out[code] = {
            "name": p[1], "price": to_float(p[3]), "pct": to_float(p[32]),
            "change": to_float(p[31]), "time": p[30],
        }
    return out


def fetch_futures():
    """腾讯外盘期货（逗号分隔）+ 新浪A50与离岸人民币。"""
    out = []
    t = "https://qt.gtimg.cn/q=hf_CL,hf_OIL,hf_GC,hf_SI,hf_CAD"
    txt = http_get(t, encoding="gbk")
    if txt:
        for line in txt.strip().split("\n"):
            if "=" not in line:
                continue
            left, body = line.split("=", 1)
            p = body.strip().strip('";').split(",")
            if len(p) < 14:
                continue
            out.append({
                "code": left.replace("v_", "").strip(), "name": p[13],
                "price": to_float(p[0], 3), "pct": to_float(p[1]),
                "time": f"{p[12]} {p[6]}",
            })
    s = "https://hq.sinajs.cn/list=hf_CHA50CFD,fx_susdcnh"
    txt = http_get(s, headers={"Referer": "https://finance.sina.com.cn/"}, encoding="gbk")
    if txt:
        for line in txt.strip().split("\n"):
            if '="' not in line:
                continue
            left, body = line.split("=", 1)
            code = left.replace("var hq_str_", "").strip()
            p = body.strip().strip('";').split(",")
            if code == "hf_CHA50CFD" and len(p) > 12:
                price = to_float(p[0])
                prev = to_float(p[7])
                pct = round((price / prev - 1) * 100, 2) if price and prev else None
                out.append({"code": code, "name": "富时A50期货", "price": price,
                            "pct": pct, "time": p[6]})
            elif code == "fx_susdcnh" and len(p) > 10:
                price = to_float(p[1], 4)
                chg = to_float(p[10], 4)
                pct = round(chg / (price - chg) * 100, 2) if price and chg is not None and (price - chg) else None
                out.append({"code": code, "name": "离岸人民币", "price": price,
                            "pct": pct, "change": chg, "time": p[0]})
    return out


# ---------------------------------------------------------------- 历史K线
KLINE_URL = "https://proxy.finance.qq.com/ifzqgtimg/appstock/app/newfqkline/get?param={code},day,,,{n},qfq"


def fetch_kline(code, n=4):
    """返回 [{date, open, close, high, low, vol, amount(万元)}]（升序）。"""
    txt = http_get(KLINE_URL.format(code=code, n=n))
    if not txt:
        return []
    try:
        d = json.loads(txt)["data"]
        k = list(d)[0]
        rows = d[k].get("qfqday") or d[k].get("day") or []
    except Exception:  # noqa: BLE001
        return []
    out = []
    for r in rows:
        if len(r) < 9:
            continue
        out.append({
            "date": r[0], "open": to_float(r[1]), "close": to_float(r[2]),
            "high": to_float(r[3]), "low": to_float(r[4]),
            "vol": to_float(r[5], 0), "amount": to_float(r[8]),  # 万元
        })
    return out


def trade_calendar_from_kline():
    """用上证指数日K线得到最近若干个交易日（升序）。"""
    return [r["date"] for r in fetch_kline("sh000001", n=6)]


# ---------------------------------------------------------------- 涨停/炸板/跌停池
EM_UT = "7eea3edcaed734bea9cbfc24409ed989"
POOL_URL = ("https://push2ex.eastmoney.com/getTopic{kind}Pool?ut=" + EM_UT
            + "&dpt=wz.ztzt&Pageindex=0&pagesize=200&sort={sort}&date={date}")


def fetch_pool(kind, date, sort="fbt%3Aasc"):
    """kind: ZT / ZB / DT。返回 (total, [rows])。"""
    txt = http_get(POOL_URL.format(kind=kind, sort=sort, date=date))
    if not txt:
        return None, []
    try:
        d = json.loads(txt)["data"]
        return d["tc"], d["pool"] or []
    except Exception:  # noqa: BLE001
        return None, []


def fetch_zdfenbu(date):
    """涨跌家数分布（仅最近交易日有效）。"""
    url = (f"https://push2ex.eastmoney.com/getTopicZDFenBu?ut={EM_UT}&dpt=wz.ztzt&date={date}")
    txt = http_get(url)
    if not txt:
        return None
    try:
        d = json.loads(txt)["data"]
        if d.get("qdate") != int(date):
            return None
        fb = {int(list(x)[0]): list(x.values())[0] for x in d["fenbu"]}
        return {"up": sum(v for k, v in fb.items() if k > 0),
                "down": sum(v for k, v in fb.items() if k < 0),
                "flat": fb.get(0, 0)}
    except Exception:  # noqa: BLE001
        return None


# ---------------------------------------------------------------- 两融与北向
DC = "https://datacenter-web.eastmoney.com/api/data/v1/get"


def fetch_margin():
    """最新两融（融资余额等）。"""
    q = urllib.parse.urlencode({
        "reportName": "RPTA_RZRQ_LSHJ", "columns": "ALL", "pageNumber": 1,
        "pageSize": 1, "sortColumns": "DIM_DATE", "sortTypes": -1})
    txt = http_get(f"{DC}?{q}")
    if not txt:
        return None
    try:
        return json.loads(txt)["result"]["data"][0]
    except Exception:  # noqa: BLE001
        return None


def fetch_northbound():
    """沪深股通成交额（沪=001、深=003），返回列表。"""
    out = []
    for t in ("001", "003"):
        q = urllib.parse.urlencode({
            "reportName": "RPT_MUTUAL_DEAL_HISTORY", "columns": "ALL",
            "pageNumber": 1, "pageSize": 1, "sortColumns": "TRADE_DATE",
            "sortTypes": -1, "filter": f'(MUTUAL_TYPE="{t}")'})
        txt = http_get(f"{DC}?{q}")
        if not txt:
            continue
        try:
            r = json.loads(txt)["result"]["data"][0]
            out.append({"type": t, "date": r["TRADE_DATE"][:10],
                        "deal_amt": r.get("DEAL_AMT"), "idx_close": r.get("INDEX_CLOSE_PRICE")})
        except Exception:  # noqa: BLE001
            continue
    return out


# ---------------------------------------------------------------- 行业板块涨跌与主力资金
def _dc_get(params, retries=3):
    """东财数据中心 GET，遇到限流/空结果重试。返回 JSON dict 或 None。"""
    url = f"{DC}?{urllib.parse.urlencode(params)}"
    for i in range(retries):
        txt = http_get(url, retries=0)
        if txt:
            try:
                d = json.loads(txt)
                if d.get("result"):
                    return d
            except Exception:  # noqa: BLE001
                pass
        time.sleep(0.8 * (i + 1))
    return None


def fetch_industry_flow(date):
    """行业板块涨跌幅与主力净流入（东财行业资金流报表，含申万口径行业名）。

    返回 {date, rows: [{name, pct, net_inflow}]}，net_inflow 单位亿元；失败返回 None。
    """
    cols = "BOARD_CODE,BOARD_NAME,TRADE_DATE,CHANGE_RATE,NET_INFLOW"
    first = _dc_get({"reportName": "RPT_INDUSTRY_FUNDFLOW", "columns": cols,
                     "pageNumber": 1, "pageSize": 1, "sortColumns": "TRADE_DATE",
                     "sortTypes": -1})
    if not first:
        return None
    latest = first["result"]["data"][0]["TRADE_DATE"][:10]
    rows, page = [], 1
    while page <= 6:
        d = _dc_get({"reportName": "RPT_INDUSTRY_FUNDFLOW", "columns": cols,
                     "pageNumber": page, "pageSize": 100,
                     "sortColumns": "NET_INFLOW", "sortTypes": -1,
                     "filter": f"(TRADE_DATE='{latest}')"})
        if not d:
            break
        data = d["result"]["data"]
        rows.extend(data)
        if len(data) < 100:
            break
        page += 1
    if not rows:
        return None
    out = [{"name": r["BOARD_NAME"], "pct": to_float(r.get("CHANGE_RATE")),
            "net_inflow": round((r.get("NET_INFLOW") or 0) / 1e8, 2)} for r in rows]
    return {"date": latest, "rows": out}


def fetch_industry_flow_fallback():
    """降级方案：新浪行业板块涨跌幅（无主力资金）。返回 {date: None, rows:[...]}。"""
    txt = http_get("https://vip.stock.finance.sina.com.cn/q/view/newSinaHy.php",
                   headers={"Referer": "https://finance.sina.com.cn/"}, encoding="gbk")
    if not txt:
        return None
    rows = []
    try:
        raw = txt[txt.index("{"): txt.rindex("}") + 1]
        for v in json.loads(raw).values():
            p = v.split(",")
            if len(p) < 7:
                continue
            rows.append({"name": p[1], "pct": to_float(p[5]), "net_inflow": None})
    except Exception:  # noqa: BLE001
        return None
    return {"date": None, "rows": rows} if rows else None


# ---------------------------------------------------------------- 日期与缓存
def prev_trade_date(today=None):
    """最近一个已收盘交易日（YYYY-MM-DD）。含当日15:00后视为已收盘。"""
    cal = trade_calendar_from_kline()
    if not cal:
        return None
    now = time.localtime()
    today_s = time.strftime("%Y-%m-%d", now)
    if cal and cal[-1] == today_s:
        return cal[-1] if now.tm_hour >= 15 else (cal[-2] if len(cal) > 1 else cal[-1])
    return cal[-1]


def cache_path(name):
    os.makedirs(CACHE_DIR, exist_ok=True)
    return os.path.join(CACHE_DIR, name)


def _fetch_all_parallel(date_compact):
    """并发抓取全部数据块，显著缩短整体耗时。"""
    codes = [c for c, _ in INDEX_CODES]

    def klines():
        with ThreadPoolExecutor(6) as ex:
            return {c: r for c, r in zip(codes, ex.map(lambda c: fetch_kline(c, n=5), codes))}

    with ThreadPoolExecutor(8) as ex:
        f_quotes = ex.submit(fetch_quotes, codes)
        f_klines = ex.submit(klines)
        f_zt = ex.submit(fetch_pool, "ZT", date_compact)
        f_zb = ex.submit(fetch_pool, "ZB", date_compact)
        f_dt = ex.submit(fetch_pool, "DT", date_compact, "fund%3Aasc")
        f_margin = ex.submit(fetch_margin)
        f_north = ex.submit(fetch_northbound)
        f_fut = ex.submit(fetch_futures)
        f_flow = ex.submit(fetch_industry_flow, date_compact)
        f_flow_fb = ex.submit(fetch_industry_flow_fallback)
        zdfb = fetch_zdfenbu(date_compact)
        quotes = f_quotes.result()
        kl = f_klines.result()
        zt_tc, zt = f_zt.result()
        zb_tc, zb = f_zb.result()
        dt_tc, dt = f_dt.result()
        margin = f_margin.result()
        north = f_north.result()
        fut = f_fut.result()
        flow = f_flow.result()
        flow_fb = f_flow_fb.result()
    return {"quotes": quotes, "klines": kl, "zt_tc": zt_tc, "zt": zt,
            "zb_tc": zb_tc, "zb": zb, "dt_tc": dt_tc, "dt": dt,
            "zdfenbu": zdfb, "margin": margin, "northbound": north,
            "futures": fut, "industry_flow": flow or flow_fb}


def load_snapshot(date=None, refresh=False, max_age=6):
    """返回 (base_date, data)；data 结构见 main()。供 run_daily.py 复用。"""
    base = date or prev_trade_date()
    if not base:
        return None, None
    if len(base) == 8:
        base = f"{base[:4]}-{base[4:6]}-{base[6:8]}"
    date_compact = base.replace("-", "")
    snap = cache_path(f"raw-{date_compact}.json")
    if (os.path.exists(snap) and not refresh and max_age > 0
            and time.time() - os.path.getmtime(snap) < max_age * 3600):
        return base, json.load(open(snap))
    data = {"date": base, **_fetch_all_parallel(date_compact),
            "generated": time.strftime("%Y-%m-%d %H:%M:%S")}
    json.dump(data, open(snap, "w"), ensure_ascii=False)
    return base, data


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--date", help="基准日 YYYYMMDD")
    ap.add_argument("--refresh", action="store_true")
    ap.add_argument("--max-age", type=float, default=6,
                    help="缓存有效小时数（默认 6；0 表示不复用）")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    base, data = load_snapshot(args.date, refresh=args.refresh, max_age=args.max_age)
    if not data:
        print("无法确定基准交易日", file=sys.stderr)
        return 1
    print(f"# 基准交易日: {base}  (缓存目录 {CACHE_DIR})\n")
    render(data)
    if args.json:
        print(json.dumps(data, ensure_ascii=False)[:2000])
    return 0


def row_on(rows, date):
    for r in reversed(rows or []):
        if r["date"] == date:
            return r
    return None


def fmt_fbt(v):
    """封板时间 92500 -> 09:25。"""
    try:
        s = str(int(v)).zfill(6)
        return f"{s[:2]}:{s[2:4]}"
    except (TypeError, ValueError):
        return "—"



def render(data):
    date = data["date"]
    out = []
    add = out.append

    add(f"## A. 指数收盘（基准日 {date}）\n")
    add("| 指数 | 点位 | 涨跌幅 | 涨跌点 | 成交额(亿) |")
    add("| --- | --- | --- | --- | --- |")
    for code, name in INDEX_CODES:
        rows = data["klines"].get(code) or []
        cur = row_on(rows, date)
        if cur is None:
            continue
        idx = rows.index(cur)
        prev = rows[idx - 1]["close"] if idx > 0 else None
        pct = round((cur["close"] / prev - 1) * 100, 2) if prev else None
        chg = round(cur["close"] - prev, 2) if prev else None
        amt = cur.get("amount")
        # 美股K线第9列非成交额口径，统一置空
        show_amt = not code.startswith("us")
        amt_yi = round(amt / 1e4, 1) if (show_amt and amt and amt > 0) else None
        add(f"| {name} | **{cur['close']}** | **{pct:+.2f}%** | {chg:+.2f} | "
            f"{amt_yi if amt_yi is not None else '—'} |")

    add("\n## B. 涨跌分布（快照）\n")
    z = data.get("zdfenbu")
    if z:
        add(f"- 上涨 **{z['up']}** / 下跌 **{z['down']}** / 平盘 {z['flat']}（全A口径，申万分布接口）")
    else:
        add("- 当日非最新交易日，涨跌分布接口不可用 [数据缺失]")

    add("\n## C. 涨停 / 炸板 / 跌停\n")
    zt, zb, dt = data.get("zt") or [], data.get("zb") or [], data.get("dt") or []
    add(f"- 涨停 **{data.get('zt_tc')}** 家 · 炸板 **{data.get('zb_tc')}** 家 · 跌停 **{data.get('dt_tc')}** 家")
    if data.get("zt_tc") and data.get("zb_tc") is not None:
        denom = (data["zt_tc"] or 0) + (data["zb_tc"] or 0)
        if denom:
            add(f"- 封板率 **{(data['zt_tc'] / denom * 100):.1f}%**"
                f"（炸板率 {(data['zb_tc'] / denom * 100):.1f}%）")
    lb = [x for x in zt if x.get("lbc", 1) >= 2]
    add(f"- 连板（≥2板）**{len(lb)}** 只，最高 **{max([x.get('lbc', 1) for x in zt] or [0])}** 板")

    add("\n### 连板梯队\n")
    add("| 股票 | 连板 | 题材 | 封板时间 | 封单额(万) | 换手% | 几日几板 |")
    add("| --- | --- | --- | --- | --- | --- | --- |")
    for x in sorted(lb, key=lambda r: (-r.get("lbc", 0), r.get("fbt", 0))):
        zj = x.get("zttj") or {}
        add(f"| {x['n']} ({x['c']}) | **{x.get('lbc')}板** | {x.get('hybk', '—')} | "
            f"{fmt_fbt(x.get('fbt'))} | {round((x.get('fund') or 0) / 1e4, 1)} | "
            f"{(x.get('hs') or 0):.1f} | {zj.get('days', '—')}天{zj.get('ct', '—')}板 |")

    add("\n### 首板（按封板时间前 10）\n")
    first = [x for x in zt if x.get("lbc", 1) == 1]
    add("| 股票 | 题材 | 封板时间 | 封单额(万) | 换手% |")
    add("| --- | --- | --- | --- | --- |")
    for x in sorted(first, key=lambda r: r.get("fbt", 0))[:10]:
        add(f"| {x['n']} ({x['c']}) | {x.get('hybk', '—')} | {fmt_fbt(x.get('fbt'))} | "
            f"{round((x.get('fund') or 0) / 1e4, 1)} | {(x.get('hs') or 0):.1f} |")

    if zb:
        add("\n### 炸板股\n")
        add("| 股票 | 题材 | 最高涨幅% |")
        add("| --- | --- | --- |")
        for x in sorted(zb, key=lambda r: -(r.get("zdp") or 0))[:8]:
            add(f"| {x['n']} ({x['c']}) | {x.get('hybk', '—')} | {(x.get('zdp') or 0):.2f} |")
    if dt:
        add("\n### 跌停股\n")
        add("| 股票 | 题材 | 跌幅% | 封单(万) |")
        add("| --- | --- | --- | --- |")
        for x in dt[:10]:
            add(f"| {x['n']} ({x['c']}) | {x.get('hybk', '—')} | {(x.get('zdp') or 0):.2f} | "
                f"{round((x.get('fund') or 0) / 1e4, 1)} |")

    add("\n## D. 两融\n")
    m = data.get("margin") or {}
    if m:
        add(f"- {m.get('DIM_DATE', '')[:10]} 融资余额 **{m.get('RZYE', 0) / 1e8:.2f} 亿元**，"
            f"净买入 **{m.get('RZJME', 0) / 1e8:+.2f} 亿元**，两融余额 **{m.get('RZRQYE', 0) / 1e8:.2f} 亿元**")
    else:
        add("- [数据缺失] 两融接口未返回")

    add("\n## E. 北向成交额口径\n")
    nb = data.get("northbound") or []
    if nb:
        # 接口 DEAL_AMT 字段除以 100 得亿元（与交易所披露的 929.78 亿/905.95 亿一致）
        yi = lambda v: (v or 0) / 100  # noqa: E731
        total = sum(yi(x.get("deal_amt")) for x in nb)
        parts = " + ".join(f"{'沪' if x['type']=='001' else '深'}股通 {yi(x['deal_amt']):.2f}亿"
                           for x in nb)
        add(f"- {nb[0]['date']}：{parts} = 合计 **{total:.2f} 亿元**（交易所披露口径）")
    else:
        add("- [数据缺失] 北向成交额接口未返回")

    add("\n## F. 期货与汇率（快照，非收盘价者需人工核对）\n")
    add("| 品种 | 最新价 | 涨跌幅 | 时间 |")
    add("| --- | --- | --- | --- |")
    for f in data.get("futures") or []:
        pct = f.get("pct")
        add(f"| {f['name']} | **{f['price']}** | "
            f"{f'{pct:+.2f}%' if pct is not None else '—'} | {f.get('time', '—')} |")

    add("\n## G. 行业板块涨跌与主力资金\n")
    fl = data.get("industry_flow")
    if fl and fl.get("rows"):
        rows = fl["rows"]
        has_net = any(r.get("net_inflow") is not None for r in rows)
        tag = f"（{fl['date']}，东财行业资金流口径）" if fl.get("date") else "（新浪行业板块口径，主力资金 [数据缺失]）"
        add(f"- 覆盖行业 **{len(rows)}** 个{tag}")
        by_pct = sorted([r for r in rows if r.get("pct") is not None], key=lambda r: -r["pct"])
        if by_pct:
            add("\n### 涨幅前 10\n")
            add("| 行业 | 涨跌幅 | 主力净流入(亿) |")
            add("| --- | --- | --- |")
            for r in by_pct[:10]:
                net = f"{r['net_inflow']:+.2f}" if r.get("net_inflow") is not None else "—"
                add(f"| {r['name']} | **{r['pct']:+.2f}%** | {net} |")
            add("\n### 跌幅前 10\n")
            add("| 行业 | 涨跌幅 | 主力净流入(亿) |")
            add("| --- | --- | --- |")
            for r in by_pct[-10:][::-1]:
                net = f"{r['net_inflow']:+.2f}" if r.get("net_inflow") is not None else "—"
                add(f"| {r['name']} | **{r['pct']:+.2f}%** | {net} |")
        if has_net:
            by_net = sorted([r for r in rows if r.get("net_inflow") is not None],
                            key=lambda r: -r["net_inflow"])
            add("\n### 主力净流入前 10\n")
            add("| 行业 | 主力净流入(亿) | 涨跌幅 |")
            add("| --- | --- | --- |")
            for r in by_net[:10]:
                pct = f"{r['pct']:+.2f}%" if r.get("pct") is not None else "—"
                add(f"| {r['name']} | **{r['net_inflow']:+.2f}** | {pct} |")
            add("\n### 主力净流出前 10\n")
            add("| 行业 | 主力净流入(亿) | 涨跌幅 |")
            add("| --- | --- | --- |")
            for r in by_net[-10:][::-1]:
                pct = f"{r['pct']:+.2f}%" if r.get("pct") is not None else "—"
                add(f"| {r['name']} | **{r['net_inflow']:+.2f}** | {pct} |")
    else:
        add("- [数据缺失] 行业板块接口未返回（东财/新浪均失败，请人工核对）")

    print("\n".join(out))


if __name__ == "__main__":
    sys.exit(main())


