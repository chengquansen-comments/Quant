from validate295 import assess,ridge,pd,np,Path,write
def forecast():
    f=pd.read_csv(".local/r317-SOXS.csv",index_col=0,parse_dates=[0])
    f=f[f.index<"2025"]
    f["lastmonth"]=(f.index.month%3==0).astype(float)
    controls=["fed","lastmonth"]
    for tag,v in [("w",f.index.dayofweek),("m",np.minimum(3,(f.index.day-1)//7))]:
        z=pd.get_dummies(v,prefix=tag,dtype=float)
        z.index=f.index
        f=f.join(z)
        controls+=list(z.columns)
    for key in ["y","whole","up"]:
        for n,h in [(1,1),(5,4),(21,15)]:f[key+str(n)]=f[key].shift().rolling(n,min_periods=h).mean()
    a=f.drop(columns=["y","whole","down","gap"]).rename(columns={"up":"y"}).dropna()
    out=[]
    for q,g in a.groupby(a.index.to_period("Q")):
        tr=a[a.index<q.start_time]
        if len(tr)<500:continue
        z=g[["y","scheduled"]].copy()
        z["U"]=tr.y.mean()
        z["W"]=tr.groupby(tr.index.dayofweek).y.mean().reindex(g.index.dayofweek).values
        z["A"]=g.scheduled.map(tr.groupby("scheduled").y.mean())
        z["zero"]=0.
        for m,markets in [("S",["up","y"]),("C",["up","y","whole"])]:
            cols=[key+str(n) for key in markets for n in (1,5,21)]+controls
            for tag,extra in [("",[]),("x",["scheduled"])]:
                z[m+tag]=ridge(tr,g,cols+extra)
        out.append(z)
    return pd.concat(out)
if __name__=="__main__":
    Path("r318").mkdir(exist_ok=True)
    u=forecast()
    u.to_csv(".local/r318.csv",index_label="day")
    rows=[]
    for mode,z in [("positive",u.clip(lower=0)),("raw",u)]:
        a=assess(z)
        q=z.drop(z.y.nlargest(3).index)
        row=dict(id="up",asset="SOXS",mode=mode,n=len(z),events=int(z.scheduled.sum()),**a["loss"],zero=z.y.pow(2).mean())
        ok=row["Cx"]<row["zero"] and all(s.split("-")[-1] in ["3","6","28","84"] for s in a["failure"])
        for m in ["S","C"]:
            t=a["tests"][m+"_28"]
            trim=1-(q[m+"x"]-q.y).pow(2).sum()/(q[m]-q.y).pow(2).sum()
            ok=ok and trim>0
            row.update({m+"_gain":t["skill"],m+"_mae":t["mae"],m+"_omit":t["omit"],m+"_trim":trim,
                m+"_drop":t["drop"],m+"_event":a["tests"][m+"_3"]["skill"],m+"_ordinary":t["ordinary"]})
        support=a["meetings"]>=30 and z.index.year.nunique()>=3
        row.update(skill=row["C_gain"],pass_screen=bool(ok and support),outcome="EXPLORATORY" if ok and support else "REJECTED" if support else "BLOCKED")
        rows.append(row)
    b=pd.DataFrame(rows)
    write(b.iloc[:1],"r318/scores.csv")
    write(b.iloc[1:],"r318/raw.csv")
    print(b[["mode","n","events","S_gain","C_gain","C_mae","C_event","C_drop","C_trim","outcome"]].to_string(index=False))
