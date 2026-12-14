from spend64 import sources,WINDOW,prices,np,pd,Path,write,connect
from signals21 import lock
from calendar28 import ridge
from collections import Counter

def records():
    market=prices["SOXX"].index
    profiles=[]
    rows=[]
    registry=pd.read_csv("r64/coverage.csv").set_index("symbol")
    for k,tag,filings,facts in sources():
        assert registry.loc[k,"input_hash"]==tag[2]
        a=facts["facts"]["us-gaap"]
        count=Counter()
        profile=dict(asset=k)
        if "InterestExpense" not in a:
            profiles.append(dict(**profile,tag_missing=1))
            continue
        keys=["accn","filed","form","fp","start","end"]
        def field(name,col):
            g=pd.DataFrame(a[name]["units"]["USD"])
            return g[g.form.isin(["10-K","10-Q"])][keys+["val"]].drop_duplicates().rename(columns={"val":col})
        x=field("InterestExpense","i")
        z=field("OperatingIncomeLoss","op")
        b=x.merge(z,on=keys)
        b["days"]=(pd.to_datetime(b.end)-pd.to_datetime(b.start)).dt.days+1
        profile["interest_reports"]=x.accn.nunique()
        profile["common_reports"]=b.accn.nunique()
        for id,g in b.groupby("accn"):
            if id not in filings.index:
                count["no_link"]+=1
                continue
            f=filings.loc[id]
            assert g.filed.eq(f.filingDate).all() and g.form.eq(f.form).all()
            t=pd.to_datetime(f.acceptanceDateTime,utc=True,errors="coerce")
            if pd.isna(t):
                count["no_time"]+=1
                continue
            known=max(t.tz_localize(None).normalize(),pd.Timestamp(f.filingDate))
            pos=market.searchsorted(known,side="right")+2
            if known<market[0] or pos>=len(market):
                count["outside"]+=1
                continue
            if g.fp.nunique()!=1 or g.fp.iloc[0] not in WINDOW:
                count["period"]+=1
                continue
            lo,hi=WINDOW[g.fp.iloc[0]]
            u=g[g.days.between(lo,hi)]
            curr=u[u.end.eq(f.reportDate)]
            if len(curr)!=1:
                count["period"]+=1
                continue
            curr=curr.iloc[0]
            old=u[(pd.Timestamp(curr.end)-pd.to_datetime(u.end)).dt.days.between(350,380)&(u.days-curr.days).abs().le(8)]
            if len(old)!=1 or min(curr.i,old.iloc[0].i)<=0:
                count["prior_or_interest"]+=1
                continue
            old=old.iloc[0]
            value=np.arcsinh(curr.op/curr.i)-np.arcsinh(old.op/old.i)
            rows.append(dict(symbol=k,accn=id,origin=market[pos],x=value,loss=curr.op<0))
            count["accepted"]+=1
        assert sum(count.values())==profile["common_reports"]
        profiles.append(dict(**profile,**count))
    data=pd.DataFrame(rows).sort_values(["origin","symbol"])
    assert not data.duplicated(["origin","symbol"]).any()
    write(pd.DataFrame(profiles).fillna(0),"r80/coverage.csv")
    write(data.assign(sign=np.sign(data.x)).drop(columns="x"),"r80/events.csv")
    print(len(data),pd.crosstab(data.symbol,np.sign(data.x)))
    return data

def model(records):
    d=connect("bars")
    a=d.sql("""select session,symbol,close from bars where source='alpaca' and market='us_equity'
        and symbol in ('ADI','AMD','AVGO','MU','NVDA','ON','TXN') and adjustment='split'
        and interval='1d' and quality='PASS' order by session,symbol""").df().drop_duplicates()
    a["day"]=pd.to_datetime(a.session)
    a=a.pivot(index="day",columns="symbol",values="close").reindex(prices["SOXX"].index)
    lock(a,"r65/input.json")
    rows=[]
    for k,g in records.groupby("symbol"):
        p=np.log(a[k]/prices["SOXX"])
        def log_rms(n):
            return .5*np.log(p.diff().pow(2).rolling(n).mean())
        f=pd.DataFrame(dict(v=log_rms(21),v63=log_rms(63),t=p.diff(63),
            end=p.index.to_series().shift(-21),y=log_rms(21).shift(-21)))
        rows.append(g.set_index("origin").join(f))
    f=pd.concat(rows).dropna().sort_index(kind="stable")
    firms=pd.get_dummies(f.symbol,prefix="firm",dtype=float)
    f=pd.concat([f,firms],axis=1)
    parts=[]
    for q,g in f.groupby(f.index.to_period("Q")):
        tr=f[f.end<q.start_time]
        if len(tr)<60 or tr.symbol.nunique()<5:
            continue
        z=g[["y","v","symbol","x","loss"]].copy()
        z["U"]=tr.y.mean()
        z["train"]=len(tr)
        for b,cols in [("S",["v"]),("C",["v","v63","t"]+firms.columns.tolist())]:
            z[b]=ridge(tr,g,cols)
            z[b+"plus"]=ridge(tr,g,cols+["x"])
        parts.append(z)
    return pd.concat(parts)
if __name__=="__main__":
    for folder in ["r80","r81"]:
        Path(folder).mkdir(exist_ok=True)
    z=model(records())
    z.to_csv(".local/r81.csv",lineterminator="\n")
    a=z[["S","C","Splus","Cplus","U","v"]].sub(z.y,axis=0).pow(2)
    quarters=a.groupby(z.index.to_period("Q")).sum()
    years=a.groupby(z.index.year).sum()
    by=a.groupby(z.symbol).sum()
    detail=z.groupby("symbol").agg(n=("x","size"),positive=("x",lambda v:(v>0).sum()),negative=("x",lambda v:(v<0).sum()),loss=("loss","sum"))
    rows=[]
    for k in ("S","C"):
        x=k+"plus"
        def skill(m):
            return 1-m[x]/m[k]
        best=(quarters[k]-quarters[x]).nlargest(2).index
        detail[k]=skill(by)
        rows.append(dict(model=k,n=len(z),max_train=z.train.max(),base=a[k].mean(),candidate=a[x].mean(),mean=a.U.mean(),simple=a.v.mean(),
            gain=skill(a.sum()),worst_issuer_out=skill(by.rsub(a.sum(),axis=1)).min(),omit_two=skill(quarters.drop(best).sum()),
            **{str(i):v for i,v in skill(years).items()}))
    write(detail.reset_index(),"r81/issuers.csv")
    write(pd.DataFrame(rows),"r81/diagnosis.csv")
    print(detail,pd.DataFrame(rows).to_string(index=False))
