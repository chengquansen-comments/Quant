"""Validate each citation against local text. Export only commentary and metadata."""
import json, hashlib, sys
from html import escape
from index_topics import root, topics, names, source

cards = json.loads((root / "cards.json").read_text(encoding="utf8"))
stats = json.loads((root / "stats.json").read_text())
refs = [item for c in cards for item in c[5]]
if __name__ == "__main__":
    d = source()
    d.execute("begin")
    fingerprint = hashlib.sha256()
    for row in d.execute("select id,channel,sha,segments from videos order by id"):
        fingerprint.update(json.dumps(row).encode())
    if fingerprint.hexdigest() != stats["digest"]:
        sys.exit("Source changed. Rebuild topic index in separate snapshot.")
    for note, v, s, c, t, day, k, digest in refs:
        matches = d.execute(
            "select body,channel,title,day,kind from passages join videos on id=video where video=? and sec=?",
            (v, s),
        )
        if not any(
            [channel, title, date, kind] == [c, t, day, k]
            and hashlib.sha256(body.encode()).hexdigest() == digest
            for body, channel, title, date, kind in matches
        ):
            sys.exit(v)
    header = f"{stats['videos']:,} 期 · {stats['segments']:,} 段 · {len(refs)} 条解读 · {len(set(x[1] for x in refs))} 个来源视频"
    md = [
        "# 交易知识库 V2.0",
        header,
        "关键词命中按主题内视频去重。访谈观点归于当段发言人。版本均为 @0.1.0，仅作待检验假设。[阅读口径](README.md)",
        "|主题|期数|片段|" + "|".join(names.values()) + "|",
        "|---|" + "---:|" * 8,
    ]
    blocks = []
    for i, ((topic, en, zh), row, card) in enumerate(
        zip(topics, stats["counts"], cards, strict=True), 1
    ):
        q, common, diff, rule, fail, items = card
        key = f"TKB2.{i:02}"
        md.append("|" + topic + "|" + "|".join(map(str, row)) + "|")
        lines = [f"## {key}　{topic}", f"### {q}"]
        body = f"<section><small>{key}　{topic}　 /　{row[0]:,} 期关键词命中</small><h2>{q}</h2>"
        for label, val in zip(["共同点", "分歧与边界", "研究假设 A / B", "否证条件"], card[1:5]):
            lines.append("**" + label + "**　" + val)
            body += f"<p><b>{label}</b>　{val}</p>"
        lines += ["### 字幕依据"]
        body += "<details><summary>核对字幕依据 · " + str(len(items)) + " 条</summary>"
        for note, v, s, c, t, day, k, digest in items:
            title = escape(t).replace("[", "【").replace("]", "】")
            tag = f"{names[c]} · {day} · {s//60}:{s%60:02} · " + (
                "人工" if k == "manual" else "自动"
            )
            link = f"https://youtu.be/{v}?t={s}"
            lines.append(f"- [{tag}]({link})　{note}　《{title}》")
            body += f'<article data-c="{c}"><a target="_blank" rel="noopener" href="{link}">{tag} ↗</a><br>{note}<div>{title}</div></article>'
        lines.append("检索词　" + en.replace("|", " / ") + " / " + zh.replace("|", " / "))
        blocks.append(("\n\n".join(lines), body + "</details></section>"))
    (root / "guide.md").write_text(
        "\n".join(md[:1])
        + "\n\n"
        + "\n\n".join(md[1:3])
        + "\n\n"
        + "\n".join(md[3:])
        + "\n\n"
        + "\n\n".join(b[0] for b in blocks)
        + "\n",
        encoding="utf8",
    )
    page = (
        (root / "layout.html")
        .read_text(encoding="utf8")
        .replace("@SUMMARY", header)
        .replace("@BODY", "".join(b[1] for b in blocks))
        .replace(
            "@CHANNELS",
            "".join(f'<option value="{k}">{v}</option>' for k, v in names.items()),
        )
    )
    (root / "Trading-KB-V2.html").write_text(page, encoding="utf8")
    print(header)
