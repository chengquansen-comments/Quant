"""NEWS-PERSISTENCE 1.0. Historical measurement, no forecasting claims for deployment."""
from intraday1111 import assets,pd,np,out
from score1121 import simple,full,variables,ridge
import exchange_calendars as xc
windows={"first30":(5,35),"preopen":(35,60),"opening":(60,90),"later":(90,150),"hour":(5,65)}
extra=["first_friday","dom","w2","w3","w4","w5","holiday","mismatch"]
def calendar():
    y=pd.read_csv("r1116/dates.csv",parse_dates=["date","stamp"]).query("clock=='am'").copy()
    ny=xc.get_calendar("XNYS",start="2017-07-01",end="2026-04-01").schedule
    y["holiday"]=(~y.date.isin(ny.index)).astype(int)
    y["dom"]=y.date.dt.day-1
    y["first_friday"]=((y.dom<7)&(y.dow==4)).astype(int)
    for j in range(2,6):y["w"+str(j)]=(y.dom//7==j-1).astype(int)
    y["mismatch"]=(y.stamp.dt.tz_convert("Europe/London").dt.hour!=13).astype(int)
    out(y.groupby(["first_friday","JOBS","holiday","mismatch"]).size().rename("count").reset_index(),"r1123/counts.csv")
    return y
def build():
    d=calendar()
    a=pd.read_csv(".local/grid1117.csv",parse_dates=["date","origin","stamp"]).query("clock=='am' and mode=='base' and minutes==30")
    result=[]
    for asset,p in assets().items():
        g=a[a.asset==asset].merge(d[["date"]+extra],on="date",validate="one_to_one").sort_values("date").reset_index(drop=True)
        times=p.index
        ix=times.get_indexer(g.stamp)
        x=p.to_numpy();v=np.diff(x)
        mask=np.r_[0,np.cumsum(~np.isfinite(x))]
        sq=np.r_[0,np.cumsum(np.nan_to_num(v)**2)]
        for label,(start,end) in windows.items():
            i=ix+start//5;j=ix+end//5
            ok=(mask[j+1]==mask[ix-2016])&(sq[j]>sq[i])
            u=g[ok].copy();i=i[ok];j=j[ok]
            u["section"]=label
            u["truth"]=.5*np.log((sq[j]-sq[i])/(j-i))
            u["mature"]=(times[j]-pd.Timedelta(microseconds=1)).normalize()+pd.Timedelta(days=3)
            u["end"]=times[j]
            u["seasonal"]=np.nan
            for _,r in u.groupby("dow"):
                m=r.mature.to_numpy(dtype="datetime64[ns]")
                o=r.origin.to_numpy(dtype="datetime64[ns]")
                n=np.searchsorted(m,o,side="left")
                use=n>=4
                ids=n[use,None]-np.arange(1,5)
                assert (m[ids[:,0]]<o[use]).all()
                u.loc[r.index[use],"seasonal"]=r.truth.to_numpy()[ids].mean(axis=1)
            result.append(u.dropna(subset=["seasonal"]))
    x=pd.concat(result,ignore_index=True)
    out(x.groupby(["asset","section","JOBS","first_friday","holiday"]).agg(n=("truth","size"),mean=("truth","mean"),
              median=("truth","median"),absolute=("abs","mean")).reset_index(),"r1124/segments.csv")
    return x
def estimate(d):
    n=np.searchsorted(d.mature.to_numpy(dtype="datetime64[ns]"),d.origin.to_numpy(dtype="datetime64[ns]"),side="left")
    test=np.where((n>=252)&(np.r_[0,d.JOBS.cumsum().to_numpy()][n]>=10)&(d.JOBS.to_numpy()==1))[0]
    v=d.iloc[test][["date","origin","asset","section","mature","truth","first_friday","holiday","abs"]].copy()
    y=d.truth.to_numpy()
    v["n_train"]=n[test];v["last"]=d.mature.iloc[n[test]-1].values
    assert (v["last"]<v.origin.dt.tz_convert(None)).all()
    for lab,block in [("S",simple),("C",full)]:
        for tag,calendar in [("",[]),("adj",extra)]:
            for flag,tail in [("",[]),("x",["JOBS"])]:
                cols=block+calendar+["US_CPI","MBOS"]+tail
                X=d[cols].to_numpy(float)
                v[lab+tag+flag]=[ridge(X[:n[i]],y[:n[i]],X[i]) for i in test]
    return v
def run():
    x=build()
    z=pd.concat([estimate(u) for _,u in x.groupby(["asset","section"])],ignore_index=True)
    prior=pd.read_csv("r1118/paths.csv.gz",parse_dates=["origin"]).query("clock=='am' and mode=='base' and JOBS==1 and seen_JOBS>=10")
    for label,h in [("first30",30),("hour",60)]:
        v=z[z.section==label]
        b=prior[prior.minutes==h]
        t=v.merge(b,on=["asset","origin"],validate="one_to_one",suffixes=("","_old"))
        assert len(t)==len(b)==len(v)
        assert (t.n_train==t.n_train_old).all()
        for var in ["C","S"]:
            assert abs(t[var]-t[var+"_JOBS"]).max()<1e-7
            assert abs(t[var+"x"]-t[var+"_none"]).max()<1e-7
        assert abs(t.truth-t.truth_old).max()<1e-8
    out(z,"r1125/paths.csv")
    stats=[]
    for (asset,window),g in z.groupby(["asset","section"]):
        dates=g.date.dt.year
        for key,part in [("all",g),("pre2023",g[dates<2023]),("recent",g[dates>=2023]),("first",g[g.first_friday==1]),
               ("off",g[g.first_friday==0]),("regular",g[g.holiday==0]),("holiday",g[g.holiday==1])]:
            if len(part)<1:continue
            for design in ["S","C","Sadj","Cadj"]:
                a=(part[design]-part.truth).abs();b=(part[design+"x"]-part.truth).abs()
                gain=a*a-b*b
                keep=~part.index.isin(gain.nlargest(2).index)
                stats.append(dict(asset=asset,window=window,scope=key,model=design,n=len(a),mae=1-b.sum()/a.sum(),
                    gain=gain.sum()/(a*a).sum(),trim=gain[keep].sum()/(a[keep]**2).sum() if len(a)>2 else np.nan,
                    mse=(a*a).mean(),updated=(b*b).mean(),mean=part.truth.mean(),positive=(gain>0).sum()))
    s=pd.DataFrame(stats)
    out(s,"r1126/diagnostics.csv")
    out(s[s.scope.eq("all")&s.model.eq("Cadj")],"r1127/summary.csv")
    print(len(z))
if __name__=="__main__":run()
