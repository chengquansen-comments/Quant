"""POLICY-REAL-RATE-AUDIT 1.0. Retain the original loss and support rules."""
from turn422 import pd,np,out
from update import put
from math import ceil
idx=["h","sample","form","meeting"]
cols=idx+["origin","mature","last","n_train","y","hold","U","S","C","Sx","Cx"]
def test(x,l):
    n=len(x)
    nblocks=ceil(n/l)
    seed=np.random.default_rng(20261216)
    hits=0
    for i in range(0,99999,5000):
        r=seed.integers(0,n,size=(min(5000,99999-i),nblocks))
        j=(r[:,:,None]+np.arange(l))%n
        hits+=int((x[j.reshape(len(r),-1)[:,:n]].mean(axis=1)>=2*x.mean()).sum())
    return (1+hits)/100000
def run():
    d=pd.read_csv("r1462/paths.csv.gz")
    p=d[d.h.isin([3,6])&d.offset.eq(0)&d.target.eq("M")].copy()
    out(p[cols],"r1479/main.csv")
    p["zero"]=0.
    m=pd.read_csv("r1463/metrics.csv").query("target=='M' & offset==0")
    rows=[];stats=[];groups=[]
    for h,v in p.groupby("h"):
        passed=0
        for (sample,form),g in v.groupby(["sample","form"]):
            g=g.sort_values("origin")
            e=g[["U","hold","zero","S","C","Sx","Cx"]].sub(g.y,axis=0).abs()
            for b in ["S","C"]:
                x=b+"x"
                for ref in [b,"U","hold","zero"]:
                    gap=(e[ref]**2-e[x]**2)
                    winner=e[x].lt(e[ref])
                    stats.append(dict(h=h,sample=sample,form=form,model=x,ref=ref,n=len(g),wins=winner.sum(),losses=e[x].gt(e[ref]).sum(),
                        improvement=gap.sum()/e[ref].pow(2).sum(),absolute=1-e[x].mean()/e[ref].mean(),
                        median=1-e[x].median()/e[ref].median() if e[ref].median()>0 else np.nan))
                    if sample!="all" or form!="real":continue
                    for length in [4,8]:
                        val=test(gap.to_numpy(),length)
                        adj=min(1.,val*896);passed+=int(adj<=.05)
                        rows.append(dict(h=h,model=x,ref=ref,block=length,n=len(g),p=val,adjusted=adj))
        q=m[m.h==h]
        assert len(q)==4
        v=q[(q["sample"]=="all")&(q.form=="real")].iloc[0]
        s=q[(q["sample"]=="published")&(q.form=="real")].iloc[0]
        assert s.n<60 and s.full_span<20 and not q.pass_screen.any()
        groups.append(dict(h=int(h),n=int(v.n),published=int(s.n),independent=int(s.full_span),skill=float(v.C_gain),passed=passed,status="BLOCKED"))
    out(pd.DataFrame(stats),"r1479/losses.csv")
    out(pd.DataFrame(rows),"r1479/tests.csv")
    put("r1479/results.json",dict(n=len(p),groups=groups,tests=len(rows)))
    print(len(p),groups)
def match():
    summary={}
    for name,other,key,exact,vals in [("main","independent",idx,cols[4:8],cols[8:]),("tests","independent_tests",["h","model","ref","block"],["n"],["p"])]:
        def read(k):return pd.read_csv(f"r1479/{k}.csv").set_index(key).sort_index()
        a=read(name);b=read(other)
        assert a.index.equals(b.index) and a.index.is_unique
        assert a[exact].eq(b[exact]).all().all()
        gap=(a[vals]-b[vals]).abs().max()
        assert gap.max()<1e-8,gap
        summary[name]=dict(n=len(a),maxdiff=gap.to_dict())
    put("r1479/pairs.json",summary)
if __name__=="__main__":run();match()
