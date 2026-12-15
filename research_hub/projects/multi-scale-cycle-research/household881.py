"""SCE aggregate-history diagnostic, never a point-in-time decision model."""
from expect878 import pd,np,out,axes,build,frame
from turn422 import metrics,valid,rolling
from long436 import assets
def score(x,k,i):
    macro=["ip","infl","m","c"]
    a=x.assign(mature=x.index+5)
    if i==879:
        a["y"]=x[k].shift(-5)
        a["hold"]=x[k]
        s=[k];c=macro+["slope","total"]
    else:
        r=assets()
        price=100*r[k].rolling(3).sum()
        a["y"]=price.shift(-3)
        a["prior"]=price.shift()
        a["year"]=100*r.market.rolling(12).sum().shift()
        a["rms"]=100*np.sqrt((r.market**2).rolling(12).mean()).shift()
        s=["prior"];c=s+["year","rms"]+macro+["slope"]
        a["hold"]=0.
    z=rolling(a[a.mature<=pd.Period("2026-11")],s,c,axes,48,False)
    assert (z["last"]<z.origin).all() and z.origin.is_unique
    z["hold"]=a.hold.loc[z.origin].values
    ok=True;stats={}
    for p in [2,1]:
        v=metrics(z,p)
        v["hold"]=abs(z.y-z.hold).pow(p).mean()
        ok &= valid(v) and max(v["Sx"],v["Cx"])<v["hold"]
        if p==2:ok &= min(v["S_gain"],v["C_gain"])>=.01
        for b in ["S","C"]:
            ref=z.y.sub(z[b]).abs().pow(p)
            gain=ref-z.y.sub(z[b+"x"]).abs().pow(p)
            values=gain.rolling(6).sum().to_numpy()
            _,first,last=max((values[i]+values[j],i,j) for i in range(5,len(z)-6) for j in range(i+6,len(z)))
            stay=np.ones(len(z),dtype=bool);stay[first-5:first+1]=False;stay[last-5:last+1]=False
            for label,mask in [("blocks",stay),*[("phase"+str(j),z.origin.array.asi8%3==j) for j in range(3)]]:
                v[b+label]=gain[mask].sum()/ref[mask].sum()
                ok &= v[b+label]>0
        if p==2:stats.update(v)
        else:stats.update({"mae_"+key:val for key,val in v.items() if key not in ["first","final","years"]})
    return dict(id=k,asset=k,n=len(z),skill=stats["C_gain"],pass_screen=False,outcome="BLOCKED",
          losses_pass=bool(ok),sample_pass=bool(len(z)>=96 and stats["years"]>=8),all_original_precision=False,**stats)
if __name__=="__main__":
    x=build()
    scope=[]
    for i,ks in [(879,["ip","infl","m","c"]),(880,["market","Chips","Banks","Oil","Gold"])]:
        result=pd.DataFrame([score(x,k,i) for k in ks])
        scope.append(result[["id","n","first","final","years","losses_pass","sample_pass","all_original_precision"]])
        out(result,f"r{i}/scores.csv")
        print(result[["id","n","S_gain","C_gain","C_ex","losses_pass","sample_pass"]].round(3).to_string(index=False))
    out(pd.concat(scope,ignore_index=True),"r881/scope.csv")
