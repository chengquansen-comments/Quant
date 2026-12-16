"""Reconcile controls and L2 attribution against an immutable historical ledger."""
from scope1266 import read,put,out,pd,np,subprocess,json,Counter,Path,scope
lock="d4f20d3f8e7dceb92b5b912a1ac4a6e1657a3212"
def run():
    old=read("r1610/summary.json")
    before=json.loads(subprocess.check_output(["git","show",old["source"]+":./ledger.json"]))
    pinned=json.loads(subprocess.check_output(["git","show",lock+":./ledger.json"]))
    assert scope(before,418,1609)==scope(pinned,418,1609)
    actual=scope(pinned,418,1650)
    assert actual==scope(read("ledger.json"),418,1650)
    recent=scope(pinned,1610,1650)
    assert len({r["path"].split("/")[0] for r in actual})==1233
    assert all(Path(r["path"]).is_file() for r in actual)
    l2=[r for r in recent if r["stage"]=="L2"]
    assert Counter(y["outcome"] for y in l2)==dict(BLOCKED=1,REJECTED=2)
    results=[]
    for n,factor in [(1650,2304)]:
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
    out(d,"r1651/confirmations.csv")
    def totals(arr):return dict(Counter(r["stage"]+" "+r["outcome"] for r in arr))
    new_tests=int(d.n.sum());assert new_tests==64
    for n,length in [(1636,105),(1642,233)]:
        a=pd.read_csv(f"r{n}/main.csv")
        b=pd.read_csv(f"r{n}/independent.csv")
        assert len(a)==len(b)==length and a.equals(b)
    w=a[a.warning==1]
    assert len(w)==36 and (w.real==w.quick).all() and w.real.sum()==30
    assert read("r1642/results.json")["adjusted"]==20/(2**6)
    stats=dict(source=lock,first=418,last=1650,rounds=1233,ledger_rows=len(actual),counts=totals(actual),
        incremental=totals(recent),previous="r1610/summary.json",additional_block_tests=new_tests,
        resampling_tests=old["resampling_tests"]+new_tests,binomial=old["binomial"]+1,rotations=old["rotations"])
    put("r1651/summary.json",stats)
    print(stats)
if __name__=="__main__":run()
