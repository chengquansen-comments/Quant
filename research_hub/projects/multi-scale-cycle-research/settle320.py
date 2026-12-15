from score313 import score,Path,verify,math
from update import put,read
import csv
if __name__=="__main__":
    batch=score(Path(".local/hours194"))
    dst=Path("r320")
    dst.mkdir(exist_ok=True)
    p=dst/"scored.json"
    if p.exists():assert read(p)==batch
    else:put(p,batch)
    cards=verify()
    rows=[]
    for r in batch["results"]:
        v=cards[r["asset"],r["version"]]
        y=r["y"]
        proj=lambda x:100*math.expm1(math.exp(x))
        row=dict(asset=r["asset"],model=r["version"],actual_pct=proj(y),C_pct=proj(v["C"]),Cx_pct=proj(v["Cx"]),
            gain_C=r["loss"]["C"]["squared"]-r["loss"]["Cx"]["squared"],
            gain_S=r["loss"]["S"]["squared"]-r["loss"]["Sx"]["squared"])
        rows.append(row)
        print(row)
    with open(dst/"comparison.csv","w",newline="") as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
