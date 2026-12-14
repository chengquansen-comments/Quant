from sip67 import prepare,pd,np,Path,write,HALF

def run():
    d,h,o,c,a,info=prepare()
    z=pd.read_csv(".local/r102.csv",index_col=0,parse_dates=[0])
    prev=d.index[d.index.get_indexer(z.index)-1]
    z["early"]=prev.isin(HALF)
    z["complete"]=a.full.reindex(prev).values
    z["deviation"]=np.log(c[25].reindex(prev).values/d.close.reindex(prev).values)
    z["equal"]=np.isclose(c[25].reindex(prev).values,d.close.reindex(prev).values,rtol=1e-8,atol=1e-6)
    v=z[z.complete]
    n=int(np.ceil(.01*len(v)))
    extreme=v.deviation.abs().nlargest(n).index
    rows=[]
    for label,g in [("all",z),("short",z[z.early]),("missing",z[~z.early&~z.complete]),("valid",v),
        ("equal",v[v.equal]),("different",v[~v.equal]),("extreme",v.loc[extreme]),
        ("without_extreme",z.drop(extreme)),*v.groupby(v.index.year)]:
        if g.empty:
            rows.append(dict(group=label,n=0))
            continue
        q=g[g.complete]
        delta=(q.g-q.deviation).pow(2)-q.g.pow(2)
        r=dict(group=label,n=len(g),events=int(g.y.sum()),comparable=len(q),mean_square_g=q.g.pow(2).mean(),
            mean_square_delta=delta.mean(),max_anchor_bp=1e4*q.deviation.abs().max())
        for k,b in (("DG","Down"),("BG","B")):
            base=(g.y-g[b]).pow(2)
            cand=(g.y-g[k]).pow(2)
            r[k+"_gain"]=1-cand.sum()/base.sum()
            r[k+"_delta"]=(base-cand).sum()
        rows.append(r)
    x=pd.DataFrame(rows)
    Path("r219").mkdir(exist_ok=True)
    write(x,"r219/stress.csv")
    print(x.iloc[:8][["group","n","events","comparable","max_anchor_bp","DG_gain","BG_gain"]].to_string(index=False))
if __name__=="__main__":
    run()
