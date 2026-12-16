"""CREDIT-REWRITE-ASSETS. Robustness, matched reporting dates, and contemporaneous associations."""
from rewrite1338 import pd,np,out,calendar,trading
from predict956 import nonoverlap
groups=["asset","measure","clock","delay","sample"]
def metrics(a):
    a=a.sort_values("origin")
    o=a.origin.to_numpy(dtype="datetime64[ns]");e=a.end.to_numpy(dtype="datetime64[ns]")
    i,j=np.where(e[:,None]<=o[None,:])
    years=a.origin.dt.year;last=a.mature.dt.year
    plus=(a.credit_revision>1e-10).sum();minus=(a.credit_revision<-1e-10).sum()
    supported=len(a)>=156 and years.nunique()>=6 and a.separate.sum()>=20 and min(plus,minus)>=25
    record=dict(n=len(a),positive=plus,negative=minus,independent=a.separate.sum(),years=years.nunique(),first=a.day.min(),last=a.day.max())
    wins=True
    for power in [1,2]:
        err=a[["U","hold","S","C","Sx","Cx"]].sub(a.y,axis=0).abs().pow(power)
        suffix="" if power==2 else "_abs"
        avg=err.mean()
        record.update({k+suffix:v for k,v in avg.items()})
        for k in ["S","C"]:
            gain=1-avg[k+"x"]/avg[k]
            wins &= gain>0 and avg[k+"x"]<min(avg.U,avg.hold)
            record[k+"_gain"+suffix]=gain
            if power==1:continue
            delta=(err[k]-err[k+"x"]).to_numpy()
            def fraction(mask):
                den=err.loc[mask,k].sum()
                return delta[mask].sum()/den if den else np.nan
            b=np.argmax(delta[i]+delta[j])
            diag=dict(trim=fraction(~np.isin(np.arange(len(a)),[i[b],j[b]])),
                 omit=min(fraction((years>t)|(last<t)) for t in range(years.min(),last.max()+1)),
                 clean=fraction((years>2021)|(last<2020)),separate=fraction(a.separate),
                 regular=fraction(a.weeks==1),recent=fraction(years>=2022))
            wins &= gain>=.01 and all(v>0 for v in diag.values())
            record.update({k+"_"+field:v for field,v in diag.items()})
    return dict(**record,support=supported,pass_screen=bool(wins and supported))
def matched(g,terms):
    shared=set.intersection(*(set(g[g.h==t].day) for t in terms))
    for h,a in g[g.day.isin(shared)].groupby("h"):
        assert a.day.is_unique and len(a)==len(shared)
        err=a[["S","C","Sx","Cx","U","hold"]].sub(a.y,axis=0).pow(2).mean()
        yield dict(h=h,n=len(a),independent=nonoverlap(a).sum(),S_gain=1-err.Sx/err.S,C_gain=1-err.Cx/err.C,**err.to_dict())
def run():
    rows=[];joint=[];sync=[]
    v=pd.read_csv("r1339/information.csv")
    base=pd.read_csv("r1337/clocks.csv").query("status=='ok'").merge(v,on="day",validate="many_to_one")
    for k,a in base.groupby("asset"):
        q=a[["credit_move","credit_revision","risk_move","risk_revision","reaction"]].rank().corr()
        sync.append(dict(asset=k,n=len(a),**q.reaction.drop("reaction").to_dict()))
    out(pd.DataFrame(sync),"r1343/reaction.csv")
    for measure in ["target","vol"]:
        x=pd.read_csv(f"r1339/{measure}.csv.gz")
        for name in ["origin","end","mature","last"]:x[name]=pd.to_datetime(x[name],utc=True,format="mixed")
        assert (x["last"]<x.origin).all() and (x.origin<x.end).all()
        for name,g in x.groupby(groups):
            info=dict(zip(groups,name))
            terms=calendar if name[0]=="ETH_BTC" else trading
            for h,a in g.groupby("h"):
                rows.append(dict(**info,h=h,**metrics(a)))
            for z in matched(g,terms[1:] if measure=="vol" else terms):
                joint.append(dict(**info,**z))
    z=pd.DataFrame(rows);a=pd.DataFrame(joint)
    assert len(z)==len(a)==616
    out(z,"r1340/metrics.csv")
    out(a,"r1342/shared.csv")
    out(z.groupby(["measure","sample","clock","delay"]).agg(n=("h","size"),sufficient=("support","sum"),
          passed=("pass_screen","sum"),median=("C_gain","median"),positive=("C_gain",lambda s:(s>0).sum())).reset_index(),"r1341/coverage.csv")
    s=z[(z.clock=="fast")&(z.delay==0)&(z["sample"]=="all")].copy()
    out(s[["asset","measure","h","n","independent","S_gain","C_gain","C_trim","C_clean","C_separate","Cx","U"]],"r1343/term.csv")
    items=[]
    for (k,m,h),g in z.groupby(["asset","measure","h"]):
        y=a[(a.asset==k)&(a.measure==m)&(a.h==h)]
        assert len(g)==len(y)==8
        v=g[(g.clock=="slow")&(g.delay==0)&(g["sample"]=="all")].iloc[0]
        ok=g.pass_screen.all() and (y[["S_gain","C_gain"]]>0).all().all()
        enough=g.support.all()
        items.append(dict(id=f"CREDIT-REVISION-{k}-{m}-{h}",asset=k,measure=m,h=h,n=v.n,independent=v.independent,
             skill=v.C_gain,simple=v.S_gain,checks=len(g),passed=g.pass_screen.sum(),common_min=y.C_gain.min(),pass_screen=ok,
             outcome="BLOCKED" if not enough else "EXPLORATORY" if ok else "REJECTED"))
    d=pd.DataFrame(items)
    out(d,"r1344/scores.csv")
    print(d.outcome.value_counts(),z.pass_screen.sum())
if __name__=="__main__":run()
