from session196 import spot,grid,pd,np,Path,write,assets
def analysis(k):
    z,_=grid(k)
    level=spot(k)
    pred=pd.concat([pd.read_csv(f".local/r{n}-{k}.csv",index_col=0,parse_dates=[0]) for n in (30,56)])
    pred.index+=pd.Timedelta(days=1)
    a=pred.loc[z.index,["y","C","X"]]
    a["var"]=z.sum(axis=1)
    a["range"]=level.loc[z.index]
    assert np.allclose(np.log(a["range"]),a.y)
    a["baseline"]=(a.y-a.C)**2
    a["candidate"]=(a.y-a.X)**2
    a["excess"]=a.candidate-a.baseline
    rows=[]
    for window,g in [("base",a.loc[:"2026-10-21"]),("late",a.loc["2026-10-22":])]:
        w=g[g.index.dayofweek>=5]
        def gain(t):
            return 1-t.candidate.sum()/t.baseline.sum()
        r=dict(asset=k,window=window,n=len(g),weekends=len(w),weekend_gain=gain(w))
        for key in ["var","range","excess"]:
            for label,t in [("all",g),("weekend",w)]:
                v=t[key]
                date=v.idxmax()
                s=label+"_"+key
                r[s+"_day"]=date.date()
                r[s+"_variance_rank"]=int(t["var"].rank(method="min",ascending=False)[date])
                r[s+"_range_rank"]=int(t["range"].rank(method="min",ascending=False)[date])
                r[s+"_error_rank"]=int(t.excess.rank(method="min",ascending=False)[date])
                r[s+"_top3_positive_share"]=v.nlargest(3).sum()/v.clip(lower=0).sum()
                if label=="weekend":
                    r[s+"_removed_gain"]=gain(t.drop(date))
        rows.append(r)
    return rows
if __name__=="__main__":
    Path("r197").mkdir(exist_ok=True)
    a=pd.DataFrame([r for k in assets for r in analysis(k)])
    write(a,"r197/concentration.csv")
    print(a[["asset","window","weekend_gain","weekend_var_day","weekend_range_day","weekend_excess_day",
        "weekend_var_removed_gain","weekend_excess_removed_gain","weekend_var_top3_positive_share"]].to_string(index=False))
