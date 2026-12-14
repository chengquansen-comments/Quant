from tff130 import fields,assemble,get,prices,lock,pd,np,Path,json
from eth131 import raw
from signals21 import frame,evaluate
from conditional23 import bootstrap
import subprocess
freeze="df44c066c705ab310352c64623f3f0a235394fdd"
for name in ["freeze131.md","design129.md","tff130.py","screen.py","signals21.py","r129/ETHUSDT.json"]:
    assert subprocess.check_output(["git","show",freeze+":./"+name]).replace(b"\r\n",b"\n")==Path(name).read_bytes().replace(b"\r\n",b"\n")
Path("r131").mkdir(exist_ok=True)
(k,x,c,ix,stop),_=assemble(get(),"146021")
a=raw()
assert a.observed.dt.dayofweek.eq(1).all() and a.observed.is_unique and a.cftc_contract_market_code.eq("146021").all()
z=a.set_index("observed")[fields[3:]]
assert (z>=0).all().all() and z.open_interest_all.gt(0).all()
assert z.tot_rept_positions_long_all.add(z.nonrept_positions_long_all).eq(z.open_interest_all).all()
assert z.tot_rept_positions_short.add(z.nonrept_positions_short_all).eq(z.open_interest_all).all()
lock(z,"r131/input.json")
z.index+=pd.Timedelta(days=10)
v=(z.lev_money_positions_long-z.lev_money_positions_short)/z.open_interest_all
mgr=(z.asset_mgr_positions_long-z.asset_mgr_positions_short)/z.open_interest_all
def extend(s,t):
    new=t.reindex(s.index,method="ffill",tolerance=pd.Timedelta(days=6))
    assert not (s.notna()&new.notna()).any()
    return s.combine_first(new)
df,h=frame(k,extend(x,v),extend(c,mgr))
# The old training window is bounded by label maturity, including carried inputs.
crossing=df.index.to_series().lt("2026-01-01") & df.end.ge(pd.Timestamp(stop))
assert df.loc[crossing].dropna().shape[0]==18
df=df.loc[~crossing]
assert df.loc[:"2025-12-31"].dropna().end.max()<pd.Timestamp(stop)
pred=evaluate(df,"2026","2027")
g=pred[pred.index.isin(v.index)]
g.to_csv(".local/r131.csv",lineterminator="\n")
assert g.index.to_series().diff().dropna().dt.days.eq(7).all()
loss=g[["U","T","TD","TDV","Down","EWMA","B","X","fast","control"]].sub(g.y,axis=0).pow(2)
q=loss.groupby(g.index.to_period("Q")).sum()
annual=1-q.X/q.B
best=(loss.B-loss.X).rolling(4).sum().idxmax()
rest=loss[(loss.index>best)|(loss.index<=best-pd.Timedelta(days=28))]
out=dict(training={str(q):int(t.n_train.iloc[0]) for q,t in g.groupby(g.index.to_period("Q"))},n=len(g),events=int(g.y.sum()),first=g.index[0].date().isoformat(),last=g.index[-1].date().isoformat(),
    brier=loss.mean().to_dict(),skill=1-loss.X.mean()/loss.B.mean(),quarters={str(i):v for i,v in annual.items()},
    omit4=1-rest.X.mean()/rest.B.mean(),bootstrap={},status="BLOCKED",freeze=freeze)
rejected=["years","separated","publication_version"]
if out["events"]<30:
    rejected.append("events")
for block in (4,12):
    p=bootstrap((loss.B-loss.X).values,block)
    p["adjusted"]=min(1,p["p"]*6)
    out["bootstrap"][str(block)]=p
    if p["adjusted"]>.05:
        rejected.append("p"+str(block))
if out["skill"]<.01:
    rejected.append("gain")
if annual.min()<=0:
    rejected.append("quarters")
if out["omit4"]<=0:
    rejected.append("omit4")
rejected.extend(["vs."+key for key in loss if key!="X" and loss[key].mean()<=loss.X.mean()])
out["failed"]=rejected
Path("r131/results.json").write_text(json.dumps(out,indent=2,allow_nan=False)+"\n",encoding="utf8")
print(out)
