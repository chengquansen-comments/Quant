from sip67 import source,pd,np,Path,json,hashlib,write
from morning101 import fit,ridge,paired,B
from direct import direct,panel
from signals21 import prices,connect,lock
import gzip
ROOT=Path("H:/Quant/data/local/soxs_template/v7_hourly_inputs/sip_proxy_v1")
def markets():
    meta=json.loads((ROOT/"manifest.json").read_bytes())
    assert meta["timeframe"]=="30Min"
    rows=[]
    for path,sha in meta["files"].items():
        p=Path(path)
        assert p.resolve().parent==ROOT.resolve()
        b=p.read_bytes()
        assert hashlib.sha256(b).hexdigest()==sha
        a=json.loads(gzip.decompress(b))
        assert all(a["request"][k]==v for k,v in dict(timeframe="30Min",feed="sip",adjustment="split").items())
        for page in a["pages"]:
            for name,items in page["bars"].items():
                assert name in meta["assets"]
                rows.extend(dict(symbol=name,**item) for item in items)
    g=pd.DataFrame(rows).drop_duplicates()
    t=pd.to_datetime(g.t,utc=True).dt.tz_convert("America/New_York")
    assert t.dt.minute.isin([0,30]).all()
    g["day"]=t.dt.tz_localize(None).dt.normalize()
    g["slot"]=60*t.dt.hour+t.dt.minute
    us=prices["SOXS"].index
    ix=us[(us>=meta["scope"][0])&(us<=meta["scope"][1])]
    def at(a,field="c"):
        return a.pivot(index="day",columns="symbol",values=field).reindex(ix)
    pre=at(g[(g.slot==510)&g.n.gt(0)&g.c.between(g.l,g.h)&g.l.gt(0)])
    regular=g[g.slot.between(570,930)]
    close=at(regular[regular.slot==930])
    d=connect("bars")
    a=d.sql("""select symbol,session,close from bars where source='alpaca' and market='us_equity' and interval='1d'
        and adjustment='split' and symbol in ('SOXS','SOXL','SPY') and quality='PASS' order by session,symbol,available_at""").df()
    a.index=pd.to_datetime(a.session)
    c=a.drop_duplicates(["session","symbol"]).pivot(columns="symbol",values="close").reindex(us)
    assert c.SOXS.equals(prices["SOXS"]) and c.SPY.equals(prices["SPY"])
    lock(pre,"r209/inputs.json")
    before=c.shift().loc[ix]
    raw=pre/before
    # Check units across the complete archive. Do not select dates on future information.
    cross=close/c.loc[ix]
    from premarket99 import ROOT as PRE
    earlier=[]
    for page in json.loads((PRE/"manifest.json").read_bytes())["pages"]:
        v=(PRE/page["path"]).read_bytes()
        assert hashlib.sha256(v).hexdigest()==page["sha256"]
        earlier+=json.loads(v)["bars"]["SOXS"]
    b=pd.DataFrame(earlier).drop_duplicates()
    ts=pd.to_datetime(b.t,utc=True).dt.tz_convert("America/New_York")
    b.index=ts.dt.tz_localize(None).dt.normalize()
    alt=b[(ts.dt.hour==8).values&(ts.dt.minute==45).values].c.reindex(ix)
    audit=[]
    for k in pre.columns:
        s=cross[k].dropna()
        audit.append(dict(asset=k,n=len(ix),premarket=pre[k].count(),regular=len(s),median_ratio=s.median(),
            low_ratio=s.min(),high_ratio=s.max(),min_pre=raw[k].min(),max_pre=raw[k].max()))
    counts=pd.DataFrame(audit)
    print(counts.to_string(index=False))
    write(counts,"r209/units.csv")
    both=alt.notna()&pre.SOXS.notna()
    agree=np.isclose(alt,pre.SOXS,rtol=1e-8,atol=1e-6)
    stats=pd.DataFrame(dict(all_pre=pre.notna().all(axis=1),two_sources=both,agreed=both&agree))
    write(stats.groupby(stats.index.year).sum().rename_axis("year").reset_index(),"r209/coverage.csv")
    print(stats.sum())
    assert cross.median().between(.99,1.01).all()
    y,_=direct()
    f=panel("inverse",y)[0][B].shift().reindex(ix)
    f["g"]=np.log(raw.SOXS)
    f["abs_g"]=f.g.abs()
    f["g2"]=f.g**2
    f["bull"]=np.log(raw.SOXL)
    f["market"]=np.log(raw.SPY)
    f["risk"]=y.shift()
    f["end_risk"]=us.to_series().shift(-4)
    bars15,_=source()
    high=bars15[bars15.slot.isin([0,1])].pivot(index="day",columns="slot",values="h").max(axis=1,skipna=False)
    f["remaining"]=np.log(high/pre.SOXS)
    f["end_remaining"]=f.index
    return f
def model(f,k):
    s=["down","g"]
    c=B+["g","abs_g","g2"]
    f=f.assign(y=f[k],end=f["end_"+k]).dropna(subset=c+["market","bull","y","end"])
    f=f[f.end<"2023"]
    rows=[]
    folds=[]
    for q,g in f.groupby(f.index.to_period("Q")):
        tr=f[f.end<q.start_time]
        if len(tr)<500:
            continue
        z=g[["end","y"]].copy()
        z["last_train_end"]=tr.end.max()
        z["U"]=tr.y.mean()
        if k=="remaining":
            z["zero"]=0.
        models={"gap":["g"]}
        for name,v in [("S",s),("C",c)]:
            models[name+"own"]=v
            models[name]=v+["market"]
            models[name+"plus"]=v+["market","bull"]
        for name,v in models.items():
            z[name]=ridge(tr,g,v) if k=="remaining" else fit(tr[v].values,tr.y.values,g[v].values)
        folds.append(dict(target=k,quarter=str(q),train=len(tr),corr_g=tr.g.corr(tr.bull),corr_spy=tr.market.corr(tr.bull)))
        rows.append(z)
    return pd.concat(rows),folds
def metrics(z,k):
    a=z.drop(columns=["y","end","last_train_end"]).sub(z.y,axis=0).pow(2)
    yr=a.groupby(a.index.year).sum()
    out=dict(id=k,asset="SOXS",n=len(z),**a.mean().to_dict())
    enough=len(z)>=500 and len(yr)>=3
    if k=="risk":
        lim=pd.Timestamp.min
        sep=[]
        for t,v in z.iterrows():
            if t>lim:
                sep.append(v.y)
                lim=v.end
        enough=enough and len(sep)>=100 and sum(sep)>=30
        out.update(separated=len(sep),separated_events=int(sum(sep)))
    good=out["Cplus"]<a.drop(columns=["Splus","Cplus"]).mean().min()
    for b in ("S","C"):
        x=b+"plus"
        def gain(v):
            return 1-v[x]/v[b]
        annual=gain(yr)
        omit=gain(yr.rsub(a.sum(),axis=1)).min()
        trim=paired(a[b],a[x])["omit2"]
        good=good and gain(a.sum())>=.01 and min(omit,trim)>0 and row_ok(out,x,b) and (annual>0).mean()>.5
        if k=="remaining":
            out[b+"_drop3"]=gain(a.drop(z.y.abs().nlargest(3).index).sum())
            good=good and out[b+"_drop3"]>0
        out.update({b+"_gain":gain(a.sum()),b+"_minyear":omit,b+"_omit2":trim,**{b+str(i):v for i,v in annual.items()}})
    out.update(skill=out["C_gain"],pass_screen=bool(enough and good),outcome="BLOCKED" if not enough else ("EXPLORATORY" if good else "REJECTED"))
    return out
def row_ok(out,x,b):
    return out[x]<out[b+"own"]
if __name__=="__main__":
    for folder in ("r209","r210"):
        Path(folder).mkdir(exist_ok=True)
    f=markets()
    rows=[]
    checks=[]
    for k in ("risk","remaining"):
        z,a=model(f,k)
        z.to_csv(".local/r210-"+k+".csv",lineterminator="\n")
        checks+=a
        rows.append(metrics(z,k))
    write(pd.DataFrame(checks),"r210/folds.csv")
    out=pd.DataFrame(rows)
    write(out,"r210/scores.csv")
    print(out[["id","n","C_gain","S_gain","C_minyear","C_omit2","outcome"]].to_string(index=False))
