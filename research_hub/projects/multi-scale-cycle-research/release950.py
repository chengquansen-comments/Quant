"""POST-RELEASE 1.0. Time zones, event clock and usable clock are distinct."""
from turn422 import pd,np,out,Path,hashlib
from policy289 import tables
from update import read
def utc(x,tz="America/New_York"):
    return pd.Timestamp(x).tz_localize(tz).tz_convert("UTC")
def series():
    rows=[]
    def push(group,key,first,signal,x1,x2=0.,timing="timestamp"):
        assert first<=signal and np.isfinite(x1+x2)
        rows.append(dict(event=group,period=str(key),first=first,ready=signal,v1=x1,v2=x2,
                     side=int(np.sign(x1)),timing=timing))
    df=pd.read_csv("r853/times.csv",parse_dates=["release"])
    for r in df.itertuples():
        push("US_CPI",r.t,r.release,r.release,r.headline,r.core)
    a=tables()[0].query("Unscheduled==0").loc["2016-10":]
    changes=pd.read_csv("r690/actions.csv",parse_dates=["date"]).set_index("date")
    assert all(t in a.index for t in changes[(changes.index>=pd.Timestamp("2016-10-01"))&(changes.unscheduled==0)].index)
    for t,row in a.iterrows():
        instant=utc(row.date_time)
        assert instant.tz_convert("America/New_York").date()==t.date()
        push("FOMC",t.date(),instant,instant,100*changes.delta.get(t,0.))
    sloos=pd.read_csv("sloos949.csv")
    credit=pd.read_csv("r411/clocks.csv",index_col="quarter")
    for r in sloos.itertuples():
        t=utc(r.release_ny)
        q=pd.Period(r.survey_month).asfreq("Q")
        assert pd.Timestamp(r.release_ny).to_period("Q")==q
        push("SLOOS",q,t,t,credit.at[str(q),"supply"],credit.at[str(q),"demand"])
    mbos=pd.read_csv("r776/first.csv")
    for r in mbos[mbos.t>="2016-10"].itertuples():
        if r.status!="OK":continue
        # Source date for every issue, format transition in March 2026. No invented hour.
        unknown=r.t>="2026-03"
        instant=utc(pd.Timestamp(r.release)+pd.Timedelta(days=1)) if unknown else utc(r.release+" 08:30")
        push("MBOS",r.t,instant,instant,r.NOC,round(r.NOC-r.NOold,8),"date_end" if unknown else "timestamp")
    china=pd.read_csv("r790/clock.csv")
    d=pd.read_csv("r791/facts.csv")
    c=china.join(d[["mom"]])
    ppi=c[c.kind=="PPI"].set_index("month");cpi=c[c.kind=="CPI"].set_index("month")
    for t,z in ppi[ppi.timely].iterrows():
        v=cpi.loc[t]
        if not v.timely:continue
        instant=utc(max(v.stamp,z.stamp),"Asia/Shanghai")
        signal=utc(max(v.known,z.known),"Asia/Shanghai")
        push("CN_PRICE",t,instant,signal,z.mom,v.mom,"joint_release")
    a=pd.read_csv("r882/calendar.csv",index_col="month")
    x=pd.read_csv("r883/revenue.csv").dropna(subset=["growth"])
    for r in x.itertuples():
        q=str(pd.Period(r.origin)-1)
        if q<"2016-09":continue
        first=utc(pd.Timestamp(a.at[q,"release"])+pd.Timedelta(days=1),"Asia/Taipei")
        push("TSMC",q,first,utc(r.known,"Asia/Taipei"),r.growth,timing="date_end")
    z=pd.DataFrame(rows).sort_values(["event","ready","period"]).reset_index(drop=True)
    assert not z.duplicated(["event","period"]).any()
    # Migration dates can make multiple reports available together. Use the newest vintage once.
    z["chosen"]=~z.duplicated(["event","ready"],keep="last")
    out(z,"r949/events.csv")
    out(z.groupby(["event","timing"]).agg(releases=("first","size"),active=("chosen","sum"),first=("first","min"),
           last=("first","max"),pos=("side",lambda x:(x>0).sum()),neg=("side",lambda x:(x<0).sum()),
           zeros=("side",lambda x:(x==0).sum())).reset_index(),"r950/support.csv")
    return z[z.chosen]
if __name__=="__main__":series()
