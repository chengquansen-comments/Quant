from fund246 import venue,main,case,aligned,write,Path,pd,np,separate
from screen import fit
def predict(a,start=None):
    specs=dict(U=[],T=["t"],EWMA=["ew"],S0=["down"],C0=["t","dd","v","down","ew"])
    for m in ["C","S"]:
        specs[m]=specs[m+"0"]+["bin"]
        specs[m+"x"]=specs[m]+["gap"]
        specs[m+"y"]=specs[m+"0"]+["by"]
    parts=[]
    for q,g in a.groupby(a.index.to_period("Q")):
        train=a[a.end<q.start_time]
        if len(train)<500 or (start and q.start_time<pd.Timestamp(start)):continue
        z=g[["y","end","gap"]].copy()
        z["n_train"]=len(train)
        z["last"]=train.end.max()
        for k,v in specs.items():
            z[k]=fit(train[v].values,train.y.values,g[v].values)
        parts.append(z)
    return pd.concat(parts),list(specs)
def metrics(k,z,cols):
    se=separate(z)
    a=z[cols].sub(z.y,axis=0).pow(2)
    losses=a.mean()
    row=dict(id=k,asset=k,n=len(z),first=z.index[0].date(),last=z.index[-1].date(),events=int(z.y.sum()),
        separated=len(se),sep_events=int(se.y.sum()),**losses)
    ok=losses.Cx<losses.drop(["Sx","Cx"]).min() and (not k.startswith("BTCETH") or losses.Cx<.25)
    for m in ("S","C"):
        def gain(data):return 1-data[m+"x"].sum()/data[m].sum()
        annual=a.groupby(a.index.year).sum()
        by=1-annual[m+"x"]/annual[m]
        omit=min(gain(a[a.index.year!=year]) for year in annual.index)
        v=np.convolve(a[m]-a[m+"x"],np.ones(28),"valid")
        i=np.argmax(np.maximum.accumulate(v[:-28])+v[28:])+28
        j=np.argmax(v[:i-27])
        drop=gain(a.drop(a.index[np.r_[i:i+28,j:j+28]]))
        row.update({m+"_gain":gain(a),m+"_omit":omit,m+"_drop":drop,m+"_sep":gain(a.loc[se.index])})
        for yr,x in by.items():row[m+str(yr)]=x
        ok=ok and gain(a)>=.01 and len(by)>=3 and by.gt(0).mean()>.5 and min(drop,omit)>0
    enough=len(se)>=100 and se.y.sum()>=30
    row.update(skill=row["C_gain"],pass_screen=bool(ok and enough),outcome="BLOCKED" if not enough else ("EXPLORATORY" if ok else "REJECTED"))
    return row
if __name__=="__main__":
    a,files,_=venue(main)
    assert files.equals(pd.read_csv("r246/files.csv"))
    b,y=aligned(a)
    rows=[]
    for k in main+["BTCETHUSDT"]:
        z,cols=predict(case(k,b,y))
        z.to_csv(".local/r247-"+k+".csv",index_label="day")
        rows.append(metrics(k,z,cols))
    Path("r247").mkdir(exist_ok=True)
    t=pd.DataFrame(rows)
    write(t,"r247/scores.csv")
    print(t.T.to_string())
