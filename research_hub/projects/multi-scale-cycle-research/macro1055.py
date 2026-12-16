"""EMPLOYMENT-TO-REAL 1.0. Labels by release month, not observation-month substitution."""
from yoy490 import pd,np,Path,root,hashlib,out,json
from books1034 import read
terms=[-1,0,1,3,6,12]
def history(k):
    rec=json.loads(Path("r485/inputs.json").read_text())[k]
    f=rec["source"]
    assert hashlib.sha256((root/f).read_bytes()).hexdigest()==rec["sha256"]
    b=read(f,0,index_col=0)
    a=pd.period_range(rec["start"],rec["last"],freq="M")
    assert list(b.columns)==[f"{k.upper()}{t.year%100:02}M{t.month}" for t in a]
    b.columns=a;b.index=pd.PeriodIndex(b.index.str.replace(":","-"),freq="M")
    assert all(b[v].last_valid_index()<v for v in a)
    return np.log(b.apply(pd.to_numeric,errors="coerce"))*100
def move(d,v,j,h):
    if v not in d:return np.nan
    a=d[v].reindex(pd.period_range(j-h,j,freq="M"))
    if a.isna().any():return np.nan
    assert j<v
    return a.iloc[-1]-a.iloc[0]
def run():
    z=pd.read_csv("r1036/events.csv",parse_dates=["day"])
    z["dispersion"]=z["first"].where(z.valid&z.normal).shift(1).rolling(3).std(ddof=0)
    z=z[z.ok].copy()
    assert z.dispersion.notna().all()
    x=[];y=[]
    for k in ["ipt","pcpi","pcpix"]:
        d=history(k)
        for r in z.itertuples():
            t=r.day.to_period("M")
            assert pd.Period(r.period)==t-1
            if t-1 not in d:continue
            base=dict(asset=k,origin=t,day=r.day,control=t-1,end_input=t-2,period=r.period,lag1=move(d,t-1,t-2,1),
               lag3=move(d,t-1,t-2,3),prior=move(d,t-1,t-5,3),last=r.last,center=r.center,dispersion=r.dispersion,
               v1=r.v1,v2=r.v2,side=r.side)
            x.append(dict(**base,recheck=move(d,t,t-2,1)))
            for h in terms:
                length=max(1,h)
                end=t+h;v=end+1
                ready=v+1
                usable=ready<=pd.Period("2026-11",freq="M")
                value=move(d,v,end,length) if usable else np.nan
                y.append(dict(**base,h=h,length=length,start=end-length+1,end=end,edition=v,
                           mature=ready,late=not usable,y=value,hold=move(d,t-1,t-2,length)))
    f=pd.DataFrame(y)
    out(pd.DataFrame(x),"r1054/timing.csv")
    out(f,"r1055/labels.csv")
    out(f.groupby(["asset","h"]).agg(eligible=("day","size"),complete=("y","count"),hold=("hold","count"),
          too_recent=("late","sum")).reset_index(),"r1055/support.csv")
    print(len(f))
if __name__=="__main__":run()
