from pair278 import files,old_files,pd,Path,hashlib,np,write,scored
def candles():
    info=pd.concat([pd.read_csv(f"r{r}/files.csv") for r in [270,278]]).set_index(["asset","period"])
    times=pd.date_range("2024-01-01",periods=1077*288,freq="5min")
    c=pd.DataFrame(index=times)
    for k in ["ETHBTC","BTCUSDT","ETHUSDT"]:
        data=[]
        batch=files() if k=="ETHBTC" else old_files()
        for asset,m,p in batch:
            if asset!=k:continue
            assert hashlib.sha256(p.read_bytes()).hexdigest()==info.loc[(k,m),"sha"]
            t=pd.read_csv(p,header=None,usecols=[0,1,4,5,7,8])
            t.index=pd.to_datetime(t[0],unit="us" if m>="2025-01" else "ms")
            assert (t[7].eq(0)==t[5].eq(0)).all()
            data.append(t)
        a=pd.concat(data)
        assert a.index.equals(times)
        c[k]=np.log(a[4])
        c[k+"_zero"]=a[7].le(0)|a[8].le(0)
        c[k+"_o"]=np.log(a[1])
    return c
def measure(c):
    d=c.index.normalize()
    out=[]
    paths=[]
    synth=c.ETHUSDT-c.BTCUSDT
    for k in ["ETHBTC","BTCUSDT","ETHUSDT"]:
        empty=c[k+"_zero"]
        out.append(empty.groupby(d).sum().rename(k))
        for _,g in c[empty].groupby((~empty).cumsum()[empty]):
            i,j=c.index.get_loc(g.index.min()),c.index.get_loc(g.index.max())
            inside=i>0 and j<len(c)-1 and d[i-1]==d[j+1]
            b=dict(day=d[i],asset=k,n=len(g),inside=inside)
            if inside:
                b.update(flat=bool((g[k]==c[k].iloc[i-1]).all()))
                if k=="ETHBTC":
                    move=c[k].iloc[j+1]-c[k].iloc[i-1]
                    whole=synth.iloc[j+1]-synth.iloc[i-1]
                    last=synth.iloc[j+1]-synth.iloc[j]
                    b.update(full_error=abs(move-whole),single_error=abs(move-last),better=abs(move-whole)<abs(move-last))
            paths.append(b)
    h=pd.concat(out,axis=1)
    h["active"]=h.eq(0).all(axis=1)
    def rv(price,op):
        a=np.c_[op.values[::288],price.values.reshape(-1,288)]
        return .5*np.log((np.diff(a,axis=1)**2).sum(1))
    h["direct"]=rv(c.ETHBTC,c.ETHBTC_o)
    h["synthetic"]=rv(synth,c.ETHUSDT_o-c.BTCUSDT_o)
    return h,pd.DataFrame(paths)
def run():
    h,p=measure(candles())
    Path("r281").mkdir(exist_ok=True)
    Path("r282").mkdir(exist_ok=True)
    rows=[]
    summary=[]
    parts=[]
    runs=[]
    for period in ["old","recent"]:
        z=scored("q",period).set_index("end")
        g=h.loc[z.index].copy()
        g["mark"]=z.y
        g["weekday"]=g.index.dayofweek+1
        g["weekend"]=g.weekday.ge(6)
        blocks=p[p.day.isin(z.index)]
        for k,b in blocks.groupby("asset"):
            within=b[b.inside]
            runs.append(dict(period=period,asset=k,runs=len(b),max_bins=b.n.max(),boundary=(~b.inside).sum(),
                within=len(within),flat=within.flat.sum(),closer=within.better.sum(),
                error_full_bps=within.full_error.mean()*1e4,error_last_bps=within.single_error.mean()*1e4))
        for kind,groups in [("month",g.index.to_period("M")),("weekday",g.weekday),("weekend",g.weekend)]:
            for key,w in g.groupby(groups):
                rows.append(dict(period=period,axis=kind,group=str(key),n=len(w),active=w.active.sum(),
                    **{k:int(w[k].sum()) for k in ["ETHBTC","ETHUSDT","BTCUSDT"]}))
        for model in ["S","C"]:
            for tag in ["full","weekend"]:
                for asset in ["direct","synthetic","mark"]:
                    v=g[["active","weekday"]].copy()
                    v["base"]=(g[asset]-z[model])**2
                    v["delta"]=v.base-(g[asset]-z[model+tag])**2
                    weights=v.weekday.value_counts(normalize=True)
                    for key,a in [("total",v),("active",v[v.active]),("other",v[~v.active])]:
                        meta=dict(period=period,model=model,tag=tag,source=asset,group=key)
                        s=a.groupby("weekday")[["base","delta"]].mean()
                        adj=weights@s.delta/(weights@s.base) if len(s)==len(weights) else None
                        summary.append(dict(**meta,n=len(a),contribution=a.delta.sum(),gain=a.delta.sum()/a.base.sum(),reweighted=adj))
                        for wd,u in a.groupby("weekday"):
                            parts.append(dict(**meta,weekday=wd,n=len(u),contribution=u.delta.sum(),base=u.base.sum()))
                    assert abs(summary[-3]["contribution"]-summary[-2]["contribution"]-summary[-1]["contribution"])<1e-12
    for name,data in [("r281/counts",rows),("r281/runs",runs),("r282/summary",summary),("r282/parts",parts)]:
        write(pd.DataFrame(data),name+".csv")
    print(pd.DataFrame(runs).to_string(index=False))
    print(pd.DataFrame(rows).query("period=='recent' and axis=='weekday'").to_string(index=False))
    print(pd.DataFrame(summary).query("period=='recent' and source=='direct' and tag=='full' and model=='C'").to_string(index=False))
if __name__=="__main__":run()
