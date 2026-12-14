"""Transcribe last 48 monthly EBP rows from each r20/sources.csv HTML table
as last,month,value in .local/ebp.csv. Dates YYYY-MM. No replay as first prints."""
import pandas as pd
import hashlib
x=pd.read_csv(".local/ebp.csv")
keys=pd.read_csv("r20/sources.csv").last_observation.tolist()
def read(k):
    s=x[x["last"]==k].set_index("month").value.sort_index().tail(48)
    assert list(s.index)==list(pd.period_range(end=k,periods=48,freq="M").astype(str))
    return s
def digest(s):
    return hashlib.sha256(s.to_csv(float_format="%.10f",lineterminator="\n").encode()).hexdigest()
rows=[]
for i,k in enumerate(keys[:-1]):
    a,b=read(k),read(keys[i+1])
    z=pd.concat([a,b],axis=1,join="inner")
    r,s=z.iloc[:,0],z.iloc[:,1]
    rows.append(dict(earlier=k,later=keys[i+1],n=len(z),mad_pp=(s-r).abs().mean(),max_abs_pp=(s-r).abs().max(),
        level_flips=(s*r<0).sum(),delta_flips=(s.diff()*r.diff()<0).sum(),
        endpoint_revision_pp=s.iloc[-1]-r.iloc[-1],hash_a=digest(a),hash_b=digest(b)))
out=pd.DataFrame(rows)
print(out.iloc[:,:-2])
out.to_csv("r20/revisions.csv",index=False,float_format="%.10g",lineterminator="\n")
