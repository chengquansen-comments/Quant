"""Rebuild the TQQQ volatility sizing from the archived RR-2C bundle without network access."""
import os,sys,hashlib,shutil,subprocess,tempfile,zipfile
from pathlib import Path

here=Path(__file__).resolve().parent
root=here.parents[4]
rr=here.parents[1]/'rr-2c'
bundle=rr/'reproduce-rr2c.zip'
def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()
assert digest(bundle)=='7e1af4ff3229760823e1dfa44028ffe508631dc08b43bf9039b99b3310c2dcb9'
with tempfile.TemporaryDirectory() as temp:
    work=Path(temp)
    with zipfile.ZipFile(bundle) as z:
        z.extractall(work,members=[n for n in z.namelist() if n.startswith(('reports/','tools/'))])
    files=[here/n for n in ('versions.csv','protocol.json','plan.md','TQQQ.json.gz','receipt.json')]
    files += [rr/'manifest.sha256.json',rr/'paths/RB40-targets.csv',rr/'fixed-scale/paths/S95-RB40-targets.csv',rr/'paths/A0-targets.csv']
    files += [here.parent/'equity-budget-grid/versions.csv',here.parent/'equity-switch/months/ROOM.csv']
    files += [here.parent/'history-2012/daily'/(k+'.csv.gz') for k in ['A0','B','SPY']]
    files += [root/'tools/market'/('all_weather_awrr_'+n+'.py') for n in ('skip_support','mixgrid','tqqq','tqqq_analysis')]
    for p in files:
        dest=work/p.relative_to(root)
        dest.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(p,dest)
    env=dict(os.environ,OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1')
    env['PYTHONPATH']=os.pathsep.join(d for d in env.get('PYTHONPATH','').split(os.pathsep) if d and not (Path(d)/'tools').exists())
    for script in ('tqqq','tqqq_analysis'):
        subprocess.run([sys.executable,'-B','-m','tools.market.all_weather_awrr_'+script],cwd=work,env=env,check=True)
    outputs=[p for p in here.rglob('*') if p.is_file() and (p.suffix in ['.gz','.csv'] or p.name=='input_checks.json') and p.name not in ('versions.csv','TQQQ.json.gz')]
    assert len(outputs)>=70
    for f in outputs:assert digest(f)==digest(work/f.relative_to(root)),f
    print('Reproduced',len(outputs),'identical result files.')
