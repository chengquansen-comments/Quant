from severity118 import severity,estimate,Path,pd,np,paired
import json,subprocess
freeze="76564077344fc2ef2fe8cc93b07861702f403baf"
for name in ("freeze119.md","design117.md","severity118.py","premarket99.py","morning101.py","validate30.py"):
    assert subprocess.check_output(["git","show",freeze+":./"+name]).replace(b"\r\n",b"\n")==Path(name).read_bytes().replace(b"\r\n",b"\n")
z=estimate(severity(),"2023","2027")
prior=pd.read_csv(".local/r102.csv",parse_dates=["day"],index_col="day")
assert prior.index.equals(z.index) and z.y.ge(.15).eq(prior.y).all()
z.to_csv(".local/r119.csv",lineterminator="\n")
a=z.drop(columns=["end","y"]).sub(z.y,axis=0).abs()
b=a.pow(2)
yr=a.groupby(z.index.year).sum()
trim=a.drop(z.y.nlargest(3).index)
out=dict(n=len(z),first=z.index[0].date().isoformat(),last=z.index[-1].date().isoformat(),
    freeze=freeze,mae=a.mean().to_dict(),mse=b.mean().to_dict(),tests={})
fail=[]
for base in ("SG","CG"):
    def gain(loss):
        return 1-loss.structural/loss[base]
    p=paired(a[base],a.structural)
    for h in ["28","84"]:
        p[h]["adjusted"]=min(1,p[h]["p"]*4)
    t=dict(skill=gain(a.mean()),mse_gain=gain(b.mean()),annual=gain(yr).to_dict(),trim=gain(trim.sum()),
        minyear=gain(yr.rsub(a.sum(),axis=1)).min(),bootstrap=p)
    for key,ok in dict(mae=t["skill"]>=.01,mse=t["mse_gain"]>=.01,annual=min(t["annual"].values())>0,
        omit=t["minyear"]>0,extreme=t["trim"]>0,blocks=p["omit2"]>0,p28=p["28"]["adjusted"]<=.05,
        p84=p["84"]["adjusted"]<=.05).items():
        if not ok:
            fail.append(base+"."+key)
    out["tests"][base]=t
for name in ("U","scaled","gap","S","C"):
    if a[name].mean()<=a.structural.mean():
        fail.append("vs."+name)
out.update(failed=fail,status="BLOCKED" if len(z)<500 else ("REJECTED" if fail else "HISTORICAL_UPDATE_ONLY"))
Path("r119").mkdir(exist_ok=True)
Path("r119/results.json").write_text(json.dumps(out,indent=2,allow_nan=False)+"\n",encoding="utf8")
print(out["mae"],out["mse"],out["failed"])
for k,v in out["tests"].items():
    print(k,v["skill"],v["mse_gain"],v["annual"])
