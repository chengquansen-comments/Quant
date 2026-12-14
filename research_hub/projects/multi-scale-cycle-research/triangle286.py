from triangle284 import frozen,Path,write,pd,np
from joint265 import frozen as targets,dataset,ridge
def scores(k,lag,src,mode):
    d,s,c,w=dataset(targets(),k,lag)
    new=src[["direct","inactive","legs","qspot",mode]].shift(lag)
    a=d[d.end<"2024"].join(new).dropna()
    controls=["direct","inactive","legs","qspot"]
    cols=[]
    for m,base in [("S",s),("C",c)]:
        for tag,adds in [("0",[]),("count",controls[:3]),("raw",[mode]),("",controls),("x",controls+[mode])]:
            cols.append((m+tag,base+w+adds))
    out=[]
    for q,g in a.groupby(a.index.to_period("Q")):
        tr=a[a.end<q.start_time]
        if len(tr)<500:continue
        z=g[["y","end"]].copy()
        for name,v in cols:
            v=[key for key in v if tr[key].nunique()>1]
            z[name]=ridge(tr,g,v)
        out.append(z)
    return pd.concat(out)
def metrics(k,lag,b,mode):
    err=b.drop(columns=["y","end"]).sub(b.y,axis=0).abs()
    loss=err.pow(2)
    rows=dict(id="triangle-"+k,asset="BTCETHUSDT",source=mode,lag=lag,n=len(b),years=b.index.year.nunique(),
        first=b.index[0].date(),last=b.index[-1].date(),**loss.mean().to_dict())
    for m in ["S","C"]:
        def gain(v):return 1-v[m+"x"].sum()/v[m].sum()
        delta=loss[m]-loss[m+"x"]
        v=np.convolve(delta,np.ones(28),"valid")
        i=np.argmax(np.maximum.accumulate(v[:-28])+v[28:])+28
        j=np.argmax(v[:i-27])
        drop=gain(loss.drop(loss.index[np.r_[i:i+28,j:j+28]]))
        omit=min(gain(loss[loss.index.year!=y]) for y in loss.index.year.unique())
        rows.update({m+"_gain":gain(loss),m+"_mae":gain(err),m+"_omit":omit,m+"_drop":drop,
            m+"_raw":1-rows[m+"raw"]/rows[m+"0"]})
    assert rows["years"]<3
    rows.update(skill=rows["C_gain"],pass_screen=False,outcome="BLOCKED")
    return rows
if __name__=="__main__":
    Path("r286").mkdir(exist_ok=True)
    src=frozen()
    rows=[]
    for k in ("z","q"):
        for lag in (0,1):
            for mode in ("gap","traded"):
                z=scores(k,lag,src,mode)
                z.to_csv(f".local/r286-{k}-{lag}-{mode}.csv",index_label="day")
                rows.append(metrics(k,lag,z,mode))
    b=pd.DataFrame(rows)
    mask=b.lag.eq(0)&b.source.eq("gap")
    write(b[mask],"r286/scores.csv")
    write(b[~mask],"r286/checks.csv")
    print(b[["id","source","lag","n","S_gain","C_gain","C_mae","C_drop","C_omit","C_raw"]].to_string(index=False))
