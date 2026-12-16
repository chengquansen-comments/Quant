"""EA-PIPELINE 1.1. Conditional and unrestricted vintage-based producer news regressions."""
from validate1534 import test,pd,np,out
from predict956 import nonoverlap
from update import put
ids=["h","delay","energy","origin"]
exact=["month","mature","n_train"]
nums=["news","truth","zero","U","inverse","S","C","Sx","Cx"]
pairs=[("Sx","S"),("Cx","C"),("Cx","zero"),("Cx","U"),("Cx","inverse"),("Cx","Sx"),("Sx","zero")]
def run():
    a=pd.read_csv("r1790/forecasts.csv.gz",parse_dates=["origin","mature"]).query("h<12")
    out(a[ids+exact+nums],"r1794/main.csv")
    checks=[];controls=[];results=[]
    for h,g in a.groupby("h"):
        adequate=True;total=0
        for (delay,energy),v in g.groupby(["delay","energy"]):
            sep=nonoverlap(v.assign(end=v.mature+pd.Timedelta(days=1)))
            i,j=np.where(v.mature.values[:,None]<v.origin.values[None,:])
            adequate &= sep.sum()>=20 and len(v)>=80 and v.year.nunique()>=8 and min(v.news.gt(0).sum(),v.news.lt(0).sum())>=15
            for model,ref in pairs:
                meta=dict(h=h,delay=delay,energy=energy,model=model,ref=ref,n=len(v))
                row=dict(**meta,independent=sep.sum())
                for p,label in [(1,"mae"),(2,"mse")]:
                    base=(v[ref]-v.truth).abs()**p
                    delta=base-(v[model]-v.truth).abs()**p
                    vec=delta.to_numpy();peak=np.argmax(vec[i]+vec[j])
                    def gain(mask):return delta[mask].sum()/base[mask].sum()
                    row[label]=gain(v.year.notna())
                    row[label+"_trim"]=gain(~np.isin(np.arange(len(v)),[i[peak],j[peak]]))
                    row[label+"_shock"]=gain(~v.year.between(2022,2023))
                    row[label+"_sep"]=gain(sep)
                    row[label+"_a"]=v.month.iloc[i[peak]]
                    row[label+"_b"]=v.month.iloc[j[peak]]
                if delay==energy==0 and ref=="C":main=row
                controls.append(row)
                for L in [1,2]:
                    prob=test(v,delta,L)
                    adj=min(1.,280*prob)
                    total+=int(adj<=.05)
                    checks.append(dict(**meta,block=L,p=prob,adjusted=adj))
        assert total<56
        results.append(dict(h=int(h),n=main["n"],skill=float(main["mse"]),passed=total,status="REJECTED" if adequate else "BLOCKED"))
    d=pd.DataFrame(checks)
    out(d,"r1794/tests.csv");out(pd.DataFrame(controls),"r1794/controls.csv")
    put("r1794/results.json",dict(n=len(a),tests=len(d),groups=results))
    print(results,len(a),len(d))
def match():
    info={}
    for name,other,index,eq,values in [("main","independent",ids,exact,nums),("tests","independent_tests",ids[:3]+["model","ref","block"],["n"],["p"])]:
        def get(k):return pd.read_csv("r1794/"+k+".csv").set_index(index).sort_index()
        a=get(name);b=get(other)
        assert a.index.equals(b.index) and a.index.is_unique and a[eq].eq(b[eq]).all().all()
        assert a[values].notna().all().all() and b[values].notna().all().all()
        gap=(a[values]-b[values]).abs().max()
        assert gap.max()<1e-8,gap
        info[name]=dict(n=len(a),maxdiff=gap.to_dict())
    put("r1794/pairs.json",info)
    print(info)
if __name__=="__main__":run();match()
