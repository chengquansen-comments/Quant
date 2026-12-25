"""Mechanism attribution by order, position, simulation size and phase. No trading."""
from .z8_j31_capacity import *
from .z8_j31_state import state31
from .z8_j30_robust import inputs,books,feeds29
from . import z8_j31_verify as tests
spans=[('all',0,1300),('pre',0,982),('post',982,1300)]
def divide(a,b):return a/b if b else None
def episode(x):
    m=x>1.e-6
    r=np.flatnonzero(np.diff(np.r_[0,m.astype(int),0])).reshape(-1,2)
    return int(max([b-a for a,b in r],default=0))
def order(o):
    q=o.reshape(-1,len(fields)).sum(0);req,fill,real,gap,front,cross,volume,depth,count,whole,part=q
    return dict(zip(fields,q))|dict(fill=divide(fill,req),front_rate=divide(front,req),complete=divide(whole,count),unfilled=divide(count-whole-part,count),partial_rate=divide(part,count),no_cross_share=divide(cross,gap),depth_share=divide(depth,gap))
def inventory(h,size):
    x=h.reshape(len(h),-1,len(asset_fields)).sum(1)
    over,missing,flat=x[:,2:5].T
    plan=x[:,9:11].sum()
    return dict(mean_long=x[:,0].mean()/size,mean_target=x[:,1].mean()/size,over_avg=over.mean(),over95=np.quantile(over,.95),over_peak=over.max(),
             gap_avg=missing.mean(),gap95=np.quantile(missing,.95),gap_peak=missing.max(),stale_avg=flat.mean(),stale_peak=flat.max(),stale_days=sum(flat>1.e-6),
             stale_longest=episode(flat),over_pct=over.mean()/size,gap_pct=missing.mean()/size,stale_pct=flat.mean()/size,limit_amount=x[:,6].sum(),limit_pct=divide(x[:,6].sum(),plan),
             lots=x[:,7].sum(),minimum_block=x[:,8].sum(),raw=plan,pnl=x[:,11].sum(),pending_abs=abs(h[...,5]).sum()/len(h))
def comp(m,c,l,r,z,b,ds,ix,cap):
    y=z['nav'][l:r+1];v=z['cal'][ix[l]:ix[r]+1];dates=ds[l:r+1]
    a=gate.engine.nav_stats(y,dates);q=b['nav'][l:r+1]
    rate=np.diff(y)/y[:-1];ref=np.diff(q)/q[:-1]
    annual=(ix[r]-ix[l])/365.25
    cash=m[:,0].sum();dd=1-v/np.maximum.accumulate(v)
    worst=np.maximum.reduceat(dd,np.flatnonzero(dd==0))
    g,f=m[:,8]/cap,b['book'][l:r,8]/cap
    mult=min(g.mean(),f.mean())/max(g.mean(),f.mean())
    yy,bb=y,q
    if g.mean()>f.mean():yy=du.u.r.g.p.dyn.prior.scale(y,np.r_[g[0],g],du.u.COST[c],mult)[0]
    else:bb=du.u.r.g.p.dyn.prior.scale(q,np.r_[f[0],f],du.u.COST[c],mult)[0]
    rel=lambda y,b:y[-1]/y[0]/(b[-1]/b[0])-1
    stats=dict(**a,cash=cash,cash_per_year=cash/annual,cash_yield=cash/annual/cap,cash_delta=cash-b['book'][l:r,0].sum(),
       relative=rel(y,q),matched=rel(yy,bb),matched_calmar=gate.engine.nav_stats(yy,dates)['calmar']-gate.engine.nav_stats(bb,dates)['calmar'],
       dd=max(dd),daycalmar=a['cagr']/max(dd),runs10=sum(worst>.10),runs15=sum(worst>.15),runs20=sum(worst>.20),days20=sum(dd>=.20),
       underwater=du.first.risk(v)['duration'],capture=rate[ref>0].sum()/ref[ref>0].sum(),gross=g.mean(),gross95=np.quantile(g,.95),peak_gross=max(g),
       stress_peak=m[:,22].max(),stress_over85=sum(m[:,22]>.85),annual_turn=m[:,10].sum()/annual,turn_c=m[:,11].sum()/annual,turn_v=m[:,12].sum()/annual,turn3=m[:,13].sum()/annual,
       third_util=divide(m[:,5].sum(),m[:,4].sum()),worst_date=str(date.fromisoformat(ds[0])+__import__('datetime').timedelta(days=int(ix[l]+dd.argmax()))))
    for i in [1,2,3,14,15,16,17,18,19,20,21]:stats[measures[i]]=m[:,i].sum()
    for i in [4,5,6,7,9]:stats[measures[i]]=m[:,i].mean()/cap
    return stats
def run():
    report.mkdir(exist_ok=True)
    idx=inputs();ds=feeds29();ix=np.array([(date.fromisoformat(d)-date.fromisoformat(ds[0])).days for d in ds])
    refs0={q.name:verified(q)for q in [root,extra,diag,review,state31]}
    p=read_json(root/'protocol.json')
    p.update(strategy_id='Z8.J31-analysis',data_visibility=dict(inputs=refs0,script=digest(Path(__file__))),scoring='完全复用冻结输出。期限内原始委托的锚价名义加权成交，不把未成交累计当未平库存。上一日目标数量与当前持仓同价比较，高于目标计超额，低于目标计缺口，零目标旧仓为超额子集。全部规模以固定本金为每日外部资金流基准。')
    freeze(report,p)
    totals=[];signals=[];coin=[];scenarios=[];sensitivity=[];special=[];order_days=[];weekly=[];same=[]
    with np.load(diag/'sensitivity.npz')as v:controls={ (int(q['size']),q['cost'],q['key'],q['scenario']):{n:v[n][i] for n in v.files}for i,q in enumerate(data(diag,'index')) }
    for size,c,k in product(sizes,cost,mains):
        z=books(idx,size,c,k);b=books(idx,size,c,j1)
        for ph,l,r in spans:
            m=z['book'][l:r];o=z['order'][l:r];h=z['hold'][l:r]
            label=dict(size=size,cost=c,key=k,phase=ph,start=ds[l],stop=ds[r],periods=r-l)
            row=comp(m,c,l,r,z,b,ds,ix,size)
            main=order(o)
            totals.append(dict(**label,**row,**main,**inventory(h,size),buy_fill=order(o[:,:,0])['fill'],sell_fill=order(o[:,:,1])['fill'],exit_fill=order(o[:,:,2])['fill'],cut_fill=order(o[:,:,1:])['fill']))
            for n in range(4):
                coin.append(dict(**label,symbol=coins[n],**inventory(h[:,n],size),**order(o[:,n]),buy_fill=order(o[:,n,0])['fill'],cut_fill=order(o[:,n,1:])['fill']))
            for j,name in enumerate(names):
                signals.append(dict(**label,action=name,**order(o[:,:,j])))
            for t in (['delay','half','stuck','thin','cross5'] if size==75000 else ['delay']):
                v=books(idx,size,c,k,t);bb=books(idx,size,c,j1,t)
                scenarios.append(dict(**label,scenario=t,**comp(v['book'][l:r],c,l,r,v,bb,ds,ix,size),**order(v['order'][l:r])))
            for t in ['depth_free','fine_lot']:
                if size==75000:
                    v=books(idx,size,c,k,t);cash=v['book'][l:r,0].sum()
                else:
                    v=controls[size,c,k,t];cash=v['cash'][l:r].sum()
                vc=v['cal'][ix[l]:ix[r]+1]
                sensitivity.append(dict(**label,scenario=t,fill=order(v['order'][l:r])['fill'],change=order(v['order'][l:r])['fill']-main['fill'],
                   cash_diff=cash-row['cash'],relative=(v['nav'][r]/v['nav'][l])/(z['nav'][r]/z['nav'][l])-1,
                   cagr=gate.engine.nav_stats(v['nav'][l:r+1],ds[l:r+1])['cagr'],dd=max(1-vc/np.maximum.accumulate(vc))))
            if size==75000:
                for n in [63,126]:
                    v=np.diff(np.log(z['nav'][l:r+1]/b['nav'][l:r+1]))
                    t=blocks(v,n,np.random.default_rng(31075))
                    weekly.append(dict(**label,n=n,positive=np.mean(t>1.e-10),p05=np.quantile(t,.05),p95=np.quantile(t,.95)))
        if size==75000:
            for i in range(1300):
                m=z['book'][i];o=z['order'][i];h=z['hold'][i]
                order_days.append(dict(day=ds[i],end=ds[i+1],key=k,cost=c,cash=m[0],gross=m[8]/size,pressure=m[22],locked=m[4],
                    requested=o[:,:,0].sum(),filled=o[:,:,1].sum(),unfilled=o[:,:,3].sum(),over=sum(h[:,2]),missing=sum(h[:,3]),stale=sum(h[:,4]),blocked=sum(h[:,6]),reduced=m[18],max_tier=m[19]))
            for yr in sorted(set(d[:4]for d in ds[1:])):
                ids=[i for i,t in enumerate(ds[1:])if t[:4]==yr]
                l,r=ids[0],ids[-1]+1
                special.append(dict(cost=c,year=yr,key=k,cash=z['book'][l:r,0].sum(),sol=z['hold'][l:r,2,11].sum(),rel=z['nav'][r]/z['nav'][l]/(b['nav'][r]/b['nav'][l])-1))
    with np.load(extra/'two.npz')as u:
        for i,v in enumerate(data(extra,'two')):
            z=books(idx,75000,v['cost'],v['key'])
            np.testing.assert_allclose(u['nav'][i,:983],z['nav'][:983],rtol=1.e-10)
            a=next(q for q in data(extra,'two')if q['cost']==v['cost']and q['key']==j1)
            same.append(dict(**v,relative=(1+float(v['post_end']))/(1+float(a['post_end']))-1))
    for name,rr in [('summary',totals),('actions',signals),('coins',coin),('stress',scenarios),('execution',sensitivity),('daily75',order_days),('year75',special),('boot75',weekly),('two',same)]:rowsave(report,name+'.csv',rr)
    finish(report,dict(comparisons=len(totals),forward=0));print(verified(report))
if __name__=='__main__':run()
