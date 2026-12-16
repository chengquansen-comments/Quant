"""PRICE-FIRST-WATCH 1.0. Federal Reserve Bank of Cleveland, inflation nowcasting, derived statistics, CC BY 4.0."""
from now367 import pointdates
from macro1055 import pd,np,out,Path,history,hashlib,json
from update import read
stages=["release","week","month","eve"]
def run():
    p=Path(".local/month367.json")
    assert hashlib.sha256(p.read_bytes()).hexdigest()==read("r367/input.json")["sha256"]
    charts={pd.Period(x["chart"]["subcaption"],freq="M"):x for x in read(p)}
    verified=pd.read_csv("r846/clock.csv",index_col="t",parse_dates=["day"])
    verified=verified[verified.matched]
    observations=pd.read_csv("r1091/origins.csv",parse_dates=["origin"]).set_index(["axis","period"])
    latest=pd.read_csv("r1098/readings.csv").query("kind=='release'").set_index(["k","end"])
    rows=[];notes=[]
    for k,src,field,key in [("P","pcpi","c","headline"),("K","pcpix","b","core")]:
        x=history(src);now=x.columns
        change=pd.Series({t-1:x.at[t-1,t]-x.at[t-2,t] for t in now})
        for u,r in verified.iterrows():
            t=pd.Period(u);last=t-1
            info=dict(axis=k,month=t,issued=r.day)
            prev=(k,str(last))
            if prev not in observations.index:
                notes.append(dict(**info,reason="no_prior"));continue
            prior=observations.loc[prev]
            received=prior.origin
            if received.to_period("M")!=t or r.day.to_period("M")!=t+1:
                notes.append(dict(**info,reason="irregular"));continue
            a=x[t]
            b=x[t+1]
            cut=2*a[last-2]-a[last-5]-a[last]
            if not b.loc[t-6:t].notna().all():
                notes.append(dict(**info,reason="new_missing"));continue
            assert abs(cut-prior.cut)<1.e-8
            target=b[t]-b[t-1]
            realized=b[t]-2*b[t-3]+b[t-6]
            assert prior.phase in [-1,1]
            flip=int(realized*prior.phase<0)
            known=change.loc[:last].dropna().tail(60)
            if len(known)<60:
                notes.append(dict(**info,reason="warmup"));continue
            mechanical=float(((known-cut)*prior.phase<0).mean())
            controls=dict(current=received,phase=prior.phase,watch=bool(prior.watch),cut=cut,
               avg3=known.tail(3).mean(),avg12=known.tail(12).mean(),median=known.tail(12).median(),
               frequency=mechanical,actual=target,realized=realized,y=flip,
               confirmed_next=None)
            if (k,str(t+1)) in observations.index:
                nxt=observations.loc[(k,str(t+1))]
                if flip and not prior.watch:controls["confirmed_next"]=int(nxt.phase!=prior.phase)
            elif flip and not prior.watch and (k,str(t+1)) in latest.index:
                after=latest.loc[(k,str(t+1))]
                assert pd.Timestamp(after.day)>r.day and after.side==int(np.sign(after.reading))
                controls["confirmed_next"]=int(after.side!=prior.phase)
            z,_=pointdates(charts[t],t)
            calc=z[field].dropna()
            for stage,end in zip(stages,[received,received+pd.Timedelta(days=7),t.end_time.normalize(),r.day-pd.Timedelta(days=1)]):
                for delay in [0,1]:
                    date=end-pd.Timedelta(days=delay)
                    window=calc.loc[date-pd.Timedelta(days=6):date]
                    if window.empty or end>=r.day:
                        notes.append(dict(**info,reason="no_index",stage=stage,delay=delay));continue
                    point=window.index[-1]
                    assert point<=date and point<r.day and end>=received
                    estimate=100*np.log1p(window.iloc[-1]/100)
                    if delay==0 and stage in ["month","eve"]:
                        ref=r[key+("_end" if stage=="month" else "_late")]
                        assert abs(estimate-ref)<1e-8
                    rows.append(dict(**info,**controls,stage=stage,delay=delay,origin=end,point=point,lead=(r.day-end).days,
                         estimate=estimate,call=int((estimate-cut)*prior.phase<0),
                         flat=int(-cut*prior.phase<0),carry=int((controls["median"]-cut)*prior.phase<0)))
    d=pd.DataFrame(rows)
    out(pd.DataFrame(notes),"r1285/missing.csv")
    out(d,"r1286/windows.csv")
    out(d.groupby(["axis","stage","delay","watch"]).agg(n=("month","size"),min_days=("lead","min"),median=("lead","median"),
          max_days=("lead","max"),reversals=("y","sum"),correct=("y",lambda y:y.eq(d.loc[y.index,"call"]).sum())).reset_index(),"r1286/clock.csv")
    print(len(d),len(notes))
if __name__=="__main__":run()
