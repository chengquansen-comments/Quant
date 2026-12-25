"""Post hoc phase attribution, no extra fitted rules."""
from .z8_j34_run import *
from .z8_j34_native_r2 import nativepath as native_ok
from .z8_j33_factorial import ablation
from . import z8_j34_run as model
previous=assessment
assessment=runpath.with_name('z8-j34-36-audit-r2_20261225')
def run():
    write_frozen(previous/'failed_run.json',dict(strategy_id='Z8.J34-J36-diagnosis',protocol_sha256=digest(previous/'protocol.json'),error='独立统计进程无模拟器全局日期，改为从封存文件读取并比对，交易和净值路径不变。'))
    assessment.mkdir(exist_ok=True)
    p=read_json(runpath/'protocol.json')
    p.update(strategy_id='Z8.J34-J36-diagnosis-r2',data_visibility=dict(prior=digest(previous/'failed_run.json'),sources={q.name:verified(q)for q in [out,runpath,native_ok,checks,ablation]},script=digest(Path(__file__))),
       scoring='事后归因，按7.5万账本自身前高计回撤次数。固定J01所有超过15%水下事件，分峰谷、谷底至收复及其余时段累加对数相对财富差，阶段按实际日期截断。初始价格判断与后验标签分离。基准下跌期规避与上升期错失分列。不是择优。')
    freeze(assessment,p)
    z=dict(np.load(runpath/'paths.npz'));ds=z['dates'].tolist()
    rows=data(runpath,'metrics')
    idx={(m['key'],m['cost'],m['scenario']):i for i,m in enumerate(rows)}
    dates=[str(date.fromisoformat(ds[0])+timedelta(days=i))for i in range(z['cal'].shape[1])]
    ix=np.array([dates.index(d) for d in ds])
    rr=[];decomp=[];evt=[];year=[];changes=[];windows=[]
    for c in cost:
        with np.load(runpath/(c+'_signals.npz'))as sig:
            assert ds==sig['dates'].tolist()
            m=dict(zip(sig['keys'].tolist(),sig['scales']))
        y0=z['cal'][idx[j1,c,'normal']]
        peak=np.flatnonzero(y0==np.maximum.accumulate(y0));state0=np.zeros(len(y0)-1,int);episodes=[]
        for a,h in zip(peak,np.r_[peak[1:],len(y0)]):
            b=a+int(np.argmin(y0[a:h]));depth=1.-y0[b]/y0[a]
            if depth<=.15:continue
            end=min(h,len(y0)-1)
            episodes.append((a,b,end,h<len(y0)))
            state0[a:b]=1;state0[b:end]=2
        for k in allkeys:
            for sc in [*cases34,'compound']if k in probe else ['normal']:
                i=idx[k,c,sc];j=idx[j1,c,sc];y=z['nav'][i];base=z['nav'][j];cal=z['cal'][i]
                np.testing.assert_allclose(cal[ix],y,rtol=1.e-10)
                if sc!='compound':
                    book=z['book'][i];other=z['book'][j];orders=z['order'][i]
                    np.testing.assert_allclose(np.diff(y)/y[:-1]*size,book[:,0],atol=1.e-7)
                for tag,l,r in spans:
                    days=ds[l:r+1];sl=slice(l,r);start=ix[l];stop=ix[r]
                    u=y[l:r+1];v=base[l:r+1];curve=cal[start:stop+1]
                    dd=1-curve/np.maximum.accumulate(curve);depth=np.maximum.reduceat(dd,np.flatnonzero(dd==0))
                    ret=np.diff(u)/u[:-1];ref=np.diff(v)/v[:-1]
                    rel=(u[-1]/u[0])/(v[-1]/v[0])-1
                    duration=du.first.risk(curve)['duration']
                    row=dict(key=k,cost=c,phase=tag,scenario=sc,relative=rel,start=days[0],end=days[-1],
                        dd=dd.max(),low=dates[start+dd.argmax()],days20=sum(dd>=.20),duration=duration,
                        **{'n'+str(t):sum(depth>t/100.)for t in [5,10,15,20]},
                        capture=ret[ref>0].sum()/ref[ref>0].sum(),**gate.engine.nav_stats(u,days))
                    if sc!='compound':
                        g,f0=book[sl,8]/size,other[sl,8]/size
                        ratio=min(g.mean(),f0.mean())/max(g.mean(),f0.mean())
                        yy,bb=u,v
                        if g.mean()>f0.mean():yy=du.u.r.g.p.dyn.prior.scale(u,np.r_[g[0],g],du.u.COST[c],ratio)[0]
                        else:bb=du.u.r.g.p.dyn.prior.scale(v,np.r_[f0[0],f0],du.u.COST[c],ratio)[0]
                        o=orders[sl].sum(0)
                        row.update(gross=g.mean(),turn=book[sl,10].sum()*365.25/(stop-start),cash=book[sl,0].sum(),cash_diff=(book[sl,0]-other[sl,0]).sum(),peak_pressure=max(book[sl,22]),
                           over85=sum(book[sl,22]>.85),fill=o[1]/o[0],missed=o[3],fees=book[sl,14].sum(),funding=book[sl,15].sum(),
                           reserve=book[sl,4].mean()/size,matched=(yy[-1]/yy[0])/(bb[-1]/bb[0])-1)
                    rr.append(row)
                    if sc!='normal':continue
                    gap=np.diff(np.log(curve/z['cal'][j,start:stop+1]));st=state0[start:stop]
                    lg=[gap[st==cat].sum()for cat in [1,2,0]]
                    assert abs(np.expm1(sum(lg))-rel)<1.e-10
                    pnl=book[sl,0]-other[sl,0]
                    delta=(book[sl,1:4]-other[sl,1:4]).sum(0)
                    active=m[k][sl].min(1)<1-1.e-10
                    decomp.append(dict(key=k,cost=c,phase=tag,down_log=lg[0],rebound_log=lg[1],other_log=lg[2],
                       relative=rel,days=sum(active),groups=sum(np.diff(np.r_[0,active*1])>0),in_down=pnl[ref<0].sum(),in_up=pnl[ref>0].sum(),
                       flat=pnl[ref==0].sum(),crypto=delta[0],v7=delta[1],third=delta[2],mean_cut=(1-m[k][sl]).mean(),
                       pressure_change=book[sl,22].mean()-other[sl,22].mean()))
                    for n,t in product([126,252],['head','tail']):
                        win=gate.windows(days,u,v,n,t=='tail')
                        windows.append(dict(key=k,cost=c,phase=tag,n=n,side=t,wins=win['wins'],count=win['count'],status=win['status']))
                if sc!='normal' or k not in probe:continue
                for yr in sorted(set(d[:4]for d in ds[1:])):
                    t=[i for i,d in enumerate(ds[1:])if d[:4]==yr];l=t[0];r=t[-1]+1
                    year.append(dict(key=k,cost=c,year=yr,relative=(y[r]/base[r])/(y[l]/base[l])-1,cash_diff=(book[l:r,0]-other[l:r,0]).sum()))
                for a,b,h,closed in episodes:
                    term=ix[(ix>b)&(ix<=h)];d=term[2]if len(term)>=3 else h
                    evt.append(dict(cost=c,key=k,peak=dates[a],bottom=dates[b],end=dates[h],complete=closed,
                       loss=1-cal[b]/cal[a],base_loss=1-y0[b]/y0[a],first3=cal[d]/cal[b]-1,base3=y0[d]/y0[b]-1,
                       rebound=cal[h]/cal[b]-1,relative=cal[h]/cal[a]/(y0[h]/y0[a])-1))
    for name,q in [('summary',rr),('decomp',decomp),('year',year),('events',evt),('windows',windows)]:rowsave(assessment,name+'.csv',q)
    finish(assessment,dict(segments=len(rr),forward=0));print(verified(assessment))
if __name__=='__main__':run()
