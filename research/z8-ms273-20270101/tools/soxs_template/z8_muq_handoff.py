"""Execution stresses under matched and original scales. Persist daily worst cases by obligation."""
from .z8_muq_fit import *
from . import z8_mtz_stress as oldStress
priorL=R/'z8-ms215-200_20270101'/'01-pressure'
from .z8_muq_book_r1 import sim
initialPress=pressC
pressC=home/'06b-pressure'
def location(key):
    return pressC if key.startswith('single-') else initialPress
def keysC():return subjects
def environment(c,k,mode,sc):
    lev=scale(c,k,mode)
    if k in anchors:
        assert lev==priorC.scale(c,k,mode)
        source=(priorC.home/'06-pressure')
        x=load(fp(source,c,k,sc+'-'+mode))
        if sc=='single':
            oldfile=source/(c+'-'+k+'-funds-'+mode+'.npz')
            atomic_write(pressC/oldfile.name,oldfile.read_bytes())
        if sc=='normal':
            for f in ('nav','goal','core','order'):np.testing.assert_allclose(x[f],book(c,k,mode)[f],rtol=1.e-10,atol=1.e-9)
        return x,x['pressure'],x['heavy'],x['parts']
    if sc=='normal':x,m=book(c,k,mode),book(c,k,mode,True)
    else:x,m=sim(c,k,lev,sc,True)
    if sc=='single':
        cash=x['book'][:,4]/S;held=x['prior'];target=x['third'];owed=x['decision'][:,22]
        assert np.all(cash+1.e-8>=held) and np.all(owed+1.e-8>=np.maximum(held,target))
        z.store(pressC/(c+'-'+k+'-funds-'+mode+'.npz'),cash=cash,held=held,target=target,owed=owed)
    _,p,h=j.checks.stress(x,m);j.checks.invariant(x)
    q=x['priority'];prior=np.r_[False,(q[:-1,7]+q[:-1,8])>1e-10];amount=q[:,7]+q[:,8]
    assert not np.any((q[:,8]>1e-10)&~prior)
    assert np.max(amount-np.where(prior,.05,.025))<=1e-9
    assert np.all(amount<=np.maximum(0.,2.*np.minimum(q[:,1],q[:,2])-np.maximum(0.,q[:,0]-q[:,3]))+1e-8)
    sale=x['sales'];last=np.vstack((np.zeros_like(sale[:1]),sale[:-1]))
    inc=np.maximum(0.,sale-last)
    pace=np.where(np.any((last<=1.e-10)&(inc>1.e-10),axis=1),.025,.05)
    assert np.all(inc.sum(1)<=pace+1.e-9)
    z.store(pressC/(c+'-'+k+'-permissions-'+sc+'-'+mode+'.npz'),sales=sale,priority=q,pace=pace,transfer=x['transfer'])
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
def checkNormal(job):
    c,k=job
    x,m=sim(c,k,1.075,'normal',True)
    for group,ref0 in [(x,raw(c,k)),(m,raw(c,k,True))]:
        for key in group:np.testing.assert_array_equal(group[key],ref0[key],err_msg=key)
    return dict(key=k,cost=c,fields=len(x)+len(m),exact=1)
def run():
    if sealed(pressC):return
    assert sealed(initialPress)
    deep=keysC()
    freeze(pressC,[fitC,initialPress],dict(deep=deep,allModels=subjects,cases=scenes,revision='r1',scope='最初延迟情景在交接首期错误关闭篮子倾斜。依据原234A的入口顺序恢复首次2.5点倾斜，保留延迟库存许可。未动信号定义、参数和常规选择。全量重算延迟一期，常规五版双成本独立逐字段复现。其余七种环境逐项沿用06-pressure。初测保留，不作结论。'))
    try:
        normal=list(serial(checkNormal,[(c,k)for k in variants for c in costs]))
        csvout(pressC,'normal',normal)
        jobs=[(c,k,'single')for k in subjects for c in costs]
        rows=sum(serial(worker,jobs),[])
        unchanged=[]
        for v in table(initialPress,'scenarios'):
            if v['case']=='single':continue
            unchanged.append({f:val if f in ('key','mode','cost','case','phase')else float(val)for f,val in v.items()})
        rows+=unchanged
        assert len(rows)==len(subjects)*len(modes)*len(costs)*len(scenes)*5
        check=[]
        for c in costs:
            for mode in modes:
                base=load(fp(pressC,c,G,'single-'+mode))
                for k in variants:
                    first=load(fp(initialPress,c,k,'single-'+mode))
                    now=load(fp(pressC,c,k,'single-'+mode))
                    check.append(dict(key=k,cost=c,mode=mode,firstETH=first['goal'][0,1],originalETH=base['goal'][0,1],nowETH=now['goal'][0,1],beforeMax=max(abs(first['nav']-base['nav'])),nowMax=max(abs(now['nav']-base['nav'])),fieldsEqual=all(np.array_equal(now[q],base[q])for q in base)))
        csvout(pressC,'handoff',check)
        ref={(v['mode'],v['cost'],v['case'],v['phase']):v for v in rows if v['key']==B}
        for r in rows:
            base=ref[r['mode'],r['cost'],r['case'],r['phase']]
            r.update(relative=r['multiple']/base['multiple']-1.,cmDelta=r['calmar']-base['calmar'],ddDelta=r['dd']-base['dd'])
        table0=[];warning=[]
        for k in subjects:
            env=scenes if k in deep else scenes[:2]
            for c in costs:
                for mode in modes:
                    data=[load(fp(location(sc+'-'+mode),c,k,sc+'-'+mode))for sc in env]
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
