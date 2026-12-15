"""Aggregate audit frozen at R578. Overlap keys are not independent events."""
from pathlib import Path
from collections import Counter
from update import read,put
from turn422 import pd,np,out
import re,subprocess
LOCK="326a844a15bb3db714f68d2f5331811d846fec6e"
# freeze, reference implementation, independent implementation, adjusted family, primary controls, blocks
checks={
430:(430,431,431,40,["S","C","Sx","Cx"],[4,12]),
431:(430,431,431,40,["S","C","flat"],[4,12]),
451:(451,451,451,92,["S","C"],[4,12]),
456:(456,456,456,16,["S","C"],[4,12]),
457:(457,457,457,32,["B","F"],[4,12]),
478:(478,478,478,800,["S","C","Z","W"],[12,24]),
484:(484,484,484,8,["S","F"],[4,12]),
491:(491,491,491,72,["S","C","J"],[6,12]),
526:(526,527,526,0,[],[]),
542:(542,542,542,132,["S","C"],[4,13])}
def scoped(ledger):
    return [r for r in ledger if 418<=int(r["path"].split("/")[0][1:])<=578]
def history(n):
    d=pd.read_csv("r482/predictions.csv" if n==484 else f".local/r{n}.csv")
    if n in [431,456,457]:
        return {("reversal",r.axis,int(r.h),r.origin):int(r.y) for r in d.itertuples()}
    if n==484:
        return {("reversal","g",2,r.origin):int(r.y) for r in d.itertuples()}
    if n in [430,451]:
        return {(n,r.axis,r.origin):r.y for r in d.itertuples()}
    if n==542:return {(n,r.task,r.asset,r.start):r.y for r in d.itertuples()}
    return {(n,r.origin):r.y for r in d.itertuples()}
def cohort(ledger):
    refs=[];pvals=[];seen={}
    for n,(fr,main,review,mult,controls,blocks) in checks.items():
        path=f"r{n}"
        records=[r for r in ledger if r["path"]==path+"/results.json"]
        status=Counter(r["outcome"] for r in records)
        src="credit527.py" if n==526 else f"validate{main}.py"
        files=[f"freeze{fr}.md",src,f"review{review}.py",f"{path}/pairs.json"]
        assert all(Path(name).is_file() for name in files)
        pair=read(files[-1])
        pairs=pair.get("n",0)
        a=read(path+"/results.json");b=read(path+"/independent.json")
        overlap=0
        if n!=526:
            rows=history(n)
            assert len(rows)==pairs
            overlap=len(set(seen).intersection(rows))
            for k in set(seen).intersection(rows):assert rows[k]==seen[k]
            seen.update(rows)
            if n in (478,491):a,b={"all":a},{"all":b}
            for id,v in a.items():
                for base in controls:
                    t=v["tests"][base];w=b[id]["tests"][base]
                    assert abs(t["skill"]-w["skill"])<1e-9
                    for h in blocks:
                        p=t["p"+str(h)]
                        assert w["p"+str(h)]==p
                        adjusted=min(1,p*mult)
                        assert np.isclose(t.get("adj"+str(h),t.get("adjusted"+str(h))),adjusted)
                        pvals.append(dict(round=n,model=id,base=base,block=h,p=p,registered_size=mult,
                                      registered_adj=adjusted,status=v["status"]))
            assert sum(g["round"]==n for g in pvals)==pair["bootstrap_checks"]
        refs.append(dict(round=n,freeze=files[0],primary=src,independent=files[2],audit=files[3],
            decisions=len(records),blocked=status["BLOCKED"],limited=status["HISTORICAL_LIMITED"],rejected=status["REJECTED"],
            rows=pairs,repeated=overlap,new_keys=pairs-overlap,event_checks=62 if n==526 else 0,
            raw_tests=pair.get("bootstrap_checks",0),registered_family=mult))
    references=pd.DataFrame(refs)
    p=pd.DataFrame(pvals)
    p["all_actual_sensitivity"]=np.minimum(1,len(p)*p.p)
    p["conservative_union"]=np.maximum(p.all_actual_sensitivity,p.registered_adj)
    assert len(p)==138
    out(references,"r579/scope.csv")
    out(p,"r580/tests.csv")
    return dict(compared_rows=int(references.rows.sum()),unique_target_keys=len(seen),
             recurring=int(references.repeated.sum()),event_checks=62,raw_p=len(p))
def sensitivity():
    a=pd.read_csv(".local/r457.csv")
    a=a[(a.axis=="g")&(a.h==2)].copy()
    q=pd.PeriodIndex(a.origin,freq="Q")
    rows=[]
    for phase in range(3):
        g=a[q.asi8%3==phase]
        n=len(g)
        b=(g.F-g.y).to_numpy()**2
        s=(g.S-g.y).to_numpy()**2
        rng=np.random.default_rng(20261216)
        starts=rng.integers(0,n,size=(19999,(n+3)//4))
        take=((starts[:,:,None]+np.arange(4))%n).reshape(len(starts),-1)[:,:n]
        gains=1-s[take].sum(axis=1)/b[take].sum(axis=1)
        low,hi=np.quantile(gains,[.025,.975])
        rows.append(dict(phase=phase,first=g.origin.min(),last=g.origin.max(),n=n,hits=g.y.sum(),
          brier_S=s.mean(),brier_F=b.mean(),gain=1-s.sum()/b.sum(),low=low,high=hi))
    out(pd.DataFrame(rows),"r581/intervals.csv")
def verify():
    ledger=scoped(read("ledger.json"))
    frozen=scoped(__import__("json").loads(subprocess.check_output(["git","show",LOCK+":./ledger.json"])))
    assert ledger==frozen
    counts=Counter((r["stage"],r["outcome"]) for r in ledger)
    assert set(int(r["path"].split("/")[0][1:]) for r in ledger)==set(range(418,579))
    assert len(set(r["id"] for r in ledger))==len(ledger)
    linked=0
    for n in range(418,579):
        p=Path(f"r{n}/state.md")
        for url in re.findall(r"\]\(([^)]+)\)",p.read_text(encoding="utf8")):
            if url.startswith("https://"):continue
            assert (p.parent/url).exists(),url
            linked+=1
    totals=cohort(ledger)
    sensitivity()
    status=dict(through=578,commit=LOCK,rounds=161,rows=len(ledger),counts={" ".join(k):v for k,v in counts.items()},
                evidence_links=linked,**totals)
    Path("r582").mkdir(exist_ok=True)
    put("r582/status.json",status)
    print(status)
if __name__=="__main__":verify()
