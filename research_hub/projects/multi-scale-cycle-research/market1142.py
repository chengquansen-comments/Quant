"""MARKET-TO-CYCLE 1.0. Conditional on the four reported states, test future first changes."""
from long978 import pd,np,prices,out,Path
from panel1129 import axes
lags=dict(I=2,P=2,M=0,C=7)
def labels(x):
    book=pd.read_csv("r1073/states.csv",parse_dates=["day","low","since"]).query("credit==2")
    support=[];hist=[]
    for k in axes:
        series=book[book.axis==k].set_index("day").sort_index()
        turns=series[series.turn]
        failures=series[~series.valid].index
        index=series.index.searchsorted(x.date,side="right")-1
        y=series.iloc[index].reset_index()
        assert y.valid.all() and (y.day<=x.date).all()
        assert (y.phase==x["phase"+k]).all()
        x["age_phase"+k]=np.log1p((x.date-y.since).dt.days)
        x["unconfirmed"+k]=(y.phase*y.sign<0).astype(int)
        x["read"+k]=y.value
        x["time"+k]=(x.date-y.day).dt.days
        for h in [1,3,6,12]:
            for t,day in enumerate(x.date):
                month=day.to_period("M")
                start=(month+1).start_time
                end=(month+h).end_time.normalize()
                maturity=(month+h+lags[k]).end_time.normalize()
                why="ok"
                if not y.initialized.iloc[t]:why="uninitialized"
                elif maturity>series.index.max():why="short"
                elif failures.searchsorted(maturity,side="right")>failures.searchsorted(day,side="right"):why="missing"
                p=turns.index.searchsorted(day,side="right")
                target=turns.index[p] if p<len(turns) else pd.NaT
                if why=="ok" and not pd.isna(target):
                    if turns.low.iloc[p]<=end:assert target<=maturity
                known=why=="ok" and pd.notna(target) and target<=maturity
                pos=known and start<=turns.low.iloc[p]<=end
                hist.append(dict(axis=k,h=h,origin=day,start=start,end=end,mature=maturity,why=why,first=target if known else None,
                       begins=turns.low.iloc[p] if known else None,turn=turns.phase.iloc[p] if known else None,
                       y=int(pos) if why=="ok" else None,watch=x["unconfirmed"+k].iloc[t]))
    z=pd.DataFrame(hist)
    out(z,"r1141/labels.csv")
    out(z.groupby(["axis","h","why"]).agg(n=("origin","size"),yes=("y","sum")).reset_index(),"r1141/support.csv")
    return x
def market():
    stock,rates=prices()
    s=stock[0]
    b=rates[0]
    curve=(b.DGS2-b.DGS10)/100
    change=-b.DGS2.diff(63)/100
    return s,pd.DataFrame(dict(slope=curve,short=change))
def run():
    x=labels(pd.read_csv("r1128/panel.csv",parse_dates=["date"]))
    equity,bond=market()
    s=equity[["Market","Banks_rel","Chips_rel"]].diff(63)
    s["rv"]=np.log(equity.Market.diff().pow(2).rolling(21).mean().pow(.5))
    tables=[]
    for label,lag in [("slow",93),("fast",1)]:
        z=x.copy();z["regime"]=label
        for name,a in [("stock",s),("bond",bond)]:
            last=a.index.searchsorted(x.date-pd.Timedelta(days=lag),side="right")-1
            part=a.iloc[last].reset_index()
            assert (part.iloc[:,0]<x.date).all() and part.notna().all().all()
            z[name+"_day"]=part.iloc[:,0]
            for k in a.columns:z[k]=part[k]
        tables.append(z)
    out(pd.concat(tables,ignore_index=True),"r1142/inputs.csv")
if __name__=="__main__":run()
