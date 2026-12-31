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
    for orig,k,removal in [
        ('XA','XH','撤销续期'),('XB','XA','取消漂移区别'),('XC','XB','去回吐'),('XC','XC5','回吐中取消漂移区别'),('XC5','XC6','回吐中去续期'),
        ('XC','XC3','只在月末确认'),('XC','XL3','撤销第二档'),('XC','XH','撤销新增三层'),
        ('XA','XL1','去趋势'),('XA','XL2','去浮盈'),('XA','XA4','去全部续期过滤'),
        ('XB','XL4','取消漂移续期'),('XB','XL6','漂移去浮盈'),('XB','XB2','主动恢复原比例'),('XB','XB3','漂移恢复原比例'),
        ('XH','XN','取消首月暂留'),('X1','XN','旧版取消全部暂留'),('XB','XL5','首月等比替代')]:
        same_target=eq(tg,['signal','raw_DBC']+SY,k,orig)
        same_order=eq(tx,['mode','signal','execution','kind','fee']+SY,k,orig)
        same_net=all(np.allclose(net[k+'_'+m],net[orig+'_'+m],atol=1e-12,rtol=0) for m in costs)
        decmatch=eq(decday,['date','equity','cash','receivable']+SY,k,orig) and eq(decord,['signal','execution','asset','shares','qty','fee'],k,orig)
        ch={f:sub.loc[(k,'regular'),f]-sub.loc[(orig,'regular'),f] for f in ['cagr','max_drawdown','sharpe','calmar','sortino','turnover']}
        left,right=sub.loc[orig],sub.loc[k]
        excess=(right.cagr-left.cagr).min()
        extra=(right.max_drawdown-left.max_drawdown).max()
        tail=(right.daily_es95/left.daily_es95-1).max()
        approximate=excess>=-.001 and extra<=.001 and tail<=.02 and ch['turnover']<=1e-10
        checks.append(dict(worst_return_change=excess,worst_extra_dd=extra,worst_extra_es=tail,near=bool(approximate),parent=orig,simpler=k,removed=removal,**ch,same_targets=same_target,same_trades=same_order,same_daily=same_net,
            same_december=decmatch,lossless=bool(same_target and same_order and same_net and decmatch),max_nav_gap=abs(day[k]-day[orig]).max()))
    save(out/'ablation.csv',checks)
    st=read(out/'states.csv.gz')
    totals=[]
    for k in versions:
        x=tg[tg.key==k];s=st[st.key==k]
        assert list(s.loc[s.rebalance==1,'decision'])==list(x.signal)
        assert (x.BIL+x.DBC>=x.raw_DBC-1e-8).all()
        assert (x.stock_rc<=x.limit+2e-9).all()
        if k!='S01':assert (x.loc[x.guard==1,'DBC']==0.).all()
        assert (x.withdrawn<=x.nominal_extra+1.e-10).all()
        assert np.isfinite(x.cash_effect.values).all() and (x.nominal_extra>=0).all()
        scale=s.scale.to_numpy()
        equity=s.shadow.to_numpy()
        state=np.zeros(len(scale))
        for j in range(10,len(state)):
            fast=equity[j]<.97*equity[j-5]
            both=equity[j]>equity[j-10] and equity[j-1]>equity[j-11] if j>10 else False
            if fast:state[j]=1
            elif both and equity[j-1]>=.97*equity[j-6]:state[j]=0
            else:state[j]=state[j-1]
        assert np.array_equal(1-state*.25,scale)
        totals.append(dict(key=k,actions=len(x),acute_days=int((scale<1).sum()),protection_events=len(episode.spans(scale<1)),
            max_cap_excess=(x.stock_rc-x.limit).max(),min_headroom=(x.DBC+x.BIL-x.raw_DBC).min(),
            extra_clock=x.extra_clock.sum(),stage_signals=s.trigger.sum()))
    save(out/'constraints.csv',totals)
    # Factorial split vs ordinary 50/50 retention, plus stop/rebalance interactions.
    inter=[]
    for m in costs:
        f=lambda k:np.log1p(net[k+'_'+m].values).sum()/years(net.date.values)
        for src,l,r,joint in [('XA','XB2','XB3','XB'),('XA','XB','XC5','XC'),('XH','XA','XC6','XC5')]:
            b,c,h,r2=map(f,[src,l,r,joint])
            inter.append(dict(mode=m,base=src,first=l,second=r,combo=joint,first_delta=c-b,second_delta=h-b,interaction=r2-c-h+b,total=r2-b))
    save(out/'interaction.csv',inter)
    print('PASS',len(screen),'accounts',len(checks),'simplifications',sum(i['lossless'] for i in checks),'lossless')
if __name__=='__main__':
    cli=argparse.ArgumentParser();cli.add_argument('--out',type=Path,default=base/'replay')
    review(cli.parse_args().out)
