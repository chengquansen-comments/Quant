"""US-CURVATURE v1.0. Common weekly rate availability. No portfolio positions."""
from turn422 import ridge,out,pd,np,metrics,valid,Path,hashlib,json
from source18 import connect
from assets425 import data
from monthly441 import panel
def rates():
    db=connect("observations")
    f=db.sql("""select series,observation_time,vintage_start,value from observations where source='fred'
         and series in ('DGS2','DGS10','DGS30') and quality='PASS' order by series,observation_time,vintage_start""").df()
    assert not f.groupby(["series","observation_time","vintage_start"]).value.nunique().gt(1).any()
    f["date"]=pd.to_datetime(f.observation_time,unit="ms")
    f["when"]=pd.to_datetime(f.vintage_start)
    first=f.drop_duplicates(["series","date"])
    price=first.pivot(index="date",columns="series",values="value").dropna()
    when=first.pivot(index="date",columns="series",values="when").loc[price.index].max(axis=1)
    assert (when>price.index).all()
    rows=[]
    for mon in pd.date_range("2016-10-10","2026-10-19",freq="W-MON"):
        sat=mon-pd.Timedelta(days=2)
        seen=price[(when+pd.Timedelta(days=2)<=sat)&(price.index>=mon-pd.Timedelta(days=10))]
        if seen.empty:
            rows.append(dict(mon=mon))
            continue
        t=seen.index[-1]
        v=seen.iloc[-1]
        rows.append(dict(mon=mon,source=t,visible=when.at[t],age=(mon-t).days,short=v.DGS2,
                  slope=v.DGS30-v.DGS2,curve=2*v.DGS10-v.DGS2-v.DGS30,
                  proportional=v.DGS10-v.DGS2-(v.DGS30-v.DGS2)*8/28))
    a=pd.DataFrame(rows).set_index("mon")
    for k in ["short","slope","curve"]:a["d"+k]=a[k].diff()
    a=a.round(10)
    stats=[]
    for k,g in f.groupby("series"):
        changes=g.groupby("date").value.nunique()
        stats.append(dict(series=k,observations=len(changes),days_changed=changes.gt(1).sum(),
                    n_raw=len(g),first=g.date.min(),last=g.date.max()))
    out(pd.DataFrame(stats),"r534/audit.csv")
    out(a.reset_index()[["mon","source","visible","age"]],"r534/clock.csv")
    keep=a.dropna()
    out(pd.DataFrame([dict(sample="all",n=len(keep),age_min=keep.age.min(),age_max=keep.age.max(),
        curve_prop_corr=keep.curve.corr(keep.proportional),sign_opposite=(keep.curve*keep.proportional<0).sum(),
        repeated_observation=keep.source.duplicated().sum())]),"r534/units.csv")
    return a
def assets():
    path=Path(".local/basket.csv")
    assert hashlib.sha256(path.read_bytes()).hexdigest()==json.loads(Path("basket.json").read_bytes())["panel_sha"]
    a=pd.read_csv(path,index_col=0,parse_dates=[0])
    assert a.index.equals(pd.date_range("2021-09-01","2026-12-04"))
    assert a.hype.first_valid_index()==pd.Timestamp("2025-09-04")
    x=np.log(a)
    assert np.allclose(x.basket.diff().dropna(),x[["eth","sol","hype"]].diff().mean(axis=1).dropna(),atol=1e-12,rtol=0)
    d=data()
    return dict(BTC=x.btc,ETH=x.eth,ALT=x.basket,BTC_ALT=x.btc-x.basket,ETH_BTC=x.eth-x.btc),{k:d[k] for k in ["SPY","SOXX","SOXX_SPY","TLT","GLD","HYG"]}
def weekly(ts,r):
    t=ts.index
    rows=[]
    for m in r.index:
        dates=[m+pd.Timedelta(weeks=v) for v in [-4,-1,0,1]]
        # Do not treat the start of an incomplete archive as a Monday holiday.
        if dates[0]<t[0]:continue
        idx=t.get_indexer(dates,method="bfill",tolerance=pd.Timedelta(days=3))
        if idx.min()<0:continue
        x0,x1,i,j=idx
        if ts.iloc[x0:j+1].isna().any():continue
        def stat(x,y):
            changes=np.diff(ts.iloc[x:y+1].values)
            return changes.sum(),np.log(np.sqrt(np.mean(changes**2)))
        ret,rv=stat(x1,i)
        ret4,rv4=stat(x0,i)
        gain,risk=stat(i,j)
        rows.append(dict(mon=m,start=t[i],end=t[j],begin=t[x0],ret=ret,rv=rv,ret4=ret4,rv4=rv4,
                         gain=gain,risk=risk,up=float(risk>rv)))
    a=pd.DataFrame(rows).set_index("mon").join(r).dropna()
    assert (a.visible+pd.Timedelta(days=4)<=a.index).all()
    return a
def replay(a,y,crypto):
    s=["ret" if y=="gain" else "rv","dshort","dslope"]
    c=["ret","rv","dshort","dslope","ret4","rv4","short","slope"]
    extra=["curve","dcurve"]
    cols=c+extra
    names={key:[cols.index(v) for v in w] for key,w in [("S",s),("C",c),("Sx",s+extra),("Cx",c+extra)]}
    boundary=pd.Timestamp("2025-09-04")
    zz=[]
    if crypto:
        a=a[(a.end<=boundary)|(a.begin>=boundary)]
    mat=a[cols].values
    Y=a[y].values
    for i,t in enumerate(a.index):
        post=bool(crypto and a.begin.iloc[i]>=boundary)
        n=a.end.searchsorted(boundary,side="right") if post else a.end.searchsorted(a.start.iloc[i],side="left")
        if n<(78 if crypto else 156):continue
        last=a.end.iloc[n-1]
        assert last<a.start.iloc[i] and (not post or last<=boundary)
        w=dict(origin=t.to_period("W-SUN"),mature=t.to_period("W-SUN")+1,n_train=n,last=last,
            y=Y[i],start=a.start.iloc[i],end=a.end.iloc[i],U=Y[:n].mean(),post=post)
        for name,col in names.items():
            pred=ridge(mat[:n,col],Y[:n],mat[i,col])
            w[name]=np.clip(pred,.01,.99) if y=="up" else pred
        zz.append(w)
    return pd.DataFrame(zz)
def scoring(a,k,binary,crypto,post):
    r=metrics(a)
    ok=valid(r)
    if binary:r["events"]=int(a.y.sum())
    else:
        m=metrics(a,1)
        ok=ok and valid(m)
        r.update({"abs_"+key:v for key,v in m.items() if key not in ("first","final","years")})
    eligible=len(a)>=(100 if crypto else 200) and r["years"]>=(3 if crypto else 5)
    if binary:eligible=eligible and min(a.y.sum(),len(a)-a.y.sum())>=30
    return dict(id=k,asset=k,n=len(a),skill=r["C_gain"],pass_screen=bool(ok and eligible and not post),
                outcome="BLOCKED" if post or not eligible else "EXPLORATORY" if ok else "REJECTED",**r)
def run():
    r=rates()
    f=panel()
    states=[]
    for crypto,panels in zip([True,False],assets()):
        frames={k:weekly(x,r) for k,x in panels.items()}
        for j,y in enumerate(["gain","risk","up"]):
            n=(535 if crypto else 538)+j
            scores=[];transfer=[];pred=[]
            for k,x in frames.items():
                z=replay(x,y,crypto)
                pred.append(z.assign(asset=k))
                for post,g in z.groupby("post"):
                    rec=scoring(g,k,y=="up",crypto,post)
                    (transfer if post else scores).append(rec)
                    v=f.reindex(g.start.dt.to_period("M").values-1)
                    for axis in ["ip","c"]:
                        for side in [-1,0,1]:
                            part=g[np.sign(v[axis].values)==side]
                            if len(part):
                                loss=part[["S","C","Sx","Cx"]].sub(part.y,axis=0).pow(2)
                                states.append(dict(block=n,asset=k,post=post,axis=axis,side=side,n=len(part),
                                         S=(loss.S-loss.Sx).sum(),C=(loss.C-loss.Cx).sum()))
            a=pd.DataFrame(scores)
            out(a,f"r{n}/scores.csv")
            if transfer:out(pd.DataFrame(transfer),f"r{n}/migration.csv")
            out(pd.concat(pred,ignore_index=True),f".local/weekly{n}.csv")
            print(n,a[["id","n","S_gain","C_gain","C_trim","C_year","outcome"]].round(3).to_string(index=False),flush=True)
    out(pd.DataFrame(states),"r541/conditions.csv")
if __name__=="__main__":run()
