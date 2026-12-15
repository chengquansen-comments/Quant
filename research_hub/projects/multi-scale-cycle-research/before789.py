"""US-MBOS 1.1. Extended origins and a release-delay matched counterfactual."""
from revisions778 import inputs,periods,keys,frame,root
from orders782 import score,assets,pd,np,out,measures,clock
def joined():
    t=pd.period_range("2002-01","2026-11",freq="M")
    pre=frame("r783/early.csv")
    fields=[k+s for k in keys for s in ["C","F"]]
    now=inputs()[0]
    a=pd.concat([pre,now])
    assert a.index.equals(t)
    latest=pd.read_csv(root/"bos_dif.csv",index_col=0).iloc[-len(t):]
    latest.index=t
    summary=[]
    for k in keys:
        for b in ["C","F"]:
            key=k+b
            z=pre[key].dropna()
            v=latest[key].reindex(z.index)
            gap=(v-z).abs()
            prev=a[k+("old" if b=="C" else "oldF")].shift(-1).loc[z.index]
            nonjan=prev.notna()&(prev.index.month!=12)
            summary.append(dict(key=key,n=len(z),changed=(gap>1e-7).sum(),flips=(z*v<0).sum(),
               med=gap.median(),largest=gap.max(),next=nonjan.sum(),next_diff=(nonjan&prev.ne(z)).sum(),
               seam=prev.iloc[-1]-z.iloc[-1]))
    out(pd.DataFrame(summary),"r784/audit.csv")
    return a[fields]
def assemble(a,scenario):
    x=frame(".local/fx722.csv")[measures+["slope","spread"]]
    x=x.join(x[measures].shift(3).add_suffix("_prior")).reindex(a.index)
    b=pd.DataFrame(dict(gap=a.NOC-a.SHC,backlog=a.UOC,delivery=a.DTC,cost=a.PPC-a.PRC,received=a.PRC))
    if scenario=="delay":
        b.loc[:"2007-12"]=b.shift().loc[:"2007-12"]
    if scenario=="align":b=b.shift(2)
    x=x.join(b)
    if scenario=="align":x=x.reindex(periods)
    return x
def fit(x,r,k,i,scenario):
    f=x.assign(mature=x.index+5)
    add=["gap","delivery","received"]
    if i==785:
        f["hold"]=x[k]
        f["y"]=x[k].shift(-5)
        s=[k,k+"_prior"]
        c=measures+[j+"_prior" for j in measures]+["slope","spread"]
        if k=="ip":add=["gap","backlog","delivery"]
        if k=="infl":add=["cost","received","delivery"]
    else:
        v=r[k].rolling(3).sum()*100
        f["past"]=v.shift();f["ret"]=100*r.market.rolling(12).sum().shift()
        f["risk"]=100*np.sqrt(r.market.pow(2).rolling(12).mean()).shift()
        f["y"]=v.shift(-3)
        f["hold"]=0.
        s=["past"];c=s+["ret","risk"]+measures+["slope","spread"]
    return score(f,s,c,add,k,"first" if scenario=="early" else scenario)
def old_panel(i,k):
    a=pd.read_csv(f"r{i-6}/predictions.csv").query("key==@k")
    a.origin=pd.PeriodIndex(a.origin,freq="M")
    return a.set_index("origin")
def compare(old,book,k):
    rows=[]
    common=old.index.intersection(book["early"].index).intersection(book["delay"].index)
    assert common.equals(old.index) and book["align"].index.equals(common)
    new=book["early"].index.difference(old.index)
    for name,x in dict(old=old,**book).items():
        assert np.allclose(x.loc[common,"y"],old.y,atol=1e-9,rtol=0)
        if name=="align":
            assert np.allclose(x.loc[common,["U","S","C"]],old[["U","S","C"]],atol=1e-8,rtol=0)
        for tag,idx in [("common",common),("extension",new.intersection(x.index))]:
            if not len(idx):continue
            z=x.loc[idx]
            m=z[["S","C","Sx","Cx","U"]].sub(z.y,axis=0).pow(2).mean()
            rows.append(dict(k=k,scenario=name,part=tag,n=len(z),first=idx.min(),end=idx.max(),
                       S=1-m.Sx/m.S,C=1-m.Cx/m.C,U=m.U,Sx=m.Sx,Cx=m.Cx))
    return rows
def run():
    a=joined();r=assets()
    frames={name:assemble(a,name) for name in ["early","delay","align"]}
    summary=[];sensitivity=[];diag=[]
    for i,basket in [(785,measures),(786,["market","Chips","Banks","Oil","Gold"])]:
        primary=[];predictions=[]
        for k in basket:
            sequences={}
            for name,f in frames.items():
                row,z,u=fit(f,r,k,i,name)
                sequences[name]=z.set_index("origin")
                for e in u:e["run"]=name
                diag+=u
                if name=="early":
                    primary.append(row)
                    predictions.append(z)
                else:sensitivity.append(dict(run=name,**row))
            summary+=compare(old_panel(i,k),sequences,k)
        table=pd.DataFrame(primary)
        out(table,f"r{i}/scores.csv")
        out(pd.concat(predictions,ignore_index=True),f"r{i}/predictions.csv")
        print(table[["id","n","first","S_gain","C_gain","S_ex","C_ex","outcome"]].round(4).to_string(index=False),flush=True)
    out(pd.DataFrame(summary),"r787/overlap.csv")
    out(pd.DataFrame(sensitivity),"r788/lagged.csv")
    out(pd.DataFrame(diag),"r789/robustness.csv")
if __name__=="__main__":run()
