"""EA-MONEY-CREDIT 1.2. Annual blocks by the month when the outcome first became public."""
from validate1534 import pd,np,out,test
from update import put
from eurofx1510 import nonoverlap
cols=["source","target","h"]
dates=["month","mature","n_train"]
nums=["truth","zero","U","carry","S","C","Sx","Cx"]
def run():
    a=pd.read_csv("r1691/forecasts.csv.gz",parse_dates=["day","mature"]).query("(source=='HH' & target=='NFC') | (source=='M1' & target=='HH')").copy()
    a["year"]=a.mature.dt.year
    out(a[cols+["day"]+dates+nums],"r1694/main.csv")
    history=[];checks=[];results=[]
    for key,g in a.groupby(cols):
        meta=dict(zip(cols,key),n=len(g))
        sep=nonoverlap(g.assign(origin=g.day,end=g.mature+pd.Timedelta(days=1)))
        i,j=np.where(g.mature.values[:,None]<g.day.values[None,:])
        passed=0
        for m,r in [("Sx","S"),("Cx","C"),("Cx","zero"),("Cx","U"),("Cx","carry")]:
            item=dict(**meta,model=m,ref=r)
            for power,label in [(1,"mae"),(2,"mse")]:
                base=(g[r]-g.truth).abs()**power
                diff=base-(g[m]-g.truth).abs()**power
                vec=diff.to_numpy()
                pick=np.argmax(vec[i]+vec[j])
                keep=~np.isin(np.arange(len(g)),[i[pick],j[pick]])
                item[label]=diff.sum()/base.sum()
                item[label+"_equal"]=diff.groupby(g.month).mean().sum()/base.groupby(g.month).mean().sum()
                item[label+"_trim"]=diff[keep].sum()/base[keep].sum()
                item[label+"_sep"]=diff[sep].sum()/base[sep].sum()
            history.append(item)
            if r=="C":skill=item["mse"]
            if r=="carry":carry=item["mse"]
            for length in [1,2]:
                p=test(g,diff,length)
                adj=min(1.,480*p)
                passed+=int(adj<=.05)
                checks.append(dict(**meta,model=m,ref=r,block=length,p=p,adjusted=adj))
        assert passed<10
        results.append(dict(**meta,independent=int(sep.sum()),skill=float(skill),vs_carry=float(carry),passed=passed,
           status="BLOCKED" if sep.sum()<20 else "REJECTED"))
    out(pd.DataFrame(history),"r1694/controls.csv")
    out(pd.DataFrame(checks),"r1694/tests.csv")
    put("r1694/results.json",dict(n=len(a),tests=len(checks),groups=results))
    print(pd.DataFrame(results).round(4).to_string(index=False))
def match():
    info={}
    for first,other,index,exact,metrics in [("../r1689/panel","independent_inputs",["period","axis"],["day"],["current","prior"]),
            ("main","independent",cols+["day"],dates,nums),("tests","independent_tests",cols+["model","ref","block"],["n"],["p"])]:
        def get(k):return pd.read_csv("r1694/"+k+".csv").set_index(index).sort_index()
        a=get(first);b=get(other)
        assert a.index.is_unique and a.index.equals(b.index) and a[exact].eq(b[exact]).all().all()
        assert a[metrics].notna().all().all() and b[metrics].notna().all().all()
        diff=(a[metrics]-b[metrics]).abs().max()
        assert diff.max()<1e-8,diff
        info[first if first in ["main","tests"] else "raw"]=dict(n=len(a),maxdiff=diff.to_dict())
    put("r1694/pairs.json",info)
    print(info)
if __name__=="__main__":run();match()
