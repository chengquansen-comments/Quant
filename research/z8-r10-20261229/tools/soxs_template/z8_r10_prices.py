"""Third sleeve historical US market data. Freeze unmodified provider payloads."""
from .z8_r10_source import *
def fetch(n):
    utc=lambda y:int(dt.datetime(y,1,1,tzinfo=dt.timezone.utc).timestamp())
    url=f'https://query1.finance.yahoo.com/v8/finance/chart/{n}?period1={utc(2015)}&period2={utc(2022)}&interval=1d&events=div%2Csplits'
    f=RAW/(n+'.json')
    if not f.exists():
        with urlopen(Request(url,headers={'User-Agent':'Mozilla/5.0'}),timeout=25)as r:buf=r.read()
        data=json.loads(buf)['chart']['result'][0]
        assert data['meta']['symbol']==n and len(data['timestamp'])>=1700
        atomic_write(f,buf)
    return dict(symbol=n,url=url,sha=hashlib.sha256(f.read_bytes()).hexdigest())
if __name__=='__main__':
    with ThreadPoolExecutor(4)as pool:info=list(pool.map(fetch,['LLY','GLD','SLV','BNO']))
    p=RAW/'funds.json'
    if not p.exists():atomic_write(p,json.dumps(info,indent=2).encode())
    print([a['symbol']for a in info])
