"""Official monthly funding archives with checksum evidence and no price imputation."""
import csv
import datetime as dt
import hashlib
import io
import json
from pathlib import Path
import urllib.error
import urllib.request
import zipfile

from tools.data_center.storage import UTC,canonical,atomic_write
from .perp_funding import number,validate_events
from .perp_funding_inputs import describe,SYMBOLS,ROOT

IDENTITY=Path('H:/Quant/data/local/soxs_template/research/strong_baseline_inventory_20261102T075417_135839Z/public_metadata.json')


def parse_archive(body,checksum,symbol,month,start,end):
    filename=f'{symbol}-fundingRate-{month}.zip'
    tokens=checksum.decode('ascii').strip().split()
    if len(tokens)!=2 or tokens[1].lstrip('*')!=filename or hashlib.sha256(body).hexdigest()!=tokens[0]:
        raise ValueError('FUNDING_ARCHIVE_CHECKSUM_MISMATCH')
    with zipfile.ZipFile(io.BytesIO(body)) as archive:
        names=archive.namelist();expected=filename[:-4]+'.csv'
        if names!=[expected] or archive.getinfo(expected).file_size>10_000_000:raise ValueError('FUNDING_ARCHIVE_MEMBER_INVALID')
        reader=csv.DictReader(io.StringIO(archive.read(expected).decode('utf-8-sig')))
        if reader.fieldnames!=['calc_time','funding_interval_hours','last_funding_rate']:raise ValueError('FUNDING_ARCHIVE_SCHEMA')
        output=[];previous=-1;excluded=0
        for row in reader:
            stamp=int(row['calc_time']);interval=number(row['funding_interval_hours'])
            if stamp<=previous or interval<=0:raise ValueError('FUNDING_ARCHIVE_TIME_OR_INTERVAL')
            if dt.datetime.fromtimestamp(stamp/1000,UTC).strftime('%Y-%m')!=month:raise ValueError('FUNDING_ARCHIVE_MONTH_MISMATCH')
            previous=stamp
            if not start<=stamp<=end:excluded+=1;continue
            item=validate_events([dict(symbol=symbol,fundingTime=stamp,fundingRate=row['last_funding_rate'],markPrice=None)],symbol,start,end)[0]
            item['reported_interval_hours']=str(interval);output.append(item)
        return output,excluded


def months(first,last):
    y,m=first.year,first.month;output=[]
    while (y,m)<=(last.year,last.month):
        output.append(f'{y:04d}-{m:02d}');y,m=(y+1,1) if m==12 else (y,m+1)
    return output


def collect():
    now=dt.datetime.now(UTC);cutoff=dt.datetime(now.year,now.month,1,tzinfo=UTC)-dt.timedelta(milliseconds=1)
    end=int(cutoff.timestamp()*1000);folder=ROOT/('archives_'+now.strftime('%Y%m%dT%H%M%S_%fZ'));folder.mkdir(parents=True)
    sources={str(Path(__file__).with_name(n+'.py')):hashlib.sha256(Path(__file__).with_name(n+'.py').read_bytes()).hexdigest() for n in ('perp_funding','perp_funding_inputs','perp_funding_archives')}
    for path in sources:atomic_write(folder/'source_snapshot'/Path(path).name,Path(path).read_bytes())
    identity=json.loads(IDENTITY.read_bytes())
    for path,digest in identity['source_hashes'].items():
        if hashlib.sha256(Path(path).read_bytes()).hexdigest()!=digest:raise ValueError('FUNDING_ARCHIVE_IDENTITY_HASH')
    opener=urllib.request.build_opener(urllib.request.ProxyHandler({}));receipts=[]
    result=dict(version=1,source='BINANCE_OFFICIAL_MONTHLY_FUNDING_ARCHIVES',collected_utc=now.isoformat(),cutoff_utc=cutoff.isoformat(),
        identity_observed_utc=identity['observed_utc'],identity_source=str(IDENTITY),symbols={},requests=receipts,
        exchange_key_sent=False,private_account_read=False,orders_enabled=False,shared_store_modified=False,
        cost_model='BINANCE_LINEAR_PERP_FLOATING_REALIZED_FUNDING_NOT_ETF_BORROW')
    def get(symbol,month,checksum=False):
        name=f'{symbol}-fundingRate-{month}.zip'+('.CHECKSUM' if checksum else '')
        url=f'https://data.binance.vision/data/futures/um/monthly/fundingRate/{symbol}/{name}'
        with opener.open(urllib.request.Request(url,headers={'User-Agent':'QuantSaaS-public-funding-audit/1.0'},method='GET'),timeout=15) as response:
            body=response.read();status=response.status
        atomic_write(folder/'raw'/name,body);receipts.append(dict(url=url,status=status,path='raw/'+name,sha256=hashlib.sha256(body).hexdigest()))
        return body
    for symbol in SYMBOLS:
        matches=[x for x in identity['symbols'] if x['symbol']==symbol]
        if len(matches)!=1 or matches[0]['contractType']!='TRADIFI_PERPETUAL' or matches[0]['quoteAsset']!='USDT':raise ValueError('FUNDING_ARCHIVE_CONTRACT_IDENTITY')
        start=matches[0]['onboardDate'];events=[];missing=[];excluded=0
        wanted=months(dt.datetime.fromtimestamp(start/1000,UTC),cutoff)
        if len(wanted)>12:raise ValueError('FUNDING_ARCHIVE_BOUND_EXCEEDED')
        for month in wanted:
            try:
                checksum=get(symbol,month,True);body=get(symbol,month)
                rows,count=parse_archive(body,checksum,symbol,month,start,end);events.extend(rows);excluded+=count
                print('archive_checked '+symbol+' '+month+' events='+str(len(rows)),flush=True)
            except Exception as exc:
                missing.append(dict(month=month,error_type=type(exc).__name__,http_status=exc.code if isinstance(exc,urllib.error.HTTPError) else None))
        times=[e['funding_time'] for e in events]
        if times!=sorted(set(times)):raise ValueError('FUNDING_ARCHIVE_CROSS_MONTH_DUPLICATE')
        discrepancies=[];jitter=0
        for previous,row in zip(events,events[1:]):
            difference=row['funding_time']-previous['funding_time'];expected=number(row['reported_interval_hours'])*3600000
            deviation=abs(number(difference)-expected)
            if deviation>60000:discrepancies.append(dict(previous=previous['funding_time'],current=row['funding_time'],observed_ms=difference,reported_ms=str(expected)))
            elif deviation:jitter+=1
        summary=describe(events)
        summary['status']='REQUESTED_ARCHIVES_CHECKED' if not missing and events else 'PARTIAL_ARCHIVE_WINDOW'
        summary.update(requested_months=wanted,missing_archives=missing,excluded_outside_onboard_cutoff=excluded,
            reported_intervals_hours=sorted({e['reported_interval_hours'] for e in events}),interval_discrepancies_over_60s=discrepancies,
            preserved_timestamp_jitter_count=jitter,settlement_mark_source='NOT_PROVIDED_IN_ARCHIVE',
            real_quantity_funding_replay_ready=False,identity=matches[0])
        result['symbols'][symbol]=summary;atomic_write(folder/(symbol+'_events.json'),canonical(events))
    result['status']='OBSERVED_ARCHIVES_COLLECTED' if all(x['status']=='REQUESTED_ARCHIVES_CHECKED' for x in result['symbols'].values()) else 'PARTIAL'
    for path,h in sources.items():
        if hashlib.sha256(Path(path).read_bytes()).hexdigest()!=h:raise ValueError('FUNDING_ADAPTER_SOURCE_CHANGED')
    result['source_hashes']=sources
    result['content_sha256']=hashlib.sha256(canonical(result)).hexdigest();atomic_write(folder/'manifest.json',canonical(result))
    atomic_write(ROOT/'latest_archives.json',canonical(dict(manifest=str(folder/'manifest.json'),status=result['status'])))
    print('ARCHIVE_FUNDING_RESULT '+str(folder/'manifest.json')+' '+result['status'],flush=True)
    return result


if __name__=='__main__':
    result=collect();raise SystemExit(0 if result['status']=='OBSERVED_ARCHIVES_COLLECTED' else 2)
