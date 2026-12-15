from now367 import pd,read,Path,write,prices
def stamp(p,t):
    if "/" not in t:return pd.NaT
    m,d=map(int,t.split("/"))
    year=p.year+int(m<p.month-6)-int(m>p.month+6)
    return pd.Timestamp(year,m,d)
def inspect():
    a={pd.Period(t["chart"]["subcaption"],freq="M"):t for t in read(".local/month367.json")}
    rows=[]
    dates=prices["SOXX"].index
    for v in pd.read_csv("r367/clocks.csv",parse_dates=["release","now"]).itertuples():
        p=pd.Period(v.period,"M")
        y=a[p]
        labels=[t["label"] for t in y["categories"][0]["category"]]
        filtered=[s for s in labels if "/" in s]
        s=next(m for m in y["dataset"] if m["seriesname"]=="Actual CPI Inflation")
        indices=[i for i,w in enumerate(s["data"]) if w["value"]]
        assert len(indices)==1
        j=indices[0]
        row_date=stamp(p,s["data"][j]["tooltext"].split("{br}")[1])
        axis=stamp(p,labels[j])
        assert row_date==v.release and stamp(p,filtered[j])==v.release
        q=next(m for m in y["dataset"] if m["seriesname"]=="CPI Inflation")
        cutoff=dates[dates.searchsorted(v.release)-1]
        pairs=[(stamp(p,labels[i]),stamp(p,u["tooltext"].split("{br}")[1])) for i,u in enumerate(q["data"]) if u["value"]]
        assert all(stamp(p,filtered[i])==stamp(p,u["tooltext"].split("{br}")[1]) for i,u in enumerate(q["data"]) if u["value"])
        earlier=sorted([b for a,b in pairs if a<=cutoff])
        rows.append(dict(month=v.period,status=v.status,actual_date=row_date.date(),axis_position=axis.date(),
            days_early=(row_date-axis).days,axis_would_show_actual=axis<=cutoff,
            values=len(pairs),markers=sum(pd.isna(a) for a,b in pairs),shifted=sum(pd.notna(a) and a!=b for a,b in pairs),late_features=sum(b>cutoff for b in earlier),
            recorded_last=earlier[-1].date() if earlier else None))
    return pd.DataFrame(rows)
if __name__=="__main__":
    b=inspect()
    write(b,"r370/axis.csv")
    print(b.days_early.value_counts(),b[["axis_would_show_actual","values","shifted","late_features"]].sum())
