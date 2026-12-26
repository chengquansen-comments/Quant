"""WX22B. First crossings, deepest point, first three recovery closes and full recovery."""
from .z8_wx22_daily import *
def protoB22():
    p=read_json(base22/'protocol.json')
    p.update(strategy_id='Z8.WX22B-episodes',data_visibility=dict(base=verified(base22),previous=verified(drivers21),code=digest(Path(__file__))),
      variants={'Z8.WX22B-'+key+'@1.0.0':key for key in ['original','joint','reset','cross','loss','rebuild','logmean']})
    p['parameters'].update(extra='主账本首次越线日决定时期，保留跨界段；另按边界重置高水位，持仓和收益不重启。V7原始净收益独立复合，四腿损益及残差按原收益比例。J01用期初账户权益折算为相对峰值的净贡献，恢复也使用同一分母。每轮最差V7日的合同方向按该日前目标记录，不从收盘后持仓倒推。先看重大回撤的整个下降段、最大单日和恢复，另核对至首次越线的损失来源。额外列各段平均穿透敞口的对数平均分解。先验主分析两档成本共同验证。')
    return p
def episode22(x,ds,c,kind,mode,l,r):
    joint=kind=='J01'
    nav=x['nav'if joint else 'standalone'];v=np.log(nav)
    response=x['ret'][:,1]if joint else x['unit']
    legs=x['native']if joint else np.c_[x['parts'],x['remainder']]
    shared=x['credit']if joint else x['parts']+x['remainder'][:,None]*x['capital']
    for num,d in enumerate(drawdowns(v[l:r+1],ds[l:r+1])):
        if not d['hits']:continue
        p=l+d['peak'];q=l+d['trough'];h=l+d['recovery']if d['recovery']is not None else r
        at={k:l+n for k,n in d['hits'].items()}
        t=at.get(10,at[5]);ph=phase_name(t-1)
        rows0=dict(cost=c,book=kind,mode=mode,id=kind+'-'+str(p),phase=ph,cross=int(p<982<q),peak=ds[p],trough=ds[q],end=ds[h],
            recovered=int(d['recovery']is not None),p=p,q=q,h=h,n=q-p,heal=h-q,level=max(at),depth=d['depth'],**{'first'+str(k):ds[at[k]]if k in at else None for k in [5,10,15,20]})
        def measure(i,j):
            s=slice(i,j);w=nav[i:j]/nav[p];gain=w*response[s]
            u=legs[s].T@w;cr=shared[s].T@w
            np.testing.assert_allclose([u.sum(),cr.sum()],[gain.sum()]*2,atol=1.e-10)
            hot=x['both'][s];change=x['changed'][s]
            total=(nav[j]-nav[i])/nav[p]
            ref=x['ret'][s].T@w if joint else np.array([0.,gain.sum(),0.])
            assert abs(ref.sum()-total)<1.e-9
            plus=x['add'][s].T@w if joint else np.array([gain.sum(),0.,0.])
            assert abs(plus.sum()-gain.sum())<1.e-9
            return dict(total=total,crypto=ref[0],v7=ref[1],third=ref[2],pair=gain[hot].sum(),change=gain[change].sum(),
                short=u[:2].sum(),long=u[2:4].sum(),other=u[4],orig=plus[0],boost=plus[1],extra=plus[2],
                **{nm:v for nm,v in zip(leg22,u[:4])},**{nm+'Net':v for nm,v in zip(leg22,cr)})
        worst=p+int(np.argmin((nav[p:q]/nav[p])*response[p:q]))
        values=measure(p,q);first=measure(p,t)
        joined=dict(**rows0,worst=ds[worst+1],signal=ds[worst],worstV7=nav[worst]/nav[p]*response[worst],
            soxs=x['actual'][worst,0],soxl=x['actual'][worst,1],spy=x['actual'][worst,2],gross=x['gross'][worst],lev=x['lev'][worst],
            sector=x['sector'][worst],budget=x['budget'][worst],mult=x['mult'][worst],pairDay=int(x['both'][worst]),switchDay=int(x['changed'][worst]),
            altered=int(x['mismatch'][worst]),bothDays=x['both'][p:q].sum(),switchDays=x['changed'][p:q].sum(),
            primary=names21[int(np.argmin([values[k]for k in ['crypto','v7','third']]))],firstMain=names21[int(np.argmin([first[k]for k in ['crypto','v7','third']]))],
            maxSector=x['sector'][p:q].max(),meanSector=x['sector'][p:q].mean(),from5=(nav[q]-nav[at[5]])/nav[p],
            from10=(nav[q]-nav[at[10]])/nav[p]if 10 in at else None)
        for tag,item in [('loss',values),('toFirst',first),('back',measure(q,h)),('back3',measure(q,min(q+3,h))),('worst',measure(worst,worst+1))]:
            joined.update({tag+'_'+k:v for k,v in item.items()})
        yield joined
def factors(x,c):
    # The six factors telescope exactly to average sector-equivalent notional.
    def group(l,h):
        a=lambda k:x[k][l:h]
        ref=3*(a('reference')[:,1]-a('reference')[:,0]);k=a('mult')
        steps=[1.,a('share').mean(),a('budget').mean(),(ref/k/1.05).mean(),(ref/k).mean(),ref.mean(),a('sector').mean()]
        return np.array(steps[1:])/steps[:-1],steps[-1]
    p,u=group(0,982);q,v=group(982,1300)
    delta=(v-u)/np.log(v/u)*np.log(q/p)
    assert abs(delta.sum()-(v-u))<1.e-10
    for key,a,b,d in zip(['capital','available','direction','fixed','enhance','protection'],p,q,delta):
        yield dict(cost=c,factor=key,pre=a,post=b,src=u,dst=v,delta=d,share=d/(v-u))
def run():
    events22.mkdir(exist_ok=True);freeze(events22,protoB22());print('sealed',flush=True)
    eps=[];sums=[];alloc=[];omits=[];check=data(coverage21,'drawdowns')
    for c in cost:
        x=dict(np.load(base22/(c+'.npz')));ds=x['dates'];alloc.extend(factors(x,c))
        for kind in ['J01','V7']:
            for mode,l,r in [('continuous',0,1300),('reset',0,982),('reset',982,1300)]:
                rows=list(episode22(x,ds,c,kind,mode,l,r));eps+=rows
                if kind=='J01'and mode=='continuous':
                    for level in [5,10,15,20]:
                        dates=[d['first'+str(level)]for d in rows if d['level']>=level]
                        assert dates==[r0['day']for r0 in check if r0['cost']==c and int(r0['level'])==level]
                for ph in (['all','pre','post']if mode=='continuous'else[phase_name(l)]):
                    for cut in [5,10,15,20]:
                        for scope in (['all','majorV7']if kind=='J01'else['all']):
                            subset=[d for d in rows if (ph=='all'or d['phase']==ph)and d['level']>=cut and(scope=='all'or d['primary']=='semi')]
                            if not subset:continue
                            n=len(subset);healed=[d for d in subset if d['recovered']]
                            val=lambda key:np.array([d[key]for d in subset])
                            s=sum(val('loss_v7'))
                            tag=dict(cost=c,book=kind,phase=ph,mode=mode,cut=cut,scope=scope)
                            stats=dict(**tag,n=n,closed=len(healed),crosses=int(val('cross').sum()),pairDays=int(val('pairDay').sum()),switchDays=int(val('switchDay').sum()),
                                 days=np.median(val('n')),maxdepth=val('depth').max(),median=np.median(val('depth')),lev=np.median(val('lev')),sector=np.median(val('sector')),
                                 peakG=val('sector').max(),firstLead=(val('firstMain')=='semi').sum(),lead=(val('primary')=='semi').sum(),
                                 from5=-val('from5').sum()/val('depth').sum(),from10=-val('from10').sum()/val('depth').sum()if cut>=10 else None)
                            for key in ('total crypto v7 third pair change short long other orig boost extra'.split()+leg22):
                                stats['loss_'+key]=sum(val('loss_'+key))
                                for tag0 in ['back','back3']:stats[tag0+'_'+key]=sum(d[tag0+'_'+key]for d in healed)
                            sums.append(stats)
                            if mode=='continuous' and scope=='all'and cut>=10:
                                for omit in [0,1,3]:
                                    if n<=omit:continue
                                    keep=sorted(subset,key=lambda a:a['loss_v7'])[omit:]
                                    v=lambda k:sum(t['loss_'+k]for t in keep)
                                    omits.append(dict(**tag,omit=omit,n=len(keep),v7=ratio(v('v7'),v('total')),pair=ratio(v('pair'),v('v7')),extra=ratio(v('extra'),v('v7')),long=ratio(v('long'),v('v7')),short=ratio(v('short'),v('v7'))))
    for n,r in [('events',eps),('summary',sums),('exposure',alloc),('omit',omits)]:rowsave(events22,n+'.csv',r)
    finish(events22,dict(rows=len(eps),audit='WX21E-r2',forward=0));print(verified(events22))
if __name__=='__main__':run()
