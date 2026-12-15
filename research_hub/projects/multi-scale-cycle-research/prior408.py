from earlier407 import frames,cols,pd,np,Path,write,separate
from screen import fit
def forecast(start="2016",stop="2023"):
    early,current=frames()
    current=current[current.end<stop]
    out=[]
    for q,g in current[current.index>=start].groupby(lambda t:t.to_period("Q")):
        tr=current[current.end<q.start_time]
        if len(tr)<500:continue
        z=g[["y","hit","end","phase"]].copy()
        z["last"]=tr.end.max()
        z["n_train"]=len(tr)
        z["U"]=tr.y.mean()
        for m,x in [("S",["down"]),("C",cols)]:
            def solve(rows,features=x):return fit(rows[features].values,rows.y.values,g[features].values)
            z[m]=solve(tr)
            z[m+"x"]=solve(pd.concat([early,tr]))
            z[m+"old"]=solve(early)
            z[m+"drop"]=solve(pd.concat([early[early.index.year!=2008],tr]))
            z[m+"inv"]=solve(tr,["inv_"+k for k in x])
        out.append(z)
    return pd.concat(out)
def score(z):
    names=["U","S","C","Sx","Cx","Sold","Cold","Sdrop","Cdrop","Sinv","Cinv"]
    a=z[names].sub(z.y,axis=0).pow(2)
    s=separate(z)
    r=dict(id="history",asset="SOXS",n=len(z),first=z.index.min().date(),last=z.index.max().date(),
        events=int(z.y.sum()),separated=len(s),positive=int(s.y.sum()),**a.mean().to_dict())
    ok=r["Cx"]<min(r[k] for k in ["U","S","C","Sinv","Cinv","Sold","Cold"])
    for m in ["S","C"]:
        def gain(b):return 1-b[m+"x"].sum()/b[m].sum()
        diff=a[m]-a[m+"x"]
        sums=np.convolve(diff,np.ones(28),"valid")
        j=np.argmax(np.maximum.accumulate(sums[:-28])+sums[28:])+28
        i=np.argmax(sums[:j-27])
        drop=gain(a.drop(a.index[np.r_[i:i+28,j:j+28]]))
        by={str(y):gain(g) for y,g in a.groupby(a.index.year)}
        omit=min(gain(a[a.index.year!=int(y)]) for y in by)
        no08=1-r[m+"drop"]/r[m]
        unique=gain(a[z.hit.isna()|~z.hit.duplicated()])
        ok=ok and gain(a)>=.01 and min(drop,omit,no08,unique)>0 and len(by)>=3 and np.mean([v>0 for v in by.values()])>.5
        r.update({m+"_gain":gain(a),m+"_blocks":drop,m+"_year":omit,m+"_unique":unique,m+"_no08":no08,
            **{m+key:v for key,v in by.items()}})
    support=len(s)>=100 and s.y.sum()>=30
    r.update(skill=r["C_gain"],pass_screen=bool(ok and support),outcome="BLOCKED" if not support else "EXPLORATORY" if ok else "REJECTED")
    return r
if __name__=="__main__":
    Path("r408").mkdir(exist_ok=True)
    z=forecast()
    z.to_csv(".local/r408.csv",index_label="day")
    a=pd.DataFrame([score(z)])
    write(a,"r408/scores.csv")
    print(a.T.to_string())
