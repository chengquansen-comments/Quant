"""R8 first-release receipts and point-in-time alignment for Lab research."""

import json
from pathlib import Path
import numpy as np
import pandas as pd

from tools.market.all_weather_stage1 import ROOT,old


OUT=ROOT/'macro-risk'
LOCAL=Path('data/local/market_research/classic_all_weather/aw_ng_stage1_v1_2_0_macro')
PREVIOUS=Path('data/local/market_research/classic_all_weather/risk-parity-v2_1_0/history_inputs')
FACTORS=('DFII10','DGS10','T10YIE','DTWEXBGS')
UNITS={'DFII10':'百分比','DGS10':'百分比','T10YIE':'百分比','DTWEXBGS':'指数点'}
OPTIONAL={'DGS2':'2年名义国债收益率','T10Y2Y':'10年减2年','DFF':'有效联邦基金利率',
          'BAMLH0A0HYM2':'信用利差','ACMTP10':'期限溢价','NFCI':'芝加哥联储金融条件指数'}
IDENTITY='R8-MACRO-RISK@1.0.0'


def source_data():
    manifest=[]
    curves=[]
    for key in FACTORS:
        path=LOCAL/(key+'.json')
        if not path.exists():raise FileNotFoundError(f'Missing staged ALFRED receipt {path}')
        current=json.loads(path.read_bytes())
        files=[(path,current['first_release'])]
        for p in sorted(LOCAL.glob(key+'-*-retry.json')):
            files.append((p,[json.loads(p.read_bytes())]))
        archived=PREVIOUS/(key+'_initial.json')
        if archived.exists():
            raw=json.loads(archived.read_bytes())
            if isinstance(raw,list):
                files.append((archived,raw))
        observations={}
        conflicts=[]
        for f,chunks in files:
            for batch in chunks:
                records=batch.get('response',batch).get('observations',[])
                period=batch.get('query',batch).get('observation_start','')
                manifest.append(dict(series=key,source_file=f.name,query_start=period,
                   format='ALFRED first release only output_type=4',rows=len(records),
                   receipt_sha256=old.digest(f),error=batch.get('error','')))
                for item in records:
                    if item.get('value') in ('.',None):continue
                    d=item['date'];released=item.get('realtime_start','')
                    if released<d or not released:continue
                    idx=(d,released)
                    value=float(item['value'])
                    if idx in observations and observations[idx][0]!=value:
                        conflicts.append(idx)
                    observations.setdefault(idx,(value,f.name))
        df=pd.DataFrame([(obs,rev,v,file) for (obs,rev),(v,file) in observations.items()],
                        columns=['obs_date','release_date','value','receipt'])
        if df.empty:
            df['series']=key
            curves.append(df)
            continue
        df['conflict']=[(x,y) in set(conflicts) for x,y in zip(df.obs_date,df.release_date)]
        df['series']=key
        # Publication dates are day precision. The latest first-seen time is unknown within that civil day.
        df['availability_grade']=np.where(df.conflict,'CONFLICT','ALFRED_DATE_ONLY')
        df['calendar_lag']=(pd.to_datetime(df.release_date)-pd.to_datetime(df.obs_date)).dt.days
        df=df.sort_values(['obs_date','release_date']).drop_duplicates('obs_date')
        df['backfill']=df.calendar_lag>30
        curves.append(df)
    return pd.concat(curves,ignore_index=True),pd.DataFrame(manifest)


def align(m,records,extra=0,cutoff=None):
    dates=m.dates if cutoff is None else [d for d in m.dates if d<=cutoff]
    n=len(dates)
    out=pd.DataFrame({'date':dates})
    audit=[]
    for key in FACTORS:
        chosen=records[(records.series==key)&(~records.conflict)&(~records.backfill)].copy()
        chosen['session']=np.searchsorted(dates,chosen.release_date.to_numpy(),side='right')+extra
        chosen=chosen.sort_values(['session','obs_date'])
        i=0;last=None;vals=np.full(n,np.nan);obs=['']*n;pub=['']*n;at=['']*n
        for t in range(n):
            while i<len(chosen) and chosen.session.iloc[i]<=t:
                row=chosen.iloc[i];i+=1
                if last is None or row.obs_date>=last.obs_date:last=row
            if last is not None and (pd.Timestamp(dates[t])-pd.Timestamp(last.obs_date)).days<=15:
                vals[t]=last.value
                obs[t]=last.obs_date;pub[t]=last.release_date;at[t]=dates[last.session]
                assert pub[t]<dates[t] and at[t]<=dates[t]
        out[key]=vals
        out[key+'_obs']=obs;out[key+'_release']=pub;out[key+'_available']=at
        for j in range(m.start,n):
            audit.append(dict(series=key,signal_date=dates[j],observation_date=obs[j],publication_date=pub[j],
                       available_session=at[j],grade='ALFRED_DATE_ONLY_CONSERVATIVE' if np.isfinite(vals[j]) else 'UNKNOWN',
                       additional_information_delay=extra,value=vals[j]))
    return out,pd.DataFrame(audit)


def diagnostic_history(m):
    # Current-vintage series is explicitly for explanatory event backgrounds only.
    from io import StringIO
    dates=pd.Index(m.dates,name='date')
    a=pd.DataFrame(index=dates)
    for key in FACTORS:
        d=json.loads((LOCAL/(key+'.json')).read_bytes()).get('latest_csv')
        if not d:
            a[key]=np.nan
            continue
        raw=pd.read_csv(StringIO(d))
        raw.columns=['date',key]
        vals=pd.to_numeric(raw.set_index('date')[key],errors='coerce')
        a[key]=vals.reindex(dates).ffill(limit=5)
    return a


def run(m):
    OUT.mkdir(parents=True,exist_ok=True)
    receipt,registry=source_data()
    registry['unit']=registry.series.map(UNITS)
    registry['approval']='仅研究取数，日历日期精度保守对齐'
    others=[dict(series=k,source_file='FRED / New York Fed / Chicago Fed',format=v,approval='仅登记') for k,v in OPTIONAL.items()]
    registry=pd.concat([registry,pd.DataFrame(others)],ignore_index=True)
    paths,attempts={},[]
    for extra in (0,1):
        paths[extra],a=align(m,receipt,extra)
        attempts.append(a)
        for end in ('2019-12-31','2022-12-30','2025-12-31'):
            x,_=align(m,receipt,extra,end)
            pd.testing.assert_frame_equal(x,paths[extra].loc[paths[extra].date.le(end)])
    audit=pd.concat(attempts,ignore_index=True)
    from tools.market.all_weather_stage1 import market_statements
    clocks=market_statements(m)
    audit['source_timestamp_precision']='ALFRED civil date; exact time unverified'
    audit['available_close_utc']=audit.available_session.map(clocks)
    audit['signal_time_utc']=audit.signal_date.map(clocks)
    audit['data_version']='first_print_receipts; each raw batch SHA256 in registry'
    coverage=[]
    for e in (0,1):
        d=paths[e].iloc[m.start:]
        for sector,start,end in [('全期',old.START,old.END),('早段',old.START,'2015-12-31'),
                                  ('中段','2016-01-01','2020-12-31'),('后段','2021-01-01',old.END)]:
            sample=d.loc[d.date.between(start,end)]
            for k in (*FACTORS,'PM-common'):
                mask=sample[list(FACTORS)].notna().all(axis=1) if k=='PM-common' else sample[k].notna()
                seen=sample.loc[mask,'date']
                coverage.append(dict(info_delay=e,window=sector,series=k,n=len(sample),available=int(mask.sum()),
                                     first=seen.iloc[0] if len(seen) else '',last=seen.iloc[-1] if len(seen) else '',
                                     backfills=int(receipt.loc[receipt.series.eq(k),'backfill'].sum()) if k in FACTORS else None))
    for name,f in [('macro_data_registry',registry),('macro_visibility_audit',audit),
                   ('macro_data_coverage',pd.DataFrame(coverage)),('first_print_receipts',receipt)]:
        f.to_csv(OUT/(name+('.csv.gz' if name=='first_print_receipts' else '.csv')),
                 index=False,encoding='utf-8-sig',float_format='%.13g')
    return paths,diagnostic_history(m)
