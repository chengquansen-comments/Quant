"""MS109b private GET-only account reconciliation. No order interfaces."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime,timezone,timedelta
from decimal import Decimal as D
from . import z8_j01_snapshot as snap,z8_j01_official as account
from .z8_jlr96_official import DATA,check,write_frozen,read_json,digest
import time,json
HOME=DATA/'private'/'ms109b'
def server_clock():
    import requests
    for url in ['https://fapi.binance.com/fapi/v1/time','https://api.binance.com/api/v3/time']*2:
        try:
            r=requests.get(url,params={'_':account.now()},timeout=5)
            r.raise_for_status()
            t=int(r.json()['serverTime'])
            if abs(t-account.now())<30000:return {'serverTime':t}
        except (requests.RequestException,ValueError,KeyError):pass
    raise ValueError('公共时钟未核实')

def synced_get(client,path,params=None):
    get=account.jf.locally(snap.pm.ReadOnlyPM.get,TARGETS=account.ASSETS,
          PRIVATE=snap.pm.PRIVATE|{'/papi/v1/um/allOrders','/papi/v1/um/userTrades'})
    if path=='/api/v3/time':
        return server_clock()
    for attempt in range(3):
        local=object.__new__(type(client))
        local.__dict__.update(vars(client))
        local.offset=client.offset-600
        if attempt:
            before=account.now()
            server=int(server_clock()['serverTime'])
            local.offset=server-(account.now()+before)//2-600*attempt
            account.check(abs(local.offset)<30000,'时钟差异过大')
        try:return get(local,path,params)
        except ValueError as exc:
            if attempt==2 or not any(k in str(exc)for k in ('-1021','NETWORK_FAILED')):raise
            time.sleep(.25)

def capture():
    now=account.now()
    day=account.clock.latest(now)
    cal=account.clock.model.x.PH.F.schedule(str((datetime.fromisoformat(day)-timedelta(days=10)).date()),day)
    prior=sorted(d for d in cal if d<day)[-1]
    start=account.clock.times(prior)[2]
    check(now-start<=7*86400000,'需分段查询')
    from types import SimpleNamespace
    lib=SimpleNamespace(locally=lambda *_a,**_k:synced_get)
    snapfile=account.jf.locally(snap.snapshot,PRIV=HOME,jf=lib)()
    raw=read_json(snapfile);inv=account.inventory(raw)
    c=snap.pm.ReadOnlyPM()
    get=synced_get
    t0=account.now()
    c.offset=int(get(c,'/api/v3/time')['serverTime'])-(t0+account.now())//2
    check(abs(c.offset)<30000,'时间偏差过大')
    def take(pair):
        s,method=pair
        for j in range(3):
            try:
                data=get(c,'/papi/v1/um/'+method,dict(symbol=s,startTime=start,endTime=raw['end']+c.offset,limit=500))
                check(isinstance(data,list) and len(data)<500,'需补页')
                return [{k:x[k]for k in 'symbol side positionSide price origQty executedQty cumQuote status updateTime time timeInForce orderId qty quoteQty id commission commissionAsset realizedPnl'.split()if k in x}for x in data]
            except Exception as error:
                if j==2:return {'missing':type(error).__name__}
                time.sleep(.4)
    pairs=[(s,m)for s in account.ASSETS for m in ('allOrders','userTrades')]
    with ThreadPoolExecutor(3)as pool:by=dict(zip(pairs,pool.map(take,pairs)))
    missing=[s+'/'+m for (s,m),v in by.items()if isinstance(v,dict)]
    orders=[r for (s,m),v in by.items() if m=='allOrders'and isinstance(v,list)for r in v]
    fills=[r for (s,m),v in by.items()if m=='userTrades'and isinstance(v,list)for r in v]
    check(len({(r['symbol'],r['id']) for r in fills})==len(fills),'重复成交')
    audit=dict(snapshot=snapfile.name,sha=digest(snapfile),cost='main',day=day,prior=prior,start=start,end=raw['end'],server_offset=c.offset,orders=orders,fills=fills,missing=missing,scope=list(account.ASSETS))
    out=HOME/f"activity-{raw['end']}.json";write_frozen(out,audit)
    print(json.dumps(dict(path=out.name,time=datetime.fromtimestamp(raw['end']/1000,timezone.utc).astimezone().isoformat(),account=raw['data']['account:'],positions=raw['data']['positionRisk:'],open_count=sum(len(v) for k,v in raw['data'].items() if 'Orders:' in k),missing=missing,start=start,orders=len(orders),fills=len(fills),gross=sum(abs(t) for t in inv['held'])/inv['equity']),ensure_ascii=False))
    return out
if __name__=='__main__':capture()
