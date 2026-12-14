from joint264 import frozen,pd,np,write,Path
from calendar28 import ridge
def dataset(f,k,lag):
    d=pd.DataFrame(index=f.index)
    for var in [k,"btc","eth","q" if k=="z" else "z"]:
        for j in [1,7,30]:
            d[var+str(j)]=f[var].rolling(j).mean().shift(lag)
    s=list(d.columns[:3])
    c=list(d.columns)
    d["y"]=f[k].shift(-1)
    d["end"]=d.index+pd.Timedelta(days=1)
    d["weekend"]=d.end.dt.dayofweek.ge(5).astype(float)
    d["priorweek"]=f[k].shift(6)
    w=pd.get_dummies(d.end.dt.dayofweek,prefix="dow",dtype=float)
    return d.join(w).dropna(),s,c,list(w.columns)
def predict(f,k,lag,start="2020",stop="2024"):
    d,s,c,w=dataset(f,k,lag)
    d=d[d.end<stop]
    out=[]
    for q,g in d[d.index>=start].groupby(lambda t:t.to_period("Q")):
        tr=d[d.end<q.start_time]
        if len(tr)<500:continue
        a=g[["end","y","priorweek"]].copy()
        a["last"]=tr.end.max()
        a["n_train"]=len(tr)
        a["U"]=tr.y.mean()
        a["latest"]=g[k+"1"]
        for m,cols in [("S",s),("C",c)]:
            for tag,add in [("",[]),("full",w),("weekend",["weekend"])]:
                a[m+tag]=ridge(tr,g,cols+add)
        out.append(a)
    return pd.concat(out)
def stats(k,z,lag,tag):
    cols=["U","latest","priorweek","S","C","Sfull","Cfull","Sweekend","Cweekend"]
    mae=z[cols].sub(z.y,axis=0).abs()
    a=mae**2
    losses=a.mean()
    row=dict(id=k+"-"+tag,asset="BTCETHUSDT",target=k,version=tag,lag=lag,n=len(z),
        first=z.index[0].date(),last=z.index[-1].date(),**losses)
    ok=losses["C"+tag]<losses[cols[:5]].min()
    for m in ["S","C"]:
        x=m+tag
        def gain(v):return 1-v[x].sum()/v[m].sum()
        delta=a[m]-a[x]
        v=np.convolve(delta,np.ones(28),"valid")
        i=np.argmax(np.maximum.accumulate(v[:-28])+v[28:])+28
        j=np.argmax(v[:i-27])
        drop=gain(a.drop(a.index[np.r_[i:i+28,j:j+28]]))
        trim=gain(a.drop(delta.nlargest(3).index))
        years={y:gain(g) for y,g in a.groupby(a.index.year)}
        omit=min(gain(a[a.index.year!=y]) for y in years)
        ok=ok and gain(a)>=.01 and min(trim,omit,drop,gain(mae))>0 and len(years)>=3 and np.mean(np.array(list(years.values()))>0)>.5
        row.update({m+"_gain":gain(a),m+"_abs":gain(mae),m+"_omit":omit,m+"_drop":drop,m+"_trim":trim})
        row.update({m+str(y):u for y,u in years.items()})
    row.update(skill=row["C_gain"],pass_screen=bool(ok))
    return row
if __name__=="__main__":
    f=frozen()
    for n,k in [(265,"z"),(266,"q")]:
        Path(f"r{n}").mkdir(exist_ok=True)
        rows=[]
        for lag in [0,1]:
            z=predict(f,k,lag)
            z.to_csv(f".local/r{n}-{lag}.csv",index_label="day")
            for tag in ["full","weekend"]:rows.append(stats(k,z,lag,tag))
        a=pd.DataFrame(rows)
        write(a[a.lag==0],f"r{n}/scores.csv")
        write(a[a.lag==1],f"r{n}/delay.csv")
        print(a[["target","version","lag","n","S_gain","C_gain","C_abs","C_drop","C_omit","pass_screen"]].to_string(index=False))
