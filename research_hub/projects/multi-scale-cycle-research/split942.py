"""US-YIELD-SPLIT 1.0. Match as-of daily ten-year yields without today-based fills."""
from get939 import pd,root,saved,address,cutoff,months,sha256
from turn422 import Path,np,out,corr
from source18 import connect
from fx727 import frame
from sequence518 import confirm
from month437 import archives,urls,Extension,monthly
axes=["ip","infl","m","c"]
def nominal():
    db=connect("observations")
    x=db.execute("""select epoch_ms(observation_time)::date as obs,vintage_start::date as edition,value,visibility,unit,epoch_ms(published_at) as released
          from observations where series='HH2027__DGS10' and quality='PASS' order by obs,edition""").df()
    db.close()
    assert x.visibility.eq("ALFRED_DATE_ONLY_CONSERVATIVE").all() and x.unit.eq("percent").all()
    assert x.groupby(["obs","edition"]).value.nunique().max()==1
    assert (x.edition>=x.obs).all()
    return x
def matching(y,q):
    p=saved(q)
    stamp=cutoff(q)
    r=dict(t=q,cut=stamp.date(),url=address(q),sha256=None,state="missing")
    if not p.exists():return r,None
    r["sha256"]=sha256(p.read_bytes()).hexdigest()
    real=pd.read_csv(p,index_col=0,parse_dates=True)
    assert list(real)==["DFII10_"+stamp.strftime("%Y%m%d")]
    a=real.iloc[:,0].dropna()
    assert a.index.is_unique and a.index.is_monotonic_increasing
    assert len(a)==0 or a.index.max()<=stamp
    b=y[(y.edition<=stamp)&(y.obs>=(q-4).start_time)].drop_duplicates("obs",keep="last").set_index("obs")
    assert (b.released<q.end_time).all()
    joint=b.join(a.rename("real"),how="inner").sort_index()
    if not len(joint):r["state"]="no_overlap";return r,joint
    day=joint.index.max()
    d=joint.loc[day]
    age=(q.end_time.normalize()-day).days
    r.update(observed=day.date(),nominal_edition=d.edition.date(),age=age,shared_days=len(joint),
                 state="ok" if age<=10 else "stale")
    if age<=10:
        r.update(nominal=d.value,real=d.real,compensation=round(d.value-d.real,8))
    return r,joint
def quotes():
    p=Path("r939/editions.csv")
    initial=pd.read_csv(p).set_index("t").initial if p.exists() else pd.read_csv(root/"pass.csv").set_index("v").state
    assert len(initial)==len(months)
    x=nominal()
    rows=[];checks=[];past={}
    for q in months:
        r,a=matching(x,q)
        val=initial[str(q)]
        r["initial"]="ok" if len(val)==64 else val
        rows.append(r)
        if a is None:continue
        past[q]=a
        for h in [1,3]:
            if q-h not in past:continue
            old=past[q-h]
            g=a.join(old,how="inner",rsuffix="_old")
            if not len(g):continue
            for variable in ["real","value"]:
                d=(g[variable]-g[variable+"_old"]).abs()
                checks.append(dict(t=q,lag=h,key=variable,n=len(g),changed=(d>1.e-9).sum(),max_gap=d.max(),
                            old_endpoint_gap=d.get(old.index.max(),np.nan)))
    reg=pd.DataFrame(rows)
    if p.exists():assert reg.sha256.fillna("").tolist()==pd.read_csv(p).sha256.fillna("").tolist()
    out(reg,p)
    out(pd.DataFrame(checks),"r940/updates.csv")
    z=reg.set_index("t")[["nominal","real","compensation"]]
    delta=z.diff(3).round(8)
    assert (delta.nominal-delta.real-delta.compensation).abs().dropna().max()<1e-8
    return delta
def macro():
    x=frame("r860/panel.csv")[axes+["slope"]]
    pages=archives()
    for name in urls():
        if "rev" not in name:pages[pd.Period(name[:7],freq="M")]=(Extension(),name,"published")
    check=pd.read_csv("r437/months.csv").set_index("vintage")
    for t in x.index:
        v=t-1
        if v not in pages:continue
        a,r=monthly(v,pages[v],["CPIAUCSL","TB3MS","OILPRICEx"])
        assert r["sha256"]==check.at[str(v),"sha256"]
        z=a.reindex([t-2,t-5,t-8])
        x.loc[t,"bill"]=z.TB3MS.iloc[0]
        if z.OILPRICEx.iloc[:2].gt(0).all():
            x.loc[t,"oil"]=100*np.log(z.OILPRICEx.iloc[0]/z.OILPRICEx.iloc[1])
        if z.CPIAUCSL.gt(0).all():
            x.loc[t,"accel"]=x.at[t,"infl"]-100*np.log(z.CPIAUCSL.iloc[1]/z.CPIAUCSL.iloc[2])
    return x
def counts(x):
    rows=[]
    for sign,f in x.groupby(np.sign(x.nominal)):
        r=f.real*f.compensation
        rows.append(dict(sign=sign,n=len(f),same=(r>0).sum(),opposite=(r<0).sum(),zero=(r==0).sum(),
               against_real=(sign*f.real<0).sum(),against_compensation=(sign*f.compensation<0).sum()))
    out(pd.DataFrame(rows),"r941/parts.csv")
    support=[]
    for k in ["real","compensation","nominal"]:
        for threshold in [0,.1,.25]:
            for side in [-1,1]:
                m=x[k]*side>threshold
                support.append(dict(k=k,threshold=threshold,side=side,n=m.sum(),entries=(m&~m.shift(fill_value=False)).sum(),
                            years=m[m].index.year.nunique()))
    out(pd.DataFrame(support),"r940/counts.csv")
def leads(x):
    rows=[]
    for k in axes:
        for h in [0,5]:
            for source in ["real","compensation"]:
                d=pd.DataFrame(dict(x=x[source],y=x[k].shift(-h),nominal=x.nominal))
                if h:d["prior"]=x[k]
                for tag,g in [("all",d),("later",d.loc["2015-02":]),("no_crisis",d[(((d.index+h).year<2008)|(d.index.year>2009))&
                                               (((d.index+h).year<2020)|(d.index.year>2021))])]:
                    g=g.dropna()
                    rows.append(dict(source=source,axis=k,h=h,sample=tag,n=len(g),rank=corr(g,0),partial=corr(g,1)))
    out(pd.DataFrame(rows),"r941/conditional.csv")
def dates(x):
    details=[];summary=[]
    for src,target,suffix in [("real","ip","-"),("compensation","accel","+")]:
        for level in [0,.1,.25]:
            subset=x[[src,target]]
            s,e=confirm(subset,{src:level,target:level})
            records=[]
            for i in e[src+"+"]:
                if s[target][i]!=(1 if suffix=="-" else -1):continue
                complete=i+9<len(x) and subset.iloc[i:i+10].notna().all().all()
                v=next((j for j in e[target+suffix] if i<j<=i+9),None) if complete else None
                lag=v-i-3 if v else None
                label="short" if not complete else "absent" if not v else "early" if lag>0 else "same" if lag==0 else "late"
                t=x.index[i]
                rec=dict(source=src,target=target,threshold=level,q=t,status=label,lead=lag,
                  end=t+lag if v else None,confirmed=x.index[v] if v else None)
                records.append(rec);details.append(rec)
            summary.append(dict(source=src,target=target,threshold=level,events=len(e[src+"+"]),eligible=len(records),
                      **{k:sum(t["status"]==k for t in records) for k in ["short","absent","same","late","early"]},
                      distinct=len({t["end"] for t in records if t["status"]=="early"})))
    out(pd.DataFrame(details),"r942/pairs.csv")
    out(pd.DataFrame(summary),"r942/support.csv")
if __name__=="__main__":
    a=quotes().join(macro(),how="outer").loc[months.min():]
    out(a.reset_index(names="t"),"r939/panel.csv");counts(a);leads(a);dates(a)
