from signals21 import pd,np,Path,write
from itertools import combinations
def tails(values,L):
    n,w=values.shape
    draws=999999
    gen=np.random.default_rng(20261215)
    cols=(n+L-1)//L
    d=values-values.mean(axis=0)
    prefix=np.vstack([np.zeros(w),np.vstack([d,d[:L]]).cumsum(axis=0)])
    sums=prefix[L:L+n]-prefix[:n]
    last=n-L*(cols-1)
    tail=prefix[last:last+n]-prefix[:n]
    hits=np.zeros(w,dtype="int64")
    for k in range(0,draws,5000):
        z=gen.integers(0,n,size=(min(5000,draws-k),cols))
        values_sum=tail[z[:,-1]]
        for j in range(cols-1):values_sum+=sums[z[:,j]]
        hits+=(values_sum>=values.sum(axis=0)).sum(0)
    return (hits+1)/(draws+1)
def parts(z):
    cols=["prior","0820","0850","0920"]
    rows=[]
    gain=[]
    dates=[]
    h=int((z.index.year==2026).sum())
    for m in ["S","C"]:
        for x,y in combinations(cols,2):
            a=(z[m+x]-z.y)**2
            b=(z[m+y]-z.y)**2
            d=a-b
            gain.append(d.values)
            key=dict(model=m,start=x,stop=y)
            rows.append(dict(**key,n=len(z),improvement=d.sum()/a.sum(),**{"year"+str(yr):v.sum() for yr,v in d.groupby(z.index.year)}))
            prior=a.iloc[:-h]
            old=d.iloc[:-h].sum()/prior.sum()
            A=a.sum()-np.convolve(a,np.ones(h),"valid")
            delta=d.sum()-np.convolve(d,np.ones(h),"valid")
            g=delta/A
            assert abs(old-g[-1])<1e-12
            dates.append(dict(**key,removed=h,full=d.sum(),last=d.iloc[-h:].sum(),without_last=old,
                low=g.min(),high=g.max(),worst_start=z.index[g.argmin()].date(),best_start=z.index[g.argmax()].date()))
    a=pd.DataFrame(rows)
    for L in [28,84]:
        p=tails(np.array(gain).T,L)
        a[f"raw{L}"]=p
        a[f"se{L}"]=np.sqrt(p*(1-p)/999999)
        for j in [4,12,24]:a[f"p{L}x{j}"]=np.minimum(1,p*j)
    return a,pd.DataFrame(dates)
if __name__=="__main__":
    for n in [383,384]:Path(f"r{n}").mkdir(exist_ok=True)
    z=pd.read_csv(".local/r380.csv",index_col=0,parse_dates=[0])
    a,b=parts(z)
    write(a,"r383/family.csv")
    write(b,"r384/concentration.csv")
    print(a[["model","start","stop","improvement","p28x12","p84x4","p84x12","p84x24"]].round(5).to_string(index=False))
    print(b[b.start=="prior"].round(5).to_string(index=False))
