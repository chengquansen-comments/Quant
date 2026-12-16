"""POLICY-CLOCK-BRIDGE 1.0. Never force a wide monetary event to equal the sum of two short windows."""
from curve1455 import schedule,pd,Path,hashlib,out
from turn422 import np
from update import read
import openpyxl as xl
rates=["DGS5","DFII5","P5","DGS10","DFII10","P10","curve","Rcurve","Pcurve"]
def load():
    f=Path(".local/USMPD289.xlsx")
    assert hashlib.sha256(f.read_bytes()).hexdigest()==read("r289/input.json")["sha256"]
    w=xl.load_workbook(f,data_only=True,read_only=True)
    events=schedule().meeting
    def table(name):
        rows=w[name].values
        header=next(rows)
        a=pd.DataFrame(rows,columns=header).set_index("Date")
        a=a.loc[a.index.isin(events)]
        assert a.index.is_unique
        b=pd.DataFrame(index=a.index)
        for k,n in [("DGS5","UST5Y"),("DGS10","UST10Y"),("DFII5","TIPS5Y"),("DFII10","TIPS10Y"),("two","UST2Y"),("MP1","MP1")]:
            b[k]=a[n]*100
        b["P5"]=b.DGS5-b.DFII5;b["P10"]=b.DGS10-b.DFII10
        b["curve"]=b.DGS10-b.DGS5;b["Rcurve"]=b.DFII10-b.DFII5;b["Pcurve"]=b.P10-b.P5
        assert b[rates].notna().all().all()
        b["time"]=a.date_time
        return b
    s=table("Statements");r=table("Press Conferences");e=table("Monetary Events")
    assert len(s)==len(e)==len(events) and s.index.equals(e.index)
    actions=pd.read_csv("r690/actions.csv",index_col="date",parse_dates=True)
    p=pd.DataFrame(index=e.index)
    p["statement"]=s.time;p["conference"]=r.time
    p["gap"]=(p.conference-p.statement).dt.total_seconds()/60-30
    p["press"]=p.conference.notna();p["target"]=actions.delta.reindex(p.index,fill_value=0)*100
    p["two"]=e.two;p["MP1"]=e.MP1
    rows=[]
    for k in rates:
        a=p.copy()
        a["item"]=k
        for name,z in [("opening",s),("press_move",r),("whole",e)]:a[name]=z[k]
        a["residual"]=a.whole-a.opening-a.press_move.fillna(0)
        assert a.loc[~a.press,"residual"].abs().max()<1e-8
        rows.append(a.rename_axis("meeting").reset_index())
    return pd.concat(rows,ignore_index=True)
def sign(x):return np.sign(x.mask(x.abs()<=1e-9,0))
def compare(g,left,right):
    a=g.dropna(subset=[left,right])
    x=sign(a[left]);y=sign(a[right])
    return dict(n=len(a),same=(x*y>0).sum(),opposed=(x*y<0).sum(),either_zero=(x*y==0).sum(),
         left_zero=x.eq(0).sum(),right_zero=y.eq(0).sum(),
         abs_total=a[right].abs().sum(),max_share=a[right].abs().max()/a[right].abs().sum() if a[right].abs().sum() else None,
         median_difference=(a[right]-a[left]).abs().median() if len(a) else None)
def run():
    a=load()
    out(a,"r1473/phases.csv")
    rows=[];other=[]
    for k,f in a.groupby("item"):
        v=f[f.press]
        for name,d in [("all",v),("before2020",v[v.meeting.dt.year<2020]),("since2020",v[v.meeting.dt.year>=2020]),
            ("touch",v[v.gap==0]),("apart",v[v.gap>0])]:
            for y in ["press_move","whole"]:
                rows.append(dict(item=k,period=name,later=y,**compare(d,"opening",y),
                   gap_count=d.gap.ne(0).sum(),max_residual=d.residual.abs().max()))
        for name,u in [("all",f),("unchanged",f[f.target==0]),("action",f[f.target!=0])]:
            for x in ["target","MP1","two"]:
                other.append(dict(item=k,condition=name,short=x,**compare(u,x,"whole")))
    out(pd.DataFrame(rows),"r1474/flips.csv")
    out(pd.DataFrame(other),"r1475/short.csv")
if __name__=="__main__":run()
