"""Independent NumPy-based audit of the public simulated returns and scores."""
import csv
import io
import json
import hashlib
from pathlib import Path
from zipfile import ZipFile
import numpy as np

D=Path(__file__).resolve().parent
def table(name):
    with (D/name).open(encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))
def near(a,b):
    np.testing.assert_allclose(a,b,rtol=2e-9,atol=2e-9)
def stats(v,days):
    years=(np.datetime64(days[-1])-np.datetime64(days[0])).astype(int)/365.25
    growth=np.expm1(np.log(v[-1]/v[0])/years)
    dd=max(1-v/np.maximum.accumulate(v))
    return growth,dd,growth/dd

def check_scores(arr,key,labels):
    side=arr[key+"side"]
    state=arr[key+"state"]
    mask=arr[key+"safe"]
    scores=arr[key+"score"]
    cases=np.argwhere(np.isfinite(scores))
    values=[]
    for i,j in cases:
        window=np.arange(max(258,i-762),i-6)
        candidates=window[mask[window,j] & (side[i]==side[window])]
        ix=[]
        for t in candidates:
            if not ix or t-ix[-1]>=6:
                ix.append(t)
        assert len(ix)>=8 and ix[-1]+6<i
        y=labels[ix,j]
        delta=state[ix]-state[i]
        w=np.exp2((np.array(ix)-i)/252)*np.exp(-.5*(delta**2).sum(1))
        n=w.sum()**2/(w@w)
        assert n>=8-1.e-10
        mu=np.average(y,weights=w)
        se=np.sqrt(np.average((y-mu)**2,weights=w)/(n-1))
        keep=np.arange(len(y))!=y.argmax()
        rem=np.average(y[keep],weights=w[keep])
        values.append([mu,se,rem,n,ix[-1]+6,mu-se if rem>0 else min(0.,mu-se)])
    near(values,np.column_stack([arr[key+"stats"][tuple(cases.T)],scores[tuple(cases.T)]]))
    return len(values)

def main():
    hashes=json.loads((D/"manifest.json").read_bytes())["sha256"]
    digest=lambda b:hashlib.sha256(b).hexdigest()
    for k,h in hashes.items():
        assert digest((D/k).read_bytes())==h,k
    spec=json.loads((D/"protocol.json").read_bytes())
    result=json.loads((D/"results.json").read_bytes())
    assert hashes["protocol.json"]==result["protocol_sha256"]
    assert spec["runner"]==result["audit_code"]==hashes["code/fh_k_soxx_r2.py"]
    for name in ("first","second"):
        for part in ("protocol.json","failed_run.json"):
            assert hashes[name+"/"+part]==spec[name][part]
    data={}
    with ZipFile(D/"paths.zip") as f:
        for k,h in result["artifacts_sha256"].items():
            if k in hashes:
                assert hashes[k]==h
                continue
            payload=f.read(k)
            assert digest(payload)==h
            if k=="ledger.csv":
                ledger=list(csv.DictReader(io.StringIO(payload.decode("utf-8-sig"))))
            else:
                with np.load(io.BytesIO(payload)) as z:
                    data[k[:-4]]={q:z[q] for q in z.files}
    result=result["results"]
    curves={}
    rows=table("metrics.csv")
    for q in rows:
        b,c,w,k,m=[q[t] for t in ("book","cost","window","arm","mode")]
        blob=data[b+"_"+c]
        ix=spec["variants"][b].index(q["version"])
        nav=blob[w][:,ix,0] if m=="normal" else blob[m+"_"+k]
        near([*stats(nav,blob[w+"_dates"]),nav[-1]],[float(q[k]) for k in ("cagr","drawdown","calmar","ending")])
        if m=="normal" and w=="test":
            curves[b,c,k]=nav
    for b,info in result["tests"].items():
        for ref in ("parent","native"):
            for c,check in info[ref]["by_cost"].items():
                for day,nav in data[f"{ref}_{b}_{c}_omit"].items():
                    near([*stats(nav,data[b+"_"+c]["test_dates"]),nav[-1]/curves[b,c,ref][-1]-1],
                         [check["omissions"][day][k] for k in ("cagr","drawdown","calmar","relative")])
    decisions={}
    for q in ledger:
        decisions.setdefault((q["book"],q["cost"],q["arm"]),[]).append(q)
    for (b,c,k),group in decisions.items():
        days=data[b+"_"+c]["test_dates"]
        assert [q["day"] for q in group]==list(days[:-1])
        assert [q["execution"] for q in group]==list(days[1:])
        col=lambda field:np.array([float(q[field]) for q in group])
        near(col("K"),col("k0")+col("dk"))
        near(np.cumprod(1+col("price_pnl")-col("fee")-col("borrow")+col("fund")),curves[b,c,k][1:])
        if b=="S4":
            near(col("k0"),4.)
            assert max(abs(col("effect")))<=.100000001
    assert [q for q in ledger if q["arm"] in ("native","infer","guard") and q["decision"]=="active"]==table("actions.csv")
    tests=0
    for b in ("S4","S117"):
        for mode in ("guard","infer","native"):
            tests+=check_scores(data["learn"],b+"_"+mode+"_",data["learn"][b+"_labels"])
    veto=table("veto.csv")
    for q in veto:
        k=q["book"]+"_"+q["cost"]
        v=data[k+"_veto"][q["arm"]+"-"+q["section"]]
        base=curves[q["book"],q["cost"],q["arm"]]
        days=data[k]["test_dates"]
        t=list(days).index(q["start"])
        near(base[:t+1],v[:t+1])
        near([*stats(v,days)[:2],1e4*np.log(base[-1]/v[-1])],
             [float(q[k]) for k in ("without_cagr","without_dd","increment_bp")])
    # Recover the three series of one-day returns from normalized factors where available.
    factors=table("factors.csv")
    r={}
    for mode in ("native","infer","guard"):
        group=[q for q in factors if q["source"]==mode]
        r[mode]=np.array([float(q["Z"])*float(q["sd"]) for q in group])
        bars=np.lib.stride_tricks.sliding_window_view(r[mode],63)[:-1]
        near(bars.std(axis=1,ddof=1),[float(q["sd"]) for q in group[63:]])
        for n in (5,21,63):
            x=bars[:,-n:]
            near(x.mean(1)/np.sqrt((x*x).mean(1)),[float(q[f"T{n}"]) for q in group[63:]])
    near(np.expm1(r["infer"]),-np.expm1(r["native"])/3)
    left,right=[np.expm1(r[k][-1300:]) for k in ("infer","guard")]
    rec=result["reconstruction"]["test"]
    near([np.corrcoef(left,right)[0,1],np.mean(abs(left-right))*1.e4,np.prod(1+left),np.prod(1+right)],
         [rec[k] for k in ("correlation","mae_bp","inferred_growth","actual_growth")])
    assert (np.sign(left)!=np.sign(right)).sum()==rec["sign_mismatch"]
    opportunities=table("opportunities.csv")
    surface=table("surface.csv")
    for q in surface:
        s=float(q["scale"])
        sel=[float(v["contrast"]) for v in opportunities if all(v[k]==q[k] for k in ("book","period","source","side"))
             and sum(float(v["absZ"])>=s*p for p in (.5,1.,2.))==int(q["size"])
             and sum(float(v["alignment"])>=s*p for p in (-1.,1.))==int(q["trend"])]
        assert len(sel)==int(q["n"])
        if sel:
            near(np.mean(sel),float(q["mean"]))
    print("PASS paths / daily / scores / withdrawals / responses / cells",len(rows),len(ledger),tests,len(veto),len(opportunities),len(surface))

if __name__=="__main__":
    main()
