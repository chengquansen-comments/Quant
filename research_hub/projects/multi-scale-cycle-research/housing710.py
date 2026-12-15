"""US-HOUSING 1.0. HSTARTS vintages, SPF, near-quarter and macro outcomes."""
from get704 import sources,root,files
from turn422 import pd,np,out,rolling,metrics,valid,corr
from expect429 import survey
from labor650 import prepare,assets,checks
def readstarts():
    sources()
    raw,release=[root/n for n in files]
    x=pd.read_excel(raw,index_col=0)
    x.index=pd.PeriodIndex(x.index.str.replace(":","-"),freq="M")
    q=pd.period_range("1968-02","2026-11",freq="M")
    assert list(x)==["HSTARTS%02dM%d"%(t.year%100,t.month) for t in q]
    x.columns=q
    r=pd.read_excel(release,index_col=0,sheet_name="DATA",skiprows=4)
    r.index=pd.PeriodIndex(r.index.str.replace(":","-"),freq="M")
    assert r.index.equals(q-1)
    months=[];metrics_=[]
    def momentum(s,t):
        w=s.reindex(pd.period_range(t-6,t-1,freq="M"))
        return 100*np.log(w.iloc[3:].sum()/w.iloc[:3].sum()) if (w>0).all() else np.nan
    for t in q:
        v=x[t]
        last=v.last_valid_index()
        row=dict(t=t,last=last,expected=t-1,missing=v.isna().all(),late=last<t-1 if last else None,
                 future=(v.loc[t:].notna()).sum())
        for j,k in enumerate(["First","Second","Third"],1):
            b=r[k].get(t-j,np.nan)
            a=v.get(t-j,np.nan)
            row[k]="both_missing" if np.isnan(a) and np.isnan(b) else "missing" if np.isnan(a) or np.isnan(b) else "match" if a==b else "different"
        months.append(row)
        metrics_.append(dict(t=t,H=momentum(v,t),stitched=momentum(r.First,t),final=momentum(r.Most_Recent,t)))
    d=pd.DataFrame(months)
    out(d,"r704/versions.csv")
    print(d[["missing","late","future"]].sum(),d[["First","Second","Third"]].apply(lambda x:x.value_counts()),flush=True)
    z=pd.DataFrame(metrics_).set_index("t")
    out(z.reset_index(),"r705/momentum.csv")
    rows=[]
    for name,v in [("all",z),("early",z.loc[:"1999-12"]),("late",z.loc["2000-01":])]:
        a=v.H
        for sign in [1,-1]:
            m=(np.sign(a)==sign)
            rows.append(dict(period=name,sign=sign,n=m.sum(),entries=(m&np.sign(a.shift()).eq(-sign)).sum(),
                 years=a[m].index.year.nunique(),**{k+"_n":(m&v[k].notna()).sum() for k in ("stitched","final")},
                 **{k+"_flip":(m&(v[k]*a<0)).sum() for k in ("stitched","final")}))
    out(pd.DataFrame(rows),"r705/counts.csv")
    return z.H
def relations(a):
    rows=[];windows=[]
    for k in ["g","p"]:
        for h in [1,2]:
            m=a.assign(y=a[k+"first"].shift(-h),mature=a.index+h+1)
            z=m.loc[m.mature<=pd.Period("2026Q3"),["H","y",k+"known",k+("next" if h==1 else "then")]].dropna()
            for key,d in [("all",z),("early",z[z.index.year<2000]),("late",z[z.index.year>=2000]),
                          ("ex",z[((z.index+h+1).year<2020)|(z.index.year>2021)])]:
                rows.append(dict(k=k,h=h,sample=key,n=len(d),rank=corr(d,0),partial=corr(d,1)))
            for v in [pd.Period("2008Q1"),pd.Period("2020Q1")]:
                for t in pd.period_range(v-4,v+3,freq="Q"):
                    if t in z.index:
                        y=z.loc[t]
                        windows.append(dict(origin=t,k=k,h=h,H=y.H,target=t+h,value=y.y,spf=y.iloc[-1]))
    out(pd.DataFrame(rows),"r706/conditions.csv")
    out(pd.DataFrame(windows),"r706/cycles.csv")
def evaluate(f,s,c,add,name,i):
    binary=i==708
    short=i<=708
    tmax=pd.Period("2026Q3" if short else "2026-11")
    train=f[(f.mature<=tmax)&f.extra.notna()]
    z=rolling(train,s,c,add,40 if short else 84,binary)
    z["extra"]=train.extra.loc[z.origin].values
    assert (z["last"]<z.origin).all() and z.origin.is_unique
    eligible=len(z)>=(100 if short else 120) and z.origin.dt.year.nunique()>=(20 if short else 10)
    if binary:eligible=eligible and min(z.y.sum(),len(z)-z.y.sum())>=30
    ok=True;nums={}
    for power in ([2] if binary else [2,1]):
        r=metrics(z,power)
        r["extra"]=z.y.sub(z.extra).abs().pow(power).mean()
        ok &= valid(r) and max(r["Sx"],r["Cx"])<r["extra"]
        if power==2:ok &= min(r["S_gain"],r["C_gain"])>=.01
        boundary=pd.Period("2000Q1" if short else "2015-02")
        for k in ["S","C"]:
            loss=z[k].sub(z.y).abs().pow(power)
            dx=loss-z[k+"x"].sub(z.y).abs().pow(power)
            for label,p in [("early",z.origin<boundary),("late",z.origin>=boundary),
                    *[("phase"+str(j),z.origin.array.asi8%3==j) for j in range(3)]]:
                r[k+label]=dx[p].sum()/loss[p].sum()
                ok &= r[k+label]>0
        if power==2:nums.update(r)
        else:nums.update({"mae_"+k:v for k,v in r.items() if k not in ("first","final","years")})
    row=dict(id=name,asset=name,n=len(z),skill=nums["C_gain"],pass_screen=bool(eligible and ok),
           outcome="BLOCKED" if not eligible else "EXPLORATORY" if ok else "REJECTED",
           positive=z.y.sum() if binary else None,**nums)
    return row,z.assign(id=name)
def save(i,items):
    scores=pd.DataFrame([u for u,z in items])
    out(scores,f"r{i}/scores.csv")
    out(pd.concat([z for u,z in items],ignore_index=True),f"r{i}/predictions.csv")
    print(i,scores[["id","n","S_gain","C_gain","C_ex","Clate","outcome"]].round(4).to_string(index=False),flush=True)
def quarters(H):
    a=survey()
    a["H"]=H.reindex(a.index.asfreq("M")).values
    relations(a)
    for i in [707,708]:
        tests=[]
        for k in ["g","p"]:
            f=a.assign(mature=a.index+2,y=a[k+"first"].shift(-1),extra=a[k+"next"])
            s=[k+"known",k+"next"]
            if i==708:
                f["gap"]=f.extra-f[k+"now"]
                f.extra=f.gap.lt(0).astype(float).where(f.gap.notna())
                dy=f.y-f[k+"first"]
                f.y=dy.lt(0).astype(float).where(dy.notna())
                s=[k+"known","gap"]
            c=s+[k+"now",k+"revision","g","p"]
            tests.append(evaluate(f,s,c,["H"],k,i))
        save(i,tests)
def months(H):
    checks()
    a=prepare()
    a["H"]=H
    r=assets()
    a["mkt_year"]=r.market.rolling(12).sum().shift()
    a["risk_year"]=np.sqrt(r.market.pow(2).rolling(12).mean()).shift()
    tests=[]
    for k in ["market","Chips","Oil","Banks","Gold","Util"]:
        v=r[k].rolling(3).sum()
        f=a.assign(prior=v.shift(),mature=a.index+5,y=v.shift(-3),extra=0.)
        tests.append(evaluate(f,["prior"],["prior","mkt_year","risk_year","m","c","slope","industrial","infl"],["H"],k,709))
    save(709,tests)
    f=a.assign(y=H.shift(-4),mature=a.index+4,extra=0.)
    save(710,[evaluate(f,["H"],["H","industrial","infl","jobs","claims"],["m","c","slope"],"housing",710)])
if __name__=="__main__":
    H=readstarts()
    quarters(H)
    months(H)
