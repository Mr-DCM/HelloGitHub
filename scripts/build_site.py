#!/usr/bin/env python3
"""把早报 Markdown 构建为可离线双击打开的静态 HTML（仅标准库）。

用法:
    python3 scripts/build_site.py            # 构建全部早报
    python3 scripts/build_site.py --open     # 构建并尝试用默认浏览器打开索引页

产物目录: FinancialEarlyNews/_site/（已在 .gitignore 忽略）
    index.html                       按月份分组的早报索引，支持关键字过滤
    reports/<YYYYMMDD>.html          单份早报的阅读页（带上下期导航）
    favicon.* / apple-touch-icon.png  从 templates/static/ 原样复制的站点图标
"""
import argparse
import glob
import html
import os
import re
import shutil
import subprocess
import sys
import webbrowser

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REPORT_DIR = os.path.join(ROOT, "FinancialEarlyNews")
SITE_DIR = os.path.join(REPORT_DIR, "_site")
WEEK = ["周一", "周二", "周三", "周四", "周五", "周六", "周日"]

CSS = """
:root{--bg:#f4f5f7;--card:#fff;--fg:#1f2328;--muted:#6b7280;--line:#e5e7eb;
--accent:#b42318;--up:#0a7d5a;--down:#c0392b;--code:#f3f4f6}
@media (prefers-color-scheme:dark){:root{--bg:#14161a;--card:#1c1f24;--fg:#e6e8eb;
--muted:#9aa3ad;--line:#2c3138;--accent:#ff6b5e;--up:#35c48c;--down:#ff7b6b;--code:#23272d}}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--fg);
font:15px/1.75 -apple-system,BlinkMacSystemFont,"Segoe UI","PingFang SC",
"Hiragino Sans GB","Microsoft YaHei",sans-serif;-webkit-font-smoothing:antialiased}
a{color:inherit}
.top{position:sticky;top:0;z-index:10;display:flex;align-items:center;gap:12px;
padding:10px 20px;background:var(--card);border-bottom:1px solid var(--line);font-size:13px}
.top .brand{font-weight:700;letter-spacing:.02em}
.top a.btn{text-decoration:none;padding:4px 10px;border:1px solid var(--line);
border-radius:6px;color:var(--muted)}
.top a.btn:hover{color:var(--fg);border-color:var(--accent)}
.top .spacer{flex:1}
.wrap{max-width:1040px;margin:0 auto;padding:22px 20px 60px}
.card{background:var(--card);border:1px solid var(--line);border-radius:12px;
padding:26px 30px;box-shadow:0 1px 2px rgba(0,0,0,.04)}
h1{font-size:23px;line-height:1.4;margin:0 0 14px}
h2{font-size:19px;margin:34px 0 12px;padding-bottom:8px;
border-bottom:2px solid var(--accent)}
h3{font-size:16px;margin:24px 0 10px;color:var(--accent)}
blockquote{margin:0 0 12px;padding:10px 14px;background:var(--code);
border-left:3px solid var(--accent);border-radius:0 8px 8px 0;font-size:14px;color:var(--muted)}
blockquote strong,.card strong{color:var(--fg)}
p{margin:10px 0}
ul{margin:8px 0;padding-left:20px}
li{margin:7px 0}
li.news{padding-left:2px}
li.up::marker{color:var(--up)}
li.down::marker{color:var(--down)}
.table-wrap{overflow-x:auto;margin:12px 0 16px;border:1px solid var(--line);border-radius:10px}
table{border-collapse:collapse;width:100%;font-size:14px}
th,td{padding:9px 12px;border-bottom:1px solid var(--line);text-align:left;
vertical-align:top}
th{background:var(--code);font-weight:700;white-space:nowrap}
tr:last-child td{border-bottom:none}
tbody tr:nth-child(even){background:color-mix(in srgb,var(--code) 55%,transparent)}
.tag{padding:0 4px;border-radius:4px;font-size:.92em}
.tag-missing{background:#fee2e2;color:#b42318}
.tag-stale{background:#fef3c7;color:#92400e}
@media (prefers-color-scheme:dark){.tag-missing{background:#4a1d1d;color:#ffb4ab}
.tag-stale{background:#463611;color:#ffd68a}}
.nav{display:flex;justify-content:space-between;gap:12px;margin-top:22px;font-size:13px}
.nav a{text-decoration:none;color:var(--muted);border:1px solid var(--line);
border-radius:6px;padding:6px 12px}
.nav a:hover{color:var(--fg);border-color:var(--accent)}
.idx-head{display:flex;align-items:baseline;justify-content:space-between;
gap:12px;flex-wrap:wrap;margin-bottom:16px}
.idx-head h1{margin:0}
.idx-head .sub{color:var(--muted);font-size:13px}
#filter{width:100%;padding:10px 12px;margin-bottom:18px;border:1px solid var(--line);
border-radius:8px;background:var(--card);color:var(--fg);font-size:14px}
.month{font-size:13px;color:var(--muted);margin:20px 0 8px;letter-spacing:.04em}
.item{display:block;text-decoration:none;background:var(--card);border:1px solid var(--line);
border-radius:10px;padding:13px 16px;margin-bottom:9px}
.item:hover{border-color:var(--accent)}
.item .row{display:flex;align-items:center;gap:10px;flex-wrap:wrap}
.item .dt{font-weight:700;font-size:15px}
.item .mood{font-size:12px;padding:1px 8px;border-radius:99px;
border:1px solid var(--line);color:var(--muted)}
.item .note{margin-top:5px;font-size:13px;color:var(--muted);
overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.empty{color:var(--muted);padding:30px 0;text-align:center}
"""

BLOCK_TAGS = re.compile(r"^\[?(数据缺失|陈旧)\]?$")


def inline(text):
    s = html.escape(text, quote=False)
    s = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", s)
    s = s.replace("[数据缺失]", '<span class="tag tag-missing">[数据缺失]</span>')
    s = s.replace("[陈旧]", '<span class="tag tag-stale">[陈旧]</span>')
    return s


def split_row(line):
    line = line.strip()
    if line.startswith("|"):
        line = line[1:]
    if line.endswith("|"):
        line = line[:-1]
    return [c.strip() for c in line.split("|")]


def is_sep_row(cells):
    return all(re.fullmatch(r":?-{2,}:?", c) for c in cells if c != "")


def render_table(lines):
    rows = [split_row(ln) for ln in lines]
    head = rows[0]
    rest = rows[2:] if len(rows) > 1 and is_sep_row(rows[1]) else rows[1:]
    if any(len(row) != len(head) for row in rest):
        raise ValueError(f'表格列数不一致：{head}')
    styles = []
    for i, title in enumerate(head):
        values = [row[i].replace('**', '').strip() for row in rest]
        data = [v for v in values if v not in ('', '-', '—', '[数据缺失]')]
        numeric = data and all(re.fullmatch(r'[+−-]?[\d,.]+(?:%|亿|万|元|亿元|点|倍|家|手|股|万亿|万亿元)?起?', v) for v in data)
        longest = max(map(len, [title] + values))
        styles.append('number' if numeric else 'brief' if longest <= 6 else 'detail' if longest > 18 else 'text')
    out = ['<div class="table-wrap"><table><thead><tr>']
    out += [f'<th scope="col" class="{style}">{inline(c)}</th>' for style, c in zip(styles, head)]
    out.append('</tr></thead><tbody>')
    for row in rest:
        out.append('<tr>')
        for style, value in zip(styles, row):
            content = re.sub(r'（\d{6}）|[+−-]?\d+(?:,\d{3})*(?:\.\d+)?(?:%|万亿元|亿元|亿份|万元|万股|元|点|倍|家)|\d{1,2}-\d{1,2}', r'<span class="unit">\g<0></span>', inline(value))
            out.append(f'<td class="{style}">{content}</td>')
        out.append('</tr>')
    out.append("</tbody></table></div>")
    return "".join(out)


def md_to_html(md):
    lines = md.split("\n")
    out, i = [], 0
    while i < len(lines):
        line = lines[i]
        stripped = line.strip()
        if not stripped:
            i += 1
            continue
        if stripped.startswith("|"):
            j = i
            while j < len(lines) and lines[j].strip().startswith("|"):
                j += 1
            out.append(render_table([ln.strip() for ln in lines[i:j]]))
            i = j
            continue
        if stripped.startswith("### "):
            out.append(f"<h3>{inline(stripped[4:])}</h3>")
        elif stripped.startswith("## "):
            out.append(f"<h2>{inline(stripped[3:])}</h2>")
        elif stripped.startswith("# "):
            out.append(f"<h1>{inline(stripped[2:])}</h1>")
        elif stripped.startswith("> "):
            j = i
            buf = []
            while j < len(lines) and lines[j].strip().startswith(">"):
                buf.append(lines[j].strip().lstrip(">").strip())
                j += 1
            out.append(f"<blockquote>{inline(' '.join(buf))}</blockquote>")
            i = j
            continue
        elif stripped.startswith("- "):
            j = i
            items = []
            while j < len(lines) and lines[j].strip().startswith("- "):
                items.append(lines[j].strip()[2:])
                j += 1
            out.append("<ul>")
            for it in items:
                cls = "news"
                if it.startswith("🟢"):
                    cls += " up"
                elif it.startswith("🔴"):
                    cls += " down"
                out.append(f'<li class="{cls}">{inline(it)}</li>')
            out.append("</ul>")
            i = j
            continue
        else:
            j = i
            buf = []
            while (j < len(lines) and lines[j].strip()
                   and not lines[j].strip().startswith(("#", "|", "> ", "- "))):
                buf.append(lines[j].strip())
                j += 1
            out.append("<p>" + "<br>".join(inline(x) for x in buf) + "</p>")
            i = j
            continue
        i += 1
    return "\n".join(out)


def parse_meta(path):
    md = open(path, encoding="utf-8").read()
    name = os.path.basename(path)
    m = re.search(r"(\d{8})", name)
    date = m.group(1) if m else ""
    y, mo, d = date[:4], date[4:6], date[6:8]
    title = ""
    for ln in md.split("\n"):
        if ln.startswith("# "):
            title = re.sub(r"\*\*", "", ln[2:]).replace("📅", "").strip()
            break
    mood = ""
    mm = re.search(r"市场情绪[：:]\s*\**([^|*\n]+)", md)
    if mm:
        mood = mm.group(1).replace("**", "").strip()
    note = ""
    for ln in md.split("\n"):
        if ln.startswith("原因："):
            note = re.sub(r"\*\*|（[^）]*）", "", ln[3:]).strip()
            break
    if not note:
        for ln in md.split("\n"):
            if ln.startswith(">"):
                note = re.sub(r"\*\*", "", ln.lstrip("> ")).strip()
                break
    return {
        "path": path,
        "md": md,
        "name": name,
        "date": date,
        "bytes": len(md.encode("utf-8")),
        "title": title,
        "mood": mood,
        "note": note,
        "ym": f"{y}-{int(mo or 0)}",
        "date_cn": f"{y}年{int(mo or 0)}月{int(d or 0)}日",
        "dir": os.path.dirname(path),
    }


def weekday(date):
    import datetime
    try:
        return WEEK[datetime.date(int(date[:4]), int(date[4:6]), int(date[6:8])).weekday()]
    except Exception:
        return ""


def page(title, body, css=CSS):
    return ("<!DOCTYPE html>\n<html lang=\"zh-CN\">\n<head>\n"
            "<meta charset=\"utf-8\">\n"
            "<meta name=\"viewport\" content=\"width=device-width,initial-scale=1\">\n"
            f"<title>{html.escape(title)}</title>\n<style>{css}</style>\n</head>\n"
            f"<body>\n{body}\n</body>\n</html>\n")


def build_report_html(item, prev_item, next_item):
    body_html = md_to_html(item["md"])
    nav = ['<div class="nav">']
    nav.append(f'<a href="../index.html">← 返回目录</a>')
    if prev_item:
        nav.insert(0, f'<a href="{prev_item["date"]}.html">← 上一期 {prev_item["date"]}</a>')
    else:
        nav.insert(0, '<span></span>')
    nav.append(f'<a href="{next_item["date"]}.html">下一期 {next_item["date"]} →</a>'
               if next_item else '<span></span>')
    nav.append("</div>")
    body = ("<div class=\"top\"><span class=\"brand\">FinancialEarlyNews</span>"
            f"<span class=\"spacer\"></span><a class=\"btn\" href=\"../index.html\">目录</a></div>\n"
            f"<div class=\"wrap\"><div class=\"card\">{body_html}</div>{''.join(nav)}</div>")
    return page(item["title"] or item["name"], body)


def build_index(items):
    groups = {}
    for it in items:
        groups.setdefault(it["ym"], []).append(it)
    parts = []
    for ym in sorted(groups, reverse=True):
        parts.append(f'<div class="month">{ym}</div>')
        for it in groups[ym]:
            wd = weekday(it["date"])
            mood = f'<span class="mood">{html.escape(it["mood"])}</span>' if it["mood"] else ""
            parts.append(
                f'<a class="item" href="reports/{it["date"]}.html" '
                f'data-k="{html.escape(it["date"] + " " + it["title"] + " " + it["note"])}">'
                f'<div class="row"><span class="dt">{it["date_cn"]} {wd}</span>{mood}</div>'
                f'<div class="note">{html.escape(it["note"])}</div></a>')
    body = ("<div class=\"top\"><span class=\"brand\">FinancialEarlyNews · A股金融早报</span>"
            "<span class=\"spacer\"></span><span style=\"color:var(--muted)\">"
            f"共 {len(items)} 期</span></div>\n"
            "<div class=\"wrap\"><div class=\"idx-head\"><h1>早报目录</h1>"
            "<span class=\"sub\">点击条目进入阅读页，支持关键字过滤</span></div>"
            "<input id=\"filter\" placeholder=\"输入日期、题材关键字，如 连板 / 网络安全 / 20261222\">"
            f"<div id=\"list\">{''.join(parts)}</div>"
            "<div class=\"empty\" id=\"empty\" style=\"display:none\">没有匹配的早报</div></div>\n"
            "<script>\n"
            "const f=document.getElementById('filter'),items=[...document.querySelectorAll('.item')],"
            "empty=document.getElementById('empty');\n"
            "f.addEventListener('input',()=>{const q=f.value.trim().toLowerCase();let n=0;\n"
            " items.forEach(el=>{const hit=!q||el.dataset.k.toLowerCase().includes(q);\n"
            " el.style.display=hit?'':'none';if(hit)n++});\n"
            " document.querySelectorAll('.month').forEach(m=>{let sib=m.nextElementSibling,vis=false;\n"
            "  while(sib&&!sib.classList.contains('month')){if(sib.style.display!=='none')vis=true;"
            "sib=sib.nextElementSibling}m.style.display=vis?'':'none'});\n"
            " empty.style.display=n?'none':'block'});\n"
            "</script>")
    return page("A股金融早报 · 目录", body)


def find_reports():
    files = glob.glob(os.path.join(REPORT_DIR, "*", "金融早报-*.md"))
    items = [parse_meta(p) for p in files]
    items.sort(key=lambda x: x["date"], reverse=True)
    return items


def build():
    items = find_reports()
    if not items:
        print("未找到早报 Markdown", file=sys.stderr)
        return 1
    reports_dir = os.path.join(SITE_DIR, "reports")
    if os.path.isdir(SITE_DIR):
        shutil.rmtree(SITE_DIR)
    os.makedirs(reports_dir, exist_ok=True)
    import json
    from pathlib import Path
    months, issues = {}, {}
    for item in items:
        date = item['date']
        if not re.fullmatch(r'\d{8}', date) or date in issues:
            raise ValueError(item['path'])
        mood = item['mood'].split('（')[0]
        note = item['note']
        if not any(s.startswith('原因：') for s in item['md'].splitlines()):
            line = next((s for s in item['md'].splitlines() if '趋势：' in s), '')
            note = line.partition('趋势：')[2].replace('**', '').split('（来源')[0] or note
        issues[date] = dict(day=weekday(date), mood=mood, note=note)
        months.setdefault(date[:6], {})[date] = md_to_html(item['md'])
    for month, data in months.items():
        Path(reports_dir, month + '.js').write_text(f'archive[{month}]={json.dumps(data, ensure_ascii=False)};', encoding='utf-8')
    index = os.path.join(SITE_DIR, 'index.html')
    template = Path(ROOT, 'templates/reader.html').read_text(encoding='utf-8')
    Path(index).write_text(template.replace('INDEX_DATA', json.dumps(issues).replace('<', r'\u003c')), encoding='utf-8')
    static_dir = Path(ROOT, 'templates', 'static')
    for src in static_dir.glob('*') if static_dir.is_dir() else []:
        if src.is_file():
            shutil.copy2(src, SITE_DIR)
    print(f"[site] 已生成 {len(items)} 份早报页面：{os.path.relpath(index, ROOT)}")
    for it in items:
        print(f"  - {it['date']}  {it['title']}  ({it['bytes']} 字节)")
    return 0


def open_index():
    index = os.path.join(SITE_DIR, "index.html")
    try:
        if sys.platform == "darwin":
            subprocess.Popen(["open", index])
        elif os.name == "nt":
            os.startfile(index)  # type: ignore[attr-defined]
        else:
            webbrowser.open("file://" + index)
        print(f"[open] 已尝试打开 {index}")
    except Exception as e:
        print(f"[open] 自动打开失败（{e}），请手动打开 {index}")


def main(argv=None):
    ap = argparse.ArgumentParser(description="构建早报静态预览站点")
    ap.add_argument("--open", action="store_true", help="构建后用默认浏览器打开索引页")
    args = ap.parse_args(argv)
    rc = build()
    if rc == 0 and args.open:
        open_index()
    return rc


if __name__ == "__main__":
    sys.exit(main())
