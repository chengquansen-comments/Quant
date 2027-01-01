"""Counterfactual checks for the alternate policy. No HYPE-stage tuning."""
from .z8_mua_line150 import *
from . import z8_mua_tests as trial
previousAttempt=check150
check150=home/'17b-check150'
def play(job):
    c,label,seq,strength=job
    x,_=sim(c,primary(),minute=False,route=seq,strength=strength)
    source=load(fp(previousAttempt,c,label))
    for q in ('nav','cal','goal','rows'):np.testing.assert_array_equal(source[q],x[q])
    z.store(fp(check150,c,label),turn=x['turn'],nav=x['nav'],cal=x['cal'],rows=x['rows'],goal=x['goal'])
    print('check150',c,label,flush=True)
def run():
    if sealed(check150):return
    assert sealed(rev)
    k=primary()
    with patch.object(trial,'selected',lambda:k):
        controls0={name:v for name,v in trial.define().items()if name.startswith('remove-')}
    all0={};codeset={}
    for tag,v in controls0.items():
        seq=[k]*(N+1)
        for l,r in v['segments']:seq[l:r]=[v['ref']]*(r-l)
        code=tuple(seq),1.
        if code not in all0:all0[code]=tag
        codeset[tag]=all0[code]
    for name,v in [('low',.8),('high',1.2)]:
        all0[((k,)*(N+1),v)]=name
        codeset[name]=name
    freeze(check150,[rev,matched,metrics],dict(retry='补存上次未导出的换手列。完全相同的请求和路径，逐值核对原净值、日历、目标和贡献。',failed=digest(previousAttempt/'failed_run.json'),description=scope,ids={name:'Z8.MS214-risk150-'+name+'@0.1.0'for name in codeset},paths=codeset,key=k,replay=controls0,scope='按新上限锁定对象补做与两个对照的最大和前三贡献段撤销与两邻档检验。与原阶段相同区间，主、压各自选段。已见历史，不能重选。'))
    try:
        jobs=[(c,name,list(seq),factor)for (seq,factor),name in all0.items()for c in costs]
        with ProcessPoolExecutor(int(os.getenv('MUA_N','2')))as pool:list(pool.map(play,jobs))
        rr=[]
        for c in costs:
            for label,key in codeset.items():
                v=load(fp(check150,c,key))
                for g in [B,D]:
                    ref=path(c,g)
                    for ph in ('actual','late','dual','post'):
                        l,r=phases[ph]
                        rr.append(dict(key=k,source=key,case=label,ref=g,cost=c,phase=ph,**a.metric(v,ref,l,r)))
        csvout(check150,'replay',rr);end(check150,review=version,winner=k,jobs=len(jobs))
    except Exception:fail(check150);raise
if __name__=='__main__':run()