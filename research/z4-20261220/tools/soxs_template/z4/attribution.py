"""Descriptive decomposition; no portfolio choices. Dollar flows use signed funding paid."""
from review import *
def attribution(c):
    clock=unpack(PANEL,'clock');ds=clock['dates'];cut=ds.index(HYPE)
    panel=unpack(PANEL,c);unit=np.array(panel['unit']);official=np.array(panel['contributions'])
    fac=factors(clock);valid=np.isfinite(np.array(clock['soxx'][1:],float))
    sig=np.array(panel['signed']);q=np.array(clock['ratio'])-1
    result={};track=[];rv=[];dn=[];load=[];spec=[];rc=[]
    for i in range(len(unit)):
        lo=max(0,i-126);r=unit[lo:i];ok=valid[lo:i]
        if i>=21:
            b,_=beta(r[ok],fac[lo:i][ok]);C=estimate(r)
            rv.append(r.std(0)*np.sqrt(252));dn.append(downside(r)*np.sqrt(252))
            load.append(b.T);spec.append(unit[i]-fac[i]@b if valid[i] else None)
            rc.append(C.sum(1)/C.sum())
        else:
            rv.append(None);dn.append(None);load.append(None);spec.append(None);rc.append(None)
    weights=np.array(panel['official'])
    held=np.zeros_like(weights)
    actual=panel['execution'];L=actual['ledger']
    held[0]=weights[0]
    for i,t in enumerate(ds[1:],1):
        j=(date.fromisoformat(t)-date.fromisoformat(ds[0])).days-1
        row=L[j];assert row[0]==t
        held[i,:4]=np.array(row[5][:4])*row[6][:4]/row[4]
    held[:,4:]=weights[:,4:]
    # V7 close exposure is a proxy. Do not call it a filled contract position.
    margin=[]
    for a,(levels,rates0,offset) in enumerate(engine.TABLE):
        face=abs(held[:,a])*actual['nav']
        ix=np.searchsorted(levels,face)
        assert ix.max()<len(levels)
        margin.append((face*rates0[ix]-offset[ix])/actual['nav'])
    pack(STUDY,c+'-risk-panel',dict(legs=s.LEGS,days=ds,vol126=rv,downside126=dn,beta126=load,
        residual=spec,equal_variance_contribution=rc,contract_close=held,maintenance_fraction_by_contract=np.array(margin).T,
        latest_decision_utc_ms=clock['observed'],quote_utc_ms=clock['submit']))
    def explain(y,F):
        b,pred=beta(y,F);a=y.mean(0)-F.mean(0)@b
        return dict(beta=b.T,mean_intercept=a,idiosyncratic_vol=(y-pred).std(0)*np.sqrt(252),explained=1-(y-pred).var(0)/y.var(0))
    result['unit']=explain(unit[valid],fac[valid])
    result['actual']=explain(official[valid],fac[valid])
    mask=valid&(np.arange(len(valid))>=cut)
    result['post_ex_hype_factor']=explain(official[mask],factors(clock,False)[mask])
    result['corr']=np.corrcoef(unit.T)
    result['isolated']=dict(worst=unit.min(0),vol=unit.std(0)*np.sqrt(252),down=downside(unit)*np.sqrt(252),
        funding_paid=np.sum(np.array(panel['cost'])[:,0],0),fees=np.sum(np.array(panel['cost'])[:,1],0),max_maintenance=np.max(margin,1))
    a=unit[:,4:6].sum(1);b=unit[:,6:].sum(1)
    result['channels']=dict(corr=np.corrcoef(a,b)[0,1],joint_loss=int(sum((a<0)&(b<0))),short_tail_long_loss=np.mean(b[a<=np.quantile(a,.05)]<0))
    result['tools']={}
    for j,name,legs in [(4,'shortSOXS',[4,5]),(5,'longSOXL',[6,7]),(4,'longSOXS',[6,7]),(6,'longSPY',[6,7])]:
        w=sig[:-1,legs,j].sum(1)
        use=(abs(w)>1e-9)&valid&(q[:,j]!=0)
        if use.sum()<10:continue
        x0=fac[use,1];y=q[use,j];h=w[use]
        # Descriptive beta, instrument path versus compounding the measured beta.
        coef=np.cov(y,x0)[0,1]/np.var(x0,ddof=1)
        core=coef*x0;assert (core>-1).all()
        path=np.log1p(core)-coef*np.log1p(x0)
        drag=-.5*(coef**2-coef)*x0*x0
        result['tools'][name]=dict(days=int(use.sum()),beta=coef,position_mean=h.mean(),shock=max(-h*y),
           direction=h.mean()*core.sum(),timing=(h-h.mean())@core,tracking=h@(y-core),pnl=h@y,
           log_path=path.sum(),variance_term=drag.sum(),higher=(path-drag).sum(),instrument_log_tracking=(np.log1p(y)-np.log1p(core)).sum(),
           actual_gauge_net=unit[use][:,legs].sum())
    use=(sig[:-1,4:6,4].sum(1)<0)&(sig[:-1,6:,5].sum(1)>0)&valid&(q[:,4]!=0)&(q[:,5]!=0)
    result['paired']=dict(days=int(use.sum()),corr=np.corrcoef(-q[use,4],q[use,5])[0,1],both=int(sum((q[use,4]>0)&(q[use,5]<0))))
    detail=panel['semi'];raw=detail['raw'];seeds=g.p.capacity.infer_seeds(read_json(s.OLD)[c],'2026-07-29','2026-11-18')[0]
    fees=np.zeros((len(ds),4))
    for o in detail['orders']:
        i=ds.index(o['date']);j=g.p.capacity.LAYOUT.index((o['leg'],o['gauge']))
        u=raw[i];factor=u['units'][j]*u['overlay_units']/u['nav']
        if j<2:factor/=seeds[o['gauge']]
        fees[i,j]+=factor*(o['fee'] or 0)
    result['v7']=dict(fee_rate_sum_estimate=fees.sum(0),overlay_sum=sum((q0['overlay_fee'] or 0)/q0['nav'] for q0 in raw[1:]),
        borrow_sum=sum((q0['borrow_cost'] or 0)/q0['nav'] for q0 in raw[1:]),nonzero_borrow_days=sum(bool(q0['borrow_cost']) for q0 in raw[1:]))
    allocs=unpack(STUDY,c+'-allocation');summary=unpack(STUDY,'comparisons')[c]
    attrib={}
    for k,r in allocs.items():
        coef=np.array(r['coef']);t=np.array(r['base'])
        post=coef[cut:-1]
        m=summary[k]['metrics']
        attrib[k]=dict(allocated_share=t.mean(0),mean_coefficient=coef.mean(0),post_coef=post.mean(0),
            post_exHYPE_mean=(post.sum(1)-post[:,3]).mean(),guard_days=int(sum(np.array(r['guard'])<1)),v7_extra_turn=sum(r['semi_turn'][:-1]),
            annual_vol=m['annual_vol'],gross=m['gross'],calmar=m['calmar'],semi_beta=summary[k]['factor']['beta'][1],
            displacement=np.abs(t-np.array(allocs[k[:2]]['base'])).mean(0) if k in CLONES else None)
    result['alloc']=attrib
    results=unpack(STUDY,c+'-plans')
    result['hype']={}
    for k in ['A0','A7']+HCASES:
        w=np.array(results[k][0])[cut:-1];ref=np.array(results[k[:2]+'-no'][0])[cut:-1]
        result['hype'][k]=dict(mean=abs(w).mean(0),other_change=abs(w-ref).mean(0),active=int(sum(w[:,3]!=0)))
    return result
if __name__=='__main__':
    jm.write_frozen(STUDY/'attribution.json',clean({c:attribution(c) for c in COST}))


