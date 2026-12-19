"""Additional verified crypto months for the uninterrupted calendar replay."""
from pathlib import Path
from types import FunctionType
from concurrent.futures import ThreadPoolExecutor,as_completed
from . import z3_exit_history_inputs as old
from .z3_calendar import inp,x,read_json,p
ROOT=inp.ROOT/'z3-calendar-inputs_20261219'
def fetch(url):
    from http.client import HTTPException
    from urllib.request import urlopen
    for n in range(6):
        try:
            with urlopen(url+('' if not n else '?attempt='+str(n)),timeout=40) as stream:return stream.read()
        except (OSError,HTTPException):
            if n==5:raise


acquire=FunctionType(old.acquire.__code__,dict(vars(old),ROOT=ROOT,get=fetch),'acquire')
months=[f'{y}-{m:02d}' for y in range(2021,2027) for m in range(1,13) if '2021-10'<=f'{y}-{m:02d}'<='2026-07']
pairs=[(n+'USDT',day) for day in months for n in ('BTC','ETH','SOL','HYPE') if n!='HYPE' or day>='2025-07']


def run():
    ROOT.mkdir(exist_ok=True)
    completed={row['url'].split('/')[-1]:row for row in read_json(old.ROOT/'receipts.json')}
    missing=[(s,d) for s,d in pairs if f'{s}-1m-{d}.zip' not in completed]
    with ThreadPoolExecutor(8) as pool:
        jobs={pool.submit(acquire,t):t for t in missing}
        for i,f in enumerate(as_completed(jobs)):
            try:
                a=f.result()
                completed[a['url'].split('/')[-1]]=a
            except Exception as err:print('error',jobs[f],str(err),flush=True)
            if i%25==0:print(i+1,len(missing),flush=True)
    assert len(completed)==len(pairs)
    p.jm8_v11.write_frozen(ROOT/'receipts.json',[completed[k] for k in sorted(completed)])


if __name__=='__main__':run()

