"""Bounded public market-data intake into immutable research evidence only."""
import csv
import datetime as dt
import io
import json
import math
from pathlib import Path
import urllib.error
import urllib.parse
import urllib.request
from zoneinfo import ZoneInfo

from tools.data_center.sources import credentials
from tools.data_center.storage import UTC, canonical, atomic_write, expected_sessions
from .decade_inputs import sha
from .alpha_account import adjusted_dividends
from .macro_study import ROOT

START, END = '2016-01-04', '2026-10-14'
SYMBOLS = ('TLT','IEF','SHY','HYG','LQD','GLD','IWM','RSP','SMH','XLI','XLU','XLF','XLY','XLP')
REQUIRED = ('TLT','HYG','LQD','GLD')
OUT = ROOT/'crossasset_inputs'


def audit(raw, split, actions):
    calendar = expected_sessions('us_equity', START, END); result = {}; prices = {}; dividends = {}
    cleaned = {k:[] for k in ('cash_dividends','forward_splits','reverse_splits')}
    ids = set(); economics = set(); duplicates = []
    for kind, rows in actions.items():
        if kind not in cleaned: raise ValueError('CROSS_UNKNOWN_ACTION')
        for r in rows:
            if r['symbol'] not in SYMBOLS or not r['id'] or r['id'] in ids: raise ValueError('CROSS_ACTION_IDENTITY')
            ids.add(r['id']); dt.date.fromisoformat(r['ex_date'])
            fields = ('rate',) if kind == 'cash_dividends' else ('old_rate','new_rate')
            values = tuple(float(r[k]) for k in fields)
            if any(not math.isfinite(v) or v < 0 or (kind != 'cash_dividends' and v == 0) for v in values):
                raise ValueError('CROSS_INVALID_ACTION_AMOUNT')
            key = (kind,r['symbol'],r['ex_date'],values,r.get('foreign'),r.get('special'))
            if key in economics: duplicates.append(r['id']); continue
            economics.add(key); cleaned[kind].append(r)
    def bars(rows):
        output = []
        for r in rows:
            stamp = dt.datetime.fromisoformat(r['t'].replace('Z','+00:00'))
            if stamp.tzinfo is None: raise ValueError('CROSS_BAR_TIMEZONE')
            day = stamp.astimezone(ZoneInfo('America/New_York')).date().isoformat()
            values = [r[k] for k in ('o','h','l','c','v')]
            if any(isinstance(v,bool) or not isinstance(v,(float,int)) or not math.isfinite(v) for v in values):
                raise ValueError('CROSS_NONFINITE_BAR')
            o,h,l,c,v = values
            if not 0 < l <= min(o,c) <= max(o,c) <= h or v < 0: raise ValueError('CROSS_OHLC')
            output.append(dict(session=day,open=o,high=h,low=l,close=c,volume=v))
        return output
    for symbol in SYMBOLS:
        r, s = bars(raw.get(symbol,[])), bars(split.get(symbol,[]))
        rd, sd = [x['session'] for x in r], [x['session'] for x in s]
        errors = []; unit_errors = []
        if rd != calendar or sd != calendar: errors.append('CALENDAR_OR_ORDER_MISMATCH')
        lookup = {x['session']:x for x in r}
        splits = [x for k in ('forward_splits','reverse_splits') for x in cleaned[k] if x['symbol'] == symbol and x['ex_date'] <= END]
        for row in s:
            if row['session'] not in lookup: continue
            factor = math.prod(float(x['old_rate'])/float(x['new_rate']) for x in splits if x['ex_date'] > row['session'])
            for k in ('open','high','low','close'):
                error = abs(row[k]/lookup[row['session']][k]/factor-1)
                if error > 1e-4: unit_errors.append(dict(date=row['session'],field=k,error=error))
        if unit_errors: errors.append('SPLIT_UNIT_MISMATCH')
        result[symbol] = dict(status='PASS_RESEARCH_INPUT' if not errors else 'BLOCKED', errors=errors,
            raw_rows=len(r),split_rows=len(s),missing=sorted(set(calendar)-set(sd)),unit_errors=unit_errors)
        if not errors:
            prices[symbol] = s; dividends[symbol] = adjusted_dividends(cleaned,symbol,END)
    return dict(symbols=result,prices=prices,dividends=dividends,duplicate_actions_removed=duplicates,
        required_ready=all(result[s]['status']=='PASS_RESEARCH_INPUT' for s in REQUIRED),
        historical_pit=False,distribution_timing='Ex-date entitlement; current corporate-action snapshot',
        issuer_independently_verified=False)


def load(path):
    path = Path(path); m = json.loads(path.read_bytes())
    if sha(canonical({k:v for k,v in m.items() if k != 'content_sha256'})) != m['content_sha256']:
        raise ValueError('CROSS_MANIFEST_HASH')
    if m['symbols'] != list(SYMBOLS) or m['start'] != START or m['end'] != END or m['feed'] != 'sip':
        raise ValueError('CROSS_INPUT_CONTRACT')
    raw = {}; split = {}; actions = {}; last = {}; hashes = {str(path):sha(path.read_bytes())}
    for req in m['requests']:
        body_path = path.parent/req['path']; body = body_path.read_bytes()
        if req['path'] != 'raw/'+req['sha256']+'.json' or sha(body) != req['sha256'] or req['status'] != 200:
            raise ValueError('CROSS_RAW_HASH_OR_STATUS')
        hashes[str(body_path)] = req['sha256']; kind = req['kind']
        payload = json.loads(body)
        if kind in last and not last[kind]: raise ValueError('CROSS_PAGE_AFTER_END')
        last[kind] = payload.get('next_page_token')
        if kind in ('raw','split'):
            for s, rows in payload['bars'].items():
                if s not in SYMBOLS: raise ValueError('CROSS_UNEXPECTED_SYMBOL')
                (raw if kind=='raw' else split).setdefault(s,[]).extend(rows)
        elif kind == 'actions':
            for k, rows in payload['corporate_actions'].items(): actions.setdefault(k,[]).extend(rows)
        else: raise ValueError('CROSS_UNKNOWN_REQUEST')
    if set(last) != {'raw','split','actions'} or any(last.values()): raise ValueError('CROSS_INCOMPLETE_PAGINATION')
    result = audit(raw,split,actions); result['hashes'] = hashes
    return result


def collect():
    folder = OUT/dt.datetime.now(UTC).strftime('%Y%m%dT%H%M%S_%fZ'); folder.mkdir(parents=True)
    keys = credentials(Path(__file__).resolve().parents[2]/'config.agent.yaml')
    secrets = [str(keys.get(k,'')) for k in ('APCA_API_KEY_ID','APCA_API_SECRET_KEY')]
    if not all(secrets): raise ValueError('CROSS_ALPACA_CREDENTIALS_MISSING')
    proxy = keys.get('proxy')
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({'http':proxy,'https':proxy} if proxy else {}))
    headers = dict(zip(('APCA-API-KEY-ID','APCA-API-SECRET-KEY'),secrets))
    manifest = dict(version=1,symbols=list(SYMBOLS),start=START,end=END,feed='sip',
        collected_at=dt.datetime.now(UTC).isoformat(),requests=[],orders_enabled=False,historical_pit=False,shared_store_modified=False)
    for kind in ('raw','split','actions'):
        token = None; seen = set()
        for page in range(8):
            if kind == 'actions':
                base = 'https://data.alpaca.markets/v1/corporate-actions'
                params = dict(symbols=','.join(SYMBOLS),types='cash_dividend,forward_split,reverse_split',start=START,end=END,limit=1000,sort='asc')
            else:
                base = 'https://data.alpaca.markets/v2/stocks/bars'
                params = dict(symbols=','.join(SYMBOLS),timeframe='1Day',start=START+'T00:00:00Z',end='2026-10-15T00:00:00Z',adjustment=kind,feed='sip',limit=10000,sort='asc')
            if token: params['page_token'] = token
            url = base+'?'+urllib.parse.urlencode(params)
            try:
                with opener.open(urllib.request.Request(url,headers={'User-Agent':'QuantSaaS-crossasset-research/1.0',**headers}),timeout=40) as response:
                    body = response.read(); status = response.status
            except Exception as exc:
                atomic_write(folder/'failure.json',canonical(dict(stage=kind,page=page,error_type=type(exc).__name__)))
                raise RuntimeError('CROSS_REQUEST_FAILED:'+kind+':'+type(exc).__name__) from None
            if any(s.encode() in body for s in secrets): raise ValueError('CROSS_RESPONSE_CONTAINS_SECRET')
            digest = sha(body); path = 'raw/'+digest+'.json'; atomic_write(folder/path,body)
            manifest['requests'].append(dict(kind=kind,url=url,status=status,path=path,sha256=digest))
            payload = json.loads(body); token = payload.get('next_page_token')
            print('collected '+kind+' page='+str(page+1),flush=True)
            if not token: break
            if token in seen: raise ValueError('CROSS_REPEAT_PAGE')
            seen.add(token)
        else: raise ValueError('CROSS_PAGE_BUDGET')
    manifest['content_sha256'] = sha(canonical(manifest)); path = folder/'manifest.json'
    atomic_write(path,canonical(manifest)); result = load(path); atomic_write(folder/'audit.json',canonical(result))
    atomic_write(OUT/'latest.json',canonical(dict(manifest=str(path),required_ready=result['required_ready'])))
    return path, opener


def cboe(folder, opener):
    result = {}
    for name in ('VIX','VVIX','VIX9D'):
        url = 'https://cdn-api.cboe.com/api/global/us_indices/daily_prices/'+name+'_History.csv'
        try:
            with opener.open(urllib.request.Request(url,headers={'User-Agent':'QuantSaaS-research/1.0'}),timeout=40) as response: body = response.read()
            digest = sha(body); atomic_write(folder/(name+'_'+digest+'.csv'),body)
            reader = csv.DictReader(io.StringIO(body.decode('utf-8-sig'))); rows = {}
            for row in reader:
                day = dt.datetime.strptime(row['DATE'],'%m/%d/%Y').date().isoformat()
                if not START <= day <= END: continue
                value = float(row.get('CLOSE',row.get(name,'')))
                if not math.isfinite(value) or value <= 0 or day in rows: raise ValueError('CBOE_VALUE_OR_DUPLICATE')
                rows[day] = value
            missing = sorted(set(expected_sessions('us_equity',START,END))-rows.keys())
            result[name] = dict(status='COMPLETE_OBSERVATION_SPAN' if not missing else 'MISSING_SESSIONS',rows=len(rows),
                first=min(rows) if rows else None,last=max(rows) if rows else None,missing=missing,url=url,sha256=digest,
                historical_method_and_publication_time_verified=False,strategy_admitted=False)
        except Exception as exc: result[name] = dict(status='UNAVAILABLE',error_type=type(exc).__name__,url=url,strategy_admitted=False)
    atomic_write(folder/'cboe_audit.json',canonical(result)); return result


if __name__ == '__main__':
    path, opener = collect()
    extra = cboe(path.parent,opener)
    print(json.dumps(dict(manifest=str(path),cboe=extra),ensure_ascii=False))
