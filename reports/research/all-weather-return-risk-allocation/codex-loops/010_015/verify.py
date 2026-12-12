"""Offline replay in a clean temporary directory from the normalized archive and prior input bundle."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

OUT=Path(__file__).resolve().parent
ROOT=OUT.parents[4]
PRIOR=OUT.parents[1]/'rr-2c'


def verify(path,digest):
    if hashlib.sha256(path.read_bytes()).hexdigest()!=digest:
        raise ValueError(path)


def main():
    package=PRIOR/'reproduce-rr2c.zip'
    manifest=json.loads((OUT/'manifest.sha256.json').read_text('utf8'))
    verify(package,manifest['archive'])
    inputs=json.loads((OUT/'inputs.json').read_text('utf8'))
    with TemporaryDirectory() as folder:
        work=Path(folder)
        with ZipFile(package) as z:
            z.extractall(work,members=[name for name in z.namelist() if name.startswith(('tools/','reports/'))])
        copies=[PRIOR/'manifest.sha256.json']
        for name,digest in inputs['baseline_files'].items():
            verify(PRIOR/name,digest)
            copies.append(PRIOR/name)
        for name,digest in manifest['inputs'].items():
            verify(ROOT/name,digest)
            copies.append(ROOT/name)
        for p in copies:
            target=work/p.relative_to(ROOT)
            target.parent.mkdir(exist_ok=True,parents=True)
            shutil.copyfile(p,target)
        env=dict(os.environ,OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1',PYTHONDONTWRITEBYTECODE='1')
        env['PYTHONPATH']=os.pathsep.join(p for p in env.get('PYTHONPATH','').split(os.pathsep)
                                          if p and not (Path(p)/'tools').exists())
        subprocess.run([sys.executable,'-B','-m','tools.market.all_weather_awrr_batch'],cwd=work,env=env,check=True)
        for name,digest in manifest['outputs'].items():
            verify(work/name,digest)
            verify(ROOT/name,digest)
        print('Reproduced',len(manifest['outputs']),'outputs.')


if __name__=='__main__':
    main()
