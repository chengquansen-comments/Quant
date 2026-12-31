"""Fixed-candidate tests. No new signal, sizing rule or execution policy."""
from .z8_mtg_run import *
from . import z2_robustness as rb
stats=home/'01b-stability'
matches=[(k,b)for k in CAND for b in REF+['124E','129E'] if b!=k]
def returns(x):return x['nav'][1:]/x['nav'][:-1]-1.
def frames(t):
    for c in costs:
        for k in ALL:
            x=full(c,k)
            np.testing.assert_allclose(returns(x),x['rows'][:,:3].sum(1),atol=1.e-10)
            np.testing.assert_allclose(x['nav'],x['cal'][days],rtol=1.e-10)
            for i,(d,n) in enumerate(zip(dates,x['nav'])):
                t['nav'].append(dict(key=k,cost=c,i=i,day=d,nav=n))
            for i,n in enumerate(x['cal']):
                t['calendar'].append(dict(key=k,cost=c,i=i,day=str(np.datetime64(dates[0])+np.timedelta64(i,'D')),nav=n))
            for ph,(l,r)in segments.items():
                v=metric(x,full(c,'E'),l,r)
                ndays=(date.fromisoformat(dates[r])-date.fromisoformat(dates[l])).days
                count=int(sum(x['turn'][l:r]>1.e-10))
                t['metrics'].append(dict(key=k,cost=c,version=ALLIDS[k],phase=ph,start=dates[l],end=dates[r],periods=r-l,turnDays=count,annualDays=count*365.25/ndays,**v))
def roll(t):
    for c in costs:
        for k,b in matches:
            x=full(c,k)['nav'];y=full(c,b)['nav']
            for w in (126,252):
                for ph in ['full','pre','post','actual','late']:
                    l,r=segments[ph];n=r-l
                    for tail in (0,1):
                        info=rb.windows(dates[l:r+1],x[l:r+1],y[l:r+1],w,bool(tail))
                        t['fixed'].append(dict(cost=c,key=k,ref=b,phase=ph,width=w,tail=tail,count=info['count'],wins=info['wins'],joint=sum(d['joint']for d in info['rows']),rem=info['remainder'],status=info['status']))
                    if n<w:continue
                    for shift in range(min(w,n-w+1)):
                        a0=l+shift
                        info=rb.windows(dates[a0:r+1],x[a0:r+1],y[a0:r+1],w,False)
                        valid=info['count']>=4 and all(u['win']is not None for u in info['rows'])
                        t['grid'].append(dict(cost=c,key=k,ref=b,phase=ph,width=w,offset=shift,count=info['count'],wins=info['wins'],joint=sum(u['joint'] for u in info['rows']),rate=info['wins']/info['count'],valid=int(valid),passed=int(valid and info['wins']/info['count']>=.6)))
    for k,b in matches:
        for ph in ['full','pre','post','actual','late']:
            for w in (126,252):
                sel=pick(t['grid'],key=k,ref=b,phase=ph,width=w)
                group=[pick(sel,cost=c)for c in costs]
                assert len(group[0])==len(group[1])
                valid=[(u,v)for u,v in zip(*group)if u['valid']and v['valid']]
                spread=[min(u['rate'],v['rate'])for u,v in valid]
                ok=sum(u['passed']and v['passed'] for u,v in valid)
                t['phase'].append(dict(key=k,ref=b,phase=ph,width=w,all=len(group[0]),usable=len(valid),both=ok,fraction=ok/len(valid)if valid else None,low=min(spread,default=None),median=float(np.median(spread))if spread else None,high=max(spread,default=None)))
def statistics(t):
    for ph in ('full','pre','post','late'):
        l,r=segments[ph]
        paths={c:np.stack([returns(full(c,k))[l:r]for k in ALL],axis=1)for c in costs}
        for n in (6,8):
            q=rb.audit.pbo(paths,n,ALL)
            t['pbo'].append(dict(scope='fixed6',phase=ph,blocks=n,total=6,unique=6,pbo=q['pbo'],ties=sum(v['rank_fraction']==.5 for v in q['splits'])))
            for row in q['splits']:t['splits'].append(dict(phase=ph,blocks=n,**row))
        for c in costs:
            for i,k in enumerate(ALL):
                v=rb.dsr(paths[c],i,6)
                if v:t['dsr'].append(dict(cost=c,phase=ph,key=k,scope='fixed6',**v))
    t['pbo'].extend(table(FA.audit,'pbo'))
    t['dsr'].extend(v for v in table(FA.audit,'dsr')if v['key']in ALL)
def run():
    if check(stats):return
    assert check(plan)and check(one)
    sealrun(stats,'136-boundary',[plan,one,FA.audit],dict(fixed=ALL,anchors='全窗、HYPE 前后、原执行及留后。完整块不足四个标为不足。相位以两个成本胜率较低者汇总。六项固定对照以外，保留21项及627项既有PBO，固定路径没有新经济策略。'))
    try:
        t=defaultdict(list)
        frames(t);roll(t);statistics(t)
        for name,rows in t.items():save(stats,name,rows)
        finish(stats,selected='129E')
    except Exception as err:failed(stats,err);raise
if __name__=='__main__':run()
