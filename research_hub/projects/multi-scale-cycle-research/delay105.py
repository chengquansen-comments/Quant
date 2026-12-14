from morning101 import B,inputs,fit,paired,np,pd,write,Path
from premarket99 import ROOT,observations,json,hashlib
from screen import prices
def make():
    f=inputs().copy()
    p=observations()
    f["weighted"]=np.log(p.c/p.vw).where(p.vw.between(p.l*(1-1e-6),p.h*(1+1e-6)))
    f["g2"]=f.g**2
    f["n"]=p.n
    pages=json.loads((ROOT/"manifest.json").read_bytes())["pages"]
    rows=[]
    for entry in pages:
        b=(ROOT/entry["path"]).read_bytes()
        assert hashlib.sha256(b).hexdigest()==entry["sha256"]
        rows.extend(json.loads(b)["bars"]["SOXS"])
    a=pd.DataFrame(rows).drop_duplicates()
    t=pd.to_datetime(a.t,utc=True).dt.tz_convert("America/New_York")
    a["day"]=t.dt.tz_localize(None).dt.normalize()
    a["minute"]=60*t.dt.hour+t.dt.minute
    for m,name in [(510,"early"),(525,"mid")]:
        v=a[a.minute.eq(m)].set_index("day")
        f[name]=np.log(v.c.where(v.n.gt(0)&v.c.between(v.l,v.h))/prices["SOXS"].shift())
    return f.assign(y=f.risk,end=f.end_risk).dropna(subset=B+["g","y","end"])
def estimate(f,models,start,stop):
    a=f.dropna(subset=list(set(sum(list(models.values()),[]))))
    a=a[a.end<stop]
    rows=[]
    for q,g in a[a.index>=start].groupby(lambda t:t.to_period("Q")):
        tr=a[a.end<q.start_time]
        if len(tr)<500:
            continue
        z=g[["end","y"]].copy()
        for key,cols in models.items():
            z[key]=fit(tr[cols].values,tr.y.values,g[cols].values)
        rows.append(z)
    return pd.concat(rows)
def stress(f):
    models={"B":B,"Down":["down"]}
    for name in ["early","mid","g"]:
        models["B"+name]=B+[name]
        models["D"+name]=["down",name]
    z=estimate(f,models,"2023","2027")
    rows=[]
    for year,g in [("all",z),*z.groupby(z.index.year)]:
        a=g.drop(columns=["end","y"]).sub(g.y,axis=0).pow(2).mean()
        for j in ["early","mid","g"]:
            rows.append(dict(year=year,close={"early":"08:45","mid":"09:00","g":"09:15"}[j],n=len(g),
                gain_B=1-a["B"+j]/a.B,gain_Down=1-a["D"+j]/a.Down))
    out=pd.DataFrame(rows)
    write(out,"r104/delay.csv")
    print(out.head(3).to_string(index=False))
    main=pd.read_csv(".local/r102.csv",index_col="day",parse_dates=["day"])
    cuts=[]
    for period,g in main.groupby(main.index.to_period("Q")):
        tr=f[f.end<period.start_time]
        assert g.n_train.eq(len(tr)).all()
        cuts.append(dict(quarter=str(period),train_lower=tr.n.quantile(.25),minimum=f.loc[g.index,"n"].min()))
        main.loc[g.index,"low"]=f.loc[g.index,"n"].le(tr.n.quantile(.25)).astype(float)
    write(pd.DataFrame(cuts),"r104/cutoffs.csv")
    subset=[]
    for low,g in main.groupby("low"):
        a=g[["B","BG","Down","DG"]].sub(g.y,axis=0).pow(2).mean()
        subset.append(dict(lower_quartile=bool(low),n=len(g),events=int(g.y.sum()),
            gain_B=1-a.BG/a.B,gain_Down=1-a.DG/a.Down))
    write(pd.DataFrame(subset),"r104/activity.csv")
    print(subset)
    coverage=f.groupby(f.index.year).agg(valid_0915=("g","count"),valid_0900=("mid","count"),
        valid_0845=("early","count"),vwap=("weighted","count"))
    valid=prices["SOXS"].loc["2017":].index[:-4]
    coverage["possible"]=pd.Series(valid.year).value_counts()
    raw=observations().loc[valid]
    coverage["raw0915"]=raw.groupby(raw.index.year).c.count()
    coverage["missing0915"]=1-coverage.raw0915/coverage.possible
    write(coverage.reset_index(),"r104/coverage.csv")
def screen(f):
    s=["down","g"]
    c=B+["g","abs_g","g2"]
    models={"U":[],"gap":["g"],"S":s,"C":c}
    for k,cols in [("S",s),("C",c)]:
        models[k+"plus"]=cols+["weighted"]
        models[k+"n"]=cols+["activity"]
    z=estimate(f,models,"2017","2023")
    z.to_csv(".local/r105.csv",lineterminator="\n")
    a=z.drop(columns=["end","y"]).sub(z.y,axis=0).pow(2)
    y=a.groupby(a.index.year).sum()
    signs=np.sign(f.loc[z.index,"weighted"])
    samples=[]
    lim=pd.Timestamp.min
    for t,r in z.iterrows():
        if t>lim:
            lim=r.end
            samples.append(t)
    sub=z.loc[samples].groupby(signs.loc[samples]).y.agg(["size","sum"]).reindex([-1,0,1],fill_value=0)
    write(sub.reset_index(),"r105/support.csv")
    enough=len(samples)>=100 and sub["sum"].sum()>=30 and sub.loc[[-1,1],"sum"].min()>=10 and len(y)>=3
    good=a.Cplus.mean()<a.drop(columns=["Splus","Cplus"]).mean().min()
    row=dict(id="weighted",asset="SOXS",n=len(z),events=int(z.y.sum()),separated=len(samples),
        separated_events=int(sub["sum"].sum()),**a.mean().to_dict())
    for b in ["S","C"]:
        x=b+"plus"
        gain=1-row[x]/row[b]
        annual=1-y[x]/y[b]
        omit=(1-(a[x].sum()-y[x])/(a[b].sum()-y[b])).min()
        p=paired(a[b],a[x])
        good=good and gain>=.01 and row[x]<row[b+"n"] and (annual>0).mean()>.5 and min(omit,p["omit2"])>0
        row.update({b+"_gain":gain,b+"_omit2":p["omit2"],b+"_min_year":omit,**{b+str(i):v for i,v in annual.items()}})
    row.update(skill=row["C_gain"],pass_screen=bool(enough and good),
        outcome="BLOCKED" if not enough else ("EXPLORATORY" if good else "REJECTED"))
    write(pd.DataFrame([row]),"r105/scores.csv")
    print(sub,row["C_gain"],row["S_gain"],row["outcome"])
if __name__=="__main__":
    for folder in ["r104","r105"]:
        Path(folder).mkdir(exist_ok=True)
    f=make()
    stress(f)
    screen(f)
