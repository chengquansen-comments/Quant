from implied221 import pd,np,Path,write,score
from collections import Counter
import heapq

def partition(z):
    heap=[]
    result=[]
    depth=0
    for start,end in z.end.items():
        assert start<end
        if heap and heap[0][0]<=start:
            old,i=heapq.heappop(heap)
        else:
            i=len(result)
            result.append([])
        result[i].append(start)
        heapq.heappush(heap,(end,i))
        depth=max(depth,int(((z.index<=start)&(z.end>start)).sum()))
    assert depth==len(result) and Counter(v for row in result for v in row)==Counter(z.index)
    for dates in result:
        assert (z.end.loc[dates].values[:-1]<=np.asarray(dates[1:],dtype="datetime64[ns]")).all()
    return result
def previous(z,n):
    groups=[]
    for j in range(n):
        lim=pd.Timestamp.min
        a=[]
        for t,d in z.end.iloc[j:].items():
            if t>=lim:
                lim=d
                a.append(t)
        groups.append(set(a))
    return groups
def compare(label,k,z):
    old=previous(z,4 if label=="R191" else 30)
    new=partition(z)
    count=dict(experiment=label,asset=k,n=len(z),old_union=len(set.union(*old)),old_intersection=len(set.intersection(*old)),
        old_min=min(map(len,old)),old_max=max(map(len,old)),groups=len(new),min_size=min(map(len,new)),max_size=max(map(len,new)))
    rows=[]
    for i,v in enumerate(new):
        g=z.loc[v]
        for b in (["S","C"] if label=="R191" else ["S"]):
            for metric in (["MAE","MSE"] if label=="R191" else ["MSE","QLIKE"]):
                if label=="R191":
                    def loss(m):
                        return (g.y-g[m]).abs().pow(1 if metric=="MAE" else 2)
                    x,y=loss(b),loss(b+"plus")
                else:
                    def loss(m):
                        return (np.log(g.target)-g["log_"+m]).pow(2) if metric=="MSE" else score(g.target,g[m])
                    x,y=loss("iv"),loss("Splus")
                peak=(x-y).idxmax()
                rows.append(dict(experiment=label,asset=k,model=b,metric=metric,group=i,n=len(v),gain=1-y.sum()/x.sum(),
                    omit_one=1-y.drop(peak).sum()/x.drop(peak).sum() if len(v)>1 else None))
    return count,rows
if __name__=="__main__":
    for name in ("r227","r228"):
        Path(name).mkdir(exist_ok=True)
    cases=[("R191","BTCUSDT","r191-BTCUSDT"),("R191","ETHUSDT","r191-ETHUSDT"),("R222","BTCUSDT","r222")]
    audits=[]
    details=[]
    for k,asset,path in cases:
        z=pd.read_csv(".local/"+path+".csv",index_col=0,parse_dates=[0,"end"])
        a,b=compare(k,asset,z)
        audits.append(a)
        details+=b
    d=pd.DataFrame(details)
    s=d.groupby(["experiment","asset","model","metric"]).agg(groups=("n","size"),positive=("gain",lambda v:v.gt(0).sum()),
        after=("omit_one",lambda v:v.gt(0).sum()),minimum=("gain","min"),maximum=("gain","max")).reset_index()
    print(pd.DataFrame(audits).to_string(index=False))
    print(s.to_string(index=False))
    write(pd.DataFrame(audits),"r227/coverage.csv")
    write(d,"r228/groups.csv")
    write(s,"r228/summary.csv")
