"""Targeted XSD SIP evidence and verified SMH snapshot reuse."""
import argparse
import datetime as dt
import hashlib
import json
from pathlib import Path
import urllib.error
import urllib.parse
import urllib.request

from tools.data_center.sources import credentials
from tools.data_center.storage import UTC, atomic_write, expected_sessions
from .crossasset_inputs import START, END
from .macro_study import ROOT
from .outer_research_study import save, sha
from .soxx_pullback_inputs import prepare
from .soxx_duration_policy import total_return
from .tail_state_study import digest, read

SMH = ROOT/'crossasset_inputs/20261102T030108_223376Z/manifest.json'
OUT = ROOT/'weather_three_inputs'
KINDS = ('raw', 'split', 'actions')


def request_url(kind, token):
    if kind == 'actions':
        path = '/v1/corporate-actions'
        params = dict(symbols='XSD', start=START, end=END, limit=1000, sort='asc',
                      types='cash_dividend,forward_split,reverse_split')
    else:
        path = '/v2/stocks/bars'
        tomorrow = (dt.date.fromisoformat(END)+dt.timedelta(days=1)).isoformat()
        params = dict(symbols='XSD', timeframe='1Day', start=START+'T00:00:00Z', end=tomorrow+'T00:00:00Z',
                      adjustment=kind, feed='sip', limit=10000, sort='asc')
    if token:
        params['page_token'] = token
    return 'https://data.alpaca.markets'+path+'?'+urllib.parse.urlencode(params)


def load_snapshot(path, symbol):
    path = Path(path).resolve()
    manifest = read(path)
    identity = {k:v for k,v in manifest.items() if k != 'content_sha256'}
    if (digest(identity) != manifest['content_sha256'] or symbol not in manifest['symbols']
            or (manifest['start'], manifest['end'], manifest['feed']) != (START, END, 'sip')):
        raise ValueError('WEATHER_THREE_SNAPSHOT_IDENTITY')
    hashes = {str(path):sha(path)}
    prices = {'raw': [], 'split': []}
    actions = {}
    cursors = {}
    for request in manifest['requests']:
        kind = request['kind']
        source = path.parent/request['path']
        if (kind not in KINDS or request['status'] != 200 or
                request['path'] != 'raw/'+request['sha256']+'.json' or
                kind in cursors and not cursors[kind] or sha(source) != request['sha256']):
            raise ValueError('WEATHER_THREE_SNAPSHOT_RESPONSE')
        if symbol == 'XSD' and request['url'] != request_url(kind, cursors.get(kind)):
            raise ValueError('WEATHER_THREE_XSD_REQUEST_IDENTITY')
        hashes[str(source)] = request['sha256']
        body = read(source)
        cursors[kind] = body.get('next_page_token')
        if kind in prices:
            prices[kind].extend(body['bars'].get(symbol, []))
        else:
            for action, rows in body['corporate_actions'].items():
                actions.setdefault(action, []).extend(row for row in rows if row['symbol']==symbol)
    if set(cursors) != set(KINDS) or any(cursors.values()):
        raise ValueError('WEATHER_THREE_SNAPSHOT_PAGINATION')
    if not actions.get('cash_dividends'):
        raise ValueError('WEATHER_THREE_MISSING_DISTRIBUTIONS:'+symbol)
    # The sealed SOXX checker names its input slot SOXX. Identity was checked above.
    projected = {kind:{'SOXX':rows} for kind,rows in prices.items()}
    projected['actions'] = {kind:[{**row,'symbol':'SOXX'} for row in rows] for kind,rows in actions.items()}
    return projected, hashes


def prepare_sleeve(path, symbol, days):
    snapshot, hashes = load_snapshot(path, symbol)
    result = prepare(snapshot, days, END)
    result['audit'].update(symbol=symbol, status='PASS_RECONSTRUCTED_RESEARCH_INPUT')
    return result, hashes


def verify_issuer(result, issuer, days):
    provider = result['dividends']
    published = issuer['values']
    if (set(provider)-set(published) or not set(published)<=set(days)
            or any(abs(value-published[day])>issuer['tolerance'] for day,value in provider.items())):
        raise ValueError('WEATHER_THREE_DISTRIBUTION_MISMATCH')
    missing = {day:value for day,value in published.items() if day not in provider}
    if missing:
        provider.update(missing)
        result['total_return'] = total_return(days,result['bars'],provider)
    result['audit'].update(issuer_distribution_history_independently_verified=True,
        dividend_dates_in_window=len(provider), issuer_url=issuer['url'], issuer_supplements=missing,
        provider_cash_entitlements=result['audit']['cash_entitlements'],
        limitations=['Current provider and issuer snapshots, with retrospective ex-date distributions.'])


def collect_xsd():
    keys = credentials(Path(__file__).resolve().parents[2]/'config.agent.yaml')
    secrets = [str(keys.get(k,'') or '') for k in ('APCA_API_KEY_ID','APCA_API_SECRET_KEY')]
    if not all(secrets):
        raise ValueError('WEATHER_THREE_ALPACA_CREDENTIALS_MISSING')
    proxy = keys.get('proxy')
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({'https':proxy} if proxy else {}))
    headers = dict(zip(('APCA-API-KEY-ID','APCA-API-SECRET-KEY'), secrets))
    now = dt.datetime.now(UTC)
    folder = OUT/now.strftime('%Y%m%dT%H%M%S_%fZ')
    folder.mkdir(parents=True)
    manifest = dict(symbols=['XSD'], start=START, end=END, feed='sip', collected_at=now.isoformat(), requests=[])
    try:
        for kind in KINDS:
            token = None
            seen = set()
            for _ in range(4):
                url = request_url(kind, token)
                try:
                    with opener.open(urllib.request.Request(url, headers=headers), timeout=25) as response:
                        body, status = response.read(), response.status
                except urllib.error.HTTPError as exc:
                    raise RuntimeError(f'XSD_{kind}_HTTP_{exc.code}') from None
                except (OSError, ValueError) as exc:
                    raise RuntimeError(f'XSD_{kind}_{type(exc).__name__}') from None
                if any(secret.encode() in body for secret in secrets):
                    raise ValueError('WEATHER_THREE_RESPONSE_CONTAINS_CREDENTIAL')
                payload = json.loads(body)
                body_sha = hashlib.sha256(body).hexdigest()
                rel = 'raw/'+body_sha+'.json'
                atomic_write(folder/rel,body)
                manifest['requests'].append(dict(kind=kind, url=url, status=status, path=rel, sha256=body_sha))
                print('XSD '+kind+' HTTP '+str(status),flush=True)
                token = payload.get('next_page_token')
                if not token:
                    break
                if token in seen:
                    raise ValueError('WEATHER_THREE_REPEATED_PAGE')
                seen.add(token)
            else:
                raise ValueError('WEATHER_THREE_PAGE_BUDGET')
        save(folder,'manifest.json',{**manifest,'content_sha256':digest(manifest)})
        result, _ = prepare_sleeve(folder/'manifest.json','XSD',expected_sessions('us_equity',START,END))
        save(folder,'audit.json',result['audit'])
        print(folder/'manifest.json',flush=True)
    except Exception as exc:
        save(folder,'failure.json',dict(requests=manifest['requests'], error_type=type(exc).__name__))
        raise


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--collect-xsd', action='store_true', required=True)
    parser.parse_args()
    collect_xsd()
