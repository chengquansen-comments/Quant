"""One caller, one process and low OS priority. Never stop other people's tasks."""
import os,time,sys,json,psutil,shutil,gc
from pathlib import Path
def check():
    if os.name=='nt':psutil.Process().nice(psutil.BELOW_NORMAL_PRIORITY_CLASS)
    assert all(os.environ.get(k)=='1' for k in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'))
    assert int(os.environ['MUL_N'])==1
    while True:
        vm=psutil.virtual_memory();free=vm.available/2**30;disk=shutil.disk_usage('.').free/2**30
        cpu=psutil.cpu_percent(interval=.12)
        others=[]
        for proc in psutil.process_iter(['pid','name']):
            if proc.pid==os.getpid():continue
            name=(proc.info['name']or'').lower()
            if name in ['go.exe','7z.exe','zstd.exe','link.exe','compile.exe']:others.append(proc.pid)
            if name.startswith(('python','backtest')):
                try:
                    if any(a in str(proc.cmdline()).lower() for a in ['soxs_template','research','backtest','multiprocessing.spawn']):others.append(proc.pid)
                except (psutil.NoSuchProcess,psutil.AccessDenied):pass
        if not others and cpu<=85 and free>=2.5 and disk>=4:return
        print('resource wait',round(free,1),round(disk,1),cpu,others,flush=True)
        gc.collect();time.sleep(15)
def serial(func,jobs):
    for v in jobs:
        check()
        yield func(v)
if __name__=='__main__':
    import importlib
    for mod in sys.argv[1:]:
        check()
        print('run',mod,time.strftime('%H:%M:%S'),flush=True)
        importlib.import_module('.z8_mul_'+mod,__package__).run()
        gc.collect()