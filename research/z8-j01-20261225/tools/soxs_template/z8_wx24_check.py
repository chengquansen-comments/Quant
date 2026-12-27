from .z8_wx24_run import *
Q=P.with_name('z8-wx24-check_20261227')
@lru_cache(None)
def load(c,k,case='normal'):return dict(np.load(P/f'{c}-{case}-{k}.npz'))
ds=np.load(e.base22/'main.npz')['dates'].tolist()
days=np.array([(date.fromisoformat(t)-date.fromisoformat(ds[0])).days for t in ds])
def stats(a,b,l,h):
    return review.basic(a['nav'][l:h+1],a['cal'][days[l]:days[h]+1],b['nav'][l:h+1],(days[h]-days[l])/365.25)
def ret(a):return np.diff(a['nav'])/a['nav'][:-1]
def rel(a,b):return a['nav'][-1]/b['nav'][-1]-1
def matched(a,b):
    k=a['book'][:,8].mean()/b['book'][:,8].mean()
    r=k*ret(b);v=np.r_[1.,np.cumprod(1+r)]
    return k,a['nav'][-1]/a['nav'][0]/v[-1]-1,rb.engine.nav_stats(v,ds)['calmar']
def groups(a,b):
    x=np.diff(np.log(a['nav']/b['nav']))
    return {str(j):float(x[l:h].sum())for j,(l,h)in enumerate(blocks)}
def run():
    Q.mkdir(exist_ok=True)
    while not (P/'results.json').exists():time.sleep(3)
    p=w.read_json(P/'protocol.json')
    p.update(strategy_id='Z8.WX24-check',data_visibility=dict(parent=w.verified(P),script=w.digest(Path(__file__))))
    p['parameters'].update(details='VDE对J01与VD重新替换13个冻结区间中的最佳单段和前三段，按每档成本各自排名及两档交叉重放。对每轮J01共同收盘10%回撤分别记下降期、恢复前三期。按当日净收益乘平均名义比例匹配。全族PBO取双成本较低共同Calmar，DSR另列按100次试验敏感性。走步固定观察VDE并按每126期重新选取此前双成本Calmar最高者，分折不清库存，拼接为诊断。')
    w.freeze(Q,p)
    print('check sealed',flush=True)
    out={n:[] for n in ['metrics','checks','episodes','segments','ablation','years','walk','sensitivity','interactions','daily','windows']}
    sets={c:np.stack([ret(load(c,k))for k in keys],axis=1)for c in w.cost}
    pbo={i:rb.audit.pbo(sets,i,keys)['pbo']for i in (6,8)}
    score=lambda c,k,l,h:rb.engine.nav_stats(load(c,k)['nav'][l:h+1],ds[l:h+1])['calmar']
    for t in range(631,1300,126):
        end=min(1300,t+126);best=max(keys,key=lambda k:min(score(c,k,0,t-1)for c in w.cost))
        for c in w.cost:
            for k in dict.fromkeys(['J','VD','VDE',best]):
                r=load(c,k)['nav'];out['walk'].append(dict(cost=c,key=k,pick=best,start=ds[t],end=ds[end],multiple=r[end]/r[t],calmar=score(c,k,t,end)))
    from .z8_wx21_coverage_r2 import drawdowns
    for c in w.cost:
        b=load(c,'J')
        np.testing.assert_allclose(b['nav'],b['cal'][days])
        drop=[r for r in drawdowns(np.log(b['nav']),ds)if r['depth']>=.1]
        for case in cases+['vhalf','vstale']:
            for k in (keys if case=='normal'else keys[:8]if case in cases else ['VDE']):
                a=load(c,k,case);z=load(c,'J',case if case in cases else 'normal')
                for ph,l,h in w.spans:
                    s=stats(a,z,l,h);u=a['book'][l:h]
                    out['metrics'].append(dict(cost=c,key=k,case=case,phase=ph,**s,gross=u[:,8].mean()/75000,turn=u[:,10].sum()*365.25/(days[h]-days[l]),fee=u[:,14].sum(),fund=u[:,15].sum(),pressure=u[:,22].max(),above=(u[:,22]>.85).sum()))
        for i,k in enumerate(keys):
            a=load(c,k);g=groups(a,b);ref=rb.concentration(g)
            match,ex,mc=matched(a,b)
            s=rb.dsr(sets[c],i,len(keys));win={}
            for width in [126,252]:
                for tail in [False,True]:
                    z=rb.windows(ds,a['nav'],b['nav'],width,tail)
                    win['w'+str(width)+str(int(tail))]=z['wins']/z['count']
                    for r in z['rows']:out['windows'].append(dict(cost=c,key=k,width=width,tail=int(tail),**r))
            out['checks'].append(dict(cost=c,key=k,dsr=s['adjusted'],dsr100=rb.dsr(sets[c],i,100)['adjusted'],**win,scale=match,matched=ex,matchCalmar=mc,calmar=score(c,k,0,1300),top1=ref['top1'],top3=ref['top3'],eff=ref['effective'],pos=ref['positive'],negative=ref['negative_sum'],pbo6=pbo[6],pbo8=pbo[8]))
            for j,v0 in g.items():out['segments'].append(dict(cost=c,key=k,segment=j,start=ds[blocks[int(j)][0]],end=ds[blocks[int(j)][1]],delta=v0))
            delta=np.diff(np.log(a['nav']/b['nav']))
            for yr in sorted(set(t[:4]for t in ds[1:])):
                out['years'].append(dict(cost=c,key=k,year=yr,relative=np.expm1(delta[[t[:4]!=yr for t in ds[1:]]].sum())))
            for v0 in drop:
                l,h=v0['peak'],v0['trough'];r=min(h+3,v0['recovery']or 1300)
                out['episodes'].append(dict(cost=c,key=k,peak=ds[l],trough=ds[h],phase='pre'if h<=982 else 'post',loss=delta[l:h].sum(),back3=delta[h:r].sum(),both=sum((a['v7'][l:h]<1)&(a['limit'][l:h]<1))))
        for k,r in [('E','J'),('VE','V'),('DE','D'),('VDE','VD'),('VD','V'),('VD','D')]:
            a=load(c,k);z=load(c,r);x=np.diff(np.log(a['nav']/z['nav']));m=(a['v7'][:-1]<1)&(a['limit'][:-1]<1)
            for ph,l,h in w.spans:
                sel=slice(l,h);u=x[sel];bad=ret(z)[sel]<0
                out['interactions'].append(dict(cost=c,key=k,base=r,phase=ph,relative=np.expm1(u.sum()),positive=u[~bad].sum(),negative=u[bad].sum(),overlap=m[sel].sum(),overlapLog=u[m[sel]].sum(),match=matched(a,z)[1]if ph=='all'else None))
        a=load(c,'VDE')
        for i,t in enumerate(ds[:-1]):
            out['daily'].append(dict(cost=c,day=t,next=ds[i+1],JD=a['limit'][i],WX=a['v7'][i],**{k:load(c,k)['nav'][i+1]/75000 for k in keys}))
        for k in ['VDElo','VDE','VDEhi']:
            out['sensitivity'].append(dict(cost=c,key=k,calmar=score(c,k,0,1300),vsJ=rel(load(c,k),b),vsVD=rel(load(c,k),load(c,'VD'))))
    print('summary',pbo,flush=True)
    d.boot(d.state())
    for ref in ['J','VD']:
        for rank in w.cost:
            g=groups(load(rank,'VDE'),load(rank,ref));order=sorted(g,key=g.get,reverse=True)
            for number in [1,3]:
                route=['VDE']*1301
                for key in order[:number]:
                    l,h=blocks[int(key)];route[l:h]=[ref]*(h-l)
                for c in w.cost:
                    a=replay(c,'VDE',route=route);b=load(c,ref)
                    out['ablation'].append(dict(cost=c,base=ref,rank=rank,omit=number,segments=','.join(order[:number]),relative=rel(a,b),**{n:v for n,v in stats(a,b,0,1300).items()if n in ('cagr','dd','calmar')}))
    for n,rows in out.items():w.rowsave(Q,n+'.csv',rows)
    w.finish(Q,dict(pbo8=pbo[8],pbo6=pbo[6],forward=0));print(w.verified(Q))
if __name__=='__main__':run()
