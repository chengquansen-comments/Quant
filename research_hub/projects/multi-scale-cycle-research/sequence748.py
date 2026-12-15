"""US-QUANTITY-TURNS. Endpoint labelling, left-truncated controls and competition."""
from quantity743 import all_clocks,product,names,bands,sectors,pd,np,out,qend
from long436 import assets
def links(panel):
    a=[];b=[]
    for (sector,lag,band),x in panel.items():
        if lag!=2:continue
        for target in names:
            s=x[x.k==target].set_index("q").sort_index()
            # Precompute outcomes for every potential control, never match with an incomplete window.
            history=[]
            for t,g in s.iterrows():
                if not g.phase:continue
                duration=min(2,(g.age-1)//2)
                start=dict(sector=sector,band=band,target=target,origin=t,side=g.phase,bucket=duration)
                end=[]
                for h in [4,7]:
                    w=s.loc[t+1:t+h]
                    ok=len(w)==h and w.valid.all()
                    tr=w[w.turn]
                    first=tr.index[0] if ok and len(tr) else None
                    timing=first-3 if first else None
                    tag=("pending" if t+h>qend else "gap") if not ok else (
                       "none" if not first else "later" if timing<t else "same" if timing==t else "early")
                    end.append(dict(**start,report=first,economic=timing,status=tag,
                       reporting_gap=first.ordinal-t.ordinal if first else None,lead=timing.ordinal-t.ordinal if first else None))
                near,full=end
                controls=[]
                if full["status"] not in ["pending","gap"]:
                    for u,phase,age,y in history:
                        if u+7<t and phase==g.phase and age==duration and (not controls or controls[-1][0]+7<=u):
                            controls.append((u,y))
                    history.append((t,g.phase,duration,int(full["status"]=="early")))
                coincident=x[(x.q==t)&x.turn&(x.k!=target)]
                for r in coincident.itertuples():
                    a.append(dict(**near,source=r.k,sign=r.phase))
                    b.append(dict(**full,source=r.k,sign=r.phase,n_prior=len(controls),
                       prior=np.mean([v for u,v in controls]) if controls else None,
                       last_control_end=controls[-1][0]+7 if controls else None))
    for i,items in [(744,a),(745,b)]:
        z=pd.DataFrame(items)
        assert (z[z.status=="early"].lead>0).all()
        if i==745:
            h=z.dropna(subset=["last_control_end"])
            assert (h.last_control_end<h.origin).all()
        else:assert z.lead.dropna().max()<=1
        out(z,f"r{i}/events.csv")
        rows=[]
        for (sector,band,x,y),f in z.groupby(["sector","band","source","target"]):
            d=f[~f.status.isin(["pending","gap"])]
            early=d[d.status=="early"]
            rec=dict(sector=sector,band=band,source=x,target=y,origins=len(f),complete=len(d),missing=len(f)-len(d),
                    turns=d.report.count(),later=(d.status=="later").sum(),same=(d.status=="same").sum(),early=len(early),
                    distinct_reports=d.report.nunique(),distinct_early=early.report.nunique(),without=(d.status=="none").sum())
            assert rec["early"]+rec["same"]+rec["later"]==rec["turns"]
            if i==745:
                good=d.dropna(subset=["prior"])
                rec.update(controls=len(good),at_least_two=(good.n_prior>=2).sum(),
                     matched_hits=(good.status=="early").sum(),mean_prior=good.prior.mean(),
                     advantage=((good.status=="early").astype(float)-good.prior).mean())
            rows.append(rec)
        out(pd.DataFrame(rows),f"r{i}/counts.csv")
def revision(panel):
    results=[];pairs=[]
    for sector,band,k in product(sectors,bands,names):
        entries={}
        for i in [1,2]:
            x=panel[sector,i,band]
            entries[i]={(r.first,r.phase):r.q for r in x[x.turn&(x.k==k)].itertuples()}
        old,fast=entries[2],entries[1]
        for target in sorted(set(old)|set(fast)):
            shared=target in old and target in fast
            if shared:assert fast[target]+1==old[target]
            pairs.append(dict(sector=sector,band=band,axis=k,economic=target[0],side=target[1],
                   slow=old.get(target),fast=fast.get(target),common=shared,
                   pending=target[0]+3>qend))
        pending=len([u for u in fast if u[0]+3>qend])
        results.append(dict(sector=sector,band=band,axis=k,slow=len(old),fast=len(fast),
            shared=len(set(old)&set(fast)),absent_fast=len(set(old)-set(fast)),extra_fast=len(set(fast)-set(old))-pending,pending=pending))
    out(pd.DataFrame(pairs),"r746/comparison.csv")
    out(pd.DataFrame(results),"r746/counts.csv")
def market(panel):
    r=assets()[["market","Chips","Banks","Oil","Gold"]].rolling(3).sum()*100
    r=r[r.index.month%3==0].copy()
    r.index=r.index.asfreq("Q")
    rows=[]
    for sector in sectors:
        x=panel[sector,2,0]
        for e in x[x.turn].itertuples():
            if e.q+2>qend:continue
            old=r.loc[:e.q-2].dropna()
            assert len(old)>=20
            for key in r:
                actual=r.at[e.q+1,key]
                expected=old[key].mean()
                rows.append(dict(sector=sector,q=e.q,axis=e.k,sign=e.phase,asset=key,realized=actual,previous=expected,
                    diff=actual-expected,ex=(e.q+2).year<2020 or e.q.year>2021))
    z=pd.DataFrame(rows)
    out(z,"r747/returns.csv")
    result=[]
    for k,g in z.groupby(["sector","axis","sign","asset"]):
        result.append(dict(zip(["sector","axis","sign","asset"],k),n=len(g),years=g.q.dt.year.nunique(),
            above=(g["diff"]>0).sum(),avg=g["diff"].mean(),med=g["diff"].median(),ex_n=g.ex.sum(),
            ex=g[g.ex]["diff"].mean()))
    out(pd.DataFrame(result),"r747/counts.csv")
def concurrence(panel):
    reports=[]
    for band in bands:
        f=panel["HH",2,band]
        g=panel["Corp",2,band]
        d=f[f.k=="C"].merge(g[g.k=="C"],on="q",suffixes=("_house","_firm"))
        for z in d.itertuples():
            reports.append(dict(band=band,origin=z.q,through=z.end_house,house=z.phase_house,
                 corp=z.phase_firm,house_change=z.turn_house,firm_change=z.turn_firm,
                 confirmed=bool(z.phase_house*z.phase_firm),same=z.phase_house*z.phase_firm>0))
    out(pd.DataFrame(reports),"r748/sectors.csv")
if __name__=="__main__":
    panel=all_clocks()
    links(panel);revision(panel);market(panel);concurrence(panel)
