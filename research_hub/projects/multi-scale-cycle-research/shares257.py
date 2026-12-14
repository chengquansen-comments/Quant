from shares256 import factors,direct,Path,pd,np,write,separate
from screen import panel,fit
def forecast(f,stop="2023"):
    y,_=direct()
    z,_=panel("inverse",y)
    a=z.drop(columns="x").join(f).assign(y=y).dropna()
    a=a[a.end<stop]
    specs=dict(U=[],T=["t"],S0=["down"],C0=["t","dd","v","down","ew"])
    for m in ["S","C"]:
        specs[m]=specs[m+"0"]+["ret","absolute","common"]
        for k in ["pair","fund"]:specs[m+k]=specs[m]+[k]
        specs[m+"joint"]=specs[m]+["pair","fund"]
    rows=[]
    for q,g in a.groupby(a.index.to_period("Q")):
        tr=a[a.end<q.start_time]
        if len(tr)<500:continue
        v=g[["end","y","pair","fund"]].copy()
        v["last"]=tr.end.max()
        v["n_train"]=len(tr)
        for k,cols in specs.items():v[k]=fit(tr[cols].values,tr.y.values,g[cols].values)
        rows.append(v)
    return pd.concat(rows),list(specs)
def score(z,names,k):
    loss=z[names].sub(z.y,axis=0).pow(2)
    se=separate(z)
    mean=loss.mean()
    ok=mean["C"+k]<mean[["U","T","S0","C0","S","C"]].min()
    out=dict(id=k,asset="SOXS",n=len(z),events=int(z.y.sum()),separated=len(se),sep_events=int(se.y.sum()),
        first=z.index.min().date(),last=z.index.max().date(),**mean)
    for m in ("S","C"):
        def gain(b):return 1-b[m+k].sum()/b[m].sum()
        d=loss[m]-loss[m+k]
        sums=np.convolve(d,np.ones(28),"valid")
        j=np.argmax(np.maximum.accumulate(sums[:-28])+sums[28:])+28
        i=np.argmax(sums[:j-27])
        trimmed=gain(loss.drop(loss.index[np.r_[i:i+28,j:j+28]]))
        shock=gain(loss.drop(z[k].abs().nlargest(3).index))
        by={yr:gain(g) for yr,g in loss.groupby(loss.index.year)}
        omit=min(gain(loss[loss.index.year!=yr]) for yr in by)
        ok=ok and len(by)>=3 and gain(loss)>=.01 and min(omit,shock,trimmed)>0 and np.mean(np.array(list(by.values()))>0)>.5
        out.update({m+"_gain":gain(loss),m+"_omit":omit,m+"_drop":trimmed,m+"_shock":shock,m+"_sep":gain(loss.loc[se.index])})
        out.update({m+str(yr):x for yr,x in by.items()})
    support=len(se)>=100 and se.y.sum()>=30
    out.update(skill=out["C_gain"],pass_screen=bool(ok and support),outcome="BLOCKED" if not support else "EXPLORATORY" if ok else "REJECTED")
    return out
if __name__=="__main__":
    Path("r257").mkdir(exist_ok=True)
    z,names=forecast(factors()[0])
    z.to_csv(".local/r257.csv",index_label="day")
    m=pd.DataFrame([score(z,names,k) for k in ("fund","pair")])
    write(m,"r257/scores.csv")
    print(m.T.to_string())
