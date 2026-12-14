from semi275 import read,frozen,np,pd,Path,write
from joint265 import dataset,ridge
def run(k,lag,t):
    d,s,c,w=dataset(frozen(),k,lag)
    controls=["rx","ry","dx","dy"]
    a=d.join(t[controls+["D"]].shift(lag)).dropna()
    a=a[a.end<"2024"]
    out=[]
    for q,g in a.groupby(a.index.to_period("Q")):
        tr=a[a.end<q.start_time]
        if len(tr)<500:continue
        z=g[["end","y"]].copy()
        for m,cols in [("S",s),("C",c)]:
            for tag,v in [("0",[]),("raw",["D"]),("",controls),("x",controls+["D"])]:
                z[m+tag]=ridge(tr,g,cols+w+v)
        out.append(z)
    b=pd.concat(out)
    ref=pd.read_csv(f".local/r{265 if k=='z' else 266}-{lag}.csv",index_col=0,parse_dates=[0])
    assert ref.index.equals(b.index)
    for m in ["S","C"]:assert max(abs(b[m+"0"]-ref[m+"full"]))<1e-12
    return b
def stats(k,z,lag):
    err=z.drop(columns=["y","end"]).sub(z.y,axis=0).abs()
    a=err.pow(2)
    row=dict(id="semi-"+k,asset="BTCETHUSDT",lag=lag,n=len(z),**a.mean().to_dict())
    for m in ["S","C"]:
        def gain(v):return 1-v[m+"x"].sum()/v[m].sum()
        d=a[m]-a[m+"x"]
        u=np.convolve(d,np.ones(28),"valid")
        i=np.argmax(np.maximum.accumulate(u[:-28])+u[28:])+28
        j=np.argmax(u[:i-27])
        drop=gain(a.drop(a.index[np.r_[i:i+28,j:j+28]]))
        omit=min(gain(a[a.index.year!=y]) for y in a.index.year.unique())
        row.update({m+"_gain":gain(a),m+"_omit":omit,m+"_drop":drop,m+"_mae":gain(err),
            m+"_raw":1-row[m+"raw"]/row[m+"0"]})
    row.update(skill=row["C_gain"],pass_screen=False,outcome="BLOCKED")
    return row
if __name__=="__main__":
    Path("r277").mkdir(exist_ok=True)
    t=read()
    out=[]
    for k in ("z","q"):
        for lag in (0,1):
            b=run(k,lag,t)
            out.append(stats(k,b,lag))
    a=pd.DataFrame(out)
    write(a[a.lag==0],"r277/scores.csv")
    write(a[a.lag==1],"r277/delay.csv")
    print(a[["id","lag","n","S_gain","C_gain","C_omit","C_drop","C_mae","C_raw"]].to_string(index=False))
