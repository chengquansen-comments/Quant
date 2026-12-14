from ranges import *
import subprocess

freeze="7bb95c245a2cddc6033c24e332784329f838fb5c"
for file in ["screen.py","ranges.py","freeze04.md","range.sha256","snapshot.json"]:
    assert subprocess.check_output(["git","show",freeze+":./"+file]).replace(b"\r\n",b"\n")==Path(file).read_bytes().replace(b"\r\n",b"\n")

def bootstrap(d):
    n=len(d)
    rng=np.random.default_rng(20261214)
    k,r=divmod(n,20)
    idx=rng.integers(n,size=(19999,k+int(r>0)))
    sums=np.r_[0,np.cumsum(np.r_[d,d[:20]])]
    means=(sums[idx[:,:k]+20]-sums[idx[:,:k]]).sum(1)
    if r:
        means+=sums[idx[:,-1]+r]-sums[idx[:,-1]]
    means/=n
    return {"delta":float(d.mean()),"ci":np.quantile(means,[.025,.975]).tolist(),
            "p":float((1+(means-d.mean()>=d.mean()).sum())/20000)}

def examine(key):
    x=three()[key][1]
    df,h=panel(key,x)
    z=walk(df,"2024","2027")
    assert (z.index==prices[key].loc["2024":].index[:-5]).all()
    summary,years=metrics(z)
    z["stress"]=False
    for q,g in z.groupby(z.index.to_period("Q")):
        tr=df[df.end<q.start_time].dropna()
        assert (g.n_train==len(tr)).all()
        z.loc[g.index,"stress"]=df.loc[g.index,"v"]>tr.v.quantile(.75)
    for name,s in {"B5":rms(key),"range4":three(4)[key][1],"range6":three(6)[key][1],"delay":x.shift()}.items():
        tmp=df.copy()
        tmp.x=s
        other=walk(tmp,"2024","2027")
        assert z.index.equals(other.index) and np.allclose(z.B,other.B)
        z[name]=other.X
    z.to_csv(".local/r04-"+key+".csv",lineterminator="\n")
    def skill(g,col="X"):
        return 1-((g.y-g[col])**2).sum()/((g.y-g.B)**2).sum()
    diff=((z.y-z.B)**2-(z.y-z.X)**2).to_numpy()
    summary["B5"]=float(((z.y-z.B5)**2).mean())
    summary.update(bootstrap(diff))
    summary.update({k:float(skill(z,k)) for k in ["range4","range6","delay"]})
    g=bars[bars.symbol==key]
    summary.update(annual={str(k):float(v) for k,v in years.items()},
        phases=[float(skill(z.iloc[i::5])) for i in range(5)],
        stress=float(skill(z[z.stress])),stress_n=int(z.stress.sum()),normal=float(skill(z[~z.stress])),
        event_rate=float(z.y.mean()),mean_p=float(z.X.mean()),last_input=str(x.index[-1].date()),
        last_range=float(x.iloc[-1]),last_receipt_utc=str(pd.to_datetime(g.available_at.iloc[-1],unit="ms")),
        receipt_delay_days_median=float(((g.available_at-g.close_time)/86400000).median()))
    return summary

if __name__=="__main__":
    result={k:examine(k) for k in ["SOXX","SMH"]}
    prev=0
    for i,k in enumerate(sorted(result,key=lambda k:result[k]["p"])):
        a=result[k]
        prev=min(1,max(prev,(2-i)*a["p"]))
        a["holm"]=prev
        checks={"economic":a["skill"]>=.01,"all_comparators":all(a["X"]<a[c] for c in ["U","T","TD","TDV","Down","EWMA","B5"]),
                "years":sum(v>0 for v in a["annual"].values())>=2 and a["min_leave_year_out"]>0,
                "neighbors":min(a["range4"],a["range6"])>0,"regimes":min(a["stress"],a["normal"])>=-.01,
                "holm":prev<=.05}
        a["failed"]=[k for k,v in checks.items() if not v]
        a["status"]="BLOCKED" if a["separated"]<100 or a["events"]<30 else ("REJECTED" if a["failed"] else "CONFIRMED_HISTORICAL_ONLY")
    Path("r04").mkdir(exist_ok=True)
    report=json.dumps(result,indent=2,allow_nan=False)
    Path("r04/results.json").write_text(report+"\n",encoding="utf8")
    print(report)
