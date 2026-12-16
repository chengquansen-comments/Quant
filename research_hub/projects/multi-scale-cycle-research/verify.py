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
    count=len(state["completed"])
    assert count>=23
    assert sum(x["project_id"]==state["project_id"] for x in read("../../projects.json")["projects"])==1
    for i in range(1,count+1):
        assert (home/f"r{i:02d}"/"state.md").is_file()
    records=list(home.glob("knowledge/*/v1.json"))
    assert len(records)>=5
    for path in records:
        validate("knowledge",read(path))
    for path in [home/"README.md",home/"EVIDENCE.md",home/"REPLAY.md",*home.glob("cards/*.md")]:
        for link in re.findall(r"\]\(([^)]+)\)",path.read_text(encoding="utf8")):
            assert link.startswith("https://") or (path.parent/link).exists(),link
    ledger=read("ledger.json")
    assert len({r["id"] for r in ledger})==len(ledger)>=39
    assert sum(r["outcome"]=="EXPLORATORY" for r in ledger)>=3
    assert len(read("application.json")["archived"])==4
    n=0
    for r in ledger:
        assert (home/r["path"]).is_file()
        if r["stage"]!="L2":
            continue
        g=read(r["path"])
        if r["path"]=="r718/results.json":
            other=read("r718/independent.json")
            pairs=read("r718/pairs.json")
            assert pairs["n"]==g["n"]==other["n"]==r["n"]==179 and g["status"]==r["outcome"]=="REJECTED"
            assert pairs["clock_mismatches"]==0 and max(pairs["maximum_differences"].values())<1e-9 and pairs["bootstrap_checks"]==4
            for ref in ["S","C"]:
                a,b=g["tests"][ref],other["tests"][ref]
                assert abs(a["skill"]-b["skill"])<1e-9 and a["p4"]==b["p4"] and a["p12"]==b["p12"]
            continue
        if r["path"]=="r768/results.json":
            other=read("r768/independent.json")
            pairs=read("r768/pairs.json")
            assert pairs["n"]==g["n"]==other["n"]==r["n"]==173 and g["status"]==r["outcome"]=="REJECTED"
            assert pairs["clock_mismatches"]==0 and max(pairs["maximum_differences"].values())<1e-9 and pairs["bootstrap_checks"]==4
            for ref in ["S","C"]:
                a,b=g["tests"][ref],other["tests"][ref]
                assert abs(a["skill"]-b["skill"])<1e-9 and a["p6"]==b["p6"] and a["p12"]==b["p12"]
            continue
        if r["path"]=="r1817/results.json":
            z=read("r1817/pairs.json")
            assert z["main"]["n"]==g["n"]==504 and z["tests"]["n"]==g["tests"]==48
            assert max(z["main"]["maxdiff"].values())<1e-8 and z["tests"]["maxdiff"]["p"]==0
            assert len(g["groups"])==2 and all(b["status"]=="BLOCKED" for b in g["groups"])
            continue
        if r["path"]=="r1802/results.json":
            z=read("r1802/pairs.json")
            assert z["main"]["n"]==g["n"]==632 and z["tests"]["n"]==g["tests"]==144
            assert max(z["main"]["maxdiff"].values())<1e-8 and z["tests"]["max_hit_difference"]==0
            assert len(g["groups"])==2 and all(b["status"]=="REJECTED" for b in g["groups"])
            continue
        if r["path"]=="r1794/results.json":
            z=read("r1794/pairs.json")
            assert z["main"]["n"]==g["n"]==2290 and z["tests"]["n"]==g["tests"]==224
            assert max(z["main"]["maxdiff"].values())<1e-8 and z["tests"]["maxdiff"]["p"]==0
            assert len(g["groups"])==4 and sum(t["status"]=="BLOCKED" for t in g["groups"])==1
            continue
        if r["path"]=="r1784/results.json":
            z=read("r1784/pairs.json")
            assert z["main"]["n"]==g["paths"]==199 and z["tests"]["n"]==g["tests"]==36
            assert max(z["main"]["maxdiff"].values())<1e-8 and z["tests"]["maxdiff"]["p"]==0
            assert g["status"]=="REJECTED" and g["passed"]==0
            continue
        if r["path"]=="r1762/results.json":
            z=read("r1762/pairs.json")
            assert z["main"]["n"]==g["n"]==226 and z["tests"]["n"]==g["tests"]==28
            assert max(z["main"]["maxdiff"].values())<1e-8 and z["tests"]["maxdiff"]["p"]==0
            assert len(g["groups"])==2 and all(b["status"]=="BLOCKED" for b in g["groups"])
            continue
        if r["path"]=="r1742/results.json":
            z=read("r1742/pairs.json")
            assert z["main"]["n"]==g["n"]==1384 and z["tests"]["n"]==g["tests"]==80
            assert max(z["main"]["maxdiff"].values())<1e-8 and z["tests"]["maxdiff"]["p"]==0
            assert len(g["groups"])==2 and all(b["status"]=="REJECTED" for b in g["groups"])
            continue
        if r["path"]=="r1730/results.json":
            z=read("r1730/pairs.json")
            assert z["main"]["n"]==g["n"]==536 and z["tests"]["n"]==g["tests"]==56
            assert z["forward"]["n"]==2 and max(z["forward"]["maxdiff"].values())<1e-8
            assert max(z["main"]["maxdiff"].values())<1e-8 and z["tests"]["maxdiff"]["p"]==0
            assert len(g["groups"])==2 and all(b["status"]=="REJECTED" for b in g["groups"])
            continue
        if r["path"]=="r1708/results.json":
            z=read("r1708/pairs.json")
            assert z["main"]["n"]==g["n"]==694 and z["tests"]["n"]==g["tests"]==40
            assert max(z["main"]["maxdiff"].values())<1e-8 and z["tests"]["maxdiff"]["p"]==0
            assert {v["h"]:v["status"] for v in g["groups"]}=={180:"REJECTED",365:"BLOCKED"}
            continue
        if r["path"]=="r1694/results.json":
            z=read("r1694/pairs.json")
            assert z["raw"]["n"]==500 and max(z["raw"]["maxdiff"].values())==0
            assert z["main"]["n"]==g["n"]==704 and z["tests"]["n"]==g["tests"]==80
            assert max(z["main"]["maxdiff"].values())<1e-8 and z["tests"]["maxdiff"]["p"]==0
            assert len(g["groups"])==8 and sum(b["status"]=="BLOCKED" for b in g["groups"])==6
            assert all(b["vs_carry"]<0 for b in g["groups"])
            continue
        if r["path"]=="r1679/results.json":
            z=read("r1679/pairs.json")
            assert z["main"]["n"]==g["paths"]==201 and z["tests"]["n"]==g["tests"]==30
            assert max(z["main"]["maxdiff"].values())<1e-8 and z["tests"]["maxdiff"]["p"]==0
            assert g["n"]==67 and g["status"]=="REJECTED"
            continue
        if r["path"]=="r1672/results.json":
            z=read("r1672/pairs.json")
            assert z["main"]["n"]==g["n"]==726 and z["tests"]["n"]==g["tests"]==40
            assert max(z["main"]["maxdiff"].values())<1e-8 and z["tests"]["maxdiff"]["p"]==0
            assert {t["target"]:t["status"] for t in g["groups"]}=={"I":"REJECTED","C":"BLOCKED"}
            continue
        if r["path"]=="r1650/results.json":
            z=read("r1650/pairs.json")
            assert z["main"]["n"]==g["n"]==1426 and z["tests"]["n"]==g["tests"]==64
            assert max(z["main"]["maxdiff"].values())<1e-8 and z["tests"]["maxdiff"]["p"]==0
            assert len(g["groups"])==2 and all(t["status"]=="REJECTED" and t["passed"]==0 for t in g["groups"])
            continue
        if r["path"]=="r1642/results.json":
            z=read("r1642/pairs.json")
            assert z["n"]==g["months"]==233 and g["n"]==36 and g["negatives"]==6
            assert max(z["maxdiff"].values())==0 and g["status"]=="BLOCKED" and g["adjusted"]==.3125
            continue
        if r["path"]=="r1609/results.json":
            z=read("r1609/pairs.json")
            assert z["main"]["n"]==g["n"]==354 and z["tests"]["n"]==g["tests"]==48
            assert max(z["main"]["maxdiff"].values())<1e-8 and z["tests"]["maxdiff"]["p"]==0
            assert len(g["groups"])==6 and all(t["status"]=="BLOCKED" and t["passed"]==0 for t in g["groups"])
            continue
        if r["path"]=="r1582/results.json":
            z=read("r1582/pairs.json")
            assert z["main"]["n"]==g["n"]==206 and z["tests"]["n"]==g["tests"]==48
            assert max(z["main"]["maxdiff"].values())<1e-8 and z["tests"]["maxdiff"]["p"]==0
            assert len(g["groups"])==3 and all(t["status"]=="BLOCKED" and t["passed"]==0 for t in g["groups"])
            continue
        if r["path"]=="r1569/results.json":
            z=read("r1569/pairs.json")
            assert z["main"]["n"]==g["n"]==390 and z["tests"]["n"]==g["tests"]==72
            assert max(z["main"]["maxdiff"].values())<1e-8 and z["tests"]["maxdiff"]["p"]==0
            assert len(g["groups"])==3 and all(t["status"]=="BLOCKED" and t["passed"]==4 for t in g["groups"])
            continue
        if r["path"]=="r1554/results.json":
            z=read("r1554/pairs.json")
            assert z["main"]["n"]==g["n"]==152 and z["tests"]["n"]==g["tests"]==24
            assert max(z["main"]["maxdiff"].values())<1e-8 and z["tests"]["maxdiff"]["p"]==0
            assert len(g["groups"])==2 and all(t["status"]=="BLOCKED" for t in g["groups"])
            continue
        if r["path"]=="r1546/results.json":
            z=read("r1546/pairs.json")
            assert z["main"]["n"]==g["n"]==130 and z["tests"]["n"]==g["tests"]==36
            assert max(z["main"]["maxdiff"].values())<1e-8 and z["tests"]["maxdiff"]["p"]==0
            assert len(g["groups"])==2 and all(t["status"]=="BLOCKED" for t in g["groups"])
            continue
        if r["path"]=="r1534/results.json":
            z=read("r1534/pairs.json")
            assert z["main"]["n"]==g["all_rows"]==130 and z["tests"]["n"]==g["tests"]==20
            assert max(z["main"]["maxdiff"].values())<1e-8 and z["tests"]["maxdiff"]["p"]==0
            assert g["status"]==r["outcome"]=="REJECTED"
            continue
        if r["path"]=="r1511/results.json":
            z=read("r1511/pairs.json")
            assert z["main"]["n"]==g["paths"]==234 and z["tests"]["n"]==g["tests"]==24
            assert max(z["main"]["maximum"].values())<1e-8 and z["tests"]["maximum"]["p"]==0
            assert g["status"]==r["outcome"]=="BLOCKED"
            continue
        if r["path"]=="r1497/results.json":
            z=read("r1497/pairs.json")
            assert z["inputs"]["n"]==g["n_source"]==95 and max(z["inputs"]["diff"].values())==0
            assert z["forecasts"]["n"]==g["n"]==65 and max(z["forecasts"]["diff"].values())<1e-7
            assert z["tests"]["n"]==g["tests"]==32 and z["tests"]["diff"]["p"]==0
            assert g["status"]==r["outcome"]=="REJECTED"
            continue
        if r["path"]=="r1498/results.json":
            z=read("r1498/pairs.json")
            assert z["n"]==g["tests"]==22 and z["maxdiff"]<1e-9
            assert g["status"]==r["outcome"]=="REJECTED"
            continue
        if r["path"]=="r1479/results.json":
            z=read("r1479/pairs.json")
            assert z["main"]["n"]==g["n"]==556 and z["tests"]["n"]==g["tests"]==32
            assert max(z["main"]["maxdiff"].values())<1e-8 and z["tests"]["maxdiff"]["p"]==0
            assert len(g["groups"])==2 and all(t["status"]=="BLOCKED" for t in g["groups"])
            continue
        if r["path"]=="r1421/results.json":
            z=read("r1421/pairs.json")
            assert z["main"]["n"]==g["n"]==250 and z["tests"]["n"]==g["tests"]==18
            assert z["main"]["mismatches"]==z["tests"]["mismatches"]==0 and z["tests"]["maxdiff"]<1e-9
            assert len(g["groups"])==3 and all(x["status"]=="BLOCKED" for x in g["groups"])
            continue
        if r["path"]=="r1374/results.json":
            z=read("r1374/pairs.json")
            assert z["main"]["n"]==g["n"]==381 and z["tests"]["n"]==g["tests"]==24
            assert max(z["main"]["maxdiff"].values())<1e-7 and z["tests"]["maxdiff"]["p"]==0
            assert [v["status"] for v in g["groups"]]==["REJECTED","BLOCKED"]
            continue
        if r["path"]=="r1361/results.json":
            z=read("r1361/pairs.json")
            assert z["main"]["n"]==g["all_rows"]==160 and g["n"]==107 and g["independent"]==18
            assert z["tests"]["n"]==10 and max(z["main"]["maxdiff"].values())<1e-8 and z["tests"]["maxdiff"]["p"]==0
            assert g["status"]==r["outcome"]=="BLOCKED" and g["support"][1]["distinct"]==14
            continue
        if r["path"]=="r1345/results.json":
            z=read("r1345/pairs.json")
            assert z["predictions"]["n"]==g["n"]==2995 and z["tests"]["n"]==g["tests"]==48
            assert max(z["predictions"]["maxdiff"].values())<1e-8 and z["tests"]["maxdiff"]["p"]==0
            assert len(g["groups"])==3 and all(t["status"]=="REJECTED" for t in g["groups"])
            continue
        if r["path"]=="r1310/results.json":
            o=read("r1310/pairs.json")
            assert o["main"]["n"]==g["n"]==136 and o["drop"]["n"]==g["diagnostics"]==168
            assert all(max(w["maxdiff"].values())<1e-7 for w in o.values())
            assert len(g["groups"])==2 and all(a["status"]=="BLOCKED" and a["independent"]==14 for a in g["groups"])
            continue
        if r["path"]=="r1291/results.json":
            o=read("r1291/pairs.json")
            assert o["predictions"]["n"]==g["n"]==1140 and o["tests"]["n"]==g["tests"]==96
            assert max(o["predictions"]["largest"].values())<1e-8 and o["tests"]["largest"]["p"]==0
            assert len(g["groups"])==8 and all(a["status"]=="REJECTED" and a["significant"]==4 for a in g["groups"])
            continue
        if r["path"]=="r1260/results.json":
            z=read("r1260/pairs.json")
            o=read("r1260/independent.json")
            assert z["n"]==o["n"]==g["n"]==10560 and z["dates"]==234 and z["paths"]==48
            assert len(g["groups"])==2 and all(t["status"]=="REJECTED" for t in g["groups"])
            assert max(z["max_diff"].values())<1e-7 and z["clock_mismatches"]==0
            def vix_tests(rep):return {tuple(t[k] for k in ["h","control","L"]):t["p"] for t in rep["tests"]}
            assert vix_tests(g)==vix_tests(o) and len(vix_tests(g))==16
            continue
        if r["path"]=="r1197/results.json":
            o=read("r1197/independent.json")
            assert g["n"]==o["n"]==r["n"]==246 and g["common_n"]==o["common_n"]==300
            assert g["status"]==o["status"]==r["outcome"]=="REJECTED"
            assert max(g["maximum_differences"].values())<1e-7 and max(g["regression_differences"].values())<1e-8
            continue
        if r["path"]=="r1122/results.json":
            z=read("r1122/pairs.json")
            o=read("r1122/independent.json")
            assert z["n"]==o["n"]==g["n"]==1158 and z["dates"]==164
            assert len(g["groups"])==7 and all(t["status"]=="REJECTED" for t in g["groups"])
            assert max(z["maximum_differences"].values())<1e-7 and z["clock_mismatches"]==0
            def check_key(rep):return {tuple(t[k] for k in ["event","asset","minutes","model","control","L"]):t["p"] for t in rep["tests"]}
            assert check_key(g)==check_key(o) and len(check_key(g))==84
            continue
        if r["path"]=="r1085/results.json":
            z=read("r1085/pairs.json")
            o=read("r1085/independent.json")
            assert z["n"]==g["n"]==o["n"]==312 and z["matched"]==r["n"]==41 and z["scored"]==243
            assert g["status"]==o["status"]==r["outcome"]=="BLOCKED"
            assert max(z["differences"].values())<1e-8 and not z["control_mismatches"]
            continue
        if r["path"]=="r1060/results.json":
            other=read("r1060/independent.json")
            z=read("r1060/pairs.json")
            assert g["status"]==other["status"]==r["outcome"]=="REJECTED"
            assert g["n"]==other["n"]==z["n"]==659 and z["clock_mismatches"]==0
            assert max(z["differences"]["independent"].values())<1e-8
            def keyed(rep):return {tuple(t[k] for k in ["model","control","L"]):t["p"] for t in rep["tests"]}
            assert keyed(g)==keyed(other) and len(keyed(g))==12
            continue
        if r["path"]=="r1033/results.json":
            agent=read("r1033/independent.json")
            assert g["status"]==agent["status"]==r["outcome"]=="BLOCKED"
            assert g["rows"]==agent["n"]==145 and max(g["differences"].values())<1e-8
            assert g["independent"]==agent["independent_down"]==r["n"]==8
            continue
        if r["path"]=="r981/results.json":
            other=read("r981/independent.json")
            pairs=read("r981/pairs.json")
            assert pairs["n"]==g["n"]==792 and g["status"][r["asset"]]==r["outcome"]=="REJECTED"
            assert pairs["clock_mismatches"]==0 and max(pairs["maximum_differences"].values())<1e-8
            def by_case(z):
                return {tuple(t[j] for j in ["asset","regime","model","control","L"]):t["p"] for t in z["tests"]}
            assert pairs["bootstrap_checks"]==len(by_case(g))==48 and by_case(g)==by_case(other)
            continue
        if r["path"]=="r961/results.json":
            other=read("r961/independent.json")
            pairs=read("r961/pairs.json")
            assert pairs["n"]==g["n"]==1107 and g["status"]==r["outcome"]=="REJECTED"
            assert pairs["clock_mismatches"]==0 and max(pairs["maximum_differences"].values())<1e-8
            assert pairs["bootstrap_checks"]==24 and pairs["cases"]==len(g["summaries"])==len(other["summaries"])==14
            high=read("r961/resolution.json")
            assert high["draws"]==1999999 and high["adjusted_floor"]<.05 and len(high["tests"])==24
            assert set(g["tests"])==set(other["tests"]) and len(g["tests"])==12
            for key,a in g["tests"].items():
                b=other["tests"][key]
                assert a["p3"]==b["p3"] and a["p6"]==b["p6"]
            continue
        if r["path"]=="r837/results.json":
            other=read("r837/independent.json")
            pairs=read("r837/pairs.json")
            assert pairs["n"]==g["n"]==other["n"]==r["n"]==136
            assert pairs["clock_mismatches"]==0 and max(pairs["maximum_differences"].values())<1e-9 and pairs["bootstrap_checks"]==30
            assert all(u["status"]=="REJECTED" for u in [*g["groups"].values(),*other["groups"].values()])
            assert set(g["tests"])==set(other["tests"]) and len(g["tests"])==15
            for key,a in g["tests"].items():
                b=other["tests"][key]
                assert abs(a["skill"]-b["skill"])<1e-9 and a["p6"]==b["p6"] and a["p12"]==b["p12"]
            continue
        if r["path"]=="r803/results.json":
            other=read("r803/independent.json")
            pairs=read("r803/pairs.json")
            assert pairs["n"]==g["n"]==other["n"]==r["n"]==26 and g["status"]==r["outcome"]=="BLOCKED"
            assert pairs["clock_mismatches"]==0 and max(pairs["maximum_differences"].values())<1e-9 and pairs["bootstrap_checks"]==4
            for ref in ["S","C"]:
                a,b=g["tests"][ref],other["tests"][ref]
                assert abs(a["skill"]-b["skill"])<1e-9 and a["p6"]==b["p6"] and a["p3"]==b["p3"]
            continue
        if r["path"]=="r670/results.json":
            other=read("r670/independent.json")
            pairs=read("r670/pairs.json")
            assert pairs["n"]==g["n"]==other["n"]==r["n"]==228 and g["status"]==r["outcome"]=="REJECTED"
            assert pairs["clock_mismatches"]==0 and max(pairs["maximum_differences"].values())<1e-9 and pairs["bootstrap_checks"]==4
            for ref in ["S","C"]:
                a,b=g["tests"][ref],other["tests"][ref]
                assert abs(a["skill"]-b["skill"])<1e-9 and a["p6"]==b["p6"] and a["p12"]==b["p12"]
            continue
        if r["path"]=="r592/results.json":
            other=read("r592/independent.json")
            pairs=read("r592/pairs.json")
            assert pairs["n"]==g["n"]==other["n"]==r["n"]==173 and g["status"]==r["outcome"]=="REJECTED"
            assert pairs["clock_mismatches"]==0 and max(pairs["maximum_differences"].values())<1e-9 and pairs["bootstrap_checks"]==8
            for ref in ["B","F","logistic","gaussian"]:
                a,b=g["tests"][ref],other["tests"][ref]
                assert abs(a["skill"]-b["skill"])<1e-9 and a["p4"]==b["p4"] and a["p12"]==b["p12"]
            continue
        if r["path"]=="r542/results.json":
            k=r["id"].removeprefix("US-CURVATURE-")
            other=read("r542/independent.json")[k]
            pairs=read("r542/pairs.json")
            assert pairs["n"]==900 and pairs["bootstrap_checks"]==20 and max(pairs["maximum_differences"].values())<1e-9
            assert g[k]["n"]==other["n"]==r["n"]==125 and g[k]["migration_n"]==other["migration_n"]==55
            assert g[k]["status"]==other["outcome"]==r["outcome"]=="REJECTED"
            for ref in ["S","C"]:
                a,b=g[k]["tests"][ref],other["tests"][ref]
                assert abs(a["skill"]-b["skill"])<1e-9 and a["p4"]==b["p4"] and a["p13"]==b["p13"]
            continue
        if r["path"]=="r526/results.json":
            other=read("r526/independent.json")
            pairs=read("r526/pairs.json")
            assert g["status"]==r["outcome"]==other["status"]=="BLOCKED"
            assert g["industry"]==pairs["a"]["n"]==other["a"]["n"]==5
            assert g["n"]==pairs["b"]["n"]==57
            assert all(max(v["max_error"].values())<1e-10 for v in pairs.values())
            continue
        if r["path"]=="r491/results.json":
            other=read("r491/independent.json")
            pairs=read("r491/pairs.json")
            assert pairs["n"]==g["n"]==other["n"]==r["n"]==232 and g["status"]==r["outcome"]=="REJECTED"
            assert pairs["clock_mismatches"]==0 and max(pairs["maximum_differences"].values())<1e-9 and pairs["bootstrap_checks"]==6
            for ref in "SCJ":
                a,b=g["tests"][ref],other["tests"][ref]
                assert abs(a["skill"]-b["skill"])<1e-9 and a["p6"]==b["p6"] and a["p12"]==b["p12"]
            continue
        if r["path"]=="r484/results.json":
            k=r["id"].split("-")[-1]
            other=read("r484/independent.json")[k]
            pairs=read("r484/pairs.json")
            assert pairs["n"]==g[k]["n"]==other["n"]==r["n"]==135 and g[k]["status"]==r["outcome"]=="REJECTED"
            assert pairs["clock_mismatches"]==0 and max(pairs["maximum_differences"].values())<1e-9 and pairs["bootstrap_checks"]==8
            for ref in ["S","F"]:
                a,b=g[k]["tests"][ref],other["tests"][ref]
                assert abs(a["skill"]-b["skill"])<1e-9 and a["p4"]==b["p4"] and a["p12"]==b["p12"]
            continue
        if r["path"]=="r478/results.json":
            other=read("r478/independent.json")
            pairs=read("r478/pairs.json")
            assert pairs["n"]==g["n"]==other["n"]==r["n"]==223 and g["status"]==r["outcome"]=="REJECTED"
            assert pairs["clock_mismatches"]==0 and max(pairs["maximum_differences"].values())<1e-9 and pairs["bootstrap_checks"]==8
            for k in ["S","C","Z","W"]:
                a,b=g["tests"][k],other["tests"][k]
                assert abs(a["skill"]-b["skill"])<1e-10 and a["p12"]==b["p12"] and a["p24"]==b["p24"]
            continue
        if r["path"] in ("r456/results.json","r457/results.json"):
            folder=r["path"].split("/")[0]
            carry=folder=="r457"
            k=r["id"].split("CARRY-" if carry else "DISTRIBUTION-")[1]
            u=g[k]
            other=read(folder+"/independent.json")[k]
            pairs=read(folder+"/pairs.json")
            assert pairs["n"]==718 and pairs["clock_mismatches"]==0 and max(pairs["maximum_differences"].values())<1e-9
            assert pairs["bootstrap_checks"]==(32 if carry else 16)
            assert other["n"]==u["n"]==r["n"] and u["status"]==r["outcome"]
            assert u["status"]==("HISTORICAL_LIMITED" if carry and k=="g-2-S" else "REJECTED")
            assert u["tests"]["F" if carry else "C"]["skill"]==r["skill"]
            for b in (["B","F"] if carry else ["S","C"]):
                x=u["tests"][b]
                v=other["tests"][b]
                assert abs(x["skill"]-v["skill"])<1e-10 and x["p4"]==v["p4"] and x["p12"]==v["p12"]
            continue
        if r["path"]=="r451/results.json":
            key=r["id"][-1]
            v=read("r451/independent.json")[key]
            a=g[key]
            checks=read("r451/pairs.json")
            assert checks["n"]==348 and checks["clock_mismatches"]==0 and checks["bootstrap_checks"]==8
            assert max(checks["maximum_differences"].values())<1e-9
            assert a["n"]==r["n"]==v["n"] and a["status"]==r["outcome"]=="REJECTED"
            for col in ["S","C"]:
                test=a["tests"][col]
                review=v["tests"][col]
                assert abs(test["skill"]-review["skill"])<1e-10
                assert test["p4"]==review["p4"] and test["p12"]==review["p12"]
            continue
        if r["path"] in ("r430/results.json","r431/results.json"):
            folder=r["path"].split("/")[0]
            key=r["id"][-3:]
            result=g[key]
            other=read(folder+"/independent.json")[key]
            check=read(folder+"/pairs.json")
            assert result["n"]==other["n"]==r["n"] and r["outcome"]==result["status"]=="REJECTED"
            assert check["clock_mismatches"]==0 and max(check["maximum_differences"].values())<1e-9
            assert check["n"]==sum(x["n"] for x in g.values())
            assert check["bootstrap_checks"]==(16 if folder=="r430" else 24)
            for b in (["S","C","Sx","Cx"] if folder=="r430" else ["S","C","flat"]):
                a=result["tests"][b]
                v=other["tests"][b]
                assert abs(a["skill"]-v["skill"])<1e-10 and a["p4"]==v["p4"] and a["p12"]==v["p12"]
            assert result["tests"]["C"]["skill"]==r["skill"]
            continue
        if r["path"]=="r389/results.json":
            other=read("r389/independent.json")
            assert other["status"]==g["status"]==r["outcome"]=="BLOCKED"
            assert g["scale_n"]==other["mature"]==254 and g["n"]==other["n"]==270
            for k,v in g["tests"].items():
                assert v["adjusted"]==other["tests"][k]["adjusted"]
                for key in ("skill","drop"):
                    assert math.isclose(v[key],other["tests"][k][key],abs_tol=1e-10)
            continue
        if r["path"] in ("r378/results.json","r382/results.json"):
            other=read(r["path"].replace("results","independent"))
            assert g["status"]==other["status"]==r["outcome"]
            assert g["n"]==other["n"]==r["n"]
            tests=[(g["tests"],other["tests"])]
            if "382" in r["path"]:
                tests.append((g["common"],other["common"]["tests"]))
                assert g["separated"]==other["separated"]==190 and g["separated_events"]==other["separated_events"]==41
            else:assert g["meetings"]==other["meetings"]==13
            for x,y in tests:
                for name,v in x.items():
                    assert v["adjusted"]==y[name]["adjusted"]
                    assert math.isclose(v["skill"],y[name]["skill"],abs_tol=1e-10)
            continue
        if r["path"]=="r347/results.json":
            key=r["asset"]
            row=g[key]
            other=read("r347/independent.json")[key]
            assert row["status"]==other["status"]==r["outcome"]
            assert other["n"]==row["n"]==r["n"]==743 and other["meetings"]==row["meetings"]==52
            for name,v in row["tests"].items():
                assert v["adjusted"]==other["tests"][name]["adjusted"]
                assert math.isclose(v["skill"],other["tests"][name]["skill"],abs_tol=1e-10)
            continue
        if r["path"] in ("r330/results.json","r326/results.json"):
            other=read(r["path"].replace("results","independent"))
            if "326" in r["path"]:
                row=g[r["asset"]]
                other=other[r["asset"]]
                assert row["meetings"]==other["meetings"]==88 and r["outcome"]=="REJECTED"
            else:
                row=g
                assert row["events"]==other["events"]==29 and r["outcome"]=="BLOCKED"
            assert row["status"]==other["status"]==r["outcome"] and row["n"]==other["n"]==r["n"]
            for k,v in row["tests"].items():
                assert math.isclose(v["skill"],other["tests"][k]["skill"],abs_tol=1e-10)
                assert v["adjusted"]==other["tests"][k]["adjusted"]
            continue
        if r["path"]=="r309/results.json":
            key=r["asset"]
            row=g[key]
            other=read("r309/independent.json")[key]
            assert row["status"]==other["status"]==r["outcome"]=="BLOCKED"
            assert row["n"]==other["n"]==r["n"] and other["meetings"]==row["meetings"]
            for name,v in row["tests"].items():
                assert v["adjusted"]==other["tests"][name]["adjusted"]
                assert math.isclose(v["skill"],other["tests"][name]["skill"],abs_tol=1e-10)
            continue
        if r["path"]=="r301/results.json":
            key=r["id"].removeprefix("MEETING-PRE-")
            row=g[key]
            other=read("r301/independent.json")[key]
            assert row["status"]==other["status"]==r["outcome"]=="REJECTED"
            assert row["n"]==other["n"]==r["n"] and other["meetings"]==row["meetings"]==36
            for name,v in row["tests"].items():
                assert v["adjusted"]==other["tests"][name]["adjusted"]
                assert math.isclose(v["skill"],other["tests"][name]["skill"],abs_tol=1e-10)
            continue
        if r["path"]=="r295/results.json":
            row=g[r["asset"]]
            other=read("r295/independent.json")[r["asset"]]
            assert row["status"]==other["status"]==r["outcome"]==("REJECTED" if r["asset"]=="BTCUSDT" else "HISTORICAL_LIMITED")
            assert other["n"]==row["n"]==r["n"] and other["meetings"]==row["meetings"]==36
            for name,v in row["tests"].items():
                assert v["adjusted"]==other["tests"][name]["adjusted"]
                assert math.isclose(v["skill"],other["tests"][name]["skill"],abs_tol=1e-10)
            continue
        if r["path"]=="r267/results.json":
            key=r["id"].removeprefix("CO-RISK-")
            row=g[key]
            other=read("r267/independent.json")[key]
            assert other["status"]==row["status"]==r["outcome"]=="HISTORICAL_LIMITED"
            assert other["n"]==row["n"]==r["n"]==962 and other["lag_n"]==row["lag_n"]==962
            for k,t in row["tests"].items():
                for stat in ("skill","lag_skill","adjusted","mae","drop","trim"):
                    assert math.isclose(other["tests"][k][stat],t[stat],abs_tol=1e-10)
            continue
        if r["path"]=="r250/results.json":
            other=read("r250/independent.json")
            assert other["status"]==g["status"]==r["outcome"]=="BLOCKED"
            assert other["n"]==g["n"]==r["n"]==790
            assert other["separated"]==g["separated"]==113 and other["separated_events"]==g["separated_events"]==26
            assert all(abs(other["loss"][k]-loss)<1e-10 for k,loss in g["loss"].items())
            assert set(other["tests"])==set(g["tests"]) and len(g["tests"])==16
            for k,v in g["tests"].items():
                for stat in ("skill","adjusted"):
                    assert math.isclose(v[stat],other["tests"][k][stat],abs_tol=1e-10)
            continue
        if r["path"]=="r240/results.json":
            other=read("r240/independent.json")
            assert other["status"]==g["status"]==r["outcome"]=="BLOCKED"
            assert other["n"]==g["n"]==r["n"]==105
            assert other["separated"]==g["separated"]==79 and other["separated_events"]==g["separated_events"]==21
            assert set(other["tests"])==set(g["tests"]) and len(g["tests"])==4
            for k,v in g["tests"].items():
                for stat in ("skill","adjusted"):
                    assert math.isclose(v[stat],other["tests"][k][stat],abs_tol=1e-10)
            continue
        if r["path"]=="r235/results.json":
            other=read("r235/independent.json")
            assert other["status"]==g["status"]==r["outcome"]=="BLOCKED"
            assert other["n"]==g["n"]==r["n"]==132
            assert set(other["tests"])==set(g["tests"]) and len(g["tests"])==12
            for k,v in g["tests"].items():
                for stat in ("skill","adjusted"):
                    assert math.isclose(v[stat],other["tests"][k][stat],abs_tol=1e-10)
            continue
        if r["path"]=="r222/results.json":
            other=read("r222/independent.json")
            assert other["status"]==g["status"]==r["outcome"]=="BLOCKED"
            assert other["separated"]==g["separated"]==23
            for base in ("S_log_MSE","C_log_MSE","S_QLIKE","C_QLIKE"):
                assert math.isclose(g["tests"][base]["skill"],other["tests"][base]["skill"],abs_tol=1e-10)
                for b in ("60","90"):
                    assert g["tests"][base]["bootstrap"][b]["p"]==other["tests"][base]["bootstrap"][b]["p"]
            continue
        if r["path"]=="r211/results.json":
            other=read("r211/independent.json")
            assert other["status"]==g["status"]==r["outcome"]=="REJECTED"
            for base in ("C","S"):
                assert math.isclose(g["tests"][base]["skill"],other["tests"][base]["skill"],abs_tol=1e-10)
                for b in ("28","84"):
                    assert g["tests"][base]["bootstrap"][b]["p"]==other["tests"][base]["bootstrap"][b]["p"]
            continue
        if r["path"]=="r202/results.json":
            other=read("r202/independent.json")[r["asset"]]
            row=g[r["asset"]]
            assert other["status"]==row["status"]==r["outcome"]=="REJECTED"
            for base in ("C","HAR"):
                assert math.isclose(row["tests"][base]["skill"],other["tests"][base]["skill"],abs_tol=1e-10)
                for b in ("28","84"):
                    assert row["tests"][base]["bootstrap"][b]["p"]==other["tests"][base]["bootstrap"][b]["p"]
            continue
        if r["path"]=="r180/results.json":
            other=read("r180/independent.json")
            assert other["status"]==g["status"]==r["outcome"]=="BLOCKED"
            assert other["clusters"]==g["episodes"]==19
            for base in ("C","S"):
                assert math.isclose(g["tests"][base]["skill"],other["tests"][base]["skill"],abs_tol=1e-10)
                for b in ("28","84"):
                    assert g["tests"][base]["bootstrap"][b]["p"]==other["tests"][base]["bootstrap"][b]["p"]
            continue
        if r["path"]=="r160/results.json":
            other=read("r160/independent.json")[r["asset"]]
            row=g[r["asset"]]
            assert other["status"]==row["status"]==r["outcome"]=="HISTORICAL_TRANSFER_ONLY"
            for base in ("C","HAR"):
                assert math.isclose(row["tests"][base]["skill"],other["tests"][base]["skill"],abs_tol=1e-10)
                for b in ("28","84"):
                    assert row["tests"][base]["bootstrap"][b]["p"]==other["tests"][base]["bootstrap"][b]["p"]
            continue
        if r["path"]=="r147/results.json":
            other=read("r147/independent.json")[r["asset"]]
            row=g[r["asset"]]
            assert other["status"]==row["status"]==r["outcome"]=="REJECTED"
            for base in ("C","HAR"):
                assert math.isclose(row["tests"][base]["skill"],other["tests"][base]["skill"],abs_tol=1e-10)
                for b in ("28","84"):
                    assert row["tests"][base]["bootstrap"][b]["p"]==other["tests"][base]["bootstrap"][b]["p"]
            continue
        if r["path"]=="r131/results.json":
            other=read("r131/independent.json")
            assert other["status"]==g["status"]==r["outcome"]=="BLOCKED"
            assert list(g["training"].values())==[v for k,v in other["training"].items() if k.startswith("2026-")]==[1494,1562,1653,1745]
            assert math.isclose(g["skill"],other["skill"],abs_tol=1e-10)
            for b in ("4","12"):
                assert other["bootstrap"][b]["p"]==g["bootstrap"][b]["p"]
            continue
        if r["path"]=="r126/results.json":
            other=read("r126/independent.json")
            assert other["status"]==g["status"]==r["outcome"]=="HISTORICAL_UPDATE_ONLY"
            assert not g["additional"] and not g["failed"]
            for model in ("S","C"):
                assert math.isclose(g["tests"][model]["skill"],other["tests"][model]["skill"],abs_tol=1e-10)
                for b in ("28","84"):
                    assert other["tests"][model]["bootstrap"][b]["p"]==g["tests"][model]["bootstrap"][b]["p"]
            continue
        if r["path"]=="r119/results.json":
            other=read("r119/independent.json")
            assert other["status"]==g["status"]==r["outcome"]=="REJECTED"
            for model in ("SG","CG"):
                for key in ("skill","mse_gain"):
                    assert math.isclose(g["tests"][model][key],other["tests"][model][key],abs_tol=1e-10)
                for b in ("28","84"):
                    assert other["tests"][model]["bootstrap"][b]["p"]==g["tests"][model]["bootstrap"][b]["p"]
            continue
        if r["path"]=="r102/results.json":
            other=read("r102/independent.json")
            assert other["status"]==g["status"]==r["outcome"]=="HISTORICAL_UPDATE_ONLY"
            assert g["n"]==other["n"]==950
            for model in ("B","Down"):
                assert math.isclose(g["tests"][model]["skill"],other["tests"][model]["skill"],abs_tol=1e-10)
                for b in ["28","84"]:
                    assert other["tests"][model]["bootstrap"][b]["p"]==g["tests"][model]["bootstrap"][b]["p"]
            continue
        if r["path"]=="r86/results.json":
            row=g[r["asset"]]
            other=read("r86/independent.json")[r["asset"]]
            assert row["status"]==other["status"]==r["outcome"]=="BLOCKED"
            assert math.isclose(row["skill"],other["skill"],abs_tol=1e-10)
            for b in ["28","84"]:
                assert row["bootstrap"][b]["p"]==other["bootstrap"][b]["p"]
            continue
        if r["path"]=="r74/results.json":
            age=r["id"].split("-")[-1]
            row=g[age]
            other=read("r74/independent.json")[age]
            assert row["status"]==other["status"]==r["outcome"]
            assert row["separated_events"]==other["separated_events"]
            for model in ["S","C"]:
                assert math.isclose(row["tests"][model]["skill"],other["tests"][model]["skill"],abs_tol=1e-10)
                for b in ["28","84"]:
                    assert row["tests"][model][b]["p"]==other["tests"][model]["bootstrap"][b]["p"]
            continue
        if r["path"]=="r70/results.json":
            other=read("r70/independent.json")
            assert g["status"]==other["status"]==r["outcome"]=="REJECTED"
            assert g["separated_events"]==other["separated_events"]==53
            assert math.isclose(g["skill"],other["skill"],abs_tol=1e-10)
            for b in ["28","84"]:
                assert other["bootstrap"][b]["p"]==g["bootstrap"][b]["p"]
            continue
        if r["path"]=="r54/results.json":
            row=g[r["asset"]]
            other=read("r54/independent.json")[r["asset"]]
            assert other["status"]==row["status"]==r["outcome"]=="BLOCKED"
            assert row["n"]==other["n"]==456
            for base in ["C","HAR"]:
                assert math.isclose(other["tests"][base]["skill"],row["tests"][base]["skill"],abs_tol=1e-10)
                for b in ["28","84"]:
                    assert other["tests"][base]["bootstrap"][b]["p"]==row["tests"][base][b]["p"]
            continue
        if r["path"] in ("r36/results.json","r63/results.json"):
            other=read(Path(r["path"]).parent/"independent.json")
            assert other["status"]==g["status"]==r["outcome"]=="BLOCKED"
            if r["path"].startswith("r36"):
                assert other["meetings"]==g["meetings"]==22
            else:
                assert other["n"]==g["n"]==293
            for base in ["C","HAR"]:
                assert math.isclose(other["tests"][base]["skill"],g["tests"][base]["skill"],abs_tol=1e-10)
                for b in ["28","84"]:
                    assert other["tests"][base]["bootstrap"][b]["p"]==g["tests"][base][b]["p"]
            continue
        if r["path"]=="r33/results.json":
            row=g[r["asset"]]
            other=read("r33/independent.json")[r["asset"]]
            assert other["status"]==row["status"]==r["outcome"]=="HISTORICAL_PREDICTIVE"
            assert not row["failed"] and math.isclose(1-row["loss"]["full"]/row["loss"]["X"],r["skill"])
            for base in ["C","HAR"]:
                assert math.isclose(other["tests"][base]["skill"],row["tests"][base]["skill"],abs_tol=1e-10)
                for b in ["28","84"]:
                    assert other["tests"][base]["bootstrap"][b]["p"]==row["tests"][base][b]["p"]
            continue
        if r["path"]=="r30/results.json":
            row=g[r["asset"]]
            other=read("r30/independent.json")[r["asset"]]
            assert other["status"]==row["status"]==r["outcome"]=="HISTORICAL_PREDICTIVE"
            assert not row["failed"] and math.isclose(1-row["X"]/row["C"],r["skill"])
            for base in ["C","HAR"]:
                assert math.isclose(other["tests"][base]["skill"],row[base+"_skill"],abs_tol=1e-10)
                for b in ["28","84"]:
                    assert other["tests"][base]["bootstrap"][b]["p"]==row[base+"_test"][b]["p"]
            continue
        if r["id"]=="FEE-CONDITIONAL":
            other=read("r23/independent.json")
            assert g["status"]==other["status"]==r["outcome"]=="REJECTED"
            for k,x in g["comparisons"].items():
                assert x["p"]==other["comparisons"][k]["p"]
                assert math.isclose(x["skill"],other["comparisons"][k]["skill"],abs_tol=1e-10)
            continue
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
    assert read("r205/counts.json")["reviewed_by_agent"]==23239
    assert {c["id"] for c in read("application.json")["historical_updates"]}=={r["id"] for r in ledger if r["outcome"]=="HISTORICAL_UPDATE_ONLY"}
    audit=read("reconciliation.json")
    assert sum(x["n"] for x in audit.values())==45133
    assert all(r["label_max"]<1e-13 for k,r in audit.items() if k!="R119" and not k.startswith(("R202-","R267-")))
    for asset,data in read("r202/independent.json").items():
        limit=data["audit"]["max_rv_difference"]
        assert limit<1e-10 and audit["R202-"+asset]["label_max"]<=limit+1e-14
    for k in ("z","q"):
        for key in [k,k+"-lag"]:
            precision=read("r267/precision.json")[key]
            assert precision["largest"]<1e-12 and precision["vs_log1p"]<1e-12 and precision["log1p_worst"]<1e-13
        assert audit["R267-"+k]["label_max"]<1e-12
        d=audit["R267-"+k]["delayed"]
        assert d["n"]==962 and d["label_max"]<1e-12 and max(d["model_max"].values())<1e-9
    assert all(max(r["model_max"].values())<1e-9 for r in audit.values())
    precision=read("r119/precision.json")
    assert precision["independent_max"]<1e-13 and precision["main_max"]<1e-9
    assert audit["R119"]["label_max"]<=precision["main_max"]+1e-13
    assert precision["barrier_disagreements"]==0
    cards=read("application.json")["historical_predictive"]
    assert {x["id"] for x in cards}=={x["id"] for x in ledger if x["outcome"]=="HISTORICAL_PREDICTIVE"}
    assert all((home/x["card"]).is_file() for x in cards)
    assert {r["id"] for r in read("application.json")["historical_limited"]}=={r["id"] for r in ledger if r["outcome"]=="HISTORICAL_LIMITED"}
    from score274 import verify as verify_issued
    verify_issued()
    from score313 import verify as verify_clock
    verify_clock()
    from score321 import verify as verify_second
    from audit320 import check
    verify_second()
    from score375 import verify as verify_dec16
    verify_dec16()
    for key,t in read("r373/results.json")["tests"].items():
        v=read("r373/independent.json")["tests"][key]
        assert v["adjusted"]==t["adjusted"] and abs(t["correlation"]-v["pearson"])<1e-12
    assert check()==read("r320/audit.json")
    import hashlib,csv
    receipt=read("r75/receipt.json")
    payload=(home/"r75/predictions.csv").read_bytes().replace(b"\r\n",b"\n")
    assert hashlib.sha256(payload).hexdigest()==receipt["sha256_lf"]
    points=list(csv.DictReader(payload.decode().splitlines()))
    assert len({(r["asset"],r["target"]) for r in points})==len(points)==28
    assert all(r["training_through"]<r["feature_day"]<receipt["recorded_utc"][:10]<r["target"] for r in points)
    index=home/"INDEX.md"
    if index.is_file():
        names=set(re.findall(r"\]\(([^)]+)\)",index.read_text(encoding="utf8")))
        assert all((home/name).is_file() for name in names)
        assert all(r["path"] in names for r in ledger)
        assert all(f"r{j:02}/state.md" in names for j in range(1,count+1))
    from update import extend
    assert ledger==extend(ledger[:29])
    print("OK", count, "checkpoints,",len(records),"records,",len(ledger),"ledger rows")

if __name__=="__main__":
    verify()
