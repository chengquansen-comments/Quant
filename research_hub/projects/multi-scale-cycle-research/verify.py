"""Offline artifact integrity check. Does not require the private input panel."""
from pathlib import Path
import json, math, sys, re

home=Path(__file__).resolve().parent
sys.path.insert(0,str(home.parents[2]))
from research_hub.contracts import validate

def read(name):
    return json.loads((home/name).read_bytes())

def verify():
    state=read("state.json")
    assert len(state["completed"])==17
    assert sum(x["project_id"]==state["project_id"] for x in read("../../projects.json")["projects"])==1
    for i in range(1,18):
        assert (home/f"r{i:02d}"/"state.md").is_file()
    records=list(home.glob("knowledge/*/v1.json"))
    assert len(records)==5
    for path in records:
        validate("knowledge",read(path))
    for path in [home/"README.md",*home.glob("cards/*.md")]:
        for link in re.findall(r"\]\(([^)]+)\)",path.read_text(encoding="utf8")):
            assert link.startswith("https://") or (path.parent/link).exists(),link
    ledger=read("ledger.json")
    assert len({r["id"] for r in ledger})==len(ledger)==29
    assert sum(r["outcome"]=="EXPLORATORY" for r in ledger)==3
    assert len(read("application.json")["archived"])==4
    n=0
    for r in ledger:
        assert (home/r["path"]).is_file()
        if r["stage"]!="L2":
            continue
        g=read(r["path"])
        if r["path"].startswith("r04"):
            g=g[r["asset"]]
        assert g["failed"] and g["status"]==r["outcome"]=="REJECTED"
        key="Down" if r["id"]=="SOXX-DOWN30" else "X"
        assert math.isclose(1-g[key]/g["B"],r["skill"],abs_tol=1e-12)
        review=read(Path(r["path"]).parent/"self_review.json")
        if r["path"].startswith("r04"):
            review=review[r["asset"]]
        assert review["bootstrap_p"]==g["p"]
        assert review.get("max_error",review.get("max_probability_error"))<6e-9
        n+=r["n"]
    assert n==5560
    print("OK: 17 checkpoints, 5 Hub knowledge records, 25 screens, 4 historical decisions, 5560 labels")

if __name__=="__main__":
    verify()
