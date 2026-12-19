"""Attach causally known weekly, monthly and quarterly drawdown context to crypto waves."""

from collections import deque
from datetime import date, datetime, timedelta, timezone
from math import exp, fsum, isclose, log
from pathlib import Path

from tools.data_center.storage import atomic_write
from tools.market import jm8_v11

from . import z2_crypto_drawdown_rebound_distribution as prior
from .backtest_catalog import catalog_lock, read_json

ID,VERSION='z2-crypto-higher-timeframe-context','0.1.0'
RUN=prior.RUN.parent/f'{ID}_20261206'
Z1,D,CLOCK,PH=prior.Z1,prior.d,prior.CLOCK,prior.PH
FRAMES={'周':13,'月':12,'季':4}


def completes(day,frame):
    tomorrow=day+timedelta(days=1)
    if frame=='周': return day.weekday()==6
    if frame=='月': return day.month!=tomorrow.month
    return (day.month-1)//3!=(tomorrow.month-1)//3


def contexts(values):
    completed={n:deque(maxlen=span) for n,span in FRAMES.items()}
    out={}
    for label,price in sorted(values.items()):
        day=date.fromisoformat(label)
        out[label]={}
        for frame,levels in completed.items():
            previous=levels[-1][0] if levels else None
            if completes(day,frame): levels.append((label,price))
            if not levels: continue
            peak=max(levels,key=lambda x:x[1]); last=levels[-1]; span=FRAMES[frame]
            out[label][frame]=dict(peak=peak[0],peak_close=peak[1],last_closed=last[0],
                drawdown=max(0.,1.-price/peak[1]),last_drawdown=max(0.,1.-last[1]/peak[1]),
                period_return=None if previous is None else price/values[previous]-1.,
                observed=len(levels),window=span,full=len(levels)==span)
            assert peak[0]<=last[0]<=label
    return out


def market_history(days,assets,sector):
    first=date.fromisoformat(days[0]); earlier=[]; check=first-timedelta(days=1)
    while all(check.isoformat() in assets[s] for s in (prior.BTC,*prior.ALTS[:2])):
        earlier.append(check.isoformat()); check-=timedelta(days=1)
    labels=list(reversed(earlier))+days
    btc={q:assets[prior.BTC][q][0] for q in labels}
    basket={labels[0]:1.}
    for prev,q in zip(labels,labels[1:]):
        use=prior.alt_names(q)
        basket[q]=basket[prev]*exp(fsum(log(assets[s][q][0]/assets[s][prev][0]) for s in use)/len(use))
    scale=basket[days[0]]/sector[days[0]]
    assert all(isclose(basket[q]/scale,sector[q],rel_tol=1e-12) for q in days)
    return btc,basket


def sleeve_history(days,clocks,a,book,cost):
    agenda=prior.sleeve(days,clocks,a,book,cost)
    first=min(agenda)
    edge=PH.CORE.utc_stamp(first)
    assert all(t['timestamp']>=edge for t in book['normal_orders']['crypto'])
    earlier={}
    for t in range(PH.CRYPTO_START,edge,24*PH.HOUR):
        q=datetime.fromtimestamp(t/1000,timezone.utc).date().isoformat()
        earlier[q]=a['crypto_hour'][(t-PH.CRYPTO_START)//PH.HOUR][0]
    return earlier|{q:v[0] for q,v in agenda.items()}


def detail(waves, lookup):
    out={}
    for name,levels in waves.items():
        out[name]={}
        for level,rows in levels.items():
            items=[]
            for e in rows:
                keys=('peak','cut_signal','trough','turn')
                dates={k:e[k] for k in keys}
                points={k:lookup[name][q] if q else None for k,q in dates.items()}
                bounces=[dict(x,context_at_confirmation=lookup[name][x['confirmation']]) for x in e['bounces']]
                items.append(dict(e,higher=points,bounces=bounces))
            out[name][level]=items
    return out


def strata(signals, lookup):
    cuts={'周':(.10,.20),'月':(.15,.30),'季':(.20,.40)}
    out={}
    for name,rows in signals.items():
        out[name]={}
        for frame,(lo,hi) in cuts.items():
            groups={'浅':[],'中':[],'深':[]}
            for r in rows:
                q=lookup['山寨篮子'][r['signal']].get(frame)
                if q is None or not q['full']: continue
                v=q['drawdown']; group='浅' if v<lo else '中' if v<hi else '深'
                groups[group].append(r)
            out[name][frame]=dict(boundaries=(lo,hi),levels={k:dict(n=len(v),
                ret5=prior.stats.distribution(x['ret5'] for x in v),
                adverse5=prior.stats.distribution(x['adverse5'] for x in v),
                rebreak=None if name.startswith('减仓') else sum(x['broke10'] for x in v)) for k,v in groups.items()})
    return out


def pct(v):
    return '—' if v is None else f'{v:.1%}'


def dump_episodes(rows):
    lines=['# 加密逐波下跌的上级背景','',
           '每格依次为周／月／季的累计跌幅，均以当时已完成的上级收盘确定前高，然后用当日收盘估值。'
           '带星号的历史观测数短于冻结窗口。回补确认日、反弹确认日与最近完成的上级收盘明细见结构化账本。','']
    def cell(record):
        return '／'.join((pct(record[k]['drawdown'])+('' if record[k]['full'] else '*')) if k in record else '—' for k in FRAMES)
    for name,levels in rows.items():
        for level,records in levels.items():
            lines += [f'## {name} {level}','',
                       '| 本级前高 | 本级下跌确认 | 本级谷底或观察末低点 | 本级跌幅 | 信号日上级累计跌幅 周／月／季 | 谷底日上级累计跌幅 周／月／季 |',
                       '|---|---|---|---:|---|---|']
            for r in records:
                h=r['higher']
                lines.append(f"| {r['peak']} | {r['cut_signal']} | {r['trough']} | {pct(r['drawdown'])} | "
                             f"{cell(h['cut_signal'])} | {cell(h['trough'])} |")
            lines.append('')
    atomic_write(RUN/'episodes.md','\n'.join(lines).encode())


def report(rows, groups):
    lines=['# Z2 加密下跌的周、月、季背景','',
           '周前高为最近13个已完成周收盘的最高值，月前高用最近12个已完成月收盘，季前高用最近4个已完成季度收盘。'
           '用信号当天 UTC20:00 日线收盘除以前高计算累计跌幅，周末照常计入。另存上一完成的上级收盘跌幅，及当周、当月和当季累计收益。', '',
           '## 最近一波的日线信号','',
           '| 品种 | 信号日 UTC | 当时周累计回撤 | 当时月累计回撤 | 当时季累计回撤 | 当周涨跌 | 当月涨跌 |',
           '|---|---|---:|---:|---:|---:|---:|']
    for name,levels in rows.items():
        r=levels['日 8%'][-1]; h=r['higher']['cut_signal']
        columns=[pct(h.get(k,{}).get('drawdown')) for k in FRAMES]
        columns += [pct(h.get(k,{}).get('period_return')) for k in ('周','月')]
        lines.append(f"| {name} | {r['cut_signal']} | "+' | '.join(columns)+' |')
    lines+=['','## 山寨篮子同一信号在不同级别的表现','',
            '后续收益仍以信号后的下一日线收盘起算。仅纳入上级回看长度完整的样本。', '',
            '| 信号 | 高级别 | 累计跌幅分层 | 样本 | 后五日收益中位 | 五日最大不利变动中位 | 十日再破低 |',
            '|---|---|---|---:|---:|---:|---:|']
    for n,v in groups.items():
        for frame,x in v.items():
            a,b=x['boundaries']
            names=(f'<{pct(a)}',f'{pct(a)} 至 <{pct(b)}',f'≥{pct(b)}')
            for label,key in zip(names,('浅','中','深'),strict=True):
                q=x['levels'][key]
                rate='—' if q['rebreak'] is None or not q['n'] else f"{q['rebreak']}／{q['n']}"
                lines.append(f"| {n} | {frame} | {label} | {q['n']} | {prior.stats.show(q['ret5'],'.1%')} | "
                             f"{prior.stats.show(q['adverse5'],'.1%')} | {rate} |")
    lines+=['','全量表列出 BTC、山寨篮子和两档 Z2 加密参考路径每次下跌。每个上级锚点、完成日期、'
                 '逐次反弹确认及信号分层可从结构化账本核查。全部为已见历史。','']
    atomic_write(RUN/'report.md','\n'.join(lines).encode())


def run():
    hashes=prior.d.ROUTE.source_files((prior.RUN,D.RUN,prior.selected.study.RUN,PH.crash.RUN))
    for p in (Path(__file__),Path(prior.__file__)):
        hashes[p]=Z1.digest(p)
    _,_,clocks,anchors,checked=D.RESEARCH.P.anchors_from_sources(); hashes.update(checked)
    days,assets,sector,_=prior.markets(hashes)
    data=read_json(prior.RUN/'events.json'); source=read_json(prior.RUN/'protocol.json')
    source_book=read_json(prior.selected.study.RUN/'ledger.json')[prior.selected.CASE]
    protocol=dict(strategy_id=ID,strategy_version=VERSION,baseline='z2@1.2.0',variants=(f'{ID}@{VERSION}',),
                  windows=source['windows'],capital=source['capital'],costs=source['costs'],
                  parameters=dict(frames=FRAMES,cutover=CLOCK.SEAM),
                  execution='已见历史诊断，每个日点取已完成的周、月、季收盘确定上级前高。'
                            '当日收盘只用于当时估值。分别记录本级前高、减仓确认、谷底、回补及途中反弹确认。',
                  scoring='全量逐波，按高级别累计跌幅分层统计风险与反转后结果。窗口不完整者标记并从分层剔除。',
                  data_visibility=dict(evidence_class='已见历史',sources={p.relative_to(Z1.REPO).as_posix():v for p,v in hashes.items()}))
    RUN.mkdir(parents=True,exist_ok=True)
    with catalog_lock(RUN):
        jm8_v11.write_frozen(RUN/'protocol.json',protocol)
        btc,basket=market_history(days,assets,sector)
        navs={'BTC':btc,'山寨篮子':basket}
        navs.update({f'Z2 加密 {c}':sleeve_history(days,clocks,a,source_book[c],c) for c,a in anchors.items()})
        lookup={k:contexts(v) for k,v in navs.items()}
        rows=detail(data['waves'],lookup); groups=strata(data['signals'],lookup)
        assert sum(len(x) for y in rows.values() for x in y.values())==sum(len(x) for y in data['waves'].values() for x in y.values())
        dump_episodes(rows)
        report(rows,groups)
        jm8_v11.write_frozen(RUN/'events.json',dict(waves=rows))
        jm8_v11.write_frozen(RUN/'results.json',dict(strategy_id=ID,strategy_version=VERSION,conditional=groups,
            protocol_sha256=Z1.digest(RUN/'protocol.json'),
            artifacts_sha256={n:Z1.digest(RUN/n) for n in ('report.md','episodes.md','events.json')}))
    print(RUN/'report.md',flush=True)


if __name__=='__main__':
    run()
