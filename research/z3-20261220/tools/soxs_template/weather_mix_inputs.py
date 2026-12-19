"""Frozen SOXL prices and initial Sahm releases for the combined strategy."""
import datetime as dt
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import ProxyHandler, Request, build_opener

from tools.data_center.sources import credentials
from tools.data_center.storage import UTC, atomic_write
from .macro_study import ROOT
from .outer_research_study import save, sha
from .tail_state_study import digest
from .weather_recent_inputs import END

FIRST = '2016-01-04'
OUT = ROOT/'weather_mix_inputs'


def collect():
    conf = credentials(Path(__file__).resolve().parents[2]/'config.agent.yaml')
    names = ('APCA_API_KEY_ID','APCA_API_SECRET_KEY','FRED_API_KEY')
    secret = {n:str(conf.get(n,'') or '') for n in names}
    if not all(secret.values()):
        raise ValueError('WEATHER_MIX_CREDENTIAL_MISSING')
    folder = OUT/dt.datetime.now(UTC).strftime('%Y%m%dT%H%M%S_%fZ')
    folder.mkdir(parents=True)
    tomorrow = (dt.date.fromisoformat(END)+dt.timedelta(days=1)).isoformat()
    reqs = {n:('https://data.alpaca.markets/v2/stocks/bars',dict(symbols='SOXL',start=FIRST+'T00:00:00Z',
        end=tomorrow+'T00:00:00Z',timeframe='1Day',feed='sip',adjustment=n,limit=10000,sort='asc')) for n in ('raw','split')}
    reqs['actions'] = ('https://data.alpaca.markets/v1/corporate-actions',dict(symbols='SOXL',start=FIRST,end=END,
        types='cash_dividend,forward_split,reverse_split',limit=1000))
    reqs['sahm'] = ('https://api.stlouisfed.org/fred/series/observations',dict(series_id='SAHMREALTIME',
        observation_start='2016-01-01',observation_end=END,realtime_start='1776-07-04',realtime_end=END,
        output_type=4,file_type='json',sort_order='asc',limit=1000,offset=0))

    def fetch(n):
        endpoint,params = reqs[n]
        public = endpoint+'?'+urlencode(params)
        url = public
        headers = {}
        if n=='sahm':
            url += '&'+urlencode(dict(api_key=secret['FRED_API_KEY']))
        else:
            headers = dict(zip(('APCA-API-KEY-ID','APCA-API-SECRET-KEY'),[secret[k] for k in names[:2]]))
        proxy = conf.get('proxy')
        for mode in ('configured','direct') if proxy else ('direct',):
            opener = build_opener(ProxyHandler({'https':proxy} if mode=='configured' else {}))
            try:
                with opener.open(Request(url,headers=headers),timeout=22) as response:
                    body,status = response.read(),response.status
            except HTTPError as exc:
                status = exc.code
                continue
            except (OSError,ValueError):
                status = None
                continue
            if any(s.encode() in body for s in secret.values()):
                raise ValueError('WEATHER_MIX_RESPONSE_CONTAINS_CREDENTIAL')
            path = folder/'raw'/(n+'.json')
            atomic_write(path,body)
            print(n+' HTTP '+str(status),flush=True)
            return dict(name=n,path=path.relative_to(folder).as_posix(),url=public,sha256=sha(path),status=status)
        raise ValueError(f'WEATHER_MIX_SOURCE_FAILED:{n}:{status}')

    with ThreadPoolExecutor(max_workers=4) as pool:
        records = list(pool.map(fetch,reqs))
    m = dict(first=FIRST,end=END,records=records)
    save(folder,'manifest.json',{**m,'content_sha256':digest(m)})
    print('SNAPSHOT '+str(folder/'manifest.json'),flush=True)


if __name__=='__main__':
    collect()
