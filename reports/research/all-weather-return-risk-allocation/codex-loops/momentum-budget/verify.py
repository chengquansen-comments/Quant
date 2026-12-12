"""Rebuild the momentum budgets from the archived RR-2C bundle without network access."""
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
    files=[here/'versions.csv',here/'protocol.json',rr/'comparison.csv',rr/'manifest.sha256.json',rr/'paths/RB40-targets.csv',rr/'fixed-scale/paths/S95-RB40-targets.csv']
    grid=here.parent/'equity-budget-grid'
    files.append(here.parent/'equity-switch/versions.csv')
    files+=[here/'translation.csv',here/'translation.json',grid/'versions.csv',*[grid/'book'/f'nav{b}.npz' for b in (40,50,60)]]
    files += [root/'tools/market'/('all_weather_awrr_'+n+'.py') for n in ('skip_support','mixgrid','switchmix','budgetlab','budgetdiag')]
    for p in files:
        dest=work/p.relative_to(root)
        dest.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(p,dest)
    env=dict(os.environ,OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1')
    env['PYTHONPATH']=os.pathsep.join(d for d in env.get('PYTHONPATH','').split(os.pathsep) if d and not (Path(d)/'tools').exists())
    for script in ('budgetlab','budgetdiag'):
        subprocess.run([sys.executable,'-B','-m','tools.market.all_weather_awrr_'+script],cwd=work,env=env,check=True)
    outputs=[p for p in here.rglob('*') if p.is_file() and p.suffix in ['.gz','.csv'] and p.name not in ('versions.csv','translation.csv')]
    assert len(outputs)>=155
    for f in outputs:assert digest(f)==digest(work/f.relative_to(root)),f
    print('Reproduced',len(outputs),'identical result files.')
