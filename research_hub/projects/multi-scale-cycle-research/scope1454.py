"""Verify the frozen through-R1453 ledger, full-pair tests and evidence readiness. No external I/O."""
from scope1266 import read,put,out,pd,np,subprocess,json,Counter,Path,scope
import hashlib
lock="948cbc0a6cc718073fc16a6d86d06d51c437ca8f"
def run():
    old=read("audit1414.json")
    before=json.loads(subprocess.check_output(["git","show",old["source"]+":./ledger.json"]))
    pinned=json.loads(subprocess.check_output(["git","show",lock+":./ledger.json"]))
    assert scope(before,418,1414)==scope(pinned,418,1414)
    actual=scope(pinned,418,1453)
    assert actual==scope(read("ledger.json"),418,1453)
    recent=scope(pinned,1415,1453)
    assert len({r["path"].split("/")[0] for r in actual})==1036
    assert all(Path(r["path"]).is_file() for r in actual)
    l2=[r for r in recent if r["stage"]=="L2"]
    assert len(l2)==3 and all(r["outcome"]=="BLOCKED" for r in l2)
    pair=read("r1421/pairs.json")
    assert pair["main"]["n"]==250 and pair["main"]["mismatches"]==0
    a=pd.read_csv("r1421/tests.csv")
    b=pd.read_csv("r1421/independent_tests.csv")
    v=a.merge(b,on=["stage","ref","n","won","lost"],validate="one_to_one")
    assert len(v)==18 and (v.p_x-v.p_y).abs().max()<1e-9 and np.allclose(v.adjusted,np.minimum(v.p_x*360,1))
    assert (v.adjusted>.05).all()
    for n in [1103,1324,1397]:
        p=f"r{n}/preview.json"
        original=subprocess.check_output(["git","show",lock+":./"+p])
        assert original.replace(b"\r\n",b"\n")==Path(p).read_bytes().replace(b"\r\n",b"\n")
        assert json.loads(original)["status"]=="UNSCORED"
    def totals(arr):return dict(Counter(r["stage"]+" "+r["outcome"] for r in arr))
    stats=dict(source=lock,first=418,last=1453,rounds=1036,ledger_rows=len(actual),counts=totals(actual),
       incremental=totals(recent),previous="audit1414.json",prior_resampling_tests=old["tests"],additional_binomial_tests=len(v),
       date_pairs=pair["main"]["n"],receipts=["r1103/preview.json","r1324/preview.json","r1397/preview.json"])
    put("r1454/summary.json",stats)
    table=[]
    for n in [957,1113,1297,1344,1373,1405,1443]:
        tests=[r for r in actual if r["path"].startswith(f"r{n}/") and r["stage"]=="L1"]
        assert tests
        table.append(dict(round=n,n=len(tests),paths=tests[0]["path"],**Counter(r["outcome"] for r in tests)))
    out(pd.DataFrame(table).fillna(0),"r1454/families.csv")
    print(stats)
if __name__=="__main__":run()
