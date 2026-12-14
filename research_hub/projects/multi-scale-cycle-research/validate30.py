from calendar28 import C, HAR, data, predict, ridge, stats, pd, np, Path, write
from conditional23 import bootstrap
import json,subprocess
freeze="8196a25480ee484dce1aed3cbe9acf007f41111c"
for file in ["freeze30.md","design28.md","calendar28.py","conditional23.py","screen.py","snapshot.json","range.sha256"]:
    assert subprocess.check_output(["git","show",freeze+":./"+file]).replace(b"\r\n",b"\n")==Path(file).read_bytes().replace(b"\r\n",b"\n")
def paired(a,b):
    d=(a-b).values
    s=np.convolve(d,np.ones(28),mode="valid")
    i=int(np.argmax(np.maximum.accumulate(s[:-28])+s[28:]))+28
    j=int(np.argmax(s[:i-27]))
    assert j+28<=i
    keep=np.ones(len(d),dtype=bool)
    keep[i:i+28]=keep[j:j+28]=False
    res=dict(omit2=1-b.values[keep].sum()/a.values[keep].sum(),starts=[str(a.index[k].date()) for k in [j,i]])
    for block in [28,84]:
        p=bootstrap(d,block)
        p["adjusted"]=min(1.,p["p"]*8)
        res[str(block)]=p
    return res
def one(k):
    f=data(k)
    z=predict(f,"2024","2027")
    info=stats(z)
    assert z.index.equals(pd.date_range("2024-01-01","2026-10-20"))
    fail=[]
    if not info["pass_screen"]:
        fail.append("L1")
    qrows=[]
    for q,g in z.groupby(z.index.to_period("Q")):
        tr=f[f.end<q.start_time]
        z.loc[g.index,"type"]=g.weekend.map(tr.groupby("weekend").y.mean())
        row=dict(quarter=str(q),n=len(g),train=len(tr),mature=str(tr.end.max().date()))
        for base,cols in [("C",C),("HAR",HAR)]:
            def change(t):
                return ridge(tr,f.loc[g.index].assign(weekend=float(t)),cols+["weekend"])
            delta=change(1)-change(0)
            assert np.ptp(delta)<1e-10
            row[base]=delta.mean()
            if delta.max()>=0:
                fail.append(base+str(q))
        qrows.append(row)
    write(pd.DataFrame(qrows),f"r30/{k}-effects.csv")
    z.to_csv(f".local/r30-{k}.csv",lineterminator="\n")
    loss=z.drop(columns=["y","end","weekend"]).sub(z.y,axis=0).pow(2)
    info["type"]=loss.type.mean()
    if info["X"]>=info["type"]:
        fail.append("type")
    for base,x in [("C","X"),("HAR","Hplus")]:
        r=paired(loss[base],loss[x])
        if r["omit2"]<=0:
            fail.append(base+".omit2")
        if min(info[base+"_"+str(y)] for y in [2024,2025,2026])<=0:
            fail.append(base+".annual")
        for block in ["28","84"]:
            if r[block]["adjusted"]>.05:
                fail.append(base+"."+block)
        info[base+"_test"]=r
    info.update(freeze=freeze,failed=fail,status="REJECTED" if fail else "HISTORICAL_PREDICTIVE")
    print(k,info["status"],fail,[(key,info[key]) for key in ["C","X","HAR","Hplus","C_skill","HAR_skill","C_weekday","C_weekend","C_2024","C_2025","C_2026"]])
    for b in ["C","HAR"]:
        print(b,info[b+"_test"])
    return info
if __name__=="__main__":
    Path("r30").mkdir(exist_ok=True)
    results={k:one(k) for k in ["BTCUSDT","ETHUSDT"]}
    Path("r30/results.json").write_text(json.dumps(results,indent=2,allow_nan=False)+"\n",encoding="utf8")
