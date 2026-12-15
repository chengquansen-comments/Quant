"""Forecasting as-released price errors on the full eligible panel."""
from long752 import data,status,bands,qend,split,out,pd,np
from money557 import quarterly,rolling,metrics,valid
def test(f,x,lag,band):
    a=x.join(f[["pforecast","ptarget","pknown"]])
    a["mature"]=a.index+5
    a["y"]=a.ptarget-a.pforecast
    a["event"]=a.Malert.where(a.Malert==-a.Psign,0)
    a=a[(a.mature<=qend)&a.Psign.ne(0)]
    c=["Psign","P","pknown","pforecast"]
    z=rolling(a,[],c,["event","M"],40,False)
    assert (z["last"]<z.origin).all() and np.allclose(z.S,z.U,rtol=0,atol=1e-12)
    z["event"]=a.event.loc[z.origin].values
    stats={};ok=True
    pos=(z.event==1).sum();neg=(z.event==-1).sum()
    for power in [2,1]:
        r=metrics(z,power)
        r["zero"]=z.y.abs().pow(power).mean()
        # U is S, so require both extended forecasts to beat the historical mean.
        ok &= valid(r) and max(r["Sx"],r["Cx"])<r["zero"]
        if power==2:ok &= min(r["S_gain"],r["C_gain"])>=.01
        for k in ["S","C"]:
            loss=z[k].sub(z.y).abs().pow(power)
            diff=loss-z[k+"x"].sub(z.y).abs().pow(power)
            v=diff.rolling(4).sum().values
            _,i,j=max((v[i]+v[j],i,j) for i in range(3,len(z)-4) for j in range(i+4,len(z)))
            keep=np.ones(len(z),dtype=bool)
            keep[i-3:i+1]=False;keep[j-3:j+1]=False
            def omit(y):return (z.origin.dt.year>y+1)|(z.mature.dt.year<y)
            for lab,mask in [("pre",z.origin<split),("post",z.origin>=split),("ex08",omit(2008)),("both",omit(2008)&omit(2020)),
                      ("blocks",keep),*[("phase"+str(j),z.origin.array.asi8%4==j) for j in range(4)]]:
                val=diff[mask].sum()/loss[mask].sum()
                r[k+lab]=val;ok &= val>0
        if power==2:stats.update(r)
        else:stats.update({"mae_"+k:v for k,v in r.items() if k not in ("first","final","years")})
    enough=len(z)>=100 and stats["years"]>=20 and min(pos,neg)>=10
    name=f"lag{lag}-band{int(band*100)}"
    return dict(id=name,asset="P",n=len(z),skill=stats["C_gain"],pass_screen=bool(ok and enough),
              outcome="BLOCKED" if not enough else "EXPLORATORY" if ok else "REJECTED",up=pos,down=neg,**stats),z.assign(id=name)
def run():
    f=quarterly()
    raw=data()
    v=[test(f,status(raw[lag],lag,band),lag,band) for lag in [2,1] for band in bands]
    scores=pd.DataFrame([r for r,z in v])
    out(scores,"r760/scores.csv")
    out(pd.concat([z for r,z in v],ignore_index=True),"r760/predictions.csv")
    print(scores[["id","n","up","down","S_gain","C_gain","Sx","Cx","zero","outcome"]].round(4).to_string(index=False))
if __name__=="__main__":run()
