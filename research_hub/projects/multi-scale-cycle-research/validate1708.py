"""EA-QUANTITY-RESTATE 1.0. Test prior-month restatements only, conditional on preceding money news."""
from validate1534 import pd,np,out,test
from update import put
from predict956 import nonoverlap
from matrix1671 import day
ids=["h","delay","origin"]
exact=["mature","n_train"]
nums=["rev1","rev3","truth","zero","U","carry","S","C","Sr","Cr"]
def run():
    a=pd.read_csv("r1703/predictions.csv.gz",parse_dates=["origin","mature"]).query("target=='M' & h>=180").copy()
    a.rename(columns={"restated_M1":"rev1","restated_M3":"rev3","mean":"U"},inplace=True)
    out(a[ids+exact+nums],"r1708/main.csv")
    a["year"]=a.mature.dt.year
    checks=[];rows=[];groups=[]
    for h,v in a.groupby("h"):
        passed=0;enough=True
        for delay,g in v.groupby("delay"):
            low=min(min(g[k].gt(0).sum(),g[k].lt(0).sum()) for k in ["rev1","rev3"])
            sep=nonoverlap(g.assign(end=g.mature+day))
            enough &= len(g)>=60 and g.origin.dt.year.nunique()>=10 and sep.sum()>=20 and low>=12
            i,j=np.where(g.mature.values[:,None]<g.origin.values[None,:])
            for k,b in [("Sr","S"),("Cr","C"),("Cr","U"),("Cr","zero"),("Cr","carry")]:
                item=dict(h=h,delay=delay,model=k,ref=b,n=len(g),least=low,independent=sep.sum())
                for p,name in [(1,"mae"),(2,"mse")]:
                    loss=(g[b]-g.truth).abs()**p
                    diff=loss-(g[k]-g.truth).abs()**p
                    vec=diff.to_numpy();idx=np.argmax(vec[i]+vec[j])
                    keep=~np.isin(np.arange(len(g)),[i[idx],j[idx]])
                    item[name]=diff.sum()/loss.sum()
                    item[name+"_trim"]=diff[keep].sum()/loss[keep].sum()
                    item[name+"_split"]=diff[sep].sum()/loss[sep].sum()
                if delay==0 and b=="C":main=item
                rows.append(item)
                for L in (1,2):
                    prob=test(g,diff,L)
                    adj=min(1.,1200*prob)
                    passed+=int(adj<=.05)
                    checks.append(dict(h=h,delay=delay,model=k,ref=b,block=L,n=len(g),p=prob,adjusted=adj))
        assert passed<20
        groups.append(dict(h=int(h),n=main["n"],independent=int(main["independent"]),skill=float(main["mse"]),
                           passed=passed,status="REJECTED" if enough else "BLOCKED"))
    out(pd.DataFrame(checks),"r1708/tests.csv")
    out(pd.DataFrame(rows),"r1708/controls.csv")
    put("r1708/results.json",dict(n=len(a),tests=len(checks),groups=groups))
    print(groups,len(a),len(checks),pd.DataFrame(checks).p.min())
def match():
    info={}
    for name,other,index,eq,values in [("main","independent",ids,exact,nums),("tests","independent_tests",["h","delay","model","ref","block"],["n"],["p"])]:
        def fetch(k):return pd.read_csv("r1708/"+k+".csv").set_index(index).sort_index()
        a=fetch(name);b=fetch(other)
        assert a.index.is_unique and a.index.equals(b.index) and a[eq].eq(b[eq]).all().all()
        assert a[values].notna().all().all() and b[values].notna().all().all()
        diff=(a[values]-b[values]).abs().max()
        assert diff.max()<1.e-8,diff
        info[name]=dict(n=len(a),maxdiff=diff.to_dict())
    put("r1708/pairs.json",info)
    print(info)
if __name__=="__main__":run();match()
