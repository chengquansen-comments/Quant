"""Rebuild all 47 LOOP-005 paths from the frozen parent in a clean directory."""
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


def check(file,expected):
    if hashlib.sha256(file.read_bytes()).hexdigest()!=expected:
        raise ValueError(f'Checksum mismatch: {file}')


def main():
    inputs=json.loads((OUT/'inputs.json').read_text('utf8'))
    check(PRIOR/'manifest.sha256.json',inputs['manifest_sha256'])
    archive=PRIOR/'reproduce-rr2c.zip'
    check(archive,json.loads((PRIOR/'manifest.sha256.json').read_text('utf8'))['files'][archive.name])
    expected=json.loads((OUT/'manifest.sha256.json').read_text('utf8'))
    with TemporaryDirectory() as scratch:
        temp=Path(scratch)
        with ZipFile(archive) as z:
            z.extractall(temp,members=[p for p in z.namelist() if p.startswith(('tools/','reports/'))])
        files=[PRIOR/'manifest.sha256.json',OUT/'versions.csv',OUT.parent/'005_plan.md']
        for name,digest in inputs['files'].items():
            check(PRIOR/name,digest)
            files.append(PRIOR/name)
        for name,digest in expected.items():
            check(ROOT/name,digest)
            if name.startswith('tools/market/'):
                files.append(ROOT/name)
        for file in files:
            target=temp/file.relative_to(ROOT)
            target.parent.mkdir(parents=True,exist_ok=True)
            shutil.copyfile(file,target)
        env=dict(os.environ,OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1',PYTHONDONTWRITEBYTECODE='1')
        env['PYTHONPATH']=os.pathsep.join(p for p in env.get('PYTHONPATH','').split(os.pathsep)
                                          if p and not (Path(p)/'tools').exists())
        subprocess.run([sys.executable,'-B','-m','tools.market.all_weather_awrr_tactical'],
                       cwd=temp,check=True,env=env)
        outputs=[name for name in expected if '/005/' in name and Path(name).name not in ('versions.csv','verify.py','report.md')]
        assert len(outputs)==21
        for name in outputs:
            check(temp/name,expected[name])
        print('Verified all',len(outputs),'generated artifacts.')


if __name__=='__main__':
    main()
