from fractions import Fraction
import math
from update import read
from signals21 import write,Path,np,pd
def bound(values,L,bins=4096):
    d=[Fraction.from_float(float(x)) for x in values]
    n=len(d)
    assert n%L==0
    k=n//L
    assert n**k<=np.iinfo(np.uint64).max
    v=[sum((d+d)[i:i+L]) for i in range(n)]
    lo,hi=min(v),max(v)
    if lo==hi:return (int(k*lo>=2*sum(d)),)*2+(1,bins)
    scale=Fraction(bins)/(hi-lo)
    boundary=math.ceil((2*sum(d)-k*lo)*scale)
    def count(fn):
        ids=[fn((x-lo)*scale) for x in v]
        a=np.array([1],dtype=np.uint64)
        for j in range(k):
            b=np.zeros(len(a)+bins,dtype=np.uint64)
            for idx in ids:b[idx:idx+len(a)]+=a
            assert int(b.sum())==n**(j+1)
            a=b
        return int(a[max(0,boundary):].sum())
    left,right=count(math.floor),count(math.ceil)
    assert 0<=left<=right<=n**k
    return left,right,n**k,bins
def analyze():
    rows=[]
    allrows=[]
    for n,correction in [(295,24),(301,48)]:
        for key,x in read(f"r{n}/results.json").items():
            z=pd.read_csv(f".local/r{n}-{key}.csv",float_precision="round_trip")
            a=z[z.scheduled.eq(1)]
            assert len(a)==36
            for name,v in x["tests"].items():
                m,s=name.split("_")
                L=int(s)
                d=((a[m]-a.y)**2-(a[m+"x"]-a.y)**2).values
                assert abs(1-(a[m+"x"]-a.y).pow(2).sum()/(a[m]-a.y).pow(2).sum()-x["tests"][m+"_3"]["skill"])<1e-12
                pair=dict(ref=n,asset_window=key,model=m,L=L,original=v["raw"],adjusted=v["adjusted"])
                if L>6:
                    allrows.append(dict(**pair,adj72=min(1,72*v["raw"])))
                    continue
                j,h,den,bins=bound(d,L)
                if j/den*correction<=.05<h/den*correction:j,h,den,bins=bound(d,L,65536)
                rows.append(dict(**pair,lower_count=j,upper_count=h,total=den,bins=bins,
                    low=j/den,high=h/den,low_adj=min(1,correction*j/den),high_adj=min(1,correction*h/den),
                    adj36_low=min(1,36*j/den),adj36_high=min(1,36*h/den),
                    adj72_low=min(1,72*j/den),adj72_high=min(1,72*h/den)))
    return pd.DataFrame(rows),pd.DataFrame(allrows)
if __name__=="__main__":
    for n in (302,303):Path(f"r{n}").mkdir(exist_ok=True)
    a,b=analyze()
    assert len(a)==len(b)==36
    write(a,"r302/bounds.csv")
    write(b,"r303/all_rows.csv")
    summary=[]
    for k,g in a.groupby("asset_window"):
        w=b[b.asset_window==k]
        summary.append(dict(asset_window=k,original_max=max(w.adjusted.max(),g.adjusted.max()),
            max_event_adj_low=g.low_adj.max(),max_event_adj_high=g.high_adj.max(),
            max_event36=g.adj36_high.max(),max_event72=g.adj72_high.max(),
            max_all72=w.adj72.max(),resample_step_72=72/20000))
    c=pd.DataFrame(summary)
    write(c,"r303/combined.csv")
    print(c.to_string(index=False))
    print(a[(a.asset_window=="SOXS-am")&(a.model=="C")][["L","low_adj","high_adj"]])
