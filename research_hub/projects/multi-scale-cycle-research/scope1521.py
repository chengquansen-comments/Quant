"""Reconcile controls and L2 attribution against an immutable historical ledger."""
from scope1266 import read,put,out,pd,np,subprocess,json,Counter,Path,scope
lock="78baeedb1f5df7c203fb71497a10597b3682b1c6"
def run():
    old=read("r1454/summary.json")
    before=json.loads(subprocess.check_output(["git","show",old["source"]+":./ledger.json"]))
    pinned=json.loads(subprocess.check_output(["git","show",lock+":./ledger.json"]))
    assert scope(before,418,1453)==scope(pinned,418,1453)
    actual=scope(pinned,418,1520)
    assert actual==scope(read("ledger.json"),418,1520)
    recent=scope(pinned,1454,1520)
    assert len({r["path"].split("/")[0] for r in actual})==1103
    assert all(Path(r["path"]).is_file() for r in actual)
    l2=[r for r in recent if r["stage"]=="L2"]
    assert Counter(y["outcome"] for y in l2)==dict(BLOCKED=3,REJECTED=2)
    results=[]
    for n,factor in [(1479,896),(1497,64),(1498,108),(1511,792)]:
        root=Path("r"+str(n))
        a=pd.read_csv(root/"tests.csv")
        b=pd.read_csv(root/"independent_tests.csv")
        fields=[k for k in b if k!="p"]
        c=a.merge(b,on=fields,validate="one_to_one")
        assert len(c)==len(a)==len(b)
        assert (c.p_x-c.p_y).abs().max()<1e-9
        assert np.allclose(c.adjusted,np.minimum(1,c.p_x*factor))
        q=read(root/"pairs.json")
        results.append(dict(round=n,adjustment=factor,n=len(c),passed=c.adjusted.le(.05).sum(),maxdiff=(c.p_x-c.p_y).abs().max(),
                      paths=q.get("main",q.get("forecasts",{})).get("n",0)))
    d=pd.DataFrame(results)
    out(d,"r1521/confirmations.csv")
    def totals(arr):return dict(Counter(r["stage"]+" "+r["outcome"] for r in arr))
    new_tests=int(d.n.sum());assert new_tests==110
    stats=dict(source=lock,first=418,last=1520,rounds=1103,ledger_rows=len(actual),counts=totals(actual),
        incremental=totals(recent),previous="r1454/summary.json",additional_block_tests=new_tests,
        resampling_tests=old["prior_resampling_tests"]+new_tests,binomial=old["additional_binomial_tests"])
    put("r1521/summary.json",stats)
    print(stats)
if __name__=="__main__":run()
