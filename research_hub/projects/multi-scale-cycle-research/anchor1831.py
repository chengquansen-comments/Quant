"""Document changes of date with evidence from embargoes and the release calendar."""
from announcements1830 import feed,root,pd,out,hashlib,pages,re
from support1827 import signals
from pathlib import Path
def audit():
    d=pages();out(d,"r1830/directory.csv")
    f=Path("r1831/sources.csv")
    m=pd.read_csv(f if f.exists() else feed/"calendar.csv")
    assert m.status.eq("ok").all()
    items=[]
    for job in m.itertuples():
        p=root/job.file
        assert hashlib.sha256(p.read_bytes()).hexdigest()==job.sha256
        s=p.read_text(encoding="utf8")
        year=int(job.url[-4:])
        pieces=re.split(r'>([A-Za-z]+ [A-Za-z]+ [0-9]+, 20[0-9]{2})<',s)
        for t,body in zip(pieces[1::2],pieces[2::2]):
            day=pd.Timestamp(t)
            items.append(dict(request=year,day=day,correct=year==day.year,updated="Updated" in body,
                central730="7:30 am" in body,prior=day<=pd.Timestamp("2026-12-15")))
    a=pd.DataFrame(items)
    out(a,"r1831/calendar.csv")
    if not f.exists():out(m,f)
    print(a[a.correct].groupby("request")[["updated","central730","prior"]].sum())
    good=a[a.correct&a.updated&a.central730&a.prior]
    claims=pd.read_csv("r1830/embargo.csv",parse_dates=["publication"])
    assert claims.pypdf_clock.all() and claims.pdfium_clock.all()
    q=signals()
    for k in ["total_date","as_of_date"]:q[k]=pd.to_datetime(q[k])
    q["pdf"]=q.total_date.isin(claims.publication)
    q["fred"]=q.total_date.isin(good.day)
    assert q.pdf.sum()==len(claims)
    assert (q.pdf|q.fred).loc[q.clock_dispute].all()
    q["public"]=q.day.where(~q.clock_dispute,q.total_date)
    assert q.as_of_date.le(q.public).all() and q.public.is_unique
    print(q[q.clock_dispute][["day","public","fred","pdf"]])
    print(q[["pdf","fred"]].sum())
    out(q[["period","public","day","clock_dispute","pdf","fred","strict","net","headline","precise"]],"r1831/events.csv")
if __name__=="__main__":audit()
