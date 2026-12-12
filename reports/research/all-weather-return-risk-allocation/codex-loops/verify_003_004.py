"""Re-run both work items in a clean temporary directory using only pinned local inputs."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile


LOOPS = Path(__file__).resolve().parent
ROOT = LOOPS.parents[3]
PRIOR = LOOPS.parent / 'rr-2c'
MODULES = ['all_weather_awrr_skip_support', 'all_weather_awrr_switch_space', 'all_weather_awrr_last_route']


def check(path, expected):
    if hashlib.sha256(path.read_bytes()).hexdigest() != expected:
        raise ValueError(f'Checksum mismatch: {path}')


def main():
    inputs = json.loads((LOOPS/'003/input_checks.json').read_text('utf8'))
    check(PRIOR/'manifest.sha256.json',inputs['manifest_sha256'])
    package = PRIOR/'reproduce-rr2c.zip'
    check(package,json.loads((PRIOR/'manifest.sha256.json').read_text('utf8'))['files'][package.name])
    with TemporaryDirectory() as folder:
        work=Path(folder)
        with ZipFile(package) as archive:
            archive.extractall(work, members=[name for name in archive.namelist() if name.startswith(('reports/','tools/'))])
        for name, expected in inputs['files'].items():
            check(PRIOR/name,expected)
        files=[PRIOR/'manifest.sha256.json',*[PRIOR/name for name in inputs['files']]]
        files.extend(ROOT/'tools/market'/f'{module}.py' for module in MODULES)
        for path in files:
            dest=work/path.relative_to(ROOT)
            dest.parent.mkdir(exist_ok=True,parents=True)
            shutil.copyfile(path,dest)
        env=dict(os.environ, OPENBLAS_NUM_THREADS='1', OMP_NUM_THREADS='1', PYTHONDONTWRITEBYTECODE='1')
        env['PYTHONPATH']=os.pathsep.join(p for p in env.get('PYTHONPATH','').split(os.pathsep)
                                         if p and not (Path(p)/'tools').exists())
        for run, module in zip(('003','004'), MODULES[1:],strict=True):
            subprocess.run([sys.executable,'-B','-m',f'tools.market.{module}'],cwd=work,env=env,check=True)
            folder=work/LOOPS.relative_to(ROOT)/run
            files=[p for p in (LOOPS/run).iterdir() if p.name!='report.md' and p.is_file()]
            for path in files:
                check(folder/path.name,hashlib.sha256(path.read_bytes()).hexdigest())
            print(f'{run}: {len(files)} generated files verified.')


if __name__=='__main__':
    main()
