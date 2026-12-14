from signals21 import connect,prices,write,lock,pd,np,Path
from calendar28 import ridge

def vintage(key,d,diagnostic=False):
    assert key in ("WALCL","M2SL")
    a=d.sql(f"""select observation_time,vintage_start,published_at,value from observations
        where series='HH2027__{key}' and source='honghao2027_alfred' and quality='PASS'
        order by observation_time,vintage_start""").df()
    a["obs"]=pd.to_datetime(a.observation_time,unit="ms")
    a["vintage"]=pd.to_datetime(a.vintage_start)
    a["known"]=pd.concat([pd.to_datetime(a.published_at,unit="ms").dt.normalize(),a.vintage+pd.Timedelta(days=1)],axis=1).max(axis=1)
    assert not a.duplicated(["obs","vintage"]).any() and a.value.gt(0).all()
    a.index=pd.RangeIndex(len(a))
    from hashlib import sha256
    digest=sha256(a.to_csv(index=False,lineterminator="\n").encode()).hexdigest()
    source={x:g.sort_values("vintage") for x,g in a.groupby("obs")}
    rows=[]
    offset=pd.DateOffset(weeks=13) if key=="WALCL" else pd.DateOffset(months=3)
    for month,g in source.items():
        start=month-offset
        if start not in source:
            continue
        base=source[start]
        first=g.iloc[0]
        eligible=base[(base.vintage<=first.vintage)&(base.known<=first.known)]
        if eligible.empty or first.vintage<=month or (first.vintage-month).days>100:
            continue
        prior=eligible.iloc[-1]
        rows.append(dict(observed=month,known=first.known,prior=prior.known,
            live=np.log(first.value/prior.value),stitched=np.log(first.value/base.iloc[0].value),
            revised=np.log(g.iloc[-1].value/base.iloc[-1].value)))
    f=pd.DataFrame(rows)
    us=prices["SOXX"].index
    f=f[(f.known>=us[0])&(f.known<=us[-1])].copy()
    ix=us.searchsorted(f.known,side="right")+2
    f=f[ix<len(us)].copy()
    f.index=us[ix[ix<len(us)]]
    f=f.sort_values("observed").groupby(level=0).tail(1)
    assert f.index.is_monotonic_increasing and (f.prior<=f.known).all() and (f.known<f.index).all()
    annual=[]
    for year,z in [("all",f),*f.groupby(f.index.year)]:
        annual.append(dict(key=key,year=year,n=len(z),first=z.index.min().date(),last=z.index.max().date(),
            vs_stitched=int((z.live*z.stitched<0).sum()),vs_revised=int((z.live*z.revised<0).sum()),
            different=int((z.live-z.revised).abs().gt(1e-10).sum()),
            max_revision=(z.live-z.revised).abs().max(),largest_obs=z.observed.loc[z.live.abs().idxmax()].date(),
            largest3_share=z.live.abs().nlargest(3).sum()/z.live.abs().sum()))
    return (f.revised if diagnostic else f.live),result_meta(key,digest,a),annual
def result_meta(key,digest,a):
    return dict(series=key,rows=len(a),observations=a.obs.nunique(),sha=digest)
def fuse():
    d=connect("observations")
    w,wm,s=vintage("WALCL",d)
    m,mm,q=vintage("M2SL",d)
    a=pd.DataFrame(dict(assets=w,money=m.reindex(w.index,method="ffill",tolerance=pd.Timedelta(days=45)))).dropna()
    p=Path("r190/sources.csv")
    if p.exists():
        assert pd.read_csv(p).sha.tolist()==[wm["sha"],mm["sha"]]
    write(pd.DataFrame([wm,mm]),p)
    write(pd.DataFrame(s+q),"r190/revisions.csv")
    support=pd.crosstab(np.sign(a.assets),np.sign(a.money))
    print(s[0],q[0],support)
    z=a.groupby([a.index.year.rename("year"),np.sign(a.assets).rename("balance_direction"),np.sign(a.money).rename("money_direction")]).size()
    write(z.reset_index(name="n"),"r190/cells.csv")
    return a

def forecast(k,a):
    p=prices[k]
    r=np.log(p).diff()
    def rms(n):
        return .5*np.log(r.pow(2).rolling(n).mean())
    price=pd.DataFrame(dict(v28=rms(28),v7=rms(7),v91=rms(91),ret=np.log(p).diff(28),
                            y=rms(28).shift(-28),end=p.index.to_series().shift(-28)))
    f=a.join(price).dropna()
    records=[]
    for q,g in f.groupby(f.index.to_period("Q")):
        tr=f[f.end<q.start_time]
        if len(tr)<104:
            continue
        z=g[["y","end"]].copy()
        z["last_train_end"]=tr.end.max()
        z["n_train"]=len(tr)
        z["U"]=tr.y.mean()
        for b,names in [("S",["v28"]),("C",["v28","v7","v91","ret"])]:
            for tag,c in [("raw",[]),("",["money"]),("plus",["money","assets"])]:
                z[b+tag]=ridge(tr,g,names+c)
        records.append(z)
    return pd.concat(records)
def scores(k,z):
    rows=[]
    for i in [1,2]:
        a=z[["U","Sraw","S","Splus","Craw","C","Cplus"]].sub(z.y,axis=0).abs().pow(i)
        phase=[]
        for j in range(4):
            t=pd.Timestamp.min
            picks=[]
            for day,e in z.iloc[j:].end.items():
                if day>=t:
                    t=e
                    picks.append(day)
            phase.append(picks)
        y=a.groupby(a.index.year).sum()
        for b in ("S","C"):
            x=b+"plus"
            def gain(g):
                return 1-g[x]/g[b]
            phases=[gain(a.loc[s].sum()) for s in phase]
            rows.append(dict(asset=k,power=i,base=b,n=len(z),first=z.index[0].date(),last=z.index[-1].date(),
                training_max=z.n_train.max(),separated=len(phase[0]),constant=a.U.mean(),price=a[b+"raw"].mean(),
                with_money=a[b].mean(),expanded=a[x].mean(),gain=gain(a.sum()),min_year=gain(y.rsub(a.sum(),axis=1)).min(),
                omit_2020=gain(a[a.index.year!=2020].sum()),positive_years=int((gain(y)>0).sum()),years=len(y),
                phase_min=min(phases),phase_max=max(phases),phase_overlaps=int((z.index.to_series().diff(4).dt.days<28).sum())))
    return rows
if __name__=="__main__":
    for folder in ("r190","r191"):
        Path(folder).mkdir(exist_ok=True)
    a=fuse()
    rows=[]
    for key in ("BTCUSDT","ETHUSDT"):
        z=forecast(key,a)
        z.to_csv(".local/r191-"+key+".csv",lineterminator="\n")
        rows+=scores(key,z)
    b=pd.DataFrame(rows)
    write(b,"r191/diagnostic.csv")
    print(b[["asset","power","base","n","training_max","separated","gain","min_year","phase_min","phase_max"]].to_string(index=False))
