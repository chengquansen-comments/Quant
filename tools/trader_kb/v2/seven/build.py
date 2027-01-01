from sources import *
from html import escape as esc
import hashlib

cards, paths = load()
routes = {x["code"]: x for x in paths}
sl = open_ro(lab / "library.sqlite3")
d = source()
d.execute("begin")
verify(cards, d, sl)
stats = json.loads(read(base / "stats.json"))
fp = hashlib.sha256()
for row in d.execute("select id,channel,sha,segments from videos order by id"):
    fp.update(json.dumps(row).encode())
assert fp.hexdigest() == stats["digest"]
assert sl.execute("select count(*),sum(promo) from passages").fetchone() == (2944, 142)
hits = list(extra(sl))
archive = json.loads(read(base / "cards.json"))
themes = json.loads(read(here / "themes.json"))
assert {k for x in themes for k in x[1].split()} == set(cards)
assert {k for x in themes for k in x[2].split()} == set(routes)


def url(i, s):
    return f"https://youtu.be/{i}?t={s}"


def link(t):
    return url(t["id"], t["sec"])


def speaker(k):
    return "投机实验室" if k.startswith("S") else "Cowen"


parts = []
md = [
    "# 七频道交易研究手册 · V2.0.1",
    "[项目索引](README.md) · [73 张卡和全部出处](evidence.md) · [规则接口](protocol.md)",
    "检索数量按主题内视频去重，不能用作表决。每个编号代表独立对照。除引述已有预测研究外，均未做收益回测。",
]
summary = []
for j, (title, keys, rs, yes, no, fn, rule, reject) in enumerate(themes, 1):
    topic = topics[j - 1][0]
    keys = keys.split()
    rs = rs.split()
    old = archive[j - 1]
    label = f"TKB2.{j:02}C"
    n = len({v for i, v, _, _ in hits if i == j})
    m = sum(i == j for i, *_ in hits)
    cnt = stats["counts"][j - 1]
    counts = [cnt[0] + n, cnt[1] + m, *cnt[2:], n]
    summary.append(counts)
    head = f"{j:02}　{topic} · {title}"
    md += ["## " + head, f"命中 {counts[0]:,} 期，含投机实验室 {n} 期。"]
    body = f'<section id="t{j}"><small>{label}　/　{topic}　·　{counts[0]:,} 期命中</small><h2>{title}</h2>'
    for a, b in [
        ("共同点", yes),
        ("分歧和边界", no),
        ("原 A / B", old[3]),
        (label + " · " + fn, rule),
        ("否证条件", reject),
    ]:
        md.append("**" + a + "**　" + b)
        body += f"<p><b>{a}</b>　{esc(b)}</p>"
    md += [
        "关联卡片　" + " · ".join(f"[{k}](evidence.md#{k.lower()})" for k in keys),
        "双库对读　" + " · ".join(f"[{k}](#" + k.lower() + ")" for k in rs),
    ]
    body += "<details><summary>双库对读与旧证据边界</summary>"
    for k in rs:
        x = routes[k]
        body += (
            f'<p><b>{k} {x["title"]}</b>　{esc(x["reading"])} {esc(x["boundary"])}</p>'
        )
    body += "</details>"
    links = []
    for note, v, s, c, t, day, kind, digest in old[5]:
        a = names[c]
        body += f'<article data-name="{a}"><a href="{url(v,s)}">{a} · {day} ↗</a>　{esc(note)}</article>'
        links.append(f"[{a}]({url(v,s)})")
    md.append("原六频道选段　" + " · ".join(links))
    for k in keys:
        x = cards[k]
        body += f'<article data-name="{speaker(k)}"><details><summary>{k}　{speaker(k)} · {esc(x["title"])}</summary>'
        for a in ("idea", "detail", "limit", "audit"):
            if x[a]:
                body += "<p>" + esc(x[a]) + "</p>"
        for t in x["refs"]:
            body += f'<p><a href="{link(t)}">{t["date"]} · {t["sec"]}s ↗</a>　{esc(t["note"])}</p>'
        body += "</details></article>"
    parts.append(body + "</section>")
md += [
    "## 双库对读的历史证据",
    "下表摘录双库对读的主目标预测误差降幅，正数表示改善，单位为百分比。每行依次为 2023–25、2026 留出、Holm 校正 p 值。未经重新估计，不能解读为收益率。",
]
for k, x in routes.items():
    md += [
        "### " + k,
        "**" + x["title"] + "**　" + x["reading"],
        x["definition"],
        x["boundary"],
    ]
    if "series" in x:
        i = x["target"]
        md += [
            "主目标　"
            + ["对数收益", "最大不利变动", "上涨概率", "趋势延续", "跑赢 BTC" if k == "P1B" else "三币同跌"][i]
        ]
        md += [
            "|期限|2023–25|2026 留出|校正 p|\n|---|---:|---:|---:|\n"
            + "\n".join(
                f"|{h} 日|{v['gain'][i]:+.2f}%|{v['hold']['gain'][i]:+.2f}%|{v['holm'][i]:.4f}|"
                for h, v in x["series"].items()
            )
        ]
table = (
    "|主题|视频|段数|"
    + "|".join(names.values())
    + "|投机实验室|\n|---|"
    + "---:|" * 9
    + "\n"
    + "\n".join(
        "|" + t[0] + "|" + "|".join(map(str, r)) + "|" for t, r in zip(topics, summary)
    )
)
md.insert(3, table)
ev = [
    "# 证据卡索引",
    "[回到八组对照](guide.md)　S01–40 对应原手册，S41–48 来自扩展对读。C 为 Cowen。标签可能来自访谈或节目转述。链接跳到视频相应秒数。",
]
for k, x in cards.items():
    ev += [
        "## " + k,
        "**" + speaker(k) + " · " + x["title"] + "**　" + x["tag"],
        x["idea"],
        x["detail"],
        "限制　" + x["limit"],
    ]
    if x["audit"]:
        ev += ["复核　" + x["audit"]]
    ev += [
        "\n".join(
            f"- [{t['date']} · {t['sec']} 秒 · {t['label']}]({link(t)})　{t['note']}"
            for t in x["refs"]
        )
    ]
for file, lines in [("guide.md", md), ("evidence.md", ev)]:
    (here / file).write_text("\n\n".join(v for v in lines if v) + "\n", encoding="utf8")
page = (
    read(here / "page.html")
    .replace("@BODY", "".join(parts))
    .replace(
        "@OPTIONS", "".join(f"<option>{v}</option>" for v in [*names.values(), "投机实验室"])
    )
)
(here / "Trading-KB-V2.0.1.html").write_text(page, encoding="utf8")
print(
    len(set((v, i) for _, v, i, _ in hits)),
    len(set((t["id"], t["sec"]) for x in cards.values() for t in x["refs"])),
    len(set(t["id"] for x in cards.values() for t in x["refs"])),
)
