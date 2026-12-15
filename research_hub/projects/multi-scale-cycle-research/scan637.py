"""Check stale data, short replies and files with more history than requested."""
from get637 import base,pd
from collections import Counter
import hashlib
def scan():
    records=[]
    for file in sorted(base.glob("20*.csv")):
        s,k=file.stem.split("-")
        t=pd.Period(s,freq="Q")
        d=pd.read_csv(file,index_col=0,parse_dates=[0])
        assert list(d)==[k+"_"+str(t.end_time.date()).replace("-","")]
        a=d.iloc[:,0].dropna()
        assert a.index.is_monotonic_increasing and a.index.is_unique
        if a.empty:
            records.append(dict(q=t,item=k,status="empty",n=0));continue
        i=a.index.to_period("Q")
        assert (i<t).all()
        records.append(dict(q=t,item=k,n=len(a),requested=t-8,first=i.min(),last=i.max(),within=int((i>=t-8).sum()),
                 status="stale" if (t-i.max()).n>2 else "extra" if i.min()<t-8 else "standard"))
    return pd.DataFrame(records)
if __name__=="__main__":
    a=scan()
    print(a.groupby(["item","status"]).agg(n=("q","size"),first=("q","min"),last=("q","max")).to_string())
