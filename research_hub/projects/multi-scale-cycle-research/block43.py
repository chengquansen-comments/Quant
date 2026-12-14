from screen import pd,np,prices,Path
from signals21 import write
f=pd.read_csv(".local/r42.csv",parse_dates=[0],index_col=0)
us=prices["SOXS"].index
rows=[]
for phase,g in f.groupby("phase"):
    for name in ["B","Down"]:
        q=g.index.to_period("Q")
        sessions=us.get_indexer(g.index)
        err=g.y-g[name]
        def cov(keep):
            return g.credit[keep].cov(err[keep])
        cuts={str(i):cov(q!=i) for i in sorted(set(q))}
        blocks={str(t.date()):cov((sessions<s)|(sessions>=s+63)) for t,s in zip(g.index,sessions)
                if s+62<=us.get_loc(f.index.max())}
        worst=min(blocks,key=blocks.get)
        rows.append(dict(phase=phase,model=name,base=g.credit.cov(err),
            omit_april=cov(g.index.to_period("M")!="2025-04"),
            min_quarter=min(cuts.values()),min_block=blocks[worst],start=worst,**cuts))
out=pd.DataFrame(rows)
Path("r43").mkdir(exist_ok=True)
write(out,"r43/stress.csv")
print(out.iloc[:,:7].to_string(index=False))
