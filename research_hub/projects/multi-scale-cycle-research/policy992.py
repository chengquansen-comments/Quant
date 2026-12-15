"""POLICY-RISK-ATTRIBUTION 1.0. Fixed diagnostics on rejected retrospective cases only."""
from long978 import prices,pd,np,out,Path,sha256,json
from turn422 import ridge
from predict956 import nonoverlap
pivot=pd.Timestamp("2016-10-01",tz="UTC")
series=["vol21","vol63","vol252"]
controls=series+["ret21","ret63","ret252","trailing365","trailing93","last_action"]
keys=["asset","regime","left","h"]
def meetings():
    df=Path(".local/policy690/DFEDTAR.csv")
    assert sha256(df.read_bytes()).hexdigest()==json.loads(Path("r690/inputs.json").read_text())["DFEDTAR"]
    prior=pd.read_csv(df,index_col=0,parse_dates=True).iloc[:,0].loc["1993-01":"1994-02-03"]
    assert len(prior)==399 and prior.eq(3.).all()
    d=pd.read_csv("r976/clock.csv",parse_dates=["date","ready"]).query("event=='FOMC'").copy()
    adj=pd.read_csv("r690/actions.csv",parse_dates=["date"]).set_index("date").delta
    d["last_action"]=d.v1.shift().fillna(0.)
    for h in [93,365]:
        d[f"trailing{h}"]=[100*adj[(adj.index<t)&(adj.index>=t-pd.Timedelta(days=h))].sum() for t in d.date]
    d["era"]=np.where(d.ready<pivot,"earlier","recent")
    s=d.side.replace(0,np.nan).ffill()
    d["run"]=s.ne(s.shift()).cumsum().where(d.side!=0,0)
    out(d,"r988/actions.csv")
    out(d.groupby(["era","side"]).agg(n=("date","size"),runs=("run",lambda x:x[x>0].nunique()),first=("period","min"),last=("period","max")).reset_index(),"r988/support.csv")
    return d
def panel():
    a=meetings()
    x,clock,_=prices()[0]
    rows=[]
    for asset in ["Market","Banks"]:
        r=x[asset].diff().to_numpy()
        def risk(i,j):return np.log(np.sqrt(np.mean(r[i+1:j+1]**2)))
        for e in a.itertuples():
            i=clock.searchsorted(e.ready,side="right")
            for regime,lag in [("slow",93),("fast",1)]:
                k=x.index.searchsorted(e.date-pd.Timedelta(days=lag),side="right")-1
                assert k>=252 and k<i
                base=dict(asset=asset,period=e.period,origin=clock[i],regime=regime,side=e.side,run=e.run,
                      last_action=e.last_action,trailing365=e.trailing365,trailing93=e.trailing93,action=e.v1)
                for h in [21,63,252]:
                    base[f"ret{h}"]=r[k-h+1:k+1].sum()
                    base[f"vol{h}"]=risk(k-h,k)
                for left,h in [(0,5),(0,21),(0,63),(0,126),(0,252),(126,252)]:
                    if i+h>=len(r):continue
                    due=clock[i+h].normalize()+pd.Timedelta(days=94)
                    if due>=pd.Timestamp("2026-12-15",tz="UTC"):continue
                    rows.append(dict(**base,end=clock[i+h],mature=due,left=left,h=h,y=risk(i+left,i+h),
                          era="earlier" if clock[i+h]<pivot else "recent" if clock[i]>=pivot else "cross"))
    return pd.DataFrame(rows)
def forecasts(g):
    m=g.mature.to_numpy(dtype="datetime64[ns]")
    o=g.origin.to_numpy(dtype="datetime64[ns]")
    count=np.searchsorted(m,o,side="left")
    y=g.y.to_numpy()
    at=np.flatnonzero(count>=30)
    z=g.iloc[at].copy()
    z["n_train"]=count[at]
    z["last"]=pd.to_datetime(m[count[at]-1],utc=True)
    assert (z["last"]<z.origin).all()
    z["U"]=[y[:count[i]].mean() for i in at]
    z["mix"]=z[series].mean(axis=1)
    for name,cols in [("S",series),("C",controls),("Sx",series+["action"]),("Cx",controls+["action"])]:
        v=g[cols].to_numpy()
        z[name]=[ridge(v[:count[i]],y[:count[i]],v[i]) for i in at]
    return z
def run():
    a=panel()
    z=pd.concat([forecasts(g) for _,g in a.groupby(keys)],ignore_index=True)
    old=pd.read_csv("r979/origins.csv.gz")
    old=old[(old.event=="FOMC")&(old.measure=="risk")&old.asset.isin(["Market","Banks"])].copy()
    match=z[(z.left==0)&(z.regime=="slow")].merge(old,on=keys+["period"],validate="one_to_one",suffixes=("","_old"))
    assert len(match)==len(old) and abs(match.y-match.truth).max()<1e-9
    reports=pd.read_csv("r979/comparisons.csv")
    dates={(k,h):set(g.period) for (k,h),g in old.groupby(["asset","h"])}
    z["legacy"]=[v.period in dates[v.asset,v.h] for v in z.itertuples()]
    out(z,"r989/paths.csv")
    stats=[];actions=[];omits=[];paired=[]
    for key,g in z.groupby(keys):
        info=dict(zip(keys,key))
        for scope,b in [("all",g),("legacy",g[g.legacy]),("matched252",g[g.period.isin(dates[key[0],252])])]:
            for era,v in [("all",b)]+list(b.groupby("era")):
                if not len(v):continue
                err=v[["U","mix","S","C","Sx","Cx"]+series].sub(v.y,axis=0).abs()
                for power in [1,2]:
                    m=err.pow(power).mean()
                    stats.append(dict(**info,scope=scope,era=era,n=len(v),separate=sum(nonoverlap(v)),power=power,**m.to_dict(),
                                     S_gain=1-m.Sx/m.S,C_gain=1-m.Cx/m.C,vs_U=1-m.Cx/m.U))
        cost=(g.C-g.y)**2
        edge=cost-(g.Cx-g.y)**2
        for (era,side),v in g.groupby(["era","side"]):
            actions.append(dict(**info,era=era,side=side,n=len(v),contribution=edge.loc[v.index].sum(),total=edge.sum()))
        for col in ["run","side"]:
            for value in sorted(g[col].unique()):
                if col=="run" and value==0:continue
                mask=g[col]!=value
                omits.append(dict(**info,omit=col,value=value,deleted=sum(~mask),gain=edge[mask].sum()/cost[mask].sum()))
        if not key[2]:
            u=reports[(reports.event=="FOMC")&(reports.asset==key[0])&(reports.regime==key[1])&(reports.h==key[3])&(reports.measure=="risk")].iloc[0]
            assert u.n==g.legacy.sum()
            v=g[g.legacy]
            new=(v[["C","Cx","U"]].sub(v.y,axis=0)**2).mean()
            assert abs(new.U-u.U)<1e-8
            paired.append(dict(**info,n=len(v),old_C=u.C,old_Cx=u.Cx,old_gain=u.C_gain,new_C=new.C,new_Cx=new.Cx,new_gain=1-new.Cx/new.C))
    s=pd.DataFrame(stats)
    out(s,"r990/metrics.csv");out(pd.DataFrame(paired),"r990/old.csv")
    out(pd.DataFrame(actions),"r991/contributions.csv");out(pd.DataFrame(omits),"r991/delete.csv")
    out(s[(s.scope=="matched252")&(s.power==2)&s.h.isin([126,252])],"r992/halves.csv")
    print(len(z),len(match))
if __name__=="__main__":run()
