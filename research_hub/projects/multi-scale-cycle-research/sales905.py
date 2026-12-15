"""US-INVENTORY-LEVEL 1.0. Distinct ALFRED vintage date and FRED-MD observation clocks."""
from get902 import months,root,pd,saved,address,sha256,Path
from inventory896 import frame,np,out,axes,corr
def fetch():
    ticket=Path("r902/registry.csv")
    if ticket.exists():
        ref=pd.read_csv(ticket)
        initial=ref.set_index("edition").initial
    else:
        ref=pd.read_csv(root/"pass.csv")
        initial=ref.set_index("v").state
    assert len(initial)==len(months) and initial.index.is_unique
    records=[];inputs=[]
    for q in months:
        t=q+1;e=q-2
        code=initial[str(q)]
        item=dict(edition=q,origin=t,terminal=e,initial="ok" if len(code)==64 else code,url=address(q),state="missing",sha256=None)
        if saved(q).exists():
            p=saved(q);a=pd.read_csv(p,index_col=0,parse_dates=True)
            assert list(a)==["TOTBUSSMSA_"+q.end_time.strftime("%Y%m%d")]
            s=a.iloc[:,0].dropna()
            s.index=s.index.to_period("M")
            assert s.index.is_unique and s.index.is_monotonic_increasing
            item.update(sha256=sha256(p.read_bytes()).hexdigest(),n=len(s),last=s.index.max())
            if not len(s) or s.index.min()<q-15 or s.index.max()>q or (s<=0).any():item["state"]="quarantine"
            elif not s.reindex(pd.period_range(e-3,e,freq="M")).gt(0).all():item["state"]="gap"
            else:
                inputs.append(dict(t=t,direct=100*np.log(s[e]/s[e-3])))
                item["state"]="ok"
        records.append(item)
    r=pd.DataFrame(records)
    if ticket.exists():
        assert r.sha256.fillna("").tolist()==ref.sha256.fillna("").tolist() and r.state.tolist()==ref.state.tolist()
    out(r,ticket)
    print(r.state.value_counts())
    return pd.DataFrame(inputs).set_index("t").reindex(months+1)
def ranges(x):
    f=frame("r894/history.csv").join(x,how="right")
    f["computed"]=f.inventory-f.direct
    f["error"]=f.sales-f.direct
    g=f.dropna(subset=["sales","direct"]).copy()
    g["inside"]=(g.direct>=g.sales_low-1e-8)&(g.direct<=g.sales_high+1e-8)
    g["flip"]=(g.direct*g.sales)<0
    g["stable_flip"]=(g.direct*g.sales_sign)<0
    g["precision_flip"]=(g.computed*g.ratio)<0
    out(g.reset_index(names="t"),"r903/compared.csv")
    groups=[]
    for tag,d in [("all",g),("published",g.loc["2015-02":]),("rising",g[g.ratio>0]),("flat",g[g.ratio==0]),("falling",g[g.ratio<0])]:
        groups.append(dict(group=tag,n=len(d),inside=d.inside.sum(),unknown=d.sales_sign.eq(0).sum(),negative=d.direct.lt(0).sum(),
             opposite=d.flip.sum(),bounded=d.stable_flip.sum(),ratio_flip=d.precision_flip.sum(),mae=d.error.abs().mean(),
             max_gap=d.error.abs().max(),peak=d.error.abs().idxmax()))
    out(pd.DataFrame(groups),"r903/summary.csv")
    d=g.assign(stock=np.sign(g.inventory),sale=np.sign(g.direct))
    out(d.groupby(["stock","sale"]).agg(n=("direct","size"),up=("computed",lambda x:(x>0).sum()),
                       old_up=("ratio",lambda x:(x>0).sum()),ratio=("computed","mean"),median=("computed","median")).reset_index(),"r904/groups.csv")
    dense=d.reindex(months+1)
    motion=np.sign(dense.computed)
    out(pd.DataFrame([dict(s=s,n=(motion==s).sum(),runs=((motion==s)&motion.shift().ne(s)).sum(),
                          turns=((motion==s)&motion.shift().eq(-s)).sum(),years=dense.index[motion==s].year.nunique()) for s in [-1,1]]),
        "r904/support.csv")
    return dense
def macro(x):
    g=frame("r860/panel.csv")
    rows=[];loss=[]
    for k in ["ip","infl","business","c"]:
        z=x[["inventory","direct","ratio","sales","computed","error","inside","flip"]].join(g[[k]])
        z["y"]=g[k].shift(-5)
        z=z.dropna()
        for test in ["direct","sales","ratio","computed"]:
            v=z[[test,"y",k,"inventory"]]
            rows.append(dict(k=k,source=test,n=len(v),raw=corr(v,0),partial=corr(v,1)))
        ref=897 if k in ["ip","infl"] else 898
        a=pd.read_csv(f"r{ref}/predictions.csv").query("id==@k").set_index("origin")
        a.index=pd.PeriodIndex(a.index,freq="M")
        b=z.join(a[["S","C","Sx","Cx","y"]].rename(columns={"y":"original"}),how="inner")
        assert np.allclose(b.original,b.y,atol=1.e-9)
        for name,mask in [("all",np.ones(len(b),bool)),("out",~b.inside.astype(bool)),("opposite",b.flip.astype(bool)),("down",b.direct<0)]:
            f=b[mask]
            for base in ["S","C"]:
                old=(f.y-f[base])**2
                delta=old-(f.y-f[base+"x"])**2
                loss.append(dict(k=k,scope=name,b=base,n=len(f),net=delta.sum(),gain=delta.sum()/old.sum() if old.sum() else None))
    out(pd.DataFrame(rows),"r905/partial.csv")
    out(pd.DataFrame(loss),"r905/impact.csv")
if __name__=="__main__":
    x=ranges(fetch())
    macro(x)
