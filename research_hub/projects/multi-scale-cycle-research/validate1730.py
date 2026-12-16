"""HICP-BEFORE-FLASH 1.1. Treat the two waiting clocks as variants on the same months."""
from validate1534 import pd,np,out,test
from update import put,read
from predict956 import nonoverlap
from before1725 import Path,hashlib
ids=["target","cut","wait"]
exact=["origin","mature","oil_day","old_day","n_train"]
nums=["change","truth","zero","U","inverse","S","C","Sx","Cx"]
pairs=[("Sx","S"),("Cx","C"),("Sx","zero"),("Cx","zero"),("Cx","U"),("Cx","inverse"),("Cx","Sx")]
def run():
    x=pd.read_csv("r1724/history.csv.gz",parse_dates=["origin","mature"]).query("cut in [15,25]").copy()
    assert len(x)==536 and x.target.max()=="2026-11"
    out(x[ids+exact+nums],"r1730/main.csv")
    controls=[];tests=[];groups=[]
    for cut,a in x.groupby("cut"):
        good=True;passed=0
        for wait,v in a.groupby("wait"):
            sep=nonoverlap(v.assign(end=v.mature+pd.Timedelta(days=1)))
            assert len(v)>=100 and v.year.nunique()>=8 and sep.sum()>=40
            assert min(v.change.gt(0).sum(),v.change.lt(0).sum())>=25
            i,j=np.where(v.mature.values[:,None]<v.origin.values[None,:])
            for m,b in pairs:
                result=dict(cut=cut,wait=wait,model=m,ref=b,n=len(v))
                for p,name in [(1,"mae"),(2,"mse")]:
                    baseline=(v[b]-v.truth).abs()**p
                    delta=baseline-(v[m]-v.truth).abs()**p
                    vec=delta.to_numpy()
                    pick=np.argmax(vec[i]+vec[j])
                    def score(mask):return delta[mask].sum()/baseline[mask].sum()
                    metrics=dict(full=score(v.year.notna()),split=score(sep),trim=score(~np.isin(np.arange(len(v)),[i[pick],j[pick]])),
                        year=min(score(v.year!=t) for t in v.year.unique()),pandemic=score(~v.year.between(2020,2021)),
                        energy=score(~v.year.between(2022,2023)))
                    result.update({name+"_"+k:q for k,q in metrics.items()})
                    good &= min(metrics.values())>0 and (p==1 or metrics["full"]>=.01)
                if wait==0 and b=="C":skill=result["mse_full"]
                controls.append(result)
                for block in [1,2]:
                    prob=test(v,delta,block)
                    adj=min(1.,112*prob)
                    passed+=int(adj<=.05)
                    tests.append(dict(cut=cut,wait=wait,model=m,ref=b,block=block,n=len(v),p=prob,adjusted=adj))
        groups.append(dict(cut=int(cut),n=len(v),skill=float(skill),robust=bool(good),passed=passed,
                   status="HISTORICAL_LIMITED" if good and passed==28 else "REJECTED"))
    d=pd.DataFrame(tests)
    out(d,"r1730/tests.csv");out(pd.DataFrame(controls),"r1730/controls.csv")
    put("r1730/results.json",dict(n=len(x),tests=len(d),groups=groups))
    print(groups)
    print(d[d.adjusted<=.05].groupby(["cut","wait","model","ref"]).size())
def match():
    info={}
    lock=read("r1725/lock.json")
    assert lock["sha256_lf"]==hashlib.sha256(Path("r1725/frozen.csv").read_text(encoding="utf-8-sig").encode()).hexdigest()
    for name,other,index,eq,values in [("main","independent",ids,exact,nums),("tests","independent_tests",["cut","wait","model","ref","block"],["n"],["p"]),
                                      ("../r1725/frozen","independent_forward",ids,[],["latest","S","C","Sx","Cx"])]:
        def fetch(k):
            a=pd.read_csv("r1730/"+k+".csv")
            if other=="independent_forward":a=a[a.cut==15]
            return a.set_index(index).sort_index()
        a=fetch(name);b=fetch(other)
        assert a.index.is_unique and a.index.equals(b.index) and a[eq].eq(b[eq]).all().all()
        assert a[values].notna().all().all() and b[values].notna().all().all()
        diff=(a[values]-b[values]).abs().max()
        assert diff.max()<1.e-8,diff
        info[name if name in ["main","tests"] else "forward"]=dict(n=len(a),maxdiff=diff.to_dict())
    put("r1730/pairs.json",info)
    print(info)
if __name__=="__main__":run();match()
