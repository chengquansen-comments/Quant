from volume236 import inputs,separate,direct,pd,np,write,Path
from screen import panel,fit
def predict(t):
    y,_=direct()
    a,_=panel("inverse",y)
    a["y"]=y
    a=a.drop(columns="x").join(t).dropna()
    specs=dict(U=[],T=["t"],S0=["down"],C0=["t","dd","v","down","ew"])
    controls=["QQQ_cash","SOXX_cash","QQQ"]
    for m in ["S","C"]:
        specs[m]=specs[m+"0"]+controls
        specs[m+"x"]=specs[m]+["SOXX"]
    rows=[]
    for q,test in a.groupby(a.index.to_period("Q")):
        tr=a[a.end<q.start_time]
        if len(tr)<500:continue
        z=test[["y","end","SOXX"]].copy()
        z["n_train"]=len(tr)
        z["last"]=tr.end.max()
        for name,cols in specs.items():
            z[name]=fit(tr[cols].to_numpy(),tr.y.to_numpy(),test[cols].to_numpy())
        rows.append(z)
    return pd.concat(rows),list(specs)
def evaluate(z,cols):
    loss=z[cols].sub(z.y,axis=0).pow(2)
    s=separate(z)
    av=loss.mean()
    row=dict(id="OPTION-SHARE",asset="SOXS",n=len(z),events=int(z.y.sum()),separated=len(s),
        separated_events=int(s.y.sum()),first=z.index[0].date(),last=z.index[-1].date(),**av)
    ok=av.Cx<av.drop(["Sx","Cx"]).min()
    for m in ["S","C"]:
        def gain(a): return 1-a[m+"x"].sum()/a[m].sum()
        annual=loss.groupby(loss.index.year).sum()
        by=1-annual[m+"x"]/annual[m]
        omit=min(gain(loss[loss.index.year!=y]) for y in by.index)
        blocks=np.arange(len(loss))//28
        top=(loss[m]-loss[m+"x"]).groupby(blocks).sum().nlargest(2).index
        drop=gain(loss[~np.isin(blocks,top)])
        row[m+"_skill"]=gain(loss)
        row[m+"_omit"]=omit
        row[m+"_drop"]=drop
        row[m+"_separate"]=gain(loss.loc[s.index])
        for y,x in by.items():row[m+str(y)]=x
        ok=ok and gain(loss)>=.01 and len(by)>=3 and by.gt(0).mean()>.5 and min(omit,drop)>0
    support=len(s)>=100 and s.y.sum()>=30
    row.update(skill=row["C_skill"],pass_screen=bool(ok and support),outcome="BLOCKED" if not support else ("EXPLORATORY" if ok else "REJECTED"))
    return row
if __name__=="__main__":
    t,_,_=inputs()
    z,cols=predict(t.loc[:"2022-12-31"])
    z=z[z.end<pd.Timestamp("2023")]
    z.to_csv(".local/r237.csv",index_label="day")
    a=pd.DataFrame([evaluate(z,cols)])
    print(a.T.to_string())
    Path("r237").mkdir(exist_ok=True)
    write(a,"r237/scores.csv")
