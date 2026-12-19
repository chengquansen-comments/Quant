"""Compare fixed-lifetime sleeve protection with fast, staged recovery."""

from collections import deque
from itertools import product
from math import fsum
from pathlib import Path
from types import FunctionType

from tools.market import jm8_v11

from . import z2_sleeve_cash_defense as source
from .backtest_catalog import catalog_lock, read_json

ID, VERSION = 'z2-sleeve-fast-recovery', '0.1.0'
RUN = source.RUN.parent / f'{ID}_20261205'
CASES = {f'z2-fast-{i:02d}@{VERSION}':dict(sleeve=sleeve,anchor=anchor,lookback=lookback,
             warning=warn,deep=deep,ma=ma,reserve=reserve,hold=hold)
         for i,(sleeve,anchor,(lookback,warn,deep,ma),reserve,hold) in enumerate(product(
             ('v7','crypto'),(source.BASE,source.phase.RAMP),((20,.06,.12,20),(63,.10,.20,50)),(.15,.25),(3,5)),1)}


def stages(days, quotes, s):
    highs = deque(maxlen=s['lookback'])
    slow = deque(maxlen=s['ma'])
    fast = deque(maxlen=10)
    recent = deque(maxlen=4)
    tier=left=0
    last_shock=False
    series={}
    for d in days:
        value=quotes[d][0]
        slow.append(value)
        fast.append(value)
        recent.append(value)
        if d >= source.phase.OUTER_START and len(highs)==s['lookback'] and len(slow)==s['ma']:
            loss=1.-value/max(highs)
            weak=value < fsum(slow)/len(slow)
            sudden=value/recent[0]-1. <= -.04
            shock=weak and sudden and loss>=s['warning']
            if shock and not last_shock:
                tier,left=(2 if loss>=s['deep'] else 1),s['hold']
            elif tier==1 and shock and loss>=s['deep']:
                tier,left=2,s['hold']
            elif tier and (value >= fsum(fast)/len(fast) or left<=0):
                tier,left=tier-1,1
            if left:
                left-=1
            last_shock=shock
        highs.append(value)
        series[d]=1.-s['reserve']*tier/2.
    return series


def neighbors(label):
    case=CASES[label]
    return [n for n,p in CASES.items() if n!=label and sum(p[k]!=v for k,v in case.items())==1]


def run():
    cash=read_json(source.RUN/'results.json')
    evidence={source.RUN/'protocol.json':cash['protocol_sha256'], **{source.RUN/n:h for n,h in cash['artifacts_sha256'].items()}}
    record=read_json(source.phase.RUN/'results.json')
    evidence.update({source.phase.RUN/'protocol.json':record['protocol_sha256'],
                     **{source.phase.RUN/n:h for n,h in record['artifacts_sha256'].items()}})
    source.Z1.verify_hashes(evidence)
    evidence.update({Path(__file__):source.Z1.digest(Path(__file__)),Path(source.__file__):source.Z1.digest(Path(source.__file__))})
    namespace={**source.run.__globals__,'ID':ID,'VERSION':VERSION,'RUN':RUN,'CASES':CASES,'neighbors':neighbors}
    profile=FunctionType(source.profiles.__code__,{**namespace,'stages':stages},argdefs=source.profiles.__defaults__)
    write_report=FunctionType(source.write_report.__code__,namespace)
    sealed=read_json(source.Z1.MARKS)
    days=sorted(sealed['closes'])
    paths=source.base_mark_inputs(sealed,read_json(source.phase.RUN/'ledger.json'))
    protocol=dict(strategy_id=ID,strategy_version=VERSION,baseline=source.BASE,variants=CASES,
                  windows=(source.phase.OUTER_START,source.phase.OUTER_END),capital=source.Z1.SEED,costs=source.Z1.FEES,
                  data_visibility=dict(evidence_class='已见历史', evidence_sha256={p.relative_to(source.Z1.REPO).as_posix():h for p,h in evidence.items()}),
                  parameters=dict(fast_recovery_ma=10, three_day_loss=-.04, cutover=source.SEAM, risk_limits=source.prior.LIMITS),
                  execution='分账现金保护按下一共同收盘成交代理。首次出现三日急跌、短均线和前高回撤条件时减仓，最多三或五个交易日。'
                            '收复 10 日均线或到期即分两步恢复。',
                  scoring='四项双成本同窗门槛。冻结版本后单独检验更晚一个共同收盘、恢复最大贡献现金段和历史邻档。')
    RUN.mkdir(parents=True,exist_ok=True)
    with catalog_lock(RUN):
        proto=RUN/'protocol.json'
        if proto.exists():
            old=read_json(proto)
            own=Path(__file__).relative_to(source.Z1.REPO).as_posix()
            protocol['data_visibility']['evidence_sha256'][own]=old['data_visibility']['evidence_sha256'][own]
        jm8_v11.write_frozen(proto,protocol)
        metrics,ledgers,settlements,targets={},{},{},{}
        for c,quotes in paths.items():
            m,l,f,w={},{},{},{}
            for label in (source.BASE,source.phase.RAMP):
                m[label],l[label],f[label]=source.evaluate(days,quotes[label],sealed['v7'][c],source.Z1.FEES[c])
                assert m[label]==cash['metrics'][c][label]
            for label,v in CASES.items():
                m[label],l[label],f[label],w[label]=profile(c,label,days,quotes[v['anchor']],sealed['v7'][c])
            metrics[c],ledgers[c],settlements[c],targets[c]=m,l,f,w
        gates={n:{c:source.prior.risk_gates(m[n],m[source.BASE],c) for c,m in metrics.items()} for n in CASES}
        passes=[n for n,g in gates.items() if all(all(c.values()) for c in g.values())]
        result=dict(strategy_id=ID,strategy_version=VERSION,metrics=metrics,gates=gates,history_pass=passes,
                    protocol_sha256=source.Z1.digest(proto),runtime_sha256=source.Z1.digest(Path(__file__)))
        jm8_v11.write_frozen(RUN/'ledger.json',dict(ledger=ledgers,settlement=settlements,targets=targets))
        write_report(result)
        result['artifacts_sha256']={n:source.Z1.digest(RUN/n) for n in ('report.md','ledger.json')}
        jm8_v11.write_frozen(RUN/'results.json',result)
    print(RUN/'report.md',flush=True)


if __name__=='__main__':
    run()
