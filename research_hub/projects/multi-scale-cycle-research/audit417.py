"""Independent code self-review of the cycle clock and decomposition. Raw workbook cells."""
from pathlib import Path
from decimal import Decimal
import hashlib,json,openpyxl,csv
from collections import Counter
def archive():
    files=json.loads(Path("r414/inputs.json").read_bytes())
    data={}
    for name,r in files.items():
        p=Path(".local")/r["file"]
        assert hashlib.sha256(p.read_bytes()).hexdigest()==r["sha256"]
        w=openpyxl.load_workbook(p,data_only=True,read_only=True)
        it=w.active.values
        names=next(it)[1:]
        keys=[q[len(name):] for q in names]
        assert len(set(keys))==245
        data[name]={k:{} for k in keys}
        for row in it:
            q=int(row[0][:4])*4+int(row[0][-1])-1
            for k,v in zip(keys,row[1:],strict=True):
                if isinstance(v,(float,int)):data[name][k][q]=Decimal(str(v))
        w.close()
    return data
def stamp(i):
    return str(i//4)+"Q"+str(i%4+1)
def vector(data,v,q):
    d={}
    for label,key in [("g","ROUTPUT"),("p","P")]:
        levels=data[key][stamp(v)[2:]]
        if not all(i in levels for i in range(q-4,q+1)):return None
        start,mid,end=(levels[i] for i in (q-4,q-2,q))
        delta=100*(end**2/mid**2-mid**2/start**2)
        d[label]=float(delta)
    d["state"]="".join("+" if d[k]>0 else "-" if d[k]<0 else "0" for k in ("g","p"))
    return d
def main():
    data=archive()
    latest=2026*4+3
    rows=[]
    prev=None
    counts=Counter()
    maxerr=0
    with open("r414/quarterly.csv",encoding="utf8") as f:
        table=list(csv.DictReader(f))
    assert len(table)==245
    for v,r in enumerate(table,1965*4+3):
        assert r["vintage"]==stamp(v) and r["end"]==stamp(v-1)
        now=vector(data,v,v-1)
        for obj,prefix in [(now,""),(vector(data,latest,v-1),"updated_")]:
            if obj is None:
                assert not r[prefix+"state"]
                continue
            assert obj["state"]==r[prefix+"state"]
            for key in ("g","p"):maxerr=max(maxerr,abs(obj[key]-float(r[prefix+key])))
        if now and prev:
            rebased=vector(data,v,v-2)
            assert rebased
            a,b,c=prev["state"],rebased["state"],now["state"]
            d=dict(vintage=stamp(v),end=stamp(v-1),prior=a,restated=b,current=c,
                   status="history" if v<latest else "ongoing")
            for k in ("g","p"):
                d[k+"_previous"]=prev[k]
                d[k+"_revision"]=rebased[k]-prev[k]
                d[k+"_roll"]=now[k]-rebased[k]
                d[k+"_current"]=now[k]
            rows.append(d)
            if v<latest:counts[a,c]+=1
        prev=now
    assert maxerr<1e-8
    with open("r416/transitions.csv",encoding="utf8") as f:
        official={(r["origin"],r["next"]):int(r["count"]) for r in csv.DictReader(f) if r["sample"]=="full"}
    assert official==counts
    path=Path("r417")
    path.mkdir(exist_ok=True)
    with (path/"changes.csv").open("w",encoding="utf8",newline="") as f:
        w=csv.DictWriter(f,fieldnames=rows[0],lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    out=dict(review="independent code self-review",vintages=len(table),max_abs_diff=maxerr)
    for label,lo in [("full","1965Q3"),("since1992","1992Q1")]:
        c=Counter()
        for r in rows:
            if r["status"]!="history" or r["end"]<lo:continue
            a,b,z=r["prior"],r["restated"],r["current"]
            c["pairs"]+=1
            c["changed"]+=int(a!=z)
            c["revised_to_new_state"]+=int(a!=b and b==z)
            c["changed_on_roll_alone"]+=int(a==b and b!=z)
            c["both_changed_to_different"]+=int(a!=b and b!=z and z!=a)
            c["cancelled"]+=int(a!=b and a==z)
        out[label]=dict(c)
    (path/"check.json").write_text(json.dumps(out,indent=2)+"\n",encoding="utf8")
    print(out,rows[-1])
if __name__=="__main__":main()
