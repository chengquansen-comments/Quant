"""An exact finite-sample enumeration for sums of exchangeable circular blocks.
The units are ordered block starts. A final incomplete block is not replicated as a full block.
"""
from exact1733 import Fraction,comb,combinations,islice,factorial,Path,pd,np,out
from functools import lru_cache
from itertools import product
from update import read
def inventory():
    a=pd.read_csv("audit1414-tests.csv")
    items=[]
    for (r,factor),g in a.groupby(["round","registered_size"]):
        draws=19999 if r<=837 else 1999999 if r==961 else 499999 if r<=1260 else 99999
        items.append([r,factor,len(g),draws])
    for n in (1521,1561,1610,1651,1680,1734):
        d=pd.read_csv(f"r{n}/confirmations.csv")
        items.extend([r["round"],r["adjustment"],r["n"],99999] for _,r in d.iterrows() if r["round"]!=1590)
    items.append([1742,8800,80,99999])
    s=pd.DataFrame(items,columns=["round","factor","tests","draws"]).astype(int)
    assert s.tests.sum()==1302 and s["round"].is_unique
    s["floor"]=s.factor/(s.draws+1)
    s["insufficient"]=s.floor>.05
    assert set(s[s.insufficient]["round"])=={1679,1742}
    assert read("r961/resolution.json")["draws"]==1999999
    out(s,"r1743/resolution.csv")
@lru_cache(None)
def compositions(n,k):
    total=comb(n+k-1,n-1)
    result=np.empty((total,n),dtype=np.int8)
    it=combinations(range(1,n+k),n-1)
    for i in range(0,total,20000):
        v=np.array(list(islice(it,20000)))
        result[i:i+len(v)]=np.diff(v,axis=1,prepend=0,append=n+k)-1
    factorials=np.array([factorial(i) for i in range(k+1)],dtype=np.int64)
    w=factorial(k)//factorials[result].prod(axis=1)
    assert np.all(result.sum(axis=1)==k) and int(w.sum())==n**k
    return result,w
def convolve(coef,L):
    n=len(coef)
    assert n in [6,7,12,15] and L in [1,2]
    blocks=[sum(coef[(start+j)%n] for j in range(L)) for start in range(n)]
    if n%L:
        assert n%L==1
        left,l=blocks,n//L
        right,r=coef,1
    else:
        left,l=blocks,n//L//2
        right,r=blocks,n//L-l
    a,wa=compositions(n,l);b,wb=compositions(n,r)
    scale=max(abs(float(c)) for c in left+right)
    assert scale>0
    u=a@np.array(left,dtype=float)/scale
    v=b@np.array(right,dtype=float)/scale
    order=np.argsort(v)
    w=np.r_[0,np.cumsum(wb[order])]
    cuts=np.searchsorted(v[order],-u,side="left")
    total=n**(l+r)
    assert total<np.iinfo(np.int64).max
    hits=int(wa@(w[-1]-w[cuts]))
    lo=np.searchsorted(v[order],-u-1e-11,side="left")
    hi=np.searchsorted(v[order],-u+1e-11,side="right")
    near=0
    for i in np.flatnonzero(hi>lo):
        for j in order[lo[i]:hi[i]]:
            exact=sum(int(q)*x for q,x in zip(a[i],left))+sum(int(q)*x for q,x in zip(b[j],right))
            hits+=(int(exact>=0)-int(u[i]+v[j]>=0))*int(wa[i])*int(wb[j])
            near+=1
    assert 0<=hits<=total
    if n==6:
        count=0
        for choices in product(range(n),repeat=l+r):
            count+=sum(blocks[i] for i in choices)>=0
        assert count==hits
    return hits,total,near
def scores(r):
    group,stamp,factor={1679:(["schedule"],"day",19800),1730:(["cut","wait"],"target",112),
                        1742:(["source","curve","wait","delay"],"publication",8800)}[r]
    x=pd.read_csv(f"r{r}/main.csv",dtype=str)
    tests=pd.read_csv(f"r{r}/tests.csv")
    records=[]
    for name,g in x.groupby(group):
        subset=tests
        for key,k in zip(group,name):subset=subset[subset[key].astype(str)==k]
        for (model,ref),v in subset.groupby(["model","ref"]):
            values=[]
            for year,a in g.groupby(g[stamp].str[:4],sort=True):
                delta=sum((Fraction(y)-Fraction(b))**2-(Fraction(y)-Fraction(f))**2 for y,b,f in zip(a.truth,a[ref],a[model]))
                values.append((delta,len(a)))
            mu=sum(z for z,n in values)/len(g)
            coeff=[z-2*mu*n for z,n in values]
            for t in v.itertuples():
                assert t.n==len(g)
                k,total,near=convolve(coeff,t.block)
                p=k/total
                records.append(dict(zip(group,name),model=model,ref=ref,block=t.block,years=len(coeff),near=near,
                    mass=k,total=total,p=p,adjusted=min(1.,factor*p),old=t.p,old_adjusted=t.adjusted))
    a=pd.DataFrame(records)
    assert len(a)==len(tests)
    if r==1730:
        b=pd.read_csv("r1732/mass.csv")
        a[["cut","wait"]]=a[["cut","wait"]].astype(int)
        check=a.merge(b,on=group+["model","ref","block"],validate="one_to_one")
        assert len(check)==56 and check.mass.eq(check["tail"]).all() and check.total.eq(check.ordered).all()
    out(a,f"r1744/check{r}.csv" if r==1730 else f"r1745/exact{r}.csv")
    return dict(round=r,items=len(a),min_p=a.p.min(),min_adj=a.adjusted.min(),passed=a.adjusted.le(.05).sum(),
                old_pass=a.old_adjusted.le(.05).sum(),close_pairs=a.near.sum())
def run():
    for n in range(1743,1747):Path("r"+str(n)).mkdir(exist_ok=True)
    inventory()
    d=pd.DataFrame([scores(r) for r in (1679,1730,1742)])
    out(d,"r1746/check.csv")
    print(d.to_string(index=False))
if __name__=="__main__":run()
