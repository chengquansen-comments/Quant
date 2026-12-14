from policy289 import tables,parts,event,sign,pd,np,Path,write,calendar,align,history
def split(f):
    x=f[f.Unscheduled.eq(0)].copy()
    rows=[]
    for name,g in parts(x):
        if g.empty:continue
        p=g[g.PC==1]
        s=sign(p.statement)
        h=sign(p.conference)
        e=sign(p.UST2Y)
        product=sign(g.UST2Y)*sign(g.SP500)
        rows.append(dict(period=name,scheduled=len(g),press=len(p),contrary=(s*h<0).sum(),same=(s*h>0).sum(),
            press_zero=(s*h==0).sum(),whole_flips=(s*e<0).sum(),noncontiguous=p.gap.ne(0).sum(),
            equity_same=product.gt(0).sum(),equity_opposite=product.lt(0).sum(),equity_zero=product.eq(0).sum(),
            equity_missing=product.isna().sum(),abs_statement=p.statement.abs().sum(),
            abs_press=p.conference.abs().sum(),abs_whole=p.UST2Y.abs().sum(),
            target_opposite=(sign(g.MP1)*sign(g.UST2Y)<0).sum(),next_opposite=(sign(g.MP2)*sign(g.UST2Y)<0).sum()))
    return pd.DataFrame(rows)
def credit(x):
    early,late=calendar()
    ix=early.index.append(late.index)
    g=x[x.Unscheduled.eq(0)&x.index.isin(ix)].copy()
    where=ix.get_indexer(g.index)
    assert min(where)>0
    g["previous"]=ix[where-1]
    raw=history()[["DBAA","DAAA","DGS2"]].reindex(ix)
    lag_dates=raw.apply(lambda v:ix.to_series().where(v.notna()).ffill(limit=3).shift(2))
    rates=raw.ffill(limit=3).diff(21).shift(2)
    legacy=pd.DataFrame(dict(spread=rates.DBAA-rates.DAAA,short=rates.DGS2))
    first=align()[1]
    counts=[]
    stress=[]
    clocks=[]
    for ver,u in [("vintage",first),("archive",legacy)]:
        a=g.join(u,on="previous").dropna(subset=["spread","short","UST2Y"])
        if ver=="vintage":assert (a.observed<a.previous).all()
        for t,v in a.iterrows():
            clocks.append(dict(version=ver,event=t.date(),pre=v.previous.date(),credit_observed=v.observed.date() if ver=="vintage" else lag_dates.loc[v.previous,"DBAA"].date(),
                second_credit_observed=v.observed.date() if ver=="vintage" else lag_dates.loc[v.previous,"DAAA"].date(),
                short_observed=v.observed.date() if ver=="vintage" else lag_dates.loc[v.previous,"DGS2"].date()))
        def profile(h,period):
            two=sign(h.UST2Y)
            short=sign(h.short)
            spread=sign(h.spread)
            for s in [-1,0,1]:
                for k in [-1,0,1]:
                    m=(spread==s)&(two==k)
                    counts.append(dict(version=ver,period=period,credit_sign=s,event_sign=k,n=m.sum(),
                        opposite_proxy=(m&(short*two<0)).sum(),zero_proxy=(m&short.eq(0)).sum()))
            q=h[["UST2Y","short","spread"]].corr()
            stress.append(dict(version=ver,period=period,n=len(h),prior_opposite=(short*two<0).sum(),
                prior_same=(short*two>0).sum(),credit_vs_event=q.loc["UST2Y","spread"],prior_vs_event=q.loc["UST2Y","short"],
                credit_prior=q.loc["spread","short"]))
        for name,d in parts(a):
            if not d.empty:profile(d,name)
        profile(a.drop(a.UST2Y.abs().nlargest(2).index),"without_top_two")
        profile(a.drop(a.spread.abs().nlargest(2).index),"without_credit_two")
    write(pd.DataFrame(counts),"r291/cells.csv")
    write(pd.DataFrame(clocks),"r291/clock.csv")
    write(pd.DataFrame(stress),"r291/summary.csv")
    print(pd.DataFrame(stress).to_string(index=False))
if __name__=="__main__":
    for n in (290,291):Path(f"r{n}").mkdir(exist_ok=True)
    f=event(*tables())
    a=split(f)
    write(a,"r290/windows.csv")
    print(a.head(1).to_string(index=False))
    credit(f)
