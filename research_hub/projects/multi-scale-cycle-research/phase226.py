from implied221 import score,pd,np,write,Path
from collections import Counter
from update import put

def main():
    z=pd.read_csv(".local/r222.csv",parse_dates=[0,"end"],index_col=0)
    groups=[]
    for j in range(30):
        last=pd.Timestamp.min
        g=[]
        for t,r in z.iloc[j:].end.items():
            if t>=last:
                g.append(t)
                last=r
        groups.append(set(g))
    n=Counter(t for group in groups for t in group)
    rows=[]
    stats=dict(original=len(z),greedy_rows=sum(n.values()),distinct=len(n),common=len(set.intersection(*groups)),
        unused=len(z)-len(n),covered_by_every_phase=sum(i==30 for i in n.values()))
    assert stats["common"]==stats["covered_by_every_phase"]
    assert z.index.min()==pd.Timestamp("2024-04-01")
    phase=(z.index-z.index.min()).days%30
    assert len(set(phase))==30 and z.index.is_unique
    for i,g in z.groupby(phase):
        assert (g.end.iloc[:-1].values<=g.index[1:]).all()
        for x in ["S","C"]:
            for ref in [x,"iv"]:
                for metric in ["MSE","QLIKE"]:
                    def err(t):
                        return (g["log_"+t]-np.log(g.target)).pow(2) if metric=="MSE" else score(g.target,g[t])
                    u=err(ref)
                    v=err(x+"plus")
                    keys=(u-v).nlargest(2).index
                    rows.append(dict(offset=i,base=x,against=ref,metric=metric,n=len(g),
                        gain=1-v.sum()/u.sum(),trim=1-v.drop(keys).sum()/u.drop(keys).sum()))
    a=pd.DataFrame(rows)
    summary=a.groupby(["base","against","metric"]).agg(positive=("gain",lambda x:x.gt(0).sum()),
        positive_trim=("trim",lambda x:x.gt(0).sum()),worst=("gain","min"),best=("gain","max"))
    sizes=z.groupby(phase).size()
    assert sizes.sum()==len(z)
    stats.update(calendar_min=int(sizes.min()),calendar_max=int(sizes.max()))
    print(stats,summary.to_string())
    Path("r226").mkdir(exist_ok=True)
    put("r226/keys.json",stats)
    write(a,"r226/offsets.csv")
    write(summary.reset_index(),"r226/summary.csv")
if __name__=="__main__":
    main()
