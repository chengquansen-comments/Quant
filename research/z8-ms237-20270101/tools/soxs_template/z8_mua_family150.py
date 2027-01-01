"""Preserve all candidate paths and use the prior search population once."""
from .z8_mua_metrics import *
from .z8_mua_line150 import rev,check150,scope as policy_description,line,version,primary
family150=home/'18-family150'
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
                for k in active:
                    for c in costs:
                        q=rb.dsr(arr[c],slots[cols.index(k)],len(names)+2)
                        tab['dsr'].append(dict(key=k,cost=c,phase=ph,trials=len(names)+2,**(q or {})))


def run():
    if sealed(family150):return
    assert sealed(check150)and sealed(tests)
    freeze(family150,[rev,tests,check150],dict(review=version,count=1362,note='累计1360条加新对象两邻档，同窗联合去重。两个中断旧版本加在DSR罚项，1364次。原族不改。'))
    try:
        tab=defaultdict(list);population(tab)
        for n,v in tab.items():csvout(family150,n,v)
        end(family150,winner=primary(),review=version)
    except Exception:fail(family150);raise
if __name__=='__main__':run()