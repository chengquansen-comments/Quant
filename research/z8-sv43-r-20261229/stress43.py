"""Post-screen refutation of frozen R simplifications, never promote."""
import subprocess
from run43b import *
import run43b as lib
from functools import lru_cache
@lru_cache(None)
def path(c,k):
    with np.load(afile(c,k))as z:return dict(nav=z['nav'],cal=z['cal'])
def scope():
    def measure(c,k):
        v=path(c,k);y=v['nav'];z=v['cal']
        return y[-1]/y[0],max(1-z/np.maximum.accumulate(z)),gate.engine.nav_stats(y,ds)['calmar']
    def keep(k):
        for c in s.cost:
            a,b=measure(c,k),measure(c,REF)
            if a[0]<b[0]-1e-9 or a[1]>b[1]+1e-12:return False
        return True
    def floor(k,i=1301):
        return min(gate.engine.nav_stats(path(c,k)['nav'][:i],ds[:i])['calmar']for c in s.cost)
    econ=[k for k in SPECS if SPECS[k][-1] and any(not np.array_equal(path(c,k)['nav'],path(c,REF)['nav'])for c in s.cost)]
    passed=[k for k in econ if keep(k)]
    chosen=max(passed or econ,key=floor);keys=list(dict.fromkeys([K,chosen]))
    plan={}
    for k in keys:
        groups={}
        for c in s.cost:
            r=np.log(path(c,k)['nav']/path(c,REF)['nav'])
            inc=[r[h]-r[l]for l,h in s.old.blocks]
            groups[c]=sorted([i for i,d in enumerate(inc)if d>1e-10],key=lambda i:-inc[i])[:3]
        schedules={}
        for c,g in groups.items():
            if g:schedules['best'+c]=g[:1];schedules['top'+c]=g
        plan[k]=schedules
    folds=[]
    for i in range(504,1300,126):
        ranking={k:floor(k,i)for k in SPECS if k!=E}
        use=max(ranking,key=ranking.get);end=min(1300,i+126)
        folds.append(dict(train_end=ds[i-1],start=i,start_day=ds[i],end=end,key=use,floor=ranking[use]))
    return dict(target=chosen,protected=passed,keys=keys,omit=plan,walk=folds,execution=origin.CASES,
        extra='delay方向目标及外层资金选择延迟一日；gauge只换方向20日位置与斜率输入为SOXX；early从2017年起；保持周度短模块。对R与K及选中者复核原六压力，原生94期。R与等价版核对同输入。等名义较高者减量且只减不增。')
def work(c,detail):
    s.boot();setup()
    keys=[REF,*detail['keys']]
    selections={}
    def replay(k,t,scenario='normal',plan=None):
        tag=k+'_'+t
        a=runone(c,k,scenario,plan)
        put(check/f'{c}-{tag}.npz',a)
        if k==REF:
            u=runone(c,E,scenario,plan)
            assert same(a,u,a)
            put(check/f'{c}-{E}_{t}.npz',u)
        if scenario=='early':return
        custom=newleg(c,check,tag)
        x=account(c,k,custom=custom)
        put(check/f'{t}-{c}-{k}.npz',x);print(c,k,t,flush=True)
    for k in keys:
        for t in ('delay','early'):replay(k,t,t)
        saved=lib.signal
        try:
            lib.signal={day:dict(row,SMH=dict(row['SMH'],above20=row['SOXX']['above20'],rising20=row['SOXX']['rising20'])) if day>=ds[0] else row for day,row in saved.items()}
            replay(k,'gauge',plan={ds[0]:k})
        finally:lib.signal=saved
    for case in origin.CASES[1:]:
        if case=='native':s.nt.prepare_native()
        for k in keys:
            x=account(c,k,case)
            put(check/f'{case}-{c}-{k}.npz',x)
            print(c,k,case,flush=True)
    for k in keys[1:]:
        a=load(afile(c,k));b=load(afile(c,REF))
        high,lo,name=(a,b,k)if s.mean0(a)>s.mean0(b)else(b,a,REF)
        scale=1.075;iterations=[]
        for j in range(4):
            gap=s.mean0(high)-s.mean0(lo)
            if abs(gap)<=.001:break
            scale=min(1.075,float(scale*(1-gap/(high['book'][:,6:8].sum(1).mean()/75000))))
            high=account(c,name,scale=scale)
            iterations.append([scale,s.mean0(high)-s.mean0(lo)])
        put(check/f'match-{c}-{k}.npz',high)
        selections[k]=dict(scaled=name,gap=s.mean0(high)-s.mean0(lo),scale=scale,iterations=iterations)
        seen={}
        for t,groups in detail['omit'][k].items():
            block=tuple(sorted(groups))
            if block not in seen:
                plan={d:REF for j in groups for d in ds[s.old.blocks[j][0]:s.old.blocks[j][1]]}
                replay(k,t,plan=plan);seen[block]=t
            else:put(check/f'{t}-{c}-{k}.npz',load(check/f'{seen[block]}-{c}-{k}.npz'))
    w=dict.fromkeys(ds,REF)
    for fold in detail['walk']:w.update(dict.fromkeys(ds[fold['start']:fold['end']],fold['key']))
    replay(K,'walk',plan=w)
    write_frozen(check/(c+'-matching.json'),selections)
def main():
    if len(sys.argv)>1:
        work(sys.argv[1],read(check/'protocol.json')['parameters']['detail']);return
    detail=scope()
    freeze(check,'stress',[inside,combo,s.tcase(origin.KEY),history],detail)
    print('detail',detail,flush=True)
    # Independent costs. Each worker owns its cost files and reads the same freeze.
    jobs=[subprocess.Popen([sys.executable,'-B','-u',__file__,c]) for c in s.cost]
    status=[q.wait() for q in jobs]
    assert status==[0,0],status
    finish(check,files=len(list(check.glob('*.npz'))),keys=detail['keys'])
if __name__=='__main__':
    try:main()
    except Exception as ex:
        if len(sys.argv)==1:fail(check,ex)
        raise
