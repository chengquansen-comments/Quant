"""GDP-NOW-TURN-AUDIT 1.0. Paired direction tests, limited historical evidence."""
from turn422 import pd,np,out
from update import put
from math import comb
refs=["ever","mean","median","prior_spf","current_spf","always"]
keys=["quarter","stage","delay"]
def run():
    d=pd.read_csv("r1415/origins.csv").query("target=='turn' & stage in ['end','plus10','plus20']").copy()
    cols=keys+["origin","cutoff","release","last","y","live"]+refs
    out(d[cols],"r1421/main.csv")
    rows=[];groups=[]
    for stage,v in d.groupby("stage"):
        a=v[v.delay==0]
        hits=int(a.live.eq(a.y).sum());n=len(a)
        eligible=n>=60 and min(a.y.sum(),n-a.y.sum())>=15
        passes=0
        for k in refs:
            assert a[k].notna().all()
            yes=a.live.eq(a.y);other=a[k].eq(a.y)
            won=int((yes&~other).sum());lost=int((~yes&other).sum())
            num=won+lost
            p=sum(comb(num,i) for i in range(won,num+1))/2**num
            adj=min(1.,360*p)
            late=v[v.delay==1].dropna(subset=[k])
            if adj<=.05 and (not len(late) or late.live.eq(late.y).mean()>late[k].eq(late.y).mean()):passes+=1
            rows.append(dict(stage=stage,ref=k,n=n,won=won,lost=lost,p=p,adjusted=adj,
                       gain=(won-lost)/n,late_n=len(late),late_extra=int(late.live.eq(late.y).sum()-late[k].eq(late.y).sum())))
        groups.append(dict(stage=stage,n=n,correct=hits,skill=(hits-int(a.current_spf.eq(a.y).sum()))/n,tests_ok=passes,
              status="BLOCKED" if not eligible else "HISTORICAL_LIMITED" if passes==6 else "REJECTED"))
    out(pd.DataFrame(rows),"r1421/tests.csv")
    put("r1421/results.json",dict(n=len(d),tests=len(rows),groups=groups))
    print(len(d),groups)
def match():
    result={}
    for f,g,idx,cols in [("main","independent",keys,["origin","cutoff","release","last","y","live"]+refs),
                          ("tests","independent_tests",["stage","ref"],["n","won","lost"])]:
        def load(k):return pd.read_csv(f"r1421/{k}.csv").set_index(idx).sort_index()
        a=load(f);b=load(g)
        assert a.index.is_unique and a.index.equals(b.index)
        assert (a[cols].eq(b[cols])|(a[cols].isna()&b[cols].isna())).all().all()
        result[f]=dict(n=len(a),mismatches=0)
        if f=="tests":
            result[f]["maxdiff"]=float((a.p-b.p).abs().max())
            assert result[f]["maxdiff"]<1e-9
    put("r1421/pairs.json",result)
if __name__=="__main__":run();match()
