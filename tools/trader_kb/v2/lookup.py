"""Local topic search with source links, one hit per video."""
import argparse
from index_topics import root, source, topics, names

p = argparse.ArgumentParser()
p.add_argument("topic", type=int, choices=range(1, 9))
p.add_argument("--channel", choices=names.values())
p.add_argument("--text", default="")
p.add_argument("--limit", type=int, default=10)
a = p.parse_args()
d = source()
d.execute(
    "attach database ? as idx", ((root / "topics.sqlite3").as_uri() + "?mode=ro",)
)
print(topics[a.topic - 1][0])
sql = """select channel,day,title,h.video,h.sec,body from idx.hits h
join passages p on p.rowid=h.passage and p.video=h.video and p.sec=h.sec
join videos v on v.id=h.video where h.topic=? and instr(lower(body),lower(?))"""
args = [a.topic, a.text]
if a.channel:
    sql += " and channel=?"
    args.append(next(c for c, n in names.items() if n == a.channel))
seen = set()
for c, day, t, i, s, b in d.execute(sql + " order by day desc,h.video,h.sec", args):
    if len(seen) >= a.limit:
        break
    if i in seen:
        continue
    print(names[c], day, t, f"https://youtu.be/{i}?t={s}", b, sep="\n")
    seen.add(i)
