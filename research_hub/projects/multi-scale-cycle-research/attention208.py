from signals21 import frame,pd,np,prices,Path,json,lock,write,fit
from validate30 import paired
import urllib.request
def get(k):
    p=Path(".local",k+"206.json")
    if not p.exists():
        part="aggregate/en.wikipedia.org/all-access/user/" if k=="aggregate" else f"per-article/en.wikipedia.org/all-access/user/{k}/"
        url=f"https://wikimedia.org/api/rest_v1/metrics/pageviews/{part}daily/20170101/20261021"
        req=urllib.request.Request(url,headers={"User-Agent":"QuantSaaS-research/1.0 (https://github.com/chengquansen-comments/Quant)"})
        p.write_bytes(urllib.request.urlopen(req,timeout=30).read())
    a=pd.DataFrame(json.loads(p.read_bytes())["items"])
    if k!="aggregate":
        assert a.article.eq(k).all()
    assert a.project.eq("en.wikipedia").all() and a.access.eq("all-access").all()
    assert a.agent.eq("user").all() and a.granularity.eq("daily").all()
    a.index=pd.to_datetime(a.timestamp,format="%Y%m%d%H")
    assert a.index.equals(pd.date_range("2017-01-01","2026-10-21"))
    return a.views.where(a.views>0)
def inputs():
    a=pd.DataFrame({k:get(k) for k in ["Bitcoin","Ethereum","Semiconductor","aggregate"]})
    lock(a,"r206/input.json")
    s=a.rolling(7).sum()
    g=a.shift(7).rolling(28).sum()
    changes=np.log(s*4/g)
    topics=changes.sub(changes["aggregate"],axis=0)
    topics["market"]=changes["aggregate"]
    topics["ratio"]=topics.Bitcoin-topics.Ethereum
    topics["source"]=topics.index
    topics.index+=pd.Timedelta(days=4)
    prices["BTCETHUSDT"]=prices["BTCUSDT"]/prices["ETHUSDT"]
    cases={}
    rows=[]
    for k,label in [("BTCUSDT","Bitcoin"),("ETHUSDT","Ethereum"),("BTCETHUSDT","ratio"),("SOXS","Semiconductor")]:
        c=prices[k]
        x=topics.reindex(c.index)
        if k=="SOXS":
            x=x.shift(2)
        f,_=frame(k,x[label],x.market)
        f["momentum"]=np.log(c).diff(7)
        f["rms"]=np.log(c).diff().pow(2).rolling(7).mean().pow(.5)
        f["source"]=x.source
        h=f.dropna()
        assert (h.index-h.source).dt.days.min()>=4
        change=np.log(c).diff(7).reindex(pd.DatetimeIndex(h.source),method="ffill").values
        top=h.x.abs().nlargest(1).index[0]
        rows.append(dict(asset=k,topic=label,n=len(h),source= h.source.loc[top].date(),max_absolute=h.x.abs().max(),top7_share=h.x.abs().nlargest(7).sum()/h.x.abs().sum(),peak_week=(h.x.abs().rolling("7D").sum().max()/h.x.abs().sum()),
            corr_with_source_return=h.x.corr(pd.Series(change,index=h.index)),first=h.index.min().date(),last=h.index.max().date(),
            min_age=(h.index-h.source).dt.days.min(),max_age=(h.index-h.source).dt.days.max()))
        cases[k]=h
    write(pd.DataFrame(rows),"r206/coverage.csv")
    return cases
def predict(f,stop,first="2017"):
    s=["down","momentum","rms"]
    c=["t","dd","v","down","ew","momentum","rms"]
    models=dict(U=[],momentum=["momentum"],S=s,C=c,Splus=s+["x"],Cplus=c+["x"],Sm=s+["control"],Cm=c+["control"])
    a=f[f.end<stop]
    rows=[]
    for q,g in a[a.index>=first].groupby(lambda d:d.to_period("Q")):
        tr=a[a.end<q.start_time]
        if len(tr)<500:
            continue
        z=g[["y","end"]].copy()
        z["n_train"]=len(tr)
        z["last_train_end"]=tr.end.max()
        for key,cols in models.items():
            z[key]=fit(tr[cols].values,tr.y.values,g[cols].values)
        rows.append(z)
    return pd.concat(rows)
def score(k,z):
    end=pd.Timestamp.min
    sep=[]
    for day,g in z.iterrows():
        if day>=end:
            sep.append(g.y)
            end=g.end
    a=z.drop(columns=["y","end","n_train","last_train_end"]).sub(z.y,axis=0).pow(2)
    yr=a.groupby(a.index.year).sum()
    out=dict(id=k,asset=k,n=len(z),separated=len(sep),separated_events=int(sum(sep)),**a.mean().to_dict())
    enough=len(sep)>=100 and sum(sep)>=30 and len(yr)>=3
    good=out["Cplus"]<a.drop(columns=["Cplus","Splus"]).mean().min()
    for b in ("C","S"):
        x=b+"plus"
        def gain(h):
            return 1-h[x]/h[b]
        skill=gain(a.sum())
        omit=gain(yr.rsub(a.sum(),axis=1)).min()
        trim=paired(a[b],a[x])["omit2"]
        annual=gain(yr)
        good=good and skill>=.01 and out[x]<out[b+"m"] and (annual>0).mean()>.5 and min(omit,trim)>0 and (k!="BTCETHUSDT" or out[x]<.25)
        out.update({b+"_gain":skill,b+"_omit2":trim,b+"_minyear":omit,**{b+str(i):v for i,v in annual.items()}})
    out.update(skill=out["C_gain"],pass_screen=bool(enough and good),outcome="BLOCKED" if not enough else ("EXPLORATORY" if good else "REJECTED"))
    return out
if __name__=="__main__":
    for name in ("r206","r207","r208"):
        Path(name).mkdir(exist_ok=True)
    rows=[]
    for k,f in inputs().items():
        path="r208" if k=="BTCETHUSDT" else "r207"
        z=predict(f,"2023" if k=="SOXS" else "2024")
        z.to_csv(".local/"+path+"-"+k+".csv",lineterminator="\n")
        rows.append(score(k,z))
    a=pd.DataFrame(rows)
    write(a[~a.asset.eq("BTCETHUSDT")],"r207/scores.csv")
    write(a[a.asset.eq("BTCETHUSDT")],"r208/scores.csv")
    print(a[["asset","n","separated_events","C_gain","S_gain","C_minyear","C_omit2","outcome"]].to_string(index=False))
