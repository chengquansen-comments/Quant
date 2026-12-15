"""US-YIELD-SPLIT 1.0. Information in real yields holding nominal yields fixed."""
from turn422 import pd,np,out,rolling,metrics,valid,corr
from fx727 import frame
from long436 import assets
from weekly541 import assets as daily
from split942 import axes
def compare(a,s,c,k):
    z=rolling(a[a.mature<=pd.Period("2026-11")],s,c,["real"],84,False)
    assert z.origin.is_unique and (z["last"]<z.origin).all()
    z["hold"]=a.hold.loc[z.origin].values
    ok=True;stats={};parts=[]
    for p in [2,1]:
        g=metrics(z,p)
        g["hold"]=abs(z.y-z.hold).pow(p).mean()
        ok &= valid(g) and max(g["Sx"],g["Cx"])<g["hold"]
        if p==2:ok &= min(g["S_gain"],g["C_gain"])>=.01
        for key in ["S","C"]:
            ref=z.y.sub(z[key]).abs().pow(p);gain=ref-z.y.sub(z[key+"x"]).abs().pow(p)
            sums=gain.rolling(12).sum().values
            ends=[j for j in range(11,len(z)) if z.origin.iloc[j-11]+11==z.origin.iloc[j]]
            _,i,j=max((sums[i]+sums[j],i,j) for i in ends for j in ends if j>=i+12)
            drop=np.ones(len(z),dtype=bool);drop[i-11:i+1]=False;drop[j-11:j+1]=False
            def exc(y):return (z.mature.dt.year<y)|(z.origin.dt.year>y+1)
            info={}
            for label,mask in [("blocks",drop),("after",z.origin>=pd.Period("2015-02")),("ex08",exc(2008)),
                       ("both",exc(2008)&exc(2020)),*[("phase"+str(k),z.origin.array.asi8%3==k) for k in range(3)]]:
                info[label]=gain[mask].sum()/ref[mask].sum();ok &= info[label]>0
            big=z.y.abs().nlargest(3).index
            parts.append(dict(k=k,p=p,b=key,net=gain.sum(),extremes=gain[big].sum(),max_date=z.origin.iloc[gain.argmax()],
                   end1=z.origin.iloc[i],end2=z.origin.iloc[j],**info))
        if p==2:stats.update(g)
        else:stats.update({"mae_"+name:v for name,v in g.items() if name not in ("first","final","years")})
    ready=len(z)>=120 and stats["years"]>=10
    return dict(id=k,asset=k,n=len(z),pass_screen=bool(ok and ready),skill=stats["C_gain"],
                outcome="BLOCKED" if not ready else "EXPLORATORY" if ok else "REJECTED",**stats),z.assign(k=k),parts
def markets(f):
    coin,etfs=daily()
    rows=[];results=[];risk=[]
    for k,price in {**{k:coin[k] for k in ["BTC","ETH","ETH_BTC","ALT"]},**{k:etfs[k] for k in ["SOXX_SPY","TLT","GLD"]}}.items():
        first=price.groupby(price.index.to_period("M")).apply(lambda s:s.index[0])
        for t,row in f.dropna(subset=["real","nominal"]).iterrows():
            if t+5>pd.Period("2026-11") or t+1 not in first or t+4 not in first:continue
            left=first[t+1];right=first[t+4]
            p=price.loc[left:right]
            if not p.notna().all() or len(p)<50:continue
            stage="all"
            if k=="ALT":
                seam=pd.Timestamp("2025-09-04")
                if left<seam<=right:continue
                stage="three" if left>=seam else "two"
            rows.append(dict(t=t,asset=k,stage=stage,start=left,end=right,changes=len(p)-1,ret=100*(p.iloc[-1]-p.iloc[0]),
              risk=100*np.sqrt(np.mean(np.diff(p.values)**2)),real=row.real,nominal=row.nominal,compensation=row.compensation))
    v=pd.DataFrame(rows)
    out(v,"r945/markets.csv")
    for (k,tag),g in v.groupby(["asset","stage"]):
        sep=[]
        for t in g.t:
            if not sep or t>=sep[-1]+3:sep.append(t)
        results.append(dict(asset=k,stage=tag,n=len(g),years=g.t.dt.year.nunique(),separate=len(sep),
                raw=corr(g[["real","ret"]],0) if len(g)>=12 else None,
                partial=corr(g[["real","ret","nominal"]],1) if len(g)>=12 else None))
        for a in ["real","compensation"]:
            for sign,sub in g.groupby(np.sign(g[a])):
                risk.append(dict(asset=k,stage=tag,axis=a,sign=sign,n=len(sub),median=sub.risk.median(),peak=sub.risk.max(),
                          downside=sub.ret.quantile(.1),worst=sub.ret.min(),positive=sub.ret.gt(0).sum()))
    out(pd.DataFrame(results),"r945/support.csv")
    out(pd.DataFrame(risk),"r946/downside.csv")
def run():
    f=frame("r939/panel.csv");r=assets()
    diagnostic=[];comparison=[]
    for i,ks in [(943,axes),(944,["market","Chips","Banks","Oil","Gold"])]:
        records=[];pred=[]
        for k in ks:
            a=f.assign(mature=f.index+5)
            if i==943:
                a["y"]=a[k].shift(-5);a["hold"]=a[k]
                s=[k,"nominal"];c=axes+["nominal","bill","slope","oil"]
            else:
                v=r[k].rolling(3).sum()*100
                a["recent"]=v.shift()
                a["year"]=r.market.rolling(12).sum().shift()*100
                a["rms"]=np.sqrt(r.market.pow(2).rolling(12).mean()).shift()*100
                a["y"]=v.shift(-3)
                a["hold"]=0.
                s=["recent","nominal"];c=s+["year","rms"]+axes+["slope"]
            summary,z,parts=compare(a,s,c,k)
            diagnostic+=parts;records.append(summary);pred.append(z)
            comparison.append(dict(i=i,asset=k,n=len(z),positive=z.y.gt(0).sum(),start=z.origin.min(),mature=z.mature.max(),
                         absolute_Cx=z.y.sub(z.Cx).abs().mean(),zero=abs(z.y).mean()))
        table=pd.DataFrame(records)
        out(table,f"r{i}/scores.csv")
        out(pd.concat(pred,ignore_index=True),f"r{i}/predictions.csv")
        print(i,table[["id","n","S_gain","C_gain","S_ex","C_ex","outcome"]].round(4).to_string(index=False))
    markets(f)
    out(pd.DataFrame(diagnostic),"r947/robustness.csv")
    out(pd.DataFrame(comparison),"r948/precision.csv")
if __name__=="__main__":run()
