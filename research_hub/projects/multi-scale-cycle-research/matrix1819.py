"""Audit complete historical CFNAI columns and disallow position-based matches."""
from vintages1819 import pd,np,out,Path
def numeric():
    d=pd.read_csv("r1818/dates.csv",parse_dates=["release_date","as_of_date"])
    heads=pd.read_csv("r1819/columns.csv")
    a=pd.read_csv("r1819/lags.csv.gz")
    for col in d.columns:
        if col not in ["file","position"]:assert d.groupby("period")[col].nunique().max()<=1
    stamp=d.drop_duplicates("period",keep="first").set_index("period")
    h=heads[heads.axis.eq("total")].copy()
    assert h.matches.all() and h.period.is_unique
    double=h.merge(d[["file","position","period","release_date"]],on=["file","position"],suffixes=("","_by_row"),validate="one_to_one")
    double["different"]=double.period.ne(double.period_by_row)
    double["lookahead"]=pd.PeriodIndex(double.period,freq="M").end_time.normalize()>=double.release_date
    out(double,"r1819/rowalignment.csv")
    t=a[a.axis.eq("total")].pivot(index="period",columns="lag",values="value").add_prefix("v")
    b=a[a.lag.eq(0)]
    duplicate=b.duplicated(["period","axis"],keep=False)
    w=b[~duplicate].pivot(index="period",columns="axis",values="value")
    x=t.join(w).join(stamp)
    five=["total","ma3","work","production","orders","demand"]
    incomplete=heads[heads.axis.isin(five)&~heads.matches]
    bad=set(incomplete.period.dropna())
    bad.update(incomplete.merge(h,on=["file","position"],suffixes=("","_official")).period_official)
    x["bad_header"]=x.index.isin(bad)
    x["addition_gap"]=x.total-x[["production","orders","work","demand"]].sum(axis=1,min_count=4)
    x["mean_gap"]=x.ma3-(x.v0+x.v1+x.v2)/3
    x["ok_date"]=x.release_date.notna()&x.as_of_date.le(x.release_date)&(x.release_date>pd.PeriodIndex(x.index,freq="M").end_time.normalize())
    x["ok_index"]=x.ok_date&x.mean_gap.abs().le(.000101)
    x["ok_parts"]=x.ok_index&~x.bad_header&x.addition_gap.abs().le(.00500001)
    x["precise"]=x.ok_parts&x.addition_gap.abs().le(.00050001)
    out(x.reset_index(),"r1819/vintages.csv")
    print(double.groupby("file")[["different","lookahead"]].sum(),len(x))
    print(x[["bad_header","ok_date","ok_index","ok_parts","precise"]].sum())
    print(x[~x.ok_index][["release_date","as_of_date","mean_gap"]].to_string())
if __name__=="__main__":numeric()
