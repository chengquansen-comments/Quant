"""MS135P. Post-hoc isolation of the separate pre-HYPE input path."""
from .z8_mtf_proof import *
from . import z8_mtf_run as inputs
prefixcheck=home/'07b-prefix'
def replay(c):
    results=[]
    k=lead();b=parent(c,'129E')
    for lock in (False,True):
        logs=[]
        class Instrument(Allocation):
            def snapshot(self,i,total,snap):
                if i==0:
                    if not hasattr(self,'snap'):
                        self.origin=self.seq
                        if lock:self.seq=[cfg('129E')]*1300
                    else:
                        logs.append(np.stack(self.water.notes))
                        self.seq=self.origin
                return super().snapshot(i,total,snap)
        with patch.object(inputs,'Allocation',Instrument):
            x=simulate(c,k,cfg(k))[0]
        assert logs
        print('history',c,lock,[len(t)for t in logs],flush=True)
        ref=logs[-1]
        if not lock:
            compare_path(x,data(c,k))
            np.testing.assert_array_equal(x['release'],data(c,k)['release'])
        key='135P' if lock else k
        seq=x['release']
        z.store(prefixcheck/f'{c}-{key}.npz',reference=ref,final=seq,nav=x['nav'],cal=x['cal'],rows=x['rows'],goal=x['goal'],turn=x['turn'])
        idx=lambda q:np.flatnonzero(q[:,20:34].sum(1)>1.e-10)
        entry=idx(ref);final=idx(seq);live=np.flatnonzero(abs(x['goal']-b['goal']).max(1)>1.e-10)
        assert not lock or not len(entry)
        first=min([*entry,*final]);assert len(live) and live[0]>=first
        np.testing.assert_allclose(x['nav'][:cut+first+1],b['nav'][:cut+first+1],rtol=1.e-10)
        for ph in ('full','pre','post'):
            l,r=spans[ph]
            results.append(compare(c,key,'129E','fixedPrefix'if lock else 'original',x,b,ph)|dict(reference=len(entry),firstReference=dates[cut+entry[0]]if len(entry)else '',firstFinal=dates[cut+final[0]],firstGoal=dates[cut+live[0]],target=len(final)))
    save(prefixcheck,'channel-'+c,results)
def run():
    if check(prefixcheck):return
    assert check(dd)
    seal(prefixcheck,'135-prefix',[plan,d4,dd],dict(failure=digest(home/'08-audit/failed_run.json'),purpose='原分组只按最终执行账本恢复日，发现此前6个共同期已经有微小收益差。附加复核两币前置参考路径。原版逐值核对，另冻结 MS135P 仅将前置参考审批恢复为防守母版，组合执行仍用134C。后验归因，不回选，不改变任何验收。'),{'135P':cfg(lead()),lead():cfg(lead())})
    try:
        with ProcessPoolExecutor(2) as pool:list(pool.map(replay,costs))
        finish(prefixcheck,selected=lead())
    except Exception as err:failed(prefixcheck,err);raise
if __name__=='__main__':run()
