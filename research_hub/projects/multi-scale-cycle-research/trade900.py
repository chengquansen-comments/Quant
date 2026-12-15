"""US-INVENTORY-CLOCK 1.0. Complete as-of windows, no missing-month interpolation."""
from inventory896 import frame,pd,np,out,clock,axes
from turn422 import rolling,metrics,valid
from long436 import assets
def fit(x,k,s,c):
    z=rolling(x[x.mature<=clock[-1]],s,c,["inventory","ratio"],84,False)
    assert (z["last"]<z.origin).all()
    z["hold"]=x.hold.loc[z.origin].values
    z["sales"]=x.sales.loc[z.origin].values
    z["bound"]=x.sales_sign.loc[z.origin].values
    r={};audit=[];ok=True
    for p in [2,1]:
        m=metrics(z,p)
        m["hold"]=abs(z.y-z.hold).pow(p).mean()
        ok &= valid(m) and max(m["Sx"],m["Cx"])<m["hold"]
        if p==2:ok &= min(m["S_gain"],m["C_gain"])>=.01
        for b in ["S","C"]:
            loss=abs(z.y-z[b])**p
            v=loss-abs(z.y-z[b+"x"])**p
            ends=[j for j in range(11,len(z)) if z.origin.iloc[j-11]+11==z.origin.iloc[j]]
            y=v.rolling(12).sum().values
            _,i,j=max((y[i]+y[j],i,j) for i in ends for j in ends if j>=i+12)
            keep=np.ones(len(z),dtype=bool)
            keep[i-11:i+1]=False;keep[j-11:j+1]=False
            def omit(y):return (z.origin.dt.year>y+1)|(z.mature.dt.year<y)
            g={}
            for tag,w in [("pub",z.origin>=pd.Period("2015-02")),("crisis",omit(2008)),("both",omit(2008)&omit(2020)),
                     ("blocks",keep),*[("phase"+str(q),z.origin.array.asi8%3==q) for q in range(3)]]:
                g[tag]=v[w].sum()/loss[w].sum()
                ok &= g[tag]>0
            m[b+"published"]=g["pub"]
            uncertain=z.bound==0
            decline=z.bound<0
            audit.append(dict(k=k,p=p,b=b,net=v.sum(),first=z.origin.iloc[i],second=z.origin.iloc[j],uncertain=v[uncertain].sum(),
                decline=v[decline].sum(),n_down=decline.sum(),other_gain=v[~decline].sum()/loss[~decline].sum(),**g))
        if p==2:r.update(m)
        else:r.update({"mae_"+key:value for key,value in m.items() if key not in ["years","first","final"]})
    ready=len(z)>=120 and r["years"]>=10
    return dict(id=k,asset=k,n=len(z),skill=r["C_gain"],pass_screen=bool(ok and ready),
                outcome="BLOCKED" if not ready else "EXPLORATORY" if ok else "REJECTED",**r),z.assign(id=k),audit
if __name__=="__main__":
    macro=axes+["business"]
    f=frame("r860/panel.csv")[macro+["money","slope","total"]]
    f=f.join(f[macro].shift(3).add_suffix("_prior")).join(frame("r894/history.csv")[["inventory","ratio","sales","sales_sign"]])
    r=assets()
    checks=[]
    for i,names in [(897,["ip","infl"]),(898,["m","c","business"]),(899,["market","Chips","Banks","Oil","Gold"])]:
        rows=[];panels=[]
        for k in names:
            x=f.assign(mature=f.index+5)
            if i!=899:
                x["hold"]=x[k]
                x["y"]=x[k].shift(-5)
                s=[k,k+"_prior"]
                c=macro+[j+"_prior" for j in macro]+["slope","money"]
            else:
                v=100*r[k].rolling(3).sum()
                x["previous"]=v.shift()
                x["market_year"]=100*r.market.rolling(12).sum().shift()
                x["risk"]=100*np.sqrt(r.market.pow(2).rolling(12).mean()).shift()
                x["y"]=v.shift(-3)
                x["hold"]=0.
                s=["previous"];c=s+["market_year","risk"]+axes+["total","money","slope"]
            info,panel,w=fit(x,k,s,c)
            rows.append(info);panels.append(panel);checks+=w
        summary=pd.DataFrame(rows)
        print(i,summary[["id","n","S_gain","C_gain","S_ex","C_ex","Cpublished","outcome"]].round(4).to_string(index=False))
        out(summary,f"r{i}/scores.csv")
        out(pd.concat(panels,ignore_index=True),f"r{i}/predictions.csv")
    out(pd.DataFrame(checks),"r900/impact.csv")
