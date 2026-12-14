from counts146 import pd,np,raw,forecast,loss,paired,Path,json
import subprocess
freeze="d2ccec0826aab85c96cf4f58e49e284ed4073c45"
for name in ["freeze147.md","design145.md","counts146.py","calendar28.py","stress31.py","screen.py","validate30.py"]:
    assert subprocess.check_output(["git","show",freeze+":./"+name]).replace(b"\r\n",b"\n")==Path(name).read_bytes().replace(b"\r\n",b"\n")
def test(k):
    x=raw(k)
    z=forecast(k,x,0,"2024","2027")
    lag=forecast(k,x,1,"2024","2027")
    assert z.index.equals(pd.date_range("2024-01-01","2026-10-20")) and z.index.equals(lag.index)
    a,d=loss(z),loss(lag)
    yr=a.groupby(z.index.year).sum()
    day=a.groupby(z.weekend).sum()
    z.to_csv(".local/r147-"+k+".csv",lineterminator="\n")
    lag.to_csv(".local/lag147-"+k+".csv",lineterminator="\n")
    out=dict(freeze=freeze,n=len(z),weekend=int(z.weekend.sum()),mse=a.mean().to_dict(),lag=d.mean().to_dict(),tests={})
    fail=[]
    for b in ["C","HAR"]:
        q=b+"q"
        def gain(v):
            return 1-v[q]/v[b]
        p=paired(a[b],a[q])
        for j in ["28","84"]:
            p[j]["adjusted"]=min(1,16*p[j]["p"])
        r=dict(skill=gain(a.mean()),lag=gain(d.mean()),weekend=gain(day)[1.],weekday=gain(day)[0.],
            annual=gain(yr).to_dict(),min_year=gain(yr.rsub(a.sum(),axis=1)).min(),bootstrap=p)
        for name,flag in dict(gain=r["skill"]>=.01,years=min(r["annual"].values())>0,lag=r["lag"]>0,groups=gain(day).min()>=-.01,
            omit=r["min_year"]>0,omit2=p["omit2"]>0,p28=p["28"]["adjusted"]<=.05,p84=p["84"]["adjusted"]<=.05).items():
            if not flag:
                fail.append(b+"."+name)
        out["tests"][b]=r
        print(k,b,r["skill"],r["lag"],r["annual"],p["28"]["adjusted"],p["84"]["adjusted"])
    out.update(failed=fail,status="BLOCKED" if len(yr)<3 or z.weekend.value_counts().min()<150 else
               ("REJECTED" if fail else "HISTORICAL_PREDICTIVE"))
    print(fail)
    return out
Path("r147").mkdir(exist_ok=True)
Path("r147/results.json").write_text(json.dumps({k:test(k) for k in ("BTCUSDT","ETHUSDT")},indent=2,allow_nan=False)+"\n",encoding="utf8")
