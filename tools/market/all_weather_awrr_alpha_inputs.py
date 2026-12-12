"""016-021 source audit and a fixed historical cohort with explicit missing endpoints."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
import csv
import gzip
import hashlib
from http.client import HTTPException
import json
import time
import urllib.error
import urllib.parse
import urllib.request

import numpy as np
import pandas as pd

from tools.market.all_weather_awrr_batch import OUT as PREV, ROOT, adjusted
from tools.market.all_weather_stage1r import sha, js

OUT=PREV.parent/'016_021'
ARCHIVE=ROOT/'data/local/market_research/aw_rr_016_021/inputs'
FACTORS=['QUAL','IWF','IWD','MTUM','USMV']
ANCHOR='2015-12-31'


def cohort():
    original=ARCHIVE/'sp500.csv'
    source=json.loads((ARCHIVE/'sp500.source.json').read_text())
    assert sha(original)==source['sha256']
    with original.open() as f:
        selected=max((row for row in csv.DictReader(f) if row['date']<=ANCHOR),key=lambda row:row['date'])
    names=selected['tickers'].split(',')
    assert selected['date']==ANCHOR and len(set(names))==len(names)==502
    return names


def download(symbol):
    archive=ARCHIVE/'cohort'
    receipt=archive/(symbol+'.json')
    if receipt.exists():return
    name=urllib.parse.quote(symbol.replace('.','-'))
    url=f'https://query1.finance.yahoo.com/v8/finance/chart/{name}?period1=1388534400&period2=1796083200&interval=1d&events=div%2Csplits'
    record=dict(symbol=symbol,url=url,utc=datetime.now(timezone.utc).isoformat())
    for attempt in range(2):
        try:
            with urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'Mozilla/5.0'}),timeout=18) as response:
                raw=response.read()
            item=json.loads(raw)['chart']['result'][0]
            assert item['meta']['symbol']==symbol.replace('.','-')
            (archive/(symbol+'.json.gz')).write_bytes(gzip.compress(raw,compresslevel=3,mtime=0))
            record.update(sha256=hashlib.sha256(raw).hexdigest(),status='available')
            break
        except urllib.error.HTTPError as e:
            if e.code==429:
                raise RuntimeError('Source limit reached, stop fetching') from e
            record['status']=f'HTTP_{e.code}'
            if e.code<500:break
        except (ValueError,IndexError,TypeError,AssertionError,KeyError,OSError,HTTPException) as e:
            record['status']=type(e).__name__
        time.sleep(1.)
    js(receipt,record)


def fetch():
    (ARCHIVE/'cohort').mkdir(parents=True,exist_ok=True)
    names=cohort()
    with ThreadPoolExecutor(5) as pool:
        for start in range(0,len(names),10):
            batch=names[start:start+10]
            list(pool.map(download,batch))
            if start%50==0:print('Cohort receipts',start+len(batch),flush=True)


def prepare():
    OUT.mkdir(exist_ok=True)
    manifest=json.loads((PREV/'manifest.sha256.json').read_text('utf8'))
    for name in ('panel.csv.gz','base_targets.csv','inputs.json'):
        p=PREV/name
        assert sha(p)==manifest['inputs'][p.relative_to(ROOT).as_posix()]
    old=pd.read_csv(PREV/'panel.csv.gz',float_precision='round_trip')
    days=old.loc[old.date.ge('2014-01-01'),'date'].tolist()
    frame=pd.DataFrame(index=days)
    sources=[]
    events=[]
    for symbol in FACTORS:
        info=json.loads((ARCHIVE/(symbol+'.source.json')).read_text())
        bars,splits=adjusted(ARCHIVE/(symbol+'.json.gz'),symbol,info['sha256'])
        bars=bars.loc[days]
        assert bars.index.is_unique and np.isfinite(bars.to_numpy()).all()
        assert bars.open.min()>0 and bars.close.min()>0 and bars.volume.min()>0
        for key in bars:frame[key+'_'+symbol]=bars[key]
        movement=bars.close.pct_change()
        gap=bars.open/bars.close.shift()-1.
        for day in bars.index[(movement.abs()>.2)|(gap.abs()>.2)]:
            events.append(dict(symbol=symbol,date=day,change=movement[day],gap=gap[day],kind='jump'))
        for s in splits.values():
            day=pd.to_datetime(s['date'],unit='s',utc=True).tz_convert('America/New_York').strftime('%Y-%m-%d')
            if day in days:events.append(dict(symbol=symbol,date=day,kind=s['splitRatio'],change=movement[day],gap=gap[day]))
        raw=json.loads(gzip.decompress((ARCHIVE/(symbol+'.json.gz')).read_bytes()))['chart']['result'][0]
        sources.append(dict(**info,first=days[0],last=days[-1],sessions=len(bars),max_abs_return=movement.abs().max(),
             max_abs_gap=gap.abs().max(),zero_volume=int(bars.volume.eq(0).sum()),splits=len(splits),
             dividends=len(raw.get('events',{}).get('dividends',{}))))
    frame.index.name='date'
    frame.to_csv(OUT/'factor_prices.csv.gz',compression={'method':'gzip','mtime':0})
    pd.DataFrame(sources).to_csv(OUT/'factor_sources.csv',index=False)
    pd.DataFrame(events,columns=['symbol','date','change','gap','kind']).to_csv(OUT/'price_actions.csv',index=False)
    pd.DataFrame(dict(as_of=ANCHOR,symbol=cohort())).to_csv(OUT/'cohort.csv',index=False)
    refs={k:json.loads((ARCHIVE/(k+'.source.json')).read_text()) for k in ('sp500','pit.parquet','annual.parquet')}
    for key in ('pit.parquet','annual.parquet'):assert sha(ARCHIVE/key)==refs[key]['sha256']
    contract=dict(registered='AW-RR-LOOP-016-021',upstream='4962c8ff160005fa4a1b1bb90e800d6d206f32d7',
        first_signal=ANCHOR,first_open='2016-01-04',end='2026-11-30',warmup=days.index(ANCHOR),
        dates=len(days)-days.index(ANCHOR)-1,seen=True,cohort_sources=refs,
        data_gaps=['No complete effective-date and permanent-ID history for the 502-symbol snapshot.',
          'SEC company facts, submissions and quarterly archive requests returned HTTP 403.',
          'Annual parquet lacks filing dates and prior-year versions; PIT sample lacks a verifiable security map.',
          'Historical fund sector holdings and duration/credit decomposition absent.'],
        files={p.relative_to(ROOT).as_posix():sha(p) for p in
           [OUT.parent/'016_021_plan.md',OUT/'versions.csv',OUT/'data_protocol.md',OUT/'cohort.csv',OUT/'factor_prices.csv.gz',
            OUT/'factor_sources.csv',OUT/'price_actions.csv',PREV/'panel.csv.gz',PREV/'base_targets.csv',PREV/'inputs.json']})
    assert contract['warmup']>=252
    js(OUT/'input_receipt.json',contract)


def stock_audit():
    """Keep all original cohort symbols. Report paired price coverage, never fill exits."""
    panel=pd.read_csv(PREV/'panel.csv.gz')
    dates=pd.Index(panel.date[panel.date>='2014-01-01'])
    q=dates.str.slice(0,7)
    ends=[i for i in range(252,len(dates)-1) if dates[i]>=ANCHOR and q[i]!=q[i+1]
          and dates[i][5:7] in ('03','06','09','12')]
    source=ARCHIVE/'cohort'
    receipts=[]
    diagnostics=[]
    for ticker in cohort():
        receipt=json.loads((source/(ticker+'.json')).read_text())
        receipts.append(receipt)
        if receipt['status']!='available':continue
        try:
            bars,_=adjusted(source/(ticker+'.json.gz'),ticker,receipt['sha256'])
        except (AssertionError,ValueError,KeyError,TypeError):
            receipt['status']='identity_or_bar_invalid'
            continue
        prices=bars.reindex(dates)
        valid=prices[['open','close','volume']].gt(0).all(axis=1).to_numpy()
        c=prices.close.to_numpy()
        receipt.update(first=bars.index[0],last=bars.index[-1],valid_sessions=int(valid.sum()),
                       missing_or_zero=int((~valid).sum()))
        for t,end in zip(ends,ends[1:]):
            if not valid[t-252:t+1].all():continue
            returns=c[t-125:t+1]/c[t-126:t]-1.
            outcome=c[end]/c[t]-1. if valid[t:end+1].all() else np.nan
            diagnostics.append(dict(symbol=ticker,signal=dates[t],mature=dates[end],
                    momentum=c[t-21]/c[t-252]-1.,low_risk=-np.sqrt(np.minimum(returns,0.)@np.minimum(returns,0.)/126),
                    next_q_return=outcome))
    df=pd.DataFrame(diagnostics)
    stats=[]
    for t,g in df.groupby('signal'):
        usable=g.dropna(subset=['next_q_return'])
        stats.append(dict(signal=t,mature=g.mature.iloc[0],universe=len(receipts),price_ready=len(g),
               known_future_prices=len(usable),unknown_endpoint_or_gap=len(g)-len(usable),
               no_price_signal=len(receipts)-len(g),verified_quality=0,verified_growth=0,verified_value=0,
               momentum_price_rank_ic=usable.momentum.rank().corr(usable.next_q_return.rank()),
               low_risk_price_rank_ic=usable.low_risk.rank().corr(usable.next_q_return.rank()),eligible_all_five=0))
    pd.DataFrame(receipts).to_csv(OUT/'stock_receipts.csv',index=False)
    pd.DataFrame(stats).to_csv(OUT/'stock_coverage.csv',index=False)
    df.to_csv(OUT/'stock_price_diagnostic.csv.gz',index=False,compression={'method':'gzip','mtime':0})
    js(OUT/'stock_audit.json',dict(snapshot=ANCHOR,rows=len(receipts),status='BLOCKED',
       raw_status=pd.DataFrame(receipts).status.value_counts().to_dict(),quarter_pairs=len(stats),
       full_membership_verified=False,permanent_identifier_map=False,all_exit_proceeds_verified=False,
       minimum_stocks=50,minimum_selected=10,qualified=0,price_only='Conditional on observed ticker and price coverage. No investable return.'))


if __name__=='__main__':fetch()
