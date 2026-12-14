from extend56 import original,crosscheck,assets,run,pd,np,Path,prices,panel,ridge,C,HAR,write
from quantile45 import bound,loss

def predict(k,a):
    v=pd.concat([original(k),a[a.asset==k].set_index("day")[["high","low","close"]].loc["2026-10-22":]])
    assert v.index.equals(pd.date_range(v.index.min(),v.index.max()))
    prices[k]=v.close
    r=np.log(np.log(v.high/v.low))
    t=panel(k,r)[0][["t","dd","v","down","ew"]]
    t=t.assign(today=r,mean7=r.rolling(7).mean(),mean30=r.rolling(30).mean(),
        end=v.index.to_series().shift(-1),y=r.shift(-1)).dropna()
    t["weekend"]=t.end.dt.dayofweek.ge(5).astype(float)
    d=pd.get_dummies(t.end.dt.dayofweek,prefix="d",dtype=float)
    t=t.join(d)
    stage=30 if k in ("BTCUSDT","ETHUSDT") else 33
    earlier=[]
    scores=[]
    for q,g in t.groupby(t.index.to_period("Q")):
        tr=t[t.end<q.start_time]
        if len(tr)<500:
            continue
        z=g[["y","end","weekend"]].copy()
        for model,cols in [("C",C),("HAR",HAR)]:
            z[model]=ridge(tr,g,cols+([] if stage==30 else ["weekend"]))
            z[model+"x"]=ridge(tr,g,cols+(["weekend"] if stage==30 else d.columns.tolist()))
        if q.year>=2024:
            past=pd.concat(earlier)
            past=past[past.end<q.start_time]
            assert len(past)>=365 and past.end.max()<q.start_time
            z=z.assign(last_train_end=tr.end.max(),last_error=past.end.max(),n_errors=len(past))
            for name in ("C","Cx","HAR","HARx"):
                z[name+"90"]=z[name]+bound(past.y-past[name])
            scores.append(z.copy())
        earlier.append(z)
    z=pd.concat(scores)
    assert len(z)==1076
    for era in [stage,56]:
        ref=pd.read_csv(f".local/r{era}-{k}.csv",index_col="day",parse_dates=["day"])
        assert np.allclose(z.loc[ref.index,"y"],ref.y,rtol=0,atol=1e-12)
        for model,b,x in [("C","X","full"),("HAR","Hplus","Hfull")]:
            c1,c2=(model,b) if stage==30 else (b,x)
            assert np.allclose(z.loc[ref.index,[model,model+"x"]],ref[[c1,c2]],rtol=0,atol=1e-10)
    return z

def stats(k,z):
    rows=[]
    scores=[]
    for period,frame in [("base",z.iloc[:1024]),("late",z.iloc[1024:]),*z.iloc[:1024].groupby(z.index[:1024].year)]:
        for model in ("C","HAR"):
            x=model+"x"
            for state,g in [("all",frame),("weekend",frame[frame.weekend==1]),("weekday",frame[frame.weekend==0])]:
                y=g.y
                upper=y>g[model+"90"]
                for label,mask in [("above",upper),("other",~upper)]:
                    h=g[mask]
                    a=(h.y-h[model]).pow(2)
                    b=(h.y-h[x]).pow(2)
                    rows.append(dict(asset=k,model=model,period=period,state=state,tail=label,n=len(h),
                        original=a.mean(),candidate=b.mean(),skill=1-b.sum()/a.sum() if len(h) else None,
                        bias=(h.y-h[x]).mean(),contribution=(a-b).sum()/len(g)))
                a=loss(y-g[model+"90"]).mean()
                b=loss(y-g[x+"90"]).mean()
                scores.append(dict(asset=k,model=model,period=period,state=state,n=len(g),
                    original=a,candidate=b,skill=1-b/a,original_exceed=upper.mean(),
                    candidate_exceed=(y>g[x+"90"]).mean()))
    return rows,scores
if __name__=="__main__":
    for tag in ("r162","r163"):
        Path(tag).mkdir(exist_ok=True)
    a=crosscheck(run())
    rows=[]
    scores=[]
    for k in assets:
        z=predict(k,a)
        z.to_csv(f".local/r163-{k}.csv",lineterminator="\n")
        b,c=stats(k,z)
        rows+=b
        scores+=c
    x,y=pd.DataFrame(rows),pd.DataFrame(scores)
    write(x,"r162/slices.csv")
    write(y,"r163/pinball.csv")
    print(x.query("state=='all' and model=='C' and tail=='above' and period in ['base','late']")[["asset","period","n","skill","bias"]].to_string(index=False))
    print(y.query("state=='all' and model=='C' and period in ['base','late']")[["asset","period","skill","original_exceed","candidate_exceed"]].to_string(index=False))
