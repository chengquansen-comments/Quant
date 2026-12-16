"""Check the archived press dates or skip unverified issues. Never date a report using the URL."""
from get1516 import root,pd,out,check,Path
def run():
    x=pd.read_csv("r1516/notices.csv")
    directory=pd.read_csv("r1486/calendar.csv")
    assert sorted(x.period)==sorted(directory[directory.grade=="quarter_only"].period)
    for r in x[x.state=="ok"].itertuples():
        p=root/r.url.rsplit("/",1)[1]
        j=check(p,r.period)
        assert str(j["day"])==r.day and j["sha256"]==r.sha256
    a=directory.merge(x[["period","state","day","url"]],on="period",how="left")
    a["resolved"]=a.known.fillna(a.day)
    a["gap"]=(pd.to_datetime(a.resolved)-pd.to_datetime(a.listed)).dt.days
    assert a.resolved.dropna().is_monotonic_increasing and a.resolved.dropna().is_unique
    out(a,"r1516/dates.csv")
    print(a.resolved.count(),a.gap.max())
if __name__=="__main__":run()
