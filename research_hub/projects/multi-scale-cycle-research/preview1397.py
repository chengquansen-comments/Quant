"""GDP-NOW-PREVIEW 1.0. Timestamp once, never roll this origin to a later forecast."""
from atl_archive import Path,pd,read,put,hashlib
from expect429 import survey
def run():
    target=Path("r1397/preview.json")
    g=pd.read_csv("r1387/gdp.csv").sort_values("edition")
    v=pd.read_csv("r1387/nowcasts.csv").sort_values("day")
    post=pd.read_csv("r1389/posted.csv").sort_values("day")
    x=survey()
    t=pd.Period("2026Q3",freq="Q")
    assert v.day.iloc[-1]==post.day.iloc[-1]=="2026-12-09" and post.quarter.iloc[-1]==v.quarter.iloc[-1]=="2026Q4"
    assert abs(post.rounded.iloc[-1]-v.estimate.iloc[-1])<.05
    assert g.quarter.iloc[-1]=="2026Q3" and g.edition.iloc[-1]<="2026-12-15"
    previous=g[g.quarter=="2026Q3"].iloc[0]
    refs=["r1387/gdp.csv","r1387/nowcasts.csv","r1389/posted.csv","r426/inputs.json","design1397.md"]
    digest={p:hashlib.sha256(Path(p).read_bytes().replace(b"\r\n",b"\n")).hexdigest() for p in refs}
    record=dict(protocol="GDP-NOW-PREVIEW 1.0",status="UNSCORED",as_of="2026-12-15 NY close",quarter="2026Q4",
           gdpnow=float(v.estimate.iloc[-1]),posted=float(post.rounded.iloc[-1]),published=v.day.iloc[-1],
           prior_spf=float(x.at[t,"gnext"]),previous_first=float(previous.annualized),previous_latest=float(g.annualized.iloc[-1]),
           previous_first_day=previous.edition,previous_latest_day=g.edition.iloc[-1],inputs=digest)
    bound=pd.Timestamp("2026-12-16 09:15",tz="America/New_York").tz_convert("UTC")
    if target.exists():
        prev=read(target)
        when=pd.Timestamp(prev.pop("recorded_utc"))
        assert when<bound and record==prev
    else:
        now=pd.Timestamp.now(tz="UTC")
        assert pd.Timestamp("2026-12-16",tz="America/New_York")<=now<bound
        target.parent.mkdir(exist_ok=True)
        put(target,dict(**record,recorded_utc=now.isoformat()))
if __name__=="__main__":run()
