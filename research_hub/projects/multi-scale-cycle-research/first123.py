from morning101 import inputs,walk,pd,np,Path,write,fit
from opening29 import bars
from sip67 import source
from premarket99 import observations
def flags():
    f=inputs()
    past=walk(f,"risk","2017","2027")
    f=f.dropna(subset=["risk","end_risk","down","g","activity","range_day","v","dd","t","ew","x"])
    for q,g in past.groupby(past.index.to_period("Q")):
        tr=f[f.end_risk<q.start_time]
        assert g.n_train.eq(len(tr)).all()
        past.loc[g.index,"Down"]=fit(tr[["down"]].values,tr.risk.values,f.loc[g.index,["down"]].values)
    z=past.loc["2023":].copy()
    for q,g in z.groupby(z.index.to_period("Q")):
        tr=past[past.end<q.start_time]
        assert len(tr)>=500
        for feature in ["DG","Down","gap","g"]:
            z.loc[g.index,feature+"_flag"]=g[feature].ge(tr[feature].quantile(.80)).astype(int)
    assert z.DG_flag.sum()==231 and z.Down_flag.sum()==292
    return z
def first():
    z=flags()
    d=bars()
    pre=observations()
    b,_=source()
    h=b[b.slot.isin([0,1])].pivot(index="day",columns="slot",values="h")
    valid=h.dropna().index
    a=z[z.index.isin(valid)].copy()
    cost=d.close.shift()*.05*d.index.to_series().diff().dt.days/365
    line=(d.close.shift()*1.15-cost)/1.00036
    a["early"]=h.loc[a.index].max(axis=1)>=line.loc[a.index]
    a["at_open"]=b[b.slot.eq(0)].set_index("day").o.loc[a.index]>=line.loc[a.index]
    a["pre"]=pre.c.loc[a.index]>=line.loc[a.index]
    assert not (a.at_open&~a.early).any()
    assert np.allclose(np.log(pre.c.loc[a.index]/d.close.shift().loc[a.index]),a.g)
    return a
if __name__=="__main__":
    Path("r123").mkdir(exist_ok=True)
    z=first()
    rows=[]
    market=bars().index
    for period,g in [("all",z),*z.groupby(z.index.year)]:
        ix=market.get_indexer(g.index[g.early])
        clusters=int(1+(np.diff(ix)>5).sum()) if len(ix) else 0
        for k in ["DG","Down","gap","g"]:
            flag=g[k+"_flag"].astype(bool)
            rows.append(dict(period=period,model=k,n=len(g),early=g.early.sum(),clusters=clusters,
                high=flag.sum(),high_not_early=(flag&~g.early).sum(),high_early=(g.early&flag).sum(),
                pre_above=g.pre.sum(),pre_and_early=(g.pre&g.early).sum(),at_open=g.at_open.sum(),
                high_at_open=(g.at_open&flag).sum(),high_after_open=(g.early&~g.at_open&flag).sum()))
    a=pd.DataFrame(rows)
    write(a,"r123/coverage.csv")
    z.to_csv(".local/r123.csv",lineterminator="\n")
    print(a[(a.period=="all")|(a.model=="DG")].to_string(index=False))
