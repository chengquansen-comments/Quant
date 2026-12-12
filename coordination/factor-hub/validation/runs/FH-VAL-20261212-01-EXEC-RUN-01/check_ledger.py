"""Read-only validation of the five due closes and isolated SQLite recovery/budgets."""
from contextlib import closing
from datetime import date, datetime, time, timedelta, timezone
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import json
import sqlite3

from tools.data_center.storage import canonical
from tools.researchops import btc_spot as btc
from tools.researchops.evidence import LOCAL, OUT, SHARDS, census, read

CN=timezone(timedelta(hours=8))
UTC=timezone.utc
PROTOCOL="57de9bad02d05a73b3ae78b5"

def ts(ms):
    return datetime.fromtimestamp(ms/1000,CN).isoformat(timespec="milliseconds") if ms is not None else None

def open_ro(path):
    db=sqlite3.connect(path.resolve().as_uri()+"?mode=ro",uri=True)
    db.row_factory=sqlite3.Row
    return db

def rows(db, table):
    return [tuple(r) for r in db.execute("SELECT * FROM "+table+" ORDER BY 1")]

def copy_and_restore(paths):
    out=[]
    with TemporaryDirectory(prefix="fh-val-db-recovery-") as temp:
        for name,path,tables in paths:
            with closing(open_ro(path)) as src, closing(sqlite3.connect(Path(temp)/(name+".sqlite"))) as dst:
                src.backup(dst)
                integrity=dst.execute("PRAGMA quick_check").fetchone()[0]
                exact=all(rows(src,table)==rows(dst,table) for table in tables)
                assert integrity=="ok" and exact,(name,integrity,exact)
                out.append(dict(shard=name,quick_check=integrity,tables=len(tables),same_selected_rows=exact))
    return out

def boundaries():
    # Intentionally synthetic times, never fetch. Each case isolates one daily cap.
    u=datetime(2026,12,13,16,tzinfo=UTC)
    cases=[("utc_cap",u-timedelta(seconds=1),u),("beijing_cap",u+timedelta(hours=8)-timedelta(seconds=1),u+timedelta(hours=8))]
    out=[]
    for name,orig,over in cases:
        with TemporaryDirectory(prefix="fh-val-quota-") as temp, patch.object(btc,"fetch",side_effect=AssertionError("no network allowed")) as fetch:
            root=Path(temp)
            a,b=(int(x.timestamp()*1000) for x in (orig,over))
            offsets=[0,8*btc.HOUR]
            same=[(a+x)//btc.DAY==(b+x)//btc.DAY for x in offsets]
            assert same==([True,False] if name=="utc_cap" else [False,True])
            for i in range(10):
                assert btc.reserve(root,f"fixture-{i}","daily",0,a)=="reserved"
            result=btc.reserve(root,"fixture-extra","daily",0,b)
            with closing(btc.read_db(root)) as db:
                count=db.execute("SELECT count(*) FROM request WHERE status='reserved'").fetchone()[0]
            assert result=="daily_budget_exhausted" and count==10 and not fetch.called
            out.append(dict(case=name,retained_reservations=count,eleventh=result,external_fetch_calls=0))
    return out

def main():
    anchor=read(OUT/"btc-activation-frozen-before.json")
    protocols=census()
    assert anchor=={r["id"]:r["content_sha256"] for r in protocols["rows"]}
    current={r["id"]:r for r in protocols["rows"]}["phase5/"+PROTOCOL]
    days=[]
    strict_ends=[]
    with closing(open_ro(btc.db_path(OUT))) as db, closing(open_ro(LOCAL/SHARDS["5"])) as market:
        receipt_rows=db.execute("SELECT * FROM request ORDER BY requested_ms").fetchall()
        assert len({r["slot"] for r in receipt_rows})==len(receipt_rows)
        archive=0
        for r in receipt_rows:
            b=db.execute("SELECT * FROM bar WHERE request_slot=? ORDER BY period_start",(r["slot"],)).fetchall()
            if r["raw"] is None:
                assert not b and r["received_ms"] is None
                continue
            assert sha256(r["raw"]).hexdigest()==r["sha256"]
            data=json.loads(r["raw"])
            assert len(data)==len(b)
            for raw,line in zip(data,b):
                assert (raw[0],raw[6])==(line["period_start"],line["period_end"])
                assert list(map(float,(*raw[1:5],raw[7])))==[line[k] for k in ("open","high","low","close","quote_volume")]
            if r["status"]=="warmup_archive":
                archive+=len(b)
            if r["kind"]=="daily" and r["status"]=="strict":
                assert len(b)==1 and r["period_end"]<r["received_ms"]<=r["period_end"]+900_000
                assert b[0]["period_start"]==r["period_end"]+1-btc.DAY and b[0]["period_end"]==r["period_end"]
                from email.utils import parsedate_to_datetime
                assert int(parsedate_to_datetime(r["server_date"]).timestamp()*1000)>r["period_end"]
                strict_ends.append(r["period_end"])
        for i in range(5):
            d=date(2026,12,8)+timedelta(days=i)
            market_day=d-timedelta(days=1)
            end=int(datetime.combine(d,time(8),CN).timestamp()*1000)-1
            raw=[r for r in receipt_rows if r["kind"]=="daily" and r["period_end"]==end]
            cap=market.execute("SELECT status,logged_at FROM market_forward_captures WHERE protocol=? AND day=?",
                               (PROTOCOL,market_day.isoformat())).fetchall()
            assert len(cap)<=1
            strict=[r for r in raw if r["status"]=="strict"]
            days.append(dict(date_beijing=d.isoformat(),session_utc=market_day.isoformat(),slots=len(raw),strict=len(strict),
                             received=[ts(r["received_ms"]) for r in strict],
                             response_hashes=[r["sha256"] for r in strict],
                             phase5=[dict(r) for r in cap]))
        assert len(set(strict_ends))==len(strict_ends)
        labels=market.execute("SELECT count(*) FROM market_forward_labels WHERE protocol=?",(PROTOCOL,)).fetchone()[0]
    tail=0
    last_day=int(datetime(2026,12,12,8,tzinfo=CN).timestamp()*1000)-1
    for back in range(22):
        if last_day-back*btc.DAY not in strict_ends: break
        tail+=1
    live=read(OUT/"live.json")
    with closing(open_ro(OUT/"ops.db")) as db:
        lease=db.execute("SELECT until FROM research_ops_leases WHERE id='researchops'").fetchone()
    checks=copy_and_restore([
       ("receipt",btc.db_path(OUT),["request","bar"]),
       ("phase3",LOCAL/SHARDS["3"],["auto_research_forwards"]),
       ("phase4",LOCAL/SHARDS["4"],["factor_discovery_forwards"]),
       ("phase5",LOCAL/SHARDS["5"],["market_forward_protocols","market_forward_captures","market_forward_labels"]),
       ("phase6-to9",LOCAL/SHARDS["6"],["prediction_protocols","decision_protocols","evolution_research_protocols","portfolio_research_protocols"]),
       ("governance",OUT/"ops.db",["research_ops_leases"]),
    ])
    print(json.dumps(dict(days=days, archive_bars=archive,strict_in_last_22=sum(last_day-21*btc.DAY<=x<=last_day for x in strict_ends),
                  consecutive_tail=tail,counts=current["counts"],labels=labels,frozen=len(anchor),published=protocols["registered"],
                  last_heartbeat_utc=live["heartbeat"],last_lease_until_utc=lease[0],last_heartbeat_lanes=len(live["lanes"]),
                  integrity_copies=checks,daily_budgets=boundaries()),ensure_ascii=False,indent=2))

if __name__=="__main__":
    main()
