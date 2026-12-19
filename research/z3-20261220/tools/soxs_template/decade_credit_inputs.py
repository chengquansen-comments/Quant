"""Verified archived FRED HY observations, with current official rows taking precedence."""
import csv
import datetime as dt
from decimal import Decimal
import gzip
import hashlib
import io
import json
from pathlib import Path

from .decade_inputs import load_inputs, MACRO_START, END

MODE = 'PUBLIC_ARCHIVE_PLUS_OFFICIAL_RELEASE_LAG_PROXY_NOT_PIT'
SOURCES = {
    'wayback': dict(sha256='0fb5e6c945abb4a9913eb1e75946fd7fa5d88bad33e1be2025545119177cf8a4',
        decoded_sha256='d8506703bd3464bfdad7c56d3b4383ddb542c6897df5cceea7ae6331b0b43b49',
        url='https://web.archive.org/web/20251104204105id_/https://fred.stlouisfed.org/graph/fredgraph.csv?id=BAMLH0A0HYM2'),
    'maauro': dict(sha256='98c4ee48d97653d52835850e321b8a79d555c49dc9645736ace2a3df3ee998ea',
        url='https://raw.githubusercontent.com/maaurocp/Trading_Protocol/bf64e83fa4c2a6e72c37d3883476dc81bd9d2e31/data/raw/fred_BAMLH0A0HYM2.csv'),
    'chatterjee': dict(sha256='e53ec864cbd148e14313ad290d93b7a3ac727a40700fec7f7fdc76e453b8ab29',
        url='https://raw.githubusercontent.com/chatterjee-aryan/macro_regime_modeling/4e6529620a0a73d8288f4f70af74c2bd8d275352/data/BAMLH0A0HYM2.csv')}


def parse_csv(body):
    reader = csv.DictReader(io.StringIO(body.decode('utf-8-sig')))
    if reader.fieldnames not in (['date','BAMLH0A0HYM2'], ['observation_date','BAMLH0A0HYM2']):
        raise ValueError('ARCHIVE_CREDIT_SCHEMA')
    result = {}
    previous = ''
    for row in reader:
        day = row[reader.fieldnames[0]]
        if dt.date.fromisoformat(day).isoformat() != day or day <= previous:
            raise ValueError('ARCHIVE_CREDIT_DUPLICATE_OR_UNSORTED_DATE')
        value = row['BAMLH0A0HYM2']
        number = None if value in ('', '.') else Decimal(value)
        if number is not None and not number.is_finite():
            raise ValueError('ARCHIVE_CREDIT_NONFINITE_VALUE')
        result[day] = number
        previous = day
    if not result:
        raise ValueError('ARCHIVE_CREDIT_EMPTY')
    return result


def compare(left, right, start, end, require_same_dates=False):
    a = {d:v for d,v in left.items() if start <= d <= end}
    b = {d:v for d,v in right.items() if start <= d <= end}
    common = sorted(set(a)&set(b))
    differences = [d for d in common if a[d] != b[d]]
    if not common or differences or (require_same_dates and set(a) != set(b)):
        raise ValueError('ARCHIVE_CREDIT_CROSSCHECK_FAILED')
    return dict(start=start, end=end, common_dates=len(common),
        common_valid=sum(a[d] is not None for d in common), value_or_missingness_differences=0,
        left_only_dates=sorted(set(a)-set(b)), right_only_dates=sorted(set(b)-set(a)))


def merge(archive, official, start=MACRO_START, end=END):
    if not official:
        raise ValueError('OFFICIAL_CREDIT_EMPTY')
    cutoff = min(official)
    # A missing current observation remains missing; old archives only extend the leading history.
    merged = {d:v for d,v in archive.items() if start <= d < cutoff and d <= end}
    merged.update({d:v for d,v in official.items() if start <= d <= end})
    left, right = dt.date.fromisoformat(start), dt.date.fromisoformat(end)
    gaps = [(left+dt.timedelta(days=i)).isoformat() for i in range((right-left).days+1)
            if (left+dt.timedelta(days=i)).weekday()<5
            and (left+dt.timedelta(days=i)).isoformat() not in merged]
    if gaps:
        raise ValueError('CREDIT_UNREPRESENTED_WEEKDAY:'+gaps[0])
    values = [dict(date=d, value=float(v)) for d,v in sorted(merged.items()) if v is not None]
    missing = [d for d,v in sorted(merged.items()) if v is None]
    item = dict(rows=values, count=len(values), first=values[0]['date'], last=values[-1]['date'],
        missing_value_dates=missing, historical_pit=False, published_at=None, visibility=MODE)
    audit = dict(mode=MODE, archive_before=cutoff, archive_dates=sum(start<=d<cutoff for d in archive),
        archive_valid=sum(start<=d<cutoff and v is not None for d,v in archive.items()),
        official_dates=sum(start<=d<=end for d in official),
        official_valid=sum(start<=d<=end and v is not None for d,v in official.items()),
        unrepresented_weekdays=gaps, missing_value_dates=missing,
        merge_rule='Archive only before first official observation; current values and declared missingness take precedence; no fill',
        historical_pit=False, independent_measurements=False,
        provenance_limit='Original FRED CSV via public capture and two public mirrors agree; no historical first-publication or revision proof')
    return item, audit


def load_credit(manifest_path, archive_folder):
    manifest_path, folder = Path(manifest_path).resolve(), Path(archive_folder).resolve()
    manifest, _ = load_inputs(manifest_path)
    frozen = {str(manifest_path):hashlib.sha256(manifest_path.read_bytes()).hexdigest()}
    archives = {}
    for name, source in SOURCES.items():
        path = folder/'raw'/(source['sha256']+'.blob')
        body = path.read_bytes()
        if hashlib.sha256(body).hexdigest() != source['sha256']:
            raise ValueError('ARCHIVE_CREDIT_RAW_HASH_MISMATCH')
        frozen[str(path)] = source['sha256']
        decoded = gzip.decompress(body) if body[:2] == b'\x1f\x8b' else body
        if hashlib.sha256(decoded).hexdigest() != source.get('decoded_sha256',source['sha256']):
            raise ValueError('ARCHIVE_CREDIT_DECODED_HASH_MISMATCH')
        archives[name] = parse_csv(decoded)
    for filename in ('archive_metadata.json','cross_validation.json'):
        path = folder/filename
        body = path.read_bytes()
        json.loads(body)
        frozen[str(path)] = hashlib.sha256(body).hexdigest()
    request = next(r for r in manifest['requests'] if r['kind'] == 'macro_BAMLH0A0HYM2')
    path = manifest_path.parent/request['path']
    body = path.read_bytes()
    if hashlib.sha256(body).hexdigest() != request['sha256']:
        raise ValueError('OFFICIAL_CREDIT_RAW_HASH_MISMATCH')
    frozen[str(path)] = request['sha256']
    observations = json.loads(body)['observations']
    official = {r['date']:None if r['value'] == '.' else Decimal(r['value']) for r in observations}
    first = min(official)
    before = (dt.date.fromisoformat(first)-dt.timedelta(days=1)).isoformat()
    checks = {name:compare(archives['wayback'], rows, MACRO_START, before, True)
              for name,rows in archives.items() if name != 'wayback'}
    checks['official'] = compare(archives['wayback'], official, first, END)
    for name,rows in archives.items():
        if name != 'wayback':
            checks[name+'_official'] = compare(rows,official,first,END)
    item, audit = merge(archives['wayback'], official)
    audit.update(sources=SOURCES, crosschecks=checks, frozen_input_hashes=frozen,
        source_folder=str(folder), official_manifest=str(manifest_path),
        combined_values_sha256=hashlib.sha256(json.dumps(item['rows'],sort_keys=True,separators=(',',':')).encode()).hexdigest())
    return item, audit
