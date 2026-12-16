"""Reconcile controls and L2 attribution against an immutable historical ledger."""
from scope1266 import read,put,out,pd,np,subprocess,json,Counter,Path,scope
lock="8b90da07c0cc9cc432ef2851f79b779edb534c33"
def run():
    old=read("r1734/summary.json")
    before=json.loads(subprocess.check_output(["git","show",old["source"]+":./ledger.json"]))
    pinned=json.loads(subprocess.check_output(["git","show",lock+":./ledger.json"]))
    assert scope(before,418,1733)==scope(pinned,418,1733)
    actual=scope(pinned,418,1768)
    assert actual==scope(read("ledger.json"),418,1768)
    recent=scope(pinned,1734,1768)
    assert len({r["path"].split("/")[0] for r in actual})==1351
    assert all(Path(r["path"]).is_file() for r in actual)
    l2=[r for r in recent if r["stage"]=="L2"]
    assert Counter(y["outcome"] for y in l2)==dict(BLOCKED=2,REJECTED=2)
    results=[]
    for n,factor in [(1742,8800),(1762,112)]:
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
    out(d,"r1769/confirmations.csv")
    def totals(arr):return dict(Counter(r["stage"]+" "+r["outcome"] for r in arr))
    new_tests=int(d.n.sum());assert new_tests==108
    assert read("r1768/pairs.json")["n"]==28 and read("r1768/pairs.json")["complete"]==24
    signs=pd.read_csv("r1768/signs.csv")
    assert len(signs)==8 and signs.ties.sum()==1
    for n,factor,num in [(1679,19800,30),(1742,8800,80)]:
        check=pd.read_csv(f"r1745/exact{n}.csv")
        assert len(check)==num and check.adjusted.min()>.05
        assert np.allclose(check.adjusted,np.minimum(1,check.mass/check.total*factor))
    assert pd.read_csv("r1743/resolution.csv").tests.sum()==1302
    stats=dict(source=lock,first=418,last=1768,rounds=1351,ledger_rows=len(actual),counts=totals(actual),
        incremental=totals(recent),previous="r1734/summary.json",additional_block_tests=new_tests,
        resampling_tests=old["resampling_tests"]+new_tests,binomial=old["binomial"]+8,rotations=old["rotations"])
    put("r1769/summary.json",stats)
    print(stats)
if __name__=="__main__":run()
