"""EURO-POLICY-RELEASE 1.0. Link decision and effective dates without double counting releases."""
from policy1211 import pd,np,actions,official,out,Path,hashlib
from fx1216 import rates,main
from get1217 import path,url
from update import put
from predict956 import nonoverlap
def source():
    digest=hashlib.sha256(path.read_bytes()).hexdigest()
    assert digest=="f417fb861a305e3cbb871a7571c4899ba6bca003d9e087024d2f3f0744426cef"
    result={}
    for name,i in [("statement",1),("event",3)]:
        x=pd.read_excel(path,sheet_name=i)
        x.date=x.date.map(lambda t:pd.to_datetime(t,dayfirst=True) if isinstance(t,str) else pd.Timestamp(t))
        a=x.set_index("date")[["OIS_1M","OIS_1Y","EURUSD","EURGBP"]]
        assert a.notna().all().all() and a.index.is_monotonic_increasing and a.index.is_unique
        result[name]=a
    assert result["statement"].index.equals(result["event"].index)
    Path("r1217").mkdir(exist_ok=True)
    put("r1217/input.json",dict(file=path.name,url=url,sha256=digest,version="2025-11-04",
        citation="Altavilla, Brugnolini, Gurkaynak, Motto and Ragusa (2019), Measuring Euro Area Monetary Policy, Journal of Monetary Economics",
        revised_quote="2014-09-04",window_change="2022-07"))
    return result
def align(index):
    a=actions(official()).query("zone=='XM' and active")
    other=pd.read_csv("exceptions1217.csv",parse_dates=["effective","decision"]).set_index("effective")
    outrows=[]
    for e in a.itertuples():
        d=e.effective
        possible=index[(index>=d-pd.Timedelta(days=7))&(index<=d)]
        if d in other.index:
            event=other.at[d,"decision"];method="official"
            assert event in possible or event>index.max()
        else:
            assert len(possible)==1
            event=possible[0];method="unique"
        outrows.append(dict(effective=d,decision=event,method=method,choices=len(possible),lag=(d-event).days,
                       delta=e.delta,level=e.rate))
    x=pd.DataFrame(outrows)
    assert len(x)==59 and x.decision.nunique()==58
    out(x,"r1217/map.csv")
    return x
def paired(m,prices):
    records=[]
    for k in ["EURUSD","EURGBP"]:
        p=prices[k]
        for e in m.itertuples():
            i=p.index.searchsorted(e.decision,side="right");j=p.index.searchsorted(e.effective,side="right")
            assert j>=i
            for h in main:
                if j+h>=len(p):continue
                first=p.iloc[i+h]-p.iloc[i];last=p.iloc[j+h]-p.iloc[j]
                records.append(dict(asset=k,decision=e.decision,effective=e.effective,h=h,delta=e.delta,
                    i=p.index[i],j=p.index[j],bridge=p.iloc[j]-p.iloc[i],initial=first,deferred=last,
                    overlap=max(i+h-j,0),different=np.sign(first)!=np.sign(last),special=e.decision==pd.Timestamp("2008-10-08")))
    z=pd.DataFrame(records)
    out(z,"r1218/windows.csv")
    counts=[]
    for (asset,h),g in z.groupby(["asset","h"]):
        for label,a in [("all",g),("ordinary",g[~g.special])]:
            counts.append(dict(asset=asset,h=h,sample=label,n=len(a),decisions=a.decision.nunique(),
               flip=a.different.sum(),overlap=sum(a.overlap>0),initial=(a.initial*a.delta>0).sum(),deferred=(a.deferred*a.delta>0).sum()))
    out(pd.DataFrame(counts),"r1218/comparison.csv")
def run():
    x=source()
    m=align(x["event"].index)
    d=rates()
    paired(m,d)
    shift=m.groupby("decision").delta.sum()
    # Earliest events with 63 prior fixings. See the 1999 official releases in r1219/state.md.
    shift.loc[pd.Timestamp("1999-04-08")]=-.50
    shift.loc[pd.Timestamp("1999-11-04")]=.50
    out(pd.DataFrame(dict(day=x["event"].index,delta=shift.reindex(x["event"].index).fillna(0).values,
          changed_clock=x["event"].index>=pd.Timestamp("2022-07-01"))),"r1219/calendar.csv")
    rows=[]
    for k in ["EURUSD","EURGBP"]:
        p=d[k];v=p.to_numpy();r=np.diff(v)
        def rms(j,i):return float(np.sqrt(np.mean(r[j:i]**2)))
        for kind,f in x.items():
            for t,b in f.iterrows():
                pre=p.index.searchsorted(t,side="left")-1
                if pre<63:continue
                first=p.index.searchsorted(t,side="right")
                initial=dict(asset=k,period=str(t.date()),window=kind,v1=b.OIS_1M,v2=b.OIS_1Y,side=np.sign(b.OIS_1M),
                  currency=b[k],move=shift.get(t,0.),recent=v[pre]-v[pre-21],risk=rms(pre-21,pre),
                  short=v[pre]-v[pre-5],risk5=rms(pre-5,pre),medium=v[pre]-v[pre-63],risk63=rms(pre-63,pre))
                for mode,j in [("base",first),("delay",first+1)]:
                    for h in main:
                        stop=j+h
                        if stop>=len(p):continue
                        maturity=p.index[stop]+pd.Timedelta(days=3)
                        if maturity>=pd.Timestamp("2026-12-16"):continue
                        assert p.index[pre]<t<p.index[j]<p.index[stop]
                        rows.append(dict(**initial,mode=mode,origin=p.index[j],h=h,end=p.index[stop],
                             mature=maturity,y=v[stop]-v[j],rms=rms(j,stop)))
    z=pd.DataFrame(rows)
    assert z.notna().all().all() and (z[z.h>=5].rms>0).all()
    out(z,".local/ea1220.csv")
    out(z.groupby(["asset","window","mode","h"]).agg(n=("y","size"),negative=("side",lambda a:sum(a<0)),
         positive=("side",lambda a:sum(a>0)),first=("origin","min"),last=("origin","max")).reset_index(),"r1220/support.csv")
    print(len(z),m.lag.value_counts())
if __name__=="__main__":run()
