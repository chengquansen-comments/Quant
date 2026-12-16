"""EA-CREDIT-GAP 1.1. Check quantity increments after the policy cost is already observed."""
from validate1534 import pd,np,test,out
from update import put
from predict956 import nonoverlap
ids=["period","delay"]
equal=["origin","mature","n_train"]
nums=["news","truth","zero","U","carry","avg","end","mix","S","C","Sx","Cx"]
def run():
    a=pd.read_csv("r1780/forecasts.csv.gz",parse_dates=["origin","mature"]).query("axis=='short'").copy()
    a["year"]=a.mature.dt.year
    out(a[ids+equal+nums],"r1784/main.csv")
    rows=[];tests=[]
    for delay,g in a.groupby("delay"):
        sep=nonoverlap(g.assign(end=g.mature+pd.Timedelta(days=1)))
        i,j=np.where(g.mature.values[:,None]<g.origin.values[None,:])
        for model,ref in [("Sx","S")]+[("Cx",r) for r in ["C","U","zero","carry","avg","end","mix","Sx"]]:
            item=dict(delay=delay,model=model,ref=ref,n=len(g))
            row=dict(**item,independent=sep.sum())
            for power,k in [(1,"mae"),(2,"mse")]:
                base=(g[ref]-g.truth).abs()**power
                delta=base-(g[model]-g.truth).abs()**power
                v=delta.to_numpy()
                choice=np.argmax(v[i]+v[j])
                keep=~np.isin(np.arange(len(g)),[i[choice],j[choice]])
                def gain(mask):return delta[mask].sum()/base[mask].sum()
                row[k]=gain(g.year.notna());row[k+"_trim"]=gain(keep)
                row[k+"_a"]=g.period.iloc[i[choice]];row[k+"_b"]=g.period.iloc[j[choice]]
                row[k+"_episode"]=min(gain(g.episode!=e) for e in g.episode.unique())
            rows.append(row)
            if delay==0 and ref=="C":primary=row
            for L in [1,2]:
                p=test(g,delta,L)
                tests.append(dict(**item,block=L,p=p,adjusted=min(1.,p*144)))
    d=pd.DataFrame(tests)
    out(d,"r1784/tests.csv")
    out(pd.DataFrame(rows),"r1784/controls.csv")
    assert primary["mae"]<0 and primary["mse_trim"]<0
    r=dict(n=primary["n"],paths=len(a),tests=len(d),skill=float(primary["mse"]),passed=int(d.adjusted.le(.05).sum()),status="REJECTED")
    put("r1784/results.json",r);print(r,primary)
def match():
    info={}
    for name,other,key,eq,values in [("main","independent",ids,equal,nums),("tests","independent_tests",["delay","model","ref","block"],["n"],["p"])]:
        def fetch(k):return pd.read_csv("r1784/"+k+".csv").set_index(key).sort_index()
        a=fetch(name);b=fetch(other)
        assert a.index.is_unique and a.index.equals(b.index) and a[eq].eq(b[eq]).all().all()
        assert a[values].notna().all().all() and b[values].notna().all().all()
        gap=(a[values]-b[values]).abs().max()
        assert gap.max()<1e-8,gap
        info[name]=dict(n=len(a),maxdiff=gap.to_dict())
    put("r1784/pairs.json",info)
    print(info)
if __name__=="__main__":run();match()
