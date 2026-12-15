"""US-MONEY-PRICE 1.1. Reconcile first-release surprises, expected momentum and historical controls."""
from long752 import data,status,pd,np,out,split,qend
from money557 import quarterly,root,load
def chart():
    f=quarterly()
    p=load()[1]
    w=pd.read_excel(root/"medianGrowth.xlsx",sheet_name="PGDP")
    w.index=pd.PeriodIndex.from_fields(year=w.YEAR,quarter=w.QUARTER,freq="Q")
    sp=25*np.log1p(w.iloc[:,2:7]/100)
    sp.columns=range(5)
    f["err"]=f.ptarget-f.pforecast
    return f,p,sp
def link():
    a=pd.read_csv("r750/signals.csv")
    b=pd.read_csv("r753/surprises.csv")
    a=a[(a.lag==2)&(a.band==0)]
    b=b[(b.lag==2)&(b.band==0)&b.opposed].rename(columns={"q":"origin","period":"tag"})
    f=a.merge(b,on=["tag","origin","band","lag"],how="outer",validate="1:1",indicator=True)
    assert f[f._merge=="both"].side.eq(f[f._merge=="both"].direction).all()
    f["available"]=f.valid.eq(True)&f.error.notna()
    out(f,"r756/overlap.csv")
    print(f.groupby("tag").agg(n=("origin","size"),both=("available","sum")))
    return f
def split_rates(f,p,sp,obs):
    rows=[];parts=[]
    def known(t,e):
        if e>=t:return sp.at[t,e.ordinal-t.ordinal] if e<=t+4 else np.nan
        return 100*np.log(p.at[e,t]/p.at[e-1,t])
    def realised(q,e):
        assert q>e
        return 100*np.log(p.at[e,q]/p.at[e-1,q])
    for v in obs.itertuples():
        t=pd.Period(v.origin)
        hit=v.timing=="early"
        side=v.side
        pivot=pd.Period(v.economic) if hit else None
        if hit:
            for j in range(2):
                e=pivot+j
                q=e+2
                entry=realised(q,e);base=realised(q,e-4)
                pred=known(t,e);exit0=known(t,e-4)
                assert 1<=pivot.ordinal-t.ordinal<=4 and q<=qend and side*(entry-base)>0
                initial=25*np.log1p(f.at[e,"pfirst"]/100)
                expected=pred-exit0
                arrival=entry-base
                rows.append(dict(tag=v.tag,origin=t,direction=side,report=q,step=j,economic=e,
                       incoming=entry,outgoing=base,actual=arrival,forecast=pred,base=exit0,
                       initial=initial,expected=expected,anticipated=int(side*expected>0) if np.isfinite(expected) else None,
                       incoming_surprise=initial-pred,incoming_revision=entry-initial,
                       baseline_revision=base-exit0,exit_forecast=e-4>=t))
        if pd.notna(v.error):
            seq=[]
            for h in range(1,5):
                e=t+h
                residual=25*np.log1p(f.at[e,"pfirst"]/100)-sp.at[t,h]
                seq.append(residual)
                phase=v.timing
                if hit:phase="pre" if e<pivot else "at" if e==pivot else "post"
                parts.append(dict(tag=v.tag,origin=t,economic=e,h=h,turn=v.timing,phase=phase,
                      side=side,err=residual,aligned=residual*side))
            assert abs(sum(seq)-v.error)<1e-8
    a=pd.DataFrame(rows)
    ix=a.dropna(subset=["expected","initial"])
    assert (ix.actual-ix.expected-ix.incoming_surprise-ix.incoming_revision+ix.baseline_revision).abs().max()<1e-9
    out(a,"r757/spf.csv")
    b=pd.DataFrame(parts)
    out(b,"r758/quarters.csv")
    out(b.groupby(["tag","turn","phase"]).agg(n=("h","size"),origins=("origin","nunique"),
              sum_aligned=("aligned","sum"),mean=("aligned","mean"),same=("aligned",lambda x:(x>0).sum())).reset_index(),
              "r758/path.csv")
    result=[]
    for (tag,t),x in a.groupby(["tag","origin"]):
        y=b[(b.tag==tag)&(b.origin==t)]
        result.append(dict(tag=tag,q=t,direction=x.direction.iloc[0],lead=x.economic.iloc[0].ordinal-t.ordinal,
              first=x.anticipated.iloc[0],second=x.anticipated.iloc[1],first_news=x.incoming_surprise.iloc[0]*x.direction.iloc[0],
              known_base=not x.exit_forecast.iloc[0],annual=y.aligned.sum() if len(y)==4 else None))
    out(pd.DataFrame(result),"r761/summary.csv")
def controls(f,x):
    rows=[]
    for t,v in x.iterrows():
        if t+5>qend or not v.Psign or not np.isfinite(f.at[t,"err"]):continue
        matched=[]
        trigger=v.Malert==-v.Psign
        if trigger:
            for q in rows:
                u=q["origin"]
                if u+5>=t or q["side"]!=v.Psign or q["age"]!=v.Page or q["trigger"]:continue
                if not matched or u>=matched[-1]["origin"]+4:matched.append(q)
        signed=v.Psign*f.at[t,"err"]
        baseline=np.mean([a["signed"] for a in matched]) if matched else None
        rows.append(dict(origin=t,side=v.Psign,age=v.Page,trigger=trigger,signed=signed,n=len(matched),prior=baseline,
               diff=signed-baseline if matched else None,latest=matched[-1]["origin"]+5 if matched else None))
    u=pd.DataFrame(rows)
    out(u,"r759/risks.csv")
    good=u.dropna(subset=["diff"])
    assert (good.latest<good.origin).all()
    records=[]
    keep=lambda y:(good.origin.dt.year>y+1)|((good.origin+5).dt.year<y)
    for label,z in [("all",good),("early",good[good.origin<split]),("recent",good[good.origin>=split]),
                  ("ex",good[keep(2008)&keep(2020)])]:
        records.append(dict(tag=label,n=len(z),prior=z.prior.mean(),realized=z.signed.mean(),
             favorable=(z["diff"]>0).sum(),mean=z["diff"].mean(),trim=z["diff"].drop(z["diff"].nlargest(2).index).mean()))
    out(pd.DataFrame(records),"r759/control.csv")
if __name__=="__main__":
    f,p,sp=chart()
    split_rates(f,p,sp,link())
    controls(f,status(data()[2],2,0))
