from survive125 import bars,panel,observations,forecast,score,Path,pd,np,paired
import json,subprocess
freeze="c1412b47f85b0d9499ac2315b0f61e9357c5a17f"
for name in ["freeze126.md","design124.md","survive125.py","barrier73.py","screen.py","premarket99.py","validate30.py"]:
    assert subprocess.check_output(["git","show",freeze+":./"+name]).replace(b"\r\n",b"\n")==Path(name).read_bytes().replace(b"\r\n",b"\n")
f=panel(bars(),observations(),1)
z=forecast(f,"2023","2027","2023")
z.to_csv(".local/r126.csv",lineterminator="\n")
ref=score(z,1)
a=z[["U","S","C","SG","CG","P","PZ"]].sub(z.y,axis=0).pow(2)
ordinary=a[f.loc[z.index,"P"]>0]
annual=a.groupby(a.index.year).sum()
out=dict(freeze=freeze,n=len(z),events=ref["events"],separated=ref["separated"],separated_events=ref["separated_events"],
    first=str(z.index[0].date()),last=str(z.index[-1].date()),brier=a.mean().to_dict(),tests={},concurrent={},already_over=len(a)-len(ordinary))
def check(b,x):
    p=paired(a[b],a[x])
    for length in ["28","84"]:
        p[length]["adjusted"]=min(1,16*p[length]["p"])
    gain=1-a[x].mean()/a[b].mean()
    y=1-annual[x]/annual[b]
    omit=(1-(a[x].sum()-annual[x])/(a[b].sum()-annual[b])).min()
    conditions=dict(minimum=gain>=.01,years=(y>0).sum()>=3,mean=a[x].mean()<a.U.mean(),omit=omit>0,
        blocks=p["omit2"]>0,p28=p["28"]["adjusted"]<=.05,p84=p["84"]["adjusted"]<=.05)
    return dict(skill=gain,annual=y.to_dict(),omit=omit,bootstrap=p,
        excluding_already_over=1-ordinary[x].mean()/ordinary[b].mean(),failed=[k for k,v in conditions.items() if not v])
for b in ["S","C"]:
    x=b+"G"
    out["tests"][b]=check(b,x)
    for other in ("P","PZ"):
        out["concurrent"][x+"_vs_"+other]=check(other,x)
fail=[b+"."+k for b,v in out["tests"].items() for k in v["failed"]]
out["failed"]=fail
out["status"]="BLOCKED" if out["separated"]<100 or out["separated_events"]<30 else ("REJECTED" if fail else "HISTORICAL_UPDATE_ONLY")
out["additional"]=all(not t["failed"] and t["skill"]>.01 for t in out["concurrent"].values())
Path("r126").mkdir(exist_ok=True)
Path("r126/results.json").write_text(json.dumps(out,indent=2,allow_nan=False)+"\n",encoding="utf8")
print(out["status"],out["n"],out["separated"],out["separated_events"],out["already_over"],fail)
print(out["brier"])
for k,v in out["tests"].items():
    print(k,v["skill"],v["annual"],v["excluding_already_over"],v["bootstrap"]["28"]["adjusted"],v["bootstrap"]["84"]["adjusted"])
print({k:v["skill"] for k,v in out["concurrent"].items()})
