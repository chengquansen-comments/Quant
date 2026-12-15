from now367 import sources,pd,np,Path,write
def report():
    z=pd.read_csv(".local/r367.csv",parse_dates=["release","now","now_week"]).set_index("release")
    z=z[z.status.eq("OK")]
    q=sources()
    plan=pd.concat([pd.read_csv(f".local/r{n}-SOXS.csv",index_col=0,parse_dates=[0]) for n in [308,309]])
    q=q[plan.cpi.eq(1)]
    x=q.join(z,how="inner")
    assert x.real.all() and (x.now<x.index).all()
    support=[]
    for era,a in [("early",q.loc[:"2024"]),("late",q.loc["2025":])]:
        support.append(dict(era=era,pre=len(a),actual=int(a.real.sum()),aligned=len(a.index.intersection(x.index))))
    rows=[]
    for era,g in [("early",x.loc[:"2024"]),("late",x.loc["2025":])]:
        for k in ("core_error","headline_error"):
            for state,t in [("all",g),*g.groupby(np.sign(g[k]))]:
                a=t.drop(t[k].abs().nlargest(2).index)
                rows.append(dict(period=era,field=k,state=state,n=len(t),positive=t.signed.gt(0).sum(),
                    aligned=(t.signed*t[k]>0).sum(),mean_bps=t.signed.mean()*1e4,up=t.u.mean()*1e4,down=t.d.mean()*1e4,
                    corr=t[k].corr(t.signed) if len(t)>=3 else None,trim_mean=a.signed.mean()*1e4,trim_corr=a[k].corr(a.signed) if len(a)>=3 else None))
    w=[]
    for key in ("core_error","headline_error"):
        a=x.loc[:"2024"]
        b=x.loc["2025":]
        for phase,src,dest in [("early_at_late",a,b),("late_at_early",b,a)]:
            h=src.groupby(np.sign(src[key])).signed.mean()
            v=np.sign(dest[key]).value_counts(normalize=True)
            if set(h.index)==set(v.index):w.append(dict(field=key,phase=phase,actual_bps=src.signed.mean()*1e4,weighted_bps=(h@v)*1e4))
    return pd.DataFrame(support),pd.DataFrame(rows),pd.DataFrame(w),z
if __name__=="__main__":
    for n in [368,369]:Path(f"r{n}").mkdir(exist_ok=True)
    a,b,c,z=report()
    write(a,"r368/support.csv")
    write(b,"r368/response.csv")
    write(c,"r368/composition.csv")
    rows=[]
    for key in ["core","headline"]:
        d=(z[key]-z[key+"_week"]).dropna()
        for yr,g in [("all",d),*d.groupby(d.index.year)]:
            rows.append(dict(key=key,year=yr,n=len(g),positive=(g>1e-12).sum(),negative=(g< -1e-12).sum(),flat=(g.abs()<=1e-12).sum(),
                largest=g.abs().max(),median_abs=g.abs().median(),different=g.nunique()))
    f=pd.DataFrame(rows)
    write(f,"r369/changes.csv")
    print(a.to_string(index=False))
    print(b[b.state.eq("all")].round(3).to_string(index=False))
    print(c.round(2).to_string(index=False))
    print(f[f.year.eq("all")].to_string(index=False))
