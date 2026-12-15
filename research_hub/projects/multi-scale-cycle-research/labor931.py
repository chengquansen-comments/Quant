"""US-LABOR-DURATION 1.0 fixed information set and economic window."""
from inventory896 import frame,axes,clock,out,pd,np
from turn422 import rolling,metrics,valid
from long436 import assets
def assess(a,k,s,c):
    z=rolling(a[a.mature<=clock[-1]],s,c,["F_change","N_change"],84,False)
    assert (z["last"]<z.origin).all()
    e=a.loc[z.origin]
    z["hold"]=e.hold.values
    z["opposed"]=(e.F_change*e.N_change<0).values
    z["unstable"]=(e.F_change*e.other_change<0).values
    stats={};checks=[];ok=True
    for p in [2,1]:
        r=metrics(z,p)
        r["hold"]=abs(z.y-z.hold).pow(p).mean()
        ok &= valid(r) and max(r["Sx"],r["Cx"])<r["hold"]
        if p==2:ok &= min(r["S_gain"],r["C_gain"])>=.01
        for b in ("S","C"):
            old=z.y.sub(z[b]).abs().pow(p)
            diff=old-z.y.sub(z[b+"x"]).abs().pow(p)
            totals=diff.rolling(12).sum().values
            end=[i for i in range(11,len(z)) if z.origin.iloc[i]-11==z.origin.iloc[i-11]]
            _,i,j=max((totals[i]+totals[j],i,j) for i in end for j in end if j>=i+12)
            keep=np.ones(len(z),dtype=bool)
            keep[i-11:i+1]=False;keep[j-11:j+1]=False
            def mask(y):return (z.origin.dt.year>y+1)|(z.mature.dt.year<y)
            detail={}
            for tag,h in [("pub",z.origin>=pd.Period("2015-02")),("blocks",keep),("ex08",mask(2008)),
                  ("clean",mask(2008)&mask(2020)),*[("phase"+str(i),z.origin.array.asi8%3==i) for i in range(3)]]:
                detail[tag]=diff[h].sum()/old[h].sum()
                ok &= detail[tag]>0
            r[b+"pub"]=detail["pub"]
            checks.append(dict(k=k,b=b,p=p,total=diff.sum(),max_entry=z.origin.iloc[diff.argmax()],
                   peak=diff.max(),block1=z.origin.iloc[i],block2=z.origin.iloc[j],
                   same_mechanism=diff[z.opposed].sum(),changed_convention=diff[z.unstable].sum(),**detail))
        if p==2:stats.update(r)
        else:stats.update({"mae_"+name:value for name,value in r.items() if name not in ("first","final","years")})
    enough=len(z)>=120 and stats["years"]>=10
    return dict(id=k,asset=k,n=len(z),skill=stats["C_gain"],pass_screen=bool(ok and enough),
          outcome="BLOCKED" if not enough else "EXPLORATORY" if ok else "REJECTED",**stats),z.assign(k=k),checks
def run():
    f=frame("r924/series.csv")
    r=assets()
    checks=[]
    for i,basket in [(927,["unemployment","jobs"]),(928,axes),(929,["market","Chips","Banks","Oil","Gold"])]:
        results=[];pred=[]
        for k in basket:
            a=f.assign(mature=f.index+5)
            if i==929:
                v=100*r[k].rolling(3).sum()
                a["y"]=v.shift(-3)
                a["prior"]=v.shift(1)
                a["hold"]=0.
                a["market_year"]=100*r.market.rolling(12).sum().shift()
                a["risk"]=100*np.sqrt(r.market.pow(2).rolling(12).mean()).shift()
                s=["prior"];c=s+["market_year","risk"]+axes+["loans","money","slope"]
            else:
                a["y"]=a[k].shift(-5)
                a["hold"]=a[k]
                s=[k];c=list(dict.fromkeys(s+axes+["unemployment","jobs","claims","hours","slope"]))
            row,z,info=assess(a,k,s,c)
            results.append(row);pred.append(z);checks+=info
        v=pd.DataFrame(results)
        print(i,v[["id","n","S_gain","C_gain","S_ex","C_ex","outcome"]].round(4).to_string(index=False),flush=True)
        out(v,f"r{i}/scores.csv");out(pd.concat(pred,ignore_index=True),f"r{i}/predictions.csv")
    out(pd.DataFrame(checks),"r930/stability.csv")
    d=f.dropna(subset=["F_change","N_change","other_change"])
    rows=[]
    for tag,g in [("all",d),("published",d.loc["2015-02":]),("earlier",d.loc[:"2015-01"])]:
        for side,s in g.groupby(np.sign(g.N_change)):
            rows.append(dict(era=tag,side=side,n=len(s),opposed=(s.N_change*s.F_change<0).sum(),
               changed=(s.other_change*s.F_change<0).sum(),median_adjustment=s.adjustment.abs().median()))
    out(pd.DataFrame(rows),"r931/directions.csv")
if __name__=="__main__":run()
