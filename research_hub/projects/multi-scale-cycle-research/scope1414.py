"""Extend the pinned evidence totals. No promotion based on hindsight."""
from scope1266 import read,put,out,pd,np,subprocess,json,Counter,Path,scope
lock="87c3873481e66d04f5f7df9bcadfc2e2eda7a1c2"
def run():
    old=read("audit1322.json")
    prev=json.loads(subprocess.check_output(["git","show",old["source"]+":./ledger.json"]))
    raw=json.loads(subprocess.check_output(["git","show",lock+":./ledger.json"]))
    cur=scope(raw,418,1414)
    assert scope(prev,418,1322)==scope(raw,418,1322)
    assert cur==scope(read("ledger.json"),418,1414)
    recent=scope(raw,1323,1414)
    assert len({r["path"].split("/")[0] for r in cur})==997
    assert all(Path(r["path"]).is_file() for r in cur)
    assert all(np.isfinite(r.get("skill",0)) for r in recent)
    l2=[r for r in recent if r["stage"]=="L2"]
    assert Counter(r["outcome"] for r in l2)==dict(REJECTED=4,BLOCKED=2)
    registry=[(1345,["w","h"],"predictions","origin",96),(1361,[],"main","origin",1280),(1374,["asset","model"],"main","origin",3696)]
    aggregate=[];paths=[]
    for n,fields,section,date,scale in registry:
        root=Path("r"+str(n))
        a=pd.read_csv(root/"tests.csv")
        b=pd.read_csv(root/"independent_tests.csv")
        check=[k for k in b if k!="p"]
        v=a.merge(b,on=check,validate="one_to_one")
        assert len(v)==len(a)==len(b) and (v.p_x==v.p_y).all()
        assert np.allclose(v.adjusted,np.minimum(1,v.p_x*scale))
        pair=read(root/"pairs.json")
        panel=pd.read_csv(root/"main.csv")
        assert len(panel)==pair[section]["n"] and len(v)==pair["tests"]["n"]
        observations=panel[date].str[:10]
        if n==1374:
            # The key is CPI economic month, not the later shifted close.
            observations=panel.period
        paths.append(dict(round=n,compared=len(panel),dates=observations.nunique(),
                  max_error=max(pair[section]["maxdiff"].values()),tests=len(v),passed_adjusted=int((v.adjusted<=.05).sum())))
        for _,r in a.iterrows():
            name="-".join(str(r[k]) for k in fields) if fields else r["model"]
            status="REJECTED" if n==1345 or n==1374 and r["asset"]=="SOXX_SPY" else "BLOCKED"
            aggregate.append(dict(round=n,model=name,base=r["ref"],block=r.block,p=r.p,
                         registered_size=scale,registered_adj=r.adjusted,status=status))
    new=pd.concat([pd.read_csv("audit1322-tests.csv"),pd.DataFrame(aggregate)],ignore_index=True)
    assert len(new)==554
    new["all_actual_sensitivity"]=np.minimum(1,new.p*len(new))
    new["conservative_union"]=np.maximum(new.all_actual_sensitivity,new.registered_adj)
    carry=new[(new["round"]==457)&(new.model=="g-2-S")].all_actual_sensitivity.max()
    out(new,"audit1414-tests.csv")
    def counts(d):return dict(Counter(r["stage"]+" "+r["outcome"] for r in d))
    info=dict(first=418,last=1414,rounds=997,source=lock,previous="audit1322.json",ledger_rows=len(cur),
          counts=counts(cur),extra=counts(recent),tests=len(new),added_tests=len(aggregate),paired=paths,carry_max=float(carry))
    put("audit1414.json",info)
    print(info)
if __name__=="__main__":run()
