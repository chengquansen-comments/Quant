"""Shared host-wide limit for local research jobs. Budget includes the controller."""
import json, os, time, shutil
from contextlib import contextmanager
from pathlib import Path
import psutil

CAPACITY = 6
FOLDER = Path(os.environ.get('LOCALAPPDATA', Path.home())) / 'QuantSaaS' / 'research-slots'

@contextmanager
def registry():
    FOLDER.mkdir(exist_ok=True, parents=True)
    with (FOLDER/'reserve.lock').open('a+b') as lock:
        if lock.tell()==0:
            lock.write(b'0')
            lock.flush()
        lock.seek(0)
        if os.name=='nt':
            import msvcrt
            msvcrt.locking(lock.fileno(),msvcrt.LK_LOCK,1)
        else:
            import fcntl
            fcntl.flock(lock,fcntl.LOCK_EX)
        path=FOLDER/'jobs.json'
        rows=json.loads(path.read_bytes()) if path.exists() else {}
        for key in list(rows):
            try:
                live=psutil.Process(int(key)).create_time()==rows[key]['start']
            except psutil.NoSuchProcess:
                live=False
            if not live:
                del rows[key]
        yield rows
        temp=FOLDER/'jobs.tmp'
        temp.write_text(json.dumps(rows),encoding='utf-8')
        temp.replace(path)

def inventory(rows):
    known={os.getpid(),*map(int,rows)}
    for pid in list(known):
        try:
            known.update(v.pid for v in psutil.Process(pid).children(recursive=True))
        except psutil.NoSuchProcess:
            pass
    external=set()
    blocked=False
    for proc in psutil.process_iter(['name']):
        if proc.pid in known:
            continue
        name=(proc.info['name'] or '').lower().removesuffix('.exe')
        if name in {'go','7z','zstd','compile','link','cargo','rustc'}:
            blocked=True
        if 'backtest' in name or name.startswith(('python','pypy')):
            try:
                cmd=' '.join(proc.cmdline()).lower()
                if 'backtest' in name or any(k in cmd for k in ('soxs_template','research','backtest','multiprocessing.spawn','quant.','quant/','quant\\')):
                    external.add(proc.pid)
            except psutil.NoSuchProcess:
                continue
            except psutil.AccessDenied:
                external.add(proc.pid)
    return sum(r['count']for r in rows.values())+len(external),blocked

@contextmanager
def reserve(maximum=CAPACITY, *, minimum=1, startup_mib=0, per_process_mib=650):
    """Request slots once before starting any workers. Release on exit or process death."""
    if not 1<=minimum<=maximum<=CAPACITY:
        raise ValueError('invalid research pool request')
    pid=str(os.getpid())
    while True:
        cpu=psutil.cpu_percent(interval=.2)
        ram=int(psutil.virtual_memory().available/2**20)
        disk=shutil.disk_usage('.').free/2**30
        with registry() as rows:
            if pid in rows:
                raise RuntimeError('nested reservation')
            used,blocked=inventory(rows)
            n=min(maximum,CAPACITY-used,(ram-2700-startup_mib)//per_process_mib)
            if blocked or cpu>85 or disk<4:
                n=0
            if n>=minimum:
                rows[pid]=dict(count=n,start=psutil.Process().create_time())
        if n>=minimum:
            break
        time.sleep(8)
    try:
        yield dict(processes=n,prior=used,ramMiB=ram,cpu=cpu,diskGiB=disk)
    finally:
        with registry()as rows:
            rows.pop(pid,None)
