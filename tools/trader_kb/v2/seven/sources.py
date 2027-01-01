"""Read-only crosswalk. Originals and topic rows remain in their own libraries."""
import json, os, sqlite3, sys, mmap
from pathlib import Path
from collections import Counter

here = Path(__file__).resolve().parent
base = here.parent
sys.path.insert(0, str(base))
from index_topics import names, topics, source

lab = Path(os.environ.get("SL_ROOT", "E:/Speculation-Lab-知识库/SL-v1.0"))
pair = Path(os.environ.get("PAIR_ROOT", "E:/Cowen-Speculation-双库对读-v2.0"))


def read(p):
    return p.read_text(encoding="utf-8-sig")


def open_ro(path):
    return sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)


def attach(d, path, name):
    d.execute("attach database ? as " + name, (path.resolve().as_uri() + "?mode=ro",))


def load():
    old = json.loads(read(lab / "digest/research.json"))["cards"]
    pairdata = json.loads(
        read(pair / "index.html")
        .split('application/json">', 1)[1]
        .split("</script>", 1)[0]
    )
    cards = {x["code"]: x for x in pairdata["cards"]}
    assert len(cards) == 73 and len(old) == 40
    for x in old:
        match = [y for y in cards.values() if y["title"] == x["title"]]
        assert len(match) == 1
        y = match[0]
        assert {(a["id"], a["sec"]) for a in x["refs"]} == {
            (a["id"], a["sec"]) for a in y["refs"]
        }
        assert all(
            x[a] == y[b]
            for a, b in [
                ("idea", "idea"),
                ("rule", "detail"),
                ("risk", "limit"),
                ("audit", "audit"),
            ]
        )
        y.update(original=x)
    assert sum("original" in y for y in cards.values()) == 40
    return cards, pairdata["routes"]


def verify(cards, d, sl):
    vids = {v for v, in d.execute("select id from videos")}
    ids = {v for v, in sl.execute("select id from videos where status='saved'")}
    assert not vids & ids and len(vids) == 8572 and len(ids) == 128
    cues = {
        (v, i): (a // 1000, b // 1000)
        for v, i, a, b in sl.execute("select id,seq,start_ms,end_ms from passages")
    }
    years = {}
    for k, x in cards.items():
        for t in x["refs"]:
            v = t["id"]
            if k.startswith("S"):
                a, b = cues[v, t["seq"]]
                assert v in ids and a <= t["sec"] <= b, (k, t)
            else:
                assert v in vids
                years.setdefault(t["date"][:4], []).append(t)
    # Decode only cited episodes, not whole archive shards.
    for year, refs in years.items():
        with (pair / "pages" / ("C" + year + ".js")).open("rb") as f, mmap.mmap(
            f.fileno(), 0, access=mmap.ACCESS_READ
        ) as mm:
            for t in refs:
                pos = mm.find(('["' + t["id"] + '",').encode())
                assert pos >= 0, t["id"]
                n = 65536
                while True:
                    try:
                        item, _ = json.JSONDecoder().raw_decode(
                            mm[pos : pos + n].decode("utf8", errors="ignore")
                        )
                        break
                    except json.JSONDecodeError:
                        if pos + n >= len(mm):
                            raise
                        n *= 2
                p = item[4]
                i = t["seq"]
                assert p[i][0] <= t["sec"] and (
                    i + 1 == len(p) or t["sec"] <= p[i + 1][0]
                ), t
    print("Checked", sum(len(x["refs"]) for x in cards.values()), "citation records")


def extra(sl):
    for v, seq, s, promo, body in sl.execute(
        "select id,seq,start_ms,promo,body from passages"
    ):
        if promo:
            continue
        for j, (_, _, words) in enumerate(topics, 1):
            if any(w in body for w in words.split("|")):
                yield j, v, seq, s // 1000


if __name__ == "__main__":
    cards, routes = load()
    sl = open_ro(lab / "library.sqlite3")
    verify(cards, source(), sl)
    hits = list(extra(sl))
    print(len(hits), len(set(x[1] for x in hits)), Counter(x[0] for x in hits))
