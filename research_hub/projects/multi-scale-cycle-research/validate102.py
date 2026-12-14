from morning101 import inputs,walk,pd,np,fit,Path,paired
from opening29 import bars
import json,subprocess
freeze="587886967dba8e8dbf08cd5db5d0996a7dbeb02c"
for name in ["freeze102.md","design99.md","design100.md","morning101.py","screen.py","premarket99.py","r66/checks.json","r100/input.json"]:
    assert subprocess.check_output(["git","show",freeze+":./"+name]).replace(b"\r\n",b"\n")==Path(name).read_bytes().replace(b"\r\n",b"\n")
f=inputs()
z=walk(f,"risk","2023","2027")
a=f.assign(y=f.risk,end=f.end_risk).dropna(subset=["t","dd","v","down","ew","g","abs_g","range_day","x","activity","end","y"])
for q,g in z.groupby(z.index.to_period("Q")):
    tr=a[a.end<q.start_time]
    assert g.n_train.eq(len(tr)).all()
    z.loc[g.index,"Down"]=fit(tr[["down"]].values,tr.y.values,a.loc[g.index,["down"]].values)
d=bars()
assert z.index.equals(d.loc["2023":].index[:-4])
at_open=d.open*1.00036+d.close.shift()*.05*d.index.to_series().diff().dt.days/365>=1.15*d.close.shift()
z["open_hit"]=at_open.loc[z.index]
assert z.loc[z.open_hit,"y"].eq(1).all()
z.to_csv(".local/r102.csv",lineterminator="\n")
loss=z[["U","gap","B","BG","Down","DG"]].sub(z.y,axis=0).pow(2)
yr=loss.groupby(loss.index.year).sum()
hits=[]
end=pd.Timestamp.min
for t,g in z.iterrows():
    if t>end:
        end=g.end
        hits.append(g.y)
out=dict(freeze=freeze,n=len(z),events=int(z.y.sum()),separated=len(hits),separated_events=int(sum(hits)),
    first=str(z.index[0].date()),last=str(z.index[-1].date()),last_label=str(z.end.max().date()),
    brier=loss.mean().to_dict(),open_hit=int(z.open_hit.sum()),tests={})
fail=[]
for b,x in [("B","BG"),("Down","DG")]:
    p=paired(loss[b],loss[x])
    for block in ["28","84"]:
        p[block]["adjusted"]=min(1,p[block]["p"]*4)
    annual=1-yr[x]/yr[b]
    delta=loss[b]-loss[x]
    on=z.open_hit
    r=dict(skill=1-loss[x].sum()/loss[b].sum(),annual=annual.to_dict(),bootstrap=p,
        open_contribution=delta[on].sum()/len(delta),other_contribution=delta[~on].sum()/len(delta),
        ex_open=1-loss[x][~on].sum()/loss[b][~on].sum())
    for key,condition in dict(minimum=r["skill"]>=.01,years=annual.min()>0,blocks=p["omit2"]>0,
        opponents=loss[x].mean()<min(loss.U.mean(),loss.gap.mean()),p28=p["28"]["adjusted"]<=.05,
        p84=p["84"]["adjusted"]<=.05).items():
        if not condition:
            fail.append(b+"."+key)
    out["tests"][b]=r
out.update(failed=fail,status="BLOCKED" if len(hits)<100 or sum(hits)<30 else ("REJECTED" if fail else "HISTORICAL_UPDATE_ONLY"))
Path("r102").mkdir(exist_ok=True)
Path("r102/results.json").write_text(json.dumps(out,indent=2,allow_nan=False)+"\n",encoding="utf8")
print(out)
