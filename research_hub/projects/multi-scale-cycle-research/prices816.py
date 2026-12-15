"""US-MBOS-PRICES 1.0. Separate panels because the February 2016 equivalence test failed."""
from turn422 import pd,np,out,ridge,rolling
from fx727 import frame
def predict(d,k,h,mode):
    add=["PPC","PRC"]
    other="cpi" if k=="ppi" else "ppi"
    f=d.assign(y=d[k].shift(-h),mature=d.index+h)
    if mode=="delay":
        f.loc[:"2007-12",add]=d[add].shift().loc[:"2007-12"]
    if mode in add:add=[mode]
    s=[k]
    c=[k,k+"3",other,"oil","m","c"]
    valid=f.dropna(subset=c+add+["y"])
    if not len(valid):raise ValueError("No valid observations")
    z=rolling(valid,s,c,add,72,False)
    assert (z["last"]<z.origin).all()
    prices=[]
    for v in z.itertuples():
        tr=valid[valid.mature<v.origin]
        assert len(tr)==v.n_train
        prices.append(ridge(tr[add].values,tr.y.values,valid.loc[v.origin,add].values.astype(float)))
    z["survey"]=prices
    z["hold"]=valid[k].loc[z.origin].values
    z["zero"]=0.
    z["first"]=z.origin
    z["regime"]=d.producer.dropna().iloc[0]
    z["target"]=k;z["h"]=h-2
    return z
def stats(z):
    rows=[]
    for power in [2,1]:
        a=z[["S","C","Sx","Cx","U","survey","hold","zero"]].sub(z.y,axis=0).abs().pow(power)
        for b,ext in [("S","Sx"),("C","Cx"),("S","survey"),("C","survey")]:
            loss=a[b]
            delta=loss-a[ext]
            def gain(p):return delta[p].sum()/loss[p].sum() if p.sum() else None
            def exclude(y,j=0):return (z.origin.dt.year>y+j)|(z.mature.dt.year<y)
            v=delta.rolling(12).sum().values
            ends=[j for j in range(11,len(z)) if z.origin.iloc[j]==z.origin.iloc[j-11]+11]
            drop=[(v[i]+v[j],i,j) for i in ends for j in ends if j>=i+12]
            blocks=None
            if drop:
                _,i,j=max(drop)
                keep=np.ones(len(z),dtype=bool)
                keep[i-11:i+1]=False;keep[j-11:j+1]=False
                blocks=gain(keep)
            rows.append(dict(regime=z.regime.iloc[0],target=z.target.iloc[0],h=z.h.iloc[0],power=power,b=b,candidate=ext,n=len(z),
                first=z.origin.min(),last=z.origin.max(),status="BLOCKED" if len(z)<120 or z.origin.dt.year.nunique()<10 else "CHECK",
                loss=a[ext].mean(),reference=loss.mean(),U=a.U.mean(),zero=a.zero.mean(),hold=a.hold.mean(),
                gain=delta.sum()/loss.sum(),trim=gain(~z.index.isin(delta.nlargest(2).index)),blocks=blocks,
                omit=min(gain(exclude(y)) for y in range(z.origin.dt.year.min(),z.mature.dt.year.max()+1)),
                crises=gain(exclude(2008,1)&exclude(2020,1)),later=gain(z.origin>=pd.Period("2015-02")),
                same=(np.sign(z.y)==np.sign(z[ext])).sum()))
    return rows
def run():
    w=frame("r810/series.csv")
    # A missing archive is still a missing MONTH. All shifts use a dense calendar.
    first=pd.Period("2016-04")
    assert w.loc[:first-1].producer.dropna().eq("PPIFGS").all()
    assert w.loc[first:].producer.dropna().eq("WPSFD49207").all()
    assert pd.read_csv("r810/overlap.csv").gap.median()>.1
    extra=[];common=[];coverage=[]
    for k in ["ppi","cpi"]:
        panels={0:[],1:[]};results={0:[],1:[]}
        for d in [w.loc[:first-1],w.loc[first:]]:
            label=d.producer.dropna().iloc[0]
            both=[]
            for h in [2,3]:
                z=predict(d,k,h,"main")
                panels[h-2].append(z)
                results[h-2]+=stats(z)
                both.append(z.set_index("origin"))
                for mode in ["PPC","PRC","delay"]:
                    if mode=="delay" and label!="PPIFGS":continue
                    other=predict(d,k,h,mode)
                    p=z.set_index("origin");q=other.set_index("origin")
                    same=p.index.intersection(q.index)
                    assert np.allclose(p.loc[same,"y"],q.loc[same,"y"])
                    for x,arr in [("joint",p.loc[same]),(mode,q.loc[same])]:
                        extra.append(dict(regime=label,k=k,h=h-2,comparison=mode,model=x,n=len(arr),
                           mse=(arr.y-arr.survey).pow(2).mean(),mae=abs(arr.y-arr.survey).mean(),
                           input_oil=arr.survey.rank().corr(d.oil.loc[same].rank()),direction=(np.sign(arr.survey)==np.sign(arr.y)).sum()))
                coverage.append(dict(k=k,regime=label,h=h-2,n=len(z),positive=z.y.gt(0).sum(),negative=z.y.lt(0).sum(),
                     zero=z.y.eq(0).sum(),years=z.origin.dt.year.nunique(),status="BLOCKED"))
                assert len(z)<120
            dates=both[0].index.intersection(both[1].index)
            for h,z in enumerate(both):
                v=z.loc[dates]
                err=v[["S","C","Sx","Cx","U","survey","hold","zero"]].sub(v.y,axis=0).pow(2).mean()
                common.append(dict(regime=label,k=k,h=h,n=len(v),**err.to_dict(),versus_U=1-err.survey/err.U))
        for n,hset in ([(811,[0]),(812,[1])] if k=="ppi" else [(813,[0,1])]):
            out(pd.concat([p for h in hset for p in panels[h]],ignore_index=True),f"r{n}/predictions.csv")
            out(pd.DataFrame([row for h in hset for row in results[h]]),f"r{n}/results.csv")
    out(pd.DataFrame(common),"r814/common.csv")
    out(pd.DataFrame(extra),"r815/comparison.csv")
    out(pd.DataFrame(coverage),"r816/support.csv")
if __name__=="__main__":run()
