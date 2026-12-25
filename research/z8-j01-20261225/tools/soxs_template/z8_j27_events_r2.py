"""J27: isolated replays plus a non-overlapping accounting bridge for the complete book."""
from .z8_j26_baskets import *
failed=j27
j27=failed.with_name('z8-j27-episodes-r2_20261225')
def load(folder):
    ix={(q['key'],q['cost'],q['scenario']):i for i,q in enumerate(data(folder,'metrics'))}
    return ix,dict(np.load(folder/'paths.npz'))
def pair(z,i,j):
    y,b=z['nav'][[i,j]]
    def logcredits(h):
        v=z['nav'][h];r=np.diff(v)/v[:-1]
        x=np.column_stack([z['coinp'][h],z['legs'][h,:,1:]])/v[:-1,None]
        return x*np.divide(np.log1p(r),r,out=np.ones_like(r),where=r!=0.)[:,None]
    diff=logcredits(i)-logcredits(j)
    np.testing.assert_allclose(diff.sum(1),np.diff(np.log(y/b)),atol=1.e-10)
    return diff
def stats(rows,k):
    a=np.array([q[k] for q in rows])
    g=a[a>1e-12];l=-a[a< -1e-12]
    return dict(events=len(a),wins=len(g),losses=len(l),flat=len(a)-len(g)-len(l),rate=len(g)/len(a),avgwin=g.mean() if len(g)else 0.,avgloss=l.mean()if len(l)else 0.,
        payoff=g.mean()/l.mean()if len(l)and len(g)else None,profit_factor=g.sum()/l.sum() if len(l) else None,mean=a.mean(),sum_positive=g.sum(),sum_negative=-l.sum())
def metrics(z,i,j,ds,l,r,c):
    y,b=z['nav'][[i,j],l:r+1];dates=ds[l:r+1]
    ix=[(date.fromisoformat(d)-date.fromisoformat(ds[0])).days for d in (ds[l],ds[r])]
    cal=z['cal'][i,ix[0]:ix[-1]+1]
    dd=1-cal/np.maximum.accumulate(cal)
    top=np.maximum.reduceat(dd,np.flatnonzero(dd==0))
    g,h=z['gross'][[i,j],l:r+1]
    m=min(g.mean(),h.mean())/max(g.mean(),h.mean())
    scale=du.u.r.g.p.dyn.prior.scale
    yy,bb=y,b
    if g.mean()>h.mean():yy=scale(y,g,du.u.COST[c],m)[0]
    else:bb=scale(b,h,du.u.COST[c],m)[0]
    rel=lambda x,t:x[-1]/x[0]/(t[-1]/t[0])-1
    metric=lambda x:gate.engine.nav_stats(x,dates)
    return dict(**metric(y),dd=max(dd),runs10=sum(top>.1),runs15=sum(top>.15),runs20=sum(top>.2),days20=sum(dd>=.2),underwater=du.first.risk(cal)['duration'],
                relative=rel(y,b),matched=rel(yy,bb),average=g.mean(),sol=z['intent'][i,l:r,2].mean(),turn=z['turn'][i,l:r].sum()*365.25/(ix[-1]-ix[0]),matched_calmar=metric(yy)['calmar']-metric(bb)['calmar'],
                **{f'w{n}{s}':gate.windows(dates,y,b,n,s=='R')['wins']for s,n in product('LR',[126,252])})
def run():
    jm.write_frozen(failed/'failed_run.json',dict(strategy_id='Z8.J27-attribution',protocol_sha256=digest(failed/'protocol.json'),error='汇总时误以整行指标字典作Calmar减数，未生成统计表，修复字段访问，原98次撤回路径与原双币路径不变。'))
    j27.mkdir(exist_ok=True)
    p=read_json(eventsdir/'protocol.json')
    p.update(strategy_id='Z8.J27-attribution-r2',data_visibility=dict(previous=digest(failed/'failed_run.json'),parent={q.name:verified(q)for q in (basket,root,eventsdir)},code=digest(Path(__file__))),
      scoring='主检验为每次撤销后直到下一次触发前的双路径组合相对收益，跨界按区间重置分母。另列SOL分腿从两条原连续账本逐日净损益按log(1+r)/r转换后作差，区分价格下跌时与上涨时的贡献，含减仓恢复、费用和成交差异。价格理想避损按实际目标名义差乘下一期含资金费的单位收益，单列且不冒充实际。按过去21/63期SOL绝对和相对ETH走势正负、事后上涨下跌分组作归因。')
    freeze(j27,p)
    idx,z=load(root);it,u=load(basket);ds=z['dates'].tolist()
    with np.load(eventsdir/'withdrawals.npz') as f:nav=f['nav']
    prices=old24.panel()[:,:3]
    episodes0=data(eventsdir,'episodes')
    table=[];summary=[];times=[];modes=[];groups0=[];daily=[]
    for c in cost:
        for name,tt,zz in [('three',idx,z),('two',it,u)]:
            for sc in ['normal','delay','half','stuck']:
                i=tt[j25,c,sc];j=tt[j1,c,sc]
                for label,l,r in [('pre',0,982),('post',982,1300),('all',0,1300)]:
                    for h,k in [(i,j25),(j,j1)]:modes.append(dict(basket=name,phase=label,scenario=sc,key=k,cost=c,**metrics(zz,h,j,ds,l,r,c)))
        i=idx[j25,c,'normal'];j=idx[j1,c,'normal']
        cut=z['nav'][i];normal=z['nav'][j];credit=pair(z,i,j);sol=credit[:,2]
        original=readw(root,c,'dyn25')[:-1];alter=readw(root,c,j25)[:-1]
        active=original[:,2]-alter[:,2]>1.e-10
        difference=z['intent'][j,:,2]-z['intent'][i,:,2]
        raw=-difference*prices[:,2]
        def score(t,n):
            x=np.log1p(prices[max(0,t-n):t]).sum(0)
            return float(x[2]),float(x[2]-x[1])
        ep=[r for r in episodes0 if r['cost']==c]
        for n,v in enumerate(ep):
            a,b0=int(v['start']),int(v['stop']);end=int(ep[n+1]['start']) if n+1<len(ep)else 1300
            disable=nav[int(v['index'])]
            for phase,l,h in [('all',a,end),('pre',a,min(end,982)),('post',max(a,982),end)]:
                if l>=h or l>=b0:continue
                stop=min(b0,h)
                net=lambda t:cut[t]/cut[l]/(disable[t]/disable[l])-1
                amount=sol[l:h];q=credit[l:h].sum(0)
                moves=prices[l:h,2];m=raw[l:h]
                t=dict(id=c[0].upper()+str(n+1).zfill(2),cost=c,phase=phase,signal=ds[l],trigger=ds[a],stop=ds[stop],settle=ds[h],cut_days=stop-l,cycle=h-l,cross=int(a<982<b0),peak_cut=max(1-alter[l:stop,2]/original[l:stop,2]),
                    mean_freed=difference[l:stop].mean(),solo_end=net(stop),isolated=net(h),solo_tail=net(1300),actual_pair=np.expm1(q.sum()),actual_sol_log=q[2],log_others=sum(q)-q[2],
                    sol_underlying=np.prod(1+prices[l:stop,2])-1,net_down=amount[moves<0].sum(),net_up=amount[moves>=0].sum(),sold_avoid=m[m>0].sum(),sold_missed=-m[m<0].sum(),
                    favorable=amount.clip(0).sum(),adverse=-amount.clip(max=0).sum(),sol_active=sol[l:stop].sum(),sol_recovery=sol[stop:h].sum(),
                    log21=score(l,21)[0],rel21=score(l,21)[1],log63=score(l,63)[0],rel63=score(l,63)[1])
                table.append(t)
        for label,l,h in [('all',0,1300),('pre',0,982),('post',982,1300)]:
            e=[r for r in table if r['cost']==c and r['phase']==label]
            wealth=np.log(cut[h]/cut[l]/(normal[h]/normal[l]))
            assert abs(sum(np.log1p(q['actual_pair']) for q in e)-wealth)<1.e-8
            for field in ['isolated','actual_pair','actual_sol_log','solo_end']:
                summary.append(dict(cost=c,phase=label,method=field,**stats(e,field)))
            for field in ['log21','rel21','log63','rel63','sol_underlying']:
                for sign in (True,False):
                    sub=[v for v in e if (v[field]>0)==sign]
                    if sub:groups0.append(dict(cost=c,phase=label,variable=field,above=sign,**stats(sub,'isolated')))
            q=credit[l:h].sum(0);a0=sol[l:h];rt=prices[l:h,2]
            times.append(dict(cost=c,phase=label,periods=h-l,active=sum(active[l:h]),total_log=wealth,sol_log=q[2],other_log=q.sum()-q[2],
                down_gain=a0[rt<0].sum(),up_cost=-a0[rt>=0].sum(),positive=a0.clip(0).sum(),negative=-a0.clip(max=0).sum(),
                concentration=sum(sorted([v['isolated']for v in e if v['isolated']>0],reverse=True)[:3])/sum(v['isolated']for v in e if v['isolated']>0),
                cuts_log=sol[l:h][active[l:h]].sum(),recovery_log=sol[l:h][~active[l:h]].sum()))
        for t in range(1300):
            u0,r0=score(t,63);m0,n0=score(t,21)
            daily.append(dict(cost=c,day=ds[t],next_day=ds[t+1],phase='pre' if t<982 else 'post',cut=int(active[t]),relative63=r0,relative21=n0,abs63=u0,abs21=m0,
                 sol_return=prices[t,2],aim=difference[t],ideal=raw[t],sol_log=sol[t],net_log=sum(credit[t])))
    for n,r in [('details',table),('stats',summary),('groups',groups0),('complete',times),('baskets',modes),('daily',daily)]:rowsave(j27,n+'.csv',r)
    finish(j27,dict(paths=98,forward=0));print(verified(j27))
if __name__=='__main__':run()
