from . import z2_bottom_entry_through_latest as src,z3_sleeves as s
from .z2_bottom_entry_refresh_inputs import weather
from .backtest_catalog import read_json
from tools.market import jm8_v11
from pathlib import Path
import os,sys,json
from types import SimpleNamespace
x=s.x
LAST='2026-12-18'
OUT=s.ROOT/'z3-dual-inputs_20261220'
OUT.mkdir(exist_ok=True)
def v7():
    engine=weather.low_frequency
    _, frozen, identity=weather.load_active(engine.ACTIVE,version=engine.VERSION)
    tape=read_json(weather.REPORTS/'v5_indicator_20261125_inputs/fresh_5m_marks.json')
    schedule=list(weather.v6.V5.limit.continuous.source.schedule(frozen['as_of'],LAST).items())
    extra=[]
    for (prev,(_,prior_close)),(day,(opening,closing)) in zip(schedule,schedule[1:]):
        folder,suffix=weather.session_inputs(day,prior_close,opening,closing)
        extra.append((prev,day,folder.name))
        for asset in weather.ASSETS:tape['assets'][asset].extend(suffix['assets'][asset])
    bundle=weather.extend_bundle(LAST,extra,tape)
    sealed=read_json(src.RUN/'v7_extension.json')
    scenarios={}
    for c,reference in sealed['books'].items():
        replay,_,_=engine.replay(bundle,engine.scenario_inputs(bundle,c))
        book,_,market,orders,*_=replay
        expected=reference['book']['ledger']
        assert book['status']=='ok' and book['ledger'][:len(expected)]==expected and book['ledger'][-1]['date']==LAST
        scenarios[c]=dict(book=book['ledger'],market={d:r for d,r in market.items() if d>src.LAST},orders=[o for o in orders if o['date']>src.LAST])
        print(c,'v7 ok',flush=True)
    jm8_v11.write_frozen(OUT/'v7.json',scenarios)

def crypto():
    import yaml
    os.environ['HTTPS_PROXY']=yaml.safe_load(Path('config.agent.yaml').read_bytes())['data_center']['proxy']
    import requests
    from concurrent.futures import ThreadPoolExecutor
    end=x.r.closes(LAST)+src.HOUR
    env=SimpleNamespace(**{**vars(src.inputs),'LAST':LAST,'END':end,'SNAP':src.inputs.SNAP.with_name('20261218T211800_000000Z_weights')})
    def get(kind):
        for host in ['www.binance.com','fapi.binance.com']*2:
            params=dict(symbol='HYPEUSDT',startTime=env.START-(900 if kind=='fundingRate' else 0),endTime=end-(901 if kind=='fundingRate' else 1),limit=500)
            if kind!='fundingRate':params['interval']='1h'
            try:
                v=requests.get('https://'+host+'/fapi/v1/'+kind,params=params,timeout=12).json()
                if isinstance(v,list) and len(v)>0:return dict(rows=v)
            except Exception:pass
        raise ValueError(kind)
    kinds=['klines','markPriceKlines','fundingRate']
    if not (OUT/'hype.json').exists():
        with ThreadPoolExecutor(3) as pool:jm8_v11.write_frozen(OUT/'hype.json',dict(zip(kinds,pool.map(get,kinds))))
    hype=read_json(OUT/'hype.json')
    def binding(fn,**kwargs):
        if 'END' in kwargs:kwargs['END']='2026-12-19'
        return src.rebind(fn,**kwargs)
    ci=src.rebind(src.crypto_inputs,inputs=env,LAST=LAST,rebind=binding)
    ctx,plans,prices,_=src.rebind(src.targets_and_prices,crypto_inputs=ci)(hype)
    if not (OUT/'prices.json').exists():jm8_v11.write_frozen(OUT/'prices.json',prices)
    print('crypto built',flush=True)
    for cost,context in ctx.items():
        goals=plans[cost][x.PARENT]
        cfg,c,slip,_,_,mkt,opts,_,_,build,_=context
        post,_=build()(mkt,goals[1],slip,parent_targets=cfg['parent'],audit_start=x.r.closes(src.LAST)-src.HOUR,audit_stop=end,**opts)
        native=src.rebind(src.replay,inputs=env)(context,goals,x.BASE)
        assert max(goals[1])==LAST
        dump=dict(positions={row['date']:row['positions'] for row in post['ledger'] if row['date']>=src.LAST},goals={day:r for day,r in goals[1].items() if day>=src.LAST},hourly=native['hourly'].tolist(),fills=[r for r in native['post_fills'] if r['timestamp']>=x.r.closes(src.LAST)],market={n:[r for r in rows if r[0]>=x.r.closes(src.LAST)-src.HOUR] for n,rows in context[5].items()})
        jm8_v11.write_frozen(OUT/(cost+'.json'),dump)
        print(cost,'crypto ok',flush=True)
 
if __name__=='__main__':globals()[sys.argv[1]]()

