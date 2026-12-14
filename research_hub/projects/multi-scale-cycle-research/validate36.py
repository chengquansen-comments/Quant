from policy35 import matrix,schedule,ridge,C,HAR,pd,np,Path,write
from validate30 import paired,subprocess,json
freeze="5ce626ca8a53b63ca3de0fe71a7b78356ac1397c"
for file in ["freeze36.md","design34.md","policy35.py","calendar28.py","r34/soxs.json","r34/tentative.csv"]:
    assert subprocess.check_output(["git","show",freeze+":./"+file]).replace(b"\r\n",b"\n")==Path(file).read_bytes().replace(b"\r\n",b"\n")
f=matrix("SOXS")
days=pd.get_dummies(f.end.dt.dayofweek,prefix="d",dtype=float)
f=f.join(days)
f["scheduled"]=f.end.isin(schedule()).astype(float)
parts=[]
for q,g in f.loc["2024":].groupby(lambda d:d.to_period("Q")):
    tr=f[f.end<q.start_time]
    assert len(tr)>=500
    z=g[["y","end","scheduled"]].copy()
    for name,base in [("C",C),("HAR",HAR)]:
        v=base+list(days.columns)
        z[name]=ridge(tr,g,v)
        z[name+"plus"]=ridge(tr,g,v+["scheduled"])
    parts.append(z)
z=pd.concat(parts)
z.to_csv(".local/r36.csv",lineterminator="\n")
Path("r36").mkdir(exist_ok=True)
sub=z.scheduled>0
a=z[["C","Cplus","HAR","HARplus"]].sub(z.y,axis=0).pow(2)
yr=a.groupby(a.index.year).sum()
out=dict(freeze=freeze,n=len(a),meetings=int(sub.sum()),tests={},loss=a.mean().to_dict())
fail=[]
for name in ["C","HAR"]:
    x=name+"plus"
    def skill(v):
        return 1-v[x]/v[name]
    b=paired(a[name],a[x])
    gain=(a[name]-a[x])[sub]
    for key in ["28","84"]:
        b[key]["adjusted"]=min(1,16*b[key]["p"])
    b.update(skill=skill(a.sum()),annual=skill(yr).to_dict(),min_year=skill(yr.rsub(a.sum(),axis=1)).min(),
        on=skill(a[sub].sum()),off=skill(a[~sub].sum()),won=int((gain>0).sum()),lost=int((gain<0).sum()),
        omit_two_dates=skill(a.drop(gain.nlargest(2).index).sum()))
    for k,v in dict(gain=b["skill"]>=.01,years=min(b["annual"].values())>0,delete_year=b["min_year"]>0,
        omit_dates=b["omit_two_dates"]>0,event=b["on"]>0,other=b["off"]>=-.01,
        p28=b["28"]["adjusted"]<=.05,p84=b["84"]["adjusted"]<=.05).items():
        if not v:
            fail.append(name+"."+k)
    out["tests"][name]=b
    print(name,b["skill"],b["annual"],b["on"],b["off"],b["won"],b["lost"],b["omit_two_dates"],b["28"]["adjusted"],b["84"]["adjusted"])
out.update(failed=fail,status="BLOCKED" if sub.sum()<30 else ("REJECTED" if fail else "HISTORICAL_PREDICTIVE"))
assert out["status"]=="BLOCKED"
print(out["n"],out["meetings"],out["status"],fail)
Path("r36/results.json").write_text(json.dumps(out,indent=2,allow_nan=False)+"\n",encoding="utf8")
