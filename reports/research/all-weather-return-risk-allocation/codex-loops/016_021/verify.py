"""Reproduce 016–021 in isolation and check the fixed cohort diagnostics."""
from pathlib import Path
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import zipfile

import numpy as np
import pandas as pd


OUT=Path(__file__).resolve().parent
ROOT=OUT.parents[4]


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def cohort_test():
    snapshots=pd.read_csv(OUT/'cohort.csv')
    stock=pd.read_csv(OUT/'stock_price_diagnostic.csv.gz')
    receipts=pd.read_csv(OUT/'stock_receipts.csv')
    assert len(snapshots)==502 and set(receipts.symbol)==set(snapshots.symbol)
    assert set(stock.symbol)<=set(receipts[receipts.status=='available'].symbol)
    assert stock.signal.lt(stock.mature).all() and not stock.duplicated(['signal','symbol']).any()
    coverage=pd.read_csv(OUT/'stock_coverage.csv')
    for row in coverage.itertuples():
        sel=stock.loc[stock.signal==row.signal]
        assert len(sel)==row.price_ready and len(sel.next_q_return.dropna())==row.known_future_prices
        valid=sel.dropna(subset=['next_q_return'])
        for name in ('momentum','low_risk'):
            ic=valid[name].rank().corr(valid.next_q_return.rank())
            assert abs(ic-getattr(row,name+'_price_rank_ic'))<1e-10


def main():
    cohort_test()
    entries=json.loads((OUT/'manifest.sha256.json').read_text('utf8'))
    with tempfile.TemporaryDirectory() as temp:
        work=Path(temp)
        package=OUT.parents[1]/'rr-2c/reproduce-rr2c.zip'
        assert digest(package)==entries['archive']
        with zipfile.ZipFile(package) as z:
            z.extractall(work,members=[n for n in z.namelist() if n.startswith(('tools/','reports/'))])
        for name,expected in entries['inputs'].items():
            src=ROOT/name
            assert digest(src)==expected,name
            dest=work/name
            dest.parent.mkdir(parents=True,exist_ok=True)
            shutil.copyfile(src,dest)
        env=dict(os.environ,OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1',PYTHONDONTWRITEBYTECODE='1')
        env['PYTHONPATH']=os.pathsep.join(p for p in env.get('PYTHONPATH','').split(os.pathsep)
                                          if p and not (Path(p)/'tools').exists())
        subprocess.run([sys.executable,'-B','-m','tools.market.all_weather_awrr_alpha'],cwd=work,env=env,check=True)
        for name,expected in entries['outputs'].items():
            assert digest(work/name)==expected==digest(ROOT/name),name
        print(len(entries['outputs']),'outputs exactly reproduced. Cohort results checked from archived observations.')


if __name__=='__main__':
    main()
