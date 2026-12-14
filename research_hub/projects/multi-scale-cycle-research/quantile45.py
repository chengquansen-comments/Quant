from policy35 import matrix,C,HAR,pd,np,Path,write,ridge
from validate30 import paired

def bound(e):
    return np.sort(e)[int(np.ceil(.9*(len(e)+1)))-1]

def compute(k,stop="2024"):
    n=365 if k.endswith("USDT") else 252
    f=matrix(k)
    days=pd.get_dummies(f.end.dt.dayofweek,prefix="d",dtype=float)
    f=f.join(days)
    earlier=[]
    results=[]
    for q,g in f[f.end<stop].groupby(lambda t:t.to_period("Q")):
        tr=f[f.end<q.start_time]
        if len(tr)<500:
            continue
        z=g[["y","end"]].copy()
        for key,cols in [("C",C),("HAR",HAR)]:
            z[key]=ridge(tr,g,cols+list(days.columns))
        if earlier:
            past=pd.concat(earlier)
            past=past[past.end<q.start_time]
            if len(past)>=n:
                assert past.end.max()<q.start_time
                v=z.copy()
                v["base"]=tr.y.quantile(.9)
                v["n_errors"]=len(past)
                v["last_error"]=past.end.max()
                for key in ("C","HAR"):
                    err=past.y-past[key]
                    v[key+"_all"]=z[key]+bound(err)
                    v[key+"_recent"]=z[key]+bound(err.iloc[-n:])
                results.append(v)
        earlier.append(z)
    return pd.concat(results)

def loss(u):
    return np.maximum(.9*u,-.1*u)
def score(k,z):
    support=[]
    res=dict(id=k,asset=k,n=len(z),first=str(z.index[0].date()),last=str(z.index[-1].date()))
    good=True
    enough=len(z)>=500 and z.index.year.nunique()>=3
    for key in ("C","HAR"):
        l=z[key+"_all"]
        s=z[key+"_recent"]
        years=[]
        for yr,g in z.groupby(z.index.year):
            row=dict(asset=k,year=yr,n=len(g),model=key)
            for col in ("base",key+"_all",key+"_recent"):
                row[col.split("_")[-1]]=int(g.y.gt(g[col]).sum())
            support.append(row)
        a=loss(z.y-l)
        b=loss(z.y-s)
        annual=a.groupby(z.index.year).sum()
        byear=b.groupby(z.index.year).sum()
        improvement=1-b.sum()/a.sum()
        omit=(1-(b.sum()-byear)/(a.sum()-annual)).min()
        blocks=paired(a,b)
        event=z.y.gt(s).sum()
        old=z.y.gt(l).mean()
        rate=event/len(z)
        enough=enough and event>=30
        good=good and improvement>=.01 and b.mean()<loss(z.y-z.base).mean() and (byear<annual).mean()>.5 and min(omit,blocks["omit2"])>0 and abs(rate-.1)<=abs(old-.1)
        res.update({key+"_"+j:v for j,v in dict(all_loss=a.mean(),recent_loss=b.mean(),skill=improvement,all_rate=old,
             recent_rate=rate,min_year=omit,omit_two=blocks["omit2"]).items()})
        res.update({key+"_"+str(y):v for y,v in (1-byear/annual).items()})
    res.update(base_loss=loss(z.y-z.base).mean(),base_rate=z.y.gt(z.base).mean(),skill=res["C_skill"],
        pass_screen=bool(good and enough),outcome="BLOCKED" if not enough else ("EXPLORATORY" if good else "REJECTED"))
    return support,res
if __name__=="__main__":
    for folder in ("r44","r45"):
        Path(folder).mkdir(exist_ok=True)
    support=[]
    rows=[]
    for k in ("BTCUSDT","ETHUSDT","SOXS","SOXX"):
        z=compute(k)
        z.to_csv(".local/r45-"+k+".csv",lineterminator="\n")
        a,b=score(k,z)
        support+=a
        rows.append(b)
    out=pd.DataFrame(rows)
    write(out,"r45/scores.csv")
    write(pd.DataFrame(support),"r44/support.csv")
    print(out[["asset","n","base_rate","C_all_rate","C_recent_rate","C_skill","HAR_skill","C_omit_two","outcome"]].to_string(index=False))
