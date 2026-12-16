"""EA-NEWS-MATRIX 1.1. Challenge improvements with simple baselines and maturity-year clusters."""
from validate1534 import pd,np,test,out
from update import put
from eurofx1510 import nonoverlap
keys=["target","delay","origin"]
exact=["mature","n_train"]
fields=["news","truth","carry","zero","mean","S","C","Sx","Cx"]
def run():
    x=pd.read_csv("r1672/forecasts.csv.gz",parse_dates=["origin","mature"])
    a=x.query("source=='P' & ((target=='I' & h==1) | (target=='C' & h==4))").copy()
    a["year"]=a.mature.dt.year
    out(a[keys+exact+fields],"r1672/main.csv")
    tests=[];effects=[];groups=[]
    for t,g in a.groupby("target"):
        passed=0
        for delay,d in g.groupby("delay"):
            sep=nonoverlap(d.assign(end=d.mature+pd.Timedelta(days=1)))
            i,j=np.where(d.mature.values[:,None]<d.origin.values[None,:])
            for k,b in [("Sx","S"),("Cx","C"),("Cx","zero"),("Cx","mean"),("Cx","carry")]:
                entry=dict(target=t,delay=delay,n=len(d),independent=sep.sum(),labels=d.mature.nunique(),model=k,ref=b)
                for p,name in [(1,"mae"),(2,"mse")]:
                    loss=(d[b]-d.truth).abs().pow(p)
                    delta=loss-(d[k]-d.truth).abs().pow(p)
                    vec=delta.to_numpy()
                    pair=np.argmax(vec[i]+vec[j])
                    keep=~np.isin(np.arange(len(d)),[i[pair],j[pair]])
                    entry[name]=delta.sum()/loss.sum()
                    entry[name+"_split"]=delta[sep].sum()/loss[sep].sum()
                    entry[name+"_equal"]=delta.groupby(d.mature).mean().sum()/loss.groupby(d.mature).mean().sum()
                    entry[name+"_trim"]=delta[keep].sum()/loss[keep].sum()
                effects.append(entry)
                if b=="C" and delay==0:main=entry
                for L in [1,2]:
                    value=test(d,delta,L)
                    adj=min(1.,value*900)
                    passed+=int(adj<=.05)
                    tests.append(dict(target=t,delay=delay,model=k,ref=b,block=L,n=len(d),p=value,adjusted=adj))
        assert passed<20
        groups.append(dict(target=t,n=main["n"],independent=int(main["independent"]),skill=float(main["mse"]),passed=passed,
                       status="BLOCKED" if main["independent"]<20 else "REJECTED"))
    out(pd.DataFrame(effects),"r1672/controls.csv")
    out(pd.DataFrame(tests),"r1672/tests.csv")
    put("r1672/results.json",dict(n=len(a),tests=len(tests),groups=groups))
    print(groups,len(a),pd.DataFrame(tests).p.min())
def match():
    info={}
    for name,other,index,eq,metrics in [("main","independent",keys,exact,fields),("tests","independent_tests",["target","delay","model","ref","block"],["n"],["p"])]:
        def fetch(k):return pd.read_csv("r1672/"+k+".csv").set_index(index).sort_index()
        a=fetch(name);b=fetch(other)
        assert a.index.is_unique and a.index.equals(b.index) and a[eq].eq(b[eq]).all().all()
        assert a[metrics].notna().all().all() and b[metrics].notna().all().all()
        diff=(a[metrics]-b[metrics]).abs().max()
        assert diff.max()<1e-8,diff
        info[name]=dict(n=len(a),maxdiff=diff.to_dict())
    put("r1672/pairs.json",info)
    print(info)
if __name__=="__main__":run();match()
