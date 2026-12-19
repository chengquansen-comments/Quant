"""Frozen public UM 1m extension. No private endpoints."""
import requests,os,yaml,time,json
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import numpy as np
R=Path('data/local/soxs_template/research/z3-80-inputs_20261220')
START=1796936400000
END=1797627600000
def fetch(item):
    s,i=item
    start=START+i*60000
    n=min(1000,(END-start)//60000)
    f=R/f'{s}-{start}.json'
    for host in ['www.binance.com','fapi.binance.com']*4:
        try:
            if f.exists():raw=json.loads(f.read_bytes())
            else:
                q=requests.get('https://'+host+'/fapi/v1/klines',params=dict(symbol=s,interval='1m',startTime=start,endTime=start+n*60000-1,limit=n),timeout=12)
                raw=q.json()
            assert [a[0] for a in raw]==list(range(start,start+n*60000,60000))
            assert all(a[6]==a[0]+59999 for a in raw)
            if not f.exists():f.write_text(json.dumps(raw))
            return f.name,sha256(f.read_bytes()).hexdigest()
        except Exception as err:last=type(err).__name__
    raise ValueError((s,i,last))
def run():
    R.mkdir(exist_ok=True)
    os.environ['HTTPS_PROXY']=yaml.safe_load(Path('config.agent.yaml').read_bytes())['data_center']['proxy']
    market=json.loads((R.parent/'z3-dual-inputs_20261220/main.json').read_bytes())['market']
    with ThreadPoolExecutor(5) as pool:
        files=dict(pool.map(fetch,[(s,i) for s in market for i in range(0,(END-START)//60000,1000)]))
    for s,rows in market.items():
        arr=np.array([a for f in sorted(files) if f.startswith(s) for a in json.loads((R/f).read_bytes())],float)
        v=np.array([a for a in rows if a[0]>=START])
        print(s,arr.shape,abs(arr[::60,1]-v[:,1]).max(),abs(arr[:,5].reshape(-1,60).sum(1)-v[:,2]).max())
        np.testing.assert_allclose(arr[::60,1],v[:,1],rtol=1e-8)
        np.testing.assert_allclose(arr[:,5].reshape(-1,60).sum(1),v[:,2],atol=.01,rtol=1e-6)
    (R/'receipts.json').write_text(json.dumps(files,sort_keys=True))
if __name__=='__main__':run()
