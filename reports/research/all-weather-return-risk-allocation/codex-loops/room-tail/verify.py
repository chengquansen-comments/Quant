"""Reproduce from pinned inputs in an isolated temporary workspace."""
from pathlib import Path
import hashlib,json,os,sys,shutil,tempfile,subprocess,zipfile
here=Path(__file__).resolve().parent
root=here.parents[4]
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
    frozen=json.loads((here/'inputs.json').read_text('utf8'))
    for file,h in frozen['files'].items():assert digest(root/file)==h,file
    assert digest(here/'versions.csv')==frozen['versions']
    archive=here.parents[1]/'rr-2c/reproduce-rr2c.zip'
    with tempfile.TemporaryDirectory() as d:
        work=Path(d)
        with zipfile.ZipFile(archive) as z:
            z.extractall(d,members=[x for x in z.namelist() if x.startswith(('tools/','reports/'))])
        for p in [*[root/n for n in frozen['files']],here/'inputs.json',here/'versions.csv',
                  root/'tools/market/all_weather_awrr_roomtail.py',root/'tools/market/all_weather_awrr_tailstats.py']:
            dest=work/p.relative_to(root)
            dest.parent.mkdir(parents=True,exist_ok=True)
            shutil.copyfile(p,dest)
        env=dict(os.environ,OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1')
        env['PYTHONPATH']=os.pathsep.join(p for p in env.get('PYTHONPATH','').split(os.pathsep) if p and not (Path(p)/'tools').exists())
        for script in ('roomtail','tailstats'):
            subprocess.run([sys.executable,'-B','-m','tools.market.all_weather_awrr_'+script],env=env,cwd=work,check=True)
        outputs=[p for p in here.rglob('*') if p.is_file() and (p.suffix in ('.csv','.gz') or p.name=='verdict.json') and p.name!='versions.csv']
        assert len(outputs)>=30
        for p in outputs:assert digest(work/p.relative_to(root))==digest(p),p
        print('Isolated reproduction OK',len(outputs))
if __name__=='__main__':main()
