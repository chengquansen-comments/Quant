"""BRENT-CLOCK 1.1. Reconcile far-horizon oil assumptions against independent first-vintage prices."""
from validate1534 import pd,np,out,test
from update import put
from eurofx1510 import nonoverlap
ids=["period","measure","delay"]
dates=["day","origin","seen","end","mature"]
cols=["truth","agg","median","hold","stale","recent"]
def run():
    u=pd.read_csv("r1604/paths.csv.gz",parse_dates=dates).query("tenor==3")
    u["year"]=u.end.dt.year
    out(u[ids+dates+cols],"r1609/main.csv")
    tests=[];groups=[];checks=[]
    for (k,d),g in u.groupby(["measure","delay"]):
        sep=nonoverlap(g.assign(origin=g.day,end=g.mature+pd.Timedelta(days=1)))
        i,j=np.where(g.mature.values[:,None]<g.day.values[None,:])
        count=0
        for b in cols[2:]:
            info=dict(measure=k,delay=d,ref=b,n=len(g))
            for p,name in [(1,"mae"),(2,"mse")]:
                loss=(g[b]-g.truth).abs()**p
                delta=loss-(g["agg"]-g.truth).abs()**p
                vec=delta.to_numpy()
                peak=np.argmax(vec[i]+vec[j])
                first=i[peak];second=j[peak]
                keep=~np.isin(np.arange(len(g)),[first,second])
                info[name]=delta.sum()/loss.sum()
                info[name+"_trim"]=delta[keep].sum()/loss[keep].sum()
                info[name+"_first"]=g.period.iloc[first]
                info[name+"_second"]=g.period.iloc[second]
            checks.append(info)
            if b=="hold":skill=info["mse"]
            for block in [1,2]:
                raw=test(g,delta,block)
                adj=min(1.,192*raw)
                count+=int(adj<=.05)
                tests.append(dict(measure=k,delay=d,ref=b,block=block,n=len(g),p=raw,adjusted=adj))
        assert len(g)<60 and sep.sum()<20
        groups.append(dict(measure=k,delay=int(d),n=len(g),independent=int(sep.sum()),skill=float(skill),passed=count,status="BLOCKED"))
    out(pd.DataFrame(tests),"r1609/tests.csv")
    out(pd.DataFrame(checks),"r1609/controls.csv")
    put("r1609/results.json",dict(n=len(u),tests=len(tests),groups=groups))
    print(pd.DataFrame(groups).to_string(index=False))
def match():
    info={}
    for name,other,idx,exact,nums in [("main","independent",ids,dates,cols),("tests","independent_tests",["measure","delay","ref","block"],["n"],["p"])]:
        def load(k):return pd.read_csv("r1609/"+k+".csv").set_index(idx).sort_index()
        a=load(name);b=load(other)
        assert a.index.equals(b.index) and a.index.is_unique and a[exact].eq(b[exact]).all().all()
        gap=(a[nums]-b[nums]).abs().max()
        assert gap.max()<1e-8,gap
        info[name]=dict(n=len(a),maxdiff=gap.to_dict())
    put("r1609/pairs.json",info)
    print(info)
if __name__=="__main__":run();match()
