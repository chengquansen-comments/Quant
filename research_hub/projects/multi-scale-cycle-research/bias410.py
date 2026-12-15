from earlier407 import frames,Path,write,separate,np,pd
def contribution(a):
    rows=[]
    for name in ["S","C"]:
        base=a[name]-a.y
        alt=a[name+"x"]-a.y
        delta=alt-base
        difference=2*base*delta+delta.pow(2)
        assert max(abs(difference-alt.pow(2)+base.pow(2)))<1e-13
        for yr,g in [("all",a),*a.groupby(a.index.year)]:
            idx=g.index
            b=base.loc[idx]
            v=alt.loc[idx]
            d=difference.loc[idx]
            bias_change=v.mean()**2-b.mean()**2
            variance_change=v.var(ddof=0)-b.var(ddof=0)
            assert abs(bias_change+variance_change-d.mean())<1e-12
            h=g.hit.notna()
            sums=d[h].groupby(g.hit[h]).sum()
            assert abs(sums.sum()+d[~h].sum()-d.sum())<1e-12
            rows.append(dict(model=name,year=yr,n=len(g),rate=g.y.mean(),base_bias=b.mean(),extended_bias=v.mean(),
                mse_change=d.mean(),bias_change=bias_change,variance_change=variance_change,
                movement_square=delta.loc[idx].pow(2).mean(),cross=(2*b*delta.loc[idx]).mean(),
                affected=h.sum(),dates=len(sums),hit_total=sums.sum(),other_total=d[~h].sum(),
                duplicate_total=d[h&g.hit.duplicated()].sum()))
    return pd.DataFrame(rows)
def profiles(z):
    prior,current=frames()
    out=[]
    decomposition=[]
    for q,g in z.groupby(z.index.to_period("Q")):
        tr=current[current.end<q.start_time]
        assert g.n_train.eq(len(tr)).all() and (tr.end<q.start_time).all()
        level=tr.v.median()
        test=current.loc[g.index]
        weights={}
        for name,x in [("reference",prior),("train",tr),("test",test)]:
            high=x.v.gt(level)
            freq=x.groupby(high).y.mean()
            weights[name]=(high.mean(),freq)
            for k,h in x.groupby(high):
                s=separate(h)
                row=dict(quarter=str(q),name=name,above=k,n=len(h),count=h.y.sum(),n_sep=len(s),hits_sep=s.y.sum(),
                    cutoff=level,weight=len(h)/len(x),rate=h.y.mean())
                if name=="test":
                    for m in ["S","C"]:
                        row[m]=g.loc[h.index,m].mean()
                        row[m+"x"]=g.loc[h.index,m+"x"].mean()
                out.append(row)
        share,ft=weights["test"]
        def value(src):
            _,rates=weights[src]
            return rates[True]*share+rates[False]*(1-share)
        decomposition.append(dict(quarter=str(q),ref_share=len(prior)/(len(prior)+len(tr)),high_test=share,
            high_train=weights["train"][0],high_ref=weights["reference"][0],actual=test.y.mean(),ref_at_test=value("reference"),
            train_at_test=value("train"),ref_bias=value("reference")-test.y.mean(),train_bias=value("train")-test.y.mean()))
    return pd.DataFrame(out),pd.DataFrame(decomposition)
if __name__=="__main__":
    for n in (409,410):Path(f"r{n}").mkdir(exist_ok=True)
    z=pd.read_csv(".local/r408.csv",index_col=0,parse_dates=[0,"hit"])
    b=contribution(z)
    x,y=profiles(z)
    write(b,"r409/components.csv")
    write(x,"r410/support.csv")
    write(y,"r410/weights.csv")
    print(b[b.model=="C"].round(5).to_string(index=False))
    print(y.iloc[[0,-1]].round(4).to_string(index=False))
