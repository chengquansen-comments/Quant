"""Support in public units. No price or forecast outcomes."""
from timing1824 import originals,pd,np,out
from decimal import Decimal,ROUND_HALF_UP
def public(v):
    return float(Decimal(str(v)).quantize(Decimal(".01"),rounding=ROUND_HALF_UP))
def signals():
    q=originals()
    q=q[q.parts].copy()
    q["net"]=q[["work","orders","demand"]].map(public).sum(axis=1).round(2)
    q["headline"]=q.total.map(public)
    q["strict"]=q.dual&~q.clock_dispute
    q["offset"]=q.net+q.production.map(public)-q.headline
    return q
def run():
    q=signals();rows=[]
    out(q[["period","day","net","headline","strict","precise","offset"]],"r1827/values.csv")
    for label,v in [("all",q),("strict",q[q.strict]),("precise",q[q.precise])]+list(q.groupby(q.day.dt.year//5*5)):
        for k in ["net","headline"]:
            s=v[k]
            prev=s.shift()
            continuity=pd.Series(v.index-1,index=v.index).eq(pd.Series(v.index,index=v.index).shift())
            entry=~continuity|np.sign(s).ne(np.sign(prev))
            rows.append(dict(group=label,series=k,n=len(s),positive=(s>0).sum(),negative=(s<0).sum(),
              zero=(s==0).sum(),pos_runs=((s>0)&entry).sum(),neg_runs=((s<0)&entry).sum(),
              extreme=str(s.abs().idxmax()),peak_share=s.abs().max()**2/(s**2).sum(),
              top_two=(s**2).nlargest(2).sum()/(s**2).sum()))
    out(pd.DataFrame(rows),"r1827/support.csv")
    print(pd.DataFrame(rows).round(3).to_string(index=False))
if __name__=="__main__":run()
