from sip67 import prepare,source,pd,np,Path,json
from signals21 import frame,evaluate
from validate30 import paired,subprocess
freeze="5906c6d94157e247675318b66e0f6b4d079b710f"
for name in ["freeze70.md","design68.md","design66.md","sip67.py","anchor69.py","direct.py","signals21.py",
             "screen.py","validate30.py","r66/checks.json","snapshot.json","soxs.sha256"]:
    assert subprocess.check_output(["git","show",freeze+":./"+name]).replace(b"\r\n",b"\n")==Path(name).read_bytes().replace(b"\r\n",b"\n")
d,h,o,c,a,info=prepare()
assert info==json.loads(Path("r66/checks.json").read_bytes())
x=np.log(c).diff(axis=1)
x[0]=np.log(c[0]/o[0])
rv=x.pow(2).sum(axis=1,min_count=26).pow(.5).where(a.full)
b,_=source()
low=b.groupby("day").l.min().reindex(d.index)
control=np.log(h.max(axis=1)/low).where(a.full)
df,_=frame("SOXS",rv,control)
z=evaluate(df,"2023","2027")
assert z.index.equals(d.index[a.full&(d.index>=pd.Timestamp("2023"))&(d.index<=pd.Timestamp("2026-10-14"))])
for q,g in z.groupby(z.index.to_period("Q")):
    tr=df[df.end<q.start_time].dropna()
    z.loc[g.index,"stress"]=df.loc[g.index,"v"]>tr.v.quantile(.75)
z.to_csv(".local/r70.csv",lineterminator="\n")
a=z[["B","X","U","T","TD","TDV","Down","EWMA","fast","control"]].sub(z.y,axis=0).pow(2)
def skill(t):
    return 1-t.X/t.B
def scenario(rate):
    tmp=df.copy()
    fee=(d.close.shift()*d.index.to_series().diff().dt.days*rate/365).fillna(0).cumsum()
    p=(d.high*1.00036+fee).rolling(5).max().shift(-5)
    tmp["y"]=(p-fee>=d.close*1.15).astype(float).where(p.notna())
    assert tmp.y.notna().sum()==len(d)-5
    if rate==.05:
        assert tmp.y.loc[z.index].equals(z.y)
    u=evaluate(tmp,"2023","2027")
    assert z.index.equals(u.index)
    return skill(u[["B","X"]].sub(u.y,axis=0).pow(2).sum())
separated=[]
limit=pd.Timestamp.min
for t,r in z.iterrows():
    if t>=limit:
        separated.append(r.y)
        limit=r.end
annual=a.groupby(z.index.year).sum()
risk=skill(a.groupby(z.stress).sum())
boot=paired(a.B,a.X)
out=dict(freeze=freeze,n=len(a),events=int(z.y.sum()),separated=len(separated),separated_events=int(sum(separated)),
    first=str(z.index[0].date()),last=str(z.index[-1].date()),skill=skill(a.sum()),annual=skill(annual).to_dict(),
    worst_year_out=skill(annual.rsub(a.sum(),axis=1)).min(),stress=risk[True],other=risk[False],
    rates={str(k):scenario(k) for k in [0.,.05,.10]},brier=a.mean().to_dict(),bootstrap=boot)
assert abs(out["rates"]["0.05"]-out["skill"])<1e-12
failed=[k for k,v in out["brier"].items() if k!="X" and v<=out["brier"]["X"]]
for k,ok in dict(gain=out["skill"]>=.01,years=(skill(annual)>0).sum()>=3,omit=out["worst_year_out"]>0,
        blocks=boot["omit2"]>0,risk=risk.min()>=-.01,costs=min(out["rates"].values())>0,
        p28=boot["28"]["adjusted"]<=.05,p84=boot["84"]["adjusted"]<=.05).items():
    if not ok:
        failed.append(k)
out.update(failed=failed,status="BLOCKED" if len(separated)<100 or sum(separated)<30 else ("REJECTED" if failed else "HISTORICAL_PREDICTIVE"))
Path("r70").mkdir(exist_ok=True)
Path("r70/results.json").write_text(json.dumps(out,indent=2,allow_nan=False)+"\n",encoding="utf8")
print(out)
