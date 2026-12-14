from morning101 import inputs,B,pd,np,Path,write,ridge,fit,paired
from screen import prices
def releases():
    c=pd.read_csv("r156/releases.csv",parse_dates=["day"])
    assert c.day.notna().all() and c.day.between("2017-01-01","2026-10-31").all()
    assert not c.duplicated(["name","day"]).any()
    print(c.groupby("name").verified.agg(["size","sum"]))
    return c
def annotate(z,c):
    w=z.copy()
    for key in ["cpi","jobs"]:
        w[key]=w.index.isin(c.loc[c.name.eq(key)&c.verified,"day"])
    w["event"]=w.cpi|w.jobs
    unknown=c.loc[~c.verified,"day"]
    return w[~w.index.isin(unknown)]
def describe(c):
    z=pd.read_csv(".local/r102.csv",index_col=0,parse_dates=[0])
    w=pd.read_csv(".local/r137.csv",index_col=0,parse_dates=[0]).loc["2026-10-16":]
    rows=[]
    for label,g in [("old",z),*z.groupby(z.index.year),("extension",w)]:
        t=annotate(g,c)
        for key,mask in [("cpi",t.cpi),("jobs",t.jobs),("either",t.event),("neither",~t.event)]:
            a=t[mask]
            score=a[["Down","DG"]].sub(a.y,axis=0).pow(2).mean()
            rows.append(dict(period=label,release=key,n=len(a),excluded=len(g)-len(t),events=int(a.y.sum()),rate=a.y.mean(),
                 pre=a.Down.mean(),post=a.DG.mean(),change=(a.DG-a.Down).abs().mean(),
                 gain=1-score.DG/score.Down if len(a)>0 else None))
    out=pd.DataFrame(rows)
    write(out,"r157/conditional.csv")
    print(out.head(4).to_string(index=False))
def run(f,k):
    s=["down","g"]
    c=B+["g","abs_g","g2"]
    dow=pd.get_dummies(f.index.to_series().dt.dayofweek,prefix="d",dtype=float)
    a=f.join(dow).assign(y=f[k],end=f["end_"+k]).dropna(subset=c+["event","end",k])
    a=a[a.end<"2023"]
    out=[]
    for q,g in a.groupby(a.index.to_period("Q")):
        tr=a[a.end<q.start_time]
        if len(tr)<500:
            continue
        z=g[["end","y","event"]].copy()
        z["U"]=tr.y.mean()
        z["last_train_end"]=tr.end.max()
        if k=="remaining":
            z["zero"]=0.
        models={"gap":["g"],"raw_S":s,"raw_C":c}
        for name,cols in [("S",s),("C",c)]:
            models[name]=cols+list(dow.columns)
            models[name+"plus"]=cols+list(dow.columns)+["event"]
        for name,v in models.items():
            z[name]=ridge(tr,g,v) if k=="remaining" else fit(tr[v].values,tr.y.values,g[v].values)
        out.append(z)
    return pd.concat(out)
def measure(g,k):
    a=g.drop(columns=["end","y","event","last_train_end"]).sub(g.y,axis=0).pow(2)
    y=a.groupby(a.index.year).sum()
    r=dict(id=k,asset="SOXS",n=len(g),announcements=int(g.event.sum()),**a.mean().to_dict())
    enough=len(y)>=3 and r["announcements"]>=30
    if k=="risk":
        t=pd.Timestamp.min
        sep=[]
        for d,u in g.iterrows():
            if d>t:
                sep.append(u.y)
                t=u.end
        r.update(separated=len(sep),separated_events=int(sum(sep)))
        enough=enough and len(sep)>=100 and sum(sep)>=30
    else:
        enough=enough and len(a)>=500
    ok=r["Cplus"]<a.drop(columns=["Cplus","Splus"]).mean().min()
    for b in ("C","S"):
        x=b+"plus"
        def skill(d):
            return 1-d[x]/d[b]
        yearly=skill(y)
        omit=skill(y.rsub(a.sum(),axis=1)).min()
        p=paired(a[b],a[x])
        top=(a[b]-a[x])[g.event.eq(1)].nlargest(2).index
        ex=skill(a.drop(top).sum())
        gain=skill(a.sum())
        ok=ok and gain>=.01 and (yearly>0).mean()>.5 and min(omit,p["omit2"],ex)>0
        if k=="remaining":
            trim=skill(a.drop(g.y.abs().nlargest(3).index).sum())
            ok=ok and trim>0
            r[b+"_trim"]=trim
        r.update({b+"_gain":gain,b+"_omit2":p["omit2"],b+"_minyear":omit,b+"_drop_events":ex,
                 **{b+str(i):v for i,v in yearly.items()}})
    r.update(skill=r["C_gain"],pass_screen=bool(enough and ok),outcome="BLOCKED" if not enough else ("EXPLORATORY" if ok else "REJECTED"))
    return r
if __name__=="__main__":
    for n in ("r157","r158"):
        Path(n).mkdir(exist_ok=True)
    meta=releases()
    describe(meta)
    f=annotate(inputs(),meta)
    f["event"]=f.event.astype(float)
    f["g2"]=f.g**2
    rows=[]
    for key in ("risk","remaining"):
        z=run(f,key)
        z.to_csv(f".local/r158-{key}.csv",lineterminator="\n")
        rows.append(measure(z,key))
    q=pd.DataFrame(rows)
    write(q,"r158/scores.csv")
    print(q[["id","n","announcements","C_gain","S_gain","C_drop_events","outcome"]].to_string(index=False))
