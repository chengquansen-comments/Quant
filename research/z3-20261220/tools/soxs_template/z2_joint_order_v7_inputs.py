"""Export the paired V7 net-exposure and order inputs for the Z2 execution study."""

from pathlib import Path

from tools.market import jm8_v11

from . import z2_bottom_entry_refresh_inputs as extension
from .backtest_catalog import read_json

weather=extension.weather
x=extension.x
RUN=extension.RUN.parent/'z2-joint-order-replay_20261211'
FIRST='2026-11-25'


def run():
    parent=extension.RUN/'v7_extension.json'
    sealed=read_json(parent)
    engine=weather.low_frequency
    _, frozen, identity=weather.load_active(engine.ACTIVE,version=engine.VERSION)
    marks=weather.REPORTS/'v5_indicator_20261125_inputs/fresh_5m_marks.json'
    tape=read_json(marks)
    schedule=list(weather.v6.V5.limit.continuous.source.schedule(frozen['as_of'],extension.LAST).items())
    source={p.relative_to(x.Z1.REPO).as_posix():x.Z1.digest(p) for p in (Path(__file__),parent,identity,marks)}
    extra=[]
    for (prev,(_,prior_close)),(d,(opening,closing)) in zip(schedule,schedule[1:]):
        folder,suffix=weather.session_inputs(d,prior_close,opening,closing)
        extra.append((prev,d,folder.name))
        for asset in weather.ASSETS:
            tape['assets'][asset].extend(suffix['assets'][asset])
        for name in ('binance_completed_session.json','fresh_5m_extension.json'):
            p=folder/name
            source[p.relative_to(x.Z1.REPO).as_posix()]=x.Z1.digest(p)
    bundle=weather.extend_bundle(extension.LAST,extra,tape)
    scenarios={}
    for c,reference in sealed['books'].items():
        replay,_,_=engine.replay(bundle,engine.scenario_inputs(bundle,c))
        book,_,market,orders,*_=replay
        assert book['status']=='ok' and book['ledger']==reference['book']['ledger']
        scenarios[c]=dict(book=[r for r in book['ledger'] if r['date']>=FIRST],
                          market={d:r for d,r in market.items() if d>=FIRST},orders=[o for o in orders if o['date']>FIRST])
        print(c,'V7 已输出逐笔意图并对账',flush=True)
    RUN.mkdir(parents=True,exist_ok=True)
    jm8_v11.write_frozen(RUN/'v7_order_inputs.json',dict(sources=source,scenario=scenarios,schedule=schedule))


if __name__=='__main__':
    run()
