"""Rebuild MS210L scenarios, cross-check recorded common evidence for remaining controls."""
from .z8_mub_base import *
others=ua.home/'16b-peak150'
def worker(job):
    c,mode,sc=job
    lev=level(c,L,mode)
    x,m=uz.sim(c,L,lev,sc,True)if sc!='normal'else(normal(c,L,mode),normal(c,L,mode,True))
    _,peak,heavy=j.checks.stress(x,m);j.checks.invariant(x)
    if mode=='raw' and sc=='single':
        saved=load(fp(uz.home/'10-delay',c,L))
        for g in ['nav','goal','core','order']:np.testing.assert_allclose(x[g],saved[g],atol=1.e-9,rtol=1.e-10)
        np.testing.assert_allclose(peak,saved['pressure'],atol=1.e-11)
    z.store(fp(pressB,c,L,sc+'-'+mode),nav=x['nav'],cal=x['cal'],rows=x['rows'],turn=x['turn'],goal=x['goal'],core=x['core'],order=x['order'],risk=peak,heavy=heavy,first=m['peak_buy_first'],pending=m['peak_pending'],equity=m['peak_equity'],tie=m['peak_tie_first'])
    print('complete',c,mode,sc,flush=True)
def collect():
    registry={O:table(others,'comparison')}
    registry[B]=registry[T]=table(ua.stress,'compare')
    rr=[];unions=[];alerts=[]
    for c in costs:
        for mode in modes:
            for k in subjects:
                matrix=[]
                for sc in scenes:
                    if k==L:
                        x=load(fp(pressB,c,k,sc+'-'+mode));q=x['risk'];h=x['heavy']
                    else:
                        root=others if k==O else ua.stress
                        raw=pick(table(root,c+'-'+sc+'-'+k),mode=mode)
                        assert [v['day']for v in raw]==list(dates[cut:-1])
                        q,h=([float(w[g]) for w in raw]for g in ['peak','heavy'])
                        if sc=='normal':x=normal(c,k,mode)
                        elif k==B:x=us.sample(c,k,sc,mode)[0]
                        else:x=load(fp(root,c,k,sc+'-'+mode))
                    q,h=map(np.asarray,(q,h))
                    matrix.append(np.column_stack((q,h)))
                    if sc=='normal':
                        _,q0,h0=j.checks.stress(normal(c,k,mode),normal(c,k,mode,True))
                        np.testing.assert_allclose(q0,q,atol=1.e-10)
                        np.testing.assert_allclose(h0,h,atol=1.e-10)
                    for i in np.where((q>=warn)|(h>=warn))[0]:
                        alerts.append(dict(cost=c,key=k,mode=mode,case=sc,day=dates[cut+i],peak=q[i],heavy=h[i],over=max(q[i],h[i])>upper))
                    for ph in ['actual','late','dual','post','native94']:
                        l,r=phases[ph];s=slice(l-cut,r-cut)
                        y=x['nav'][l:r+1];cal=x['cal'][days[l]:days[r]+1]
                        dd=lambda t:max(1.-t/np.maximum.accumulate(t))
                        multiple=y[-1]/y[0];ann=multiple**(365.25/(days[r]-days[l]))-1.;cm=ann/dd(y)
                        if k!=L:
                            v=one(registry[k],key=k,cost=c,mode=mode,phase=ph,case=sc)
                            np.testing.assert_allclose([float(v[unit])for unit in ['cagr','dd','calmar','multiple']],[ann,dd(cal),cm,multiple],atol=1.e-9,rtol=1.e-9)
                        rr.append(dict(cost=c,key=k,mode=mode,case=sc,phase=ph,multiple=multiple,cagr=ann,calmar=cm,dd=dd(cal),peak=max(q[s]),heavy=max(h[s]),warn=sum(q[s]>=warn),over=sum(q[s]>upper),heavyWarn=sum(h[s]>=warn),heavyOver=sum(h[s]>upper)))
                data=np.stack(matrix)
                z.store(pressB/(c+'-'+mode+'-'+k+'.npz'),daily=data)
                for ph in ['actual','late','dual','post','native94']:
                    l,r=phases[ph];p=data[:,l-cut:r-cut]
                    for i,tag in enumerate(['combined','fixed']):
                        a0=p[:,:,i];n,t=np.unravel_index(np.argmax(a0),a0.shape);maxDay=a0.max(0)
                        unions.append(dict(key=k,cost=c,mode=mode,phase=ph,test=tag,peak=a0[n,t],case=scenes[n],day=dates[l+t],warning=sum(maxDay>=warn),over=sum(maxDay>upper),old150=sum(maxDay>1.5),dates='|'.join(dates[l+j0]for j0 in np.where(maxDay>=warn)[0])))
    base0={(q['phase'],q['case'],q['mode'],q['cost']):q for q in rr if q['key']==B}
    for q in rr:
        p=base0[q['phase'],q['case'],q['mode'],q['cost']]
        q.update(relative=q['multiple']/p['multiple']-1.,cmDelta=q['calmar']-p['calmar'],ddDelta=q['dd']-p['dd'])
    csvout(pressB,'union',unions);csvout(pressB,'scenarios',rr);csvout(pressB,'alerts',alerts)
def run():
    if sealed(pressB):return
    assert sealed(planB)
    freeze(pressB,[planB,others,ua.stress,uz.home/'10-delay'],dict(replay=L,scenarios=scenes,raw=1.075,ceiling=upper,alert=warn,design='完整重建MS210L，原版和配平合计32组，余三版复算同窗指标、净值和日期并集，与原证据核对。'))
    try:
        jobs=[(c,m0,sc)for sc in scenes for c in costs for m0 in modes]
        with ProcessPoolExecutor(int(os.getenv('MUB_N','4')))as pool:list(pool.map(worker,jobs))
        collect();end(pressB,subjects=subjects)
    except Exception:fail(pressB);raise
if __name__=='__main__':run()