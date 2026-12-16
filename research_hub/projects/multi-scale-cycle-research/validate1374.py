"""PRE-RELEASE-CREDIT 1.1. Frozen visible inputs, alternate clocks, cumulative log changes and RMS."""
from turn422 import pd,np,out
from update import put
from math import ceil
fields=["asset","scenario","period","version","phase","origin","end","mature","last","n_train","truth","hold","U","S","C","Sx","Cx"]
pairs=[("Sx","S"),("Cx","C"),("Sx","U"),("Cx","U"),("Sx","hold"),("Cx","hold")]
def resample(x,b):
    n=len(x);rng=np.random.default_rng(20261216);total=0
    for j in range(0,99999,4096):
        ix=rng.integers(0,n,size=(min(4096,99999-j),ceil(n/b)))
        draws=(ix[:,:,None]+np.arange(b))%n
        total+=int((x[draws.reshape(len(ix),-1)[:,:n]].mean(axis=1)>=2*x.mean()).sum())
    return (1+total)/100000
def run():
    rows=[];tests=[];reports=[]
    for asset,h,name in [("SOXX_SPY",63,"risk"),("BTC_spot",365,"return")]:
        d=pd.read_csv("r1369/"+name+".csv.gz")
        d=d[(d.event=="US_CPI")&(d.asset==asset)&(d.h==h)&(d.scenario!="exact")].copy()
        rows.append(d[fields])
        a=d[d.scenario=="main"].sort_values("origin")
        m=pd.read_csv("r1370/metrics.csv")
        r=m[(m.event=="US_CPI")&(m.asset==asset)&(m.h==h)&(m.measure==name)].iloc[0]
        loss=a[["U","S","C","Sx","Cx","hold"]].sub(a.truth,axis=0).pow(2)
        assert len(a)==r.n and a.separate.sum()==r.independent and not r.pass_screen
        assert all(abs(r[k]-loss[k].mean())<1e-6 for k in loss.columns)
        ok=0
        for model,ref in pairs:
            x=(loss[ref]-loss[model]).to_numpy()
            for b in [3,12]:
                p=resample(x,b);adj=min(1.,p*3696)
                ok+=int(adj<=.05)
                tests.append(dict(asset=asset,model=model,ref=ref,block=b,n=len(a),p=p,adjusted=adj))
        reports.append(dict(asset=asset,h=h,measure=name,n=len(a),independent=int(r.independent),skill=float(r.C_gain),
                simple=float(r.S_gain),tests_ok=ok,status=str(r.outcome)))
    p=pd.concat(rows,ignore_index=True)
    out(p,"r1374/main.csv")
    out(pd.DataFrame(tests),"r1374/tests.csv")
    put("r1374/results.json",dict(n=len(p),tests=len(tests),groups=reports))
    print(len(p),reports)
def match():
    info={}
    for f,b,keys,exact,cols in [("main","independent",fields[:3],fields[3:10],fields[10:]),
                      ("tests","independent_tests",["asset","model","ref","block"],["n"],["p"])]:
        def read(name):
            d=pd.read_csv(f"r1374/{name}.csv").set_index(keys).sort_index()
            if f=="main":
                for k in ["origin","end","mature","last"]:d[k]=pd.to_datetime(d[k],utc=True,format="mixed")
            return d
        a=read(f);other=read(b)
        assert a.index.is_unique and a.index.equals(other.index)
        assert a[exact].eq(other[exact]).all().all(),a[exact].eq(other[exact]).sum()
        delta=(a[cols]-other[cols]).abs().max()
        assert delta.lt(1e-7).all(),delta
        info[f]=dict(n=len(a),maxdiff=delta.to_dict())
    put("r1374/pairs.json",info)
if __name__=="__main__":run();match()
