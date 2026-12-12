"""AW-DR DR-2: six independent overlays on the frozen RB40 shadow."""
import argparse
import json
from dataclasses import replace
from itertools import combinations
from pathlib import Path

import numpy as np
import pandas as pd

from tools.market import all_weather_awdr as dr
from tools.market.all_weather_awdr_analysis import snapshots
from tools.market.all_weather_awx2_analysis import base_arrays,bridge_weights
from tools.market.all_weather_dest1_analysis import PERIODS,STRESS,paired_blocks,slices
from tools.market.all_weather_stage1r import csv,js,sha,years
from tools.market.all_weather_v21 import metrics,pipe_a

PIN='9873338b8db2837bebcfa00b0671c8c7ef406940'
REVIEW='AW-DR-DR01-REVIEW-9873338-v1'
OUT=dr.REPORT.parent/'dr-2'
CONTROLS=('A0','A6','RB40','SPY')
MODELS=('TV10','DOWN10','ASYM','SHOCK','TREND','CORR','DOWN9','DOWN11')
MATCHES=('STOCK','GROSS','CASH','BETA','VOL')
COL=['w_'+x for x in dr.ASSETS]
FEE=dr.COSTS
MODES=dr.MODES


def freeze(out,decision):
    z=json.loads(decision.read_text('utf8'))
    assert z['review_id']==REVIEW and z['evidence_commit_sha']==PIN and z['next_task']['authorization']=='AUTHORIZED'
    spec=dict(research_version='AW-DR@1.0.0',execution_protocol='1.0.1',decision=z,
      versions={x:f'awdr2-{x.lower()}@1.0.0' for x in MODELS},history=['2008-06-02','2026-11-30'],
      shadow='Frozen RB40 regular 10bp ledger for all risk signals. No variant NAV feedback. First realized shadow observation is at the start of the comparison.',
      scheduling='Freeze the next-open packet at the signal close. First update RB40 scheduled targets and original commodity guard, then multiply all noncash weights by the overlay. Between parent orders a changed scale uses prior-close frozen shadow holdings. Unchanged scale and no parent order imply no additional transaction. No rounding band.',
      risk='Total volatility uses the sample 63-day standard deviation times sqrt(252). DOWN uses the full-window non-demeaned loss square average and sqrt(504). Equity order targets capped at 65% with proportional scaling of the two equity holdings. Actual close weights audited separately.',
      state_machines='SHOCK enters on strict 5-day loss and restores on strict 10-day positive return. For an already protected interval restoration takes precedence. TREND compares completed NAV to its including-current 126 close mean, equality/missing reset consecutive counters. CORR follows Planning exactly. ASYM retains last valid exposure on an invalid window.',
      static='One frozen retrospective stock/gross/cash/Beta/vol comparator per mechanism. Monthly fixed capital weights in RB40 full-history mean risky composition, with BIL receiving the residual. Same actual beta and volatility are matched independently and residuals disclosed. Fits minimize exposure error only. GROSS and CASH are algebraic complements.',
      events='A complete episode joins contiguous settings below one. 5-session non-overlapping pre and post windows clipped by adjacent episodes. Compare at the entry and recovery opens, with explicit overnight PnL. Loss avoided and upside missed use the signed gross risky sleeve difference conditioned on the shadow risky PnL sign. Beta/vol matches are descriptive.',
      episode_labels='Success: positive net episode contribution and positive losses avoided. Wrong cut: negative net contribution. Low entry: opening level within 1% of the episode low. Fast rebound: parent gains at least 3% in the first five reduced-risk sessions. Long cut: at least 21 sessions. Labels can overlap.',
      inference='Only DOWN10 can be a candidate. Paired 21/63/126 day blocks, 2,000 draws and inherited seed. Bonferroni descriptive intervals for eight DOWN10 contrasts. Annual prior-known policies have no refitting. Max contributor removal is accounting, with no spliced drawdowns.')
    spec=json.loads(json.dumps(spec))
    p=out/'protocol.json'
    if p.exists():assert json.loads(p.read_text('utf8'))==spec
    else:js(p,spec)
    return spec


def machine(enter,leave,valid,n):
    scale=np.ones(len(enter))
    active=False
    count=0
    for i,(go,stop,ok) in enumerate(zip(enter,leave,valid,strict=True)):
        if not ok:
            count=0
        elif active:
            count=count+1 if stop else 0
            if count>=n:active=False;count=0
        elif go:
            active=True
        scale[i]=.75 if active else 1.
    return scale


def signals(m,f):
    n=len(m.dates)
    r=pd.Series(np.r_[np.full(m.start,np.nan),metrics.returns(f)])
    vol=r.rolling(63,min_periods=63).std()*np.sqrt(252.)
    neg=r.clip(upper=0.)**2
    down=np.sqrt(504*neg.rolling(63,min_periods=63).mean())
    share=neg.rolling(63,min_periods=63).sum()/(r**2).rolling(63,min_periods=63).sum()
    vol_scale=(.1/vol).clip(upper=1.).ffill().fillna(1.).to_numpy()
    result={'TV10':vol_scale,'ASYM':pd.Series(np.where(vol.notna(),np.where(share.ge(.6)&vol.gt(.1),vol_scale,1.),np.nan)).ffill().fillna(1.).to_numpy()}
    for k,th in [('DOWN9',.09),('DOWN10',.10),('DOWN11',.11)]:
        result[k]=(th/down).clip(upper=1.).ffill().fillna(1.).to_numpy()
    r5=np.expm1(np.log1p(r).rolling(5).sum())
    r10=np.expm1(np.log1p(r).rolling(10).sum())
    result['SHOCK']=machine(r5.lt(-.04),r10.gt(0.),r5.notna(),1)
    nav=pd.Series(np.r_[np.full(m.start-1,np.nan),1.,f.nav.to_numpy()/f.nav.iloc[0]*(1.+r.iloc[m.start])])
    sma=nav.rolling(126,min_periods=126).mean()
    low=nav.lt(sma).rolling(2).sum().eq(2)
    result['TREND']=machine(low,nav.gt(sma),sma.notna(),3)
    sleeves=pd.DataFrame(np.c_[.5*(m.returns[:,0]+m.returns[:,5]),m.returns[:,1:5]])
    corr_terms=[sleeves[i].rolling(63,min_periods=63).corr(sleeves[j]) for i,j in combinations(range(5),2)]
    corr=pd.concat(corr_terms,axis=1).replace([np.inf,-np.inf],np.nan).mean(axis=1,skipna=False)
    corr=corr.where(sleeves.rolling(63,min_periods=63).var().gt(0.).all(axis=1)).clip(-1.,1.)
    threshold=corr.shift(1).rolling(252,min_periods=252).quantile(.80,interpolation='linear')
    result['CORR']=machine(corr.gt(threshold),corr.lt(threshold),corr.notna()&threshold.notna(),3)
    assert all(len(v)==n and ((v>=0)&(v<=1)).all() for v in result.values())
    return result,pd.DataFrame(dict(date=m.dates,shadow_return=r,total_vol=vol,downside=down,downside_share=share,
        parent_nav=nav,trend_sma=sma,shock_return_5=r5,recovery_return_10=r10,corr=corr,corr_q80=threshold,**result))


def scaled_book(m,frame,packets,scales):
    relative=frame[COL[:-1]].to_numpy()
    positions={}
    last=1.
    for t in range(m.start-1,len(m.dates)):
        scale=scales[t]
        if t in packets or scale!=last:
            parent=packets[t][0] if t in packets else relative[t-m.start]
            order=scale*parent.copy()
            mass=order[dr.EQ].sum()
            if mass>.65:order[dr.EQ]*=.65/mass
            positions[t]=order
        last=scale
    return positions


def moment(r,w,spy,rf):
    beta=np.cov(r-rf,spy-rf,ddof=1)[0,1]/np.var(spy-rf,ddof=1)
    return dict(STOCK=float(w[:,dr.EQ].sum(axis=1).mean()),GROSS=float(1.-w[:,-1].mean()),
                CASH=float(w[:,-1].mean()),BETA=float(beta),VOL=float(r.std(ddof=1)*np.sqrt(252.)))


def static_matches(m,bank,blank):
    rf=m.cash_returns[m.start:]
    mkt=metrics.returns(bank['SPY',10,'regular'][0])
    parent=bank['RB40',10,'regular'][0][COL[:-1]].mean().to_numpy(copy=True)
    parent/=parent.sum()
    y=m.returns[m.start:]@parent
    cap=min(1.,.65/parent[dr.EQ].sum())
    grid=np.linspace(0.,cap,1001)
    r=rf[None,:]+grid[:,None]*(y-rf)
    model={'STOCK':grid*parent[dr.EQ].sum(),'GROSS':grid,'CASH':1.-grid,
           'BETA':(np.cov(y-rf,mkt-rf)[0,1]/np.var(mkt-rf,ddof=1))*grid,'VOL':r.std(axis=1,ddof=1)*np.sqrt(252.)}
    entries=[]
    books={}
    for k in MODELS[:6]:
        f=bank[k,10,'regular'][0]
        observed=moment(metrics.returns(f),f[COL].to_numpy(),mkt,rf)
        for key in MATCHES:
            if key=='CASH':
                name=f'{k}-STATIC-CASH'
                books[name]=books[f'{k}-STATIC-GROSS']
                entries.append(dict(variant=k,control=name,metric=key,actual_target=observed[key]))
                continue
            name=f'{k}-STATIC-{key}'
            step=float(grid[np.argmin(abs(model[key]-observed[key]))])
            target=float(observed[key])
            for _ in range(2):
                book={t:step*parent for t in m.month_ends}
                f,_,_,_=dr.x1.replay(m,name,book,blank,10)
                actual=moment(metrics.returns(f),f[COL].to_numpy(),mkt,rf)[key]
                slope=float(model[key][-1]-model[key][0])/cap
                if abs(slope)>1e-12:
                    step=float(np.clip(step+(target-actual)/slope,0.,cap))
            books[name]={t:step*parent for t in m.month_ends}
            entries.append(dict(variant=k,control=name,metric=key,actual_target=target))
    return books,entries


def run(out,decision):
    spec=freeze(out,decision)
    js(out/'control_clarification.json',dict(
        purpose='Separate timing from lower average exposure with an unchanged RB40 composition path.',
        design='Constant gross scalar using full-sample 10bp mean cash of DOWN10. Fit cash only, keep the same scalar in all three costs and delays. CASH is an exact alias of GROSS.',
        timing='Added as a descriptive isolation check after initial tabulation. The authorized mechanisms, thresholds and promotion gates are unchanged.',
        statistics='One fixed RB40-scale contrast replaces the duplicate CASH alias in the eight-contrast family.'))
    origin=dr.REPORT
    frozen=json.loads((origin/'manifest.sha256.json').read_text('utf8'))
    for n in ('strategy_comparison.csv','daily_nav_all.csv.gz'):
        assert sha(origin/n)==frozen['files'][n],n
    for p,h in frozen['sources'].items():assert sha(dr.ROOT/p)==h,p
    m,base,guard=dr.x2.load_frozen()
    books,flags,_=dr.make_books(m,base,guard)
    blank=np.zeros(len(m.dates),dtype=bool)
    bank={}
    for k in CONTROLS:
        for b in FEE:dr.ledger_one(k,books[k],flags[k],m,b,bank)
    from_disk=pd.read_csv(origin/'daily_nav_all.csv.gz').query('route in @CONTROLS')
    bound=0.
    for (k,b,mode),f in from_disk.groupby(['route','bps','mode']):
        a=bank[k,b,mode][0]
        assert a.date.tolist()==f.date.tolist()
        bound=max(bound,float(np.max(abs(a.nav.to_numpy()-f.nav.to_numpy()))))
    assert len(from_disk)==36*(len(m.dates)-m.start) and bound<2e-7
    js(out/'baseline_reproduction.json',dict(status='PASS',paths=36,max_nav_error_usd=bound))
    factors,trace=signals(m,bank['RB40',10,'regular'][0])
    prefix=[]
    for date in ('2009-03-12','2018-02-06','2022-06-14','2025-04-09'):
        end=m.dates.index(date)+1
        shadow=bank['RB40',10,'regular'][0].iloc[:end-m.start]
        clipped=replace(m,dates=m.dates[:end],returns=m.returns[:end])
        short,_=signals(clipped,shadow)
        for k in MODELS:
            err=float(np.max(np.abs(factors[k][:end]-short[k])))
            assert err<1e-14,(date,k,err)
            prefix.append(dict(date=date,route=k,scale_residual=err))
    csv(out/'prefix_checks.csv',prefix)
    csv(out/'risk_state_daily.csv',trace.iloc[m.start-1:])
    for b in FEE:
        parent,_,orders,_=dr.x1.replay(m,'RB40',books['RB40'],guard,b)
        for k in MODELS:
            dr.ledger_one(k,scaled_book(m,parent,orders,factors[k]),blank,m,b,bank)
    controls,design=static_matches(m,bank,blank)
    for k,v in controls.items():
        for b in FEE:
            for mode in ('regular',):
                f,o,_,e=dr.x1.replay(m,k,v,blank,b)
                bank[k,b,mode]=(f,o,e)
    name='DOWN10-RB40-FIXED-SCALE'
    desired=bank['DOWN10',10,'regular'][0].w_BIL.mean()
    lo,hi=0.,1.
    parent,_,orders,_=dr.x1.replay(m,'RB40',books['RB40'],guard,10)
    for _ in range(17):
        step=(lo+hi)*.5
        fixed=scaled_book(m,parent,orders,np.full(len(m.dates),step))
        f,_,_,_=dr.x1.replay(m,name,fixed,blank,10)
        if f.w_BIL.mean()>desired:lo=step
        else:hi=step
    fraction=(lo+hi)*.5
    for b in FEE:
        parent,_,orders,_=dr.x1.replay(m,'RB40',books['RB40'],guard,b)
        fixed=scaled_book(m,parent,orders,np.full(len(m.dates),fraction))
        dr.ledger_one(name,fixed,blank,m,b,bank)
    design.append(dict(variant='DOWN10',control=name,metric='CASH',actual_target=desired,constant_risky_scale=fraction))
    check_and_report(out,m,bank,design,factors,spec)


def events(out,m,bank,scales):
    parent=bank['RB40',10,'regular'][0]
    pr,pnl,_,_=base_arrays(parent)
    rows=[]
    for k in MODELS:
        f,o,_=bank[k,10,'regular']
        r,a,_,_=base_arrays(f)
        q=(scales[k][m.start-1:-1]<1.) # scale at previous close, used at this open
        i=np.flatnonzero(np.r_[q[0],q[1:]&~q[:-1]])
        j=np.flatnonzero(np.r_[q[:-1]&~q[1:],q[-1]])+1
        delta=a-pnl
        assert len(i)==len(j)
        for ix,(lo,hi) in enumerate(zip(i,j,strict=True)):
            e=slice(lo,hi)
            # Reconcile the compounded gap, rather than summing daily differences.
            weights=bridge_weights(pr[e],r[e])
            linked=delta[e].T@weights
            expected=np.prod(1.+r[e])-np.prod(1.+pr[e])
            np.testing.assert_allclose(linked.sum(),expected,atol=4e-12,rtol=0.)
            gross_risky=(delta[e,:-2].sum(axis=1))*weights
            parent_risky=pnl[e,:-2].sum(axis=1)
            saved=gross_risky[parent_risky<0].sum()
            missed=-gross_risky[parent_risky>0].sum()
            pre=max(0,lo-5,j[ix-1] if ix else 0)
            post=min(len(r),hi+5,i[ix+1] if ix+1<len(i) else len(r))
            before=np.prod(1.+pr[pre:lo])-1.
            open_equity=parent.nav.iloc[lo-1] if lo else 1e5
            date=m.start+lo
            w=parent[COL].iloc[lo-1].to_numpy() if lo else np.r_[np.zeros(6),1.]
            overnight=np.r_[m.opens[date]/m.closes[date-1]-1.,m.bill_open[date]/m.bill_close[date-1]-1.]
            gap=float(w@overnight)
            middle=lo>0 and hi<len(r)
            rows.append(dict(route=k,episode=ix+1,start_open=f.date.iloc[lo],signal_date=m.dates[date-1],
                restore_open=f.date.iloc[hi] if hi<len(r) else '',days=hi-lo,complete=middle,
                pre_signal_parent_return=before,signal_to_open_parent_return=gap,
                avoided_downside=saved,missed_upside=missed,
                post_parent_return=np.prod(1.+pr[hi:post])-1.,post_variant_return=np.prod(1.+r[hi:post])-1.,
                cost_increment=-linked[-1],BIL_carry_increment=linked[-2],event_net_gap=expected,
                success=bool(expected>0 and saved>0),wrong_cut=bool(expected<0),
                low_entry=bool(open_equity*(1.+gap)<=1.01*parent.nav.iloc[lo:hi].min()),
                fast_rebound=bool(missed>0 and np.prod(1.+pr[lo:min(hi,lo+5)])>=1.03),long_cut=bool(hi-lo>=21)))
        orders=o.copy()
        orders['route']=k
        orders['risk_scale']=orders.signal_date.map(dict(zip(m.dates,scales[k],strict=True)))
        orders['risk_transition']=orders.risk_scale.diff().fillna(0.)
        csv(out/f'executions_{k.lower()}_10bp.csv',orders)
    ev=pd.DataFrame(rows)
    csv(out/'protection_event_attribution.csv',ev)
    return ev


def check_and_report(out,m,bank,design,scales,spec):
    d,windows=slices(m)
    cov=np.stack([pipe_a.estimate(np.c_[m.returns,m.cash_returns],t) for t in range(m.start,len(m.dates))])
    labels={k[0]:('STATIC' if '-STATIC-' in k[0] else 'OVERLAY' if k[0] in MODELS else 'FROZEN') for k in bank}
    raw,f,_=snapshots(out,m,bank,labels,cov,d,windows)
    # Every overlay stock order is constrained, even when the parent holdings have drifted.
    assert f.loc[f.family.eq('OVERLAY'),'max_order_equity'].le(.6500000001).all()
    mret=raw['SPY',10,'regular']
    rf=m.cash_returns[m.start:]
    for q in design:
        frame=bank[q['control'],10,'regular'][0]
        a=moment(metrics.returns(frame),frame[COL].to_numpy(),mret,rf)
        q['actual_match']=a[q['metric']]
        q['residual']=q['actual_match']-q['actual_target']
    csv(out/'static_matching.csv',design)
    ev=events(out,m,bank,scales)
    lookup=f.set_index(['route','bps','mode','window'])
    fixed_name='DOWN10-RB40-FIXED-SCALE'
    anchors=['A0','RB40','TV10',*(f'DOWN10-STATIC-{k}' for k in MATCHES if k!='CASH'),fixed_name]
    stats=[]
    focus=raw['DOWN10',10,'regular']
    for ref in anchors:
        b=raw[ref,10,'regular']
        for n in (21,63,126):
            z=paired_blocks(focus,b,n,years(d),details=True)
            for measure,values in z.items():
                lo,hi=np.quantile(values,[.025,.975])
                l,h=np.quantile(values,[.025/len(anchors),1-.025/len(anchors)])
                stats.append(dict(reference=ref,block=n,measure=measure,draws=len(values),ci_low=lo,ci_high=hi,
                                  familywise_low=l,familywise_high=h,family_size=len(anchors)))
    boots=pd.DataFrame(stats)
    csv(out/'bootstrap.csv',boots)
    deltas=np.log1p(focus)-np.log1p(raw['A0',10,'regular'])
    removed=[]
    for family,names in [('year',[k for k,v in windows.items() if v[1]=='calendar_year']),('pressure',STRESS)]:
        top=max(names,key=lambda k:deltas[windows[k][0]].sum())
        for k in names:
            cut=windows[k][0]
            sel=~cut
            age=years(d)*sel.mean()
            removed.append(dict(kind=family,window=k,max_positive=k==top,linked_log_delta=deltas[cut].sum(),
                remaining_delta=metrics.cagr(focus[sel],age)-metrics.cagr(raw['A0',10,'regular'][sel],age)))
    csv(out/'leaveout.csv',removed)
    q=lambda k,b=10,e='regular',w='全期':lookup.loc[(k,b,e,w)]
    a,z,spy=q('A0'),q('DOWN10'),q('SPY')
    primary=float(boots.query('reference=="A0" and block==63 and measure=="cagr_delta"').familywise_low.iloc[0])
    # Replicate DR-1's neighborhood test relative to A0.
    neighbor=[q(k).cagr-a.cagr for k in ('DOWN9','DOWN11')]
    gates=dict(drawdown=z.max_drawdown<=dr.DD,ES95=z.daily_es95<=1.05*a.daily_es95,cagr=z.cagr>a.cagr,
            cost20=q('DOWN10',20).cagr>q('A0',20).cagr,
            two_delays=all(q('DOWN10',10,k).cagr>q('A0',10,k).cagr for k in MODES[1:]),
            segments=sum(q('DOWN10',w=k).cagr>q('A0',w=k).cagr for k in PERIODS)>=2,
            neighborhood=min(neighbor)>=-.0015 and max(neighbor)>0.,
            leaveouts=all(v['remaining_delta']>0 for v in removed if v['max_positive']),
            adjusted_lower_bound=primary>0.,orders=z.max_order_equity<=.6500000001)
    complete=ev.query('complete and route=="DOWN10"')
    evsum=complete[['avoided_downside','missed_upside','cost_increment','BIL_carry_increment','event_net_gap']].sum()
    main=f.query('window=="全期" and bps==10 and mode=="regular"').copy()
    old=pd.read_csv(dr.REPORT/'strategy_comparison.csv').query('window=="全期" and bps==10 and mode=="regular" and family!="HISTORICALLY_MATCHED_STATIC"')
    eligible=pd.concat([old,main[main.route.isin(MODELS)]],ignore_index=True)
    main['nondominated']=[not bool((eligible.cagr.ge(s.cagr)&eligible.max_drawdown.le(s.max_drawdown)&
         (eligible.cagr.gt(s.cagr)|eligible.max_drawdown.lt(s.max_drawdown))).any()) for s in main.itertuples()]
    frontier=main[main.route.isin(MODELS)&main.nondominated].route.tolist()
    res=dict(stage_candidate='DOWN10' if all(gates.values()) else None,
      final_candidate='DOWN10' if all(gates.values()) and z.cagr>=spy.cagr and z.calmar>=dr.CALMAR else None,
      gates={k:bool(v) for k,v in gates.items()},complete_events=len(complete),min_event_gate=len(complete)>=8,
      event_sums={k:float(v) for k,v in evsum.items()},adjusted_low_vs_A0=primary,
      historical_frontier_extended=bool(frontier),new_historical_frontier_points=frontier,
      down10_beats_a6_at_drawdown_gate=bool(z.cagr>q('A6').cagr and z.max_drawdown<=dr.DD),
      main={k:{c:float(q(k)[c]) for c in ('cagr','max_drawdown','volatility','daily_es95','calmar','stock_weight','BIL')}
            for k in (*CONTROLS,*MODELS,*[f'DOWN10-STATIC-{x}' for x in MATCHES],fixed_name)})
    js(out/'verdict.json',res)
    csv(out/'historical_frontier.csv',main)
    for b in FEE:
        parts=[]
        for (k,fee,mode),(ledger,_,_) in bank.items():
            if fee==b:parts.append(ledger[['date','nav','cost','turnover',*COL]].assign(route=k,mode=mode))
        csv(out/f'daily_nav_holdings_{b}bp.csv.gz',pd.concat(parts,ignore_index=True))
    from tools.market.all_weather_awdr2_report import render
    render(out,res)


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--out',type=Path,default=OUT)
    ap.add_argument('--decision',type=Path,default=OUT/'planning-decision.json')
    args=ap.parse_args()
    args.out.mkdir(parents=True,exist_ok=True)
    run(args.out,args.decision)


if __name__=='__main__':main()
