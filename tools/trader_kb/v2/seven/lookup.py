"""Federated topic and full-text search, no writes to either corpus."""
from sources import source, lab, base, attach, open_ro, extra, names, topics
from argparse import ArgumentParser

p = ArgumentParser()
p.add_argument("topic", type=int, choices=range(9), help="0 全文或 1–8 主题")
p.add_argument("--text", default="")
p.add_argument("--limit", type=int, default=5, help="每频道上限")
allnames = {**names, "sl": "投机实验室"}
p.add_argument("--channel", choices=allnames.values())
a = p.parse_args()
if a.limit < 1 or not (a.topic or a.text.strip()):
    p.error("请指定主题或关键词，并指定正数上限")


def show(rows):
    seen = set()
    for channel, day, t, v, s, b in rows:
        if v in seen:
            continue
        seen.add(v)
        print(allnames[channel], day, t, f"https://youtu.be/{v}?t={s}", b, sep="\n")
        if len(seen) >= a.limit:
            break


if a.channel in (None, allnames["sl"]):
    sl = open_ro(lab / "library.sqlite3")
    approved = {(i, j) for n, i, j, _ in extra(sl) if n == a.topic} if a.topic else None
    rows = sl.execute(
        """select v.date,v.title,p.id,p.start_ms,p.body,p.seq from videos v
 join passages p on p.id=v.id where not p.promo and instr(lower(body),lower(?))
 order by v.date desc,p.id,p.start_ms""",
        (a.text,),
    )
    show(
        ("sl", day, t, i, s // 1000, b)
        for day, t, i, s, b, j in rows
        if approved is None or (i, j) in approved
    )
if a.channel != "投机实验室":
    d = source()
    attach(d, base / "topics.sqlite3", "idx")
    sql = "select channel,day,title,p.video,p.sec,body from passages p join videos v on v.id=p.video "
    params = []
    if a.topic:
        sql += "join idx.hits h on p.rowid=h.passage and p.video=h.video and p.sec=h.sec and h.topic=? "

        params.append(a.topic)
    sql += "where instr(lower(body),lower(?))"
    params.append(a.text)
    if a.channel:
        sql += " and channel=?"
        params.append(next(k for k, v in names.items() if v == a.channel))
    sql += " order by day desc,p.video,p.sec"
    seen = set()
    counts = dict.fromkeys(names, 0)
    for c, day, title, v, s, b in d.execute(sql, params):
        if v in seen or counts[c] >= a.limit:
            continue
        seen.add(v)
        counts[c] += 1
        print(names[c], day, title, f"https://youtu.be/{v}?t={s}", b, sep="\n")
        if (a.channel and counts[c] >= a.limit) or min(counts.values()) >= a.limit:
            break
