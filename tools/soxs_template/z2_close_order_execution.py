"""Isolate Z2 close-posting and weekend limit-window execution research."""

from datetime import date
from math import fsum
from pathlib import Path

from tools.data_center.storage import atomic_write
from tools.market import jm8_v11

from . import z1_limit_quote_explore as soxs, z2_bottom_entry_through_latest as latest
from .backtest_catalog import catalog_lock, read_json

ID, VERSION = 'z2-close-order-execution', '0.1.0'
RUN = latest.RUN.parent/'z2-close-order-execution_20261211'
SEMI = {'close-hold':'keep_first_limit','open-only':'two_stage','close-reprice':'two_stage',
        'close-reduce-reprice':'reduce_at_open','close-half-hold':'shallow_keep'}
CRYPTO = ('friday-24h','weekend-hold','sunday-reprice')
HOUR = latest.HOUR
DAY = 24*HOUR
FIRST = '2025-09-05'
EARLY = .0025
PASSIVE = .0005
EPS = 1e-12
NATIVE = soxs.native


def ident(name):
    return f'z2-limit-{name}@{VERSION}'


def semiconductor(tape):
    rows=read_json(tape/'sessions.json')['scenarios']
    bars=NATIVE.mark_rows(tape/'soxs_minutes.csv')
    funding=tuple(NATIVE.execution.Funding(t['time_ms'],NATIVE.ASSET,t['rate'],t['mark'])
                  for t in read_json(tape/'funding.json')['events'])
    results={ident(name):{} for name in SEMI}
    histories={}
    for cost, sessions in rows.items():
        observed=[NATIVE.observe(day,bars) for day in sessions]
        assert len(sessions)==80 and all(o[-1] for o in observed)
        at_open=[(w,tuple(p for p in prints if p.time_ms>w.open_ms),marks,ok)
                 for w,prints,marks,ok in observed]
        for name,mode in SEMI.items():
            daily,fills=soxs.replay(sessions,at_open if name=='open-only' else observed,funding,'fixed_100k',cost,mode)
            assert daily[-1]['date']==sessions[-1]['date']
            metrics=soxs.metrics(daily,fills)
            # Mark any residual quantity at the same terminal close for a diagnostic all-request cost.
            end_marks={d['date']:d['close_mark_px'] for d in sessions}
            paid=fsum(f['quantity']*(f['price']-f['anchor'])+f['fee'] for f in fills)
            missed=fsum((d['target']-d['close'])*(end_marks[d['date']]-d['anchor'])
                        for d in daily if d['authorized'] and d['target'] is not None)
            target_notional=fsum(d['submitted']*d['anchor'] for d in daily if d['authorized'])
            metrics['marked_residual_cost_bps']=10000.*(paid+missed)/target_notional if target_notional else None
            results[ident(name)][cost]=metrics
            histories.setdefault(ident(name),{})[cost]=dict(daily=daily,fills=fills)
        print(cost,'SOXS五个执行窗口已回放',flush=True)
    return results,histories


def weekend_requests(plan, market):
    timeline=sorted(plan)
    prices={s:{q[0]:(q[1],q[5]) for q in rows} for s,rows in market.items()}
    events=[]
    for i,d in enumerate(timeline[1:],1):
        if d<FIRST or date.fromisoformat(d).weekday()!=4 or i+3>=len(timeline):
            continue
        start=latest.x.r.closes(d)
        assert [latest.x.r.closes(t) for t in timeline[i:i+4]]==[start+j*DAY for j in range(4)]
        previous=plan[timeline[i-1]]
        for s,today in plan[d].items():
            old=previous[s]
            step=today-old
            if abs(step)<=EPS:
                continue
            direction=1 if step>0. else -1
            expiry=start+3*DAY
            for j,check in enumerate(timeline[i+1:i+4],1):
                if direction*(plan[check][s]-old)<abs(step)-EPS:
                    expiry=start+j*DAY
                    break
            source=prices[s]
            stamps=range(start,start+3*DAY,HOUR)
            if start-HOUR not in source or any(t not in source for t in stamps):
                raise ValueError(f'周末观测缺口 {s} {d}')
            anchor=source[start-HOUR][1]
            sunday=source[start+2*DAY-HOUR][1]
            end_mark=source[start+3*DAY-HOUR][1]
            first=anchor*(1.-direction*EARLY)
            proposed=sunday*(1.-direction*PASSIVE)
            refreshed=min(anchor,proposed) if direction>0 else max(anchor,proposed)
            action='减仓' if old*direction<0. and abs(step)<=abs(old)+EPS else '扩仓'
            event=dict(date=d,asset=s,side=action,direction=direction,target_change=abs(step),anchor=anchor,
                       price_first=first,price_sunday=refreshed,expired_hours=(expiry-start)//HOUR,
                       end_mark=end_mark,policies={})
            for name in CRYPTO:
                end=min(expiry,start+DAY if name=='friday-24h' else start+3*DAY)
                last=start+2*DAY
                crossing=None
                limit=None
                for t in range(start+HOUR,end,HOUR):
                    if name=='sunday-reprice' and t==last:
                        continue
                    limit=refreshed if name=='sunday-reprice' and t>last else first
                    if direction*(limit-source[t][0])>EPS:
                        crossing=t
                        break
                event['policies'][ident(name)]=dict(through=crossing is not None,
                     hours=None if crossing is None else (crossing-start)//HOUR,
                     quote=None if crossing is None else limit,
                     mark_cost_bps=10000.*direction*((end_mark if crossing is None else limit)/anchor-1.))
            events.append(event)
    return events


def summarize(events):
    result={}
    for group in ('全部','减仓','扩仓'):
        rows=[e for e in events if group=='全部' or e['side']==group]
        result[group]={}
        for name in CRYPTO:
            k=ident(name)
            crossed=[e for e in rows if e['policies'][k]['through']]
            want=fsum(e['target_change'] for e in rows)
            net=fsum(e['target_change']*e['policies'][k]['mark_cost_bps'] for e in rows)
            hit_weight=fsum(e['target_change'] for e in crossed)
            result[group][k]=dict(orders=len(rows),weekends=len({e['date'] for e in rows}),
                crosses=len(crossed),cross_rate=len(crossed)/len(rows) if rows else None,
                canceled_by_daily_update=sum(e['expired_hours']<72 for e in rows),
                marked_cost_bps=net/want if want else None,
                modeled_fee_cost_bps={c:(net+fee*hit_weight)/want if want else None
                                      for c,fee in (('main',5.),('stress',15.))})
    return result


def run():
    x=latest.x
    tape,_,tape_inputs=NATIVE.sources(NATIVE.TAPE)
    evidence=x.b.D.ROUTE.source_files((latest.RUN,x.pressure.GOAL.RUN,x.PH.crash.RUN))
    parent=read_json(latest.RUN/'protocol.json')
    evidence.update({x.Z1.REPO/p:h for p,h in parent['data_visibility']['sources'].items()})
    evidence.update({tape/p:h for p,h in tape_inputs.items()})
    for p in (Path(__file__),Path(soxs.__file__),Path(NATIVE.__file__),Path(NATIVE.execution.__file__)):
        evidence[p]=x.Z1.digest(p)
    x.Z1.verify_hashes(evidence)
    protocol=dict(strategy_id=ID,strategy_version=VERSION,baseline=x.BASE,
        variants={ident(n):rule for n,rule in SEMI.items()}|{ident(n):n for n in CRYPTO},
        windows=dict(soxs=['2026-07-29','2026-11-18'],crypto=[FIRST,latest.LAST]),
        capital=dict(soxs_total_equity=100000,crypto='按Z2原生目标变化对应名义权重归因'),
        costs=dict(soxs=NATIVE.FEES,crypto_hypothetical_bps={'main':5,'stress':15}),
        parameters=dict(week_utc='Friday 20:00 to Monday 20:00',crypto_first_offset=EARLY,crypto_reprice_offset=PASSIVE,
                        quote_revision='Sunday 20:00',crypto_anchor_cap='不劣于周五收盘锚',semi_capacity=.01),
        execution='SOXS 使用冻结独立晴雨的前收意图，比较收盘后首挂、开盘改单和仅开盘。'
                  '加密仅沿用已完成UTC20日线目标和底部保护，周末新日线发现原目标额度缩小时撤销模拟余额。'
                  '小时的实际成交开盘打印只作价位穿越证据，不能更改信号和时点。首挂与改价所在采样小时不记穿越。',
        scoring='SOXS代理成交率与残余按同一收盘标价后的成本；加密记录穿价概率及以共同周一价核算的残余机会成本。',
        data_visibility=dict(evidence_class='已见历史，非历史盘口',sources={p.relative_to(x.Z1.REPO).as_posix():h for p,h in evidence.items()}))
    RUN.mkdir(parents=True,exist_ok=True)
    with catalog_lock(RUN):
        jm8_v11.write_frozen(RUN/'protocol.json',protocol)
        semi,ledgers=semiconductor(tape)
        contexts,plans,_,_=latest.targets_and_prices(read_json(latest.RUN/'hype_extension.json'))
        crypto={}
        for cost,plan in plans.items():
            events=weekend_requests(plan[x.PARENT][1],contexts[cost][5])
            assert events
            crypto[cost]=summarize(events)
            ledgers[cost]=events
            print(cost,len(events),'周五目标变化完成核验',flush=True)
        render(semi,crypto)
        jm8_v11.write_frozen(RUN/'ledger.json',ledgers)
        jm8_v11.write_frozen(RUN/'results.json',dict(strategy_id=ID,strategy_version=VERSION,baseline=x.BASE,
            semiconductor=semi,crypto=crypto,protocol_sha256=x.Z1.digest(RUN/'protocol.json'),
            artifacts_sha256={n:x.Z1.digest(RUN/n) for n in ('report.md','ledger.json')}))
    print(RUN/'report.md',flush=True)


def render(semi,crypto):
    lines=[f'# Z2 收盘后挂单与周末续挂研究 `{ID}@{VERSION}`','',
           '正式参考为 `z2@1.3.0`。SOXS 为其冻结晴雨 V7 的独立原生样本，复用前收授权净目标和原模拟持仓递推。'
           '分钟价全越过限价并按对手向成交量 1% 估算成交。相同盘口下的实际排队与 Post Only 受理需要独立成交验证。', '',
           '| SOXS 方案 | 成本 | 数量完成率 | 目标完成日／授权日 | 已成交锚价和费用 bp | 残余同收盘标价后成本 bp |',
           '|---|---|---:|---:|---:|---:|']
    for n,by in semi.items():
        for c,m in by.items():
            lines.append(f"| {n} | {c} | {m['quantity_completion']:.1%} | {m['completed_targets']}／{m['authorized_days']} | "
                         f"{m['anchor_cost_bps']:+.1f} | {m['marked_residual_cost_bps']:+.1f} |")
    lines+=['','## 加密周末续挂','',
            '周五 UTC20 锚价偏被动 25bp。仅研究周五原生日线目标发生变化的四腿，包含底部规则。'
            '全天候原目标变更按每日关闭检查，授权缩小即停止旧委托。周日改单参考周日收盘，报价相对该价更被动 5bp，且成交价保护以周五收盘为限。'
            '周末各方案统一用周一 UTC20 标记未穿价的余额。穿价只来自已经工作着的订单之后的每小时实际开盘打印，比例不代表成交率。', '',
            '| 加密方案 | 成本路径 | 方向 | 候选机会／周末 | 穿价率 | 成交与未成交按共同终点估值 bp |',
            '|---|---|---|---:|---:|---:|']
    for c,block in crypto.items():
        for group,by in block.items():
            for n,m in by.items():
                lines.append(f"| {n} | {c} | {group} | {m['orders']}／{m['weekends']} | {m['cross_rate']:.1%} | "
                             f"{m['modeled_fee_cost_bps'][c]:+.1f} |")
    lines+=['','成本为负表示相对锚价有利。SOXS 样本截至 2026-11-18，含 80 个交易日。加密采用四腿原生归档，完整周末评价截至 2026-12-10。'
            '阶段研究未重算完整 Z2 组合净值。加密数据缺历史盘口、排队和逐笔成交反馈，故数值只用于筛选待验证的执行窗口。','']
    atomic_write(RUN/'report.md',('\n'.join(lines)).encode())


if __name__=='__main__':
    run()
