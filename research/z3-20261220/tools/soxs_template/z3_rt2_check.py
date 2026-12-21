"""Post-run falsification for every RT2 path. No additional signal choices."""
from datetime import datetime,timezone
from pathlib import Path
import numpy as np
from . import z3_rt2 as t
from .z3_rt2 import COST,BASE,VER,NEAR,RULES,NAMES,FAMILY,read_json,write,digest,catalog_lock,robust

RUN=t.RUN.with_name('z3-rt2-check_20261221')


def run():
    source=read_json(t.RUN/'results.json')
    assert source['protocol_sha256']==digest(t.RUN/'protocol.json')
    assert source['artifacts_sha256']['ledger.json']==digest(t.RUN/'ledger.json')
    prior=t.parent()
    src,_=t.old.inputs()
    d=src['dates']
    original=read_json(t.RUN/'ledger.json')
    assert original['dates']==d
    proto=read_json(t.RUN/'protocol.json')
    for name in ('results.json','ledger.json','protocol.json'):
        proto['hashes'][(t.RUN/name).relative_to(t.f.x.Z1.REPO).as_posix()]=digest(t.RUN/name)
    proto['hashes'][Path(__file__).relative_to(t.f.x.Z1.REPO).as_posix()]=digest(Path(__file__))
    proto.update(strategy_id='Z3-RT2-check',frozen_at_utc=datetime.now(timezone.utc).isoformat(),
        scoring='事后固定全部19个新版本，不加候选。与首轮3至5比较延迟一轮、等平均敞口、最大正事件撤销、分窗和2024-04-22后时段。逐笔重计只改费用与完整压力路径；比较成交数量加权的开平价格。不可追认为未见数据。')
    write(RUN/'protocol.json',proto)
    print('check frozen',flush=True)
    _,dates,data=t.f.tape.load(d)
    assert dates==d
    p=np.array(read_json(t.PANEL)['prices'])
    markets={c:t.Market(data,src,p,c) for c in COST}
    paths=original['paths']
    daily={}
    delay={}
    delayed_paths={}
    times=[int(v[3]) for v in data[2]]
    for c,m in markets.items():
        books=prior['paths'][c]|paths[c]
        daily[c]=np.column_stack([np.expm1(np.diff(np.log(books[k]['nav']))) for k in FAMILY])[126:]
        delay[c]={}
        delayed_paths[c]={}
        for k in RULES:
            stats,b=m.simulate(k)
            assert b==paths[c][k]
            delay[c][k],delayed_paths[c][k]=m.simulate(k,delay=1)
    checks={}
    for k in NAMES:
        tmp={c:{BASE:dict(paths[c][BASE],times=times),t.CENTER:dict(paths[c][k],times=times)} for c in COST}
        spans=t.grouped(tmp,d)
        record=checks[k]={}
        for c,m in markets.items():
            a=source['scores'][c]
            candidate,base=(np.array(paths[c][v]['nav']) for v in (k,BASE))
            gain=np.diff(np.log(candidate/base))
            events={day:float(gain[i:e].sum()) for day,(i,e) in spans.items()}
            high,low=sorted([k,BASE],key=lambda v:-a[v]['average_exposure'])
            scale=1.
            x=a[high]
            for _ in range(5):
                scale=min(1.,scale*a[low]['average_exposure']/x['average_exposure'])
                x=m.simulate(high,scale=scale)[0]
            matched={low:a[low],high:x}
            q=record[c]=dict(events=events,concentration=robust.concentration(events),omit={},
                windows={f'{h}-{end}':robust.windows(d[126:],candidate[126:],base[126:],h,end=='tail')
                    for h in (126,252) for end in ('head','tail')},
                matched={v:[matched[v]['calmar'],matched[v]['average_exposure']] for v in (k,BASE)},
                late=[t.score(v[638:],d[638:]) for v in (candidate,base)],
                dsr=robust.dsr(daily[c],FAMILY.index(k),len(FAMILY)))
            if k==t.CENTER:
                assert q['events']==source['checks'][c]['events']
                assert delay[c][k]==source['checks'][c]['delay'][k]
        best={record[c]['concentration']['best'] for c in COST}-{None}
        for day in sorted(best):
            for c,m in markets.items():
                record[c]['omit'][day]=[m.simulate(v,skip=spans[day])[0]['calmar'] for v in (k,BASE)]
        print(k,flush=True)
    write(RUN/'ledger.json',dict(paths=delayed_paths,dates=d,origin=data[-1]))
    write(RUN/'results.json',dict(strategy_id='Z3-RT2-check',strategy_version=VER,baseline=BASE,
        checks=checks,delay=delay,protocol_sha256=digest(RUN/'protocol.json'),artifacts_sha256={'ledger.json':digest(RUN/'ledger.json')}))


if __name__=='__main__':
    RUN.mkdir()
    with catalog_lock(RUN):
        try:
            run()
        except Exception as exc:
            write(RUN/'failed_run.json',dict(error=repr(exc)))
            raise
