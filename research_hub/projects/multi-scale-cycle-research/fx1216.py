"""POLICY-AREAS 1.0. Reference prices are measurements, not executable rates."""
from policy1211 import start,last,pd,np,out,actions,official,zipfile,json,hashlib,Path
from get1215 import url,path
from predict956 import nonoverlap
from update import put
from windows953 import main
from itertools import combinations
def rates():
    assert hashlib.sha256(path.read_bytes()).hexdigest()=="956a414648d49a8728a43213c07bf9ffdd4d7cd5774ee0186166f6a7e4a729ae"
    with zipfile.ZipFile(path) as z:
        with z.open("eurofxref-hist.csv") as src:
            a=pd.read_csv(src,usecols=["Date","USD","GBP"],parse_dates=["Date"],index_col="Date").sort_index()
    assert a.index.is_unique and (a>0).all().all() and a.notna().all().all() and a.index[-1]==pd.Timestamp("2026-12-15")
    x=100*np.log(a)
    v=pd.DataFrame(dict(EURUSD=x.USD,GBPUSD=x.USD-x.GBP,EURGBP=x.GBP))
    assert abs(v.EURUSD-v.EURGBP-v.GBPUSD).max()<1e-8
    return v
def impulses(a):
    m=a.pivot(index="effective",columns="zone",values="delta").fillna(0)
    m=m.loc[start:last]
    for symbol,k,j in [("EURUSD","XM","US"),("GBPUSD","GB","US"),("EURGBP","XM","GB")]:
        v=m[(m[k]!=0)|(m[j]!=0)]
        for day,e in v.iterrows():
            yield dict(asset=symbol,day=day,own=e[k],other=e[j],delta=round(e[k]-e[j],6),side=int(np.sign(round(e[k]-e[j],6))))
def run():
    x=rates();a=actions(official())
    events=pd.DataFrame(impulses(a)).sort_values(["asset","day"])
    out(events,"r1215/updates.csv")
    put("r1215/inputs.json",dict(url=url,sha256=hashlib.sha256(path.read_bytes()).hexdigest(),days=len(x),
                     first=str(x.index[0].date()),end=str(x.index[-1].date())))
    rows=[]
    for symbol,g in events.groupby("asset"):
        p=x[symbol]
        last_side=0;episode=0
        for e in g.itertuples():
            if e.side and e.side!=last_side:episode+=1;last_side=e.side
            first=p.index.searchsorted(e.day,side="right")
            prior=p.index.searchsorted(e.day,side="left")-1
            assert prior>=21 and first<len(p)
            info=dict(asset=symbol,day=e.day,episode=episode,side=e.side,delta=e.delta,origin=p.index[first],
                     before=p.iloc[prior]-p.iloc[prior-21],arrival=p.iloc[first]-p.iloc[prior])
            for h in main:
                if first+h>=len(p):continue
                y=p.iloc[first+h]-p.iloc[first]
                rows.append(dict(**info,h=h,end=p.index[first+h],change=y,signed=y*e.side))
    v=pd.DataFrame(rows)
    out(v,"r1215/paths.csv")
    result=[]
    for (asset,h),g in v[v.side!=0].groupby(["asset","h"]):
        g=g.sort_values("origin")
        group=g.groupby("episode").signed.sum()
        trim=g[~g.episode.isin(group.abs().nlargest(2).index)]
        mask=nonoverlap(g)
        result.append(dict(asset=asset,h=h,n=len(g),independent=mask.sum(),episodes=g.episode.nunique(),
                 positive=sum(g.side>0),negative=sum(g.side<0),before=(g.before*g.side).mean(),arrival=(g.arrival*g.side).mean(),
                 avg=g.signed.mean(),median=g.signed.median(),hit=(g.signed>0).mean(),trim=trim.signed.mean(),
                 separate=g[mask].signed.mean(),unique_dates=g.origin.nunique()))
    d=pd.DataFrame(result);out(d,"r1216/support.csv")
    print(d[d.h.isin([21,252])].round(3).to_string(index=False))
if __name__=="__main__":run()
