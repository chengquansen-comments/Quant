"""US-FX-CLOCK 1.0. Both directions, separate daily outcomes and monthly features."""
from fx722 import pd,np,out,assets,clock,keys,names
from turn422 import rolling,valid,metrics
def frame(path):
    x=pd.read_csv(path,index_col="t")
    x.index=pd.PeriodIndex(x.index,freq="M")
    return x
def score(a,s,c,add,k,i):
    a=a[a.mature<=clock[-1]]
    z=rolling(a[a.hold.notna()],s,c,add,84,False)
    assert (z["last"]<z.origin).all()
    z["hold"]=z.S if i==724 else a.hold.loc[z.origin].values
    stats={};periods=[];ok=True
    for power in [2,1]:
        r=metrics(z,power)
        r["hold"]=(z.y-z.hold).abs().pow(power).mean()
        ok &= valid(r) and max(r["Sx"],r["Cx"])<r["hold"]
        if power==2:ok &= min(r["S_gain"],r["C_gain"])>=.01
        for b in ["S","C"]:
            loss=(z[b]-z.y).abs().pow(power)
            d=loss-(z[b+"x"]-z.y).abs().pow(power)
            vals=d.rolling(12).sum().values
            _,u,v=max((vals[u]+vals[v],u,v) for u in range(11,len(z)-12) for v in range(u+12,len(z)))
            keep=np.ones(len(z),dtype=bool)
            keep[u-11:u+1]=False;keep[v-11:v+1]=False
            late=z.origin>=pd.Period("2015-02")
            crisis=(z.mature.dt.year<2008)|(z.origin.dt.year>2009)
            pandemic=(z.mature.dt.year<2020)|(z.origin.dt.year>2021)
            info={}
            for tag,mask in [("old",~late),("later",late),("ex08",crisis),("ex_both",crisis&pandemic),
                          ("blocks",keep),*[("phase"+str(j),z.origin.array.asi8%3==j) for j in range(3)]]:
                gain=d[mask].sum()/loss[mask].sum()
                info[tag]=gain
                if tag!="old":ok &= gain>0
            periods.append(dict(i=i,k=k,b=b,power=power,n=len(z),after=late.sum(),all_gain=d.sum()/loss.sum(),
                net=d.sum(),end1=z.origin.iloc[u],end2=z.origin.iloc[v],**info))
            r[b+"published"]=info["later"]
        if power==2:stats.update(r)
        else:stats.update({"mae_"+name:x for name,x in r.items() if name not in ("first","final","years")})
    enough=len(z)>=120 and stats["years"]>=10
    return dict(id=k,asset=k,n=len(z),skill=stats["C_gain"],pass_screen=bool(enough and ok),outcome="BLOCKED"
        if not enough else "EXPLORATORY" if ok else "REJECTED",**stats),z.assign(id=k),periods
def run(x,y):
    periods=[]
    for i in [723,724,725]:
        rows=[];fs=[]
        for k in (keys if i==725 else names):
            f=x.assign(mature=x.index+5)
            if i==725:
                f["y"]=x[k].shift(-5)
                f["hold"]=x[k]
                for name in keys+["USD43"]:f[name+"prior"]=x[name].shift(3)
                s=[k,k+"prior"];c=keys+[name+"prior" for name in keys]
                add=["USD43","USD43prior"]
            else:
                risk=i==724
                f["y"]=y[k+("_risk" if risk else "")]
                p=k+("risk" if risk else "")
                s=[p+"3"];c=s+[p+"12"]+([k+"3"] if risk else [])+(["USD43"] if k!="USD4" else [])+["slope","spread"]
                add=keys
                f["hold"]=0.  # risk uses fitted S (monthly to daily scale), see score()
            row,z,breaks=score(f,s,c,add,k,i)
            rows.append(row);fs.append(z);periods+=breaks
        result=pd.DataFrame(rows)
        out(result,f"r{i}/scores.csv")
        out(pd.concat(fs,ignore_index=True),f"r{i}/predictions.csv")
        print(i,result[["id","n","S_gain","C_gain","Cpublished","outcome"]].round(4).to_string(index=False),flush=True)
    out(pd.DataFrame(periods),"r726/periods.csv")
def separate(dates):
    last=None;n=0
    for t in dates:
        if last is None or t>=last+3:
            last=t;n+=1
    return n
def joint(x,y):
    r=assets()
    rows=[]
    for k in ["market","Chips","Banks","Gold","Oil"]:
        a=x[["c"]].join(y[["USD4"]])
        a["return"]=r[k].rolling(3).sum().shift(-3)
        a=a.dropna()
        for sign,b in a.groupby(np.sign(a.c)):
            m=np.sign(b.USD4*b["return"])
            rows.append(dict(key=k,credit=sign,n=len(b),years=b.index.year.nunique(),common=(m>0).sum(),
               dollar_up=(b.USD4>0).sum(),both_up=((b.USD4>0)&(b["return"]>0)).sum(),
               rank=b.USD4.rank().corr(b["return"].rank()),max_nonoverlap=separate(b.index)))
    out(pd.DataFrame(rows),"r727/joint.csv")
if __name__=="__main__":
    x=frame(".local/fx722.csv")
    y=frame("r722/outcomes.csv")
    run(x,y)
    joint(x,y)
