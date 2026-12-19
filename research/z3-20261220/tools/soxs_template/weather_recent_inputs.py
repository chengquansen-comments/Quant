"""Freeze the bounded SIP and FRED extension needed for the weather replay."""
import argparse
import datetime as dt
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import ProxyHandler, Request, build_opener

from tools.data_center.sources import credentials
from tools.data_center.storage import UTC, atomic_write
from .ml_study import joblib
from .tail_state_study import PRIOR, digest
from .macro_study import ROOT
from .outer_research_study import save

OVERLAP = '2026-10-01'
END = '2026-11-05'
SYMBOLS = ('SOXS','SOXX','QQQ','SPY','XSD','SMH')
MODEL = PRIOR/'models/ridge_joint_no_soxs_2026.joblib'
OUT = ROOT/'weather_recent_inputs'


def collect():
    source = Path(__file__).resolve().parents[2]/'config.agent.yaml'
    keys = credentials(source)
    secrets = {k:str(keys.get(k,'') or '') for k in ('APCA_API_KEY_ID','APCA_API_SECRET_KEY','FRED_API_KEY')}
    if not all(secrets.values()):
        raise ValueError('WEATHER_RECENT_MISSING_DATA_CREDENTIAL')
    headers = dict(zip(('APCA-API-KEY-ID','APCA-API-SECRET-KEY'),
                       (secrets['APCA_API_KEY_ID'],secrets['APCA_API_SECRET_KEY'])))
    proxy = keys.get('proxy')
    folder = OUT/dt.datetime.now(UTC).strftime('%Y%m%dT%H%M%S_%fZ')
    folder.mkdir(parents=True)
    tomorrow = (dt.date.fromisoformat(END)+dt.timedelta(days=1)).isoformat()
    symbols = ','.join(SYMBOLS)
    requests = {}
    for kind in ('raw','split'):
        requests[kind] = ('https://data.alpaca.markets/v2/stocks/bars',dict(symbols=symbols,
            start=OVERLAP+'T00:00:00Z',end=tomorrow+'T00:00:00Z',timeframe='1Day',
            adjustment=kind,feed='sip',sort='asc',limit=10000))
    requests['actions'] = ('https://data.alpaca.markets/v1/corporate-actions',dict(symbols=symbols,
        start=OVERLAP,end=END,types='cash_dividend,forward_split,reverse_split',limit=1000,sort='asc'))
    model = joblib.load(MODEL)
    macro = sorted({c.rsplit('_',1)[0] for c in model['columns'] if not c.startswith(('QQQ_','SPY_'))})
    for series in macro:
        requests[series] = ('https://api.stlouisfed.org/fred/series/observations',dict(series_id=series,
            observation_start=OVERLAP,observation_end=END,file_type='json',sort_order='asc',limit=1000,offset=0))

    def fetch(item):
        name,(base,params) = item
        public_url = base+'?'+urlencode(params)
        fred = name in macro
        url = public_url+('&'+urlencode(dict(api_key=secrets['FRED_API_KEY'])) if fred else '')
        record = dict(name=name,url=public_url)
        for mode in ('configured','direct') if proxy else ('direct',):
            opener = build_opener(ProxyHandler({'https':proxy} if mode=='configured' else {}))
            try:
                with opener.open(Request(url,headers={} if fred else headers),timeout=18) as response:
                    body,status = response.read(),response.status
                    response_date = response.headers.get('Date')
            except HTTPError as exc:
                record.update(status=exc.code,error='HTTPError')
                continue
            except (OSError,ValueError) as exc:
                record.update(status=None,error=type(exc).__name__)
                continue
            if any(secret.encode() in body for secret in secrets.values()):
                raise ValueError('WEATHER_RECENT_RESPONSE_CONTAINS_CREDENTIAL')
            import hashlib
            digest_body = hashlib.sha256(body).hexdigest()
            path = 'raw/'+name+'.json'
            atomic_write(folder/path,body)
            print(name+' HTTP '+str(status),flush=True)
            return dict(name=name,url=public_url,status=status,path=path,sha256=digest_body,response_date=response_date)
        print(name+' FAILED '+str(record['status'])+' '+record['error'],flush=True)
        return record

    with ThreadPoolExecutor(max_workers=6) as pool:
        responses = list(pool.map(fetch,requests.items()))
    manifest = dict(start=OVERLAP,end=END,symbols=SYMBOLS,macro=macro,responses=responses,
                    collected_at=dt.datetime.now(UTC).isoformat())
    save(folder,'manifest.json',{**manifest,'content_sha256':digest(manifest)})
    print('SNAPSHOT '+str(folder/'manifest.json'),flush=True)


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--collect',action='store_true',required=True)
    parser.parse_args()
    collect()
