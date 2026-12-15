"""US-VULNERABLE 1.0 walk-forward conditional quantiles and coverage."""
from smooth738 import fit,pinball
from turn422 import pd,np,out
def predict(a,k,tau):
    macro=k in ["p","g"]
    f=a.assign(mature=a.index+2)
    if macro:
        s=[k+"known",k+"next"]
        c=s+["pnext" if k=="g" else "gnext","bill","slope","slope_rev"]
        f["y"]=a[k+"first"].shift(-1)
    else:
        s=[k,k+"year"]
        c=s+["gnext","pnext","bill","slope","slope_rev"]
        f["y"]=a[k+"future"]
    add=["credit","credit_rev"]
    x=f[f.mature<=pd.Period("2026Q3")].dropna(subset=c+add+["y"])
    predictions=[]
    for t in x.index:
        tr=x[x.mature<t]
        if len(tr)<40:continue
        y=tr.y.to_numpy()
        row=dict(origin=t,mature=t+2,last=tr.mature.max(),n_train=len(y),y=x.at[t,"y"],U=np.quantile(y,tau),
                 revision=x.at[t,"credit_rev"],target=k,tau=tau)
        if macro:
            row["direct"]=x.at[t,k+"next"]
            row["survey"]=row["direct"]+np.quantile(tr.y-tr[k+"next"],tau)
        for b,v in [("S",s),("C",c),("Sx",s+add),("Cx",c+add)]:
            p,err=fit(tr[v].to_numpy(float),y,x.loc[t,v].to_numpy(float),tau)
            row[b]=p
            row["grad"]=max(row.get("grad",0.),err)
        predictions.append(row)
    z=pd.DataFrame(predictions)
    assert (z["last"]<z.origin).all() and (z.grad<1e-6).all() and z.origin.is_unique
    return z
def evaluate(z,k,tau):
    controls=["U"]+(["survey"] if "survey" in z else [])
    losses={v:pinball(z.y,z[v],tau) for v in ["S","C","Sx","Cx"]+controls}
    years=z.origin.dt.year
    end=z.mature.dt.year
    stats=dict(first=z.origin.min(),final=z.origin.max(),years=years.nunique(),gradient=z.grad.max(),
                    **{b:d.mean() for b,d in losses.items()})
    enough=len(z)>=80 and years.nunique()>=20
    ok=True;diagnostics=[];err=[]
    for b in ["S","C"]:
        ref=losses[b]
        loss=losses[b+"x"]
        d=ref-loss
        def gain(w):return d[w].sum()/ref[w].sum()
        v=d.rolling(4).sum().to_numpy()
        _,i,j=max((v[i]+v[j],i,j) for i in range(3,len(z)-4) for j in range(i+4,len(z)))
        keep=np.ones(len(z),dtype=bool)
        keep[i-3:i+1]=False;keep[j-3:j+1]=False
        ex08=(end<2008)|(years>2009)
        ex20=(end<2020)|(years>2021)
        effects=dict(drop=gain(~d.index.isin(d.nlargest(2).index)),blocks=gain(keep),early=gain(years<2015),
            recent=gain(years>=2015),ex08=gain(ex08),ex20=gain(ex20),both=gain(ex08&ex20),
            worst=min(gain((end<yr)|(years>yr)) for yr in range(years.min(),end.max()+1)))
        active=(z.y<z[b+"x"]) if tau<=.5 else (z.y>z[b+"x"])
        hits=z.origin[active]
        runs=int(1+(np.diff(hits.array.asi8)>1).sum()) if len(hits) else 0
        coverage=(z.y<=z[b+"x"]).mean()
        score=1-loss.sum()/ref.sum()
        wins=(d.groupby(years).sum()>0).sum()
        enough &= hits.dt.year.nunique()>=12 and runs>=12
        ok &= score>=.01 and min(effects.values())>0 and 2*wins>years.nunique() and abs(coverage-tau)<=.075
        ok &= all(loss.mean()<losses[c].mean() for c in controls)
        stats[b+"_gain"]=score
        stats[b+"_coverage"]=coverage
        diagnostics.append(dict(target=k,tau=tau,base=b,n=len(z),rate=coverage,hits=len(hits),
            years=hits.dt.year.nunique(),runs=runs,winning_years=wins,block1=z.origin.iloc[i],block2=z.origin.iloc[j],**effects))
    for b in ["S","C","Sx","Cx","U"]+(["survey","direct"] if "survey" in z else []):
        u=z.y-z[b]
        err.append(dict(target=k,tau=tau,model=b,rank_error_revision=u.rank().corr(z.revision.round(6).rank()),
                  q20=u.quantile(.2),q50=u.median(),q80=u.quantile(.8),coverage=(u<=0).mean()))
    row=dict(id=k+"-"+str(round(tau*100)),asset=k,n=len(z),skill=stats["C_gain"],pass_screen=bool(ok and enough),
          outcome="BLOCKED" if not enough else "EXPLORATORY" if ok else "REJECTED",**stats)
    return row,diagnostics,err
def run():
    a=pd.read_csv(".local/expect737.csv",index_col="q")
    a.index=pd.PeriodIndex(a.index,freq="Q")
    diagnostics=[];cross=[];errors=[]
    for i,keys in [(738,["g","p"]),(739,["market","Chips","Gold","Oil","Banks"])]:
        rows=[];panels=[]
        for k in keys:
            tail=.8 if k=="p" else .2
            series={}
            for tau in [tail,.5]:
                z=predict(a,k,tau)
                series[tau]=z
                panels.append(z)
                row,v,u=evaluate(z,k,tau)
                rows.append(row);diagnostics+=v;errors+=u
            left,right=[series[t] for t in sorted(series)]
            assert left.origin.equals(right.origin)
            for b in ["S","C","Sx","Cx"]:
                cross.append(dict(target=k,model=b,n=len(left),crossings=(left[b]>right[b]).sum()))
        scores=pd.DataFrame(rows)
        print(scores[["id","n","S_gain","C_gain","S_coverage","C_coverage","outcome"]].round(4).to_string(index=False),flush=True)
        out(scores,f"r{i}/scores.csv")
        out(pd.concat(panels,ignore_index=True),f"r{i}/predictions.csv")
    out(pd.DataFrame(diagnostics),"r740/coverage.csv")
    out(pd.DataFrame(cross),"r740/crossings.csv")
    out(pd.DataFrame(errors),"r741/errors.csv")
if __name__=="__main__":run()
