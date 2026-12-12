"""AW-RR 010–015: frozen inputs, signals and cash-funded order replay."""
from dataclasses import dataclass
import gzip
import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd

from tools.market import all_weather_awrr_skip_support as base
from tools.market.all_weather_rr2c import save
from tools.market.all_weather_stage1r import js,sha
from tools.market.all_weather_v21 import engine


OUT=base.OUT.parent/'010_015'
PLAN='fd22b74993a790f6496ab5790247f98cfe0e572e'
PLAN_HASH='05e45fb916ae1920256428d15884c26410c5fd0ca5fc0500f3240ae64e6211ec'
ROOT=base.dr.ROOT
SECTORS=sorted('XLK XLY XLP XLV XLU XLE XLB XLF XLI'.split())
EXTRA=['VTV','RSP',*SECTORS,'HYG','LQD','EFA','EEM']
MANAGED=['DBMF','KMLM']
SYMS=[*base.FULL[:-1],*EXTRA,*MANAGED]
INDEX={s:i for i,s in enumerate(SYMS)}
STOCK=[INDEX[s] for s in ['SPY','QQQ','VTV','RSP',*SECTORS,'EFA','EEM']]
GROUPS=[(STOCK,.65),([1,2],.65),([3],.30),([4],.30)]
SLOTS=['SPY','EFA','EEM','IEF','GLD','DBC']
PRIMARY=['STYLE','CREDIT','TREND','GLOBAL','BLEND','JOINT']
FULL_RUNS=['B','STYLE','EQUAL','CREDIT','TREND','PASSIVE','GLOBAL','BLEND','JOINT',
           'NO-STYLE','NO-CREDIT','NO-TREND','NO-GLOBAL']
SHORT=['SHORT-B','SHORT-CASH','MF']
MODES=base.dr.MODES
COSTS=[(10,'regular'),(20,'regular'),(5,'regular'),(10,MODES[1]),(10,MODES[2])]


@dataclass
class Data:
    dates: list
    opens: np.ndarray
    closes: np.ndarray
    volume: np.ndarray
    guard: np.ndarray
    start: int
    short: int
    book: dict


def adjusted(path,symbol,digest):
    raw=gzip.decompress(path.read_bytes())
    assert hashlib.sha256(raw).hexdigest()==digest,symbol
    item=json.loads(raw)['chart']['result'][0]
    assert item['meta']['symbol']==symbol and item['meta']['currency']=='USD'
    dates=pd.to_datetime(item['timestamp'],unit='s',utc=True).tz_convert('America/New_York').strftime('%Y-%m-%d')
    quote=pd.DataFrame(item['indicators']['quote'][0],index=dates)
    assert quote.index.is_unique and quote.index.is_monotonic_increasing
    quote['adj']=item['indicators']['adjclose'][0]['adjclose']
    quote['open']=quote.open*quote.adj/quote.close
    quote['close']=quote.adj
    return quote[['open','close','volume']],item.get('events',{}).get('splits',{})


def archives():
    import duckdb
    m,guard,book,_,_=base.load_inputs()
    market=ROOT/'data/local/ai_all_weather/market'
    source=ROOT/'data/local/market_research/aw_rr_010_015/inputs'
    manifest=json.loads((market/'market_manifest.json').read_text('utf8'))
    assert sha(market/'prices.csv')==manifest['csv_sha256']
    prices=pd.read_csv(market/'prices.csv',float_precision='round_trip')
    assert len(m.dates)==4908 and len(book)==223
    panel=pd.DataFrame(dict(date=m.dates,guard=guard,open_BIL=m.bill_open,close_BIL=m.bill_close))
    for j,k in enumerate(base.FULL[:-1]):
        panel['open_'+k]=m.opens[:,j]
        panel['close_'+k]=m.closes[:,j]
    receipts,actions=[],[]
    for symbol in EXTRA+MANAGED:
        if symbol in EXTRA:
            receipt=source/(symbol+'.source.json')
            info=json.loads(receipt.read_text('utf8'))
            frame,splits=adjusted(source/(symbol+'.json.gz'),symbol,info['sha256'])
            assert len(frame)==info['observations'] and frame.index[0]==info['first'] and frame.index[-1]==info['last']
            days=m.dates
            url,download,digest=info['source'],info['fetched_at'],info['sha256']
            receipt_hash=sha(receipt)
        else:
            info=manifest['series'][symbol]
            url,download,digest=info['source_url'],info['fetched_at_utc'],info['raw_sha256']
            raw,splits=adjusted(ROOT/info['raw_path'],symbol,digest)
            frame=prices[prices.symbol==symbol].set_index('date')[['open','close','volume']]
            days=m.dates[m.dates.index('2022-01-31'):]
            np.testing.assert_allclose(raw.loc[days],frame.loc[days],rtol=1e-11,atol=1e-9)
            receipt_hash=sha(market/'market_manifest.json')
        assert frame.index.is_unique
        data=frame.loc[days]
        assert np.isfinite(data.to_numpy()).all() and data[['open','close']].min().min()>0
        assert data.volume.min()>=0
        for key in data:
            panel[key+'_'+symbol]=data[key].reindex(m.dates).to_numpy()
        change=data.close.pct_change()
        overnight=data.open/data.close.shift()-1
        for date in data.index[(change.abs()>.20)|(overnight.abs()>.20)|(data.volume==0)]:
            actions.append(dict(symbol=symbol,date=date,kind='price_or_volume',change=change[date],gap=overnight[date],
                                volume=data.at[date,'volume']))
        for action in splits.values():
            day=pd.to_datetime(action['date'],unit='s',utc=True).tz_convert('America/New_York').strftime('%Y-%m-%d')
            if day in data.index:
                actions.append(dict(symbol=symbol,date=day,kind='split',split_ratio=action['splitRatio'],
                                    change=change[day],gap=overnight[day]))
        receipts.append(dict(symbol=symbol,url=url,fetched_utc=download,raw_uncompressed_sha256=digest,
             receipt_sha256=receipt_hash,first=days[0],last=days[-1],sessions=len(data),missing=0,duplicates=0,
             zero_volume=(data.volume==0).sum(),splits_in_archive=len(splits),max_abs_change=change.abs().max(),
             max_abs_open_gap=overnight.abs().max()))
    save(OUT/'sources.csv',pd.DataFrame(receipts))
    save(OUT/'corporate_actions.csv',pd.DataFrame(actions))
    # Keep sufficient digits for exact recovery of pre-existing targets and transaction prices.
    panel.to_csv(OUT/'panel.csv.gz',index=False,compression={'method':'gzip','mtime':0})
    pd.DataFrame([dict(date=m.dates[t],**dict(zip(base.FULL[:-1],w))) for t,w in book.items()]).to_csv(
        OUT/'base_targets.csv',index=False)
    inputs={}
    for n in ('fixed-scale/paths/S95-RB40.csv.gz','fixed-scale/paths/S95-RB40-orders.csv.gz',
              'fixed-scale/paths/S95-RB40-targets.csv','paths/RB40-targets.csv','fixed-scale/scale_audit.csv',
              'paths/A0.csv.gz','paths/SPY.csv.gz','comparison.csv'):
        inputs[n]=sha(base.verified(n))
    js(OUT/'inputs.json',dict(plan=PLAN,plan_digest=PLAN_HASH,versions_sha256=sha(OUT/'versions.csv'),
        source=base.FROZEN,baseline_files=inputs,market_csv=manifest['csv_sha256'],panel=sha(OUT/'panel.csv.gz'),
        targets=sha(OUT/'base_targets.csv'),assets=SYMS+['BIL'],warmup=m.start,
        independence='Seen history. No post-freeze sealed observations or matured labels.',independent_months=0))
    # Audit only. No numerical macro data enter the panel or any trading rule.
    audit=duckdb.sql("""SELECT series,visibility,count(*) AS rows_in_archive,
        count(DISTINCT observation_time) AS distinct_dates,
        min(observation_time) AS first_observation,max(observation_time) AS last_observation,
        count(published_at) AS publication_time_rows,min(collected_at) AS first_collected,
        max(collected_at) AS last_collected FROM read_parquet(
        'data/local/data_center/normalized/observations/*.parquet',union_by_name=true)
        WHERE series IN ('NFCI','BAMLH0A0HYM2','HH2027__BAMLH0A0HYM2') GROUP BY ALL ORDER BY series""").df()
    for key in ('first_observation','last_observation','first_collected','last_collected'):
        audit[key]=pd.to_datetime(audit[key],unit='ms',utc=True).astype(str)
    save(OUT/'macro_visibility.csv',audit.assign(trading_input=False))


def load():
    receipt=json.loads((OUT/'inputs.json').read_text('utf8'))
    assert sha(OUT.parent/'010_015_plan.md')==PLAN_HASH
    assert sha(OUT/'versions.csv')==receipt['versions_sha256']
    assert sha(OUT/'panel.csv.gz')==receipt['panel'] and sha(OUT/'base_targets.csv')==receipt['targets']
    frame=pd.read_csv(OUT/'panel.csv.gz',float_precision='round_trip')
    dates=frame.date.tolist()
    short=dates.index('2022-02-01')
    assert dates[short-1]=='2022-01-31' and dates[254]=='2008-06-02' and len(dates)==4908
    book=pd.read_csv(OUT/'base_targets.csv',float_precision='round_trip').set_index('date')
    targets={dates.index(day):np.r_[w,np.zeros(len(SYMS)-6)] for day,w in zip(book.index,book.to_numpy()) if day<dates[-1]}
    assert len(targets)==222 and min(targets)==253
    def prices(key):
        return frame[[key+'_'+k for k in SYMS+['BIL']]].to_numpy()
    return Data(dates,prices('open'),prices('close'),frame[['volume_'+k for k in EXTRA+MANAGED]].to_numpy(),
                frame.guard.to_numpy(),254,short,targets)


def credit_score(data,window):
    rows=[]
    level=run=0
    for t in data.book:
        changes=np.log(data.closes[t,:-3]/data.closes[t-window,:-3])
        scores=[changes[INDEX[a]]-changes[INDEX[b]] for a,b in [('RSP','SPY'),('HYG','LQD'),('LQD','IEF')]]
        assert np.isfinite(scores).all()
        count=sum(v<0 for v in scores)
        run=run+1 if count>=2 else 0
        if count<=1:
            level=max(0,level-1)
        elif run>=2 and count==3:
            level=2
        else:
            level=max(level,1)
        rows.append(dict(date=data.dates[t],open=data.dates[t+1] if t+1<len(data.dates) else '',RSP_SPY=scores[0],HYG_LQD=scores[1],
                    LQD_IEF=scores[2],score=count,pressure_run=run,level=level,retain=(1.,.95,.85)[level]))
    return pd.DataFrame(rows)


def support(data,trend):
    counts=[]
    def sides(x,signal,lookback,flag):
        side=np.asarray(flag,dtype=bool)
        starts=np.r_[True,side[1:]!=side[:-1]]
        for value in (False,True):
            days=x.date[starts & (side==value)]
            n=[int((days<'2016').sum()),int(((days>='2016')&(days<'2021')).sum()),int((days>='2021').sum())]
            counts.append(dict(signal=signal,window=lookback,side=value,months=int((side==value).sum()),
                               runs=len(days),early=n[0],middle=n[1],late=n[2],
                               supported=len(days)>=8 and np.count_nonzero(n)>=2))
    for window in (42,63,84):
        f=credit_score(data,window)
        for k in ('RSP_SPY','HYG_LQD','LQD_IEF'):
            sides(f,k,window,f[k]<0)
        sides(f,'pressure',window,f.score>=2)
        sides(f,'all_three',window,f.score==3)
        if window==63:primary=f
    for k in SLOTS:sides(trend,k,252,trend[k]>0.)
    table=pd.DataFrame(counts)
    save(OUT/'support.csv',table)
    save(OUT/'credit_signal.csv',primary)
    levels=primary.level.to_numpy()
    starts=np.flatnonzero((levels>0)&(np.r_[0,levels[:-1]]==0))
    stops=np.flatnonzero((levels==0)&(np.r_[0,levels[:-1]]>0))
    episodes=[]
    for i,start in enumerate(starts):
        end=stops[i] if i<len(stops) else len(levels)
        episodes.append(dict(entry=primary.open.iloc[start],exit=primary.open.iloc[end] if end<len(levels) else '',
             deep=bool(levels[start:end].max()==2),months=end-start,complete=end<len(levels)))
    save(OUT/'credit_events.csv',pd.DataFrame(episodes))
    check=table[(table.window==63)&table.side].set_index('signal')
    assert list(check.loc['pressure',['months','runs']])==[99,34]
    assert list(check.loc['all_three',['months','runs']])==[34,18]
    assert len(stops)==30 and sum(q['deep'] and q['complete'] for q in episodes)==12
    assert table[table.window==63].supported.all()
    return primary


def cap(w):
    result=w.copy()
    for ix,limit in GROUPS:
        if result[ix].sum()>limit:
            result[ix]*=limit/result[ix].sum()
    assert result.min()>=0. and result.sum()<=1.+1e-10
    return result


def allocation(data,t,parent,retain):
    c=data.closes
    momentum={k:c[t-21,INDEX[k]]/c[t-126,INDEX[k]]-1 for k in SECTORS}
    leaders=sorted(SECTORS,key=lambda k:(-momentum[k],k))[:3]
    equity=parent[STOCK].sum()
    def style(names):
        w=parent.copy()
        w[STOCK]*=.5
        for k in ('RSP','VTV'):w[INDEX[k]]+=equity/8
        for k in names:w[INDEX[k]]+=equity*.25/len(names)
        return w
    def abroad(w):
        v=w.copy()
        v[STOCK]*=2/3
        for k in ('EFA','EEM'):v[INDEX[k]]+=w[STOCK].sum()/6
        return v
    trend=np.zeros_like(parent)
    passive=np.zeros_like(parent)
    excess={}
    for k in SLOTS:
        j=INDEX[k]
        excess[k]=np.log(c[t,j]/c[t-252,j])-np.log(c[t,-1]/c[t-252,-1])
        passive[j]=1/6
        trend[j]=float(excess[k]>0)/6
    styled=style(leaders)
    global_base=abroad(parent)
    global_style=abroad(styled)
    joint=.8*global_style+.2*trend
    targets={'B':parent,'STYLE':styled,'EQUAL':style(SECTORS),'CREDIT':parent*retain,
          'TREND':.8*parent+.2*trend,'PASSIVE':.8*parent+.2*passive,'GLOBAL':global_base,
          'BLEND':.8*global_base+.2*trend,'JOINT':joint*retain,
          'NO-STYLE':(.8*global_base+.2*trend)*retain,'NO-CREDIT':joint,
          'NO-TREND':global_style*retain,'NO-GLOBAL':(.8*styled+.2*trend)*retain}
    if t>=data.short-1:
        mf=parent*.8
        mf[-2:]=.10
        targets.update({'SHORT-B':parent,'SHORT-CASH':parent*.8,'MF':mf})
    return targets,dict(date=data.dates[t],leaders='|'.join(leaders),**momentum),dict(date=data.dates[t],**excess)


def build(data):
    books={k:{} for k in FULL_RUNS+SHORT}
    rows,styles,trends=[],[],[]
    credit=credit_score(data,63)
    for i,(t,w) in enumerate(data.book.items()):
        goals,style,trend=allocation(data,t,w,credit.retain.iloc[i])
        styles.append(style)
        trends.append(trend)
        for key,v in goals.items():
            pre=cap(v)
            books[key][t]=pre
            after=pre.copy()
            if data.guard[t]:after[4]*=.5
            rows.append(dict(route=key,date=data.dates[t],trade=data.dates[t+1],guard=data.guard[t],
                    cap_released=v.sum()-pre.sum(),pre_DBC=pre[4],BIL=1.-after.sum(),**dict(zip(SYMS,after))))
    trends=pd.DataFrame(trends)
    save(OUT/'industry_signal.csv',pd.DataFrame(styles))
    save(OUT/'trend_signal.csv',trends)
    save(OUT/'monthly_targets.csv',pd.DataFrame(rows))
    support(data,trends)
    return books


def main():
    import argparse
    parser=argparse.ArgumentParser()
    parser.add_argument('--prepare',action='store_true')
    args=parser.parse_args()
    if args.prepare:archives()
    data=load()
    books=build(data)
    from tools.market.all_weather_awrr_batch_execution import simulate
    bank=simulate(data,books)
    from tools.market.all_weather_awrr_batch_analysis import analyze
    analyze(data,bank)


if __name__=='__main__':main()
