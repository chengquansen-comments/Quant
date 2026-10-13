#!/usr/bin/env python3
"""SOXS v12.4 official ALFRED 10-week retrospective gate; read-only research."""
from __future__ import annotations
import datetime as dt
import hashlib
import json
import math
import os
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen

SERIES = {'VIX':'VIXCLS', 'DGS2':'DGS2', 'DGS10':'DGS10', 'HY_OAS':'BAMLH0A0HYM2'}
STALE = {'VIX':5, 'DGS2':7, 'DGS10':7, 'HY_OAS':10}
SIGNALS = ('2026-08-07','2026-08-14','2026-08-21','2026-08-28',
           '2026-09-04','2026-09-11','2026-09-18','2026-09-25',
           '2026-10-02','2026-10-09')
SOURCE_SNAPSHOT_SHA256 = 'f661e5d594a0436253f7d19f227bad9db28e9212444504405e470385c1e3b45d'
OUT = Path('us_daily_pipeline/output/soxs/fred_v124_weekly_gate.json')
RAW_DIR = Path('us_daily_pipeline/output/soxs/fred_v124_raw')

def date(value):
    return dt.date.fromisoformat(value)

def cutoff_and_session_age(signal, observation=None):
    import exchange_calendars as xc
    cal = xc.get_calendar('XNYS')
    s = date(signal)
    idx = [x.date() for x in cal.sessions_in_range((s-dt.timedelta(days=120)).isoformat(), signal)]
    if s not in idx or len(idx)<3:
        raise ValueError('INVALID_WEEKLY_SIGNAL_CALENDAR')
    cutoff = idx[-3]
    if observation is None:
        return cutoff.isoformat()
    o = date(observation)
    if o>cutoff: raise ValueError('FUTURE_OR_POST_CUTOFF_OBSERVATION')
    return cutoff.isoformat(), sum(x>o for x in idx)

def parse_snapshot(payload, factor, vintage):
    if not isinstance(payload,dict) or not isinstance(payload.get('observations'),list):
        raise ValueError('INVALID_FRED_RESPONSE')
    if payload.get('realtime_start') != vintage or payload.get('realtime_end') != vintage:
        raise ValueError('NOT_REQUESTED_DATE_VINTAGE')
    valid = []
    for x in payload['observations']:
        d = date(x['date'])
        r0 = date(x['realtime_start'])
        r1 = date(x['realtime_end'])
        if d>date(vintage) or not (r0 <= date(vintage) <= r1):
            raise ValueError('FUTURE_OR_REVISED_DATA')
        if x['value']=='.': continue
        value=float(x['value'])
        if not math.isfinite(value): raise ValueError('NONFINITE_VALUE')
        if factor=='VIX':
            if not (0<value<300): raise ValueError('INVALID_VIX')
        elif not (-5<value<100):
            raise ValueError('INVALID_RATE')
        valid.append((d,value))
    if not valid: return {'status':'NO_HISTORICAL_COVERAGE'}
    observed,value=max(valid,key=lambda p:p[0])
    return {'status':'VINTAGE_STRUCTURAL_PASS','observation_date':observed.isoformat(),
            'value':value,'valid_observations':len(valid)}

def download_snapshot(factor,vintage,api_key):
    start=(date(vintage)-dt.timedelta(days=100)).isoformat()
    params={'series_id':SERIES[factor],'api_key':api_key,'file_type':'json',
            'realtime_start':vintage,'realtime_end':vintage,
            'observation_start':start,'observation_end':vintage}
    url='https://api.stlouisfed.org/fred/series/observations?'+urlencode(params)
    with urlopen(Request(url,headers={'User-Agent':'SOXS-v12.4-official-PIT-audit'}),timeout=35) as r:
        raw=r.read(3000001)
    if len(raw)>3000000: raise ValueError('API_RESPONSE_TOO_LARGE')
    return json.loads(raw),raw

def run():
    key=os.getenv('FRED_API_KEY','').strip()
    output={'schema':'soxs_v124_alfred_date_vintage_weekly_v1',
            'asof_utc':dt.datetime.now(dt.timezone.utc).isoformat(),
            'source':'FRED_ALFRED_LIVE_HTTPS','upstream_alpaca_snapshot_sha256':SOURCE_SNAPSHOT_SHA256,
            'historical_signals_previously_viewed':True,'independent_oos':False,
            'vintage_embargo_nyse_completed_sessions':2,'intraday_release_verified':False,
            'orders_enabled':False,'champion':'v1.9','promotion':'BLOCKED_KEEP_V1_9',
            'key_present':bool(key),'signals':[],'complete_core3':0,'complete_P0':0}
    if not key:
        output['status']='BLOCKED_NO_FRED_API_KEY'
    else:
        RAW_DIR.mkdir(parents=True,exist_ok=True)
        for signal in SIGNALS:
            vintage=cutoff_and_session_age(signal)
            entry={'signal_date':signal,'cutoff_vintage':vintage,'factors':{}}
            for factor,series in SERIES.items():
                try:
                    obj,raw=download_snapshot(factor,vintage,key)
                    record=parse_snapshot(obj,factor,vintage)
                    record['series_id']=series
                    record['response_sha256']=hashlib.sha256(raw).hexdigest()
                    record['requested_vintage']=vintage
                    if record['status']=='VINTAGE_STRUCTURAL_PASS':
                        _,age=cutoff_and_session_age(signal,record['observation_date'])
                        record['observation_age_sessions']=age
                        if age>STALE[factor]: record['status']='STALE_VINTAGE_OBSERVATION'
                    path=RAW_DIR/(series+'__'+vintage+'.json')
                    if path.exists() and path.read_bytes()!=raw:
                        raise ValueError('RAW_OFFICIAL_SNAPSHOT_CHANGED')
                    if not path.exists(): path.write_bytes(raw)
                    record['raw_snapshot']=path.name
                except Exception as exc:
                    record={'status':'FETCH_OR_VALIDATE_FAILED','error_type':type(exc).__name__,
                            'series_id':series}
                entry['factors'][factor]=record
            entry['core3_complete']=all(entry['factors'][x]['status']=='VINTAGE_STRUCTURAL_PASS'
                                        for x in ('VIX','DGS2','DGS10'))
            entry['P0_complete']=entry['core3_complete'] and entry['factors']['HY_OAS']['status']=='VINTAGE_STRUCTURAL_PASS'
            output['complete_core3']+=int(entry['core3_complete'])
            output['complete_P0']+=int(entry['P0_complete'])
            output['signals'].append(entry)
        if output['complete_P0']==len(SIGNALS):
            output['status']='DATE_LEVEL_ASOF_RESEARCH_ONLY'
        elif output['complete_core3']>0:
            output['status']='PARTIAL_DATE_LEVEL_CORE3_ONLY'
        else:
            output['status']='BLOCKED_NO_COMPLETE_CORE3'
    OUT.parent.mkdir(parents=True,exist_ok=True)
    OUT.write_text(json.dumps(output,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({'status':output['status'],'core3':output['complete_core3'],
                      'complete_P0':output['complete_P0'],
                      'signals':len(output['signals']),'orders_enabled':False,
                      'promotion':output['promotion']}))
    if not output['complete_core3']:raise SystemExit(2)

if __name__=='__main__':
    run()
