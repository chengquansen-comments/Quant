"""IP-THRESHOLD-PREVIEW 1.0. Inputs locked to the past. No network, forecast refresh or execution."""
from get1104 import pd,file,url,root,sha256,Path
from get1100 import file as original
from books1034 import read,out,np
from getspf426 import root as archive
from update import put
import json
def numbers(path,t):
    a=pd.read_csv(path,index_col=0,parse_dates=True)
    assert a.columns.tolist()==["INDPRO_"+t.replace("-","")]
    x=a.iloc[:,0].dropna()
    assert x.index.max()<pd.Timestamp(t) and x.index.is_unique
    x.index=x.index.to_period("M")
    return x
def firsts():
    d=pd.read_csv("r1100/registry.csv")
    days=pd.read_csv("g17dates1060.csv",index_col=0).actual
    f="ipt_first_second_third.xlsx"
    assert sha256((archive/f).read_bytes()).hexdigest()==json.loads(Path("r485/inputs.json").read_text())["ipt"]["first_sha"]
    b=read(f,"DATA",skiprows=4)
    b.index=pd.PeriodIndex(b.Date.str.replace(":","-"),freq="M")
    rows=[]
    for u,r in b[b.index>=pd.Period("2011-12")].iterrows():
        stamp=days[str(u+1)]
        if pd.isna(r.First) or pd.isna(stamp) or "|" in stamp:continue
        if stamp<"2017-01-01":
            change=float(100*np.log1p(r.First/100)/12);method="published_growth"
        else:
            z=d[d.day==stamp].iloc[0]
            assert sha256(original(stamp).read_bytes()).hexdigest()==z.sha256
            v=numbers(original(stamp),stamp)
            assert v.index.max()==u
            change=float(100*np.log(v[u]/v[u-1]));method="daily_vintage"
        rows.append(dict(month=str(u),issued=stamp,rate=change,source=method))
    x=pd.DataFrame(rows)
    assert x.month.is_unique and x.issued.is_monotonic_increasing
    return x
def point(v,pool):
    last=v.index.max()
    cut=v[last-2]
    gate=100*np.log(cut/v[last])
    h=pool.iloc[-60:]
    assert len(h)==60
    med=h.rate.iloc[-12:].median()
    down=h.rate.lt(gate)
    return dict(prior=str(last),level=float(v[last]),barrier=float(cut),threshold_log=float(gate),
        threshold_pct=float(100*np.expm1(gate/100)),zero=int(gate>0),median12=float(med),median_call=int(med<gate),
        history_start=h.month.iloc[0],history_end=h.month.iloc[-1],below=int(down.sum()),frequency=float(down.mean()))
def run():
    earlier=firsts()
    out(earlier,"r1103/releases.csv")
    date="2026-12-13"
    v=numbers(file(date),date)
    orig="2026-11-17"
    old=numbers(original(orig),orig)
    assert v.index[-1]==old.index[-1]==pd.Period("2026-10")
    x=point(v,earlier);a=point(old,earlier)
    other=pd.read_csv("r1099/latest.csv").query("k=='I'").iloc[0]
    assert abs(x["barrier"]-other.threshold)<1e-7
    prev=pd.read_csv("r1100/comparison.csv").query("status=='ok'")
    ref=float((prev.exact<0).mean())
    put("r1103/preview.json",dict(version="IP-THRESHOLD-PREVIEW 1.0",status="UNSCORED",publication="2026-12-16",
             target="2026-11 three-month industrial growth strictly negative in its published edition",asof=date,url=url(date),
             sha256=sha256(file(date).read_bytes()).hexdigest(),pre=x,last_report=a,history_n=len(prev),
             historical_frequency=ref,constant=.5,trade=False))
    print(x,a,ref)
if __name__=="__main__":run()
