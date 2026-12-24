"""Recompute published paths, interactions, candidate utilities and vetoes. Python 3.10+ NumPy."""
from pathlib import Path
from zipfile import ZipFile
from io import BytesIO,StringIO
from hashlib import sha256
import csv,json
import numpy as np

D=Path(__file__).resolve().parent
def table(key):
    with (D/key).open(encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))
def near(x,y):
    np.testing.assert_allclose(x,y,rtol=1.e-8,atol=1.e-9)
def stats(nav,days):
    assert min(nav)>0 and np.isfinite(nav).all()
    yrs=(np.datetime64(days[-1])-np.datetime64(days[0])).astype(int)/365.25
    rate=np.expm1(np.log(nav[-1]/nav[0])/yrs)
    dd=max(1-nav/np.maximum.accumulate(nav))
    return rate,dd,rate/dd
def check_score(z,key):
    value={name[len(key):]:v for name,v in z.items() if name.startswith(key)}
    scores=value["guard"]
    rows=[]
    indices=np.argwhere(np.isfinite(scores))
    for t,j in indices:
        window=np.arange(max(int(value["start"]),t-762),t-6)
        valid=window[(value["side"][window]==value["side"][t]) & (value["safe"][window,j]>0)]
        idx=[]
        for day in valid:
            if not idx or day>=idx[-1]+6:
                idx.append(day)
        assert idx[-1]+6<t and len(idx)>=8 and value["dates"][idx[0]][:4]!=value["dates"][idx[-1]][:4]
        d=value["joint"][idx]-value["joint"][t]
        weights=np.exp(np.log(2)*(np.array(idx)-t)/252-.5*(d*d).sum(1))
        n=weights.sum()**2/(weights@weights)
        assert n>=8-1e-9
        y=value["labels"][idx,j]
        avg=np.average(y,weights=weights)
        se=np.sqrt(np.average((y-avg)**2,weights=weights)/(n-1))
        mask=np.arange(len(y))!=np.argmax(y)
        rem=np.average(y[mask],weights=weights[mask])
        score=avg-se if rem>0 else min(0.,avg-se)
        rows.append([avg,se,rem,n,idx[-1]+6,score])
    if rows:
        near(rows,np.column_stack([value["stats"][tuple(indices.T)],scores[tuple(indices.T)]]))
    return len(rows)

def main():
    hashes=json.loads((D/"manifest.json").read_bytes())["sha256"]
    for name,h in hashes.items():
        assert sha256((D/name).read_bytes()).hexdigest()==h,name
    store={}
    tests={}
    with ZipFile(D/"paths.zip") as z:
        for sub in ("","audit/","stress/"):
            rec=json.loads((D/sub/"results.json").read_bytes())
            assert rec["protocol_sha256"]==hashes[sub+"protocol.json"]
            assert rec["audit_code"] in hashes.values()
            tests[sub]=rec["results"]
            for name,h in rec["artifacts_sha256"].items():
                if sub+name in hashes:
                    assert hashes[sub+name]==h
                    continue
                blob=z.read(sub+name)
                assert sha256(blob).hexdigest()==h
                if name.endswith("csv"):
                    ledger=list(csv.DictReader(StringIO(blob.decode("utf-8-sig"))))
                else:
                    with np.load(BytesIO(blob)) as f:
                        store[sub+name[:-4]]={k:f[k] for k in f.files}
    def obj(name):
        return json.loads((D/name).read_bytes())
    spec=obj("protocol.json")
    assert spec["first_protocol"]==hashes["failed/main/protocol.json"]
    assert spec["failure"]==hashes["failed/main/failed_run.json"]
    assert obj("audit/protocol.json")["failure"]==hashes["failed/veto/failed_run.json"]
    assert obj("audit/protocol.json")["data_visibility"]["parent"]==hashes["results.json"]
    primary=table("metrics.csv")
    navs={}
    for q in primary:
        b,c,w,k,m=[q[key] for key in ("book","cost","window","arm","mode")]
        z=store[b+"_"+c]
        j=spec["variants"][b].index(q["version"])
        v=z[w][:,j,0] if m=="normal" else z[m+"_"+k]
        near([*stats(v,z[w+"_dates"]),v[-1]],[float(q[key]) for key in ("cagr","drawdown","calmar","ending")])
        if w=="test" and m=="normal":
            navs[b,c,k]=v
    count=0
    for b,test in tests[""]["tests"].items():
        for ref in ("parent","time"):
            for c,arm in test[ref]["by_cost"].items():
                for name,nav in store[f"{ref}_{b}_{c}_omit"].items():
                    a=arm["omissions"][name]
                    near([*stats(nav,store[b+"_"+c]["test_dates"]),nav[-1]/navs[b,c,ref][-1]-1],
                         [a[k] for k in ("cagr","drawdown","calmar","relative")])
                    count+=1
    grouped={}
    for q in ledger:
        grouped.setdefault((q["book"],q["cost"],q["arm"]),[]).append(q)
    for (b,c,k),rows in grouped.items():
        dates=store[b+"_"+c]["test_dates"]
        assert [x["day"] for x in rows]==list(dates[:-1])
        assert [x["execution"] for x in rows]==list(dates[1:])
        flows=np.array([float(q["net"]) for q in rows])
        near(np.cumprod(1+flows) if b=="S117" else 100000+np.cumsum(flows),navs[b,c,k][1:])
        for i,q in enumerate(rows):
            if k=="guard" and float(q["dk"]):
                j=spec["parameters"]["steps"].index(float(q["dk"]))
                near(float(q["score"]),store["scores"][b+"-"+q["symbol"]+"-guard"][-1301+i,j])
    roots=sum(check_score(store["scores"],key[:-4]) for key in store["scores"] if key.endswith("-side"))
    origins=table("origins.csv")
    for q in origins:
        a=float(q["ir21"])
        near(a/(20+a*a)**.5,float(q["T21"]))
        if q["target"]=="account":
            near(float(q["value"]),float(q["plus"])-float(q["minus"]))
    surface=table("surface.csv")
    for q in surface:
        s=float(q["scale"])
        ix=lambda x:sum(abs(float(x["Z"]))>=s*j for j in (.5,1.,2.))
        iy=lambda x:sum(float(x["A"])>=s*j for j in (-1.,1.))
        sel=[float(x["value"]) for x in origins if all(x[k]==q[k] for k in ("symbol","period","target","side"))
             and ix(x)==int(q["size"]) and iy(x)==int(q["trend"])]
        assert len(sel)==int(q["n"])
        if sel:
            near([np.mean(sel),np.median(sel)],[float(q["mean"]),float(q["median"])])
    interactions=table("interactions.csv")
    holm=0.
    for i,q in enumerate(sorted(interactions,key=lambda t:float(t["p"] or 1.))):
        if not q["p"]:
            continue
        rows=[x for x in origins if all(x[k]==q[k] for k in ("symbol","period","target","side"))]
        a,h,y=np.array([[float(v["A"]),np.arcsinh(abs(float(v["Z"]))),float(v["value"])] for v in rows]).T
        base=np.column_stack([np.ones(len(a)),h,a])
        def partial(z):
            return z-base@np.linalg.pinv(base)@z
        r=partial(a*h)
        near(r@partial(y)/(r@r),float(q["beta"]))
        holm=max(holm,min(1.,(14-i)*float(q["p"])))
        near(holm,float(q["holm"]))
    vetoes=table("audit/withdrawals.csv")
    segments=table("audit/segments.csv")
    for q in vetoes+segments:
        b,c,k=(q[x] for x in ("book","cost","arm"))
        key=b+"_"+c
        v=store["audit/"+key][k+"-"+q.get("ix",q.get("section"))]
        agg=stats(v,store[key]["test_dates"])
        if "ix" in q:
            i=int(q["ix"])
            gap=1.e4*np.log(navs[b,c,k]/v)
            near([*agg[:2],gap[i+1],gap[-1]],[float(q[j]) for j in ("veto_cagr","veto_dd","first","end")])
            if q["six"]:
                near(gap[i+6],float(q["six"]))
        else:
            near(agg[:2],[float(q[j]) for j in ("cagr","dd")])
    for k,v in store["stress/trend"].items():
        near(stats(v,store["S117_main"]["test_dates"]),[tests["stress/"][k][i] for i in ("cagr","drawdown","calmar")])
    counts=(len(primary),count,len(ledger),len(surface),len(interactions),len(vetoes),len(segments),roots)
    assert counts[:7]==(298,156,78000,1008,14,221,98)
    print("PASS paths/blocks/daily/cells/tests/vetoes/calendar removals/scores",counts)

if __name__=="__main__":
    main()
