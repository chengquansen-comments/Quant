"""Reconcile controls and L2 attribution against an immutable historical ledger."""
from scope1266 import read,put,out,pd,np,subprocess,json,Counter,Path,scope
lock="d8ddb64296a6ee548e249fa89a1cd722c16351c9"
def run():
    old=read("r1680/summary.json")
    before=json.loads(subprocess.check_output(["git","show",old["source"]+":./ledger.json"]))
    pinned=json.loads(subprocess.check_output(["git","show",lock+":./ledger.json"]))
    assert scope(before,418,1679)==scope(pinned,418,1679)
    actual=scope(pinned,418,1733)
    assert actual==scope(read("ledger.json"),418,1733)
    recent=scope(pinned,1680,1733)
    assert len({r["path"].split("/")[0] for r in actual})==1316
    assert all(Path(r["path"]).is_file() for r in actual)
    l2=[r for r in recent if r["stage"]=="L2"]
    assert Counter(y["outcome"] for y in l2)==dict(BLOCKED=7,REJECTED=5)
    results=[]
    for n,factor in [(1694,480),(1708,1200),(1730,112)]:
        root=Path("r"+str(n))
        a=pd.read_csv(root/"tests.csv")
        b=pd.read_csv(root/"independent_tests.csv")
        fields=[k for k in b if k not in ["p","rho"]]
        c=a.merge(b,on=fields,validate="one_to_one")
        assert len(c)==len(a)==len(b)
        assert (c.p_x-c.p_y).abs().max()<1e-9
        assert np.allclose(c.adjusted,np.minimum(1,c.p_x*factor))
        q=read(root/"pairs.json")
        results.append(dict(round=n,adjustment=factor,n=len(c),passed=c.adjusted.le(.05).sum(),maxdiff=(c.p_x-c.p_y).abs().max(),
                      paths=q.get("main",q.get("forecasts",{})).get("n",0)))
    d=pd.DataFrame(results)
    out(d,"r1734/confirmations.csv")
    def totals(arr):return dict(Counter(r["stage"]+" "+r["outcome"] for r in arr))
    new_tests=int(d.n.sum());assert new_tests==176
    exact=pd.read_csv("r1732/mass.csv")
    assert len(exact)==56 and exact.changed.sum()==1
    assert np.allclose(exact.prob,exact["tail"]/exact.ordered,rtol=1.e-10)
    assert np.allclose(exact.exact,np.minimum(1,112*exact.prob))
    assert read("r1730/pairs.json")["forward"]["n"]==2
    lockfile=read("r1725/lock.json")
    import hashlib
    assert hashlib.sha256(Path("r1725/frozen.csv").read_text(encoding="utf8").encode()).hexdigest()==lockfile["sha256_lf"]
    stats=dict(source=lock,first=418,last=1733,rounds=1316,ledger_rows=len(actual),counts=totals(actual),
        incremental=totals(recent),previous="r1680/summary.json",additional_block_tests=new_tests,
        resampling_tests=old["resampling_tests"]+new_tests,binomial=old["binomial"],rotations=old["rotations"])
    put("r1734/summary.json",stats)
    print(stats)
if __name__=="__main__":run()
