"""US-CPI-DRIFT. Never use the event return as part of the future window."""
from turn422 import pd,np,out,rolling,metrics,valid
def test(a,k,tag,vol):
    x=a.dropna(subset=["mature","event","end"]).sort_values("origin").set_index("origin").copy()
    if len(x)<=30:return None
    s=["event","trend5","risk20"];c=s+["trend20","headline_base","core_base"]
    coin=k in ["ALT","BTC","ETH","ETH_BTC"]
    if not coin:
        for name in ("SPY","TLT"):
            if k==name:continue
            x=x.dropna(subset=[name,name+"_time"])
            assert (x[name+"_time"]==x.index).all()
            c.append(name)
    add=["headline","core"]
    if vol:
        x[add]=x[add].abs()
        x.risk20=np.log(x.risk20)
        x["hold"]=x.risk20
        x["y"]=np.log(x.future_risk)
    else:
        x["hold"]=0.
        x["y"]=x.five
    z=rolling(x,s,c,add,30,False)
    if len(z)==0:return None
    assert (z["last"]<z.origin).all() and z.origin.is_unique
    z["hold"]=x.hold.loc[z.origin].to_numpy()
    obs=a.set_index("origin").loc[z.origin]
    z["economic"]=obs.t.to_numpy()
    sides=[min((obs[q]>0).sum(),(obs[q]<0).sum()) for q in add]
    year=z.origin.dt.year
    enough=len(z)>=72 and year.nunique()>=8 and min(sides)>=20
    ok=True;stats={};subsets=[]
    for p in [2,1]:
        r=metrics(z,p)
        r["hold"]=(z.y-z.hold).abs().pow(p).mean()
        ok &= valid(r) and max(r["Sx"],r["Cx"])<r["hold"]
        if p==2:ok &= min(r["S_gain"],r["C_gain"])>=.01
        for b in ["S","C"]:
            loss=(z.y-z[b]).abs().pow(p)
            delta=loss-(z.y-z[b+"x"]).abs().pow(p)
            v=delta.rolling(3).sum().values
            _,i,j=max((v[i]+v[j],i,j) for i in range(2,len(z)-3) for j in range(i+3,len(z)))
            keep=np.ones(len(z),dtype=bool)
            keep[i-2:i+1]=False;keep[j-2:j+1]=False
            post=year>=2022
            r[b+"blocks"]=delta[keep].sum()/loss[keep].sum()
            r[b+"after"]=delta[post].sum()/loss[post].sum()
            ok &= r[b+"blocks"]>0 and r[b+"after"]>0
            subsets.append(dict(asset=k,group=tag,vol=vol,power=p,benchmark=b,net=delta.sum(),peak=z.origin.iloc[delta.argmax()],
                 largest=delta.max(),end_a=z.origin.iloc[i],end_b=z.origin.iloc[j],after_n=post.sum(),
                 after=r[b+"after"],blocks=r[b+"blocks"],year=r[b+"_year"],ex20=r[b+"_ex"]))
        if p==2:stats.update(r)
        else:stats.update({"mae_"+f:v for f,v in r.items() if f not in ["first","final","years"]})
    return dict(id=k+"-"+tag,asset=k,n=len(z),skill=stats["C_gain"],pass_screen=bool(ok and enough),
             outcome="BLOCKED" if not enough else "EXPLORATORY" if ok else "REJECTED",
             headline_side=sides[0],core_side=sides[1],**stats),z.assign(k=k,group=tag),subsets
def run():
    d=pd.read_csv("r853/panel.csv",parse_dates=["origin","end","mature","SPY_time","TLT_time"])
    panels=[];counts=[]
    for i in (856,857):
        rows=[];book=[]
        for (k,tag),g in d.groupby(["k","group"]):
            r=test(g,k,tag,i==857)
            counts.append(dict(i=i,k=k,phase=tag,records=len(g),n=len(r[1]) if r else 0,status=r[0]["outcome"] if r else "SHORT_TRAIN"))
            if not r:continue
            info,z,v=r
            rows.append(info);book.append(z);panels+=v
        f=pd.DataFrame(rows)
        print(i,f[["id","n","years","S_gain","C_gain","outcome"]].round(4).to_string(index=False))
        out(f,f"r{i}/scores.csv");out(pd.concat(book,ignore_index=True),f"r{i}/predictions.csv")
    out(pd.DataFrame(panels),"r858/stress.csv")
    out(pd.DataFrame(counts),"r859/scope.csv")
if __name__=="__main__":run()
