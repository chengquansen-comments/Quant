"""Reconcile controls and L2 attribution against an immutable historical ledger."""
from scope1266 import read,put,out,pd,np,subprocess,json,Counter,Path,scope
lock="a429029ee2e872f4ed4c91ef410ac9819eb070a1"
def run():
    old=read("r1651/summary.json")
    before=json.loads(subprocess.check_output(["git","show",old["source"]+":./ledger.json"]))
    pinned=json.loads(subprocess.check_output(["git","show",lock+":./ledger.json"]))
    assert scope(before,418,1650)==scope(pinned,418,1650)
    actual=scope(pinned,418,1679)
    assert actual==scope(read("ledger.json"),418,1679)
    recent=scope(pinned,1651,1679)
    assert len({r["path"].split("/")[0] for r in actual})==1262
    assert all(Path(r["path"]).is_file() for r in actual)
    l2=[r for r in recent if r["stage"]=="L2"]
    assert Counter(y["outcome"] for y in l2)==dict(BLOCKED=1,REJECTED=2)
    results=[]
    for n,factor in [(1672,900),(1679,19800)]:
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
    out(d,"r1680/confirmations.csv")
    def totals(arr):return dict(Counter(r["stage"]+" "+r["outcome"] for r in arr))
    new_tests=int(d.n.sum());assert new_tests==70
    amended=pd.read_csv("r1671/revised.csv")
    original=pd.read_csv("r1671/scores.csv")
    joined=original.merge(amended,on=["id","asset","h","source"],validate="one_to_one")
    assert len(joined)==45 and joined.outcome_x.eq(joined.outcome_y).all()
    assert joined.skill_x.ne(joined.skill_y).sum()==22
    entries=[r for r in recent if r["path"]=="r1671/revised.csv"]
    assert len(entries)==45
    for x in entries:
        row=amended[amended.id=="-".join(x["id"].split("-")[1:])].iloc[0]
        assert x["outcome"]==row.outcome and abs(row.skill-x["skill"])<1.e-9 and x["n"]==row.n
    stats=dict(source=lock,first=418,last=1679,rounds=1262,ledger_rows=len(actual),counts=totals(actual),
        incremental=totals(recent),previous="r1651/summary.json",additional_block_tests=new_tests,
        resampling_tests=old["resampling_tests"]+new_tests,binomial=old["binomial"],rotations=old["rotations"])
    put("r1680/summary.json",stats)
    print(stats)
if __name__=="__main__":run()
