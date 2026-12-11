"""Freeze extension feeds for the 2026-12-10 Z2 bottom-entry replay."""

from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import urlopen

from tools.market import jm8_v11

from . import weather_v7_review_plan as weather, z2_v7_bottom_entry as prior
from .backtest_catalog import read_json

x = prior.x
LAST = '2026-12-10'
SNAP = x.PH.crash.SNAP.with_name('20261210T212400_000000Z_weights')
RUN = prior.RUN.parent/'z2-v7-bottom-extension_20261211'
END = x.r.closes(LAST) + x.PH.HOUR
START = x.r.closes('2026-12-03')


def freeze_v7():
    old_file = x.b.D.CLOCK.AUDIT/'v7_input_export.json'
    archived = read_json(old_file)
    engine = weather.low_frequency
    record, frozen, path = weather.load_active(engine.ACTIVE,version=engine.VERSION)
    marks = weather.REPORTS/'v5_indicator_20261125_inputs/fresh_5m_marks.json'
    tape = read_json(marks)
    schedule = list(weather.v6.V5.limit.continuous.source.schedule(frozen['as_of'],LAST).items())
    inputs={str(p):x.Z1.digest(p) for p in (old_file,path,marks)}
    extra=[]
    for (previous, (_, prior_close)),(d,(opening,closing)) in zip(schedule,schedule[1:]):
        folder, suffix = weather.session_inputs(d,prior_close,opening,closing)
        extra.append((previous,d,folder.name))
        for a in weather.ASSETS:
            tape['assets'][a].extend(suffix['assets'][a])
        inputs.update({str(p):x.Z1.digest(p) for p in folder.rglob('*.json') if p.is_file()})
    bundle=weather.extend_bundle(LAST,extra,tape)
    out={}
    for c,b in archived.items():
        replay,_,_=engine.replay(bundle,engine.scenario_inputs(bundle,c))
        actual=replay[0]['ledger']
        expected=b['book']['ledger']
        assert replay[0]['status']=='ok' and actual[:len(expected)]==expected and actual[-1]['date']==LAST
        out[c]={'book':{'ledger':actual}}
        print(c,'V7冻结前缀逐日复现，延伸至',LAST,flush=True)
    jm8_v11.write_frozen(RUN/'v7_extension.json',dict(books=out,sources={Path(p).relative_to(x.Z1.REPO).as_posix():v for p,v in inputs.items()}))


def fetch_hype():
    old = read_json(x.PH.crash.RUN/'extension_market.json')[x.PH.crash.HYPE]
    symbol=x.PH.crash.HYPE
    def get(kind):
        params=dict(symbol=symbol,startTime=START-(900 if kind=='fundingRate' else 0),
                    endTime=END-(901 if kind=='fundingRate' else 1),limit=1000)
        if kind!='fundingRate':
            params['interval']='1h'
        url='https://fapi.binance.com/fapi/v1/'+kind+'?'+urlencode(params)
        with urlopen(url,timeout=20) as response:
            blob=response.read()
        rows=json.loads(blob)
        base=old[kind]['rows']
        assert rows[:len(base)]==base,(kind,len(base),len(rows))
        return kind,dict(url=url,sha256=sha256(blob).hexdigest(),rows=rows)
    with ThreadPoolExecutor(max_workers=3) as pool:
        data=dict(pool.map(get,old))
    jm8_v11.write_frozen(RUN/'hype_extension.json',data)


if __name__=='__main__':
    from sys import argv
    RUN.mkdir(parents=True,exist_ok=True)
    {'v7':freeze_v7,'hype':fetch_hype}[argv[1]]()
