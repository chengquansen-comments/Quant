"""US-CREDIT-MIX 1.0 conditional incremental assessment; no loan level backfill."""
from bank862 import axes,frame,pd,np,out,clock
from long436 import assets
from turn422 import rolling,metrics,valid
def score(x,k,s,c):
    z=rolling(x[x.mature<=clock[-1]],s,c,["mix"],84,False)
    assert (z["last"]<z.origin).all()
    z["hold"]=x.hold.loc[z.origin].values
    z["mix"]=x["mix"].loc[z.origin].values
    ready=len(z)>=120 and z.origin.dt.year.nunique()>=10
    ok=True;stats={};parts=[]
    for power in [2,1]:
        g=metrics(z,power)
        g["hold"]=abs(z.y-z.hold).pow(power).mean()
        ok &= valid(g) and max(g["Sx"],g["Cx"])<g["hold"]
        if power==2:ok &= min(g["S_gain"],g["C_gain"])>=.01
        for b in ["S","C"]:
            loss=z.y.sub(z[b]).abs().pow(power)
            delta=loss-z.y.sub(z[b+"x"]).abs().pow(power)
            ends=[j for j in range(11,len(z)) if z.origin.iloc[j-11]+11==z.origin.iloc[j]]
            v=delta.rolling(12).sum().to_numpy()
            _,i,j=max((v[i]+v[j],i,j) for i in ends for j in ends if j>=i+12)
            keep=np.ones(len(z),dtype=bool)
            keep[i-11:i+1]=False;keep[j-11:j+1]=False
            def omit(y,h=1):return (z.mature.dt.year<y)|(z.origin.dt.year>y+h)
            tests={}
            for label,p in [("blocks",keep),("pub",z.origin>=pd.Period("2015-02")),("crisis",omit(2008)),("accounting",omit(2010,0)),
                            ("all_ex",omit(2008)&omit(2010,0)&omit(2020)),*[("phase"+str(n),z.origin.array.asi8%3==n) for n in range(3)]]:
                tests[label]=delta[p].sum()/loss[p].sum()
                ok &= tests[label]>0
            g[b+"after"]=tests["pub"]
            top=z["mix"].abs().nlargest(4).index
            parts.append(dict(k=k,b=b,power=power,net=delta.sum(),top4=delta[top].sum(),
                          first=z.origin.iloc[i],second=z.origin.iloc[j],**tests))
        if power==2:stats.update(g)
        else:stats.update({"mae_"+name:v for name,v in g.items() if name not in ["first","final","years"]})
    return dict(id=k,asset=k,n=len(z),skill=stats["C_gain"],pass_screen=bool(ok and ready),
               outcome="BLOCKED" if not ready else "EXPLORATORY" if ok else "REJECTED",**stats),z.assign(id=k),parts
def run():
    d=frame("r860/panel.csv")
    d=d.join(d[axes].shift(3).add_suffix("_prior"))
    r=assets()
    allparts=[]
    for i,basket in [(863,["ip","infl"]),(864,["m","c"]),(865,["market","Chips","Banks","Oil","Gold"])]:
        rows=[];predictions=[]
        for k in basket:
            a=d.assign(mature=d.index+5)
            if i==865:
                v=r[k].rolling(3).sum()*100
                a["y"]=v.shift(-3)
                a["prior"]=v.shift()
                a["year"]=100*r.market.rolling(12).sum().shift()
                a["risk"]=100*np.sqrt(r.market.pow(2).rolling(12).mean()).shift()
                a["hold"]=0.
                s=["prior"]
                c=s+["year","risk"]+axes+["total","money","slope"]
            else:
                a["y"]=a[k].shift(-5)
                a["hold"]=a[k]
                s=[k,k+"_prior"]
                c=axes+[q+"_prior" for q in axes]+["total","money","slope"]
            g,t,w=score(a,k,s,c)
            rows.append(g);predictions.append(t);allparts+=w
        f=pd.DataFrame(rows)
        print(i,f[["id","n","S_gain","C_gain","S_ex","C_ex","Cafter","outcome"]].round(4).to_string(index=False),flush=True)
        out(f,f"r{i}/scores.csv")
        out(pd.concat(predictions,ignore_index=True),f"r{i}/predictions.csv")
    out(pd.DataFrame(allparts),"r866/attribution.csv")
    pair=d[["business","real","total","mix","money","ip","infl"]].dropna()
    cases=[]
    for name,w in [("all",pair),("before",pair.loc[:"2015-01"]),("published",pair.loc["2015-02":])]:
        for col in ["business","real","total","money","ip","infl"]:
            t=w[col]*w["mix"]
            cases.append(dict(period=name,key=col,n=len(t),same=(t>0).sum(),opposite=(t<0).sum(),
                     zeros=(t==0).sum(),rank=w[col].rank().corr(w["mix"].rank())))
    out(pd.DataFrame(cases),"r867/agreement.csv")
if __name__=="__main__":run()
