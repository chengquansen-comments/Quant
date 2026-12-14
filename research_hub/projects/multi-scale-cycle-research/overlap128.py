from opening29 import bars,touch,pd,np,Path,write
from update import put
def load():
    a=pd.read_csv(".local/r102.csv",parse_dates=["day","end"])
    b=pd.read_csv(".local/r126.csv",parse_dates=["day","origin","end"])
    d=bars()
    loc=d.index.get_indexer(a.day)
    a["origin"]=d.index[loc-1]
    assert (d.index[d.index.get_indexer(b.origin)+2]==b.day).all()
    hits=touch(d,.05)
    a["first"]=hits.loc[a.origin,"first"].values
    a["survived"]=a["first"].ne(1)
    a["in_scope"]=a.origin.ge("2023-01-01")
    z=a.merge(b,on="origin",suffixes=("_one","_two"),how="inner",validate="one_to_one")
    assert len(z)==len(b) and z.survived.all() and z.in_scope.all()
    assert z.end_one.equals(z.end_two) and z.y_one.equals(z.y_two) and z.y_two.eq(z["first"].gt(1)).all()
    z["S"]=z["S_two"]
    i=d.index.get_indexer(z.origin)
    assert (d.index[i+5]==z.end_two).all()
    z["hit_day"]=pd.Series(d.index[i+z["first"].values]).where(z.y_two.eq(1))
    limit=pd.Timestamp.min
    keep=[]
    for row in z.itertuples():
        if row.origin>=limit:
            keep.append(row.y_two)
            limit=row.end_two
    audit=dict(first_rows=len(a),first_hits=int(a.y.sum()),lost_first_day=int((~a.survived).sum()),
        surviving_outside_anchor=int((a.survived&~a.in_scope).sum()),
        missing_next_update=int((a.survived&a.in_scope&~a.origin.isin(b.origin)).sum()),
        common=len(z),common_events=int(z.y_two.sum()),common_hit_dates=z.hit_day.nunique(),
        separated=len(keep),separated_events=int(sum(keep)))
    return audit,z
def measure(key,g):
    a=g[["DG","SG","gap","PZ","Down","S"]].sub(g.y_two,axis=0).pow(2)
    return dict(period=key,n=len(g),events=int(g.y_two.sum()),**a.mean().to_dict(),
        both_improve=((a.DG<a.Down)&(a.SG<a.S)).mean(),both_worse=((a.DG>a.Down)&(a.SG>a.S)).mean(),
        state_error_corr=(g.DG-g.y_two).corr(g.SG-g.y_two))
if __name__=="__main__":
    Path("r128").mkdir(exist_ok=True)
    audit,z=load()
    rows=pd.DataFrame([measure(k,g) for k,g in [("all",z),*z.groupby(z.origin.dt.year)]])
    print(audit)
    print(rows.to_string(index=False))
    put("r128/overlap.json",audit)
    write(rows,"r128/survivors.csv")
