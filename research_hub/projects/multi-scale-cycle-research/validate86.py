from shape85 import prepare,estimate,score,pd,np,Path,paired
import json,subprocess
freeze="5b38341b08bb63f842b162f967f047f56374c423"
for name in ["design84.md","freeze86.md","shape85.py","screen.py","validate30.py","snapshot.json"]:
    assert subprocess.check_output(["git","show",freeze+":./"+name]).replace(b"\r\n",b"\n")==Path(name).read_bytes().replace(b"\r\n",b"\n")
def one(k):
    z,h=estimate(k,"2024","2027")
    f,_,_=prepare(k)
    assert z.index.equals(f.loc["2024":].index[:-h])
    for q,g in z.groupby(z.index.to_period("Q")):
        tr=f[f.end<q.start_time].dropna()
        z.loc[g.index,"stress"]=f.loc[g.index,"v"]>tr.v.quantile(.75)
    z.to_csv(".local/r86-"+k+".csv",lineterminator="\n")
    a=z[["U","T","TD","TDV","Down","EWMA","B","shape"]].sub(z.y,axis=0).pow(2)
    p=paired(a.B,a["shape"])
    for b in ["28","84"]:
        p[b]["adjusted"]=min(1,10*p[b]["p"])
    r=score(k,z,h)
    grp=a.groupby(z.stress).sum()
    s=1-grp["shape"]/grp.B
    npos=sum(r[f"phase{i}"]>0 for i in range(h))
    fails=[b for b in a if b!="shape" and a[b].mean()<=a["shape"].mean()]
    for key,valid in dict(gain=r["skill"]>=.01,annual=min(r[str(y)] for y in [2024,2025,2026])>0,phases=npos>h/2,
        omit=r["min_leave_year_out"]>0,blocks=r["omit2"]>0,risk=s.min()>=-.01,p28=p["28"]["adjusted"]<=.05,
        p84=p["84"]["adjusted"]<=.05).items():
        if not valid:
            fails.append(key)
    r.pop("pass_screen")
    r.pop("outcome")
    r.update(first=str(z.index[0].date()),last=str(z.index[-1].date()),bootstrap=p,stress=s[True],other=s[False],
        brier=a.mean().to_dict(),failed=fails,freeze=freeze,status="BLOCKED" if r["separated_events"]<30 or r["separated"]<100
        else ("REJECTED" if fails else "HISTORICAL_PREDICTIVE"))
    print(k,r["n"],r["separated_events"],r["skill"],r["2024"],r["2025"],r["2026"],s.to_dict(),p["28"]["adjusted"],p["84"]["adjusted"],fails)
    return r
if __name__=="__main__":
    Path("r86").mkdir(exist_ok=True)
    Path("r86/results.json").write_text(json.dumps({k:one(k) for k in ["SMH","BTCUSDT"]},indent=2,allow_nan=False)+"\n",encoding="utf8")
