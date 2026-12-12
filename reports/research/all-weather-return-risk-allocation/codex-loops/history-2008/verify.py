"""Replay in isolation with the normalized 2008 panel and archived strategy code."""
from pathlib import Path
import json
import os
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile
from hashlib import sha256

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[4]


def check(path,digest):
    if sha256(path.read_bytes()).hexdigest()!=digest:raise ValueError(path)


def main():
    upstream=HERE.parent/'016_021'
    receipt=json.loads((upstream/'manifest.sha256.json').read_text('utf8'))
    expected=json.loads((HERE/'manifest.sha256.json').read_text('utf8'))
    bundle=HERE.parents[1]/'rr-2c/reproduce-rr2c.zip'
    check(bundle,receipt['archive'])
    with TemporaryDirectory() as scratch:
        work=Path(scratch)
        with ZipFile(bundle) as zipped:
            zipped.extractall(work,members=[p for p in zipped.namelist() if p.startswith(('tools/','reports/'))])
        sources={name:sha for name,sha in receipt['inputs'].items() if not name.startswith('reports/') or '/016_021/' not in name}
        files=[HERE.parent/'010_015_plan.md',upstream/'input_receipt.json',upstream/'targets.csv',
               upstream/'factor_prices.csv.gz',ROOT/'tools/market/all_weather_awrr_batch_execution.py',
               ROOT/'tools/market/all_weather_awrr_tactical.py',HERE.parent/'010_015/versions.csv']
        for name in expected:
            if name.startswith('tools/') or Path(name).name in ('versions.csv','protocol.json','inputs.json','factor_sources.csv','factor_data.csv.gz'):
                sources[name]=expected[name]
        sources.update(json.loads((HERE/'inputs.json').read_text('utf8'))['source_files'])
        for name,digest in sources.items():
            check(ROOT/name,digest)
            files.append(ROOT/name)
        for p in files:
            dest=work/p.relative_to(ROOT)
            dest.parent.mkdir(parents=True,exist_ok=True)
            shutil.copyfile(p,dest)
        env=dict(os.environ,OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1',PYTHONDONTWRITEBYTECODE='1')
        env['PYTHONPATH']=os.pathsep.join(p for p in env.get('PYTHONPATH','').split(os.pathsep)
                                          if p and not (Path(p)/'tools').exists())
        subprocess.run([sys.executable,'-B','-m','tools.market.all_weather_awrr_history2008'],cwd=work,env=env,check=True)
        count=0
        for name,digest in expected.items():
            path=work/name
            if path.suffix not in ('.gz','.csv') or path.name in ('factor_data.csv.gz','factor_sources.csv','versions.csv'):continue
            check(path,digest)
            count+=1
        print('Independently reproduced',count,'result files.')


if __name__=='__main__':main()
