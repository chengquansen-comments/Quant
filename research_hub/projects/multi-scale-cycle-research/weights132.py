from tff130 import assemble,get,fields,prices,pd,np,lock,write,Path
from eth131 import raw
from signals21 import frame

def data():
    (k,x,control,dates,stop),_=assemble(get(),"146021")
    a=raw().set_index("observed")[fields[3:]]
    lock(a,"r131/input.json")
    a.index+=pd.Timedelta(days=10)
    ix=prices[k].index
    lev=(a.lev_money_positions_long-a.lev_money_positions_short)/a.open_interest_all
    mgr=(a.asset_mgr_positions_long-a.asset_mgr_positions_short)/a.open_interest_all
    tol=pd.Timedelta(days=6)
    def fill(z):
        return z.reindex(ix,method="ffill",tolerance=tol)
    d,span=frame(k,x.combine_first(fill(lev)),control.combine_first(fill(mgr)))
    d["source"]=fill(dates.union(a.index).to_series())
    return d.loc[(d.end<stop)|(d.index>=pd.Timestamp("2026-01-01"))].dropna()
def separate(a):
    end=pd.Timestamp.min
    count=0
    for o,g in a.iterrows():
        if o>=end:
            count+=1
            end=g.end
    return count
def process():
    f=data()
    rows=[]
    changes=[]
    for key in ["r130-ETHUSDT","r131"]:
        z=pd.read_csv(".local/"+key+".csv",index_col=0,parse_dates=[0,"end"])
        assert f.loc[z.index].y.equals(z.y)
        for q,g in z.groupby(z.index.to_period("Q")):
            tr=f[f.end<q.start_time]
            assert g.n_train.eq(len(tr)).all()
            v=tr.groupby("source").size()
            rows.append(dict(period=key,q=str(q),daily=len(tr),weekly=len(v),max_count=v.max(),mean_count=v.mean(),
                separate=separate(tr),test_n=len(g),test_positive=int((f.loc[g.index,"x"]>0).sum()),events=int(g.y.sum())))
        for k in ["B","U","Down"]:
            before=z[k]-z.y
            after=z.X-z.y
            delta=before.pow(2)-after.pow(2)
            bias=before.mean()**2-after.mean()**2
            remaining=before.var(ddof=0)-after.var(ddof=0)
            assert abs(delta.mean()-bias-remaining)<1e-12
            changes.append(dict(period=key,base=k,n=len(z),events=int(z.y.sum()),positive=int(f.loc[z.index,"x"].gt(0).sum()),
                delta=delta.mean(),bias=bias,centered=remaining,hit_contribution=delta[z.y>0].sum()/len(z),
                nonhit_contribution=delta[z.y==0].sum()/len(z)))
    Path("r132").mkdir(exist_ok=True)
    write(pd.DataFrame(rows),"r132/support.csv")
    write(pd.DataFrame(changes),"r132/delta.csv")
    print(pd.DataFrame(changes).to_string(index=False))
    print(pd.DataFrame(rows).iloc[[0,-1]].to_string(index=False))
if __name__=="__main__":
    process()
