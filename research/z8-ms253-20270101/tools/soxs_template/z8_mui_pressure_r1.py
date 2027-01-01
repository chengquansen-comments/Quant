"""Execution stresses under matched and original scales. Persist daily worst cases by obligation."""
from .z8_mui_fit import *
from .z8_mui_book_r1 import sim
firstRun=pressC
pressC=home/'06b-pressure'
from . import z8_mtz_stress as oldStress
priorL=R/'z8-ms215-200_20270101'/'01-pressure'
def keysC():return subjects
def environment(c,k,mode,sc):
    lev=scale(c,k,mode)
    file=fp(firstRun,c,k,sc+'-'+mode)
    if sc=='half'and file.exists():
        x=load(file);assert np.isfinite(x['nav']).all() and x['pressure'].shape==(1300,)
        np.testing.assert_allclose(np.diff(x['nav'])/x['nav'][:-1],x['rows'][:,:3].sum(1),atol=1.e-9)
        return x,x['pressure'],x['heavy'],x['parts']
    if sc=='single':
        x,m=sim(c,k,lev,sc,True)
        cash=x['book'][:,4]/S;held=x['prior'];target=x['third'];owed=x['decision'][:,22]
        assert np.all(cash+1.e-8>=held) and np.all(owed+1.e-8>=np.maximum(held,target))
        z.store(pressC/(c+'-'+k+'-funds-'+mode+'.npz'),cash=cash,held=held,target=target,owed=owed)
        _,p,h=j.checks.stress(x,m);j.checks.invariant(x)
        if k in anchors:
            ref=load(fp(priorC.pressC,c,k,sc+'-'+mode))
            for f in ('nav','cal','core','goal'):np.testing.assert_allclose(x[f],ref[f],rtol=1.e-10,atol=1.e-8)
            for u,v in ((p,ref['pressure']),(h,ref['heavy'])):np.testing.assert_allclose(u,v,atol=1.e-9)
        return x,p,h,np.stack([m['peak_'+q]for q in ('equity','pending','buy_first','tie_first')],1)
    if k in anchors:
        assert lev==priorC.scale(c,k,mode)
        source=priorC.pressC
        x=load(fp(source,c,k,sc+'-'+mode))
        if sc=='normal':
            for f in ('nav','goal','core','order'):np.testing.assert_allclose(x[f],book(c,k,mode)[f],rtol=1.e-10,atol=1.e-9)
        return x,x['pressure'],x['heavy'],x['parts']
    if sc=='normal':x,m=book(c,k,mode),book(c,k,mode,True)
    else:x,m=sim(c,k,lev,sc,True)
    _,p,h=j.checks.stress(x,m);j.checks.invariant(x)
    return x,p,h,np.stack([m['peak_'+q]for q in ('equity','pending','buy_first','tie_first')],1)
def worker(job):
    c,k,sc=job
    out=[];cache={}
    for mode in modes:
        mult=scale(c,k,mode)
        if mult not in cache:cache[mult]=environment(c,k,mode,sc)
        x,p,h,parts=cache[mult]
        assert p.shape==h.shape==(1300,) and x['nav'].shape==(N+1,)
        z.store(fp(pressC,c,k,sc+'-'+mode),nav=x['nav'],cal=x['cal'],pressure=p,heavy=h,parts=parts,goal=x['goal'],core=x['core'],rows=x['rows'],order=x['order'])
        for ph in ('actual','late','dual','post','native94'):
            l,r=phases[ph];s=slice(l-cut,r-cut)
            nav=x['nav'][l:r+1];cal=x['cal'][days[l]:days[r]+1]
            dd=lambda v:max(1.-v/np.maximum.accumulate(v))
            terminal=nav[-1]/nav[0]
            ann=terminal**(365.25/(days[r]-days[l]))-1.
            out.append(dict(key=k,mode=mode,case=sc,cost=c,phase=ph,cagr=ann,dd=dd(cal),multiple=terminal,calmar=ann/dd(nav),peak=max(p[s]),heavy=max(h[s]),alerts=sum(p[s]>=1.),heavyAlerts=sum(h[s]>=1.),breaches=sum(np.maximum(p[s],h[s])>2.)))
    print('stress',c,k,sc,flush=True)
    return out
def run():
    if sealed(pressC):return
    assert sealed(fitC)
    deep=keysC()
    assert priorC.sealed(priorC.pressC)
    freeze(pressC,[fitC,priorC.pressC],dict(first=digest(firstRun/'failed_run.json'),checked={f.name:digest(f)for f in firstRun.glob('*-half-*.npz')},correction='原延迟环境允许第三仓延后目标名义超过当日现金预留。首次断言误将名义视为现金，改按原引擎分别核对旧仓本金与最大名义义务；正常环境仍执行更严格的原断言，原同场景重放三个对照。保留200%上限与原硬审批，未调参。'.replace('；','。'),deep=deep,allModels=subjects,cases=scenes,scope='所有五个新增和三个对照均完整八环境，原倍率及仅调加密的等风险。复用完全相同倍率下的已有可验对照，其他均逐期真实义务重演。100%预警，超过200%超限。'))
    try:
        jobs=[(c,k,sc)for sc in scenes for k in [*variants,*anchors]for c in costs]
        with ProcessPoolExecutor(int(os.environ.get('MUI_N','6')))as pool:rows=sum(pool.map(worker,jobs),[])
        ref={(v['mode'],v['cost'],v['case'],v['phase']):v for v in rows if v['key']==B}
        for r in rows:
            base=ref[r['mode'],r['cost'],r['case'],r['phase']]
            r.update(relative=r['multiple']/base['multiple']-1.,cmDelta=r['calmar']-base['calmar'],ddDelta=r['dd']-base['dd'])
        table0=[];warning=[]
        for k in subjects:
            env=scenes if k in deep else scenes[:2]
            for c in costs:
                for mode in modes:
                    data=[load(fp(pressC,c,k,sc+'-'+mode))for sc in env]
                    for key in ['pressure','heavy']:
                        mat=np.stack([v[key]for v in data])
                        for ph in ('actual','dual','post','late'):
                            l,r=phases[ph];t=mat[:,l-cut:r-cut]
                            high=t.max(0);i,d=np.unravel_index(t.argmax(),t.shape)
                            table0.append(dict(key=k,mode=mode,cost=c,phase=ph,n=len(env),type=key,peak=t[i,d],case=env[i],date=dates[l+d],alerts=sum(high>=1.),over=sum(high>2.),dates='|'.join(dates[l+ix]for ix in np.flatnonzero(high>=1.))))
                        for j0,i in np.argwhere(mat>=1.):
                            v=data[j0];warning.append(dict(key=k,cost=c,mode=mode,case=env[j0],day=dates[i+cut],type=key,peak=mat[j0,i],btc=v['goal'][i,0],heldBTC=v['core'][i,0],sem=sum(abs(v['goal'][i,4:])),alts=sum(v['goal'][i,1:4]),**dict(zip(['held','pending','buyFirst','sameMinute'],v['parts'][i]))))
        csvout(pressC,'scenarios',rows);csvout(pressC,'union',table0);csvout(pressC,'warnings',warning)
        end(pressC,deep=deep)
    except Exception:fail(pressC);raise
if __name__=='__main__':run()