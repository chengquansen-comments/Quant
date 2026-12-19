"""Study crypto decline and bounce history on the Z2 decision calendar."""

from datetime import date, timedelta
from math import exp, fsum, log
from pathlib import Path
from statistics import median

from tools.data_center.storage import atomic_write
from tools.market import jm8_v11

from . import z2_daily_defense_replay as d, z2_v12 as selected
from . import z2_v7_drawdown_rebound_distribution as stats
from .backtest_catalog import catalog_lock, read_json

ID,VERSION='z2-crypto-drawdown-rebound-distribution','0.1.0'
RUN=d.RUN.parent/f'{ID}_20261206'
PH,Z1,CLOCK=d.PH,d.Z1,d.CLOCK
START,SCORED_END,LAST='2022-01-03','2026-11-18',PH.crash.LAST_SIGNAL
BTC='BTCUSDT'
ALTS=('ETHUSDT','SOLUSDT','HYPEUSDT')
LEVELS={'日 8%':('day',.08,.03),'周 15%':('week',.15,.06),'月 25%':('month',.25,.10)}


def alt_names(day):
    return ALTS if day>CLOCK.SEAM else ALTS[:2]


def markets(verified):
    groups,env,_,_,_,_,hype,_=PH.crash.prepare(jm8_v11.source_tool())
    from_day='2021-09-01'
    price={s:{day:(close,volume) for day,close,_,__,volume in env['daily'][s]} for s in ALTS[:2]}
    price[ALTS[-1]]={day:(close,volume) for day,close,_,__,volume in hype}
    price[BTC]={row[0].isoformat():(row[2],row[-1]) for row in env['tape']}
    begin,end=map(date.fromisoformat,(from_day,LAST))
    days=[(begin+timedelta(days=i)).isoformat() for i in range((end-begin).days+1)]
    for day in days:
        assert all(min(price[s][day])>0. for s in (BTC,*alt_names(day)))
    source=PH.crash.SNAP/'state.json'
    state=read_json(source)
    verified[source]=Z1.digest(source)
    for name,row in state['stage_manifest'].items():
        verified[PH.crash.SNAP/(name+'.json')]=row['sha256']
    verified[PH.crash.SNAP/'replay_diagnostic.py']=Z1.digest(PH.crash.SNAP/'replay_diagnostic.py')
    Z1.verify_hashes(verified)
    sector={days[0]:1.}
    for before,now in zip(days,days[1:]):
        assets=alt_names(now)
        sector[now]=sector[before]*exp(fsum(log(price[s][now][0]/price[s][before][0]) for s in assets)/len(assets))
    return days,price,sector,groups[0][0]['states']


def sleeve(days,closures,marks,book,cost):
    times={PH.CORE.utc_stamp(q):q for q in days if START<=q<=SCORED_END}
    h=marks['crypto_hour']
    quote={t:h[(t-PH.CRYPTO_START)//PH.HOUR] for t in times}
    for day,(_,t) in closures.items():
        quote[t]=marks['crypto'][day]
    desired={r['timestamp']:r['target'] for r in book['normal_orders']['crypto']}
    out,_=CLOCK.overlay(quote,desired,times,Z1.FEES[cost]); assert set(out)==set(times.values())
    return out


def observations(days,assets,states):
    series={}
    for i,q in enumerate(days):
        if i<60 or q<START:
            continue
        volume,under,position={}, {},{}
        for s in (BTC,*alt_names(q)):
            now,turn=assets[s][q]
            previous=[assets[s][x] for x in days[i-20:i]]
            volume[s]=turn/median(p[1] for p in previous)
            under[s]=now < fsum(x[0] for x in previous)/20.
            position[s]=now/max(assets[s][p][0] for p in days[i-60:i])-1.
        sector=alt_names(q)
        breadth=sum(under[s] for s in sector)
        series[q]=dict(btc_under20=under[BTC],alt_under20=breadth,alt_over20=len(sector)-breadth,
                       volume=exp(fsum(log(v) for v in volume.values())/len(volume)),btc_peak60=position[BTC],
                       regime=states.get(q),phase='four' if q>CLOCK.SEAM else 'three')
    return series


def outcomes(days, market, data, gross, shocks):
    index={q:i for i,q in enumerate(days)}
    result={n:[] for n in ('减仓预警 5%','减仓确认 8%','回补观察 3%','回补确认 6%')}
    entries={'减仓预警 5%':[(e['cut_signal'],None) for e in stats.swings(days,market,.05,.06)],
             '减仓确认 8%':[(e['cut_signal'],None) for e in shocks],'回补观察 3%':[], '回补确认 6%':[]}
    for e in shocks:
        known=e['cut_signal']; endpoint=index[e['turn']] if e['turn'] else len(days)-1
        for q in days[index[known]+1:endpoint+1]:
            if market[q]<=market[known]: known=q
            elif market[q]>=market[known]*1.03:
                entries['回补观察 3%'].append((q,known)); break
        if e['turn']: entries['回补确认 6%'].append((e['turn'],e['trough']))
    for name,notices in entries.items():
        for q,low in notices:
            i=index[q]
            if i+10>=len(days) or q not in data: continue
            v=days[i+1]; out=days[i+6]
            invested=gross.get(q)
            sleeve_gain=gross[out][0]/gross[v][0]-1. if invested and all(s in gross for s in (v,out)) else None
            result[name].append(dict(signal=q,known_low=low,effective=v,ret5=market[out]/market[v]-1.,
                adverse5=min(market[x]/market[v]-1. for x in days[i+1:i+7]),
                broke10=None if low is None else min(market[t] for t in days[i+1:i+11])<market[low],
                gross=None if invested is None else invested[1],strategy_ret5=sleeve_gain,**data[q]))
    return result


def stats_by_group(items):
    out={}
    for name,rows in items.items():
        cut=name.startswith('减仓')
        match=lambda x: (x['btc_under20'] and x['alt_under20']>=2) if cut else (not x['btc_under20'] and x['alt_over20']>=2)
        groups={'全部':rows,'BTC 和两币均线确认':[x for x in rows if match(x)],
                '均线确认且放量':[x for x in rows if match(x) and x['volume']>=1.50],
                '均线确认且未放量':[x for x in rows if match(x) and x['volume']<1.50],
                'BTC 距60日高点至少回撤10%':[x for x in rows if x['btc_peak60']<=-.10],
                '加密子仓名义≥权益50%':[x for x in rows if x['gross'] is not None and x['gross']>=.50]}
        out[name]={}
        for key,v in groups.items():
            r=[x['strategy_ret5'] for x in v if x['strategy_ret5'] is not None]
            out[name][key]=dict(n=len(v),ret5=stats.distribution(x['ret5'] for x in v),
                    adverse5=stats.distribution(x['adverse5'] for x in v),
                    broke10=None if cut else sum(x['broke10'] for x in v),sleeve_n=len(r),sleeve_ret5=stats.distribution(r))
    return out


def pairing(days,price,coef,waves):
    at={q:i for i,q in enumerate(days)}
    pre={q['signal']:q for q in coef['回补观察 3%']}; mature={q['signal']:q for q in coef['回补确认 6%']}
    rows=[]
    for e in waves:
        end=e['turn']
        if end not in mature: continue
        start=next((q for q in days[at[e['cut_signal']]+1:at[end]+1] if q in pre),None)
        if start is None or start==end: continue
        a,b=pre[start],mature[end]
        rows.append(dict(peak=e['peak'],early=start,confirm=end,wait=at[end]-at[start],
                        cost=price[b['effective']]/price[a['effective']]-1.,
                        early_break=a['broke10'],confirm_break=b['broke10']))
    return rows


def render(catalog,groups,pairs,windows):
    show=stats.show
    lines=['# Z2 加密仓的下跌和反弹分布','',
           f'BTC 现货、山寨篮子从 {START} 至 {LAST} UTC。Z2 v1.2.0 加密参考账评分至 {SCORED_END}。'
           '以 UTC 20:00 的完整日线为日期键，按自然日统计。山寨篮子按各活跃腿等权几何收益衔接。'
           '接管前为 ETH、SOL，接管后加入 HYPE 只计此后的涨跌。加密参考账包含当时的底部保护及外加现金保护。','',
           '| 对象与级别 | 已确认／在途 | 跌幅中位（四分位） | 下跌自然日 | 有途中反弹 | 反弹幅度 | 反弹自然日 |',
           '|---|---:|---:|---:|---:|---:|---:|']
    for n,data in catalog.items():
        for level,q in data.items():
            closed=q['events']-q['pending']
            lines.append(f"| {n} {level} | {closed}／{q['pending']} | {show(q['drawdown'],'.1%')} | "
                f"{show(q['duration'],'.0f')} | {q['bounce_events']}／{closed} | {show(q['bounce_gain'],'.1%')} | {show(q['bounce_days'],'.0f')} |")
    lines+=['','日、周、月分别用 8%、15%、25% 的跌幅和反转确认分段。途中反弹门槛分别为 3%、6%、10%。'
                 '分段采用事后顶底描述，前瞻条件只用信号日及此前的观测。', '',
            '## 量价条件与随后表现','',
            '用信号后下一日线收盘起算五日收益。放量按各币当日成交量比自身前20日中位的几何均值至少1.5倍。'
            '减仓确认看 BTC 和至少两币低于各自 SMA20，回补确认看 BTC 和至少两币收复各自 SMA20。', '',
            '| 信号与条件 | 样本 | 山寨篮子五日收益 | 五日最大不利变动 | 十日再破已见低点 | 加密模型匹配数与五日收益 |',
            '|---|---:|---:|---:|---:|---|']
    for n,rows in groups.items():
        for k,v in rows.items():
            a='—' if v['broke10'] is None else f"{v['broke10']}／{v['n']}"
            lines.append(f"| {n} · {k} | {v['n']} | {show(v['ret5'],'.1%')} | {show(v['adverse5'],'.1%')} | {a} | "
                         f"{v['sleeve_n']} · {show(v['sleeve_ret5'],'.1%')} |")
    lines+=['',f"同波配对得到 {len(pairs)} 波，3% 与 6% 确认不同日。等待时长为 {show(stats.distribution(x['wait'] for x in pairs),'.0f')} 日，"
            f"下一日线估值差为 {show(stats.distribution(x['cost'] for x in pairs),'.1%')}。十日再破低分别为 "
            f"{sum(x['early_break'] for x in pairs)}／{len(pairs)} 和 {sum(x['confirm_break'] for x in pairs)}／{len(pairs)}。",'',
            '## 山寨篮子最深及最近日线阶段','',
            '| 前高 | 首次确认 | 谷底 | 跌幅 | 下跌日 | 途中反弹 | 反转确认 |',
            '|---|---|---|---:|---:|---:|---|']
    biggest=sorted(windows,key=lambda e:e['drawdown'],reverse=True)[:5]
    recent=windows[-1:]
    for r in biggest+[x for x in recent if x not in biggest]:
        lines.append(f"| {r['peak']} | {r['cut_signal']} | {r['trough']} | {r['drawdown']:.1%} | {r['drop_sessions']} | "
                     f"{len(r['bounces'])} | {r['turn'] or '在途'} |")
    lines+=['','真实换手率需要当时的流通供给，这里用各资产相对成交量。全部为已见历史描述。','']
    atomic_write(RUN/'report.md','\n'.join(lines).encode())


def run():
    hashes=d.ROUTE.source_files((d.RUN,selected.study.RUN,PH.crash.RUN))
    _,_,clocks,anchors,verified=d.RESEARCH.P.anchors_from_sources(); hashes.update(verified)
    for f in (Path(__file__),Path(stats.__file__),Path(PH.crash.__file__),selected.REGISTRATION): hashes[f]=Z1.digest(f)
    days,assets,sector,regimes=markets(hashes)
    archive=read_json(selected.study.RUN/'ledger.json')[selected.CASE]
    protocol=read_json(d.RUN/'protocol.json')
    config=dict(strategy_id=ID,strategy_version=VERSION,baseline='z2@1.2.0',variants=(f'{ID}@{VERSION}',),
                windows=dict(assets=(START,LAST),sleeve=(START,SCORED_END)),capital=protocol['capital'],costs=protocol['costs'],
                parameters=dict(levels=LEVELS,seam=CLOCK.SEAM,observations=(.05,.08,.03,.06),turnover_proxy='BASE_VOLUME_RELATIVE_20'),
                execution='UTC20完整日线事件统计。后三腿不改变接管点基准。净值保留实际既定日线成交。'
                          '信号按下一日收盘开始观察，五日收益与十日内破低仅作为事后标签。',
                scoring='分波段、统计分布、两种回补时点同波配对、控制当日资产池及实际策略敞口。',
                data_visibility=dict(evidence_class='已见历史',sources={f.relative_to(Z1.REPO).as_posix():h for f,h in hashes.items()}))
    RUN.mkdir(parents=True,exist_ok=True)
    with catalog_lock(RUN):
        jm8_v11.write_frozen(RUN/'protocol.json',config)
        print('加密多周期统计协议已冻结',flush=True)
        sleeves={c:sleeve(days,clocks,a,archive[c],c) for c,a in anchors.items()}
        scored_days=[q for q in days if q>=START]
        series={'BTC':{q:assets[BTC][q][0] for q in scored_days},'山寨篮子':{q:sector[q] for q in scored_days}}
        series.update({f'Z2 加密 {c}':{q:v[0] for q,v in x.items()} for c,x in sleeves.items()})
        events,catalog={},{}
        for label,nav in series.items():
            full=sorted(nav); idx={q:i for i,q in enumerate(full)}
            events[label],catalog[label]={},{}
            for lv,(freq,threshold,minor) in LEVELS.items():
                w=[stats.describe(x,full,nav,idx,minor) for x in stats.swings(stats.groups(full,freq),nav,threshold)]
                events[label][lv]=w; catalog[label][lv]=stats.summaries(w)
        features=observations(days,assets,regimes)
        sw=stats.swings(scored_days,sector,.08,.06)
        rows=outcomes(scored_days,sector,features,sleeves['main'],sw)
        groups=stats_by_group(rows); pairs=pairing(scored_days,sector,rows,sw)
        render(catalog,groups,pairs,events['山寨篮子']['日 8%'])
        jm8_v11.write_frozen(RUN/'events.json',dict(waves=events,signals=rows,pairing=pairs))
        jm8_v11.write_frozen(RUN/'results.json',dict(strategy_id=ID,strategy_version=VERSION,catalog=catalog,conditional=groups,
                protocol_sha256=Z1.digest(RUN/'protocol.json'),artifacts_sha256={n:Z1.digest(RUN/n) for n in ('report.md','events.json')}))
    print(RUN/'report.md',flush=True)


if __name__=='__main__':
    run()
