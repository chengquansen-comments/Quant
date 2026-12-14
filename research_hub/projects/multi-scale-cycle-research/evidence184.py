from update import read,Path
from signals21 import pd,np,write
from validate30 import paired
import math

def raw_p(obj,keys=()):
    if isinstance(obj,dict):
        for k,v in obj.items():
            if k=="p":
                assert isinstance(v,(int,float)) and 0<=v<=1
                yield "/".join(keys) or "main",float(v)
            else:
                yield from raw_p(v,keys+(k,))
def family():
    files=sorted({r["path"] for r in read("ledger.json") if r["stage"]=="L2" and int(r["path"].split("/")[0][1:])<=181})
    rows=[]
    for path in files:
        for key,p in raw_p(read(path)):
            rows.append(dict(path=path,comparison=key,p=p))
    a=pd.DataFrame(rows).sort_values(["p","path","comparison"],kind="stable")
    a["bonferroni"]=(a.p*len(a)).clip(upper=1.)
    a["holm"]=(a.p*np.arange(len(a),0,-1)).cummax().clip(upper=1.)
    write(a,"r182/p_values.csv")
    print("reported",len(files),len(a),"adjusted <=5%",int(a.bonferroni.le(.05).sum()),int(a.holm.le(.05).sum()))
    return len(a)
def comparisons():
    for n in (30,33,102,126,160):
        result=read(f"r{n}/results.json")
        if n in (30,33,160):
            for key,r in result.items():
                assert not r["failed"]
                for model,a,b in [("C","C","X"),("HAR","HAR","Hplus")]:
                    if n==33:
                        a,b=(b,"full" if model=="C" else "Hfull")
                    ref=r[model+"_test"] if n==30 else r["tests"][model]
                    yield n,key,model,a,b,ref.get("bootstrap",ref),8
        else:
            for k in (("B","Down") if n==102 else ("S","C")):
                yield n,"SOXS",k,k,("DG" if k=="Down" else k+"G"),result["tests"][k]["bootstrap"],(4 if n==102 else 16)
def ci(x,n):
    t=1.959963984540054
    center=(x+.5*t**2)/(n+t**2)
    width=t*math.sqrt(x*(1-x/n)+t**2/4)/(n+t**2)
    return max(0,center-width),min(1,center+width)
def boot(a,b,h):
    n=len(a)
    k,r=divmod(n,h)
    def prep(v):
        return np.r_[0.,np.cumsum(np.r_[v,v[:h]])]
    ca,cb=prep(a),prep(b)
    def sample(c,i):
        p=i[:,:k]
        v=(c[p+h]-c[p]).sum(axis=1)
        if r:
            v+=c[i[:,-1]+r]-c[i[:,-1]]
        return v/n
    rng=np.random.default_rng(1832026)
    ma,mb=[],[]
    N=199999
    for start in range(0,N,2048):
        idx=rng.integers(n,size=(min(N-start,2048),k+int(r>0)))
        ma.append(sample(ca,idx))
        mb.append(sample(cb,idx))
    ma,mb=np.concatenate(ma),np.concatenate(mb)
    lo,hi=np.quantile(1-mb/ma,[.025,.975])
    result=dict(skill=1-b.mean()/a.mean(),low=lo,high=hi)
    for label,w in [("zero",1.),("one",.99)]:
        hits=int((w*ma-mb>=2*(w*a.mean()-b.mean())).sum())
        lower,upper=ci(hits,N)
        result.update({label+"_hits":hits,label+"_p":(hits+1)/(N+1),label+"_mc_low":lower,label+"_mc_high":upper})
    return result
def assess(m):
    rows=[]
    for n,k,base,a,b,ref,mult in comparisons():
        suffix="" if k=="SOXS" else "-"+k
        z=pd.read_csv(f".local/r{n}{suffix}.csv",index_col=0)
        left=(z.y-z[a]).values**2
        right=(z.y-z[b]).values**2
        p=paired(pd.Series(left,index=pd.to_datetime(z.index)),pd.Series(right,index=pd.to_datetime(z.index)))
        for h in [28,84]:
            orig=ref[str(h)]
            assert orig["p"]==p[str(h)]["p"] and abs(orig["delta"]-(left-right).mean())<1e-10
            row=boot(left,right,h)
            for label in ("zero","one"):
                row[label+"_family"]=min(1,row[label+"_p"]*mult)
                row[label+"_all"]=min(1,row[label+"_p"]*m)
            rows.append(dict(round=n,asset=k,base=base,block=h,n=len(z),original_p=orig["p"],family=mult,m=m,**row))
    z=pd.DataFrame(rows)
    write(z,"r183/simulation.csv")
    summary=z.groupby(["round","asset"]).agg(min_effect=("skill","min"),min_low=("low","min"),max_high=("high","max"),
        max_zero_family=("zero_family","max"),max_zero_all=("zero_all","max"),max_one_family=("one_family","max"),max_one_all=("one_all","max"))
    write(summary.reset_index(),"r184/margins.csv")
    print(summary.to_string())
if __name__=="__main__":
    for n in (182,183,184):
        Path(f"r{n}").mkdir(exist_ok=True)
    assess(family())
