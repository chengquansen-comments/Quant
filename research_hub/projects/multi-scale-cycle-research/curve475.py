"""US-CURVE 1.0. Target uses two observations from a single later edition."""
from month437 import archives,urls,Extension,monthly,rates,data,out,pd,np,Path
from turn422 import rolling,metrics,valid
from monthly441 import skill,runs
targets={"funds":"m","ten":"ten_change","spread":"c","slope":"slope_change"}
front=["one_bill","bill_funds"]
def series():
    f=data().loc[:"2026-11"].copy()
    pages=archives()
    for nm in urls():
        if "rev" not in nm:pages[pd.Period(nm[:7],"M")]=(Extension(),nm,"published")
    rows=[]
    for v,(z,n,tag) in sorted(pages.items()):
        if v>=pd.Period("2026-11"):continue
        a,meta=monthly(v,(z,n,tag),rates+["GS1"])
        x=a.reindex([v-7,v-4,v-1])
        old,prior,current=x.iloc[0],x.iloc[1],x.iloc[2]
        row=dict(t=v+1,ten=current.GS10,ten_change=current.GS10-prior.GS10,
            slope_change=current.GS10-current.TB3MS-prior.GS10+prior.TB3MS,
            one_bill=current.GS1-current.TB3MS,bill_funds=current.TB3MS-current.FEDFUNDS,
            realised_funds=current.FEDFUNDS-old.FEDFUNDS,realised_ten=current.GS10-old.GS10,
            realised_spread=current.BAA-current.AAA-old.BAA+old.AAA,
            realised_slope=current.GS10-current.TB3MS-old.GS10+old.TB3MS)
        rows.append(row)
    g=pd.DataFrame(rows).set_index("t").round(9)
    f=f.join(g)
    f["mature"]=f.index+8
    for k in targets:
        f[k+"_y"]=f["realised_"+k].shift(-8)
    return f
def support(f):
    rows=[]
    for k in [*front,*[k+"_y" for k in targets]]:
        a=f[k]
        for sign in [-1,0,1]:
            b=np.sign(a)==sign
            rows.append(dict(key=k,sign=sign,total=a.count(),n=b.sum(),years=a[b].index.year.nunique(),runs=runs(b)))
    out(pd.DataFrame(rows),"r471/counts.csv")
    out(pd.DataFrame([dict(pair=a+"_"+b,n=len(f[[a,b]].dropna()),rank=f[[a,b]].dropna().rank().corr().iloc[0,1])
           for a in front for b in ["m","c","money","loans","slope"]]),"r471/ranks.csv")
def mask_features(f,key,block):
    k=targets[key]
    a=f.copy()
    s=[k]
    c=list(dict.fromkeys([k,key,"ip","p","u","slope"]))
    if block==473:
        s=s+front;c=c+front
        extra=["loans","money"]
    else:extra=front
    if block==474:
        a["side"]=np.sign(a[k])
        t=a[k]*a[key+"_y"]
        a["y"]=(t<0).astype(float).where(t.notna()&a[k].ne(0))
        s=s+["side"];c=c+["side"]
    else:a["y"]=a[key+"_y"]
    return a.dropna(subset=list(dict.fromkeys(s+c+extra+["y"]))),s,c,extra
def score(f,key,i):
    binary=i==474
    a,s,c,extra=mask_features(f,key,i)
    z=rolling(a,s,c,extra,84,binary)
    if binary:
        pos=a.y.cumsum().reindex(pd.PeriodIndex(z.origin)-9,method="ffill").values
        z=z[(pos>=10)&(z.n_train-pos>=10)].copy()
    assert (z.mature<=pd.Period("2026-11")).all() and (z["last"]<z.origin).all()
    assert ((z.origin+8)==z.mature).all()
    z["side"]=np.sign(a[targets[key]].loc[z.origin]).values
    z["phase"]=z.origin.array.asi8%6
    r=metrics(z)
    required=len(z)>=120
    if binary:
        u=z.set_index("origin").reindex(f.index)
        r.update(positive=z.y.sum(),up=runs(u.y.eq(1)&(u.side==-1)),down=runs(u.y.eq(1)&(u.side==1)))
        required=required and min(r["up"],r["down"])>=5 and min(z.y.sum(),len(z)-z.y.sum())>=30
    groups=[]
    ok=True
    for power in ([2] if binary else [2,1]):
        m=metrics(z,power)
        ok=ok and valid(m)
        if not binary:
            m["Z"]=float(z.y.abs().pow(power).mean())
            ok=ok and max(m["Sx"],m["Cx"])<m["Z"]
        if power==1:r.update({"mae_"+k:v for k,v in m.items() if k not in ("first","final","years")})
        else:r.update(m)
        samples=[("all",z),("published",z[z.origin>=pd.Period("2015-02")]),
           ("up",z[z.side<0]),("down",z[z.side>0]),("zero",z[z.side==0]),
           ("without_crises",z[~((z.origin.dt.year<=2009)&(z.mature.dt.year>=2008))&~((z.origin.dt.year<=2021)&(z.mature.dt.year>=2020))]),
           *[("phase"+str(j),z[z.phase==j]) for j in range(6)]]
        count=0
        for name,g in samples:
            if not len(g):continue
            tests={}
            for b in ["S","C"]:
                base=(g[b]-g.y).abs().pow(power).sum()
                tests[b]=float(1-(g[b+"x"]-g.y).abs().pow(power).sum()/base) if base>0 else -1.
            improved=min(tests.values())>0
            if name=="published":ok=ok and improved
            if name.startswith("phase"):count+=int(improved)
            groups.append(dict(block=i,axis=key,power=power,sample=name,n=len(g),S_gain=tests["S"],C_gain=tests["C"]))
        ok=ok and count>=4
        r["phases"+str(power)]=count
    return dict(id=key,asset="US_"+key,n=len(z),skill=r["C_gain"],pass_screen=bool(ok and required),
          outcome="BLOCKED" if not required else "EXPLORATORY" if ok else "REJECTED",**r),groups,z.assign(axis=key)
if __name__=="__main__":
    f=series()
    f["p"]=f.infl-f.infl_old
    support(f)
    detail=[]
    for i in [472,473,474]:
        scores=[];pred=[]
        for k in targets:
            summary,v,z=score(f,k,i)
            scores.append(summary);pred.append(z);detail+=v
        s=pd.DataFrame(scores)
        out(s,f"r{i}/scores.csv")
        out(pd.concat(pred,ignore_index=True),f".local/curve{i}.csv")
        print(i,s[["id","n","S_gain","C_gain","C_trim","C_year","C_ex","phases2","outcome"]].round(4).to_string(index=False),flush=True)
    out(pd.DataFrame(detail),"r475/subsets.csv")
