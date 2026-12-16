"""EA-YIELD-CLOCK 1.1. Validate two volatility targets on matching policy and quantity vintages."""
from validate1534 import pd,np,out,test
from predict956 import nonoverlap
from yield1738 import day,cache
from update import put
keys=["source","curve","wait","delay"]
dates=["control","origin","end","mature","n_train"]
nums=["truth","U","hold","S","C","Sx","Cx"]
def run():
    x=pd.read_csv(cache/"predictions.csv.gz",parse_dates=["publication","mature"]).query(
        "measure=='risk' & h==126 & ((source=='P' & curve=='short') | (source=='Q' & curve=='gap'))").copy()
    x["year"]=x.publication.dt.year
    out(x[keys+["publication"]+dates+nums],"r1742/main.csv")
    controls=[];tests=[];groups=[]
    for (s,a),z in x.groupby(["source","curve"]):
        passed=0
        for (w,d),v in z.groupby(["wait","delay"]):
            sep=nonoverlap(v.assign(origin=v.publication,end=v.mature+day))
            i,j=np.where(v.mature.values[:,None]<v.publication.values[None,:])
            for k,b in [("Sx","S"),("Cx","C"),("Cx","hold"),("Cx","U"),("Cx","Sx")]:
                meta=dict(source=s,curve=a,wait=w,delay=d,model=k,ref=b,n=len(v))
                entry=dict(**meta,independent=sep.sum())
                for power,name in [(1,"mae"),(2,"mse")]:
                    base=(v[b]-v.truth).abs().pow(power)
                    diff=base-(v[k]-v.truth).abs().pow(power)
                    losses=diff.to_numpy()
                    top=np.argmax(losses[i]+losses[j])
                    keep=~np.isin(np.arange(len(v)),[i[top],j[top]])
                    entry[name]=diff.sum()/base.sum()
                    entry[name+"_trim"]=diff[keep].sum()/base[keep].sum()
                    entry[name+"_sep"]=diff[sep].sum()/base[sep].sum()
                controls.append(entry)
                if w==3 and d==0 and b=="C":main=entry
                for L in [1,2]:
                    p=test(v,diff,L);adj=min(1.,8800*p)
                    passed+=int(adj<=.05)
                    tests.append(dict(**meta,block=L,p=p,adjusted=adj))
        assert passed<40
        groups.append(dict(source=s,curve=a,n=int(main["n"]),skill=float(main["mse"]),independent=int(main["independent"]),
                       passed=passed,status="REJECTED"))
    out(pd.DataFrame(controls),"r1742/controls.csv")
    out(pd.DataFrame(tests),"r1742/tests.csv")
    put("r1742/results.json",dict(n=len(x),tests=len(tests),groups=groups))
    print(groups,len(x),pd.DataFrame(tests).p.min())
def match():
    info={}
    for name,other,index,eq,values in [("main","independent",keys+["publication"],dates,nums),("tests","independent_tests",keys+["model","ref","block"],["n"],["p"])]:
        def fetch(k):return pd.read_csv("r1742/"+k+".csv").set_index(index).sort_index()
        a=fetch(name);b=fetch(other)
        assert a.index.is_unique and a.index.equals(b.index) and a[eq].eq(b[eq]).all().all()
        assert a[values].notna().all().all() and b[values].notna().all().all()
        gap=(a[values]-b[values]).abs().max()
        assert gap.max()<1e-8,gap
        info[name]=dict(n=len(a),maxdiff=gap.to_dict())
    put("r1742/pairs.json",info)
    print(info)
if __name__=="__main__":run();match()
