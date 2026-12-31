"""Cumulative overfitting audit. Matching, ablations and chronological schedules never compete."""
from .z8_mti_proof_r1 import *
from .z8_mtf_audit_r1 import ret, panel, prefixcheck
familydir=home/'04b-cohort'
def get_i(c,k):
    if k in models:return regular(c,k)
    if k in ['143L','143H']:return regular(c,k,alt)
    return full(c,k)
def scores(tab):
    base={c:[]for c in costs}
    for group in ['MS','BZW']:
        x=load(panel/f'{group}.npz')
        for c in costs:base[c].append(x[c])
    names=[*refs,*choices,'143L','143H']
    loc={c:np.stack([ret(get_i(c,k))for k in names],1)for c in costs}
    for c in costs:
        old=base124.new+list(D0.variants())
        base[c].append(np.stack([ret(baseAudit.data(c,t))for t in old],1))
        old=parentRun.new+list(E0.variants())
        base[c].append(np.stack([ret(parentRun.data(c,t))for t in old],1))
        old=list(F.bench)+F.new+list(F.variants())
        base[c].append(np.stack([ret(F.data(c,t))for t in old],1))
        base[c].append(ret(load(prefixcheck/f'{c}-135P.npz'))[:,None])
        paths0=[ce.c0,*([ce.c1]*4),ce.rootCE/'01b-reentry-only']
        base[c].append(np.stack([ret(load(p/f'{c}-CE0{i}-normal.npz')) for i,p in enumerate(paths0)],1))
    priorLabels=[u+str(i)for u,n in [('oldMS',419),('oldBZ',130),('prevMS',12),('loopE',12),('loopF',21),('postHocP',1),('CE',6)]for i in range(n)]
    for scope,x,labels,num in [('local',loc,names,len(names)),('union',{c:np.column_stack([loc[c],*base[c]])for c in costs},names+priorLabels,627+len(choices)+2)]:
        assert len(labels)==x['main'].shape[1] and len(set(labels))==len(labels)
        for ph in ['full','pre','post','late']:
            l,r=spans[ph];seen={};unique=[];indices=[]
            for i,k in enumerate(labels):
                code=b''.join(np.rint(x[c][l:r,i]*1.e10).astype('i8').tobytes()for c in costs)
                if code not in seen:seen[code]=len(unique);unique.append(i)
                indices.append(seen[code])
                tab['family'].append(dict(scope=scope,phase=ph,key=k,representative=labels[unique[indices[-1]]]))
            work={c:x[c][l:r,unique]for c in costs}
            for n in (6,8):
                p=z.rb.audit.pbo(work,n,[labels[t]for t in unique])
                tab['pbo'].append(dict(scope=scope,phase=ph,blocks=n,total=num,unique=len(unique),pbo=p['pbo'],ties=sum(q['rank_fraction']==.5 for q in p['splits'])))
                for row in p['splits']:tab['splits'].append(dict(scope=scope,phase=ph,blocks=n,**row))
            for k in names:
                for c in costs:
                    v=z.rb.dsr(work[c],indices[labels.index(k)],num)
                    if v:tab['dsr'].append(dict(cost=c,phase=ph,key=k,scope=scope,**v))

def run():
    if check(familydir):return
    assert check(alt) and base124.check(panel)
    freeze(familydir,'143-cohort',[plan,alt,panel,prefixcheck],dict(count=635,raw='上一轮627项加六个新版本和两个邻档，主压日收益联合去重。原倍率累计及局部选模。不是压力、匹配及事件组合再选。'))
    try:
        t=defaultdict(list);scores(t)
        for name,rows in t.items():save(familydir,name,rows)
        finish(familydir,selected=lead())
    except Exception as err:failed(familydir,err);raise
if __name__=='__main__':run()
