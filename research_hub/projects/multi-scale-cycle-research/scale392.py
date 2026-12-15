from barrier388 import sample,cboe,np,pd,prices,write,Path,lock
from signals21 import connect
def inputs():
    d=connect("bars")
    a=d.sql("""select session,close from bars where market='us_equity' and source='alpaca' and symbol='SOXL'
        and adjustment='split' and interval='1d' and quality='PASS' order by session,available_at""").df().drop_duplicates()
    a.index=pd.to_datetime(a.session)
    ix=prices["SOXS"].index
    assert a.index.equals(ix) and a.close.gt(0).all()
    close=pd.DataFrame({k:prices[k] for k in ["SOXS","SOXX","SMH","QQQ","SPY"]})
    close["SOXL"]=a.close
    lock(close,"r390/inputs.json")
    z=sample().dropna(subset=["future"])
    dates=pd.DatetimeIndex(z.anchor)
    assert len(dates)==254 and dates.equals(ix[ix.get_loc(dates[0]):ix.get_loc(dates[-1])+1])
    r=np.log(close).diff()
    def realized(n):return r.rolling(n).std()*np.sqrt(252)
    v=realized(21)
    prev=v.loc[dates]
    labels={n:realized(n).shift(-n).loc[dates] for n in [5,21]}
    assert np.max(abs(labels[21].SOXS.values-z.future.values))<1e-12
    iv=cboe().loc[dates,["VXSMH","VXN","VIX"]]/100
    assert iv.gt(0).all(axis=None)
    return prev,labels,iv
def run():
    prev,labels,iv=inputs()
    units=[]
    scores=[]
    directions=[]
    for source,k in [("VXSMH","SMH"),("VXN","QQQ"),("VIX","SPY")]:
        expected=np.log(iv[source]/prev[k])
        actual=np.log(labels[21][k]/prev[k])
        target=np.log(labels[21].SOXS/prev.SOXS)
        cross=target-actual
        gain=target**2-(target-expected)**2
        source_gain=actual**2-(actual-expected)**2
        extra=2*expected*cross
        assert abs(gain-source_gain-extra).max()<1e-12
        for yr,b in [("all",gain),*gain.groupby(gain.index.year)]:
            ix=b.index
            aligned=(expected.loc[ix]*target.loc[ix])>0
            overshoot=aligned&(abs(expected.loc[ix])>abs(target.loc[ix]))
            directions.append(dict(source=source,period=yr,n=len(ix),aligned=aligned.sum(),too_far=overshoot.sum(),
                better=b.gt(0).sum(),target_gain=b.mean(),source_gain=source_gain.loc[ix].mean(),
                difference=extra.loc[ix].mean(),peak_share=b.nlargest(2).sum()/b.clip(lower=0).sum()))
        for asset in prev.columns:
            anchor=prev[asset]
            mult=3 if asset in ("SOXL","SOXS") else 1
            for mode,pred in [("raw",iv[source]*mult),("scaled",iv[source]*anchor/prev[k])]:
                units.append(dict(source=source,proxy=k,asset=asset,mode=mode,median_multiple=(pred/anchor).median(),
                    median_forecast=pred.median(),median_trailing=anchor.median()))
                for n,f in labels.items():
                    target=f[asset]
                    actual_err=np.log(target/anchor)
                    err=np.log(target/pred)
                    for yr,v in [("all",err),*err.groupby(err.index.year)]:
                        i=v.index
                        b=actual_err.loc[i]
                        row=dict(asset=asset,source=source,mode=mode,days=n,period=yr,observations=len(i),
                            base=b.pow(2).mean(),loss=v.pow(2).mean(),gain=1-v.pow(2).sum()/b.pow(2).sum(),
                            mae=1-v.abs().sum()/b.abs().sum(),log_bias=-v.mean())
                        if yr=="all":
                            sums=np.convolve(b*b-v*v,np.ones(42),"valid")
                            j=np.argmax(np.maximum.accumulate(sums[:-42])+sums[42:])+42
                            t=np.argmax(sums[:j-41])
                            keep=np.ones(len(v),bool)
                            keep[np.r_[j:j+42,t:t+42]]=False
                            ph=[1-v.iloc[q::21].pow(2).sum()/b.iloc[q::21].pow(2).sum() for q in range(21)]
                            row.update(drop=1-v[keep].pow(2).sum()/b[keep].pow(2).sum(),
                                start1=str(i[t].date()),start2=str(i[j].date()),phase_positive=sum(x>0 for x in ph),
                                phase_min=min(ph),phase_max=max(ph))
                        scores.append(row)
    return pd.DataFrame(units),pd.DataFrame(scores),pd.DataFrame(directions)
if __name__=="__main__":
    for n in [390,391,392]:Path(f"r{n}").mkdir(exist_ok=True)
    a,b,c=run()
    write(a,"r390/units.csv")
    write(b,"r391/relative.csv")
    write(c,"r392/direction.csv")
    print(b[b.asset.eq("SOXS")&b.period.eq("all")][["days","source","mode","gain","mae","drop","phase_positive"]].round(4).to_string(index=False))
    print(c[c.period.eq("all")].round(5).to_string(index=False))
