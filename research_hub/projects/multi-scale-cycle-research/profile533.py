"""CREDIT-RELEASE 1.1. Audit calendar advantage and compare event paths."""
from credit527 import archive,inputs,confirm,opportunity,bands,market,pd,np,out,table
from long436 import assets
def episode(x,era,source,bound=.1):
    states,events=confirm(x,{**bands,"C":bound})
    ev=opportunity(x,states,events,"C-","I+")
    checks=[]
    for r in ev:
        if not r["at_risk"]:continue
        t=r["origin"]
        j=r["first"]
        lag=(j-t).n if j else np.nan
        checks.append(dict(era=era,industrial=source,bound=bound,origin=t,confirmed=j,delay=lag,
            event=int(j is not None),end_after=int(lag>=4),window_after=int(lag>=6),
            first_end=j-3 if j else None,prior=r["prior"],control_n=r["n_control"]))
    return checks
def clock(early,late):
    ipt,_=table("ipt")
    cross=late.copy()
    cross["I"]=ipt.recent.shift()
    records=[]
    for era,f,k in [("early",early,"IPT"),("modern",late,"MD"),("modern",cross,"IPT")]:
        for eps in [0,.05,.1,.25]:
            v=episode(f,era,k,eps)
            records+=v
    all=pd.DataFrame(records)
    z=all[(all.bound==.1)&((all.era=="early")|(all.industrial=="MD"))].copy()
    out(z,"r528/clock.csv")
    out(all.groupby(["era","industrial","bound"]).agg(n=("origin","size"),hits=("event","sum"),
        newer=("end_after","sum"),future=("window_after","sum"),prior=("prior","mean")).reset_index(),"r529/bands.csv")
    series=[]
    for r in z.itertuples():
        k=early if r.era=="early" else late
        t=r.origin
        prior=k.I[t]
        vals=list(k.I.loc[t+1:t+2])
        series.append(dict(origin=t,era=r.era,known_growth=prior,hidden_first=vals[0],hidden_second=vals[1],
                  known_positive=prior>0,any_positive=max(vals)>0,at_economic_origin=vals[1]>0,confirmed=r.event))
    out(pd.DataFrame(series),"r530/visibility.csv")
    return z
def results():
    a=assets()[["market","Chips","Banks","Gold"]]
    z=100*a.rolling(3).sum()
    z["market_rms"]=market().market_rms.shift(3)
    return z
def compare(x,era,returns,clock):
    states,events=confirm(x,bands)
    z=returns.reindex(x.index)
    full=100*assets().market
    trend=full.rolling(3).sum().shift(1).reindex(x.index)
    risk=full.rolling(12).std(ddof=0).shift(1).reindex(x.index)
    high=risk>risk.expanding(min_periods=12).median().shift(1)
    s=states["C"]
    periods=[];matched=[];joint=[]
    for label in ["C-","C+"]:
        for i in events[label]:
            if i<5 or i+6>=len(x):continue
            t=x.index[i]
            before,latest,next3,after=[z.iloc[j] for j in [i-3,i,i+3,i+6]]
            for k in z:
                periods.append(dict(origin=t,era=era,source=label,asset=k,previous=before[k],through=latest[k],
                               future=next3[k],subsequent=after[k]))
            if label=="C-":
                if i>=12:
                    controls=[j for j in range(12,i-5) if s[j-1]==s[j]==1 and
                        np.sign(trend.iloc[j])==np.sign(trend.iloc[i]) and high.iloc[j]==high.iloc[i]]
                    for k in z:
                        ref=z[k].iloc[np.array(controls,dtype=int)+3].dropna()
                        matched.append(dict(origin=t,era=era,asset=k,n=len(ref),trend=trend.iloc[i],high=bool(high.iloc[i]),
                             y=next3[k],matched=ref.mean() if len(ref)>=6 else None))
                a=clock[(clock.origin==t)&(clock.era==era)]
                joint.append(dict(origin=t,era=era,weak=safe(states["I"][i]),lag=a.delay.iloc[0] if len(a) else None,
                    industrial=x.I.iloc[i+5],market=next3.market,Chips=next3.Chips,risk=next3.market_rms))
    return periods,matched,joint
def safe(v):return "weak" if v<0 else "positive" if v>0 else "missing"
def main():
    early,_=archive()
    late=inputs()
    clockdata=clock(early,late)
    r=results()
    result=[compare(x,label,r,clockdata) for x,label in [(early,"early"),(late,"modern")]]
    for i,path in enumerate(["r531/paths.csv","r532/controls.csv","r533/joint.csv"]):
        z=pd.DataFrame(result[0][i]+result[1][i])
        out(z,path)
    a=pd.read_csv("r531/paths.csv")
    summary=a.groupby(["era","source","asset"])[["previous","through","future","subsequent"]].mean().reset_index()
    out(summary,"r531/averages.csv")
    print(summary[summary.source=="C-"].round(2).to_string(index=False))
if __name__=="__main__":main()
