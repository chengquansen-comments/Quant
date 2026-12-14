from minute173 import local,monthly,pd,np,write,Path,lock
from calendar28 import data,ridge,C,HAR
from validate30 import paired

def raw(k):
    x=pd.read_csv(local/(k+".csv"),index_col=0,parse_dates=[0])
    lock(x,"r174/"+k+".json")
    chunks=[]
    for row in pd.read_csv("r173/pages.csv").itertuples():
        if row.symbol==k:
            m,digest=monthly(k,row.month)
            assert digest==row.sha
            chunks.append(m)
    t=pd.concat(chunks).reindex(pd.date_range("2020-01-01",periods=1440*len(x),freq="min"))
    valid=x.rv.notna().values
    p=t[4].values.reshape(-1,1440)[valid,4::5]
    op=t[1].values.reshape(-1,1440)[valid,0]
    r=np.diff(np.log(np.column_stack([op,p])),axis=1)
    v=(r**2).reshape(len(r),3,96).sum(axis=2)
    assert (v>0).all()
    assert np.allclose(.5*np.log(v.sum(axis=1)),x.rv.dropna().values,rtol=0,atol=1e-11)
    block=pd.DataFrame(v,index=x.index[valid],columns=["a","b","c"]).reindex(x.index)
    return x.rv,block

def create(k):
    rv,w=raw(k)
    total=w.sum(axis=1,min_count=3)
    share=w.div(total,axis=0)
    daily=rv.index
    summary=[]
    for y,g in share.groupby(share.index.year):
        for key,mask in [("weekend",g.index.dayofweek>=5),("weekday",g.index.dayofweek<5)]:
            z=g[mask].dropna()
            summary.append(dict(asset=k,year=y,group=key,n=len(z),first=z.a.mean(),middle=z.b.mean(),last=z.c.mean(),
                  upper=z.c.quantile(.90)))
    g=data(k)
    f=g[["t","dd","v","down","ew","today"]].rename(columns={"today":"range"}).reindex(daily)
    f["today"]=rv
    f["mean7"]=rv.rolling(7).mean()
    f["mean30"]=rv.rolling(30).mean()
    f["end"]=daily+pd.Timedelta(days=1)
    f["weekend"]=f.end.dt.dayofweek.ge(5).astype(float)
    f["first"]=share.a
    f["last"]=share.c
    f=f.join(np.log(w)*.5)
    f=f.join(pd.get_dummies(f.end.dt.dayofweek,prefix="dow",dtype=float))
    f["y"]=rv.shift(-1)
    eligible=f.drop(columns=["y"]).notna().all(axis=1)
    print(k,"valid input days",int(eligible.sum()),"missing labels",int((eligible&f.y.isna()).sum()))
    return f,summary
def predict(f,start="2020",stop="2024"):
    a=f[f.end<stop].dropna()
    d=["dow_"+str(j) for j in range(7)]
    out=[]
    for q,g in a[a.index>=start].groupby(lambda t:t.to_period("Q")):
        tr=a[a.end<q.start_time]
        if len(tr)<500:
            continue
        z=g[["y","end","today","weekend"]].copy()
        z["n_train"]=len(tr)
        z["last_train_end"]=tr.end.max()
        for b,cols in [("C",C+["range"]),("HAR",HAR)]:
            for key,v in [("",[]),("early",["first"]),("late",["last"]),("all",["a","b","c"])]:
                z[b+key]=ridge(tr,g,cols+d+v)
        out.append(z)
    return pd.concat(out)
def score(k,z):
    a=z.drop(columns=["end","weekend","y","n_train","last_train_end"]).sub(z.y,axis=0).pow(2)
    year=a.groupby(a.index.year).sum()
    day=a.groupby(z.weekend).sum()
    r=dict(id=k,asset=k,n=len(z),first=z.index[0].date(),last=z.index[-1].date(),**a.mean().to_dict())
    good=len(year)>=3
    for b in ("C","HAR"):
        x=b+"late"
        def gain(t):
            return 1-t[x]/t[b]
        annual=gain(year)
        omit=gain(year.rsub(a.sum(),axis=1)).min()
        p=paired(a[b],a[x])
        skill=gain(a.mean())
        good=good and skill>=.01 and (annual>0).mean()>.5 and min(omit,p["omit2"])>0 and gain(day).min()>=-.01 and r[x]<min(r["today"],r[b+"early"])
        r.update({b+"_gain":skill,b+"_omit2":p["omit2"],b+"_min_year":omit,b+"_weekend":gain(day)[1.],
            b+"_weekday":gain(day)[0.],b+"_vs_full":1-r[x]/r[b+"all"],**{b+str(y):v for y,v in annual.items()}})
    r.update(skill=r["C_gain"],pass_screen=bool(good))
    return r
if __name__=="__main__":
    for folder in ("r200","r201"):
        Path(folder).mkdir(exist_ok=True)
    rows=[]
    checks=[]
    for k in ["BTCUSDT","ETHUSDT"]:
        f,s=create(k)
        checks+=s
        z=predict(f)
        z.to_csv(".local/r201-"+k+".csv",lineterminator="\n")
        rows.append(score(k,z))
    write(pd.DataFrame(checks),"r200/contributions.csv")
    a=pd.DataFrame(rows)
    write(a,"r201/scores.csv")
    print(a[["asset","n","C_gain","C_vs_full","HAR_gain","C_min_year","C_omit2","pass_screen"]].to_string(index=False))
