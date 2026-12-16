"""PRE-RELEASE-CREDIT 1.0. No same-day credit releases, including date-only manufacturing reports."""
from turn422 import pd,np,out
from reprice1293 import store
etf=["SPY","SOXX_SPY","TLT","HYG","GLD","DBC","UUP"]
coins=["BTC_spot","ETH_spot","ETH_BTC_spot","ALT","BTC_ALT"]
events=["US_CPI","MBOS"]
h1=[1,5,21,63,126,252];h2=[1,7,30,90,180,365]
def history():
    x=pd.read_csv("r1355/states.csv",parse_dates=["day"]).query("span==13 & initialized").sort_values("day")
    x["episode"]=x.day.where(x.phase.ne(x.phase.shift())).ffill()
    a=pd.read_csv("r1334/inputs.csv",parse_dates=["version"])
    b=x[["day","episode","phase","signal"]].merge(a[["version","credit","risk","credit13","risk13"]],left_on="day",right_on="version",validate="one_to_one")
    assert np.allclose(b.signal,b.credit13)
    d=pd.read_csv("r949/events.csv")
    d=d[d.chosen&d.event.isin(events+["FOMC","SLOOS"])].copy()
    d["actual"]=pd.to_datetime(d["first"],utc=True).dt.tz_convert("America/New_York").dt.tz_localize(None).dt.normalize()
    date_only=d.timing.eq("date_end")
    assert d.loc[date_only,"event"].eq("MBOS").all()
    d.loc[date_only,"actual"]-=pd.Timedelta(days=1)
    known=pd.read_csv("r776/first.csv").set_index("t").release
    r=d[d.event=="MBOS"]
    assert (r.actual.dt.strftime("%Y-%m-%d")==r.period.map(known)).all()
    pieces=[]
    for delay in [0,7]:
        q=d.sort_values("actual").copy()
        q["cut"]=q.actual-pd.Timedelta(days=delay)
        z=pd.merge_asof(q,b,left_on="cut",right_on="version",allow_exact_matches=False)
        assert z.phase.notna().all() and (z.version<z.cut).all()
        z["age"]=(z.actual-z.version).dt.days
        z["delay"]=delay;z["interaction"]=z.phase*z.v1
        pieces.append(z)
    return pd.concat(pieces,ignore_index=True)
def run():
    v=history()
    out(v,"r1366/inputs.csv")
    out(v.groupby(["event","delay","phase","side"]).agg(n=("period","size"),episodes=("episode","nunique"),
        minimum=("age","min"),median=("age","median"),maximum=("age","max")).reset_index(),"r1366/support.csv")
    z=pd.read_csv("r951/starting.csv")
    a=z[z.asset.isin(etf+coins)&z.event.isin(events)].merge(v[v.delay==0][["event","period","phase","episode","v1","timing"]],on=["event","period"],validate="many_to_one")
    a=a[a.timing.eq("timestamp")&a.event_return.notna()]
    assert np.all(np.sign(a.v1)==a.side)
    g=a.groupby(["event","asset","regime","phase","side"]).event_return.agg(["size","mean","median"]).reset_index()
    out(g,"r1367/reaction.csv")
    print(v.groupby(["event","delay"]).age.agg(["min","max"]))
if __name__=="__main__":run()
