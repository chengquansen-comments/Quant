from opening329 import forecasts,summary,Path
from validate250 import block
from update import put
if __name__=="__main__":
    Path("r330").mkdir(exist_ok=True)
    z=forecasts("rise","2025","2027")
    z.to_csv(".local/r330.csv",index_label="day")
    v=summary("rise",z,1)
    assert z.index.year.nunique()<3 and v["outcome"]=="BLOCKED"
    tests={}
    for m in ["S","C"]:
        d=(z[m+"0"]-z.y)**2-(z[m+"1"]-z.y)**2
        for l in (28,84):
            p=block(d.values,l)["raw"]
            tests[m+"_"+str(l)]=dict(skill=v[m+"_gain"],mae=v[m+"_mae"],drop=v[m+"_drop"],
                trim=v[m+"_trim"],omit=v[m+"_omit"],p=p,adjusted=min(1,24*p))
    out=dict(freeze="17fea6709638a04345bed7a23494bb74e5e04402",status="BLOCKED",n=len(z),
        events=int(z.scheduled.sum()),first=str(z.index.min().date()),last=str(z.index.max().date()),
        mse=z[["S0","C0","S1","C1","S2","C2","S3","C3","U","gap"]].sub(z.y,axis=0).pow(2).mean().to_dict(),
        tests=tests,annual={k:x for k,x in v.items() if k.startswith(("C20","S20"))})
    put("r330/results.json",out)
    print(out["n"],out["events"],out["annual"])
    print({k:(x["skill"],x["adjusted"],x["drop"]) for k,x in tests.items()})
