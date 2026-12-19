"""Bounded public Binance funding evidence; no account, key, order or shared-store writes."""
import collections
import datetime as dt
import hashlib
import json
from pathlib import Path
import urllib.parse
import urllib.request

from tools.data_center.sources import credentials,upstream
from tools.data_center.storage import UTC,atomic_write,canonical
from .perp_funding import validate_events,number,settle

ROOT=Path('H:/Quant/data/local/soxs_template/perp_funding')
SYMBOLS=('SOXSUSDT','SQQQUSDT')
ALLOWED={'/fapi/v1/time','/fapi/v1/exchangeInfo','/fapi/v1/fundingInfo','/fapi/v1/fundingRate'}
DAY=86400000


def pages(get,symbol,start,end,max_pages=8):
    cursor=start;events=[];requests=0;exhausted=False
    for _ in range(max_pages):
        payload=get('/fapi/v1/fundingRate',dict(symbol=symbol,startTime=cursor,endTime=end,limit=1000));requests+=1
        rows=validate_events(payload,symbol,cursor,end)
        if not rows:exhausted=True;break
        events.extend(rows);cursor=rows[-1]['funding_time']+1
        if cursor>end:exhausted=True;break
    if not exhausted:raise ValueError('FUNDING_PAGE_BUDGET_EXHAUSTED')
    return events,requests


def describe(events):
    if not events:return dict(status='NO_OBSERVED_SETTLEMENTS',events=0)
    positions={e['funding_time']:'-10000' for e in events}
    flows=settle(events,positions)
    amounts=[number(e['cashflow']) for e in flows['events']];rates=[number(e['rate']) for e in events]
    deltas=collections.Counter(events[i]['funding_time']-events[i-1]['funding_time'] for i in range(1,len(events)))
    return dict(status='OBSERVED_EVENTS_PAGINATION_EXHAUSTED',events=len(events),
        first_utc=dt.datetime.fromtimestamp(events[0]['funding_time']/1000,UTC).isoformat(),
        last_utc=dt.datetime.fromtimestamp(events[-1]['funding_time']/1000,UTC).isoformat(),
        positive_rates=sum(r>0 for r in rates),negative_rates=sum(r<0 for r in rates),zero_rates=sum(r==0 for r in rates),
        minimum_rate=str(min(rates)),maximum_rate=str(max(rates)),sum_realized_rates=str(sum(rates)),
        missing_settlement_marks=sum(e['settlement_mark'] is None for e in events),observed_interval_ms={str(k):v for k,v in deltas.items()},
        largest_observed_gap_hours=max(deltas,default=0)/3600000,
        constant_10000_short_example=dict(net_cashflow=flows['total_cashflow'],gross_received=str(sum(max(x,0) for x in amounts)),
            gross_paid=str(-sum(min(x,0) for x in amounts)),unit='USDT',
            meaning='Constant 10,000 USDT notional at each settlement only; not fixed shares, actual account, or strategy PnL'),
        historical_schedule_independently_verified=False,realized_rates_not_historical_forecasts=True)


def collect():
    folder=ROOT/dt.datetime.now(UTC).strftime('%Y%m%dT%H%M%S_%fZ');folder.mkdir(parents=True)
    # Only the local data proxy setting is used; no exchange key is sent.
    proxy=credentials('H:/Quant/config.agent.yaml').get('proxy')
    opener=urllib.request.build_opener(urllib.request.ProxyHandler({'http':proxy,'https':proxy} if proxy else {}))
    receipts=[]
    def request(url):
        parsed=urllib.parse.urlsplit(url)
        if parsed.scheme!='https' or parsed.netloc!='fapi.binance.com' or parsed.path not in ALLOWED:
            raise ValueError('FUNDING_PUBLIC_ENDPOINT_ONLY')
        try:
            with opener.open(urllib.request.Request(url,headers={'User-Agent':'QuantSaaS-funding-research/1.0'},method='GET'),timeout=25) as response:
                body=response.read();status=response.status
        except Exception as exc:raise RuntimeError('FUNDING_PUBLIC_READ_'+type(exc).__name__) from None
        digest=hashlib.sha256(body).hexdigest();path='raw/'+digest+'.json';atomic_write(folder/path,body)
        receipts.append(dict(url=url,method='GET',status=status,path=path,sha256=digest))
        payload=json.loads(body)
        if isinstance(payload,dict) and isinstance(payload.get('code'),int) and payload['code']<0:
            raise ValueError('FUNDING_PUBLIC_API_CODE_'+str(payload['code']))
        return payload
    client=upstream('paper_market').BinancePublic(request=request)
    def get(path,params):return client._get('futures',path,**params)
    result=dict(collected_utc=dt.datetime.now(UTC).isoformat(),status='PARTIAL',symbols={},requests=receipts,
        private_account_read=False,exchange_key_sent=False,orders_enabled=False,shared_store_modified=False,
        cost_model='BINANCE_LINEAR_PERP_FLOATING_REALIZED_FUNDING_NOT_ETF_BORROW')
    try:
        server=get('/fapi/v1/time',{})['serverTime']
        if type(server) is not int or abs(server-int(dt.datetime.now(UTC).timestamp()*1000))>120000:
            raise ValueError('FUNDING_SERVER_CLOCK_MISMATCH')
        end=server//DAY*DAY-1;metadata=get('/fapi/v1/exchangeInfo',{})
        result.update(server_time=server,cutoff_utc=dt.datetime.fromtimestamp(end/1000,UTC).isoformat())
        try:
            info=get('/fapi/v1/fundingInfo',{})
            if not isinstance(info,list):raise ValueError('FUNDING_INFO_SCHEMA')
            result['current_funding_info']=[x for x in info if x.get('symbol') in SYMBOLS]
        except Exception as exc:result['current_funding_info_error']=str(exc)
        for symbol in SYMBOLS:
            try:
                identities=[x for x in metadata['symbols'] if x['symbol']==symbol]
                if len(identities)!=1:raise ValueError('FUNDING_SYMBOL_IDENTITY')
                item=identities[0]
                if item['status']!='TRADING' or item['contractType']!='TRADIFI_PERPETUAL' or item['underlyingType']!='EQUITY' or item['quoteAsset']!='USDT' or item['marginAsset']!='USDT':
                    raise ValueError('FUNDING_CONTRACT_IDENTITY_CHANGED')
                start=item['onboardDate']
                if type(start) is not int or not 0<start<end:raise ValueError('FUNDING_ONBOARD_DATE_INVALID')
                events,count=pages(get,symbol,start,end)
                atomic_write(folder/(symbol+'_events.json'),canonical(events))
                result['symbols'][symbol]=dict(identity={k:item[k] for k in ('symbol','contractType','underlyingType','quoteAsset','marginAsset','onboardDate')},
                    funding_page_requests=count,**describe(events))
                print('funding_collected '+symbol+' events='+str(len(events)),flush=True)
            except Exception as exc:result['symbols'][symbol]=dict(status='UNAVAILABLE',reason=str(exc))
        result['status']='OBSERVED_EVENTS_COLLECTED' if all(result['symbols'].get(s,{}).get('status')=='OBSERVED_EVENTS_PAGINATION_EXHAUSTED' for s in SYMBOLS) else 'PARTIAL'
    except Exception as exc:result['error']=str(exc)
    result['source_hashes']={str(Path(__file__).with_name(n+'.py')):hashlib.sha256(Path(__file__).with_name(n+'.py').read_bytes()).hexdigest() for n in ('perp_funding','perp_funding_inputs')}
    result['content_sha256']=hashlib.sha256(canonical(result)).hexdigest()
    atomic_write(folder/'manifest.json',canonical(result))
    atomic_write(ROOT/'latest.json',canonical(dict(manifest=str(folder/'manifest.json'),status=result['status'])))
    print('FUNDING_RESULT '+str(folder/'manifest.json')+' '+result['status'],flush=True)
    return result


if __name__=='__main__':
    r=collect()
    raise SystemExit(0 if r['status']=='OBSERVED_EVENTS_COLLECTED' else 2)
