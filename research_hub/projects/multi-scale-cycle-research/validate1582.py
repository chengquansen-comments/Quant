"""ECB-SPF-DIRECT 1.1. Year blocks for the three predeclared views of the far horizon."""
from validate1534 import pd,np,out,test
from update import put
from eurofx1510 import nonoverlap
ids=["period","measure"]
exact=["origin","end","n_train"]
names=["truth","agg","median","recent","hold","S","C","Sx","Cx"]
pairs=[("agg","hold"),("agg","median"),("agg","recent"),("median","hold"),("Sx","S"),("Sx","hold"),("Cx","C"),("Cx","hold")]
def run():
    a=pd.read_csv("r1579/paths.csv.gz",parse_dates=["origin","end"]).query("clock=='fast' & delay==0 & tenor==3").copy()
    a["year"]=a.end.dt.year
    out(a[ids+exact+names],"r1582/main.csv")
    comp=[];tests=[];reports=[]
    for k,z in a.groupby("measure"):
        sep=nonoverlap(z)
        count=0
        for model,ref in pairs:
            check=dict(measure=k,model=model,ref=ref,n=len(z))
            for p,key in [(1,"mae"),(2,"mse")]:
                loss=(z[ref]-z.truth).abs()**p
                diff=loss-(z[model]-z.truth).abs()**p
                check[key]=diff.sum()/loss.sum()
                check[key+"_sep"]=diff[sep].sum()/loss[sep].sum()
            comp.append(check)
            for length in (1,2):
                prob=test(z,diff,length)
                adj=min(1.,prob*768)
                count+=int(adj<=.05)
                tests.append(dict(measure=k,model=model,ref=ref,n=len(z),block=length,p=prob,adjusted=adj))
            if model=="agg" and ref=="hold":skill=check["mse"]
        assert sep.sum()<20
        reports.append(dict(measure=k,n=len(z),passed=count,independent=int(sep.sum()),skill=float(skill),
                            role="diagnostic" if k=="fixed" else "quarter",status="BLOCKED"))
    out(pd.DataFrame(comp),"r1582/controls.csv")
    out(pd.DataFrame(tests),"r1582/tests.csv")
    put("r1582/results.json",dict(n=len(a),tests=len(tests),groups=reports))
    print(reports)
def match():
    info={}
    for first,second,index,keys,values in [("main","independent",ids,exact,names),("tests","independent_tests",["measure","model","ref","block"],["n"],["p"])]:
        def get(k):return pd.read_csv("r1582/"+k+".csv").set_index(index).sort_index()
        x=get(first);y=get(second)
        assert x.index.equals(y.index) and x.index.is_unique and x[keys].eq(y[keys]).all().all()
        gap=(x[values]-y[values]).abs().max()
        print(gap)
        assert gap.max()<1.e-8
        info[first]=dict(n=len(x),maxdiff=gap.to_dict())
    put("r1582/pairs.json",info)
if __name__=="__main__":run();match()
