"""Frozen Binance public minute extension for NY Dec 21. No account access."""
from . import z3_80_feed as feed
from pathlib import Path
from types import FunctionType
from concurrent.futures import ThreadPoolExecutor
import json,os,numpy as np,yaml
BASE=Path(__file__).resolve().parents[2]/'data/local/soxs_template/research'
R=BASE/'z3-strength-inputs_20261222'
START=feed.END
END=1797886800000
DUAL=BASE/'z3-dual-inputs_20261222'
LAST=BASE/'z3-73-20-official_20261220/closes/2026-12-21.json'
def run():
    R.mkdir(exist_ok=True)
    os.environ['HTTPS_PROXY']=yaml.safe_load(Path('config.agent.yaml').read_bytes())['data_center']['proxy']
    market=json.loads((DUAL/'main.json').read_bytes())['market']
    fetch=FunctionType(feed.fetch.__code__,dict(vars(feed),R=R,START=START,END=END))
    with ThreadPoolExecutor(5) as pool:
        files=dict(pool.map(fetch,[(s,i) for s in market for i in range(0,(END-START)//60000,1000)]))
    for s,rows in market.items():
        arr=np.array([a for f in sorted(files) if f.startswith(s) for a in json.loads((R/f).read_bytes())],float)
        v=np.array([a for a in rows if a[0]>=START])
        np.testing.assert_allclose(arr[::60,1],v[:,1],rtol=1e-8)
        np.testing.assert_allclose(arr[:,5].reshape(-1,60).sum(1),v[:,2],atol=.01,rtol=1e-6)
        print(s,len(arr))
    (R/'receipts.json').write_text(json.dumps(files,sort_keys=True))
if __name__=='__main__':run()
