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
        ('X1','XL1','移除延后卖出'),('XL1','XL2','取消年度切换，固定防御轮动'),
        ('XL2','XL3','独立影子替代旧影子'),('X1','XL3','同时取消延后和年度依赖'),
        ('XA3','XL4','纯常驻换独立影子'),('XB','XL5','只看半年趋势'),
        ('XC','XL6','压力约束去年度和延后依赖'),('XL6','XL3','移除压力限制'),
        ('XB','XA','移除趋势'),('XC','XC3','移除同比降仓'),('XC','XC4','移除长转中'),
        ('XC','X1','移除压力约束'),('XC7','XB','趋势底仓移除压力约束'),
        ('XC7','XC6','移除趋势倾斜'),('XC6','XC','移除常驻仓')]:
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
        np.testing.assert_allclose(x[SY].values@SHOCK[0],x.final_loss,atol=1e-10)
        if V.loc[k,'stress'] in ['all','cash','both']:
            assert x.final_loss.max()<V.loc[k,'budget']+1e-9
        if V.loc[k,'stress']=='all':assert x.worst.max()<=V.loc[k,'budget']+1e-9
        if V.loc[k,'mix']>0:
            assert x.erc_error.max()<1e-8 and x.rb_equity.max()<=.60+1e-10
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
            max_rate_loss=x.final_loss.max(),peak_stress=x.worst.max(),erc_error=x.erc_error.max()))
    save(out/'constraints.csv',totals)
    # Additive decomposition of the interaction on net log returns.
    inter=[]
    for m in costs:
        f=lambda k:np.log1p(net[k+'_'+m].values).sum()/years(net.date.values)
        for core,plus in [('XA','XC6'),('XB','XC7')]:
            b,c,h,r=map(f,['X1',core,'XC',plus])
            inter.append(dict(mode=m,core=core,combo=plus,base_shift=c-b,stress=h-b,interaction=r-c-h+b,total=r-b))
    save(out/'interaction.csv',inter)
    print('PASS',len(screen),'accounts',len(checks),'simplifications',sum(i['lossless'] for i in checks),'lossless')
if __name__=='__main__':
    cli=argparse.ArgumentParser();cli.add_argument('--out',type=Path,default=base/'replay')
    review(cli.parse_args().out)
