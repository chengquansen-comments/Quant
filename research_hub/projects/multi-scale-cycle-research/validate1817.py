"""US-BEIGE-GROWTH 1.1. Reconcile both labels at one economic endpoint."""
from validate1534 import test,pd,np,out
from update import put
from predict956 import nonoverlap
keys=["kind","mode"]
dates=["mature","n_train"]
vals=["signal","truth","carry","zero","U","S","C_model","Sx","Cx"]
def run():
    d=pd.read_csv("r1814/forecasts.csv.gz",parse_dates=["origin","mature"]).query("h==1").copy()
    d["year"]=d.origin.dt.year
    out(d[keys+["origin"]+dates+vals],"r1817/main.csv")
    q=d.pivot(index=["mode","origin","mature"],columns="kind",values="truth")
    assert not q.isna().any().any()
    rows=[];tests=[];groups=[]
    for kind,x in d.groupby("kind"):
        passed=0
        for mode,v in x.groupby("mode"):
            sep=nonoverlap(v.assign(end=v.mature+pd.Timedelta(days=1)))
            least=min(v.signal.gt(0).sum(),v.signal.lt(0).sum())
            i,j=np.where(v.mature.values[:,None]<v.origin.values[None,:])
            for k,b in [("Sx","S"),("Cx","C_model"),("Cx","U"),("Cx","carry"),("Cx","zero"),("Cx","Sx")]:
                info=dict(kind=kind,mode=mode,model=k,ref=b,n=len(v))
                r=dict(**info,independent=sep.sum(),least=least)
                for power,metric in [(1,"mae"),(2,"mse")]:
                    loss=(v[b]-v.truth).abs()**power
                    diff=loss-(v[k]-v.truth).abs()**power
                    vec=diff.to_numpy();idx=np.argmax(vec[i]+vec[j])
                    def gain(mask):return diff[mask].sum()/loss[mask].sum()
                    r[metric]=gain(v.year.notna())
                    r[metric+"_trim"]=gain(~np.isin(np.arange(len(v)),[i[idx],j[idx]]))
                    r[metric+"_split"]=gain(sep)
                    r[metric+"_recent"]=gain(v.year>=2017)
                    r[metric+"_pandemic"]=gain((v.year>2021)|(v.mature.dt.year<2020))
                rows.append(r)
                if b=="C_model" and mode=="national":main=r
                for L in [1,2]:
                    p=test(v,diff,L);adj=min(1.,144*p)
                    tests.append(dict(**info,block=L,p=p,adjusted=adj))
                    passed+=int(adj<=.05)
        assert x.groupby("mode").signal.apply(lambda s:s.lt(0).sum()).min()<12
        groups.append(dict(kind=kind,n=main["n"],skill=float(main["mse"]),passed=passed,status="BLOCKED"))
    out(pd.DataFrame(tests),"r1817/tests.csv");out(pd.DataFrame(rows),"r1817/controls.csv")
    put("r1817/results.json",dict(n=len(d),tests=len(tests),groups=groups))
    print(groups,len(d),len(tests),pd.DataFrame(tests).p.min())
def match():
    info={}
    for first,second,idx,eq,metrics in [("main","independent",keys+["origin"],dates,vals),("tests","independent_tests",keys+["model","ref","block"],["n"],["p"])]:
        def get(f):return pd.read_csv("r1817/"+f+".csv").set_index(idx).sort_index()
        a=get(first);b=get(second)
        assert a.index.is_unique and a.index.equals(b.index) and a[eq].eq(b[eq]).all().all()
        assert a[metrics].notna().all().all() and b[metrics].notna().all().all()
        gap=(a[metrics]-b[metrics]).abs().max()
        assert gap.max()<1e-8,gap
        info[first]=dict(n=len(a),maxdiff=gap.to_dict())
    put("r1817/pairs.json",info)
    print(info)
if __name__=="__main__":run();match()
