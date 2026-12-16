"""ECB-BLS-BLEND 1.0. A known benchmark is checked as an explicitly selected historical candidate."""
from validate1497 import boot,pd,out,np,put
references=["hold","forecast","median","U","zero","adjusted","S","C","Sx","Cx","simple_mix"]
def run():
    x=pd.read_csv("r1497/main.csv")
    known=pd.read_csv("r1493/paths.csv").query("axis=='demand'")[["origin","known_date"]]
    a=x.merge(known,on="origin",validate="one_to_one").sort_values("origin")
    a["simple_mix"]=(a.hold+a.forecast)/2
    r=pd.read_csv("r1486/registry.csv")
    mask=a.origin.isin(r[~r.wrong_quarter&~r.day_one].period)
    out(a[["origin","mature","known_date"]].assign(origin_only=mask),"r1498/date_tiers.csv")
    seq=pd.PeriodIndex(a.origin,freq="Q").asi8
    first=pd.PeriodIndex(a.origin,freq="Q").year
    final=pd.PeriodIndex(a.mature,freq="Q").year
    ii,jj=np.where(seq[:,None]+1<seq[None,:])
    checks=[];tests=[]
    for ref in references:
        for power in [1,2]:
            base=(a.y-a[ref]).abs().pow(power).to_numpy()
            estimate=(a.y-a.blend).abs().pow(power).to_numpy()
            gap=base-estimate
            ix=np.argmax(gap[ii]+gap[jj])
            drop=~np.isin(np.arange(len(a)),[ii[ix],jj[ix]])
            def gain(mask):
                den=base[mask].sum()
                return gap[mask].sum()/den if den else np.nan
            d=dict(gain=gain(first>0),trim=gain(drop),four=min(gain((seq<u)|(seq>=u+4)) for u in seq),
               clean=gain((first>2021)|(final<2020)),recent=gain(first>=2015),dated=gain(a.known_date))
            ok=all(v>0 for v in d.values()) and (power!=2 or ref not in ["S","C","Sx","Cx","simple_mix"] or d["gain"]>=.01)
            checks.append(dict(ref=ref,loss=power,base=base.mean(),blend=estimate.mean(),**d,passed=ok))
            if power==2:
                for block in [4,8]:
                    val=boot(gap,block)
                    tests.append(dict(ref=ref,block=block,n=len(a),p=val,adjusted=min(1.,val*108)))
    s=pd.DataFrame(checks);t=pd.DataFrame(tests)
    out(s,"r1498/diagnostics.csv");out(t,"r1498/tests.csv")
    score=s[(s.ref=="Cx")&s.loss.eq(2)].gain.iloc[0]
    assert pd.read_csv("r1494/metrics.csv").query("axis=='demand'").support.all()
    report=dict(n=len(a),skill=float(score),robust=int(s.passed.sum()),tests=len(t),passed=int(t.adjusted.le(.05).sum()),
               status="HISTORICAL_LIMITED" if t.adjusted.le(.05).all() and s.passed.all() else "REJECTED")
    put("r1498/results.json",report)
    print(report)
def match():
    a=pd.read_csv("r1498/tests.csv")
    b=pd.read_csv("r1498/independent_tests.csv")
    z=a.merge(b,on=["ref","block","n"],validate="one_to_one")
    assert len(z)==len(a)==len(b)==22
    gap=(z.p_x-z.p_y).abs().max()
    assert gap<1e-9
    put("r1498/pairs.json",dict(n=len(z),maxdiff=float(gap)))
if __name__=="__main__":run();match()
