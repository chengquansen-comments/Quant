"""Cross-check the local reader, subtitle provenance, card links and search index."""
import csv
import hashlib
import json
import re
import sqlite3
from pathlib import Path

from build_lab import ROOT, TABS, STATUS, read, link

out=ROOT/"SL-v1.0"
sources={item["id"] for tab in TABS for item in read(ROOT/(tab+".json"))}
with (out/"catalog.csv").open(encoding="utf-8-sig",newline="") as stream:
    rows=list(csv.DictReader(stream))
assert len(rows)==len(sources)==len({r["视频ID"] for r in rows})
assert sources=={r["视频ID"] for r in rows}
pack=read(out/"digest"/"research.json")
stats=pack["stats"]
assert stats["total"]==len(sources)
library=(out/"index.html").read_text(encoding="utf-8")
data=json.loads(library.split('id="payload">',1)[1].split("</script>",1)[0])
assert data["cards"]==pack["cards"]
assert len(data["videos"])==len(sources)
share=(out/"digest"/"Speculation-Lab.html").read_text(encoding="utf-8")
public=json.loads(share.split('id="payload">',1)[1].split("</script>",1)[0])
assert public["videos"]==[] and public["cards"]==pack["cards"]
videos={v["id"]:v for v in data["videos"]}
assert videos.keys()==sources
saved={vid for vid,v in videos.items() if v["spans"]}
assert saved=={f.stem for f in (out/"text").glob("*.txt")}
assert len(saved)==stats["saved"]
for row in rows:
    vid=row["视频ID"]
    v=videos[vid]
    assert STATUS[v["status"]]==row["状态"]
    assert row["链接"]==link(vid,0)
    if v.get("related"):
        assert v["kind"]=="Shorts" and v["related"] in saved
        assert videos[v["related"]]["kind"]=="常规视频"
    if vid not in saved:
        assert v["status"]!="saved"
        continue
    assert row["字幕SHA256"]==hashlib.sha256((ROOT/"vtt"/(vid+".vtt")).read_bytes()).hexdigest()
    assert all(0<=a<b and t.strip() for a,b,t in v["spans"])
    plain=(out/"text"/(vid+".txt")).read_text(encoding="utf-8")
    assert plain=="\n\n".join(t for _,_,t in v["spans"])+"\n"
    assert not re.search(r"\d+:\d\d:\d\d\.\d+ -->",plain)
refs=[r for c in pack["cards"] for r in c["refs"]]
handbook=(out/"digest"/"handbook.md").read_text(encoding="utf-8")
for r in refs:
    assert r["id"] in saved and link(r["id"],r["sec"]) in handbook
    a,b,text=videos[r["id"]]["spans"][r["seq"]]
    assert a-3500<=r["sec"]*1000<=b+3500
assert stats["refs"]==len(refs)
assert stats["sources"]==len({r["id"] for r in refs})
assert len(pack["reading"])==len({v["id"] for v in videos.values() if v["guide"]})
with sqlite3.connect((out/"library.sqlite3").as_uri()+"?mode=ro",uri=True) as db:
    assert db.execute("PRAGMA integrity_check").fetchone()==("ok",)
    assert db.execute("SELECT count(*) FROM evidence").fetchone()[0]==len(refs)
    assert dict(db.execute("SELECT id,count(*) FROM passages GROUP BY id"))=={k:len(videos[k]["spans"]) for k in saved}
    assert db.execute("SELECT count(*) FROM passages WHERE passages MATCH '成交量'").fetchone()[0]>0
    assert db.execute("SELECT count(*) FROM videos WHERE status='members' AND intro<>''").fetchone()[0]==0
print(json.dumps(stats,ensure_ascii=False))
