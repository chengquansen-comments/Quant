from clock51 import matrix,prices,panel,np,pd,Path,json,C,HAR,ridge,paired
from subprocess import check_output
freeze="909177480d130a3f4e437859bf9c877493311325"
for name in ["freeze54.md","design51.md","clock51.py","calendar28.py","screen.py","basket.json"]:
    assert check_output(["git","show",freeze+":./"+name]).replace(b"\r\n",b"\n")==Path(name).read_bytes().replace(b"\r\n",b"\n")
def test(k):
    c=prices[k]
    a=np.log(c).diff().abs()
    f=panel(k,a)[0]
    f=f.assign(today=a,mean7=a.rolling(7).mean(),mean30=a.rolling(30).mean(),
        end=a.index.to_series().shift(-1),y=a.shift(-1)).dropna()
    f["dow"]=f.end.dt.dayofweek
    f["weekend"]=f.dow.ge(5).astype(float)
    d=pd.get_dummies(f.dow,prefix="d",dtype=float)
    f=f.join(d)
    predictions=[]
    for q,g in f[f.end>="2025-09-05"].groupby(lambda t:t.to_period("Q")):
        tr=f[f.end<q.start_time]
        assert len(tr)>=500
        z=g[["end","y"]].copy()
        z["U"]=tr.y.mean()
        z["type"]=g.dow.map(tr.groupby("dow").y.mean())
        for base,cols in [("C",C),("HAR",HAR)]:
            for suffix,x in [("",[]),("weekend",["weekend"]),("full",d.columns.tolist())]:
                z[base+suffix]=ridge(tr,g,cols+x)
        predictions.append(z)
    z=pd.concat(predictions)
    assert z.index.equals(pd.date_range("2025-09-04","2026-12-03"))
    z.to_csv(".local/r54-"+k+".csv",lineterminator="\n")
    a=z.drop(columns=["y","end"]).sub(z.y,axis=0).pow(2)
    y=a.groupby(a.index.year).sum()
    result=dict(freeze=freeze,n=len(z),loss=a.mean().to_dict(),tests={},status="BLOCKED",failed=["years_support"])
    assert len(y)<3
    for base in ["C","HAR"]:
        x=base+"weekend"
        r=paired(a[base],a[x])
        r.update(skill=1-a[x].sum()/a[base].sum(),annual=(1-y[x]/y[base]).to_dict())
        for b in ["28","84"]:
            r[b]["adjusted"]=min(1,r[b]["p"]*12)
        result["tests"][base]=r
        print(k,base,r["skill"],r["annual"],r["omit2"],r["28"]["adjusted"],r["84"]["adjusted"])
        for key,valid in dict(gain=r["skill"]>=.01,annual=min(r["annual"].values())>0,omit2=r["omit2"]>0,
            means=a[x].sum()<min(a.U.sum(),a.type.sum()),p28=r["28"]["adjusted"]<=.05,p84=r["84"]["adjusted"]<=.05).items():
            if not valid:
                result["failed"].append(base+"."+key)
    return result
if __name__=="__main__":
    Path("r54").mkdir(exist_ok=True)
    matrix()
    Path("r54/results.json").write_text(json.dumps({k:test(k) for k in ["BTC20USDT","Z2ALTUSDT","RATIOUSDT"]},
        indent=2,allow_nan=False)+"\n",encoding="utf8")
