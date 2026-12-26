"""SOXX open membership research. No live registration, account access or orders."""
import argparse
from dataclasses import asdict, replace
from pathlib import Path
import json
import numpy as np
from tools.data_center.storage import atomic_write, canonical
from tools.market.jm8_v11 import write_frozen
from .backtest_catalog import ROOT, catalog_lock, digest, read_json
from . import soxx_open_portfolio as combo, soxx_open_v7 as v7
from . import soxx_open_audit as calc
from .soxx_open_engine import Rule, replay
from .soxx_open_inputs import load_inputs
from .soxx_open_support import support

FIRST, SPLIT, LAST = '2022-05-31', '2026-07-28', '2026-11-20'
VERSION = '0.1.0'
RUN = ROOT / 'soxx-open-leaders-v010-r2_20261226'
COST = {'main': (.001, .03), 'stress': (.003, .08)}
PRIMARY = Rule(63, 6, 1.5)
NEAR = dict(h42=replace(PRIMARY,horizon=42), h84=replace(PRIMARY,horizon=84),
            top4=replace(PRIMARY,slots=4), top8=replace(PRIMARY,slots=8),
            lev125=replace(PRIMARY,leverage=1.25), lev165=replace(PRIMARY,leverage=1.65))
RULES = dict(leaders=PRIMARY, **NEAR, unlevered=replace(PRIMARY,leverage=1.),
             no_gate=replace(PRIMARY,trend=False), sector=replace(PRIMARY,vehicle='sector'),
             pool=replace(PRIMARY,vehicle='pool'), passive=Rule(63,6,1.,'passive'),
             delayed=replace(PRIMARY,delay=1), partial=replace(PRIMARY,fill='half'),
             buy_first=replace(PRIMARY,fill='buy_first'))
FAMILY = list(RULES)[:9]
LABELS = dict(leaders='开放选强', h42='两月动量', h84='四月动量', top4='前四只',
              top8='前八只', lev125='上限1.25倍', lev165='上限1.65倍', unlevered='选强一倍',
              no_gate='去行业闸门', sector='同规则SOXX', pool='同规则全池等权',
              passive='SOXX一倍', delayed='选强延一日', partial='选强半成交',
              buy_first='选强先买后卖', v7='晴雨V7降频')
IDS = {k:f'SOXX-open-{k}@{VERSION}' for k in RULES} | {'v7':v7.VERSION}
PORT = ['leaders','unlevered','sector','passive','v7','partial','delayed','buy_first']


def clean(value):
    return json.loads(json.dumps(value, default=lambda v: v.tolist(), allow_nan=False))


def inputs():
    panel = load_inputs()
    books, archive = v7.load_v7()
    for c in COST:
        if tuple(d for d in books[c] if FIRST <= d <= LAST) != panel.days[panel.days.index(FIRST):]:
            raise ValueError('Calendar mismatch')
    files = [Path(__file__).with_name('soxx_open_'+n+'.py') for n in
             ('study','engine','support','audit','inputs','v7','portfolio')]
    files += [Path(m.__file__) for m in (calc.robust,calc.robust.audit,calc.robust.engine)]
    protocol = dict(strategy_id=IDS['leaders'], strategy_version=VERSION, baseline=v7.VERSION,
        variants={k:dict(name=LABELS[k],id=IDS[k],**asdict(r)) for k,r in RULES.items()},
        family=FAMILY, neighbors=list(NEAR), portfolio=PORT, portfolio_method=combo.evidence(),
        numerical_revision='保留初轮失败 soxx-open-leaders-v010_20261226。仅核销收盘市值小于前收净值一个浮点间距的碎股，零回款，记入损益。策略及选参不变。',
        diagnostics=dict(exclusion='SOXX-open-drop-{ticker}@0.1.0', reversion='SOXX-open-revert-{period}@0.1.0',
                         matched='SOXX-open-match-{comparator}@0.1.0'),
        hypothesis='行业上行时，领涨股趋势持续可能覆盖换股成本。若轮动反复、同步下跌或融资侵蚀，等仓位 SOXX 或原 V7 风险调整后占优，即不支持替换。',
        capital=100000, costs=dict(stock_and_SOXX_one_way_and_borrow=COST, v7=archive['costs'],
        basis='价格收益不含股息，前收实际负现金按自然日/365计息，闲钱零息。V7沿用原分配、空头、融资及成交口径。'),
        parameters=dict(ranking='近N个日收益完整，收盘对数收益严格大于零且超过SOXX，降序并以代码破同分，空位留现。',
            state='周末SOXX同窗收益正则加一档，否则降一档并只缩原仓，0至3档，每档最高目标的三分之一。每周重新确认，退出名单日线优先。',
            risk='无杠杆限1，其余限1.70。开盘仅按既定上限缩量，前收或跳空超限减至目标以内，不追加。检验开盘成交前后和收盘同步跌30%后余值30%维持要求。',
            stress='另测顺延一个交易日、每笔只成交一半余量取消、买单先到且旧仓不释放额度。缺价的持仓或入场不允许继续。'),
        windows=dict(warmup=panel.days[0], first=FIRST, proxy_end=SPLIT, native_end=LAST,
                     forward='冻结之后至少252个共同收益及5段独立事件，尚未观察',
                     fixed_walk='2024、2025、2026至主窗末，逐年只延长历史，不重选参数，连续持仓'),
        data_visibility=dict(clock='纽约常规收盘完成后。报告日与公开日分离，公开日后首个交易日开始使用。均为已见历史。',
            data=panel.audit, source_sha256=panel.evidence, v7=archive),
        execution='周末收盘按权益和收盘价定碎股，下一常规开盘撮合，缺额留现。不使用小时线。独立建账，终点按市值，V7按封存净值比例。',
        scoring=dict(metric='事前指定leaders。主窗相对V7双成本Calmar均提高，风险门槛及同规则SOXX、组合归因也需支持。禁止自动晋升。',
            audit=calc.robust.ID, limits=calc.robust.LIMITS, selection='9项选强族，双成本较小Calmar，8块及6块PBO，DSR按9项。对照与成交压力不参加选择。',
            events='选强任一成本持有含进出日，同一持仓与间隔不足21个空仓收益日合并。相对sector的对数贡献，逐段和逐年改回同规则SOXX复跑，另逐只剔除正损益最高三只。仅诊断。',
            matched='事后将较大平均敞口降至较低者，余额零息，日归位扣名义成本。V7使用3倍半导体等效敞口，不含SPY。'),
        code_sha256={p.name:digest(p.read_bytes()) for p in files})
    return panel, books, clean(protocol)


def bundle(panel, books, c):
    cost = COST[c]
    cases = {k:replay(panel,FIRST,LAST,r,cost) for k,r in RULES.items()}
    days = cases['leaders']['days']
    cut = days.index(SPLIT)
    marks = [books[c][d] for d in days]
    vnav = np.array([row['nav'] for row in marks])
    cases['v7'] = dict(nav=vnav/vnav[0]*100000,
                       gross=np.array([row['exposure'] for row in marks]))
    prefix = replay(panel,FIRST,SPLIT,PRIMARY,cost)
    np.testing.assert_array_equal(prefix['nav'],cases['leaders']['nav'][:cut+1])
    assert prefix['orders']==[o for o in cases['leaders']['orders'] if o['day']<=SPLIT]
    prices = panel.closes[panel.days.index(FIRST):,0]
    market = calc.returns(prices)
    def summarize(k, i, j):
        item = cases[k]
        st = calc.stats(days[i:j+1],item['nav'][i:j+1],market[i:j],item['gross'][i:j+1],
                        item['rows'][i:j] if k!='v7' else None)
        if k=='v7':
            st.update(avg_instrument_gross=np.mean([m['gross'] for m in marks[i:j]]),
                      annual_turnover=sum(m['turnover'] for m in marks[i+1:j+1])/
                      ((calc.date.fromisoformat(days[j])-calc.date.fromisoformat(days[i])).days/365.25))
        return st
    spans = {'full':(0,cut), 'contracts':(cut,len(days)-1), 'extended':(0,len(days)-1)}
    summary = {label:{k:summarize(k,a,b) for k in cases} for label,(a,b) in spans.items()}
    main = {k:{key:v[key][:cut+1] for key in ('nav','gross')} for k,v in cases.items()}
    check = {'matched_'+other:calc.matched(days[:cut+1],main['leaders'],main[other],market[:cut],cost[0])
             for other in ('v7','sector')}
    check['top_pnl'] = sorted(prefix['pnl'].items(),key=lambda kv:-kv[1])
    check['selected_names'] = len(prefix['pnl'])
    check['active_days'] = int((prefix['gross'][1:] > 0).sum())
    check['leveraged_days'] = int((prefix['gross'][1:] > 1 + 1e-9).sum())
    check['prefix_verified'] = True
    yearly = {}
    for year in range(2022,2027):
        idx = [i for i,d in enumerate(days[:cut+1]) if d.startswith(str(year))]
        yearly[str(year)] = {k:summarize(k,max(idx[0]-1,0),idx[-1])['total'] for k in LABELS}
    port = {}
    for k in PORT:
        gross = cases[k]['gross'] if k!='v7' else np.array([m['gross'] for m in marks])
        pair = combo.compare(days,calc.returns(cases[k]['nav']),gross,c)
        port[k] = pair['candidate']
        if k=='leaders':
            port.update(j01=pair['baseline'],cash=pair['cash'])
    def attribution(item,i,j):
        nav = item['nav'][i:j+1]
        unit = 100000/nav[0]
        return dict(calc.stats(days[i:j+1],nav,market[i:j],item['gross'][i:j+1]),
            contributions=item['legs'][i:j].sum(axis=0)*unit,
            resize_fee=item['resize_fee'][i:j].sum()*unit,
            mean_reserve=item['reserve'][i:j].mean())
    portfolio = {label:{k:attribution(v,a,b) for k,v in port.items()} for label,(a,b) in spans.items()}
    series = {k:v['nav'] for k,v in cases.items()}
    series.update({{'leaders':'replaced'}.get(k,'combo_'+k if k not in ('cash','j01') else k):v['nav']
                   for k,v in port.items()})
    detail = dict(rows=cases['leaders']['rows'], orders=cases['leaders']['orders'],
                  portfolio={k:port[k] for k in ('leaders','j01','cash')},
                  gross={k:v['gross'] for k,v in cases.items()})
    return days, main, summary, check, yearly, portfolio, series, detail


def study(panel, books, folder):
    paths, result, checks, annual, portfolio, curves, ledgers = ({} for _ in range(7))
    for c in COST:
        days, paths[c], result[c], checks[c], annual[c], portfolio[c], curves[c], ledgers[c] = bundle(panel,books,c)
    dates = days[:days.index(SPLIT)+1]
    market = calc.returns(panel.closes[panel.days.index(FIRST):panel.days.index(SPLIT)+1,0])
    full = {c:result[c]['full'] for c in COST}
    audit = calc.audit(dates,paths,full,FAMILY,list(NEAR),checks)
    for c,cost in COST.items():
        def rerun(**kw):
            item = replay(panel,FIRST,SPLIT,PRIMARY,cost,**kw)
            return calc.stats(dates,item['nav'],market,item['gross'],item['rows'])
        events = audit['sector_diagnostic'][c]['episodes']
        checks[c]['withdraw'] = {name:rerun(skip=name.split('_')) for name in events}
        checks[c]['year_revert'] = {str(y):rerun(skip=(f'{y}-01-01',f'{y}-12-31')) for y in range(2022,2027)}
        picks = {s for x in COST for s,v in checks[x]['top_pnl'][:3] if v>0}
        checks[c]['drop'] = {s:rerun(exclude=s) for s in sorted(picks)}
    outputs = {'curves.json':dict(days=days,paths=curves,split=SPLIT),
               'ledger.json':ledgers, 'support.json':support(panel,FIRST,SPLIT)}
    for name,item in outputs.items():
        write_frozen(folder/name,clean(item))
    return clean(dict(strategy_id=IDS['leaders'],strategy_version=VERSION,baseline=v7.VERSION,
        protocol_sha256=digest((folder/'protocol.json').read_bytes()),
        artifacts_sha256={n:digest((folder/n).read_bytes()) for n in outputs},
        results=result, annual=annual, attribution=portfolio, diagnostics=checks, audit=audit))


def run(folder=RUN, freeze=False):
    panel,books,protocol = inputs()
    folder.mkdir(exist_ok=True)
    with catalog_lock(folder):
        write_frozen(folder/'protocol.json',protocol)
        if freeze:
            print('Frozen',digest((folder/'protocol.json').read_bytes()))
            return
        if (folder/'failed_run.json').exists():
            raise ValueError('Use a fresh folder after a failed run')
        try:
            result = study(panel,books,folder)
            write_frozen(folder/'results.json',result)
        except Exception as exc:
            if not (folder/'results.json').exists():
                atomic_write(folder/'failed_run.json',canonical(dict(
                    error=str(exc),protocol_sha256=digest((folder/'protocol.json').read_bytes()))))
            raise
        print(folder.name, result['audit']['gates'])


if __name__=='__main__':
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument('--freeze',action='store_true')
    args.add_argument('--run-id',default=RUN.name)
    opt = args.parse_args()
    if not opt.run_id.startswith('soxx-open-leaders-') or Path(opt.run_id).name!=opt.run_id:
        args.error('Invalid research folder')
    run(ROOT/opt.run_id,opt.freeze)
