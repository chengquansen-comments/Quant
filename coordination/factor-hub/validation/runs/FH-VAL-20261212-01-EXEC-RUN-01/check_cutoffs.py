"""Exact strict-data cutoffs and BTC collector gates in temporary directories."""
from datetime import date, datetime, timezone
from email.utils import formatdate
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import json
import shutil

from tools.data_center.factor_hub_visibility import sessions_for
from tools.researchops import btc_spot as btc

def enabled(root,at):
    root.joinpath(btc.GRANT).write_text(json.dumps(dict(granted_at_ms=at-1,scope=btc.SCOPE)),encoding="utf-8")

def check_collect():
    midnight=btc.date_ms(date(2026,12,13))
    slot=midnight+12*60000+2000
    close=midnight-1
    outputs=[]
    for lag,expect in ((900000,"strict"),(900001,"observed_late")):
        receive=close+lag
        with TemporaryDirectory() as home:
            root=Path(home);enabled(root,slot)
            body=json.dumps([[midnight-btc.DAY,"1","1","1","1","10",close,"10"]]).encode()
            date_header=formatdate(receive/1000,usegmt=True)
            with patch.object(btc,"now_ms",return_value=slot),patch.object(btc,"fetch",return_value=(body,receive,200,date_header)) as mock:
                r=btc.collect(root)
                assert r["status"]==expect and r["bar_count"]==1 and mock.call_count==1,r
            q=dict(dataset="crypto_spot",assets=["BTCUSDT"],mode="strict",decision_clock="utc_close",
                   return_basis="price",start="2026-12-12",end="2026-12-13",as_of=receive)
            present=btc.strict_panel(root,q)["coverage"][0]["present"]
            assert present==int(expect=="strict")
            outputs.append(dict(case="synthetic_latency",latency_ms=lag,status=expect,strict_rows=present))
    for code,grant in (("pending_explicit_lab_scope",False),("disk_space_insufficient",True)):
        with TemporaryDirectory() as home:
            root=Path(home)
            if grant:enabled(root,slot)
            mem=shutil._ntuple_diskusage(1,1,0)
            with patch.object(btc,"now_ms",return_value=slot),patch.object(btc.shutil,"disk_usage",return_value=mem),patch.object(btc,"fetch") as mock:
                actual=btc.collect(root)
            assert actual["status"]==code and not mock.called and not btc.db_path(root).exists()
            outputs.append(dict(case=code,requests=0,database_created=False))
    return outputs

def check_early_close():
    cutoff=int(datetime(2025,11,29,tzinfo=timezone.utc).timestamp()*1000)
    d=date(2025,11,28)
    schedule=sessions_for("us_equity", d,d,cutoff,"xnys_close",detailed=True)
    assert len(schedule)==1
    close=datetime.fromtimestamp(schedule[0]["close_at"]/1000,timezone.utc)
    assert close.isoformat()=="2025-11-28T18:00:00+00:00"
    end=int(close.timestamp()*1000)
    assert schedule[0]["information_cutoff_at"]==end+900000
    too_early=sessions_for("us_equity",d,d,end-1,"xnys_close",detailed=True)
    assert not too_early
    return dict(case="local_XNYS_early_close_fixture",day=d.isoformat(),close_utc=close.isoformat(),available_before_close=len(too_early))

if __name__=="__main__":
    print(json.dumps([check_early_close(),*check_collect()],indent=2))
