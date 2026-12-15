"""Independent decimal arithmetic check for the two Z.1 vintages. Not a second sample."""
from decimal import Decimal as D,localcontext
import csv,hashlib,json
from pathlib import Path
def read(p):
    with Path(p).open(encoding="utf-8-sig") as fp:return list(csv.DictReader(fp))
def raw(file,key,date,digest):
    p=Path(".local/credit722")/file
    assert hashlib.sha256(p.read_bytes()).hexdigest()==digest
    return {r["observation_date"]:D(r[key+"_"+date]) for r in read(p)}
def audit():
    evidence={}
    for item,code in [("HH","CMDEBT"),("Corp","BCNSDODNS")]:
        old=next(r for r in read("r728/registry.csv") if r["quarter"]=="2026Q3" and r["key"]==code)
        target=next(r for r in read("r735/bridge.csv") if r["k"]==item)
        a=raw("2026Q3-"+code+".csv",code,"20260930",old["sha256"])
        b=raw(code+"_20261215.csv",code,"20261215",json.loads(Path("r735/december.json").read_bytes())[code]["sha256"])
        def change(x,y):return 100*(x.ln()-y.ln())
        first=change(a["2026-04-01"],a["2025-04-01"])
        newer=change(b["2026-07-01"],b["2025-07-01"])
        rev1=change(b["2026-04-01"],a["2026-04-01"])
        rev2=change(b["2025-04-01"],a["2025-04-01"])
        move=change(b["2026-07-01"],b["2026-04-01"])-change(b["2025-07-01"],b["2025-04-01"])
        d=dict(prior=first,now=newer,arrival=newer-first,revision=rev1-rev2,move=move,fraction=(rev1-rev2)/(newer-first))
        assert abs(d["arrival"]-d["revision"]-move)<D("1e-24")
        for k in d:assert abs(d[k]-D(target[k]))<D("1e-9")
        evidence[item]=dict(end_revision=float(rev1),base_revision=float(rev2),**{k:float(v) for k,v in d.items()})
    Path("r735/decimal.json").write_text(json.dumps(evidence,indent=2)+"\n",encoding="utf8")
if __name__=="__main__":
    with localcontext() as ctx:
        ctx.prec=40
        audit()
