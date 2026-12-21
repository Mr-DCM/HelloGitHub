#!/usr/bin/env python3
"""根据 FinancialEarlyNews/ 下的早报文件，自动重写 README.md 与 README_en.md 的索引表。

用法:
    python3 scripts/update_index.py            # 更新两份 README
    python3 scripts/update_index.py --check    # 只检查是否需要更新（不改文件）
    python3 scripts/update_index.py --dry-run  # 打印新表格但不写入

退出码: 0 = 已是最新/更新成功; 1 = --check 模式下发现不一致
"""
import argparse
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REPORT_DIR = os.path.join(ROOT, "FinancialEarlyNews")

CN_WEEK = ["周一", "周二", "周三", "周四", "周五", "周六", "周日"]
EN_WEEK = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]

# 匹配 “## 早报索引” / “## Archive” 后面的 Markdown 表格块
SECTION_RE = {
    "README.md": re.compile(r"(## 早报索引\n\n)(?:\|.*\n)+", re.M),
    "README_en.md": re.compile(r"(## Archive\n\n)(?:\|.*\n)+", re.M),
}
HEADER = {
    "README.md": "| 日期 | 交易日 | 早报 |\n| --- | --- | --- |\n",
    "README_en.md": "| Date | Session | Brief |\n| --- | --- | --- |\n",
}


def list_reports():
    rows = []
    if not os.path.isdir(REPORT_DIR):
        return rows
    for name in os.listdir(REPORT_DIR):
        m = re.match(r"^金融早报-(\d{8})\.md$", name)
        if not m:
            continue
        d = m.group(1)
        rows.append((d, name))
    rows.sort(reverse=True)
    return rows


def weekday(d, days):
    y, m, dd = int(d[:4]), int(d[4:6]), int(d[6:8])
    # Zeller 简式：用 datetime 避免手写
    import datetime
    w = datetime.date(y, m, dd).weekday()
    return days[w]


def build_table(rows, lang):
    days = CN_WEEK if lang == "cn" else EN_WEEK
    out = [HEADER["README.md" if lang == "cn" else "README_en.md"]]
    for d, name in rows:
        date = f"{d[:4]}-{d[4:6]}-{d[6:8]}"
        out.append(f"| {date} | {weekday(d, days)} | [{name[:-3]}](FinancialEarlyNews/{name}) |\n")
    return "".join(out)


def update(fname, rows, dry_run=False):
    path = os.path.join(ROOT, fname)
    if not os.path.exists(path):
        print(f"[skip] 未找到 {fname}")
        return False, True
    lang = "en" if fname.endswith("_en.md") else "cn"
    text = open(path, encoding="utf-8").read()
    rx = SECTION_RE[fname]
    m = rx.search(text)
    if not m:
        print(f"[warn] {fname} 中未找到索引段落（需要标题 `{'## Archive' if lang=='en' else '## 早报索引'}`）")
        return False, True
    new_block = m.group(1) + build_table(rows, lang)
    new_text = text[:m.start()] + new_block + text[m.end():]
    if new_text == text:
        print(f"[OK] {fname} 索引已是最新（{len(rows)} 条）")
        return False, True
    if dry_run:
        print(f"[dry-run] {fname} 将更新为:\n{new_block}")
        return True, True
    open(path, "w", encoding="utf-8").write(new_text)
    print(f"[update] {fname} 已更新（{len(rows)} 条）")
    return True, True


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true", help="仅检查是否需要更新")
    ap.add_argument("--dry-run", action="store_true", help="打印新索引但不写入")
    args = ap.parse_args(argv)

    rows = list_reports()
    if not rows:
        print("FinancialEarlyNews/ 下没有早报文件")
        return 1
    changed = False
    ok = True
    for fname in SECTION_RE:
        ch, exist = update(fname, rows, dry_run=args.dry_run or args.check)
        changed = changed or ch
        ok = ok and exist
    if args.check:
        return 1 if changed or not ok else 0
    return 0


if __name__ == "__main__":
    sys.exit(main())
