from signals21 import rates,lock,frame,evaluate,fit,pd,np,json,Path
import subprocess
freeze="8954ef703b28e06cb66f6368baea86e15ccbdfed"
for name in ("freeze23.md","design21.md","screen.py","signals21.py","r22/input.json","snapshot.json"):
    assert subprocess.check_output(["git","show",freeze+":./"+name]).replace(b"\r\n",b"\n")==Path(name).read_bytes().replace(b"\r\n",b"\n")
def bootstrap(d,block=28):
    n=len(d)
    w,m=divmod(n,block)
    idx=np.random.default_rng(20261214).integers(n,size=(19999,w+int(m>0)))
    t=np.r_[0,np.cumsum(np.r_[d,d[:block]])]
    means=(t[idx[:,:w]+block]-t[idx[:,:w]]).sum(1)
    if m:
        means+=t[idx[:,-1]+m]-t[idx[:,-1]]
    means/=n
    p=float((1+(means>=2*d.mean()).sum())/20000)
    return dict(delta=float(d.mean()),ci=np.quantile(means,[.025,.975]).tolist(),p=p,adjusted=min(1,9*p))
def test():
    f=rates()
    lock(f,"r22/input.json")
    df,_=frame("ETHUSDT",f.ETHUSDT-f.BTCUSDT,f.mean(axis=1))
    z=evaluate(df,"2024","2027").rename(columns={"X":"Bx"})
    assert z.index.equals(pd.date_range("2024-01-01","2026-10-14"))
    for q,g in z.groupby(z.index.to_period("Q")):
        tr=df[df.end<q.start_time].dropna()
        for k,c in (("Down","down"),("EWMA","ew")):
            z.loc[g.index,k+"x"]=fit(tr[[c,"x"]].values,tr.y.values,df.loc[g.index,[c,"x"]].values)
    z.to_csv(".local/r23.csv",lineterminator="\n")
    losses=z.drop(columns=["end","n_train","last_train_end","y"]).sub(z.y,axis=0).pow(2)
    rejected=[]
    res=dict(freeze=freeze,n=len(z),events=int(z.y.sum()),separated=len(z.iloc[::7]),
        separated_events=int(z.y.iloc[::7].sum()),brier=losses.mean().to_dict(),comparisons={})
    for k in ("EWMA","Down","B"):
        a=losses[[k,k+"x"]]
        def skill(m):
            return 1-m[k+"x"]/m[k]
        annual=a.groupby(a.index.year).sum()
        omit=skill(annual.rsub(a.sum(),axis=1))
        cut=skill(a.rolling("28D").sum().rsub(a.sum(),axis=1))
        phases=[skill(a.iloc[j::7].sum()) for j in range(7)]
        x=dict(skill=skill(a.sum()),annual=skill(annual).to_dict(),min_omit=omit.min(),min28=cut.min(),
             phases=phases,**bootstrap((a[k]-a[k+"x"]).values))
        res["comparisons"][k]=x
        for label,ok in dict(gain=x["skill"]>=.01,years=(skill(annual)>0).sum()>=2,
                delete_year=omit.min()>0,delete_block=cut.min()>0,p=x["adjusted"]<=.05,
                phases=k!="EWMA" or sum(s>0 for s in phases)>=5).items():
            if not ok:
                rejected.append(k+"."+label)
    for k in ["U","T","TD","TDV","Down","B","fast","control"]:
        if res["brier"][k]<=res["brier"]["EWMAx"]:
            rejected.append("vs."+k)
    res["failed"]=rejected
    res["status"]="BLOCKED" if res["separated"]<100 or res["separated_events"]<30 else ("REJECTED" if rejected else "HISTORICAL_ONLY")
    Path("r23").mkdir(exist_ok=True)
    Path("r23/results.json").write_text(json.dumps(res,indent=2,allow_nan=False)+"\n",encoding="utf8")
    print(res["status"],res["separated"],res["separated_events"],rejected)
    for k,a in res["comparisons"].items():
        print(k,a["skill"],a["annual"],a["p"])
if __name__=="__main__":
    test()
