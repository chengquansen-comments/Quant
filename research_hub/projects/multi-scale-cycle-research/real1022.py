"""CREDIT-REAL-LEADS 1.0. Quarterly forecasts after a published survey."""
from get1021 import pd,file,sha256,Path,target,location
from quantity743 import inputs,label,load,quarterly_m2,common,panel,out,np,qend
from long978 import utc
def dates():
    x=pd.read_csv("r1009/inputs.csv",index_col="quarter",parse_dates=["ready"])
    fields=["ready","supply","demand","prior_s","prior_d","policy","pol93","pol365"]
    early=pd.read_csv("r1015/quarters.csv",index_col="quarter",parse_dates=["updated"]).iloc[1:].copy()
    meetings=pd.read_csv("r976/clock.csv",parse_dates=["ready"]).query("event=='FOMC'").set_index("ready")
    adj=pd.read_csv("r690/actions.csv",parse_dates=["date"]).set_index("date").delta
    for t,v in early.iterrows():
        known=utc(v.updated+pd.Timedelta(days=1))
        early.loc[t,"policy"]=meetings.loc[meetings.index<known].v1.iloc[-1]
        for h in [93,365]:
            early.loc[t,"pol"+str(h)]=100*adj[(adj.index<=v.updated)&(adj.index>v.updated-pd.Timedelta(days=h))].sum()
    early["ready"]=(early.updated+pd.Timedelta(days=1)).dt.tz_localize("America/New_York").dt.tz_convert("UTC")
    d=pd.concat([early[fields].assign(exact=False),x[fields].assign(exact=True)])
    d.index=pd.PeriodIndex(d.index,freq="Q")
    d.index.name="origin"
    d["asof"]=d.index-1;d["state_end"]=d.index-3
    d=d.join(common(panel(),"HH",2),on="asof")
    assert d.index.is_unique and not d.isna().any().any()
    assert (d.ready.dt.tz_convert("America/New_York").dt.tz_localize(None).dt.to_period("Q")==d.index).all()
    out(d.reset_index(),"r1021/anchors.csv")
    return d
def archive():
    older=inputs()["CMDEBT"]
    registry=Path("r1021/registry.csv")
    r=pd.read_csv(registry if registry.exists() else target/"fetched.csv")
    assert r.quarter.tolist()==list(pd.period_range("2000Q2","2026Q3",freq="Q").astype(str))
    curves={};rows=[]
    for e in r.itertuples():
        t=pd.Period(e.quarter,freq="Q")
        assert location(t)==e.url
        if e.status!="ok":continue
        assert sha256(file(t).read_bytes()).hexdigest()==e.sha256
        a=pd.read_csv(file(t),index_col=0,parse_dates=True)
        assert a.columns.tolist()==["CMDEBT_"+t.end_time.strftime("%Y%m%d")]
        v=a.iloc[:,0].dropna()
        v.index=v.index.to_period("Q")
        if t>=pd.Period("2026Q1"):v=v/1000
        assert v.index.is_unique and v.index.max()<t and v.index.min()==t-10
        prev=older[t]
        delta=abs(v.reindex(prev.index)-prev)
        assert delta.notna().all() and delta.max()<1.e-9
        curves[t]=v
        rows.append(dict(vintage=t,first=v.index.min(),end=v.index.max(),overlap=len(delta),max_difference=delta.max()))
    out(r,"r1021/registry.csv")
    out(pd.DataFrame(rows),"r1021/cross.csv")
    g,p=load()
    return dict(I=g,P=p,M=quarterly_m2(),C=curves)
def move(curve,v,t,j):
    if v not in curve:return np.nan
    a=curve[v].reindex(pd.period_range(t,j,freq="Q"))
    if a.isna().any() or a.min()<=0:return np.nan
    return 100*np.log(a.iloc[-1]/a.iloc[0])
def run():
    d=dates();curves=archive()
    earlier=pd.read_csv("r742/flows.csv").query("sector=='HH'").set_index(["q","k"])
    rows=[]
    for t,v in d.iterrows():
        for left,h in [(0,1),(0,2),(0,4),(0,8),(2,4)]:
            maturity=t+h+2
            block=[]
            for k,curve in curves.items():
                y=move(curve,maturity,t+left,t+h) if maturity<=qend else np.nan
                hold=move(curve,t-1,t-3-(h-left),t-3)
                if h==1 and np.isfinite(y):
                    assert abs(y-earlier.at[(str(maturity),k),"enter"])<1e-8
                block.append(dict(origin=t,left=left,h=h,axis=k,start=t+left+1,end=t+h,mature=maturity,
                      y=y,hold=hold,unmatured=maturity>qend))
            complete=all(np.isfinite(r["y"]+r["hold"]) for r in block)
            rows.extend([dict(**r,complete=complete) for r in block])
    y=pd.DataFrame(rows)
    out(y,"r1022/targets.csv")
    out(y.groupby(["left","h","axis"]).agg(n=("y","count"),held=("hold","count"),complete=("complete","sum"),
                      censored=("unmatured","sum")).reset_index(),"r1022/counts.csv")
    print(len(y),y.complete.sum())
if __name__=="__main__":run()
