"""Risk matching, audited wealth attribution, and AW-X screening."""
import numpy as np
import pandas as pd

from tools.market.all_weather_awx1 import ASSETS,BENCHMARKS,CANDIDATES,COSTS,EQ,IDS,MODES,SEED
from tools.market.all_weather_dest1_analysis import PERIODS,STRESS,captures,paired_blocks,slices
from tools.market.all_weather_stage1r import csv,js,years
from tools.market.all_weather_v21 import engine,metrics,pipe_a


def score_paths(out,m,data,windows):
    dates=pd.Series(m.dates[m.start:])
    rf=m.cash_returns[m.start:]
    raw={k:metrics.returns(v[0]) for k,v in data.items()}
    bank={}
    matching=[]
    for kp in sorted({k[1:] for k in raw}):
        entries={k[0]:v for k,v in raw.items() if k[1:]==kp}
        min_case=min(entries,key=lambda k:np.std(entries[k],ddof=1))
        floor=entries[min_case]
        for k,r in entries.items():
            v,amount,_=metrics.match_scales(r,floor,rf)
            adjusted=rf+amount*(r-rf)
            difference=(np.std(adjusted,ddof=1)-v)*np.sqrt(252.)
            assert abs(difference)<1e-10 and 0.<=amount<=1.
            bank[k,*kp,'original']=r
            bank[k,*kp,'equal_risk']=adjusted
            matching.append(dict(route=k,bps=kp[0],tier=kp[1],mode=kp[2],least_risk_case=min_case,k=amount,
                  target_ann_vol=v*np.sqrt(252.),matched_residual_bp=difference*10000.,
                  achieved_actual_ann_vol=np.std(r,ddof=1)*np.sqrt(252.)))
    stock_columns=['w_SPY','w_QQQ']
    base_st={}
    for k,r in bank.items():
        if k[0] in ('A0','SPY') or k[0].startswith(('CAP-','RC-')):
            for label,(sel,_) in windows.items():
                base_st[k,label]=metrics.cagr(r[sel],years(dates[sel]))
    rows=[]
    for (k,b,t,mode,scope),r in bank.items():
        f=data[k,b,t,mode][0]
        benchmark=raw['SPY',b,'Raw','regular']
        stock=f[stock_columns].sum(axis=1).to_numpy()
        for label,(mask,kind) in windows.items():
            rr=r[mask]
            cash=rf[mask]
            obj=metrics.risk_metrics(rr,cash,years(dates[mask]))
            up,down=captures(dates[mask],rr,benchmark[mask])
            beta=[float(np.cov(rr,m.returns[m.start:,j][mask],ddof=1)[0,1]/np.var(m.returns[m.start:,j][mask],ddof=1)) for j in EQ]
            rows.append(dict(route=k,version=IDS[k],bps=b,tier=t,mode=mode,scope=scope,window=label,window_type=kind,
                         sessions=int(mask.sum()),**obj,upside_capture=up,downside_capture=down,beta_spy=beta[0],beta_qqq=beta[1],
                         annual_turnover=f.turnover[mask].sum()/years(dates[mask]),fees=f.cost[mask].sum(),
                         stock_weight_actual=stock[mask].mean(),SPY_actual=f.w_SPY[mask].mean(),QQQ_actual=f.w_QQQ[mask].mean(),
                         BIL_actual=f.w_BIL[mask].mean(),
                         cagr_vs_SPY_buy_hold=obj['cagr']-base_st[('SPY',b,'Raw','regular','original'),label],
                         cagr_vs_A0=obj['cagr']-base_st[('A0',b,t,mode,scope),label],
                         cagr_vs_capital_matched_SPY=obj['cagr']-base_st[('CAP-'+k,b,t,mode,scope),label] if ('CAP-'+k,b,t,mode,scope) in bank else None,
                         cagr_vs_Euler_matched_SPY=obj['cagr']-base_st[('RC-'+k,b,t,mode,scope),label] if ('RC-'+k,b,t,mode,scope) in bank else None))
    full=pd.DataFrame(rows)
    lookup={(x.route,x.bps,x.tier,x.mode,x.scope,x.window):x for x in full.itertuples(index=False)}
    csv(out/'full_comparison.csv',full)
    csv(out/'cost_delay_sensitivity.csv',full[full.window.eq('全期')])
    csv(out/'regime_comparison.csv',full[full.window.ne('全期')])
    return bank,full,lookup,pd.DataFrame(matching)


def exposures(out,m,data,bank,match_table,lookup,raw_target_match):
    x=np.c_[m.returns,m.cash_returns]
    cov=np.stack([pipe_a.estimate(x,t) for t in range(m.start,len(m.dates))])
    eq_cov=cov[:,EQ,:][:,:,EQ]
    col=['w_'+a for a in ASSETS]
    grid=[]
    monthly=[]
    path=[]
    rc_month=[]
    daily_summary={}
    for (k,b,t,mode),(f,_,_) in data.items():
        if mode!='regular':
            continue
        w=f[col].to_numpy()
        product=w*np.einsum('nij,nj->ni',cov,w)
        risk=product/product.sum(axis=1)[:,None]
        np.testing.assert_allclose(risk.sum(axis=1),1.,atol=5e-12)
        stock=w[:,EQ].sum(axis=1)
        risk_stock=risk[:,EQ].sum(axis=1)
        daily_summary[k,b,t]=(stock.mean(),risk_stock.mean())
        if b!=10 or t!='Raw':
            continue
        r=bank[k,b,t,mode,'original']
        positions=np.divide(w[:,EQ],stock[:,None],out=np.zeros_like(w[:,EQ]),where=stock[:,None]>1e-12)
        inside_vol=np.sqrt(252.*np.einsum('ni,nij,nj->n',positions,eq_cov,positions))
        market_returns=m.returns[m.start:]
        beta=[pd.Series(r).rolling(210).cov(pd.Series(market_returns[:,j]))/pd.Series(market_returns[:,j]).rolling(210).var() for j in EQ]
        corr=cov[:,0,5]/np.sqrt(cov[:,0,0]*cov[:,5,5])/.75
        month=pd.Series(f.date.str[:7])
        daily=pd.DataFrame(dict(route=k,date=f.date,SPY=w[:,0],QQQ=w[:,5],equity_weight=stock,equity_Euler=risk_stock,
                   corr_spy_qqq_210=corr,stock_sleeve_ann_vol=inside_vol,beta_spy_210=beta[0],beta_qqq_210=beta[1],
                   **{a+'_risk_share':risk[:,j] for j,a in enumerate(ASSETS)}))
        path.append(daily)
        num=daily.drop(columns=['route','date']).groupby(month).mean()
        tails=f.groupby(month).date.last()
        num['month_end_observed']=tails
        num['route']=k
        monthly.append(num.reset_index(drop=True))
        for j,a in enumerate(ASSETS):
            rc_month.append(dict(route=k,asset=a,span='full',mean_actual_weight=w[:,j].mean(),mean_variance_share=risk[:,j].mean()))
            for label,positions_df in daily.groupby(month):
                rc_month.append(dict(route=k,asset=a,span=label,mean_actual_weight=w[positions_df.index,j].mean(),
                                     mean_variance_share=risk[positions_df.index,j].mean()))
    for k in CANDIDATES[1:]:
        for b in COSTS:
            for t in ('Raw','ExAnte8'):
                a,ar=daily_summary[k,b,t]
                for kind in ('CAP','RC'):
                    ref=kind+'-'+k
                    w,wr=daily_summary[ref,b,t]
                    mat=raw_target_match[raw_target_match.route.eq(k)]
                    grid.append(dict(route=k,reference=ref,bps=b,tier=t,actual_equity=a,actual_SPY_control_equity=w,
                       equity_capital_residual=a-w,actual_stock_Euler=ar,actual_SPY_control_Euler=wr,equity_Euler_residual=ar-wr,
                       average_target_Euler_residual=mat.target_Euler_residual.mean() if kind=='RC' else None,
                       max_abs_target_Euler_residual=mat.target_Euler_residual.abs().max() if kind=='RC' else None,
                       residual_volatility_bp=(lookup[k,b,t,'regular','original','全期'].volatility-
                                              lookup[ref,b,t,'regular','original','全期'].volatility)*10000.))
    csv(out/'equity_exposure_audit.csv',pd.concat(monthly,ignore_index=True))
    csv(out/'daily_risk_ledger_10bp.csv.gz',pd.concat(path,ignore_index=True))
    csv(out/'risk_contribution.csv',rc_month)
    csv(out/'risk_matching.csv',match_table)
    csv(out/'equity_matching.csv',grid)


def wealth_attribution(out,m,data,detail,bank,windows,guard):
    comparisons=[(k,'A0') for k in CANDIDATES[1:]]+[(k,'CAP-'+k) for k in CANDIDATES[1:]]
    mark=np.c_[m.returns[m.start:],m.cash_returns[m.start:]]
    baseline=mark[:,0]
    relative=mark[:,5]-baseline
    excess=mark-mark[:,-1:]
    start=m.start
    pressed=guard[start-1:-1].astype(float)
    anchor=np.array(m.month_ends)[np.searchsorted(m.month_ends,np.arange(start,len(m.dates)),side='left')-1]
    keys=[m.dates[t] for t in anchor]
    layers=('erc','momentum','gold','rv10')
    stages={}
    for k in CANDIDATES:
        d=detail[detail.route.eq(k)].set_index('date').loc[keys]
        w=np.stack([d[[f'{layer}_{a}' for a in ASSETS[:-1]]].to_numpy() for layer in layers],axis=1)
        stages[k]=np.concatenate([w,1.-w.sum(axis=2,keepdims=True)],axis=2)
    wcol=['w_'+a for a in ASSETS]
    pcol=['pnl_'+a for a in ASSETS[:-1]]
    z0=np.r_[np.zeros(6),1.]
    rows=[]
    recon=[]
    for b in COSTS:
        for k,ref in comparisons:
            a,c=data[ref,b,'Raw','regular'][0],data[k,b,'Raw','regular'][0]
            assert a.date.equals(c.date)
            a_ret=bank[ref,b,'Raw','regular','original']
            c_ret=bank[k,b,'Raw','regular','original']
            left=stages[k] if ref=='A0' else stages[k].copy()
            right=stages[ref] if ref=='A0' else left.copy()
            if ref!='A0':
                right[:,:,0]+=right[:,:,5]
                right[:,:,5]=0.
            delta=left-right
            final=delta[:,-1].copy()
            # Use the last observable DBC protection on the prior close, even for a mid-month flip.
            protected=final.copy()
            protected[:,4]*=1.-.5*pressed
            protected[:,-1]-=protected.sum(axis=1)
            funding=protected[:,EQ].sum(axis=1)
            base_split=1. if k=='A1' else .5
            asset_q=left[:,-1,EQ].sum(axis=1)*base_split
            components=dict(equity_capital_against_SPY=funding*excess[:,0],
               fixed_QQQ_selection=asset_q*relative,
               internal_equity_allocation=(protected[:,5]-asset_q)*relative)
            for j,name in enumerate(layers):
                change=delta[:,j]-(delta[:,j-1] if j else 0.)
                components[name+'_non_equity_interaction']=np.sum(change[:,1:5]*excess[:,1:5],axis=1)
            components['DBC_protection']=np.sum((protected-final)*excess,axis=1)
            old_prev=np.vstack([z0,a[wcol].to_numpy()[:-1]])
            new_prev=np.vstack([z0,c[wcol].to_numpy()[:-1]])
            diff=new_prev-old_prev
            components['held_drift']=np.sum((diff-protected)*mark,axis=1)
            nav_a=np.r_[engine.CAPITAL,a.nav.to_numpy()[:-1]]
            nav_c=np.r_[engine.CAPITAL,c.nav.to_numpy()[:-1]]
            sleeves=np.c_[c[pcol],c.reserve_pnl]/nav_c[:,None]-np.c_[a[pcol],a.reserve_pnl]/nav_a[:,None]
            components['overnight_open_cashflow']=sleeves.sum(axis=1)-np.sum(diff*mark,axis=1)
            components['fees']=a.cost.to_numpy()/nav_a-c.cost.to_numpy()/nav_c
            residual=c_ret-a_ret-sum(components.values())
            np.testing.assert_allclose(residual,0.,atol=2e-12,rtol=0.)
            components['residual']=residual
            if b==10:
                recon.append(pd.DataFrame(dict(route=k,reference=ref,date=a.date,**components)))
            for section,(sel,_) in windows.items():
                aa,cc=a_ret[sel],c_ret[sel]
                linkage=np.r_[1.,np.cumprod(1.+aa[:-1])]*np.r_[np.cumprod(1.+cc[:0:-1])[::-1],1.]
                linked={name:float(values[sel]@linkage) for name,values in components.items()}
                diff_total=float(np.prod(1.+cc)-np.prod(1.+aa))
                assert abs(diff_total-sum(linked.values()))<3e-11
                fees=components['fees'][sel]@linkage
                sleeves_linked=sleeves[sel].T@linkage
                assert abs(diff_total-sleeves_linked.sum()-fees)<3e-11
                memo={name:np.sum((delta[:,j]-delta[:,j-1])*mark,axis=1)[sel]@linkage
                      for j,name in [(1,'memo_momentum_all_assets'),(3,'memo_RV10_all_assets')]}
                rows.append(dict(route=k,reference=ref,bps=b,window=section,raw_cumulative_difference=diff_total,
                     compounding_bridge=diff_total-(cc-aa).sum(),**linked,**memo,
                     **{'actual_asset_'+x:v for x,v in zip(ASSETS,sleeves_linked,strict=True)}))
    csv(out/'return_attribution.csv',rows)
    csv(out/'daily_return_bridge_10bp.csv.gz',pd.concat(recon,ignore_index=True))
    return pd.DataFrame(rows)


def drawdowns(out,bank,windows,dates,data):
    rows=[]
    for k in (*CANDIDATES,*BENCHMARKS):
        r=bank[k,10,'Raw','regular','original']
        y=np.r_[1.,np.cumprod(1.+r)]
        dd=1.-y/np.maximum.accumulate(y)
        peak=0
        episodes=[]
        for i in range(1,len(y)):
            if dd[i]<=1e-12:
                if i-peak>1:
                    floor=peak+int(np.argmax(dd[peak:i]))
                    episodes.append((peak,floor,i))
                peak=i
        if peak<len(y)-1:
            episodes.append((peak,peak+int(np.argmax(dd[peak:])),None))
        benchmark=bank['SPY',10,'Raw','regular','original']
        ledger=data[k,10,'Raw','regular'][0]
        prior=np.r_[engine.CAPITAL,ledger.nav.to_numpy()[:-1]]
        sleeves=np.c_[ledger[['pnl_'+s for s in ASSETS[:-1]]],ledger.reserve_pnl,-ledger.cost]/prior[:,None]
        for rank,(a,b,c) in enumerate(sorted(episodes,key=lambda q:dd[q[1]],reverse=True)[:5],1):
            tags='|'.join(k for k in STRESS if windows[k][0][a:b].any())
            link=np.r_[1.,np.cumprod(1.+r[a:b-1])]
            pnl=sleeves[a:b].T@link
            assert abs(pnl.sum()+dd[b])<1e-11
            loss=ASSETS[int(np.argmin(pnl[:-1]))]
            rows.append(dict(route=k,rank=rank,peak=dates.iloc[max(a-1,0)],trough=dates.iloc[b-1],
                 recovered=dates.iloc[c-1] if c is not None else None,drawdown=dd[b],
                 level_to_max_allowed_excess=max(0.,dd[b]-.157748),
                 spy_same_episode_return=np.prod(1.+benchmark[a:b])-1.,periods=tags,
                 largest_asset_loss=loss,**dict(zip(ASSETS+('fees',),pnl,strict=True))))
    csv(out/'drawdown_attribution.csv',rows)
    return pd.DataFrame(rows)


def resampled_growth(a,b,block,yrs):
    # Block sums use the same circular indices as the full path bootstrap.
    # The tail diagnostics still use the sampled daily returns in their original order.
    n=len(a)
    lengths=np.minimum(block,n-np.arange(0,n,block))
    generator=np.random.default_rng(SEED+block)
    origins=generator.integers(0,n,size=(2000,len(lengths)))
    logs=np.log1p(np.stack([a,b]))
    cumulative=np.c_[np.zeros(2),np.tile(logs,2).cumsum(axis=1)]
    gross=(cumulative[:,origins+lengths]-cumulative[:,origins]).sum(axis=2)
    a1,b1=np.expm1(gross/yrs)
    a2,b2=np.expm1(gross)
    return dict(cagr_delta=a1-b1,total_return_delta=a2-b2)


def resample(out,bank,lookup,d,windows):
    ci=[]
    influence=[]
    yr=years(d)
    def compare(k,ref,b,t,mode,scope,blk):
        r=bank[k,b,t,mode,scope]
        q=bank[ref,b,t,mode,scope]
        details=ref=='A0' and b==10 and t=='Raw' and mode=='regular'
        sample=paired_blocks(r,q,blk,yr,details=True) if details else resampled_growth(r,q,blk,yr)
        for metric,draws in sample.items():
            lo,hi=np.quantile(draws,[.025,.975])
            ci.append(dict(route=k,reference=ref,bps=b,tier=t,mode=mode,scope=scope,metric=metric,block=blk,
                 draws=len(draws),seed=SEED+blk,effective_blocks=len(r)//blk,ci_low=lo,ci_high=hi,
                 positive_draw_fraction=np.mean(np.array(draws)>0.)))
    for k in CANDIDATES[1:]:
        for b,t,mode in [(5,'Raw','regular'),(10,'Raw','regular'),(20,'Raw','regular'),
                          (10,'Raw',MODES[1]),(10,'Raw',MODES[2]),(10,'ExAnte8','regular')]:
            for blk in (63,21,126):
                for ref in ('A0','CAP-'+k):
                    compare(k,ref,b,t,mode,'equal_risk',blk)
        for blk in (63,21,126):
            compare(k,'SPY',10,'Raw','regular','original',blk)
            if k in ('A3','A4'):
                compare(k,'A2',10,'Raw','regular','equal_risk',blk)
            if k=='A6':
                compare(k,'SPY40',10,'Raw','regular','equal_risk',blk)
        for mode in ('original','equal_risk'):
            r=bank[k,10,'Raw','regular',mode]
            ref='SPY' if mode=='original' else 'A0'
            q=bank[ref,10,'Raw','regular',mode]
            merit=np.log1p(r)-np.log1p(q)
            yy=[k for k,v in windows.items() if v[1]=='calendar_year']
            for kind,names in [('year',yy),('stress',STRESS)]:
                best=max(names,key=lambda name:merit[windows[name][0]].sum())
                for lab in names:
                    cut=windows[lab][0]
                    used=~cut
                    chance=yr*used.mean()
                    influence.append(dict(route=k,reference=ref,scope=mode,kind=kind,removed=lab,
                        greatest=lab==best,contribution=merit[cut].sum(),removed_sessions=cut.sum(),
                        remaining_cagr_delta=metrics.cagr(r[used],chance)-metrics.cagr(q[used],chance)))
    sam=pd.DataFrame(ci)
    inf=pd.DataFrame(influence)
    csv(out/'bootstrap_uncertainty.csv',sam)
    csv(out/'period_influence.csv',inf)
    return sam,inf


def crosschecks(out,m,bank,detail,windows):
    rows=[]
    rs,rq=m.returns[m.start:][:,EQ].T
    for k in (*CANDIDATES,*BENCHMARKS):
        yd=bank[k,10,'Raw','regular','original']
        for label in ('全期',*PERIODS):
            keep=windows[label][0]
            x=rs[keep]
            q=rq[keep]
            y=yd[keep]
            loading=np.cov(x,q,ddof=1)[0,1]/np.var(x,ddof=1)
            style=q-loading*x
            reg=np.column_stack([np.ones(len(y)),x,style])
            o=np.linalg.lstsq(reg,y,rcond=None)[0]
            rows.append(dict(route=k,window=label,n=len(x),qqq_spy_return_corr=np.corrcoef(x,q)[0,1],
                spy_beta=o[1],qqq_beyond_spy_loading=o[2],qqq_to_spy_style_mapping=loading,
                variation_explained=1.-np.sum((y-reg@o)**2)/np.sum((y-y.mean())**2),
                interpretation='historical price-based QQQ tilt, not orthogonal economic factors or causal alpha'))
    csv(out/'stock_style_regression.csv',rows)
    keys=['A0','A1','A2','A3','A4','A5','A6']
    base=detail[detail.route.eq('A0')].set_index('date')
    stats=[]
    for k in keys:
        selected=detail[detail.route.eq(k)].set_index('date')
        for date,r in selected.iterrows():
            eq={'SPY','QQQ','Equity'}
            base_winners=set(str(base.loc[date,'RV10_eligible']).split('|'))-{''}
            new=set(str(r.RV10_eligible).split('|'))-{''}
            group=lambda v:(v-eq)|({'Equity'} if v&eq else set())
            stats.append(dict(route=k,date=date,winners=r.RV10_winners,base_winners=len(base_winners),
                 group_membership_diff=group(base_winners)!=group(new),
                 stock_eligible_legs=len(new&eq),stock_weight_delta_RV10=r.rv10_SPY+r.rv10_QQQ-r.gold_SPY-r.gold_QQQ,
                 other_absolute_delta_RV10=sum(abs(getattr(r,f'rv10_{a}')-getattr(r,f'gold_{a}')) for a in ASSETS[1:5])))
    csv(out/'rv10_eligibility_comparison.csv',stats)


def gates(lookup,boots,influence):
    rows={}
    for k in CANDIDATES[1:]:
        def score(bps=10,scope='original',mode='regular',window='全期',tier='Raw'):
            return lookup[k,bps,tier,mode,scope,window]
        cur=score()
        eq=score(scope='equal_risk')
        frozen=lambda mode,ref:boots[(boots['mode'].eq('regular'))&boots.route.eq(k)&boots.scope.eq(mode)&
                           boots.reference.eq(ref)&boots.tier.eq('Raw')&boots.bps.eq(10)&boots.block.eq(63)&boots.metric.eq('cagr_delta')].iloc[0]
        stop=score(bps=20)
        spy_threshold=cur.cagr_vs_SPY_buy_hold>0. and cur.max_drawdown<=.157748
        tail=cur.daily_es95<=lookup['A0',10,'Raw','regular','original','全期'].daily_es95*1.05
        multi=sum(score(window=w).cagr_vs_SPY_buy_hold>0. for w in PERIODS)>=2
        stripped=influence[influence.route.eq(k)&influence.greatest&influence.kind.eq('year')]
        stripped_spy=stripped[stripped.reference.eq('SPY')].remaining_cagr_delta.iloc[0]>0.
        stripped_a0=stripped[stripped.reference.eq('A0')].remaining_cagr_delta.iloc[0]>0.
        both_delay=all(score(scope='equal_risk',mode=x).cagr_vs_A0>0. for x in MODES[1:])
        step2=dict(main=eq.cagr_vs_A0>=.003,cap=eq.cagr_vs_capital_matched_SPY>0.,
                   cost20=score(bps=20,scope='equal_risk').cagr_vs_A0>0.,
                   segments=sum(score(scope='equal_risk',window=w).cagr_vs_A0>0. for w in PERIODS)>=2,
                   remove_best_year=bool(stripped_a0),both_delay=both_delay)
        endpoint=frozen('original','SPY')
        interval=frozen('equal_risk','A0')
        interval_cap=frozen('equal_risk','CAP-'+k)
        level1=spy_threshold and stop.cagr_vs_SPY_buy_hold>0. and tail and multi and stripped_spy
        level2=all(step2.values())
        qualified=level1 and endpoint.ci_low>0. or level2 and interval.ci_low>0. and interval_cap.ci_low>0.
        route_status=('TERMINAL_PASS' if level1 else 'ENGINE_PASS') if qualified else 'PROVISIONAL' if level2 or level1 else 'NO_QUALIFIED_CANDIDATE'
        if k=='A6':
            route_status='STOCK_BUDGET_BOUNDARY_ONLY'
        rows[k]=dict(status=route_status,level1=bool(level1),level2=bool(level2),conditions_level2=step2,
             equal_delta=eq.cagr_vs_A0,capital_matched_delta=eq.cagr_vs_capital_matched_SPY,
             same_euler_delta=eq.cagr_vs_Euler_matched_SPY,ci63=[interval.ci_low,interval.ci_high],
             equal_spy_control_ci63=[interval_cap.ci_low,interval_cap.ci_high],
             spy_cagr_gap=max(0.,-cur.cagr_vs_SPY_buy_hold),drawdown_gap=max(0.,cur.max_drawdown-.157748),
             maximum_return_drag_to_keep_spy_lead=max(0.,cur.cagr_vs_SPY_buy_hold))
    winners=[k for k,o in rows.items() if o['status'] in ('TERMINAL_PASS','ENGINE_PASS')]
    candidate=max(winners,key=lambda k:(rows[k]['status']=='TERMINAL_PASS',rows[k]['equal_delta'])) if winners else None
    return rows,candidate


def run(out,m,books,guard,data,detail,match,protocol):
    d,windows=slices(m)
    bank,full,lookup,risk=score_paths(out,m,data,windows)
    exposures(out,m,data,bank,risk,lookup,match)
    crosschecks(out,m,bank,detail,windows)
    wealth=wealth_attribution(out,m,data,detail,bank,windows,guard)
    dd=drawdowns(out,bank,windows,d,data)
    boot,drop=resample(out,bank,lookup,d,windows)
    verdict,candidate=gates(lookup,boot,drop)
    js(out/'verdicts.json',dict(variants=verdict,candidate=candidate))
    front=full[full.bps.eq(10)&full.tier.eq('Raw')&full['mode'].eq('regular')&full.window.eq('全期')&
               full.route.isin((*CANDIDATES,*BENCHMARKS))].copy()
    rows=[]
    for _,z in front.iterrows():
        others=front[front.scope.eq(z.scope)]
        dom=others[(others.cagr.ge(z.cagr)&others.max_drawdown.le(z.max_drawdown))&
                   (others.cagr.gt(z.cagr)|others.max_drawdown.lt(z.max_drawdown))]
        rows.append(dict(route=z.route,scope=z.scope,cagr=z.cagr,max_drawdown=z.max_drawdown,frontier=dom.empty,
                         dominated_by='|'.join(dom.route)))
    csv(out/'effective_frontier.csv',rows)
    months=d.str[:7]
    market=pd.DataFrame(m.returns[m.start:,EQ],columns=['SPY','QQQ'])
    monthly=(1.+market).groupby(months).prod()-1.
    growth=monthly.QQQ.lt(monthly.SPY)&monthly.QQQ.lt(0.)
    growth_days=months.isin(monthly.index[growth]).to_numpy()
    growth_rows=[]
    for k in (*CANDIDATES,*BENCHMARKS):
        r=bank[k,10,'Raw','regular','original']
        vs=bank['A0',10,'Raw','regular','original']
        growth_rows.append(dict(route=k,definition='ex-post QQQ negative and lagging SPY calendar months, not a candidate gate',
          months=int(growth.sum()),days=int(growth_days.sum()),mean_daily_return=r[growth_days].mean(),
          mean_daily_delta_to_A0=(r[growth_days]-vs[growth_days]).mean()))
    csv(out/'growth_stress_diagnostic.csv',growth_rows)
    ledgers=[]
    executions=[]
    for (k,b,t,mode),(f,o,_) in data.items():
        if b==10 and (t=='Raw' and mode=='regular' or k in CANDIDATES):
            ledgers.append(f.assign(route=k,bps=b,tier=t,mode=mode))
        executions.append(o.assign(route=k,bps=b,tier=t,mode=mode))
    csv(out/'daily_ledger_10bp.csv.gz',pd.concat(ledgers,ignore_index=True))
    csv(out/'executions.csv.gz',pd.concat(executions,ignore_index=True))
    print('AW-X analysis complete',candidate,{k:o['status'] for k,o in verdict.items()},flush=True)
    from tools.market import all_weather_awx1_report as report

    report.render(out,m,front,wealth,boot,drop,dd,verdict,candidate,bank)
