from support261 import aligned,inputs,prices,pd,np,separate,write,Path
from screen import fit
def run(a,k):
    base=prices["SOXX" if k=="SOXS" else k]
    q=a.copy()
    q["known"]=q.index
    w=q.reindex(base.index,method="ffill",tolerance=pd.Timedelta(days=20))
    f=aligned(w,k)
    assert ((f.index-f.known).dt.days.between(0,20)).all()
    specs={"U":[],"T":["t"],"S0":["down"],"C0":["t","dd","v","down","ew"]}
    for m in ("S","C"):
        specs[m+"r"]=specs[m+"0"]+["DGS2","DGS10"]
        specs[m]=specs[m+"r"]+["cover"]
        specs[m+"x"]=specs[m]+["award"]
    out=[]
    for period,z in f.groupby(f.index.to_period("Q")):
        g=z[z.index.isin(a.index)]
        tr=f[f.end<period.start_time]
        if g.empty or len(tr)<500:continue
        v=g[["end","y"]].copy()
        v["n_train"]=len(tr)
        v["last"]=tr.end.max()
        v["unique_train"]=tr.known.nunique()
        for tag,cols in specs.items():
            v[tag]=fit(tr[cols].values,tr.y.values,g[cols].values)
        out.append(v)
    return pd.concat(out),list(specs)
def check(d,k,cols,case):
    s=separate(d)
    loss=d[cols].sub(d.y,axis=0).pow(2)
    score=loss.mean()
    r=dict(id=k,asset=k,variant=case,n=len(d),events=int(d.y.sum()),separated=len(s),sep_events=int(s.y.sum()),
        first=d.index[0].date(),last=d.index[-1].date(),initial_unique=d.unique_train.iloc[0],final_unique=d.unique_train.iloc[-1],**score)
    ok=score.Cx<score.drop(["Cx","Sx"]).min()
    for m in ("S","C"):
        def gain(x):return 1-x[m+"x"].sum()/x[m].sum()
        delta=loss[m]-loss[m+"x"]
        sums=np.convolve(delta,np.ones(6),"valid")
        j=np.argmax(np.maximum.accumulate(sums[:-6])+sums[6:])+6
        i=np.argmax(sums[:j-5])
        drop=gain(loss.drop(loss.index[np.r_[i:i+6,j:j+6]]))
        trim=gain(loss.drop(delta.nlargest(2).index))
        by={yr:gain(a) for yr,a in loss.groupby(loss.index.year)}
        omit=min(gain(loss[loss.index.year!=yr]) for yr in by)
        ok=ok and gain(loss)>=.01 and min(omit,drop,trim)>0 and len(by)>=3 and np.mean(np.array(list(by.values()))>0)>.5
        r.update({m+"_gain":gain(loss),m+"_minyear":omit,m+"_trim":trim,m+"_drop":drop,
            m+"_sep":gain(loss.loc[s.index]),m+"_pos":sum(x>0 for x in by.values()),m+"_years":len(by)})
    enough=len(s)>=100 and s.y.sum()>=30
    r.update(skill=r["C_gain"],pass_screen=bool(ok and enough),outcome="BLOCKED" if not enough else "EXPLORATORY" if ok else "REJECTED")
    return r
if __name__=="__main__":
    Path("r262").mkdir(exist_ok=True)
    cases=dict(original=inputs()[1],matched_term=inputs("current_term")[1],ordinary=inputs(ordinary=True)[1])
    rows=[]
    for k in ["BTCUSDT","ETHUSDT","SOXS"]:
        results={}
        for case,a in cases.items():
            v,cols=run(a,k)
            v.to_csv(f".local/r262-{case}-{k}.csv",index_label="day")
            results[case]=v
        ix=results["original"].index
        for v in results.values():ix=ix.intersection(v.index)
        rows.append(check(results["original"],k,cols,"all"))
        for case,v in results.items():rows.append(check(v.loc[ix],k,cols,case))
    a=pd.DataFrame(rows)
    write(a[a.variant=="all"],"r262/scores.csv")
    write(a[a.variant!="all"],"r262/comparison.csv")
    print(a[["asset","variant","n","separated","sep_events","S_gain","C_gain","C_drop","outcome"]].to_string(index=False))
