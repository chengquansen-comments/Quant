"""Inventory semiconductor declines and distinguish observed signals from retrospective turning points."""

from datetime import date
import gzip
import json
from math import fsum, sqrt
from pathlib import Path
from statistics import median, quantiles

from tools.data_center.storage import atomic_write
from tools.market import jm8_v11

from . import z2_v7_directional_ma as ma
from .backtest_catalog import catalog_lock, read_json

ID,VERSION='z2-v7-drawdown-rebound-distribution','0.1.0'
RUN=ma.RUN.parent/f'{ID}_20261206'
D,Z1=ma.D,ma.Z1
START, END='2016-10-13','2026-11-18'
STUDY_START='2022-01-03'
LEVELS={'日 (.05)':('day',.05,.02),'周 (.10)':('week',.10,.04),'月 (.15)':('month',.15,.06)}


def markets():
    history=ma.AUDIT/'etf_market_inputs.json'; evidence=read_json(ma.AUDIT/'results.json')['artifacts_sha256']
    source={history:evidence[history.name]}
    Z1.verify_hashes(source)
    frozen=read_json(history)['etf']
    manifest=ma.RECENT/'manifest.json'; desc=read_json(manifest)
    record=next(x for x in desc['responses'] if x['name']=='split')
    recent=ma.RECENT/record['path']
    source.update({recent:record['sha256'],manifest:Z1.digest(manifest)})
    Z1.verify_hashes(source)
    late=read_json(recent); assert not late.get('next_page_token')
    market={}
    for s in ma.ETFS:
        by_file={}
        for ref in sorted({row[5] for row in frozen[s].values()}):
            p=Z1.REPO/'data/local/data_center'/ref
            blob=p.read_bytes(); source[p]=Z1.digest(p)
            entry=json.loads(gzip.decompress(blob) if p.suffix=='.gz' else blob)
            assert entry['request']['symbol']==s and entry['request']['adjustment']=='split' and entry['request']['feed']=='sip'
            by_file[ref]={d:(float(o),float(c),float(v)) for d,o,_,__,c,v in entry['payload']}
        first=min(by_file.values(),key=min)
        rows={d:x for d,x in first.items() if START<=d<min(frozen[s])}
        for d,p in frozen[s].items():
            point=by_file[p[5]][d]
            assert abs(point[1]/p[0]-1.)<1e-9
            rows[d]=point
        tail={r['t'][:10]:(float(r['o']),float(r['c']),float(r['v'])) for r in late['bars'][s]}
        both=frozen[s].keys() & tail.keys()
        scale=median(rows[d][1]/tail[d][1] for d in both)
        assert len(both)>=10 and max(abs(tail[d][1]*scale/rows[d][1]-1.) for d in both)<.0001
        rows.update({d:(o*scale,c*scale,v/scale) for d,(o,c,v) in tail.items() if max(frozen[s])<d<=END})
        market[s]=rows
    assert market['SOXX'].keys()==market['SMH'].keys() and min(market['SOXX'])==START and max(market['SOXX'])==END
    assert all(min(x)>0. for rows in market.values() for x in rows.values())
    return market,source


def groups(days, sampling):
    if sampling=='day':
        return list(days)
    buckets={}
    for day in days:
        d=date.fromisoformat(day)
        key=d.isocalendar()[:2] if sampling=='week' else (d.year,d.month)
        buckets[key]=day
    # The fixed common-close cutoff is in the middle of a week and month.
    return list(buckets.values())[:-1]


def swings(ordered,nav,down,up=None):
    """Record the causal confirmation dates as well as the retrospective peak and trough."""
    up=down if up is None else up
    peak=low=ordered[0]; onset=None
    records=[]
    for d in ordered[1:]:
        x=nav[d]
        if onset is None:
            if x>=nav[peak]: peak=d
            elif x<=nav[peak]*(1.-down): onset=low=d
        else:
            if x<=nav[low]: low=d
            elif x>=nav[low]*(1.+up):
                records.append(dict(peak=peak,cut_signal=onset,trough=low,turn=d))
                peak=low=d; onset=None
    if onset:
        records.append(dict(peak=peak,cut_signal=onset,trough=low,turn=None))
    return records


def describe(event, full, nav, index, minor):
    peak,onset,trough,turn=(event[k] for k in ('peak','cut_signal','trough','turn'))
    first,last=index[peak],index[trough]
    period=full[first+1:last+1]
    bounces=[]
    low=peak; high=None; start=None
    for d in period:
        if high is None:
            if nav[d]<=nav[low]: low=d
            elif nav[low]<=nav[peak]*(1.-minor) and nav[d]>=nav[low]*(1.+minor): high=start=d
            continue
        if nav[d]>=nav[high]: high=d
        elif nav[d]<=nav[high]*(1.-minor):
            broken=next((t for t in full[index[high]+1:last+1] if nav[t]<nav[low]),None)
            bounces.append(dict(low=low,confirmation=start,high=high,fade=d,new_low=broken,
                                gain=nav[high]/nav[low]-1.,sessions=index[high]-index[low],
                                giveback_sessions=None if broken is None else index[broken]-index[high],
                                repaired=(nav[high]-nav[low])/(nav[peak]-nav[low])))
            low=d; high=start=None
    recovered=next((d for d in full[last+1:] if nav[d]>=nav[peak]),None)
    half=next((d for d in full[last+1:] if nav[d]>=.5*(nav[peak]+nav[trough])),None)
    return dict(event,calendar_days=(date.fromisoformat(trough)-date.fromisoformat(peak)).days,
                drawdown=1.-nav[trough]/nav[peak],drop_sessions=last-first,
                pre_signal_sessions=index[onset]-first,bounces=bounces,
                recovered=recovered,recovery_sessions=None if recovered is None else index[recovered]-last,
                half_recovery_sessions=None if half is None else index[half]-last,remaining=len(full)-last-1,
                turn_wait_sessions=None if turn is None else index[turn]-last)


def distribution(values):
    v=list(values)
    if not v:
        return None
    q=quantiles(v,n=4,method='inclusive') if len(v)>1 else v*3
    return dict(n=len(v),p25=q[0],median=median(v),p75=q[2],maximum=max(v))


def summaries(events):
    complete=[e for e in events if e['turn']]
    bounces=[b for e in complete for b in e['bounces']]
    def recovery(field,days):
        followed=[e for e in complete if e[field] is not None or e['remaining']>=days]
        return (sum(e[field] is not None and e[field]<=days for e in followed),len(followed))
    return dict(events=len(events),pending=len(events)-len(complete),drawdown=distribution(e['drawdown'] for e in complete),
                duration=distribution(e['drop_sessions'] for e in complete),
                bounce_events=sum(bool(e['bounces']) for e in complete),
                bounce_gain=distribution(b['gain'] for b in bounces),bounce_days=distribution(b['sessions'] for b in bounces),
                bounce_repairs=distribution(b['repaired'] for b in bounces),
                bounce_new_low=(sum(b['new_low'] is not None for b in bounces),len(bounces)),
                bounce_to_break=distribution(b['giveback_sessions'] for b in bounces if b['giveback_sessions'] is not None),
                peak_to_low_calendar=distribution(e['calendar_days'] for e in complete),
                half_recover20=recovery('half_recovery_sessions',20),full_recover60=recovery('recovery_sessions',60))


def features(days, market, beta):
    out={}
    for i,d in enumerate(days):
        if i<60: continue
        gap,volume,depth,momentum=[],[],[],[]
        for s,rows in market.items():
            o,c,v=rows[d]; prior=[rows[k] for k in days[i-60:i]]
            gap.append(c/(fsum(x[1] for x in prior[-20:])/20.)-1.)
            volume.append(c*v/median(x[1]*x[2] for x in prior[-20:]))
            depth.append(c/max(x[1] for x in prior)-1.)
            momentum.append(c/rows[days[i-5]][1]-1.)
        out[d]=dict(volume_ratio=sqrt(volume[0]*volume[1]),ma20_gap=gap,peak60_gap=depth,
                    spread5=(1.+momentum[0])/(1.+momentum[1])-1.,net_v7=beta.get(d))
    return out


def conditional(days, close, opening, fields, v7):
    idx={d:i for i,d in enumerate(days)}
    signals={key:[] for key in ('减仓观察 3%','减仓观察 5%','回补观察 2%','回补确认 5%')}
    down5=swings(days,close,.05)
    signals['减仓观察 3%']=[(x['cut_signal'],None) for x in swings(days,close,.03,.05)]
    signals['减仓观察 5%']=[(x['cut_signal'],None) for x in down5]
    for e in down5:
        low=e['cut_signal']
        up=None
        endpoint=idx[e['turn']] if e['turn'] else len(days)-1
        for d in days[idx[low]+1:endpoint+1]:
            if close[d]<=close[low]: low=d
            elif close[d]>=close[low]*1.02:
                up=d; break
        if up: signals['回补观察 2%'].append((up,low))
        if e['turn']: signals['回补确认 5%'].append((e['turn'],e['trough']))
    cohorts={}
    for name,notice in signals.items():
        rows=[]
        for d,known_low in notice:
            if d not in fields or idx[d]+10>=len(days): continue
            i=idx[d]; entry=days[i+1]; end=days[i+5]; f=fields[d]
            after=days[i+1:i+11]
            v7_ret=v7['v7'][end][0]/v7['v7_open'][entry][0]-1. if end in v7['v7'] and entry in v7['v7_open'] and f['net_v7'] is not None and f['net_v7']>=.45 else None
            rows.append(dict(signal=d,entry=entry,known_low=known_low,ret5=close[end]/opening[entry]-1.,
                             adverse5=min(0.,min(close[t]/opening[entry]-1. for t in days[i+1:i+6])),
                             breaks_low=None if known_low is None else min(close[t] for t in after)<close[known_low],
                             v7_ret5=v7_ret,**f))
        cohorts[name]=rows
    return cohorts


FEATURES={
 '全部':lambda r:True,
 '放量 ≥1.30':lambda r:r['volume_ratio']>=1.30,
 '平量或缩量 <1.30':lambda r:r['volume_ratio']<1.30,
 '双尺低于 SMA20':lambda r:max(r['ma20_gap'])<0.,
 '双尺不低于 SMA20':lambda r:min(r['ma20_gap'])>=0.,
 '存量回撤 ≥10% 双尺':lambda r:max(r['peak60_gap'])<=-.10,
 '五日相对强弱差 ≥2%':lambda r:abs(r['spread5'])>=.02,
 'V7 净多敞口 ≥45%':lambda r:r['net_v7'] is not None and r['net_v7']>=.45,
}


def sample_groups(cohorts):
    result={}
    for name,rows in cohorts.items():
        result[name]={}
        for group,predicate in FEATURES.items():
            r=[x for x in rows if predicate(x)]; rebound=[x for x in r if x['breaks_low'] is not None]
            samples=[x['v7_ret5'] for x in r if x['v7_ret5'] is not None]
            result[name][group]=dict(n=len(r),ret5=distribution(x['ret5'] for x in r),
                adverse5=distribution(x['adverse5'] for x in r),negative5=sum(x['ret5']<0 for x in r),
                break10=None if not rebound else (sum(x['breaks_low'] for x in rebound),len(rebound)),
                v7_ret5=distribution(samples))
    return result


def show(v,fmt):
    return '—' if not v else f"{v['median']:{fmt}}（{v['p25']:{fmt}} 至 {v['p75']:{fmt}}）"


def report(catalog, sample, windows):
    lines=['# SOXX、SMH 与 V7 的下跌和反弹事件分布','',
           f'ETF 从 {START} 至 {END}。V7 及带实际参考敞口的匹配观察从 {STUDY_START} 开始。'
           '双尺合成价以两只 ETF 起点归一后的几何均值计算。ETF 为拆股调整的价格，V7 为 V7 参考净值。', '',
           '日、周、月分别用 5%、10%、15% 的下跌与反转确认阈值划分波段。周、月只取完成周期末收盘。'
           '跌幅和时长由事后标记的顶底描述，交易研究另用当时可见的确认日。途中反弹从局部低点按日收盘确认，门槛分别为 2%、4%、6%。'
           '反弹后破底指该波段内收盘跌破该反弹的起始低点。未反转波段单列，恢复概率只用可观察对应期限的样本。', '',
           '## 跌幅、交易日长度与途中反弹','',
           '| 品种与级别 | 已确认／仍在途 | 跌幅中位（四分位范围） | 下跌交易日 | 有途中反弹 | 反弹幅度 | 反弹交易日 | 途中反弹后破底 | 反弹顶至破底交易日 |',
           '|---|---:|---:|---:|---:|---:|---:|---:|---:|']
    for s,levels in catalog.items():
        for n,q in levels.items():
            closed=q['events']-q['pending']; a,b=q['bounce_new_low']
            lines.append(f"| {s} {n} | {closed}／{q['pending']} | {show(q['drawdown'],'.1%')} | "
                         f"{show(q['duration'],'.0f')} | {q['bounce_events']}／{closed} | {show(q['bounce_gain'],'.1%')} | "
                         f"{show(q['bounce_days'],'.0f')} | {a}／{b} | {show(q['bounce_to_break'],'.0f')} |")
    lines+=['','## 双尺合成与 V7 的恢复分布','','| 对象与级别 | 20 日内收复一半 | 60 日内回前高 | 途中反弹修复前高损失 |',
            '|---|---:|---:|---:|']
    for name in ('双尺合成','V7'):
        for lv,x in catalog[name].items():
            a,b=x['half_recover20']; c,d=x['full_recover60']
            lines.append(f"| {name} {lv} | {a}／{b} | {c}／{d} | {show(x['bounce_repairs'],'.1%')} |")
    lines+=['','## 信号日能直接观察到的条件','','从信号后的下一开盘起计，持到第五个交易收盘。'
            '成交活跃度以两个 ETF 各自估算成交额比此前 20 日中位的几何均值衡量。'
            '均线位置使用此前 20 个已完成收盘的简单均值。成交活跃度与换手率分属两项指标。', '',
            '| 信号与条件 | 样本 | 后五日收益中位（四分位范围） | 样本下跌 | 后五日最大不利变动 | 后十日再破已见低点 | 匹配 V7 收益中位 |',
            '|---|---:|---:|---:|---:|---:|---:|']
    for n,groups in sample.items():
        for g,x in groups.items():
            b='—' if x['break10'] is None else '/'.join(map(str,x['break10']))
            lines.append(f"| {n} · {g} | {x['n']} | {show(x['ret5'],'.1%')} | {x['negative5']}／{x['n']} | "
                         f"{show(x['adverse5'],'.1%')} | {b} | {show(x['v7_ret5'],'.1%')} |")
    lines+=['','回补观察与确认的出发日期可以不同，个别波段两类信号均出现。'
            '真实换手率需要历史时点的基金份额，当前输入已核验的是成交量和估算成交额。历史条件分组为描述性比较。', '',
            '## 双尺合成历史中最深的五个日线波段','',
            '| 前高 | 5% 下跌确认 | 谷底 | 反转确认 | 跌幅 | 交易日 | 途中反弹 | 回前高 |',
            '|---|---|---|---|---:|---:|---:|---|']
    for e in sorted(windows,key=lambda v:v['drawdown'],reverse=True)[:5]:
        lines.append(f"| {e['peak']} | {e['cut_signal']} | {e['trough']} | {e['turn'] or '在途'} | {e['drawdown']:.1%} | "
                     f"{e['drop_sessions']} | {len(e['bounces'])} | {e['recovered'] or '未到'} |")
    atomic_write(RUN/'report.md',('\n'.join(lines)+'\n').encode())


def run():
    market,hashes=markets()
    hashes.update(ma.ROUTE.source_files((D.RUN,ma.STUDY.RUN)))
    for f in (Path(__file__),Path(ma.__file__)):
        hashes[f]=Z1.digest(f)
    anchor=read_json(D.RUN/'protocol.json')
    sealed=read_json(D.RUN/'daily_inputs.json'); primary=sealed['marks']['main']; clocks=sealed['clocks']
    budget=read_json(ma.STUDY.RUN/'ledger.json')[ma.pressure.selected.CASE]['main']; ref_orders=budget['normal_orders']['v7']
    _,holdings,checked=ma.inputs(clocks); hashes.update(checked)
    beta=ma.exposures(clocks,primary,holdings['main'],budget['regular'],{f['timestamp']:f['target'] for f in ref_orders},Z1.FEES['main'])
    protocol=dict(strategy_id=ID,strategy_version=VERSION,baseline='z2@1.2.0',variants=(f'{ID}@{VERSION}',),
                  windows=dict(market=(START,END),v7=(STUDY_START,END)),capital=anchor['capital'],costs=anchor['costs'],
                  parameters=dict(waves=LEVELS,conditional_down=(.03,.05),rebound=(.02,.05),holding_sessions=5,
                                  low_retest_sessions=10,recovery_sessions=(20,60),features=list(FEATURES)),
                  execution='纯历史事件统计。市场条件观察使用截至信号收盘已知日线。后续收益按次开盘起算，统计参考开收盘。',
                  scoring='分布中位和四分位、样本量、恢复和再破底频率。只用具有对应观察期的样本汇报比例。',
                  data_visibility=dict(evidence_class='已见历史',sources={p.relative_to(Z1.REPO).as_posix():h for p,h in hashes.items()}))
    RUN.mkdir(parents=True,exist_ok=True)
    with catalog_lock(RUN):
        jm8_v11.write_frozen(RUN/'protocol.json',protocol)
        print('多周期事件协议已冻结',flush=True)
        days=sorted(market['SOXX']); first=days[0]
        series={s:{d:v[1] for d,v in data.items()} for s,data in market.items()}
        series['双尺合成']={d:sqrt(series['SOXX'][d]/series['SOXX'][first]*series['SMH'][d]/series['SMH'][first]) for d in days}
        series['V7']={d:v[0] for d,v in primary['v7'].items() if STUDY_START<=d<=END}
        opening={d:sqrt(market['SOXX'][d][0]/series['SOXX'][first]*market['SMH'][d][0]/series['SMH'][first]) for d in days}
        events,catalog={},{}
        for s,nav in series.items():
            full=sorted(nav); idx={d:i for i,d in enumerate(full)}
            events[s],catalog[s]={},{}
            for label,(freq,threshold,minor) in LEVELS.items():
                w=[describe(x,full,nav,idx,minor) for x in swings(groups(full,freq),nav,threshold)]
                events[s][label]=w; catalog[s][label]=summaries(w)
        cohorts=conditional(days,series['双尺合成'],opening,features(days,market,beta),primary)
        sample=sample_groups(cohorts)
        report(catalog,sample,events['双尺合成']['日 (.05)'])
        jm8_v11.write_frozen(RUN/'events.json',dict(waves=events,signals=cohorts))
        result=dict(strategy_id=ID,strategy_version=VERSION,catalog=catalog,conditional=sample,
                    protocol_sha256=Z1.digest(RUN/'protocol.json'),
                    artifacts_sha256={n:Z1.digest(RUN/n) for n in ('report.md','events.json')})
        jm8_v11.write_frozen(RUN/'results.json',result)
    print(RUN/'report.md',flush=True)


if __name__=='__main__':
    run()
