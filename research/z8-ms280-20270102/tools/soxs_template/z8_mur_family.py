"""Preserve all candidate paths and use the prior search population once."""
from .z8_mub_base import *
from . import z8_mud_fit as fusion,z8_mue_fit as previousE,z8_muf_tests_r2 as previousF,z8_mug_fit as previousG,z8_muh_fit as previousJ,z8_mui_fit as previousK,z8_muj_fit as previousL,z8_muk_fit as iteration
from . import z8_muc_fit_r2 as revised,z8_muc_book_r1 as draft
from . import z8_mul_fit as previousN
from . import z8_mum_fit as previousO,z8_muo_fit as previousQ,z8_mup_fit as previousR,z8_muq_fit as previousS,z8_mur_fit as currentRun
from .z8_muo_bridge_r1 import bridgeC
plus=currentRun.familyC
probeNew=iteration.home/'19-isolate'
channels=previousK.home/'20-channels'
probe=previousG.home/'14c-ablation'
check150=ua.home/'17b-check150'
from . import z8_mtu_fit_r1 as previous
def population(tab):
    past=load(old.lineage.L/'families.npz');o=load(old.first/'05-audit/matrix.npz')
    base112=load(old.oldAudit/'local.npz');current=load(old.A/'local.npz')
    names=list(past['keys'])+list(o['keys'])[1:]+['old/'+k for k in base112['keys'][1:]]+list(current['keys'][1:])
    assert len(names)==1296 and len(set(names))==len(names)
    daily=lambda x:np.diff(x['nav'])/x['nav'][:-1]
    both={c:np.column_stack([past[c],o[c][:,1:],base112[c][:,1:],current[c][:,1:]])for c in costs}
    assert all(q in names for q in ['D06',J])
    for k in ['D06',J]:
        for c in costs:np.testing.assert_allclose(both[c][:,names.index(k)],daily(studyZ.path(c,k)),atol=1.e-12)
    for c in costs:
        parent=[daily(previous.path(c,k))for k in previous.active]+[daily(load(fp(previous.tests,c,k)))for k in ['low','high']]
        both[c]=np.column_stack((both[c],np.stack(parent,axis=1)))
    names+=[*previous.active,'193low','193high']
    assert len(names)==1307
    for c in costs:
        last=[daily(archive.path(c,k))for k in archive.active]+[daily(load(fp(archive.tests,c,k)))for k in ['low','high']]
        both[c]=np.column_stack((both[c],np.stack(last,axis=1)))
    names+=[*archive.active,'197low','197high']
    assert len(names)==1318
    for c in costs:
        before=[daily(lastStudy.path(c,k))for k in [E]+lastStudy.active]+[daily(load(fp(lastStudy.tests,c,k)))for k in ['low','high']]
        both[c]=np.column_stack((both[c],np.stack(before,axis=1)))
    names+=[E,*lastStudy.active,'202low','202high']
    assert len(set(names))==1330
    for c in costs:
        lastY=[daily(studyY.path(c,k))for k in studyY.active]+[daily(load(fp(studyY.tests,c,k)))for k in ['low','high']]
        both[c]=np.column_stack((both[c],np.stack(lastY,axis=1)))
    names+=[*studyY.active,'206low','206high']
    assert len(set(names))==1340
    for c in costs:
        lastZ=[daily(studyZ.path(c,k))for k in studyZ.active]+[daily(load(fp(studyZ.tests,c,k)))for k in ['low','high']]
        both[c]=np.column_stack((both[c],np.stack(lastZ,axis=1)))
    names+=[*studyZ.active,'210low','210high']
    assert len(set(names))==1350
    additions=active+['low','high']
    for c in costs:
        allnew=[daily(path(c,k))for k in active]+[daily(load(fp(tests,c,k)))for k in ['low','high']]
        both[c]=np.column_stack((both[c],np.stack(allnew,axis=1)))
    names+=additions
    assert len(set(names))==1350+len(additions)
    for c in costs:
        plus=[daily(load(fp(check150,c,k)))for k in ['low','high']]
        both[c]=np.column_stack((both[c],np.stack(plus,axis=1)))
    names+=['214risk150low','214risk150high']
    assert len(set(names))==1362
    for c in costs:
        nxt=[daily(load(fp(checkB,c,k+'-'+tag)))for k in (L,T)for tag in ('low','high')]
        for tag in ('low','high'):
            np.testing.assert_array_equal(daily(load(fp(checkB,c,O+'-'+tag))),daily(load(fp(check150,c,tag))))
        both[c]=np.column_stack((both[c],np.stack(nxt,axis=1)))
        for k in focus:np.testing.assert_allclose(both[c][:,names.index(k)],daily(normal(c,k,'raw')),atol=1.e-12)
    names+=[k+'-'+tag for k in (L,T)for tag in ('low','high')]
    assert len(set(names))==1366
    appendix=[]
    for key in revised.variants:appendix+=['diagnostic-'+key,key,key+'-low',key+'-high']
    for c in costs:
        new=[]
        for key in revised.variants:
            new+=[daily(draft.raw(c,key)),daily(revised.raw(c,key))]
            new+=[daily(load(fp(revised.testsC,c,key+'-'+tag)))for tag in ('low','high')]
        both[c]=np.column_stack((both[c],np.stack(new,axis=1)))
    names+=appendix
    assert len(set(names))==1398
    for c in costs:
        more=[]
        for k in fusion.variants:
            more.append(daily(fusion.raw(c,k)))
            more+=[daily(load(fp(fusion.testsC,c,k+'-'+v)))for v in ('low','high')]
        both[c]=np.column_stack((both[c],np.stack(more,axis=1)))
    for k in fusion.variants:names.extend([k,k+'-low',k+'-high'])
    assert len(set(names))==1422
    for c in costs:
        extra0=[]
        for k in previousE.variants:
            extra0.append(daily(previousE.raw(c,k)))
            extra0+=[daily(load(fp(previousE.testsC,c,k+'-'+v)))for v in ('low','high')]
        both[c]=np.column_stack((both[c],np.stack(extra0,axis=1)))
    for k in previousE.variants:names.extend([k,k+'-low',k+'-high'])
    assert len(set(names))==1446
    for c in costs:
        extra0=[]
        for k in previousF.variants:
            extra0.append(daily(previousF.raw(c,k)))
            extra0+=[daily(load(fp(previousF.testsC,c,k+'-'+v)))for v in ('low','high')]
        both[c]=np.column_stack((both[c],np.stack(extra0,axis=1)))
    for k in previousF.variants:names.extend([k,k+'-low',k+'-high'])
    assert len(set(names))==1461
    for c in costs:
        extra0=[]
        for k in previousG.variants:
            extra0.append(daily(previousG.raw(c,k)))
            extra0+=[daily(load(fp(previousG.testsC,c,k+'-'+v)))for v in ('low','high')]
        both[c]=np.column_stack((both[c],np.stack(extra0,axis=1)))
    for k in previousG.variants:names.extend([k,k+'-low',k+'-high'])
    assert len(set(names))==1476
    for c in costs:
        control=[daily(load(fp(probe,c,k)))for k in ('P100','C100','uncentered')]
        both[c]=np.column_stack((both[c],np.stack(control,axis=1)))
    names.extend(['diag236-'+k for k in ('P100','C100','uncentered')])
    assert len(set(names))==1479
    for c in costs:
        extra0=[]
        for k in previousJ.variants:
            extra0.append(daily(previousJ.raw(c,k)))
            extra0+=[daily(load(fp(previousJ.testsC,c,k+'-'+v)))for v in ('low','high')]
        both[c]=np.column_stack((both[c],np.stack(extra0,axis=1)))
    for k in previousJ.variants:names.extend([k,k+'-low',k+'-high'])
    assert len(set(names))==1494
    for c in costs:
        extra0=[]
        for k in previousK.variants:
            extra0.append(daily(previousK.raw(c,k)))
            extra0+=[daily(load(fp(previousK.testsC,c,k+'-'+v)))for v in ('low','high')]
        both[c]=np.column_stack((both[c],np.stack(extra0,axis=1)))
    for k in previousK.variants:names.extend([k,k+'-low',k+'-high'])
    assert len(set(names))==1509
    for c in costs:
        a1=[daily(load(fp(channels,c,k)))for k in ('pause','sell')]
        both[c]=np.column_stack((both[c],np.stack(a1,axis=1)))
    names.extend(['MS244-diagnostic-pause','MS244-diagnostic-sell'])
    assert len(set(names))==1511
    for c in costs:
        np.testing.assert_allclose(daily(previousL.raw(c,'245P')),both[c][:,names.index('MS244-diagnostic-pause')],atol=1.e-12)
        extra0=[]
        for k in previousL.variants:
            if k!='245P':extra0.append(daily(previousL.raw(c,k)))
            extra0+=[daily(load(fp(previousL.testsC,c,k+'-'+v)))for v in ('low','high')]
        both[c]=np.column_stack((both[c],np.stack(extra0,axis=1)))
    names[names.index('MS244-diagnostic-pause')]='245P'
    for k in previousL.variants:
        if k!='245P':names.append(k)
        names.extend([k+'-low',k+'-high'])
    assert len(set(names))==1525
    for c in costs:
        new=[]
        for k in iteration.variants:
            new.append(daily(iteration.raw(c,k)))
            new+=[daily(load(fp(iteration.testsC,c,k+'-'+v)))for v in ('low','high')]
        both[c]=np.column_stack((both[c],np.stack(new,axis=1)))
    for k in iteration.variants:names.extend([k,k+'-low',k+'-high'])
    assert len(set(names))==1540
    for c in costs:
        extra3=[daily(load(fp(probeNew,c,k)))for k in ('parkOnly','fixedTrend')]
        both[c]=np.column_stack((both[c],np.stack(extra3,axis=1)))
    names.extend(['MS252-diagnostic-park','MS252-diagnostic-fixed'])
    assert len(set(names))==1542
    for c in costs:
        fresh=[]
        for k in previousN.variants:
            fresh.append(daily(previousN.raw(c,k)))
            fresh+=[daily(load(fp(previousN.testsC,c,k+'-'+v)))for v in ('low','high')]
        both[c]=np.column_stack((both[c],np.stack(fresh,axis=1)))
    for k in previousN.variants:names.extend([k,k+'-low',k+'-high'])
    assert len(set(names))==1557
    for c in costs:
        fresh=[]
        for k in previousO.variants:
            fresh.append(daily(previousO.raw(c,k)))
            fresh+=[daily(load(fp(previousO.testsC,c,k+'-'+v)))for v in ('low','high')]
        both[c]=np.column_stack((both[c],np.stack(fresh,axis=1)))
    for k in previousO.variants:names.extend([k,k+'-low',k+'-high'])
    assert len(set(names))==1569
    from . import z8_mun_runs_r1 as capacity
    assert capacity.sealed(capacity.rawC)
    for c in costs:
        prior=[daily(load(capacity.file(capacity.rawC,c,b,k)))for b in capacity.anchors for k in capacity.variants]
        both[c]=np.column_stack((both[c],np.stack(prior,axis=1)))
    names.extend(['probe-'+b+'-'+k for b in capacity.anchors for k in capacity.variants])
    assert len(set(names))==1589
    for c in costs:
        fresh=[]
        for k in previousQ.variants:
            fresh.append(daily(previousQ.raw(c,k)))
            fresh+=[daily(load(fp(previousQ.testsC,c,k+'-'+v)))for v in ('low','high')]
        both[c]=np.column_stack((both[c],np.stack(fresh,axis=1)))
    for k in previousQ.variants:names.extend([k,k+'-low',k+'-high'])
    assert len(set(names))==1604
    for c in costs:both[c]=np.column_stack((both[c],daily(load(fp(bridgeC,c,'268B','raw')))))
    names.append('268B-pilot')
    assert len(set(names))==1605
    for c in costs:
        fresh=[]
        for k in previousR.variants:
            fresh.append(daily(previousR.raw(c,k)))
            fresh+=[daily(load(fp(previousR.testsC,c,k+'-'+v)))for v in ('low','high')]
        both[c]=np.column_stack((both[c],np.stack(fresh,axis=1)))
    for k in previousR.variants:names.extend([k,k+'-low',k+'-high'])
    assert len(set(names))==1620
    for c in costs:
        fresh=[]
        for k in previousS.variants:
            fresh.append(daily(previousS.raw(c,k)))
            fresh+=[daily(load(fp(previousS.testsC,c,k+'-'+v)))for v in ('low','high')]
        both[c]=np.column_stack((both[c],np.stack(fresh,axis=1)))
    for k in previousS.variants:names.extend([k,k+'-low',k+'-high'])
    assert len(set(names))==1635
    for c in costs:
        fresh=[]
        for k in currentRun.variants:
            fresh.append(daily(currentRun.raw(c,k)))
            fresh+=[daily(load(fp(currentRun.testsC,c,k+'-'+v)))for v in ('low','high')]
        both[c]=np.column_stack((both[c],np.stack(fresh,axis=1)))
    for k in currentRun.variants:names.extend([k,k+'-low',k+'-high'])
    assert len(set(names))==1653
    for scope in ('union',):
        cols=names if scope=='union'else keys
        mat=both if scope=='union'else {c:np.column_stack([daily(book(c,k,scope))for k in keys])for c in costs}
        for ph in ['full','actual','late','pre','dual','post']:
            if scope=='clean'and ph in ('full','pre'):continue
            l,h0=phases[ph]
            used={};indices=[];slots=[]
            for i,lab in enumerate(cols):
                code=tuple(np.rint(mat[c][l:h0,i]*1.e10).astype('i8').tobytes() for c in costs)
                if code not in used:used[code]=len(indices);indices.append(i)
                slots.append(used[code])
                tab['family'].append(dict(scope=scope,phase=ph,key=lab,first=cols[indices[slots[-1]]]))
            arr={c:mat[c][l:h0,indices]for c in costs}
            for n in (6,8):
                res=rb.audit.pbo(arr,n,[cols[i]for i in indices])
                tab['pbo'].append(dict(scope=scope,phase=ph,n=n,records=len(cols),unique=len(indices),pbo=res['pbo'],ties=sum(v['rank_fraction']==.5 for v in res['splits'])))
                for item in res['splits']:tab['splits'].append(dict(scope=scope,phase=ph,n=n,**item))
            if scope=='union':
                for k in currentRun.variants:
                    for c in costs:
                        q=rb.dsr(arr[c],slots[cols.index(k)],len(names)+6)
                        tab['dsr'].append(dict(key=k,cost=c,phase=ph,trials=len(names)+6,**(q or {})))


def run():
    out=plus
    if currentRun.sealed(out):return
    assert currentRun.sealed(currentRun.testsC)and previousS.sealed(previousS.familyC)
    currentRun.freeze(out,[currentRun.testsC,previousS.familyC],dict(total=1653,dsr=1659,meaning='原1635条加六条干预和十二邻档，按区间双成本去重，另有历史六次中断。'))
    try:
        tab=defaultdict(list);population(tab)
        for name,rr in tab.items():csvout(out,name,rr)
        currentRun.end(out,count=1653)
    except Exception:currentRun.fail(out);raise
if __name__=='__main__':run()
