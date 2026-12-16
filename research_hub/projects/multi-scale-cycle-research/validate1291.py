"""PRICE-FIRST-WATCH 1.1. Eight frozen candidates with six controls, repeated circular blocks."""
from turn422 import pd,np,out,Path
from update import put
keys=["axis","stage"]
ids=keys+["delay","month"]
cols=ids+["origin","issued","point","n_train","n_model","y","cut","estimate","empirical","S","C","U","frequency","H"]
refs=["S","C","U","frequency","H","half"]
def tests(diff,l):
    a=diff.to_numpy()
    n=len(a)
    rng=np.random.default_rng(20261216)
    total=np.zeros(len(refs),int)
    for r in range(0,99999,2500):
        j=rng.integers(0,n,size=(min(2500,99999-r),(n+l-1)//l))
        select=(j[:,:,None]+np.arange(l))%n
        sel=select.reshape(len(j),-1)[:,:n]
        total+=(a[sel].mean(axis=1)>=2*a.mean(axis=0)).sum(axis=0)
    return (total+1)/100000
def build():
    allrows=pd.read_csv("r1286/windows.csv")
    a=pd.read_csv("r1288/probabilities.csv").query("watch==False & n_model>=36").copy()
    hs=[]
    for (axis,t,l),v in a.groupby(keys+["delay"]):
        old=allrows[(allrows.axis==axis)&(allrows.stage==t)&(allrows.delay==l)]
        for i,q in v.iterrows():
            h=old[old.issued<q.origin]
            assert len(h)==q.n_train and (~h.watch).sum()==q.n_model
            hs.append((i,((h.actual-h["median"]+q["median"]-q.cut)*q.phase<0).mean()))
    a["H"]=pd.Series(dict(hs))
    assert a.H.notna().all()
    out(a[cols],"r1291/main.csv")
    screen=pd.read_csv("r1289/scores.csv").query("variant=='empirical'")
    rows=[];groups=[];diagnostics=[]
    for (k,t),d in a.groupby(keys):
        base=screen[(screen.asset==k)&(screen.stage==t)].iloc[0]
        passed=bool(base.pass_screen)
        oks=0
        for delay,z in d.groupby("delay"):
            g=z.sort_values("month")
            loss=g[refs+["empirical"]].sub(g.y,axis=0)**2
            diff=loss[refs].sub(loss.empirical,axis=0)
            recent=g.month.ge("2022-01")
            keep=~g.index.isin(diff.H.nlargest(2).index)
            ratio=diff.H.sum()/loss.H.sum()
            trimmed=diff.loc[keep,"H"].sum()/loss.loc[keep,"H"].sum()
            success=int((diff.loc[recent].mean()>0).sum())
            passed &= bool(ratio>=.01 and trimmed>0 and success==6)
            diagnostics.append(dict(axis=k,stage=t,delay=delay,n=len(g),events=g.y.sum(),D=loss.empirical.mean(),
                H=loss.H.mean(),gain=ratio,trim=trimmed,late=recent.sum(),wins=success,
                **{"recent_"+r:diff.loc[recent,r].mean() for r in refs}))
            if delay:continue
            for b in [3,6]:
                for key,p in zip(refs,tests(diff,b)):
                    adj=min(float(p)*192,1.)
                    oks+=int(adj<=.05)
                    rows.append(dict(axis=k,stage=t,ref=key,block=b,n=len(g),p=p,adjusted=adj))
        groups.append(dict(axis=k,stage=t,n=int(base.n),C_gain=float(base.skill),significant=oks,
               sensitivity=passed,status="HISTORICAL_LIMITED" if passed and oks==12 else "REJECTED"))
    out(pd.DataFrame(rows),"r1291/tests.csv")
    out(pd.DataFrame(diagnostics),"r1291/controls.csv")
    put("r1291/results.json",dict(n=len(a),tests=len(rows),groups=groups))
    print(len(a),[(r["axis"],r["stage"],r["sensitivity"],r["significant"]) for r in groups])
def match():
    result={}
    for k,path,idx,exact,values in [("predictions","main",ids,["origin","issued","point","n_train","n_model","y"],cols[10:]),
        ("tests","tests",keys+["ref","block"],["n"],["p"])]:
        a=pd.read_csv(f"r1291/{path}.csv").set_index(idx).sort_index()
        b=pd.read_csv("r1291/independent"+("_tests" if path=="tests" else "")+".csv").set_index(idx).sort_index()
        assert a.index.equals(b.index) and a.index.is_unique and a[exact].eq(b[exact]).all().all()
        diff=(a[values]-b[values]).abs()
        assert (diff<1e-8).all().all(),diff.max()
        result[k]=dict(n=len(a),largest=diff.max().to_dict())
    put("r1291/pairs.json",result)
if __name__=="__main__":
    build()
    match()
