from barrier73 import states,predict,bars,pd,np,fit,Path,paired
import json,subprocess
freeze="c77a72f3da88fe409a50e61b20cad6742b829e8f"
for name in ["design72.md","freeze74.md","barrier73.py","screen.py","validate30.py","r73/scores.csv"]:
    assert subprocess.check_output(["git","show",freeze+":./"+name]).replace(b"\r\n",b"\n")==Path(name).read_bytes().replace(b"\r\n",b"\n")
def one(d,j):
    f=states(d,j)
    z=predict(f,"2023","2027")
    z=z[z.origin>="2023-01-01"].copy()
    f["x2"]=f.x**2
    for q,g in z.groupby(z.index.to_period("Q")):
        tr=f[f.end<q.start_time].dropna()
        assert g.n_train.eq(len(tr)).all()
        cols=["t","dd","v","down","ew","x","x2"]
        z.loc[g.index,"curve"]=fit(tr[cols].values,tr.y.values,f.loc[g.index,cols].values)
    z.to_csv(f".local/r74-{j}.csv",lineterminator="\n")
    lim=pd.Timestamp.min
    events=[]
    for r in z.itertuples():
        if r.origin>=lim:
            events.append(r.y)
            lim=r.end
    a=z.drop(columns=["y","n_train","origin","end"]).sub(z.y,axis=0).pow(2)
    years=a.groupby(a.index.year).sum()
    old=pd.read_csv("r73/scores.csv").set_index("id").loc[f"age{j}"]
    out=dict(n=len(z),events=int(z.y.sum()),separated=len(events),separated_events=int(sum(events)),
        brier=a.mean().to_dict(),distance_gain=1-a.C.mean()/a.B.mean(),tests={},freeze=freeze)
    strict=len(events)>=100 and sum(events)>=30 and old.separated>=100 and old.separated_events>=30
    fail=[]
    for b in ["S","C"]:
        x=b+"plus"
        y=1-years[x]/years[b]
        omit=(1-(a[x].sum()-years[x])/(a[b].sum()-years[b])).min()
        p=paired(a[b],a[x])
        for length in ("28","84"):
            p[length]["adjusted"]=min(1,p[length]["p"]*16)
        p.update(skill=1-a[x].sum()/a[b].sum(),annual=y.to_dict(),min_year=omit)
        for label,ok in dict(gain=p["skill"]>=.01,years=(y>0).sum()>=3,omit=omit>0,omit2=p["omit2"]>0,
            alternatives=a[x].sum()<a[["U","B","Down","EWMA"]].sum().min(),curve=b=="S" or a[x].sum()<a.curve.sum(),
            p28=p["28"]["adjusted"]<=.05,p84=p["84"]["adjusted"]<=.05).items():
            if not ok:
                fail.append(b+"."+label)
        out["tests"][b]=p
    out.update(failed=fail,status="BLOCKED" if not strict else ("REJECTED" if fail else "HISTORICAL_PREDICTIVE"))
    print(j,len(z),len(events),sum(events),out["distance_gain"],out["tests"]["C"]["skill"],out["tests"]["S"]["skill"],out["status"],fail)
    return out
if __name__=="__main__":
    d=bars()
    Path("r74").mkdir(exist_ok=True)
    Path("r74/results.json").write_text(json.dumps({f"age{j}":one(d,j) for j in [1,2,3,4]},indent=2,allow_nan=False)+"\n",encoding="utf8")
