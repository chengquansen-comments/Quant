"""EA-HOUSING-FIXATION 1.1. Paired direction diagnostics with no independence assertion."""
from turn422 import pd,np,out,Path
from update import put
from math import comb
ids=["decision","side","h"]
exact=["month","status","known"]
nums=["base_short","base_long","prior_short","prior_long","target_short","target_long","more","more_public"]
def run():
    a=pd.read_csv("r1764/combined.csv").set_index("period")
    pairs=pd.read_csv("r1767/pairs.csv")
    rows=[]
    for r in pairs.itertuples():
        known=a.index[a.day<=r.decision][-1]
        y=a.loc[known]
        b=a.loc[r.decision[:7]]
        row=dict(decision=r.decision,side=r.side,h=r.h,month=r.month_short,status=r.status_short,known=known,
            base_short=b.short,base_long=b.long,prior_short=y.short,prior_long=y.long)
        assert r.status_short==r.status_long
        if r.status_short=="complete":
            z=a.loc[r.month_short]
            row.update(target_short=z.short,target_long=z.long,reported=z.day,more=r.more,more_public=r.more_public)
        rows.append(row)
    d=pd.DataFrame(rows)
    out(d,"r1768/main.csv")
    checks=[]
    for h,v in d[d.status=="complete"].groupby("h"):
        for k in ["more","more_public"]:
            assert (v[k]==v[k].round()).all()
            n=int(v[k].ne(0).sum());pos=int(v[k].gt(0).sum())
            p=sum(comb(n,j) for j in range(pos,n+1))/2**n
            u=v.drop(v[k].nlargest(2).index)
            checks.append(dict(h=h,anchor=k,n=n,ties=len(v)-n,positive=pos,p=p,adjusted=min(1.,p*8),median=v[k].median(),
                     trimmed=u[k].median(),kept=len(u),positive_trim=int(u[k].gt(0).sum())))
    c=pd.DataFrame(checks)
    out(c,"r1768/signs.csv")
    print(c.round(5).to_string(index=False))
def match():
    def get(k):return pd.read_csv("r1768/"+k+".csv").set_index(ids).sort_index()
    a=get("main");b=get("independent")
    assert a.index.equals(b.index) and len(a)==28 and a.index.is_unique
    assert a[exact].eq(b[exact]).all().all() and a.reported.fillna("").eq(b.reported.fillna("")).all()
    assert a[nums].isna().eq(b[nums].isna()).all().all()
    gap=(a[nums]-b[nums]).abs().max()
    assert gap.max()<1.e-9,gap
    for k in ("more","more_public"):assert np.allclose(np.sign(a[k]),np.sign(b[k]),equal_nan=True)
    put("r1768/pairs.json",dict(n=len(a),complete=int(a.status.eq("complete").sum()),maxdiff=gap.to_dict(),
             status="BLOCKED",independent_turns=7))
if __name__=="__main__":run();match()
