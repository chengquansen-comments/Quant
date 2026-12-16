"""Frozen descriptive support review. Sparse cases stay blocked."""
from predict956 import pd,np,nonoverlap
from update import read,put
d=pd.read_csv("r1030/observations.csv.gz").query("asset=='Market' and k=='I' and h==63 and measure=='change'")
b=pd.read_csv("r1033/independent.csv")
k=["band","side","stage","k","q"]
a=d.merge(b,on=k,validate="one_to_one",suffixes=("","_2"))
assert len(a)==len(d)==len(b)==145
for u in ["origin","end","mature"]:
    a[u]=pd.to_datetime(a[u],utc=True)
    assert (a[u]==pd.to_datetime(a[u+"_2"],utc=True)).all()
assert (a.past==a.past_2).all() and (a.peers==a.peers_2).all()
diff={}
for u in ["truth","unconditional","conditional"]:
    assert a[u].isna().equals(a[u+"_2"].isna())
    diff[u]=float(abs(a[u]-a[u+"_2"]).max())
    assert diff[u]<1e-8
v=a.query("band==0 and stage=='confirm' and side==-1").dropna(subset=["conditional"])
assert len(v)==8
good=(v.origin.dt.year>2021)|(v.mature.dt.year<2020)
r=read("r1033/independent.json")
up=a.query("band==0 and stage=='confirm' and side==1").dropna(subset=["conditional"])
n=int(nonoverlap(v).sum())
assert r["independent_down"]==n==8 and int(nonoverlap(up).sum())==r["independent_up"]
assert n<20 and r["status"]=="BLOCKED"
put("r1033/results.json",dict(n=len(v),independent=n,status="BLOCKED",required=20,rows=len(a),differences=diff,
    mean=float(v.conditional.mean()),clean=float(v[good].conditional.mean()),
    trimmed=float(v.drop(index=v.conditional.abs().nlargest(2).index).conditional.mean())))
print(n,len(a),diff)
