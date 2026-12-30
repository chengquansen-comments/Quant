"""Single-use, read-only MS109b account adoption. No order interface."""
import argparse
import json
from pathlib import Path
from hashlib import sha256
import numpy as np
from . import z8_ms109b_official as reg, z8_ms109b_review as review
from . import z8_ms109b_inventory as inv, z8_msz_capital as cap
from .z8_jx43_guard import live_room
from .z8_jlr96_official import check, digest, read_json, write_frozen, canonical, catalog_lock

ID = 'Z8.MS109b-takeover@0.1.0'
DAY = '2026-12-29'
PRIOR = '2026-12-28'
ROOT = review.HOME
DEST = ROOT.parent / 'ms109b-takeover-v0.1.0'
RECEIPT = DEST / 'first.json'
# Immutable input fingerprints for this single handoff. No account material here.
FEEDS = {
    'daily-source-20261229.json': '0933f75b6e59743a075605f4f20ba5560bfb9f188e518c5bcc73668b7cf5babd',
    'main-sv44-market-20261229.npz': 'e3e4fe4ed8747bd8a18941a1b961568bc1c391ad26b9fcdb3f6c5d4456fbb309',
    'requests-pre-allocation-20261229.json': 'c9d424d255a0c488215273cb9a1a067140d4dcb8e32ee3359b1fbb4a162d2e36',
    'stress-sv44-market-20261229.npz': '6e87c4d31d18d9e8d05f27b59f68568287f461c5c7c77b87e0435b09b08d92d8',
    'direction-2026-12-29.json': '34e1b3fab33a148d2c28fe1861855a7da0b4d96ee10cf06518a9f1bad5381dc7',
    'signals-2026-12-29.json': '168d1f2c18b58a6166aa91d44e17dd62bf1c3556955cb04e4ef655ab69926782',
}


def inputs():
    from . import z8_jf_paper as paper, z8_msy_math as slope
    reg.identity()
    for name, h in FEEDS.items():
        check(digest(ROOT/name) == h, '市场输入摘要变化 '+name)
    sig = read_json(ROOT/f'signals-{DAY}.json')
    direction = read_json(ROOT/f'direction-{DAY}.json')
    upstream = review.clock.HOME/f'{DAY}.json'
    check(sig['strategy'] == direction['strategy'] == reg.ID and
          sig['source'] == direction['source'] == digest(upstream), '时钟或版本不符')
    check(sig['history_rows'] == direction['matched_direction'] == 1301 and
          sig['history_max_error'] == 0 and direction['day'] == sig['day'] == DAY,
          '历史衔接未通过')
    days = [PRIOR, DAY]
    frame = read_json(ROOT/'requests-pre-allocation-20261229.json')
    check(frame['strategy'] == reg.ID and not frame['orders_enabled'], '独立来源不符')
    rows = frame['data']
    # Avoid the first-row warm-start convention when checking the two real dates.
    _, votes, shares = paper.votes('main', ['2026-12-24', *days])
    for cost in ('main','stress'):
        ref = reg.R/'z8-sv43-r_20261229'/'inside2'/f'{cost}-SV44-live.npz'
        with np.load(ROOT/f'{cost}-sv44-market-20261229.npz') as v, np.load(ref) as hist:
            check(v['dates'][-2:].tolist() == days, '半导体日期不符')
            for col in ('dates','x','e'):
                np.testing.assert_array_equal(v[col][:1301], hist[col])
            np.testing.assert_allclose(v['brake'], slope.slope_brake(v['x'][:,0], False, True))
            if cost != 'main':
                continue
            for i, day in enumerate(days, -2):
                s = sig['crypto'][i]
                a = rows[day]
                check(s['day'] == day and s['upstream_unit_match'], '周期不符')
                np.testing.assert_allclose(votes[i,::2], a['votes'], atol=1e-12)
                np.testing.assert_allclose(shares[i], a['shares'], atol=1e-12)
                scales = s['scales']
                coin = np.array(s['raw'])*[scales[0], *([min(scales[1:])]*3)]
                # In these two sessions the V7 protection coefficient is exactly one.
                permits = read_json(review.clock.HOME/f'{day}.json')['outputs']['main']['permitted']
                check(permits[4:] == [1.,1.,1.], '上游许可不符')
                semi = v['e'][i]*shares[i,1]*1.05
                np.testing.assert_allclose(np.r_[coin,semi]*1.075,a['request'],rtol=1e-10,atol=1e-12)
                check(v['brake'][i] == a['brake'], '减速不符')
    scores = sig['third']['scores']
    slot = int(np.argmax(scores)) if max(scores)>0 else -1
    check(sig['third']['month']=='2026-12-01' and slot==3 and sig['third']['slot']=='BNO','月选不符')
    return rows[DAY], slot, digest(upstream)


def adopt(row, slot, held, pending, ages, equity):
    held, pending, ages = map(lambda x: np.asarray(x,float), (held,pending,ages))
    check(held.shape==(11,) and pending.shape==(11,) and ages.shape==(7,) and
          np.isfinite(np.r_[held,pending,ages,equity]).all() and equity>0, '接管数据无效')
    check(not pending.any() and not held[7:].any(), '未结清义务或第三仓须独立复核')
    check((held[:7]*review.SIGN>=0).all() and (ages>=0).all() and
          not ((held[:7]==0)&(ages!=0)).any(), '持仓或仓龄错误')
    core = np.asarray(row['request'],float)
    check(core.shape==(7,) and (core*review.SIGN>=0).all() and np.isfinite(core).all(), '申请错误')
    check(slot in range(-1,4), '第三仓标的异常')
    votes = np.asarray(row['votes'])
    check(votes.shape==(2,) and ((votes>=0)&(votes<=1)).all(),'双票不完整')
    # First adoption only. Never represent these values as yesterday's decisions.
    initial = dict(age_cut=[0.,0.],deferred=0.,recovering=False,next_v7=held[4:7].tolist())
    window, need = cap.demand(None,core,held[:7],pending[:7],3)
    risk = review.risk_fn(equity)
    envelope = np.maximum(abs(held[:7]), abs(core))
    room = live_room(held[:7],1.,core,.5)
    space = max(0.,(.8-risk(envelope,0.))/(.45+1.05*.15*.55+.01))
    reserve = min(.025, room, space)
    check(reserve > 0., '无第三仓余量，需要独立检查增强启动条件')
    third, refund = cap.request(slot,reserve,held[7:],need)
    check(refund==0. and risk(envelope,float(sum(third)))<=.8, '新增压力未通过')
    # A positive reserve disallows new 63/252 enhancement on this first step.
    gross = (1.-reserve)*np.array([sum(abs(core[:4])),sum(abs(core[4:]))])
    boost, _ = cap.paced(gross,np.zeros(2),np.zeros(2),np.ones(2))
    raw = core*(1.-reserve)*np.repeat(boost,[4,3])
    f = dict(day=DAY,pre_age_core=raw.tolist(),prior_core=held[:7].tolist(),
             held=held.tolist(),pending=pending.tolist(),inventory_age=ages.tolist(),
             boost=boost.tolist(),reserve=reserve,third_limit=reserve,third=third.tolist(),
             brake=row['brake'])
    result = review.close(f,initial,equity)
    goal = np.asarray(result['core'])
    # No use of proceeds from unfilled exits. Check all buys first.
    pressure = risk(np.maximum(abs(held[:7]),abs(goal)),float(sum(third)))
    check(result['pressure_after']<=.975 and pressure<=.8 and
          not result['submission_approved'], '超限或权限异常')
    return dict(initial_at_adoption=initial,frame=f,approval=result,
                buy_first_pressure=pressure,inventory_pressure=risk(held[:7],0.),
                continuation=dict(window=[a.tolist() for a in window],granted=(boost-1).tolist(),
                                  prevnom=((boost-1)*gross).tolist(),ramp=reserve,
                                  last=float(sum(third)),slot=slot,**result['state']))


def derive(end, recorded):
    check(__debug__ and end<=recorded and recorded-end<900000,'快照过期')
    row, slot, upstream = inputs()
    source = ROOT/f'live-{end}.json'
    activity = ROOT/f'activity-{end}.json'
    history = ROOT/f'verified-since-flat-{end}.json'
    raw,a,h = map(read_json,(source,activity,history))
    check(raw['end']==a['end']==end and review.clock.times(DAY)[2]<=raw['asof']<=end
          and end-raw['asof']<=60000 and review.clock.latest(recorded)==DAY,'快照窗口不符')
    check(a['sha']==digest(source) and h['snapshot']==a['snapshot']==source.name and
          a['day']==DAY and a['prior']==PRIOR and a['start']==review.clock.times(PRIOR)[2]
          and a['cost']=='main' and a['scope']==list(review.account.ASSETS),'账户范围不符')
    check(not (a['missing'] or a['orders'] or a['fills']) and
          all(not v for k,v in raw['data'].items() if 'Orders:' in k), '需逐单复核')
    acct = review.account.inventory(raw)
    check(not any(acct['held'][11:]+acct['pending'][11:]),'发现外部头寸')
    traced = inv.reconcile(raw,h['positions'],DAY)
    check(set(traced)=={x['symbol'] for x in raw['data']['positionRisk:']} and
          len(traced)==len(h['positions']), '实际仓龄未核齐')
    ages = [traced[s]['age'] if s in traced else 0. for s in review.ASSETS[:7]]
    e = acct['equity']
    result = adopt(row,slot,np.array(acct['held'][:11])/e,np.array(acct['pending'][:11])/e,ages,e)
    return dict(strategy=ID,parent_strategy=reg.ID,registration=digest(reg.RECORD),
                source_code=digest(Path(__file__)),decision_ms=review.clock.times(DAY)[2],
                upstream=upstream,market=FEEDS,equity=e,assets=review.ASSETS,request=row,
                inventory=traced,at=end,recorded_ms=recorded,cost='main',
                sources={s.name:digest(s) for s in (source,activity,history)},
                read_only=True,orders_enabled=False,backfill=False,**result)


def run(end=None):
    if end is not None:
        check(not RECEIPT.exists(),'禁止重复接管')
        state=reg.verify()
        check(state['independent_records']==0 and state['asof']==state['upstream']==DAY
              and not state['complete'],'原版状态已变化')
        now=review.account.now()
        result=derive(end,now)
        DEST.mkdir(exist_ok=True,parents=True)
        with catalog_lock(DEST):
            check(not RECEIPT.exists() and review.account.now()-end<900000,'重复接管或已过期')
            write_frozen(RECEIPT,dict(body=result,sha256=sha256(canonical(result)).hexdigest()))
    data=read_json(RECEIPT)
    b=data['body']
    check(data['sha256']==sha256(canonical(b)).hexdigest(),'接管凭证摘要异常')
    check(canonical(derive(b['at'],b['recorded_ms']))==canonical(b),'独立复核不一致')
    return b


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('action',choices=['adopt','verify'])
    parser.add_argument('snapshot_end',type=int,nargs='?')
    args=parser.parse_args()
    check((args.action=='adopt')==(args.snapshot_end is not None),'接管须指定快照，复核不接受新快照')
    result=run(args.snapshot_end)
    print(json.dumps(result['approval'],ensure_ascii=False))
