"""EA-BOOTSTRAP-EXACT 1.0. Deterministic probability mass of the frozen circular year bootstrap."""
from itertools import combinations,islice
from math import factorial,comb
from fractions import Fraction
from pathlib import Path
from turn422 import pd,np,out
fields=["cut","wait","model","ref","block"]
def values(group,report):
    year=group.target.str[:4]
    assert year.nunique()==12 and year.is_monotonic_increasing
    a=[]
    for _,g in group.groupby(year,sort=True):
        v=sum((Fraction(b)-Fraction(y))**2-(Fraction(m)-Fraction(y))**2
          for b,m,y in zip(g[report.ref],g[report.model],g.truth))
        a.append((v,len(g)))
    mu=sum(v for v,_ in a)/len(group)
    base=[v-2*mu*n for v,n in a]
    return [sum(base[(i+j)%12] for j in range(report.block)) for i in range(12)]
def ordered(u):
    # Directly enumerate all 12^6 ordered samples, separately from the multinomial count.
    sums=(u[:,None,:]+u[None,:,:]).reshape(144,-1)
    three=(sums[:,None,:]+u[None,:,:]).reshape(1728,-1)
    pos=np.zeros(u.shape[1],dtype=np.int64)
    for start in range(0,len(three),24):
        score=three[start:start+24,None,:]+three[None,:,:]
        assert np.abs(score).min()>1e-11
        pos+=(score>=0).sum(axis=(0,1))
    return pos
def mass(w,block):
    size=12//block
    fact=np.array([factorial(i) for i in range(size+1)],dtype=np.int64)
    coeff=np.array(w,dtype=float).T
    scale=np.abs(coeff).max(axis=0)
    assert (scale>0).all()
    u=coeff/scale
    patterns=combinations(range(1,size+12),11)
    tail=np.zeros(len(w),dtype=np.int64)
    near=np.zeros(len(w),dtype=np.int64)
    total=0;count=0
    while True:
        batch=list(islice(patterns,24000))
        if not batch:break
        count+=len(batch)
        k=np.diff(np.array(batch),axis=1,prepend=0,append=size+12)-1
        assert np.all(k.sum(axis=1)==size)
        mult=fact[size]//fact[k].prod(axis=1)
        total+=int(mult.sum())
        dot=k.astype(float)@u
        flag=dot>=0
        for i,j in zip(*np.where(np.abs(dot)<1e-11)):
            near[j]+=1
            flag[i,j]=sum(int(n)*d for n,d in zip(k[i],w[j]))>=0
        tail+=mult@flag.astype(np.int64)
    assert total==12**size and count==comb(size+11,11)
    if block==2:assert np.array_equal(tail,ordered(u))
    return tail,near,total,count
def run():
    for n in range(1731,1734):Path("r"+str(n)).mkdir(exist_ok=True)
    a=pd.read_csv("r1730/main.csv",dtype=str)
    q=pd.read_csv("r1730/tests.csv")
    years=[];rows=[]
    for block,z in q.groupby("block"):
        coeff=[]
        for r in z.itertuples():
            g=a[(a.cut==str(r.cut))&(a.wait==str(r.wait))]
            assert len(g)==r.n
            v=values(g,r)
            coeff.append(v)
            for i,value in enumerate(v):
                years.append(dict(cut=r.cut,wait=r.wait,model=r.model,ref=r.ref,block=block,start=2015+i,centered=float(value)))
        tails,boundary,den,n=mass(coeff,block)
        for r,k,near in zip(z.itertuples(),tails,boundary):
            prob=int(k)/den
            adj=min(1.,112*prob)
            rows.append(dict(cut=r.cut,wait=r.wait,model=r.model,ref=r.ref,block=block,counts=n,ordered=den,
                 near=near,tail=k,prob=prob,exact=adj,simulated=r.adjusted,raw=r.p,changed=(r.adjusted<=.05)!=(adj<=.05)))
    d=pd.DataFrame(rows)
    out(pd.DataFrame(years),"r1731/blocks.csv")
    out(d,"r1732/mass.csv")
    checks=d.groupby(["cut","wait"]).agg(n=("raw","size"),pass_initial=("simulated",lambda x:(x<=.05).sum()),
                pass_exact=("exact",lambda x:(x<=.05).sum()),changed=("changed","sum")).reset_index()
    out(checks,"r1733/diagnostics.csv")
    print(checks.to_string(index=False))
    print(d[(d.exact<.15)|(d.simulated<.15)].round(7).to_string(index=False))
if __name__=="__main__":run()
