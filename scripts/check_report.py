#!/usr/bin/env python3
"""早报结构校验：落盘后、提交前运行。

用法:
    python3 scripts/check_report.py                       # 校验最新一份
    python3 scripts/check_report.py FinancialEarlyNews/2026-12/金融早报-20261221.md
    python3 scripts/check_report.py --all                 # 校验全部
    python3 scripts/check_report.py --strict              # 警告也视为失败
    python3 scripts/check_report.py --quiet               # 仅输出汇总

退出码: 0 = 通过; 1 = 存在错误（--strict 时含警告）; 2 = 文件不存在/未找到
"""
import argparse
import glob
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REPORT_DIR = os.path.join(ROOT, "FinancialEarlyNews")

SECTIONS = [
    ("一", "宏观经济"), ("二", "隔夜全球市场"), ("三", "国内股市"),
    ("四", "机会"), ("五", "热门股票"), ("六", "公司要闻"), ("七", "操盘策略"),
]
DIR_TAGS = "🟢🔴⚪"
IMP_TAGS = "🔥⭐📌"
CONTINUATION_PREFIXES = ("龙头", "炒作逻辑", "呼应连板", "主线", "板块逻辑",
                         "连板", "空间板", "情绪", "风险", "关注", "后续", "高位",
                         "北特", "皇台", "代码", "注：", "注:")

# 定量数据判定：出现金额/比例/点位等
QUANT_RE = re.compile(r"\d+(\.\d+)?\s*(万亿|亿元|亿|万|%|点|bp|美元|元|千瓦|家|只)")
# 来源标注
SOURCE_RE = re.compile(
    r"(来源|财联社|金十|同花顺|彭博|新华社|交易所|上交所|深交所|数据宝|Wind|东财|东方财富|"
    r"证券时报|证券日报|中证报|上证报|证券之星|21世纪|21财经|央视|财新|路透|格隆汇|界面|"
    r"36氪|新浪|人民网|经济日报|国际金融报|官网|公告|披露|统计|口径|业绩预告|快报|确证|"
    r"机构|券商|海关总署|统计局|财政部|央行|证监会|工信部|商务部|发改委|能源局|数据局|"
    r"移民管理局|TrendForce|CINNO|IDC|Counterpoint|Nasdaq|CNBC|OFweek|投中网|怀新财富|"
    r"上观新闻|中诚信托|粤开证券|AAStocks|Choice|龙虎榜|新闻|日报|晚报|早报)")
# 时间标注
DATE_RE = re.compile(
    r"(\d{1,2}-\d{1,2}|\d{1,2}月\d{1,2}日?|\d{1,2}日|\d{1,2}:\d{2}|今日|昨日|盘后|盘前|"
    r"晚间|早间|本周|上周|截至|当日|同日|日前|隔夜|此前)")
PLACEHOLDER_RE = re.compile(r"(\{\{|【待填|\[待填|<!--|TODO|TBD)")

MAX_BYTES = 45 * 1024
MAX_LINES = 330


class Report:
    def __init__(self, path):
        self.path = path
        self.errors = []
        self.warnings = []

    def err(self, msg):
        self.errors.append(msg)

    def warn(self, msg):
        self.warnings.append(msg)


def parse_args(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("files", nargs="*")
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--strict", action="store_true")
    ap.add_argument("--quiet", action="store_true")
    return ap.parse_args(argv)


def collect_files(args):
    if args.files:
        return args.files
    found = sorted(glob.glob(os.path.join(REPORT_DIR, "*", "金融早报-*.md")))
    if args.all:
        return found
    return found[-1:] if found else []


def iter_section_lines(lines):
    """yield (lineno_1based, section, line) 用于逐节检查。"""
    section = None
    for i, line in enumerate(lines, 1):
        m = re.match(r"^##\s*([一二三四五六七])、", line)
        if m:
            section = m.group(1)
            continue
        if line.startswith("## "):
            section = None
            continue
        yield i, section, line


def check_tables(rep, lines):
    i = 0
    while i < len(lines):
        if lines[i].startswith("|"):
            block = []
            j = i
            while j < len(lines) and lines[j].startswith("|"):
                block.append(lines[j])
                j += 1
            widths = {ln.count("|") for ln in block}
            if len(widths) > 1:
                rep.err(f"L{i+1}: 表格列数不一致（找到 | 数量 {sorted(widths)}）")
            if len(block) >= 2 and not re.match(r"^\|\s*:?-{2,}", block[1]):
                rep.warn(f"L{i+1}: 表格缺少分隔行")
            i = j
        else:
            i += 1


def check_news(rep, lines):
    """新闻条目：方向标签 + 重要度标签 + 定量数据的来源/时间标注。"""
    for i, section, line in iter_section_lines(lines):
        if section not in ("一", "二", "四", "六") or not line.startswith("- "):
            continue
        body = line[2:]
        if not re.match(f"^[{DIR_TAGS}]", body):
            rest = re.sub(r"^\*\*|\*\*", "", body)
            if section in ("一", "二", "四") and not rest.startswith(CONTINUATION_PREFIXES):
                rep.warn(f"L{i}: 新闻条目缺少方向标签（🟢/🔴/⚪）: {body[:36]}")
            continue
        if not re.search(f"[{IMP_TAGS}]", body[:10]):
            rep.warn(f"L{i}: 新闻条目缺少重要度标签（🔥/⭐/📌）: {body[:36]}")
        if QUANT_RE.search(body) and not (SOURCE_RE.search(body) or DATE_RE.search(body)):
            rep.warn(f"L{i}: 定量数据未见来源/时间标注: {body[:48]}")


def check_file(path, strict=False, quiet=False):
    rep = Report(path)
    if not os.path.exists(path):
        print(f"[error] 文件不存在: {path}")
        return 2
    raw = open(path, encoding="utf-8").read()
    lines = raw.split("\n")

    m = re.search(r"金融早报-(\d{8})\.md$", os.path.basename(path))
    if not m:
        rep.err("文件名不符合 金融早报-YYYYMMDD.md")
    else:
        d = m.group(1)
        if not (d[:4].isdigit() and 1 <= int(d[4:6]) <= 12 and 1 <= int(d[6:8]) <= 31):
            rep.err(f"文件名日期非法: {d}")
        parent = os.path.basename(os.path.dirname(os.path.abspath(path)))
        expect_dir = f"{d[:4]}-{int(d[4:6])}"
        if parent != expect_dir:
            rep.err(f"月份目录不符: 文件应位于 FinancialEarlyNews/{expect_dir}/，当前为 {parent}/")

    if not lines or not lines[0].startswith("# 📅 **【"):
        rep.err(f"L1: 标题首行格式不符，应为 '# 📅 **【YYYY年M月D日 金融早报】**'")
    elif "金融早报" not in lines[0]:
        rep.err("L1: 标题缺少“金融早报”")

    head = "\n".join(lines[:8])
    if "基准日" not in head:
        rep.err("L1-L8: 缺少 A股数据基准日 说明块")

    h2 = [ln for ln in lines if ln.startswith("## ")]
    found = [s for s, _ in SECTIONS if any(re.match(rf"^##\s*{s}、", h) for h in h2)]
    missing = [s for s, _ in SECTIONS if s not in found]
    if missing:
        rep.err(f"缺少板块: {', '.join(missing)}（共七大板块）")
    order = [h2.index(next(h for h in h2 if re.match(rf"^##\s*{s}、", h))) for s in found]
    if order != sorted(order):
        rep.err("七大板块顺序错乱")

    if "免责声明" not in raw:
        if "不构成投资建议" in raw:
            rep.warn("免责声明缺少“免责声明”字样（建议统一为 **免责声明：...**）")
        else:
            rep.err("缺少免责声明")
    elif "免责声明" not in "\n".join(lines[-5:]):
        rep.warn("免责声明不在文末")

    ph = PLACEHOLDER_RE.findall(raw)
    if ph:
        rep.err(f"存在未替换占位符/注释残留: {sorted(set(ph))}")

    for i, ln in enumerate(lines, 1):
        if re.match(r"^\s*(-{3,}|\*{3,}|_{3,})\s*$", ln):
            rep.err(f"L{i}: 存在分隔线，按要求不使用分隔线")

    if len(raw.encode()) > MAX_BYTES:
        rep.warn(f"文件体积 {len(raw.encode())} 字节 > {MAX_BYTES}（建议瘦身）")
    if len(lines) > MAX_LINES:
        rep.warn(f"行数 {len(lines)} > {MAX_LINES}（建议瘦身）")

    check_tables(rep, lines)
    check_news(rep, lines)

    if not quiet:
        name = os.path.basename(path)
        print(f"== {name}  ({len(lines)} 行 / {len(raw.encode())} 字节)")
        for e in rep.errors:
            print(f"  [ERROR] {e}")
        for w in rep.warnings:
            print(f"  [WARN ] {w}")
        if not rep.errors and not rep.warnings:
            print("  [OK] 结构完整，无警告")

    ok = not rep.errors and (not strict or not rep.warnings)
    return 0 if ok else 1


def main(argv=None):
    args = parse_args(argv)
    files = collect_files(args)
    if not files:
        print("没有找到早报文件")
        return 2
    rc = 0
    for f in files:
        rc = max(rc, check_file(f, strict=args.strict, quiet=args.quiet))
    print(f"\n检查完成: {len(files)} 份文件, 结果 {'PASS' if rc == 0 else 'FAIL'}")
    return rc


if __name__ == "__main__":
    sys.exit(main())
