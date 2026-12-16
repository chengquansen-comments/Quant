"""Reconcile only pinned macro research. Neither rows nor correlated hypotheses count as independent dates."""
from scope1266 import read,put,out,pd,np,subprocess,json,Counter,Path,scope
lock="5c9d350d4650d261fcc1502e2f4327ea700759d0"
def run():
    old=read("audit1266.json")
    prior=json.loads(subprocess.check_output(["git","show",old["source"]+":./ledger.json"]))
    live=json.loads(subprocess.check_output(["git","show",lock+":./ledger.json"]))
    assert scope(prior)==scope(live,418,1266)==scope(read("ledger.json"),418,1266)
    tracked=scope(live,418,1322)
    assert tracked==scope(read("ledger.json"),418,1322)
    new=scope(live,1267,1322)
    assert len({r["path"].split("/")[0] for r in new})==56
    assert all(Path(r["path"]).exists() for r in new)
    assert all(np.isfinite(r["skill"]) for r in new if r.get("skill") is not None)
    q=[r for r in new if r["stage"]=="L2"]
    assert len(q)==10 and Counter(a["outcome"] for a in q)==dict(REJECTED=8,BLOCKED=2)
    def counts(v):return dict(Counter(t["stage"]+" "+t["outcome"] for t in v))
    raw=pd.read_csv("audit1266-tests.csv")
    p=pd.read_csv("r1291/tests.csv")
    j=pd.read_csv("r1291/independent_tests.csv")
    m=p.merge(j,on=["axis","stage","ref","block","n"],validate="one_to_one")
    assert len(m)==96 and (m.p_x==m.p_y).all() and np.allclose(m.adjusted,np.minimum(m.p_x*192,1))
    additions=[dict(round=1291,model=r.axis+"-"+r.stage,base=r.ref,block=r.block,p=r.p,registered_size=192,
        registered_adj=r.adjusted,status="REJECTED") for r in p.itertuples()]
    v=pd.concat([raw,pd.DataFrame(additions)],ignore_index=True)
    v["all_actual_sensitivity"]=np.minimum(1,v.p*len(v))
    v["conservative_union"]=np.maximum(v.all_actual_sensitivity,v.registered_adj)
    out(v,"audit1322-tests.csv")
    cross=[]
    for a,k,path,dates in [(1291,"predictions","r1291/main.csv","issued"),(1310,"main","r1310/main.csv","origin")]:
        pair=read(f"r{a}/pairs.json")[k]
        r=pd.read_csv(path)
        assert len(r)==pair["n"]
        cross.append(dict(round=a,n=len(r),dates=r[dates].nunique(),first=r[dates].min(),last=r[dates].max()))
    info=dict(first=418,last=1322,source=lock,previous="audit1266.json",rounds=905,ledger_rows=len(tracked),
       counts=counts(tracked),extra=counts(new),tests=len(v),added_tests=len(additions),paired=cross,
       carry_max=float(v[(v["round"]==457)&(v["model"]=="g-2-S")].all_actual_sensitivity.max()))
    put("audit1322.json",info)
    print(info)
if __name__=="__main__":run()
