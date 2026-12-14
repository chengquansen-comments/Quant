"""Count decisions on the frozen R01-R83 ledger without pooling unlike losses."""
from update import read,Path
import re,csv
from collections import Counter
def save(name,rows):
    with open("r84/"+name+".csv","w",encoding="utf8",newline="") as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
def audit():
    Path("r84").mkdir(exist_ok=True)
    rows=[]
    checks=[]
    for r in read("ledger.json"):
        n=int(r["path"].split("/")[0][1:])
        if n>83:
            continue
        if r["stage"]=="L2":
            file=f"freeze{n:02}.md"
            peer=f"r{n:02}/"+("independent.json" if n>10 else "self_review.json")
            assert Path(file).is_file() and Path(peer).is_file()
            v=read(r["path"])
            if n in [4,30,33,54]:
                v=v[r["asset"]]
            if n==74:
                v=v[r["id"].split("-")[-1]]
            assert v["status"]==r["outcome"]
            checks.append(dict(id=r["id"],status=r["outcome"],rules=file,results=r["path"],review=peer,
                independence="agent" if n>10 else "self_review"))
        if r["stage"]!="L1":
            continue
        raw=next(v for v in csv.DictReader(open(r["path"],encoding="utf8")) if "r%02d-"%n+v["id"]==r["id"])
        gain=float(raw["skill"])
        assert abs(gain-r["skill"])<1e-11
        loss=r.get("metric","Brier")
        if n==5 and raw["id"]=="lead_direction" or r["asset"] in ["RATIOUSDT","BTCETHUSDT"] and loss=="Brier":
            task="relative_direction"
        elif n==73:
            task="surviving_barrier"
        elif n==32:
            task="high_range"
        elif loss=="Brier":
            task="path"
        else:
            task=loss
        omit=next((raw[col] for col in ["min_leave_year_out","C_min_year","C_minyear","Cweekend_minyear","C_worst_year_out","Cminyear"]
                   if col in raw),None)
        rows.append(dict(id=r["id"],asset=r["asset"],metric=loss,task=task,n=r["n"],status=r["outcome"],
            positive=int(gain>0),at_least_one_percent=int(gain>=.01),
            positive_but_delete_year_nonpositive="" if omit is None else int(gain>0 and float(omit)<=0)))
    assert len(rows)==74 and len(checks)==19
    save("screens",rows)
    save("reviews",checks)
    print(Counter(r["task"] for r in rows))
    for task in sorted(set(r["task"] for r in rows)):
        s=[r for r in rows if r["task"]==task]
        print(task,len(s),sum(v["positive"] for v in s),sum(v["at_least_one_percent"] for v in s),
              sum(v["positive_but_delete_year_nonpositive"]==1 for v in s))
if __name__=="__main__":
    audit()
