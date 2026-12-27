from collect import root, legacy, state, old, rows, channels, vtt
import sqlite3, hashlib, sys, time, re, collections

db = sqlite3.connect(root / "traders.sqlite3", timeout=45)


def init():
    db.executescript(
        """
    pragma journal_mode=WAL;
    create table if not exists videos(id text primary key,channel text,title text,day text,lang text,kind text,path text,sha text,segments int);
    create virtual table if not exists passages using fts5(body,video unindexed,sec unindexed);
    """
    )


def chunks(data):
    start = None
    prev = ""
    text = []
    for a, b, s in vtt.parse_vtt(data):
        if s == prev or (b - a <= 20 and prev.endswith(s)):
            continue
        new = s
        if prev and s.startswith(prev + " "):
            new = s[len(prev) :].strip()
        elif prev:
            tail = prev.split()
            for n in range(min(len(tail), 24), 0, -1):
                k = " ".join(tail[-n:])
                if s.startswith(k + " "):
                    new = s[len(k) :].strip()
                    break
        prev = s
        if start is not None and a - start >= 30000:
            yield " ".join(text), start // 1000
            start = None
            text = []
        if start is None:
            start = a
        text.append(new)
    if text:
        yield " ".join(text), start // 1000


def update():
    known = {i for i, in db.execute("select id from videos")}
    fresh = [vtt.read_json(p) for p in state.glob("*.json")]
    archive = list(old())
    queue = {x["id"]: x for x in archive}
    for name in channels:
        for x in rows(name):
            queue.setdefault(x["id"], dict(x, status="pending"))
    for x in fresh:
        queue[x["id"]] = x
    added = 0
    for batch, folder in [(fresh, root), (archive, legacy)]:
        for x in batch:
            i = x["id"]
            if i in known or x["status"] != "saved":
                continue
            p = folder / x["file"]
            data = p.read_bytes()
            if hashlib.sha256(data).hexdigest() != x["sha256"]:
                raise ValueError(i)
            parts = list(chunks(data))
            db.executemany(
                "insert into passages values(?,?,?)", ((t, i, s) for t, s in parts)
            )
            db.execute(
                "insert into videos values(?,?,?,?,?,?,?,?,?)",
                (
                    i,
                    x["channel"],
                    x["title"],
                    x["upload_date"],
                    x["language"],
                    x["track_kind"],
                    str(p),
                    x["sha256"],
                    len(parts),
                ),
            )
            known.add(i)
            added += 1
            if added % 50 == 0:
                db.commit()
                print("indexed", len(known), flush=True)
    db.commit()
    report = {}
    for name in channels:
        report[name] = dict(
            collections.Counter(
                x["status"] for x in queue.values() if x["channel"] == name
            )
        )
    vtt.write_json(
        root / "coverage.json",
        dict(time=time.ctime(), indexed=len(known), channels=report),
    )
    print(time.ctime(), len(known), added, flush=True)


def find(q, name):
    sql = """select channel,title,day,video,sec,body from passages join videos on videos.id=video where """
    cn = re.search("[一-鿿]", q)
    sql += "instr(body,?)" if cn else "passages match ?"
    args = [q if cn else '"' + q.replace('"', '""') + '"']
    if name:
        sql += " and channel=? collate nocase"
        args.append(name)
    if not cn:
        sql += " order by rank"
    seen = set()
    for c, t, d, i, s, b in db.execute(sql, args):
        if i in seen:
            continue
        print(c, d, t, "https://youtu.be/" + i + "?t=" + str(s), b, sep="\n")
        seen.add(i)
        if len(seen) >= 6:
            break


if __name__ == "__main__":
    if sys.argv[1] == "search":
        find(sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else "")
    else:
        init()
        update()
        while sys.argv[1] == "watch":
            time.sleep(90)
            update()
