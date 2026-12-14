"""Extract a local, hash-locked research snapshot without touching the active catalog."""
from pathlib import Path
import hashlib, json, sys
import duckdb
import pandas as pd

cache=Path(".local")
cache.mkdir(exist_ok=True)
src=Path(sys.argv[1]).resolve()
manifest=src/"normalized/manifest.json"
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
before=sha(manifest)
db=duckdb.connect(config={"threads":3})
for key in ("bars","observations"):
    files=json.loads(manifest.read_bytes())["files"][key]
    db.read_parquet([str(src/x.replace(chr(92),"/")) for x in files]).create_view(key)
bars=db.sql("""select symbol,session as day,close,quality,available_at,close_time from bars where interval='1d' and
((source='binance' and market='spot' and adjustment='raw' and symbol in ('BTCUSDT','ETHUSDT')) or
(source='alpaca' and market='us_equity' and adjustment='split' and symbol in ('SOXX','SMH','SOXS','QQQ','SPY','HYG','LQD','TLT')))
order by symbol,session,available_at""").df()
obs=db.sql("""select series,observation_time,value,vintage_start,available_at,published_at from observations where quality='PASS' and
((source='binance' and series='funding_rate' and instrument_id='binance:usdm:BTCUSDT') or
(source='fred' and series in ('DGS2','BAMLH0A0HYM2','NFCI')) or (source='cboe' and series='VIX') or
(source='honghao2027_alfred' and series in ('HH2027__DTWEXBGS','HH2027__IPG3344S','HH2027__BAMLC0A0CM','HH2027__BAMLH0A0HYM2')))
order by series,observation_time,vintage_start,available_at""").df()
assert sha(manifest)==before
assert bars.groupby(["symbol","day"]).close.nunique().max()==1
assert (bars.close>0).all()
info={"manifest_sha256":before,"duckdb":duckdb.__version__,"pandas":pd.__version__,
      "duplicate_bars":int(bars.duplicated(["symbol","day"]).sum()),
      "bars":{},"obs":{},"inputs":{}}
bars=bars.drop_duplicates(["symbol","day"])
for s,g in bars.groupby("symbol"):
    info["bars"][s]=[str(g.day.min()),str(g.day.max()),len(g),int(g.quality.ne("PASS").sum())]
for s,g in obs.groupby("series"):
    info["obs"][s]=[str(pd.to_datetime(g.observation_time.min(),unit="ms").date()),
                    str(pd.to_datetime(g.observation_time.max(),unit="ms").date()),len(g),g.observation_time.nunique()]
for name,df in [("bars",bars),("obs",obs)]:
    tmp=cache/(name+".tmp")
    df.to_csv(tmp,index=False,lineterminator="\n")
    dest=cache/(name+".csv")
    info["inputs"][name]=sha(tmp)
    if Path("snapshot.json").exists():
        assert info["inputs"][name]==json.loads(Path("snapshot.json").read_bytes())["inputs"][name], "changed archive, create new version"
    tmp.replace(dest)
if not Path("snapshot.json").exists():
    Path("snapshot.json").write_text(json.dumps(info,indent=2),encoding="utf8")
print(info)
