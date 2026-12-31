"""Score historical-only decisions before appending separate December differences."""
from optimize import *
def review(out):
    table=lambda f:read(out/(f+'.csv'))
    sub=table('results').set_index(['key','mode'])
    w=table('windows').set_index(['key','window'])
    b=table('bootstrap').query('block==63').set_index('key')
    mo=table('matched').set_index(['key','mode','match'])
    yr=table('leave_out')
    events=table('episodes')
    day=table('nav')
    ref=sub.loc['X1']
    high=ref.loc['regular']
    screen=[]
    for k,cfg in V.iterrows():
        r=sub.loc[k];x=r.loc['regular']
        rec=dict(key=k,round=cfg['round'],name=cfg['name'],version=cfg.version,role=cfg.role,cagr=x.cagr,mdd=x.max_drawdown,
            es=x.daily_es95,sharpe=x.sharpe,sortino=x.sortino,calmar=x.calmar,turnover=x.turnover,vol=x.volatility,beta=x.beta,
            max_dd_stress=r.max_drawdown.max(),all5_risk=bool(r.max_drawdown.max()<=.1 and r.daily_es95.max()<=.0125856),
            goal=bool(x.cagr>=.15 and x.max_drawdown<=.1),terminal=x.terminal)
        if k!='X1':
            delta=r.cagr-ref.cagr
            rec.update({'delta_'+m:v for m,v in delta.items()})
            scopes=['2008-15','2016-20','2021起']
            best=lambda t:yr[(yr.key==k)&(yr.scope==t)].nlargest(1,'contribution').iloc[0]
            y=best('year');f=best('fixed');ev=events[events.key==k];idx=ev.log_diff.idxmax()
            rec.update(positive_segments=sum(w.loc[(k,c),'cagr']>w.loc[('X1',c),'cagr']+1e-12 for c in scopes),
                equal_vol=mo.loc[(k,'regular','vol'),'delta'],equal_cash=mo.loc[(k,'regular','funds'),'delta'],
                best_year=y.period,without_year=y.remaining_wealth,best_window=f.period,without_window=f.remaining_wealth,
                best_episode=ev.loc[idx,'entry'],without_episode=np.expm1(ev.loc[idx,'remaining_log']),
                events_better=(ev.log_diff>1e-10).sum(),events_worse=(ev.log_diff< -1e-10).sum(),
                adj_lower=b.loc[k,'adj_lo'],adj_upper=b.loc[k,'adj_hi'])
            rec['independent_gain']=bool(k!='S01' and cfg.role!='control' and delta.min()>0 and rec['positive_segments']>=2 and min(
                rec[z] for z in ('equal_vol','without_year','without_window','without_episode','adj_lower'))>0)
        screen.append(rec)
    save(out/'screen.csv',screen)
    tg=table('targets');tx=read(out/'orders.csv.gz')
    net=read(out/'returns.csv.gz')
    decday=table('dec_daily');decord=table('dec_trades')
    def eq(table,keys,a,b):
        x,y=[table.loc[table.key==u,keys].reset_index(drop=True) for u in (a,b)]
        if not x.shape==y.shape:return False
        for col in keys:
            if x[col].dtype.kind in 'fiu':
                if not np.allclose(x[col],y[col],rtol=0,atol=1e-10):return False
            elif not x[col].equals(y[col]):return False
        return True
    checks=[]
    for orig,k,removal in [('XR3D','XR3','去承接'),('XR3D','XR2','去缓跌'),('XR3C','XR3','去双强'),('XR2','XR1D','去股票恢复'),
      ('XR2A','X1','去强防御全额及股票恢复'),('XR2','X1','去强防御半额及股票恢复'),('XR1','X1','去双强半额'),
      ('XR3','XL1','去急跌'),('XR3','X1','去缓跌'),('X1','XL2','去急跌'),('XR3','XL3','三档缩成一档'),('XL3','XL4','单线再去急跌'),
      ('XR2','XL5','仅半年防御动量'),('XR1','XL6','仅半年强势动量')]:
        same_target=eq(tg,['signal','raw_DBC']+SY,k,orig)
        same_order=eq(tx,['mode','signal','execution','kind','fee']+SY,k,orig)
        same_net=all(np.allclose(net[k+'_'+m],net[orig+'_'+m],atol=1e-12,rtol=0) for m in costs)
        decmatch=eq(decday,['date','equity','cash','receivable']+SY,k,orig) and eq(decord,['signal','execution','asset','shares','qty','fee'],k,orig)
        ch={f:sub.loc[(k,'regular'),f]-sub.loc[(orig,'regular'),f] for f in ['cagr','max_drawdown','sharpe','calmar','sortino','turnover']}
        checks.append(dict(parent=orig,simpler=k,removed=removal,**ch,same_targets=same_target,same_trades=same_order,same_daily=same_net,
            same_december=decmatch,lossless=bool(same_target and same_order and same_net and decmatch),max_nav_gap=abs(day[k]-day[orig]).max()))
    save(out/'ablation.csv',checks)
    st=read(out/'states.csv.gz')
    index=st[st.key=='XR3'].reset_index(drop=True)
    assert np.array_equal(index.rebalance,st[st.key=='XR3E'].rebalance.values)
    # Signal/execution mapping and independent transfer checks on each action.
    totals=[]
    for k in versions:
        x=tg[tg.key==k];s=st[st.key==k]
        assert list(s.loc[s.rebalance==1,'decision'])==list(x.signal)
        assert (x.used<=x.available+1e-9).all() and (x.used>=-1.e-9).all()
        assert (x[x.used>1e-10].variance_limit+1e-12>=x[x.used>1e-10].var_final).all()
        assert (x.BIL+x.DBC>=x.raw_DBC-1e-8).all()
        np.testing.assert_allclose(x[['extra_'+c for c in SY[:6]]].sum(axis=1),x.used,atol=1e-10)
        assert (x.stock_rc<=x.limit+2e-9).all()
        if k!='S01':assert (x.loc[x.guard==1,'DBC']==0.).all()
        totals.append(dict(key=k,actions=len(x),risk_clock=int((s.clock<1).sum()),slow_days=int((s.slow>0).sum()),
            deep_days=int((s.slow==3).sum()),active_transfers=int((x.used>1e-9).sum()),
            max_cap_excess=(x.stock_rc-x.limit).max(),min_headroom=(x.DBC+x.BIL-x.raw_DBC).min()))
    save(out/'constraints.csv',totals)
    print('PASS',len(screen),'accounts',len(checks),'simplifications',sum(i['lossless'] for i in checks),'lossless')
if __name__=='__main__':
    cli=argparse.ArgumentParser();cli.add_argument('--out',type=Path,default=base/'replay')
    review(cli.parse_args().out)
