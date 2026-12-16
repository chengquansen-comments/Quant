"""Reconcile controls and L2 attribution against an immutable historical ledger."""
from scope1266 import read,put,out,pd,np,subprocess,json,Counter,Path,scope
lock="35eaa6b93ae5d22e2cb384f4d1c7499fde166803"
def run():
    old=read("r1561/summary.json")
    before=json.loads(subprocess.check_output(["git","show",old["source"]+":./ledger.json"]))
    pinned=json.loads(subprocess.check_output(["git","show",lock+":./ledger.json"]))
    assert scope(before,418,1560)==scope(pinned,418,1560)
    actual=scope(pinned,418,1609)
    assert actual==scope(read("ledger.json"),418,1609)
    recent=scope(pinned,1561,1609)
    assert len({r["path"].split("/")[0] for r in actual})==1192
    assert all(Path(r["path"]).is_file() for r in actual)
    l2=[r for r in recent if r["stage"]=="L2"]
    assert Counter(y["outcome"] for y in l2)==dict(BLOCKED=7)
    results=[]
    for n,factor in [(1569,144),(1582,768),(1590,96),(1609,192)]:
        root=Path("r"+str(n))
        a=pd.read_csv(root/"tests.csv")
        b=pd.read_csv(root/"independent_tests.csv")
        fields=[k for k in b if k not in ["p","rho"]]
        c=a.merge(b,on=fields,validate="one_to_one")
        assert len(c)==len(a)==len(b)
        assert (c.p_x-c.p_y).abs().max()<1e-9
        if n==1590:assert np.allclose(c.rho_x,c.rho_y,atol=1.e-9,rtol=0)
        assert np.allclose(c.adjusted,np.minimum(1,c.p_x*factor))
        q=read(root/"pairs.json")
        results.append(dict(round=n,adjustment=factor,n=len(c),passed=c.adjusted.le(.05).sum(),maxdiff=(c.p_x-c.p_y).abs().max(),
                      paths=q.get("main",q.get("forecasts",{})).get("n",0)))
    d=pd.DataFrame(results)
    out(d,"r1610/confirmations.csv")
    def totals(arr):return dict(Counter(r["stage"]+" "+r["outcome"] for r in arr))
    new_tests=int(d[d['round']!=1590].n.sum());assert new_tests==168 and d.n.sum()==176
    stats=dict(source=lock,first=418,last=1609,rounds=1192,ledger_rows=len(actual),counts=totals(actual),
        incremental=totals(recent),previous="r1561/summary.json",additional_block_tests=new_tests,
        resampling_tests=old["resampling_tests"]+new_tests,binomial=old["binomial"],rotations=8)
    put("r1610/summary.json",stats)
    print(stats)
if __name__=="__main__":run()
