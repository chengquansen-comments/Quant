"""Serial batches with a shared process budget, immutable evidence per task."""
import sys,time,os,psutil,shutil,subprocess,json
from concurrent.futures import ProcessPoolExecutor
from tools.quant_research_slots import reserve,registry,inventory
from pathlib import Path
from contextlib import nullcontext
def setup():
    if os.name=='nt':psutil.Process().nice(psutil.BELOW_NORMAL_PRIORITY_CLASS)
    sys.setrecursionlimit(6000)
    from .z8_mul_vector import prep
    m,fast=prep();m.pressures=fast
def ok():
    with registry()as rows:total,blocked=inventory(rows)
    if os.name=='nt':
        cmd="(Get-CimInstance Win32_PerfFormattedData_PerfOS_Memory).PagesInputPersec"
        paging=int(subprocess.check_output(['powershell.exe','-NoProfile','-Command',cmd],creationflags=subprocess.CREATE_NO_WINDOW).strip() or 0)
    else:paging=0
    free=psutil.virtual_memory().available/2**20
    return total<=6 and not blocked and paging<4000 and free>2600 and psutil.cpu_percent(interval=.15)<85 and shutil.disk_usage('.').free>4*2**30
def runpool(cases,n,pool):
    todo=list(cases)
    while todo:
        while not ok():time.sleep(7)
        q=todo[:n];todo=todo[n:]
        for item in (pool.map(worker,q) if pool else map(worker,q)):
            print(item,flush=True)
def worker(task):
    from .z8_mus_plan_r3 import D,T,b,N,cut,train,models,F,S
    import numpy as np
    folder,c,k,sc,minute,level,tag=task
    out=folder/(c+'-'+k+'-'+tag+'.npz')
    start=time.time()
    if out.exists():
        with np.load(out)as x:
            assert x['base']==level and x['nav'].shape==(1410,) and x['minutes']==(2723100 if minute else 0)
        return 'reuse '+out.name
    _,cap,btc,amp=models[k]
    try:x,m=b.simulate(c,level,cap,btc,sc,minute,amp)
    except Exception:
        import traceback
        traceback.print_exc()
        raise
    if k==F and sc=='normal':
        ref=b.raw(c,F)
        for key in ['nav','cal','goal','core','order','rights','conditional','book','rows']:
            np.testing.assert_array_equal(x[key],ref[key],err_msg=key)
    if minute:
        _,p,h=b.j.checks.stress(x,m)
        parts=np.stack([m['peak_'+u] for u in ('equity','pending','buy_first','tie_first')],1)
        b.j.checks.invariant(x)
    else:
        q=dict(x,nav=x['nav'][cut:])
        parts0=b.j.checks.a.pair.sheet(q,1.3)
        parts=np.stack([parts0[z] for z in ('equity','submission','fixed','decision')],1)
        p=parts.max(1);h=b.j.checks.a.pair.sheet(q,1.5)['fixed']
    assert x['nav'].min()>0 and x['cal'].min()>0
    assert np.all(x['book'][:,4]/S+1.e-8>=x['prior'])
    assert not np.any(x['goal'][:982,3])
    fields=['nav','cal','goal','core','turn','rows','order','conditional','btcTrace','capCalls','fee','priority','sales','inventoryTest','rights','capitalTest','book','limits','prior','third','decision']
    b.z.store(out,**{u:x[u] for u in fields},pressure=p,heavy=h,parts=parts,base=np.array(level),minutes=np.array(2723100 if minute else 0))
    return (out.name,round(time.time()-start,2),round(b.vol(x,cut),6),round(max(max(p),max(h)),4))
def main(stage):
    with reserve(maximum=6,startup_mib=990,per_process_mib=605) as slots:
        print(slots,flush=True)
        from .z8_mus_plan_r3 import D,P,M,T,seal,freeze,finish,fail,models,costs,F,B,J,L,primary,scenes
        n=slots['processes']-1
        if n==0:setup()
        with (ProcessPoolExecutor(max_workers=n,initializer=setup) if n else nullcontext(None))as pool:
            def batch(cases):runpool(cases,max(1,n),pool)
            if stage in ('screen','pilot','other','complete'):
                seal(P)
                if (D/'results.json').exists():return seal(D)
                freeze(D,[P],dict(correction='初次接口将总上限传给增量参数，触发断言。修订为总上限减1。第三次触发正式目标末位偏移2.22e-16，硬上限裁剪保留1e-14内原有浮点表示，正式逐值断言不变。保留初次失败。第二次初筛的单独增强触发收缩上限断言，压缩重写删除原裁剪，恢复原始审批在步进后按当日余量硬裁剪，核对正式版与已成功路径，原经济版本不变。',type='日级决策复用冻结执行核，不启动额外分钟压力，核对原始账户两成本。'))
                try:
                    ks=primary if stage=='pilot' else [F,'283E',B,J,L]+[k for k in models if k not in (F,'283E',B,J,L)]
                    batch([(D,c,k,'normal',False,models[k][0],'raw')for k in ks for c in costs])
                    if stage!='pilot':finish(D,keys=ks)
                except Exception:fail(D);raise
            if stage not in ('screen','pilot','other'):
                if stage=='complete':stage='all'
                from . import z8_mus_validation as validation
                validation.run(stage,batch)
if __name__=='__main__':main(sys.argv[1])
