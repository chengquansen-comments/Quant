"""Local, read-only validation of availability, ratios and gross changes using decimal arithmetic."""
from decimal import Decimal
from pathlib import Path
import csv,hashlib,json
from update import put
raw=Path(".local/debt637")
def read_rows(name):
    with Path(name).open(encoding="utf-8-sig") as f:return list(csv.DictReader(f))
def code(s):return int(s[:4])*4+int(s[-1])-1
def quarter(j):return f"{j//4}Q{j%4+1}"
def panel():
    archive={}
    seen=set()
    for r in read_rows("r637/registry.csv"):
        q,k=code(r["q"]),r["series"]
        assert (q,k) not in seen
        seen.add((q,k))
        file=raw/(r["q"]+"-"+k+".csv")
        if r["status"]=="NO_FILE":
            assert not file.exists() and r["first_pull"]=="404"
            continue
        assert hashlib.sha256(file.read_bytes()).hexdigest()==r["sha256"]
        t={}
        for a in read_rows(file):
            d,v=a.values()
            if v in ("","."):continue
            i=int(d[:4])*4+(int(d[5:7])-1)//3
            assert i<q and i not in t
            t[i]=Decimal(v)
        if r["status"]=="STALE":
            assert max(t)<q-2
            continue
        assert max(t)>=q-2 and r["status"]=="OK"
        archive[q,k]=t
    assert len(seen)==273
    return archive
def main():
    matrix=panel()
    n=0;diff=[]
    for row in read_rows("r639/changes.csv"):
        q=code(row["q"])
        for k in ("TDSP","MDSP","CDSP"):
            x=matrix.get((q,k))
            if not x:
                assert not row[k+"_lag"] and not row[k+"_latest"]
                continue
            for t,name in [(q-2,"_lag"),(max(x),"_latest")]:
                if t-4 in x and t in x:
                    diff.append(float(abs(x[t]-x[t-4]-Decimal(row[k+name]))));n+=1
                else:assert not row[k+name]
    bridges=read_rows("r651/bridge.csv")
    for r in bridges:
        q=code(r["origin"]);k=r["key"]
        prev,cur=matrix[q-1,k],matrix[q,k]
        start,end=code(r["old_end"]),code(r["end"])
        assert end>=start and end<q
        for tag,num in [("apparent",cur[end]-prev[start]),("move",cur[end]-cur[start]),("revision",cur[start]-prev[start])]:
            diff.append(float(abs(num-Decimal(r[tag]))))
    assert max(diff)<1e-9
    put("r655/validation.json",dict(scope="decimal code self-check; no new periods",files=len(matrix),
        annual_pairs=n,bridge_rows=len(bridges),max_abs=max(diff)))
if __name__=="__main__":main()
