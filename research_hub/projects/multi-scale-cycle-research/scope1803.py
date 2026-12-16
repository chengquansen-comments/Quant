"""Reconcile controls and L2 attribution against an immutable historical ledger."""
from scope1266 import read,put,out,pd,np,subprocess,json,Counter,Path,scope
lock="3230259ea87b461a498b52524fd2f41a403a2f9b"
def run():
    old=read("r1769/summary.json")
    before=json.loads(subprocess.check_output(["git","show",old["source"]+":./ledger.json"]))
    pinned=json.loads(subprocess.check_output(["git","show",lock+":./ledger.json"]))
    assert scope(before,418,1768)==scope(pinned,418,1768)
    actual=scope(pinned,418,1802)
    assert actual==scope(read("ledger.json"),418,1802)
    recent=scope(pinned,1769,1802)
    assert len({r["path"].split("/")[0] for r in actual})==1385
    assert all(Path(r["path"]).is_file() for r in actual)
    l2=[r for r in recent if r["stage"]=="L2"]
    assert Counter(y["outcome"] for y in l2)==dict(BLOCKED=1,REJECTED=6)
    results=[]
    for n,factor in [(1784,144),(1794,280)]:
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
    out(d,"r1803/confirmations.csv")
    def totals(arr):return dict(Counter(r["stage"]+" "+r["outcome"] for r in arr))
    new_tests=int(d.n.sum());assert new_tests==260
    a=pd.read_csv("r1802/tests.csv")
    b=pd.read_csv("r1802/second_path.csv")
    assert len(a)==len(b)==144 and a.equals(b)
    assert np.allclose(a.adjusted,np.minimum(1,a.p*11880))
    assert read("r1802/pairs.json")["main"]["n"]==632
    stats=dict(source=lock,first=418,last=1802,rounds=1385,ledger_rows=len(actual),counts=totals(actual),
        incremental=totals(recent),previous="r1769/summary.json",additional_block_tests=new_tests,
        resampling_tests=old["resampling_tests"]+new_tests+len(a),additional_exact_block_tests=len(a),binomial=old["binomial"],rotations=old["rotations"])
    put("r1803/summary.json",stats)
    print(stats)
if __name__=="__main__":run()
