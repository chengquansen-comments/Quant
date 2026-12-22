"""Independent checks on the sanitized research bundle (Python 3.10+, NumPy)."""
import csv
import hashlib
import io
import json
from pathlib import Path
import zipfile
import numpy as np

D=Path(__file__).resolve().parent
def read(path):
    with (D/path).open(encoding="utf-8-sig") as stream:
        return list(csv.DictReader(stream))

def near(v,w):
    np.testing.assert_allclose(v,w,atol=1e-9,rtol=1e-9)

def metrics(nav,dates):
    years=(np.datetime64(dates[-1])-np.datetime64(dates[0])).astype(int)/365.25
    assert np.min(nav)>0
    r=np.expm1(np.log(nav[-1]/nav[0])/years)
    d=max(1-nav/np.maximum.accumulate(nav))
    return r,d,r/d

def check_fit(z,prefix):
    a={k[len(prefix):]:v for k,v in z.items() if k.startswith(prefix)}
    d=a["dates"]
    valid=np.argwhere(np.isfinite(a["guard"]))
    rows=[]
    for t,j in valid:
        past=np.arange(max(int(a["start"]),t-762),t-6)
        ix=past[(a["side"][past]==a["side"][t]) & a["safe"][past,j].astype(bool)]
        keep=[]
        for i in ix:
            if not keep or i-keep[-1]>=6:
                keep.append(i)
        assert len(keep)>=8 and len({d[i][:4] for i in keep})>=2 and d[keep[-1]+6]<d[t]
        delta=a["features"][keep]-a["features"][t]
        weights=np.exp2((np.array(keep)-t)/252)*np.exp(-.5*(delta**2).sum(1))
        eq=np.sum(weights)**2/np.dot(weights,weights)
        assert eq>=8-1.e-10
        y=a["labels"][keep,j]
        mu=np.average(y,weights=weights)
        se=np.sqrt(np.average((y-mu)**2,weights=weights)/(eq-1))
        select=np.arange(len(y))!=np.argmax(y)
        rem=np.average(y[select],weights=weights[select])
        vote=mu-se if rem>0 else min(0.,mu-se)
        rows.append([len(y),eq,mu,se,rem,keep[-1]+6,vote])
    if len(rows):
        near(rows,np.column_stack([a["stats"][tuple(valid.T)],a["guard"][tuple(valid.T)]]))
    return len(rows)

def main():
    hashes=json.loads((D/"manifest.json").read_bytes())["sha256"]
    digest=lambda b:hashlib.sha256(b).hexdigest()
    for k,v in hashes.items():
        assert digest((D/k).read_bytes())==v,k
    spec=json.loads((D/"protocol.json").read_bytes())
    assert json.loads((D/"audit/protocol.json").read_bytes())["data_visibility"]["parent"]==hashes["results.json"]
    sheets={}
    records={}
    with zipfile.ZipFile(D/"paths.zip") as arc:
        for sub,filename in (("","fh_k_executable"),("audit/","fh_k_executable_audit")):
            rec=json.loads((D/sub/"results.json").read_bytes())
            assert rec["protocol_sha256"]==hashes[sub+"protocol.json"]
            assert rec["audit_code"]==hashes["code/"+filename+".py"]
            records[sub]=rec["results"]
            for name,h in rec["artifacts_sha256"].items():
                file=sub+name
                if file in hashes:
                    assert hashes[file]==h
                    continue
                raw=arc.read(file)
                assert digest(raw)==h
                if name=="decisions.csv":
                    tape=list(csv.DictReader(io.StringIO(raw.decode("utf-8-sig"))))
                else:
                    with np.load(io.BytesIO(raw)) as bundle:
                        sheets[name[:-4]]={k:bundle[k] for k in bundle.files}
    base={}
    results=read("metrics.csv")
    for row in results:
        b,c,w,m,k=(row[key] for key in ("book","cost","window","mode","arm"))
        x=sheets[b+"_"+c]
        idx=spec["variants"][b].index(row["version"])
        nav=x[w][:,idx,0] if m=="normal" else x[m+"_"+k]
        near([*metrics(nav,x[w+"_dates"]),nav[-1]],[float(row[v]) for v in ("cagr","drawdown","calmar","ending")])
        if w=="test" and m=="normal":
            base[b,c,k]=nav
    groups={}
    for q in tape:
        groups.setdefault((q["book"],q["cost"],q["arm"]),[]).append(q)
    for (b,c,k),rows in groups.items():
        dates=sheets[b+"_"+c]["test_dates"]
        assert [x["day"] for x in rows]==list(dates[:-1]) and [x["execution"] for x in rows]==list(dates[1:])
        y=np.asarray([float(x["net"]) for x in rows])
        near(np.cumprod(1+y) if b=="S117" else 100000+np.cumsum(y),base[b,c,k][1:])
        history={}
        for i,q in enumerate(rows):
            side=int(q["side"])
            step=float(q["dk"])
            assert bool(step)==(q["action"]=="acted")
            if not side:
                assert not step
                continue
            ident=(q["symbol"],side)
            prior,when=history.get(ident,(0,-100))
            if step:
                if abs(step)==1:
                    assert i-when<=6 and step*prior>0
                if k!="raw":
                    assert abs(float(q["target_effect"]))>1.e-10
                if k not in ("no_veto","raw") and b=="S117":
                    assert (q["base_action"]=="boundary")==(q["new_action"]=="boundary")
                if k=="guard":
                    key=b+"-"+ident[0]+"-"
                    score=sheets["labels_scores"][key+"guard"]
                    near(score[-1301+i,spec["parameters"]["steps"].index(step)],float(q["score"]))
            history[ident]=step,i
    assert read("guard.csv")==[q for q in tape if q["arm"]=="guard"]
    fit=sum(check_fit(sheets["labels_scores"],key[:-5]) for key in sheets["labels_scores"] if key.endswith("-guard"))
    blocks=0
    for b,res in records[""]["tests"].items():
        for ref in ("parent","previous"):
            for c,tests in res[ref]["by_cost"].items():
                for key,nav in sheets[ref+"_"+b+"_"+c+"_omit"].items():
                    row=tests["omissions"][key]
                    near([*metrics(nav,sheets[b+"_"+c]["test_dates"]),nav[-1]/base[b,c,ref][-1]-1],
                         [row[v] for v in ("cagr","drawdown","calmar","relative")])
                    blocks+=1
    index={}
    omitted=read("audit/withdrawals.csv")
    for q in omitted:
        b,c,k=q["book"],q["cost"],q["arm"]
        i=int(q["i"])
        key="-".join((b,c,k,"pulses"))
        pos=index.get(key,0)
        without=sheets["withdrawals"][key][pos]
        index[key]=pos+1
        actual=base[b,c,k]
        near(actual[:i+1],without[:i+1])
        gap=1e4*np.log(actual/without)
        near([gap[i+1],gap[-1],metrics(without,sheets[b+"_"+c]["test_dates"])[0]],
             [float(q[v]) for v in ("first","terminal","without_CAGR")])
        if q["six"]:
            near(gap[i+6],float(q["six"]))
    for trial in records["audit/"]["checks"]:
        k,c=trial["arm"],trial["cost"]
        prefix="S117-"+c+"-"+k+"-"
        for tag,stats in list(trial["stress"].items())+[("drop-"+k,v) for k,v in trial["omit"].items()]:
            near(metrics(sheets["withdrawals"][prefix+tag],sheets["S117_"+c]["test_dates"]),
                 [stats[j] for j in ("cagr","drawdown","calmar")])
    assert (len(results),blocks,len(tape),len(omitted))==(220,156,93600,309)
    print("PASS paths / block omissions / daily / single omissions / guard scores",len(results),blocks,len(tape),len(omitted),fit)
if __name__=="__main__":
    main()
