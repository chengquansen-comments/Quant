"""Resume the unchanged full replays with a shared, bounded process pool."""
import os,importlib,time,sys,gc
from concurrent.futures import ProcessPoolExecutor
from unittest.mock import patch
from pathlib import Path
import psutil
from tools.quant_research_slots import reserve,registry,inventory
def init():
    if os.name=='nt':psutil.Process().nice(psutil.BELOW_NORMAL_PRIORITY_CLASS)
    for k in ('OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS','OMP_NUM_THREADS','VECLIB_MAXIMUM_THREADS'):
        os.environ[k]='1'
def warm():
    init()
    from .z8_mul_vector import prep
    mod,fn=prep()
    mod.pressures=fn
def worker(job):
    mod,name,args=job
    while psutil.virtual_memory().available<2.5*2**30:time.sleep(5)
    return getattr(importlib.import_module(mod),name)(args)
def run():
    init()
    with reserve(startup_mib=1620,per_process_mib=485) as sizes:
        print('reserved incl. coordinator',sizes,flush=True)
        count=sizes['processes']-1
        with ProcessPoolExecutor(max_workers=max(1,count),initializer=warm)as pool:
            def batches(fn,jobs):
                jobs=list(jobs)
                print('jobs',fn.__module__,len(jobs),flush=True)
                while jobs:
                    with registry()as rows:total,blocked=inventory(rows)
                    free=psutil.virtual_memory().available/2**20
                    if total>6 or blocked or free<2560 or psutil.cpu_percent(interval=.15)>85:
                        time.sleep(6)
                        continue
                    n=min(max(1,count),max(1,int((free-2300)/500)))
                    batch=jobs[:n];jobs=jobs[n:]
                    if count:
                        yield from pool.map(worker,[(fn.__module__,fn.__name__,v)for v in batch])
                    else:
                        yield fn(batch[0])
            for label in sys.argv[1:]:
                stage=importlib.import_module('.z8_mur_'+label,__package__)
                print('run',label,time.strftime('%H:%M:%S'),flush=True)
                old=stage.freeze
                def freeze(p,refs,data):
                    return old(p,refs,dict(data,resource=sizes))
                with patch.object(stage,'serial',batches),patch.object(stage,'freeze',freeze):
                    stage.run()
                gc.collect()
if __name__=='__main__':run()
