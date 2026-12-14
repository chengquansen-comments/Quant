from notices307 import pd,np,Path,write,assets,events,lock
from validate295 import ridge,assess
def predict(k,cal,stop="2025",start="2020"):
    x=pd.read_csv(f".local/r307-{k}.csv",parse_dates=[0],index_col=0)
    lock(x,f"r307/{k}.json")
    a=cal.join(x)
    for key in ["y","whole"]:
        for n,h in [(1,1),(5,4),(21,15)]:a[key+str(n)]=a[key].shift().rolling(n,min_periods=h).mean()
    a["quarter_end"]=(a.index.month%3==0).astype(float)
    controls=["fed","quarter_end"]
    for tag,g in [("dow",a.index.dayofweek),("bin",np.minimum((a.index.day-1)//7,3))]:
        v=pd.get_dummies(g,prefix=tag,dtype=float)
        v.index=a.index
        controls+=list(v.columns)
        a=a.join(v)
    d=a.drop(columns="whole").dropna()
    d=d[d.index<stop]
    out=[]
    for q,g in d[d.index>=start].groupby(lambda t:t.to_period("Q")):
        tr=d[d.index<q.start_time]
        if len(tr)<500:continue
        z=g[["y","scheduled","cpi","jobs"]].copy()
        z["n_train"]=len(tr)
        z["last"]=tr.index.max()
        z["U"]=tr.y.mean()
        z["A"]=g.scheduled.map(tr.groupby("scheduled").y.mean())
        z["W"]=tr.groupby(tr.index.dayofweek).y.mean().reindex(g.index.dayofweek).values
        for m,markets in [("S",["y"]),("C",["y","whole"])]:
            cols=[key+str(t) for key in markets for t in (1,5,21)]+controls
            z[m]=ridge(tr,g,cols)
            z[m+"x"]=ridge(tr,g,cols+["scheduled"])
        out.append(z)
    return pd.concat(out)
if __name__=="__main__":
    cal=events()
    rows=[]
    for k in assets:
        z=predict(k,cal)
        z.to_csv(f".local/r308-{k}.csv",index_label="day")
        r=assess(z)
        ok=not [u for u in r["failure"] if u.split("-")[-1] not in ["3","6","28","84"]]
        support=r["meetings"]>=30 and len(z.index.year.unique())>=3
        row=dict(asset=k,id=k,n=len(z),events=r["meetings"],skill=r["tests"]["C_28"]["skill"],
            pass_screen=bool(ok and support),outcome="BLOCKED" if not support else "EXPLORATORY" if ok else "REJECTED",**r["loss"])
        for m in ["S","C"]:
            t=r["tests"][m+"_28"]
            row.update({m+"_gain":t["skill"],m+"_mae":t["mae"],m+"_event":r["tests"][m+"_3"]["skill"],
                m+"_drop":t["drop"],m+"_omit":t["omit"],m+"_ordinary":t["ordinary"],m+"_trim":t["trim"]})
        rows.append(row)
    a=pd.DataFrame(rows)
    write(a,"r308/scores.csv")
    print(a[["asset","n","events","S_gain","C_gain","C_event","C_ordinary","C_omit","C_drop","outcome"]].to_string(index=False))
