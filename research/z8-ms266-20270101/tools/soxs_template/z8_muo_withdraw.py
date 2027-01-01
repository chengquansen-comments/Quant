"""Paired switches on the same evolving inventory. Never substitute the reference's past positions."""
from .z8_muo_fit import *
out=home/'14-withdraw'
def episode_windows():
    panel,_=signal();m=panel[:,0]==0
    return list(zip(np.flatnonzero(m&np.r_[True,~m[:-1]]),np.flatnonzero(m&np.r_[~m[1:],True])+1))
def specify():
    rules=[];jobs=[];seen={}
    def add(ref,kind,times):
        spans=tuple(sorted((int(a),int(b))for a,b in times))
        number=(ref,spans)
        if number not in seen:
            label='267C-vs-'+ref+'-'+kind
            seen[number]=label
            for c in costs:jobs.append((ref,c,label,spans))
        rules.append(dict(ref=ref,case=kind,source=seen[number],windows=spans,version='Z8.MS269-omit-'+seen[number]+'@0.1.0'))
    series={c:raw(c,F)for c in costs}
    for i,(s,e)in enumerate(episode_windows()):
        if any(np.any(x['stage'][s:e,9]>1.e-10)for x in series.values()):
            add(T,'repair-'+str(i+1),[(cut+s,cut+e)])
    for ref in (T,M):
        for c in costs:
            r=np.diff(np.log(series[c]['nav']/raw(c,ref)['nav']))
            pos=sorted([(s,e)for s,e in breaks if s>=cut and r[s:e].sum()>1.e-10],key=lambda v:-r[slice(*v)].sum())
            for n in (1,3):
                if len(pos)>=n:add(ref,c+str(n),pos[:n])
    return rules,jobs
def worker(job):
    ref,c,tag,times=job
    seq=[F]*(N+1)
    for s,e in times:seq[s:e]=[ref]*(e-s)
    seq[-1]=seq[-2]
    x,_=sim(c,F,route=seq,minute=False)
    end0=times[0][0]
    for s,e in times:
        if ref==T:assert np.max(x['stage'][s-cut:e-cut,9])==0.
    np.testing.assert_allclose(x['nav'][:end0+1],raw(c,F)['nav'][:end0+1],atol=1.e-8,rtol=1.e-10)
    z.store(fp(out,c,tag),**{k:x[k]for k in ('nav','cal','rows','turn','goal','stage')})
    print('counterfactual',c,tag,flush=True)
def run():
    if sealed(out):return
    assert sealed(fitC)
    plans,jobs=specify()
    freeze(out,[planC,fitC,*stages],dict(settings=plans,description='逐一撤去常规原倍率任一成本实际获准第二档的修复期，仅将该期改为首档并重算所有后续交易。另按主压分别挑选相对266P和267M最有利的一段和三段既有执行区间并切回对应规则，复算原组合，不替换持仓。逐期撤回的影响不可直接相加。'))
    try:
        list(serial(worker,jobs));rows=[]
        refs={(k,c):raw(c,k)for k in (T,M,F)for c in costs}
        for v in plans:
            for c in costs:
                y=load(fp(out,c,v['source']));orig=refs[F,c];ref=refs[v['ref'],c]
                for ph in ('actual','dual','post','late'):
                    l,h=phases[ph];omitted=orig['nav'][h]/orig['nav'][l]/(y['nav'][h]/y['nav'][l])-1.
                    gain=(orig['rows'][l:h,:3]-y['rows'][l:h,:3]).sum()*S
                    rows.append(dict(ref=v['ref'],key=F,cost=c,phase=ph,case=v['case'],source=v['source'],removedEffect=omitted,cash=gain,**a.metric(y,ref,l,h)))
        csvout(out,'checks',rows);end(out,paths=len(jobs),cases=len(plans))
    except Exception:fail(out);raise
if __name__=='__main__':run()
