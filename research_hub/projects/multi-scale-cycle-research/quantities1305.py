"""LOAN-SURVEY-QUANTITY 1.0. Strict release months, contiguous prior quarters."""
from distinct1299 import pd,np,out,Path,axes,terms,edges,monthly,Extension,rates,archives,urls
series={"loans":"BUSLOANS","money":"M2SL"}
def surveys():
    x=pd.read_csv("r1003/calendar.csv")
    y=pd.read_csv("r1004/vintages.csv").query("usable")
    g=x.merge(y[["quarter","supply","demand"]],on="quarter",validate="one_to_one").dropna(subset=["known"]).sort_values("known")
    g["quarter"]=pd.PeriodIndex(g.quarter,freq="Q")
    g["origin"]=pd.to_datetime(g.known,format="mixed").dt.to_period("M")
    assert len(g)==89 and g.origin.is_unique
    g["previous"]=g.quarter.shift()+1==g.quarter
    for k in ["supply","demand"]:
        g[k+"_prior"]=g[k].shift().where(g.previous)
        g[k+"_change"]=g[k]-g[k+"_prior"]
    out(g[["quarter","known","precision","origin","previous","supply","demand","supply_prior","demand_prior","supply_change","demand_change"]],"r1304/origins.csv")
    print(len(g),g.previous.sum())
    rows=[]
    for k in ["supply","demand","supply_change","demand_change"]:
        for direction in [-1,0,1]:
            ok=np.sign(g[k]).eq(direction)
            rows.append(dict(field=k,side=direction,n=ok.sum(),episodes=(ok&(~g.previous|~ok.shift(fill_value=False))).sum(),
               years=g.origin[ok].dt.year.nunique(),first=g.origin[ok].min(),last=g.origin[ok].max()))
    out(pd.DataFrame(rows),"r1304/support.csv")
    return g
def run():
    events=surveys()
    src=archives()
    for n in urls():
        if "rev" not in n:src[pd.Period(n[:7],freq="M")]=(Extension(),n,"published")
    digests=pd.read_csv("r437/months.csv",index_col="vintage").sha256
    cache={}
    for v,r in sorted(src.items()):
        if v>pd.Period("2026-10"):continue
        a,m=monthly(v,r,list(series.values()))
        assert digests.loc[str(v)]==m["sha256"]
        cache[v]={k:(100*np.log(a[col])).to_dict() for k,col in series.items()}
    def change(v,k,e,h):
        if v not in cache or v>pd.Period("2026-10"):return np.nan
        assert e<v and h>0
        seq=[cache[v][k].get(e-i,np.nan) for i in range(h+1)]
        return round(seq[0]-seq[-1],10) if np.isfinite(seq).all() else np.nan
    rows=[]
    for t in events.origin:
        e=t-2
        info=dict(origin=t,last=e,version=t-1)
        for k in series:
            info[k]=change(t-1,k,e,3)
            info[k+"_prior"]=change(t-1,k,e-3,3)
        for k in series:
            for h,l in [(h,0) for h in terms]+list(edges.items())[1:]:
                y=change(t+h+1,k,t+h,h-l)
                hold=change(t-1,k,e,h-l)
                rows.append(dict(**info,target=k,h=h,offset=l,length=h-l,start=t+l+1,end=t+h,mature=t+h+2,
                  hold=hold,y=y,gap_expost=change(t+1,k,t,2)))
    panel=pd.DataFrame(rows)
    assert len(panel)==89*14
    out(panel,"r1305/labels.csv")
    out(panel.groupby(["target","h","offset"]).agg(n=("y","count"),hold=("hold","count"),pending=("y",lambda a:a.isna().sum()),
                     negative=("y",lambda a:a.lt(0).sum()),positive=("y",lambda a:a.gt(0).sum())).reset_index(),"r1305/support.csv")
    print(len(panel),panel.y.count())
if __name__=="__main__":run()
