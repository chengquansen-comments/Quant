from dispersion327 import pd,np,Path,write,lock
from calendar28 import ridge
def forecasts(k,start="2020",stop="2025"):
    v=pd.read_csv(".local/r327.csv",parse_dates=[0],index_col=0)
    lock(v,"r327/input.json")
    v["y"]=v[k]
    day=pd.get_dummies(v.index.dayofweek,prefix="dow",dtype=float)
    day.index=v.index
    a=v.join(day)
    s=["g","abs","scheduled","fed"]+list(day.columns)
    for j,m in [(1,1),(5,4),(21,15)]:
        col="lag"+str(j)
        a[col]=a.y.shift().rolling(j,min_periods=m).mean()
        s.append(col)
    c=s+["down","t","dd","ew","v"]
    more=[[],["SOXS"],["SOXS","SOXL","SPY"],["SOXS","SOXL","SPY","crypto"]]
    f=a[a.index<stop].dropna(subset=c+more[-1]+["y"])
    rows=[]
    for q,g in f[f.index>=start].groupby(f[f.index>=start].index.to_period("Q")):
        tr=f[f.index<q.start_time]
        if len(tr)<500:continue
        z=g[["y","scheduled"]].copy()
        z["n_train"]=len(tr)
        z["last"]=tr.index.max()
        z["U"]=tr.y.mean()
        z["gap"]=ridge(tr,g,["g","abs"])
        for tag,cols in [("S",s),("C",c)]:
            for j,add in enumerate(more):
                val=ridge(tr,g,cols+add)
                z[tag+str(j)]=val if k=="range" else np.maximum(val,0)
        if k!="range":z["gap"]=z.gap.clip(lower=0)
        rows.append(z)
    return pd.concat(rows)
def summary(k,z,j):
    cols=["U","gap"]+[m+str(h) for m in ("S","C") for h in range(j+1)]
    mae=z[cols].sub(z.y,axis=0).abs()
    loss=mae**2
    av=loss.mean()
    good=av["C"+str(j)]<min(av.drop(["C"+str(j),"S"+str(j)]))
    out=dict(asset="SOXS",id=k+"-"+str(j),n=len(z),events=int(z.scheduled.sum()),first=z.index[0].date(),last=z.index[-1].date(),
        U=av.U,gap=av.gap)
    for m in ("S","C"):
        b=m+str(j-1)
        x=m+str(j)
        def gain(v):return 1-v[x].sum()/v[b].sum()
        diff=loss[b]-loss[x]
        u=np.convolve(diff,np.ones(28),"valid")
        i=np.argmax(np.maximum.accumulate(u[:-28])+u[28:])+28
        h=np.argmax(u[:i-27])
        drop=gain(loss.drop(loss.index[np.r_[i:i+28,h:h+28]]))
        trim=gain(loss.drop((z.y-z.U).abs().nlargest(3).index))
        ages={str(y):gain(g) for y,g in loss.groupby(loss.index.year)}
        omit=min(gain(loss[loss.index.year!=int(y)]) for y in ages)
        good=good and gain(loss)>=.01 and min(gain(mae),drop,trim,omit)>0 and np.mean(np.array(list(ages.values()))>0)>.5
        out.update({m+"_gain":gain(loss),m+"_mae":gain(mae),m+"_base":av[b],m+"_ext":av[x],
            m+"_drop":drop,m+"_trim":trim,m+"_omit":omit,**{m+y:v for y,v in ages.items()}})
    enough=len(ages)>=3
    out.update(skill=out["C_gain"],pass_screen=bool(good and enough),outcome="BLOCKED" if not enough else "EXPLORATORY" if good else "REJECTED")
    return out
if __name__=="__main__":
    for n,k in [(328,"range"),(329,"rise"),(329,"weighted"),(329,"nominal")]:
        Path(f"r{n}").mkdir(exist_ok=True)
        z=forecasts(k)
        z.to_csv(f".local/r{n}-{k}.csv",index_label="day")
        a=pd.DataFrame([summary(k,z,j) for j in (1,2,3)])
        write(a,f"r{n}/"+("scores.csv" if k in ["range","rise"] else k+".csv"))
        print(a[["id","n","S_gain","C_gain","C_mae","C_drop","C_omit","outcome"]].round(5).to_string(index=False))
