"""EURO-HICP-FX 1.1. Hold each clock and objective fixed, cluster losses by forecast year."""
from quotes1645 import pd,np,out,cache
from validate1534 import test
from update import put
keys=["period","h","delay","age"]
exact=["origin","end","mature","last","n_train"]
fields=["truth","U","hold","S","C","Sx","Cx"]
def run():
    a=pd.read_csv(cache/"predictions.csv.gz").query("asset=='EURUSD' & stage=='flash' & measure=='risk' & h in [0,5]").copy()
    a["year"]=pd.to_datetime(a.origin).dt.year
    out(a[keys+exact+fields],"r1650/main.csv")
    tests=[];stats=[]
    for name,g in a.groupby(keys[1:]):
        base=dict(zip(keys[1:],name),n=len(g))
        for k,b in [("Sx","S"),("Cx","C"),("Cx","hold"),("Cx","U")]:
            info=dict(**base,model=k,ref=b)
            for p,label in [(1,"mae"),(2,"mse")]:
                original=(g[b]-g.truth).abs()**p
                delta=original-(g[k]-g.truth).abs()**p
                info[label]=delta.sum()/original.sum()
                fav=delta.nlargest(2)
                info[label+"_omit"]=delta.drop(fav.index).sum()/original.drop(fav.index).sum()
                info[label+"_first"]=g.loc[fav.index[0],"period"]
                info[label+"_second"]=g.loc[fav.index[1],"period"]
            stats.append(info)
            for length in (1,2):
                prob=test(g,delta,length)
                tests.append(dict(**base,model=k,ref=b,block=length,p=prob,adjusted=min(1.,2304*prob)))
    t=pd.DataFrame(tests)
    d=pd.DataFrame(stats)
    out(t,"r1650/tests.csv");out(d,"r1650/controls.csv")
    groups=[]
    for h,v in d.groupby("h"):
        r=v.query("age==0 & delay==0 & ref=='C'").iloc[0]
        passed=t[t.h==h].adjusted.le(.05).sum()
        assert passed<32 and v.mse.min()<.01
        groups.append(dict(h=int(h),n=int(r.n),skill=float(r.mse),passed=int(passed),status="REJECTED"))
    put("r1650/results.json",dict(n=len(a),tests=len(t),groups=groups))
    print(groups,t.p.min(),len(a))
def match():
    checks={}
    for name,other,index,items,nums in [("main","independent",keys,exact,fields),("tests","independent_tests",keys[1:]+["model","ref","block"],["n"],["p"])]:
        def load(k):return pd.read_csv("r1650/"+k+".csv").set_index(index).sort_index()
        a=load(name);b=load(other)
        assert a.index.equals(b.index) and a.index.is_unique and a[items].eq(b[items]).all().all()
        assert a[nums].notna().all().all() and b[nums].notna().all().all()
        gap=(a[nums]-b[nums]).abs().max()
        assert gap.max()<1e-8,gap
        checks[name]=dict(n=len(a),maxdiff=gap.to_dict())
    print(checks)
    put("r1650/pairs.json",checks)
if __name__=="__main__":run();match()
