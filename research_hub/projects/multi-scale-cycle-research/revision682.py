"""US-ELECTRONICS-REV. Targets use identical observation dates in each later edition."""
from industry677 import series,pd,np,Path,hashlib,json,root,assets,data,out,rolling,valid,metrics
def rebuild():
    x=series("HH2027__IPG3344S")
    x["month"]=x.dt.dt.to_period("M")
    x["safe"]=pd.to_datetime(x.vintage_start)+pd.Timedelta(days=2)
    assert x.safe.ge(pd.to_datetime(x.published_at,unit="ms")).all()
    index=pd.period_range("2015-02","2026-10",freq="M")
    panel={}
    for q in index:
        raw=x[x.safe<=q.end_time].sort_values("safe").drop_duplicates("month",keep="last").set_index("month")
        panel[q]=raw.value
    file=root/"iptMvMd.xlsx"
    assert hashlib.sha256(file.read_bytes()).hexdigest()==json.loads(Path("r485/inputs.json").read_bytes())["ipt"]["sha256"]
    a=pd.read_excel(file,index_col=0)
    a.index=pd.PeriodIndex(a.index.str.replace(":","-"),freq="M")
    a.columns=pd.period_range("1962-11","2026-11",freq="M")
    def calc(q,t):
        if q not in panel:return np.nan,np.nan
        dates=pd.period_range(t-3,t,freq="M")
        def rate(y):
            z=y.reindex(dates)
            return 100*np.log(z.iloc[-1]/z.iloc[0]) if z.gt(0).all() else np.nan
        return rate(panel[q]),rate(a[q])
    rows=[]
    for t in index:
        current,allprod=calc(t,t-1)
        old=calc(t,t-4)[0]
        first=calc(t-1,t-2)[0]
        updated=calc(t,t-2)[0]
        row=dict(t=t,current=current,industrial=allprod,past=old,revision=updated-first)
        for h in [1,12]:
            later,other=calc(t+h,t-1)
            row["d"+str(h)]=later-current
            row["total"+str(h)]=other-allprod
            row["released"+str(h)]=t+h in panel and t+h-1 in panel[t+h].index
        rows.append(row)
    f=pd.DataFrame(rows).set_index("t").join(data()[["m","c"]])
    r=pd.read_csv("r672/revisions.csv")
    for rec in r.itertuples():
        assert abs(f.loc[pd.Period(rec.q),"d"+str(rec.h)]-rec.revision)<1e-9
    market=assets()
    for name in ["Chips","market"]:f[name]=market[name].rolling(3).sum().shift(1)
    return f
def studies(f):
    records=[];subsets=[]
    for h in [1,12]:
        key="d"+str(h)
        x=f.dropna(subset=[key])
        r=x[key]
        records.append(dict(h=h,n=len(r),published=x["released"+str(h)].sum(),positive=(r>1e-10).sum(),negative=(r< -1e-10).sum(),
               largest=r.abs().idxmax(),peak=r.abs().max(),top_two_share=r.pow(2).nlargest(2).sum()/r.pow(2).sum()))
        scores=[]
        for label in ["net","size"]:
            a=f.assign(y=f[key] if label=="net" else np.log1p(f[key].abs()),mature=f.index+h)
            z=rolling(a,["current"],["current","past","industrial","revision","m","c"],["Chips","market"],48,False)
            assert (z["last"]<z.origin).all() and z.mature.le(f.index.max()).all()
            r={};ok=True
            for power in [2,1]:
                m=metrics(z,power)
                ok=ok and valid(m)
                if label=="net":
                    m["Z"]=z.y.abs().pow(power).mean()
                    ok=ok and max(m["Sx"],m["Cx"])<m["Z"]
                for b in ["S","C"]:
                    base=(z[b]-z.y).abs().pow(power)
                    delta=base-(z[b+"x"]-z.y).abs().pow(power)
                    u=delta.rolling(6).sum().values
                    _,i,j=max((u[i]+u[j],i,j) for i in range(5,len(u)-6) for j in range(i+6,len(u)))
                    keep=np.ones(len(z),bool);keep[i-5:i+1]=False;keep[j-5:j+1]=False
                    m[b+"_blocks"]=delta[keep].sum()/base[keep].sum()
                    ok=ok and m[b+"_blocks"]>0
                    clean=a.loc[z.origin,"released"+str(h)].to_numpy(bool)
                    subsets.append(dict(id=label,h=h,base=b,power=power,n=len(z),normal=clean.sum(),
                           skill_normal=delta[clean].sum()/base[clean].sum()))
                r.update(m if power==2 else {"mae_"+k:v for k,v in m.items() if k not in ["first","final","years"]})
            starts=[]
            for t in z.origin:
                if not starts or t>=starts[-1]+h:starts.append(t)
            support=len(z)>=72 and r["years"]>=8 and (h==1 or len(starts)>=20)
            scores.append(dict(id=label,asset="IPG3344S",n=len(z),separated=len(starts),skill=r["C_gain"],
                pass_screen=bool(ok and support),outcome="BLOCKED" if not support else "EXPLORATORY" if ok else "REJECTED",**r))
            out(z,f".local/rev{h}_{label}.csv")
        table=pd.DataFrame(scores)
        out(table,f"r{679 if h==1 else 680}/scores.csv")
        print(table[["id","n","separated","S_gain","C_gain","outcome"]].to_string(index=False))
    out(pd.DataFrame(records),"r678/coverage.csv")
    out(pd.DataFrame(subsets),"r678/refreshed.csv")
def revision(f):
    g=pd.read_csv(".local/industry677.csv")
    results=[]
    for k in ["sector","relative"]:
        b=g[g.label==k].copy()
        b.index=pd.PeriodIndex(b.origin,freq="M")
        for h in [1,12]:
            adjustment=f["d"+str(h)]
            if k=="relative":adjustment=adjustment-f["total"+str(h)]
            b["revised"]=b.y+adjustment.reindex(b.index+4).values
            part=b.dropna(subset=["revised"])
            for target in ["y","revised"]:
                loss=part[["S","C","Sx","Cx","U"]].sub(part[target],axis=0).pow(2).mean()
                results.append(dict(label=k,h=h,measurement=target,n=len(part),flip=(part.y*part.revised<0).sum(),
                   S_gain=1-loss.Sx/loss.S,C_gain=1-loss.Cx/loss.C,**loss.to_dict()))
    out(pd.DataFrame(results),"r681/versions.csv")
    q=f[["d1","d12"]].dropna()
    info=[]
    for phase in ["all",*range(12)]:
        z=q if phase=="all" else q[q.index.asi8%12==phase]
        info.append(dict(phase=phase,n=len(z),positive=(z.d1*z.d12>0).sum(),opposite=(z.d1*z.d12<0).sum(),
                         corr=z.d1.corr(z.d12),median_later=(z.d12-z.d1).abs().median()))
    out(pd.DataFrame(info),"r682/overlap.csv")
if __name__=="__main__":
    f=rebuild()
    studies(f)
    revision(f)
