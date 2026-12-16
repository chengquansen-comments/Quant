"""WEEKLY-CREDIT-RELEASE 1.0. Rolling empirical and risk forecasts never see same-day labels."""
from turn422 import pd,np,out,ridge
from predict956 import nonoverlap
from reprice1293 import store
keys=["w","h","sample","delay"]
def data():
    inputs=pd.read_csv("r1334/inputs.csv",parse_dates=["version"])
    x=inputs[inputs.status=="ok"].copy()
    for k in [4,13]:
        x["prior"+str(k)]=inputs["risk"+str(k)].shift().reindex(x.index)
    x["previous"]=inputs.version.shift().reindex(x.index)
    x=x.rename(columns={"version":"origin","end":"last_week"}).drop(columns=["status"])
    y=pd.read_csv("r1334/labels.csv",parse_dates=["origin","end","mature","latest"]).query("status=='ok'")
    d=y.merge(x,on="origin",validate="many_to_one")
    assert (d.known==d.last_week).all() and (d.mature>d.origin).all() and d.not_ended.all()
    return d
def path(v,w,h,delay):
    s=["credit","credit"+str(w)]+(["known_part"] if h<w else [])
    c=s+["credit"+str(17-w),"credit1","risk","risk1"]
    add=[("prior" if delay else "risk")+str(w)]
    a=v.dropna(subset=c+add+["y","error"]).sort_values("origin")
    if delay:assert (a.previous<a.origin).all()
    assert a.origin.is_unique and a.mature.is_monotonic_increasing
    n=np.searchsorted(a.mature.values,a.origin.values,side="left")
    ix=np.flatnonzero(n>=104)
    assert len(ix)
    z=a.iloc[ix][["origin","previous","known","end","mature","days","full_week","extra","value","known_part","prior","y","w","h"]].copy()
    z["n_train"]=n[ix];z["last"]=a.mature.iloc[n[ix]-1].values
    z["delay"]=delay;z["signal"]=a[add[0]].to_numpy()[ix]
    z["D"]=(z.prior>0).astype(float)
    z["P0"]=.5
    assert (z["last"]<z.origin).all()
    y=a.y.to_numpy()
    z["H"]=[y[:n[i]].mean() for i in ix]
    z["A"]=(z.known_part>0).astype(float) if h<=w else np.nan
    r=a.error.to_numpy()
    base=a.known_part.fillna(0).to_numpy()
    z["E"]=[(r[:n[i]]+base[i]>1e-10).mean() for i in ix]
    z["recent"]=[(r[n[i]-104:n[i]]+base[i]>1e-10).mean() for i in ix]
    if h>=w:assert np.allclose(z.E,z.H)
    for label,cols in [("S",s),("C",c),("Sx",s+add),("Cx",c+add)]:
        x=a[cols].to_numpy()
        z[label]=[np.clip(ridge(x[:n[i]],y[:n[i]],x[i]),0.,1.) for i in ix]
    z["separate"]=nonoverlap(z.assign(end=z.mature+pd.Timedelta(days=1)))
    return z
def evaluate(z):
    refs=["D","P0","H","E","recent"]+(["A"] if z.A.notna().all() else [])
    y=z.y;year=z.origin.dt.year;last=z.mature.dt.year
    loss=z[refs+["S","C","Sx","Cx"]].sub(y,axis=0).pow(2)
    avg=loss.mean()
    i,j=np.where(z.mature.values[:,None]<z.origin.values[None,:])
    plus=(z.signal>0).sum();minus=(z.signal<0).sum()
    enough=len(y)>=156 and year.nunique()>=6 and z.separate.sum()>=20 and min(plus,minus,y.sum(),len(y)-y.sum())>=25
    record=dict(n=len(z),independent=z.separate.sum(),events=y.sum(),positive=plus,negative=minus,years=year.nunique(),
         first=z.origin.min(),last=z.origin.max(),min_days=z.days.min(),max_days=z.days.max(),full_week=z.full_week.sum(),**avg.to_dict())
    wins=True
    for b in ["S","C"]:
        gap=(loss[b]-loss[b+"x"]).to_numpy()
        p=np.argmax(gap[i]+gap[j])
        keep=~np.isin(np.arange(len(y)),[i[p],j[p]])
        def gain(mask):
            den=loss.loc[mask,b].sum()
            return gap[mask].sum()/den if den else np.nan
        diag=dict(gain=1-avg[b+"x"]/avg[b],trim=gain(keep),separate=gain(z.separate),clean=gain((year>2021)|(last<2020)),
              after=gain(year>=2022),regular=gain(z.extra.eq(0)),
              omit=min(gain((year>q)|(last<q)) for q in range(year.min(),last.max()+1)))
        wins &= diag["gain"]>=.01 and avg[b+"x"]<avg[refs].min() and min(diag.values())>0
        record.update({b+"_"+k:v for k,v in diag.items()})
    for b in loss.columns:
        pred=z[b].ge(.5)
        record[b+"_hit"]=y[pred].sum();record[b+"_miss"]=y[~pred].sum();record[b+"_false"]=(1-y[pred]).sum()
    return dict(**record,support=enough,pass_screen=bool(enough and wins))
def run():
    x=data()
    rows=[];paths=[]
    for (w,h),v in x.groupby(["w","h"]):
        for sample,d in [("all",v),("since2018",v[v.origin.dt.year>=2018])]:
            for delay in [0,1]:
                if delay and sample=="since2018":d=d[d.previous.dt.year>=2018]
                z=path(d,w,h,delay)
                z["sample"]=sample;paths.append(z)
                rows.append(dict(w=w,h=h,sample=sample,delay=delay,**evaluate(z)))
    v=pd.concat(paths,ignore_index=True)
    store(v,"r1335/paths.csv.gz")
    a=pd.DataFrame(rows)
    out(a,"r1336/metrics.csv")
    info=a[a.delay==0]
    out(info[keys+["n","events","independent","min_days","max_days","full_week","P0","D","H","A","E","recent","S","C","E_hit","E_miss","E_false"]],"r1335/mechanical.csv")
    records=[]
    for (w,h),g in a.groupby(["w","h"]):
        m=g[g.delay==0]
        v=m[m["sample"]=="all"].iloc[0]
        enough=g.support.all()
        passes=m.pass_screen.all() and (g[["S_gain","C_gain"]]>0).all().all()
        records.append(dict(id=f"WEEK-RISK-CREDIT-{w}-{h}",asset="NFCICREDIT",w=w,h=h,n=v.n,independent=v.independent,
           skill=v.C_gain,simple=v.S_gain,passes=g.pass_screen.sum(),pass_screen=passes and enough,
           outcome="BLOCKED" if not enough else "EXPLORATORY" if passes else "REJECTED"))
    out(pd.DataFrame(records),"r1336/scores.csv")
    print(a.groupby(keys[2:]).pass_screen.sum())
if __name__=="__main__":run()
