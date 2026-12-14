from options62 import walk,pd,Path,paired
import subprocess,json
freeze="1be142c29797fe01a4ae3d6f7b467cb1c515ed35"
for name in ["design61.md","freeze63.md","options61.py","options62.py","r61/ETH.json","stress31.py","calendar28.py"]:
    assert subprocess.check_output(["git","show",freeze+":./"+name]).replace(b"\r\n",b"\n")==Path(name).read_bytes().replace(b"\r\n",b"\n")
z=walk("ETHUSDT","2026","2027")
assert z.index.equals(pd.date_range("2026-01-01","2026-10-20"))
z.to_csv(".local/r63.csv",lineterminator="\n")
a=z.drop(columns=["y","weekend","latest","n_train"]).sub(z.y,axis=0).pow(2)
q=a.groupby(z.index.to_period("Q")).sum()
g=a.groupby(z.weekend).sum()
out=dict(n=len(z),freeze=freeze,loss=a.mean().to_dict(),tests={},status="BLOCKED",failed=["years_support"])
for b in ("C","HAR"):
    x=b+"iv"
    group=1-g[x]/g[b]
    quarters=1-q[x]/q[b]
    p=paired(a[b],a[x])
    p.update(skill=1-a[x].sum()/a[b].sum(),quarters={str(i):v for i,v in quarters.items()},weekday=group[0.],weekend=group[1.])
    out["tests"][b]=p
    for name,ok in dict(gain=p["skill"]>=.01,realized=a[x].sum()<a[b+"rv"].sum(),quarters=quarters.min()>0,
        remove_two=p["omit2"]>0,groups=group.min()>=-.01,p28=p["28"]["adjusted"]<=.05,p84=p["84"]["adjusted"]<=.05).items():
        if not ok:
            out["failed"].append(b+"."+name)
    print(b,p["skill"],p["quarters"],p["omit2"],p["28"]["adjusted"],p["84"]["adjusted"])
print(out["failed"])
Path("r63").mkdir(exist_ok=True)
Path("r63/results.json").write_text(json.dumps(out,indent=2,allow_nan=False)+"\n",encoding="utf8")
