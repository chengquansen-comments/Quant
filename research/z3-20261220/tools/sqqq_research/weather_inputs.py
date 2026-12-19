"""Bounded market intake for the SQQQ three-signal weather study."""
import datetime as dt
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import subprocess
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import ProxyHandler, Request, build_opener

from tools.data_center.sources import credentials
from tools.data_center.storage import UTC, atomic_write
from tools.soxs_template.outer_research_study import save, sha
from tools.soxs_template.tail_state_study import digest, read

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT/'data/local/sqqq_research/weather_inputs'
FIRST,END = '2016-01-04','2026-11-05'
SYMBOLS = ('SQQQ','QQQ','QQQE','XLK','SPY')
EARLY = {'QQQE':'2012-03-20','XLK':'2006-02-06'}


def collect(resume=None):
    folder = Path(resume).resolve() if resume else OUT/dt.datetime.now(UTC).strftime('%Y%m%dT%H%M%S_%fZ')
    if resume and (folder.parent!=OUT.resolve() or not folder.is_dir() or (folder/'manifest.json').exists()):
        raise ValueError('SQQQ_WEATHER_RESUME_PATH')
    folder.mkdir(parents=True,exist_ok=bool(resume))
    config = credentials(ROOT/'config.agent.yaml')
    secret = [str(config.get(k,'') or '') for k in ('APCA_API_KEY_ID','APCA_API_SECRET_KEY')]
    if not all(secret):
        raise ValueError('SQQQ_WEATHER_MISSING_ALPACA_CREDENTIALS')
    headers = dict(zip(('APCA-API-KEY-ID','APCA-API-SECRET-KEY'),secret))
    proxy = config.get('proxy')
    tomorrow = (dt.date.fromisoformat(END)+dt.timedelta(days=1)).isoformat()

    def fetch(url, authenticated):
        for mode in ('configured','direct') if proxy else ('direct',):
            opener = build_opener(ProxyHandler({'https':proxy} if mode=='configured' else {}))
            try:
                request = Request(url,headers=headers if authenticated else {'User-Agent':'Mozilla/5.0'})
                with opener.open(request,timeout=22) as response:
                    body = response.read()
            except HTTPError as exc:
                failure = 'HTTP_'+str(exc.code)
                continue
            except (OSError,ValueError) as exc:
                failure = type(exc).__name__
                continue
            if any(s.encode() in body for s in secret):
                raise ValueError('SQQQ_WEATHER_RESPONSE_CONTAINS_CREDENTIAL')
            return body
        if not authenticated:
            response = subprocess.run(['curl.exe','-fLsS','--max-time','18','--user-agent','Mozilla/5.0',url],
                                      capture_output=True,timeout=22,check=False)
            if response.returncode==0:
                return response.stdout
        raise ValueError('SQQQ_WEATHER_SOURCE_FAILED:'+failure)

    def collect_stream(kind):
        symbols = ','.join(SYMBOLS)
        if kind in EARLY:
            start = dt.datetime.fromisoformat(EARLY[kind]).replace(tzinfo=UTC)
            end = dt.datetime(2018,1,1,tzinfo=UTC)
            params = dict(period1=int(start.timestamp()),period2=int(end.timestamp()),interval='1d',
                          events='div,splits',includeAdjustedClose='true')
            endpoint = 'https://query1.finance.yahoo.com/v8/finance/chart/'+kind
        elif kind=='actions':
            params = dict(symbols=symbols,start=FIRST,end=END,
                types='cash_dividend,forward_split,reverse_split',limit=1000,sort='asc')
            endpoint = 'https://data.alpaca.markets/v1/corporate-actions'
        else:
            params = dict(symbols=symbols,start=FIRST+'T00:00:00Z',end=tomorrow+'T00:00:00Z',
                timeframe='1Day',feed='sip',adjustment=kind,limit=10000,sort='asc')
            endpoint = 'https://data.alpaca.markets/v2/stocks/bars'
        records = []
        seen = set()
        for page in range(4):
            url = endpoint+'?'+urlencode(params)
            path = folder/'raw'/f'{kind}_{page}.json'
            if not path.is_file():
                body = fetch(url,kind not in EARLY)
                atomic_write(path,body)
            data = read(path)
            records.append(dict(path=path.relative_to(folder).as_posix(),url=url,sha256=sha(path)))
            token = data.get('next_page_token')
            print(kind+' '+str(page+1)+' HTTP 200',flush=True)
            if not token:
                return kind,records
            if token in seen:
                raise ValueError('SQQQ_WEATHER_REPEATED_PAGE')
            seen.add(token)
            params['page_token'] = token
        raise ValueError('SQQQ_WEATHER_PAGE_LIMIT')

    with ThreadPoolExecutor(max_workers=5) as pool:
        streams = dict(pool.map(collect_stream,('raw','split','actions',*EARLY)))
    manifest = dict(first=FIRST,end=END,symbols=SYMBOLS,streams=streams)
    save(folder,'manifest.json',{**manifest,'content_sha256':digest(manifest)})
    print('SNAPSHOT '+str(folder/'manifest.json'),flush=True)


if __name__=='__main__':
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--resume')
    collect(parser.parse_args().resume)
