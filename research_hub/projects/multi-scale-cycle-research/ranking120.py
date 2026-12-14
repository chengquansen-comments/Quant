from severity118 import pd,np,Path,write
from morning101 import inputs,fit
def historical():
    f=inputs().dropna(subset=["risk","end_risk","down","g","activity","range_day","v","dd","t","ew","x"])
    rows=[]
    for q,g in f[f.end_risk<"2023"].groupby(lambda t:t.to_period("Q")):
        tr=f[f.end_risk<q.start_time]
        if len(tr)<500:
            continue
        z=pd.DataFrame(index=g.index)
        for model,cols in [("Down",["down"]),("DG",["down","g"])]:
            z[model]=fit(tr[cols].values,tr.risk.values,g[cols].values)
        z["end"]=g.end_risk
        rows.append(z)
    return pd.concat(rows)
def load():
    def read(k):
        return pd.read_csv(f".local/r{k}.csv",index_col="day",parse_dates=["day","end"])
    older=historical()
    # R118 ends before 2023. Include cross-year labels once they have matured.
    from severity118 import estimate,severity
    from morning101 import walk
    s=estimate(severity(),"2017","2027")
    a=walk(inputs(),"risk","2017","2027")
    assert s.index.equals(a.index)
    assert s.y.ge(.15).eq(a.y).all()
    assert np.allclose(older.DG,a.loc[older.index,"DG"])
    m=read(102)
    r=read(119)
    assert m.index.equals(r.index) and np.allclose(m.DG,a.loc[m.index,"DG"])
    assert np.allclose(r[["S","SG"]],s.loc[r.index,["S","SG"]])
    history=a[["end","DG","y"]].join(s[["S","SG"]])
    history["loss"]=s.y
    history["Down"]=pd.concat([older.Down,m.Down])
    missing=history[history.Down.isna()]
    if len(missing):
        f=inputs().dropna(subset=["risk","end_risk","down","g","activity","range_day","v","dd","t","ew","x"])
        for q,g in missing.groupby(missing.index.to_period("Q")):
            tr=f[f.end_risk<q.start_time]
            history.loc[g.index,"Down"]=fit(tr[["down"]].values,tr.risk.values,f.loc[g.index,["down"]].values)
    assert not history.isna().any().any()
    return history,m.index
def split(g):
    lim=pd.Timestamp.min
    y=[]
    for t,b in g.iterrows():
        if t>lim:
            y.append(b.y)
            lim=b.end
    return len(y),int(sum(y))
def main():
    h,ix=load()
    scores=["Down","DG","S","SG"]
    z=h.loc[ix].copy()
    for q,g in z.groupby(z.index.to_period("Q")):
        tr=h[h.end<q.start_time]
        assert len(tr)>=500
        for k in scores:
            z.loc[g.index,k+"_flag"]=g[k].ge(tr[k].quantile(.80)).astype(int)
    z["excess"]=(z.loss-.15).clip(lower=0)
    rows=[]
    correlations=[]
    for year,g in [("all",z),*z.groupby(z.index.year)]:
        flags=[(k+str(j),g[k+"_flag"].eq(j)) for k in scores for j in [0,1]]
        flags+=[("DG"+str(a)+"_SG"+str(b),g.DG_flag.eq(a)&g.SG_flag.eq(b)) for a in [0,1] for b in [0,1]]
        for key,mask in flags:
            sub=g[mask]
            n,evt=split(sub)
            rows.append(dict(period=year,group=key,n=len(sub),separated=n,separate_events=evt,
                event_rate=sub.y.mean(),mean_loss=sub.loss.mean(),event_share=sub.y.sum()/g.y.sum(),
                excess_share=sub.excess.sum()/g.excess.sum()))
        rank=g[scores].rank().corr()
        correlations.append(dict(period=year,prior=rank.loc["Down","S"],updated=rank.loc["DG","SG"],
            disagreement=g.DG_flag.ne(g.SG_flag).sum()))
    Path("r120").mkdir(exist_ok=True)
    write(pd.DataFrame(correlations),"r120/rank.csv")
    a=pd.DataFrame(rows)
    write(a,"r120/groups.csv")
    print(a[a.period=="all"].to_string(index=False))
    print(correlations[0])
if __name__=="__main__":
    main()
