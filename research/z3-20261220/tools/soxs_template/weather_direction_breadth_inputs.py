"""SOXX quarterly disclosure breadth with archived, split-adjusted equity prices."""
from bisect import bisect_left
from collections import Counter, defaultdict
import gzip
import json
import math
from pathlib import Path
import re

from tools.data_center.storage import atomic_write, canonical, expected_sessions
from .decade_credit_study import verify_hashes
from .outer_research_study import sha


PROJECT = Path(__file__).resolve().parents[2]
DATA = PROJECT/'data/local/soxs_template/direction_breadth_inputs'
CENTER = PROJECT/'data/local/data_center'
SEC_SERIES = 'S000004354'
COUNT_FLOOR = .90
WEIGHT_FLOOR = .90
PRICE_FILE = DATA/'alpaca_split_closes.json.gz'
SEAL = DATA/'alpaca_split_closes_sources.json'
IDENTITIES = DATA/'alpaca_symbol_identities.json'
FIRST_DAY = '2019-11-22'
END = '2026-11-20'


def read(path):
    return json.loads(path.read_bytes())


def dated_rosters():
    index = DATA/'sec_accession_discovery.json'
    metadata = {}
    evidence = {str(index): sha(index)}
    official_metadata = DATA/'sec_submissions'
    manifest = official_metadata/'manifest.json'
    record = read(manifest)
    evidence[str(manifest)] = sha(manifest)
    if str(record['cik']).lstrip('0') != '1100663':
        raise ValueError('WEATHER_BREADTH_SEC_CIK')
    for name, info in sorted(record['files'].items()):
        path = official_metadata/name
        if (path.parent != official_metadata or not name.startswith('CIK0001100663')
                or sha(path) != info['sha256']):
            raise ValueError(f'WEATHER_BREADTH_SEC_ARCHIVE:{name}')
        batch = read(path)
        if 'filings' in batch:
            batch = batch['filings']['recent']
        for values in zip(*(batch[k] for k in ('accessionNumber','reportDate','filingDate',
                                              'acceptanceDateTime','form')), strict=True):
            accession, *values = values
            metadata[accession] = values
        evidence[str(path)] = sha(path)
    rosters = []
    for info in read(index)['report_list']:
        period = info['holdings_as_of']
        path = DATA/'dated_holdings'/f'{period}.json'
        report = read(path)
        evidence[str(path)] = sha(path)
        if (report['holdings_as_of'] != period or report['ticker'] != 'SOXX'
                or report['filing_url'] != info['filing_url'] or report['filed'] != info['filed']
                or report['source'] != 'SEC Form N-PORT'):
            raise ValueError(f'WEATHER_BREADTH_DISCLOSURE_IDENTITY:{period}')
        number = report['filing_url'].rstrip('/').rsplit('/', 1)[-1]
        if not re.fullmatch(r'[0-9]{18}', number):
            raise ValueError(f'WEATHER_BREADTH_ACCESSION:{period}')
        accession = f'{number[:10]}-{number[10:12]}-{number[12:]}'
        official = metadata.get(accession)
        if (not official or official[0] != period or official[1] != report['filed']
                or not official[2] or official[3] != 'NPORT-P'):
            raise ValueError(f'WEATHER_BREADTH_SEC_METADATA:{accession}')
        weights = report['holdings']
        if not weights or any(not re.fullmatch(r'[A-Z0-9][A-Z0-9.-]*', s)
                              or not math.isfinite(w) or w <= 0 for s,w in weights.items()):
            raise ValueError(f'WEATHER_BREADTH_HOLDINGS_INVALID:{period}')
        if any(weights.get(name) != weight for name,weight in info['largest']):
            raise ValueError(f'WEATHER_BREADTH_MIRROR_SUMMARY_MISMATCH:{period}')
        rosters.append(dict(as_of=period, filed=report['filed'], accepted=official[2],
            accession=accession, weights=weights, count=max(report['positions'], len(weights)),
            stock_weight=max(math.fsum(weights.values()), report['stock_pct'])))
    if len(rosters) != 28 or [r['filed'] for r in rosters] != sorted({r['filed'] for r in rosters}):
        raise ValueError('WEATHER_BREADTH_DISCLOSURE_SEQUENCE')
    return rosters, evidence


def seal_prices():
    """Extract only required historical equity rows and seal their provider payloads."""
    import duckdb

    rosters,_ = dated_rosters()
    names = sorted({s for r in rosters for s in r['weights']})
    markers = ','.join('?' for _ in names)
    query = f"""SELECT symbol, session, close, instrument_id, raw_ref FROM bars
        WHERE market='us_equity' AND source='alpaca' AND interval='1d'
        AND adjustment='split' AND quality='PASS' AND session BETWEEN ? AND ? AND symbol IN ({markers})
        ORDER BY symbol,session,instrument_id"""
    with duckdb.connect(str(CENTER/'catalog.duckdb'), read_only=True) as conn:
        rows = conn.execute(query, [FIRST_DAY, END, *names]).fetchall()
        identities = conn.execute(f"""SELECT symbol, instrument_id, metadata, raw_ref FROM assets
            WHERE market='us_equity' AND source='alpaca' AND symbol IN ({markers})
            ORDER BY symbol, instrument_id""", names).fetchall()
    history = defaultdict(dict)
    ambiguous, refs = set(), set()
    for symbol, day, close, instrument, raw in rows:
        if close is None or close <= 0 or not math.isfinite(close) or not instrument or not raw:
            raise ValueError(f'WEATHER_BREADTH_PRICE_INVALID:{symbol}:{day}')
        if day in history[symbol]:
            ambiguous.add((symbol,day))
        history[symbol][day] = [close,instrument]
        refs.add(raw)
    for symbol,day in ambiguous:
        del history[symbol][day]
    request_files = [DATA/'alpaca_original_symbols.json', DATA/'alpaca_tail.json']
    for request in request_files:
        if not request.is_file():
            continue
        payload = read(request)
        if payload.get('next_page_token'):
            raise ValueError('WEATHER_BREADTH_ALPACA_REQUEST_INCOMPLETE')
        for symbol, bars in payload['bars'].items():
            if symbol not in names:
                raise ValueError(f'WEATHER_BREADTH_ALPACA_REQUEST_SYMBOL:{symbol}')
            existing = history[symbol]
            last = max(existing, default='')
            identity = existing[last][1] if last else f'alpaca-sip-literal-{symbol}'
            if request.name == 'alpaca_original_symbols.json' and last:
                raise ValueError(f'WEATHER_BREADTH_HISTORICAL_SYMBOL_ALREADY_EXISTS:{symbol}')
            if request.name == 'alpaca_tail.json':
                overlap = [(item['t'][:10], float(item['c'])) for item in bars
                           if item['t'][:10] in existing]
                if len(overlap) < 2 or any(close != existing[day][0] for day,close in overlap):
                    raise ValueError(f'WEATHER_BREADTH_TAIL_CLOSE_UNIT_MISMATCH:{symbol}')
            for item in bars:
                day = item['t'][:10]
                if day <= last or not FIRST_DAY <= day <= END or day in existing:
                    continue
                close = float(item['c'])
                if not math.isfinite(close) or close <= 0:
                    raise ValueError(f'WEATHER_BREADTH_ALPACA_REQUEST_PRICE:{symbol}:{day}')
                existing[day] = [close, identity]
    paths = [(CENTER/r).resolve() for r in sorted(refs)]
    if any(not p.is_relative_to(CENTER/'raw/alpaca') for p in paths):
        raise ValueError('WEATHER_BREADTH_SOURCE_PATH')
    raw_hashes = {str(p): sha(p) for p in paths}
    raw_hashes.update({str(p): sha(p) for p in request_files if p.is_file()})
    payload = gzip.compress(canonical(history), mtime=0)
    if PRICE_FILE.exists() and PRICE_FILE.read_bytes() != payload:
        raise ValueError('WEATHER_BREADTH_PRICE_SEAL_ALREADY_EXISTS')
    if not PRICE_FILE.exists():
        atomic_write(PRICE_FILE, payload)
    metadata = canonical(dict(price_sha256=sha(PRICE_FILE), source_hashes=raw_hashes,
                              ambiguous_symbol_days=sorted(ambiguous)))
    if SEAL.exists() and SEAL.read_bytes() != metadata:
        raise ValueError('WEATHER_BREADTH_SOURCE_SEAL_ALREADY_EXISTS')
    if not SEAL.exists():
        atomic_write(SEAL, metadata)
    asset_map = defaultdict(list)
    identity_hashes = {}
    for symbol, instrument, text, source in identities:
        provider = json.loads(text)
        path = (CENTER/source).resolve()
        if (not path.is_relative_to(CENTER/'raw/alpaca') or provider['symbol'] != symbol
                or provider['id'] != instrument or not provider['name']):
            raise ValueError(f'WEATHER_BREADTH_LOCAL_IDENTITY:{symbol}')
        asset_map[symbol].append(dict(name=provider['name'], instrument_id=instrument,
                                      status=provider['status'], source=str(path)))
        if str(path) not in identity_hashes:
            identity_hashes[str(path)] = sha(path)
    identity_data = canonical(dict(assets=asset_map, source_hashes=identity_hashes))
    if IDENTITIES.exists() and IDENTITIES.read_bytes() != identity_data:
        raise ValueError('WEATHER_BREADTH_IDENTITY_SEAL_ALREADY_EXISTS')
    if not IDENTITIES.exists():
        atomic_write(IDENTITIES, identity_data)


def daily_value(book, history, previous, day):
    returns = {}
    for s in book['weights']:
        rows = history.get(s, {})
        old,new = rows.get(previous),rows.get(day)
        if old and new and old[1] == new[1]:
            returns[s] = new[0]/old[0]-1
    covered_weight = math.fsum(book['weights'][s] for s in returns)
    count_ratio = len(returns)/book['count']
    weight_ratio = covered_weight/book['stock_weight']
    coverage = dict(covered=len(returns), expected=book['count'], count=count_ratio,
                    weight=weight_ratio, missing=sorted(book['weights'].keys() - returns.keys()))
    if count_ratio < COUNT_FLOOR or weight_ratio < WEIGHT_FLOOR:
        return None, coverage
    equal = math.fsum(returns.values())/len(returns)
    weighted = math.fsum(x*book['weights'][s] for s,x in returns.items())/covered_weight
    return dict(up_fraction=sum(x>0 for x in returns.values())/len(returns),
                equal_minus_weighted=equal-weighted),coverage


def load_breadth(days):
    """Return eligible breadth rows, coverage audit and exact input hashes."""
    rosters, evidence = dated_rosters()
    source = read(SEAL)
    identities = read(IDENTITIES)
    evidence.update(source['source_hashes'])
    evidence.update(identities['source_hashes'])
    evidence.update({str(PRICE_FILE): source['price_sha256'], str(SEAL): sha(SEAL),
                     str(IDENTITIES): sha(IDENTITIES), str(Path(__file__)): sha(__file__)})
    verify_hashes(evidence)
    history = json.loads(gzip.decompress(PRICE_FILE.read_bytes()))
    days = sorted(set(days))
    first = min(days[0], FIRST_DAY)
    full = expected_sessions('us_equity', first, days[-1])
    previous = dict(zip(full[1:], full))
    filings = [r['filed'] for r in rosters]
    daily, coverage = {}, {}
    missing = Counter()
    for day in days:
        prior = previous.get(day)
        i = bisect_left(filings, prior)-1 if prior else -1
        if i < 0:
            missing['before_disclosure_or_previous_session'] += 1
            continue
        book = rosters[i]
        result, row = daily_value(book, history, prior, day)
        coverage[day] = {**row, 'as_of':book['as_of'], 'filed':book['filed']}
        if result is None:
            missing['coverage_floor'] += 1
            continue
        daily[day] = result
    names = sorted({s for r in rosters for s in r['weights']})
    audit = dict(holdings_source='TickerInside dated SEC N-PORT mirror. Original holdings XML access blocked by SEC',
        sec_series=SEC_SERIES, security_crosswalk='Secondary mirror ticker to literal SIP ticker. Independent '
        'Alpaca instrument IDs/names validate price identities where available; official security CUSIP mapping unresolved',
        missing_alpaca_identity=[s for s in names if s not in identities['assets']],
        historical_sip_literals=[s for s in names if any(r[1].startswith('alpaca-sip-literal-')
                                 for r in history.get(s, {}).values())],
        unverified_sec_security_crosswalk=[r['as_of'] for r in rosters],
        publication='First regular session after the SEC filing day; available by the start of each close-to-close return',
        weighting='Prior-close-known quarterly disclosed stock-only USD market-value weights, normalized on covered stocks',
        pricing='Retrospectively split-adjusted SIP closes; no dividend or missing ticker backfill',
        holdings=rosters, coverage=coverage, missing=dict(missing), floors=[COUNT_FLOOR, WEIGHT_FLOOR],
        requested_days=len(days), eligible_days=len(daily), earliest=min(daily, default=None),
        latest=max(daily, default=None), sec_acceptance_verified=len(rosters),
        mirror_top10_verified=len(rosters), sec_weight_vectors_verified=0)
    return daily,audit,evidence


def check_breadth():
    book = dict(weights={'A': 80., 'B': 20.}, stock_weight=100., count=2)
    history = {'A': {'x':[100., 'a'], 'y':[110., 'a']}, 'B': {'x':[100., 'b'], 'y':[90., 'b']}}
    result, coverage = daily_value(book, history, 'x', 'y')
    assert result['up_fraction'] == .5 and math.isclose(result['equal_minus_weighted'], -.06)
    assert coverage['count'] == coverage['weight'] == 1.
    history['B']['y'] = [90.,'different identity']
    assert daily_value(book, history, 'x', 'y')[0] is None


if __name__ == '__main__':
    check_breadth()
    seal_prices()
    rows, audit,_ = load_breadth(expected_sessions('us_equity', FIRST_DAY, END))
    print(len(rows),audit['earliest'],audit['latest'],audit['missing'], flush=True)
