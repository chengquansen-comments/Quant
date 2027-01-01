"""Dual reporting. Keep all original decisions, separate guarded limits from comparable stress."""
from .z8_jms117_verify import *
from . import z8_jms117_engine as execution
U0=root/'07a-measure'
def same_run(c,k,scene):
    # The last invocation of limit for i is on the real replay. Earlier calls are on the shadow prefix.
    record={}
    def observe(self,i,f,held,add,eq,v,third,r,entry):
        adjusted=motor.guard.cleared(held,add,f,eq);adjusted[4:]=v
        heldonly=motor.guard.cleared(held,add,0.,eq);heldonly[4:]=v
        record[i]=[self.risk(adjusted,third),self.risk(heldonly,third),entry[4],r,third,*adjusted]
    src=inspect.getsource(execution.replay)
    key='        self.limits.append(entry);history.append(entry)'
    assert src.count(key)==1
    # Only observe the returned f. Never change order size or buffers.
    env=dict(vars(execution),observe0=observe)
    exec(compile(src.replace(key,key+'\n        observe0(self,i,f,held,add,eq,v,third,r,entry)'),'<JMS117-measure>','exec'),env)
    x,_=env['replay'](c,intent(c,k),1.,scene,False,True)
    assert len(record)==1300
    book0=np.stack([record[i]for i in range(1300)])
    np.testing.assert_allclose(book0[:,2],x['limits'][:,4],atol=1.e-12)
    assert np.max(book0[:,0]-book0[:,2])<=1.e-10
    return x,book0
def task(args):
    c,k,scene=args
    path=pf(U0,c,k+'-'+scene)
    if path.exists():return
    x,data=same_run(c,k,scene)
    z.store(path,data=data,**{n:x[n]for n in ('nav','cal','turn','goal','limits','book','rights','order','core')})
    print('common',c,k,scene,flush=True)
def run():
    if (U0/'results.json').exists():return check(U0)
    extra=['R008','R060','R081']
    jobs=[(c,k,scene)for scene in scenes for k in reps()for c in costs]
    jobs.extend((c,k,sc)for k in extra if k not in reps()for c in costs for sc in ('normal','single'))
    writestage(U0,'common-stress',[P,E,FLOW],dict(reason='先前 limits 第五列保留了审批时额外上行缓冲，直接与正式版比较会夸大风险。另在原 f 返回后观察同持仓和获批增量的统一压力，并逐字段核验净值、审批、成交。保留原警戒数，不追溯修改入选结果。所有代表只缩对照侧或已经等风险，候选原与配平申请相同。',jobs=jobs,engine=digest(Path(execution.__file__))),__file__)
    assert all(float(fitinfo()[c,k]['scale'])==1. for c in costs for k in reps())
    with ProcessPoolExecutor(int(os.environ.get('JMS117_WORKERS',3)))as pool:list(pool.map(task,jobs))
    done(U0,jobs=len(jobs))
if __name__=='__main__':
    try:run()
    except Exception:fail(U0);raise
