"""US-ROLL-CARRY v1.0. No future macro label filters for the investing sample."""
from carry458 import source,timeline,history,pd,np
from long436 import features,assets,report,survey
from turn422 import rolling,out,metrics,valid
from assets425 import data
from assets425 import features as short_features
from turn422 import frames
def macro():
    a,_=source()
    t=timeline(a)
    p=history(a)
    p.index=pd.PeriodIndex(p.index,freq="Q")
    assert (pd.PeriodIndex(p["last"],freq="Q")<p.index).all()
    p["directed"]=-p.probability*p.direction
    return t.join(p[["direction","probability","directed"]])
def screen(a,k,s,c,y,short=False):
    z=rolling(a.assign(y=a[y]),s,c,["probability","directed"],16 if short else 40,False)
    r=metrics(z)
    m=metrics(z,1)
    eligible=len(z)>=(24 if short else 100) and r["years"]>=(8 if short else 20)
    ok=eligible and valid(r) and valid(m)
    name=k+"-"+y
    return dict(id=name,asset=k,n=len(z),skill=r["C_gain"],pass_screen=ok,
            outcome="EXPLORATORY" if ok else "REJECTED" if eligible else "BLOCKED",
            **r,**{"mae_"+key:v for key,v in m.items() if key not in ("first","final","years")}),z.assign(id=name)
def main():
    signals=macro()
    f=survey().join(signals)
    r=assets()
    for i in [460,461]:
        rows=[];panels=[]
        for k in r:
            a=features(k,r,f)
            if i==461:
                risk=np.log(np.sqrt(r[k].pow(2).rolling(3).mean()))
                risk=risk[risk.index.month%3==0].copy()
                risk.index=risk.index.asfreq("Q")
                a["y"]=risk.shift(-1)
                a["recent"]=risk.shift(1)
            s=["recent","direction"]
            c=s+["annual","risk","gnext","pnext"]+list("abcd")
            for name in "abcd":
                a[name+"D"]=a[name]*a.direction
                c.append(name+"D")
            summary,z=screen(a,k,s,c,"y")
            rows.append(summary);panels.append(z)
        report(i,rows,panels)
    rows=[];panels=[]
    short_panel=frames()[0]
    for k,x in data().items():
        a=short_features(x,short_panel)
        a=a.join(signals[["direction","probability","directed"]].shift(1))
        assert (a.input_q==a.index-1).all()
        for y,b in [("gain","trend"),("vol","risk")]:
            summary,z=screen(a,k,[b,"direction"],["trend","risk","trend4","risk4","short","direction"],y,True)
            rows.append(summary);panels.append(z)
    report(462,rows,panels)
if __name__=="__main__":main()
