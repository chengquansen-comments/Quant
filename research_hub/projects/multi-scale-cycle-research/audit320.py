from update import read,put
from score313 import verify,math
def check():
    batch=read("r320/scored.json")
    peer=read("r320/independent.json")
    pred=verify()
    refs={(x["asset"],x["version"]):x for x in peer["rows"]}
    assert set(refs)==set(pred) and len(refs)==len(batch["results"])==4
    gaps=[]
    for row in batch["results"]:
        k=row["asset"]
        name=(k,row["version"])
        a=refs.pop(name)
        assert peer["audit"][k]["sha256_1m"]==row["minute_hash"]
        assert peer["audit"][k]["sha256_1d"]==row["daily_hash"]
        assert set(row["loss"])==set(pred[name])
        gaps.append(abs(row["y"]-a["y"]))
        for model in pred[name]:
            for metric in ("squared","absolute"):
                gaps.append(abs(a[metric][model]-row["loss"][model][metric]))
    assert not refs and max(gaps)<1e-12
    return dict(origins=1,rows=4,paired_values=len(gaps),max_diff=max(gaps))
if __name__=="__main__":put("r320/audit.json",check())
