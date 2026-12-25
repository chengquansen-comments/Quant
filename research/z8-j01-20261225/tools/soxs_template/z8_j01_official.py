"""User-designated, read-only J01 review. No trading interface, no research promotion claim."""
from . import z8_jf_forward as jf, z3_decision_clock as clock, z3_execution_v18 as v18
from .backtest_catalog import catalog_lock, read_json
from tools.market.jm8_v11 import write_frozen
from tools.data_center.storage import canonical,atomic_write
from pathlib import Path
from types import SimpleNamespace
from decimal import Decimal as D,ROUND_DOWN
from datetime import datetime,timezone
import numpy as np
import argparse,json,time

ID='Z8.J01-vote-style25@0.1.0'
PARENT='Z3.73-20@0.1.0'
EXEC='Z8.345-314-priority75@0.1.0'
REG=clock.model.REG
ACTIVE=REG/'active_portfolio_review.json'
RECORD=REG/'J01-portfolio-review-v0.1.0.json'
SOURCE=jf.home.with_name('z8-jmix195-audit_20261225')/'J01.json'
PRIV=REG.parent/'private'/'j01'
LOG=PRIV/'official-v1'
START=jf.WARM
ASSETS=tuple(x+'USDT'for x in 'BTC ETH SOL HYPE SOXS SOXL SPY LLY XAU XAG BZ SPCX ANT'.split())
check=jf.require
sha=jf.digest
now=clock.shadow.now

def configuration():
    c=read_json(SOURCE)
    check(c['id']==ID==jf.j1 and c['crypto_execution']==EXEC==jf.jt.lead and c['boost']==jf.jrun.cfg[ID]
          and c['crypto_entry']==jf.style0.old314 and c['crypto_policy']==jf.style and c['redirect']==.35 and c['orders_enabled'] is False,'J01 配置不一致')
    for name,h in c['hashes'].items():check(jf.verified(jf.home.with_name(name))==h,'历史证据不一致')
    check(sha(jf.PLAN)=='02002b9cde5a5011d1fcd6385739a9ea9befe663ce981662031ab0cfb74cd58c','前瞻协议不一致')
    jf.register()
    v18.verify()
    check(read_json(clock.model.ACTIVE)['strategy']==PARENT,'底层版本不一致')
    return dict(strategy=ID,version='0.1.0',status='USER_DESIGNATED_OFFICIAL_READ_ONLY',
          parent=PARENT,clock=clock.CLOCK,execution=EXEC,entry_point='tools.soxs_template.z8_j01_official',
          read_only=True,orders_enabled=False,auto_promote=False,designated_on='2026-12-25',anchor=START,first_new=jf.START,
          cost='main',universe=list(ASSETS),third_map=dict(zip(jf.du.assets,ASSETS[7:])),source=sha(SOURCE),forward=sha(jf.PLAN),
          parameters=read_json(jf.PLAN)['parameters'],crypto_entry=c['crypto_entry'],crypto_policy=c['crypto_policy'],redirect=c['redirect'],
          parent_refs={p.name:sha(p) for p in (clock.ACTIVE,clock.model.ACTIVE,v18.ACTIVE,clock.shadow.ACTIVE)},
          files={Path(f).name:sha(Path(f))for f in (__file__,Path(__file__).with_name('z8_j01_snapshot.py'),v18.__file__,clock.shadow.__file__,v18.q.__file__)},
          validation=dict(qualified=False,reason='用户指定使用。126期胜率、前三段集中度和原大增量门槛未全过，独立前瞻继续。',audit=c['hashes']))
def pointer():
    return dict(strategy=ID,version='0.1.0',record=RECORD.name,sha256=sha(RECORD),entry_point='tools.soxs_template.z8_j01_official',
       execution=EXEC,read_only=True,orders_enabled=False,auto_promote=False)
def private(path):
    p=Path(path).resolve(strict=True)
    check(p.is_relative_to(PRIV.resolve()) and p.is_file(),'仅限本机私有目录')
    return p
def inventory(a):
    v=a['data'];eq=float(v['account:']['actualEquity'])
    check(np.isfinite(eq)and eq>0 and v['account:']['accountStatus']=='NORMAL','权益或状态待核')
    held=np.zeros(13);pending=np.zeros(13);seen=set()
    check(isinstance(v['positionRisk:'],list),'缺少实仓清单')
    for pos in v['positionRisk:']:
        if not D(pos['positionAmt']):continue
        s=pos['symbol']
        check(s in ASSETS and s not in seen and pos['positionSide']=='BOTH','存在未归属仓位或双向仓')
        seen.add(s);i=ASSETS.index(s)
        check(float(pos['markPrice'])>0,'无效持仓标记')
        held[i]=float(pos['positionAmt'])*float(pos['markPrice'])
        check(abs(held[i]-float(pos['notional']))<=max(.02,abs(held[i])*1.e-5),'仓位名义待核')
    for i,s in enumerate(ASSETS):
        check(v['algo/openAlgoOrders:'+s]==[],'条件单需单独核对')
        check(isinstance(v['openOrders:'+s],list),'在途单待核')
        for o in v['openOrders:'+s]:
            check(o['symbol']==s and o['side'] in ('BUY','SELL') and o['status'] in ('NEW','PARTIALLY_FILLED'),'普通单待核')
            rem=float(D(o['origQty'])-D(o['executedQty']))
            check(rem>=0 and float(o['price'])>0,'委托余量异常')
            if (o['side']=='SELL')==(i==4):
                pending[i]+=rem*max(float(o['price']),float(a['marks'][s][0]))
    sign=np.ones(13);sign[4]=-1
    check(np.all(held*sign>=0) and np.isfinite(held).all() and np.isfinite(pending).all(),'持仓方向或金额异常')
    check(np.count_nonzero(held[7:])<=3 and sum(held[7:]+pending[7:])<eq,'第三仓占用待核')
    return dict(equity=eq,held=held.tolist(),pending=pending.tolist(),asof=a['end'])
def derive(rows):
    # Re-run the original 351/195 allocation state. The next actual holdings enter only after
    # the previous target is formed, replacing the simulated venue, never the current signal.
    days=[r['day']for r in rows];n=len(rows)
    check(days[0]==START and all(jf.legacy.following(a)==b for a,b in zip(days,days[1:])),'J01 非连续交易日')
    signal=jf.series([r['market']for r in rows])
    vol,votes,shares=jf.votes('main',days)
    raw=np.asarray([r['parent']for r in rows])
    room=np.minimum(.90-abs(raw).sum(1),.85-jf.du.u.shock(abs(raw))).clip(0)
    px=np.array([r['market']['cl'] for r in rows])
    prices=dict(zip(jf.du.assets,np.vstack([px,px[-1]]).T))
    ds=days+[jf.legacy.following(days[-1])]
    ctx=SimpleNamespace(ds=ds,fee=jf.du.u.COST['main'],cl=prices,op={s:np.r_[col[0],col[:-1]] for s,col in prices.items()},room=room)
    book={ID:(jf.du.assets,signal,[1.]*n,'lgs',[(1.,)*6]*n,True,.5)}
    par={ID:dict(scale=np.ones((n,2)),life=5,dual=False,empty=False,cash=False,layer=False,rate=0.,fraction=1.,
                 off=[],type='constant',quote=jf.du.Q,days=ds,inv=vol,votes=votes,shares=shares,pace=jf.jrun.cfg[ID])}
    def venue(i,eq,universe,cl,op,q,wanted,deploy):
        nxt=rows[min(i+1,n-1)]['account']
        mark=np.asarray(nxt['held'][7:])
        return dict(zip(universe,mark/px[min(i+1,n-1)])),dict.fromkeys(universe,0.),0.,sum(mark),dict(confirmed=0.)
    bind=jf.jrun.factory().__globals__['du'].budget_bind
    cb,tr=bind(ctx,ID,book,par,None,'normal',trace=True,venue=venue)
    result=[]
    for i,r in enumerate(rows):
        a=r['account'];eq=a['equity'];held=np.asarray(a['held']);pending=np.asarray(a['pending'])
        check(i>0 or not np.any(held[7:]),'衔接日第三仓初值不一致')
        liquid=eq-sum(held[7:]+pending[7:])
        sign=np.ones(7);sign[4]=-1
        carry=held[:7]+pending[:7]*sign
        w=np.array(r['signal'],float)
        cb(i,eq,carry,liquid,w)
        q=tr.rows[-1]
        if i+1<n:cb.observe(i,eq,rows[i+1]['account']['equity'],None)
        third=np.array([q[s+'_target']for s in jf.du.assets])
        reserve=float(q['reserve']);core=w*(1-reserve)
        blocked=bool(np.any(pending[7:]) or sum(np.maximum(held[7:]/eq,third))>reserve+1.e-9)
        check(np.isfinite(core).all() and np.isfinite(third).all() and 0<=reserve<1 and sum(third)<=reserve+1.e-9,'本金预留异常')
        result.append(dict(day=r['day'],core=core.tolist(),third=third.tolist(),reserve=reserve,
                 boost=[float(q['cratio']),float(q['vratio'])],review_pending=blocked))
    return result
def source(day,account,market):
    model=clock.HOME/(day+'.json')
    parent=read_json(model)['outputs']['main']['target']
    signal=jf.crypto(day)['main'][day]+parent[4:]
    check(market['day']==day and clock.times(day)[2]<=account['asof'],'时点不符')
    return dict(day=day,parent=parent,signal=signal,account=account,market=market,upstream=sha(model))
def anchor():
    a=private(PRIV/'account-1798184753448.json')
    old=read_json(private(PRIV/'review-1798184753448.json'))
    check(old['hash']==sha(a)and old['day']==START and old['plan']==sha(jf.PLAN),'原检阅凭证不一致')
    r=source(START,inventory(read_json(a)),read_json(jf.PLAN)['market'])
    r['target']=derive([r])[0]
    for name in ['core','third','reserve','boost']:
        np.testing.assert_allclose(r['target'][name],old['snapshot'][name],atol=1.e-10,rtol=0)
    return r
def seal(row,parent):
    entry=dict(row,link=parent)
    return dict(entry,checksum=jf.legacy.sha(entry))
def journal():
    rows=[];parent=sha(RECORD)
    for p in sorted(LOG.glob('????-??-??.json')):
        r=read_json(p)
        check(r['checksum']==jf.legacy.sha({k:v for k,v in r.items() if k!='checksum'}),'J01 凭证摘要异常')
        check(r['day']==p.stem and r['link']==parent and r['upstream']==sha(clock.HOME/p.name),'J01 凭证断链')
        rows.append(r);parent=sha(p)
    check(rows and rows[0]['day']==START,'缺少J01衔接记录')
    check([r['target'] for r in rows]==derive(rows),'J01 相邻仓位无法复现')
    return rows,parent
def register():
    rec=configuration()
    check(clock.review()['outputs']['main']['day']==START,'本次指定的起始时钟已错过')
    r=anchor()
    LOG.mkdir(parents=True,exist_ok=True)
    with catalog_lock(LOG):
        write_frozen(RECORD,rec)
        write_frozen(LOG/(START+'.json'),seal(r,sha(RECORD)))
        journal()
        write_frozen(ACTIVE,pointer())
    return verify()
def verify(strict=False):
    check(__debug__ and read_json(ACTIVE)==pointer() and read_json(RECORD)==configuration(),'默认组合登记或冻结文件不匹配')
    z=clock.review();rows,last=journal();current=rows[-1]
    complete=current['day']==z['outputs']['main']['day']
    check(not strict or complete,'缺少最新J01决策')
    return dict(strategy=ID,execution=EXEC,read_only=True,orders_enabled=False,qualified=False,clock=clock.CLOCK,
        latest=z['outputs']['main']['day'],recorded=current['day'],complete=complete,anchor_only=len(rows)==1,
        next_close=jf.legacy.following(current['day']),current=current['target'] if complete else None,
        previous=rows[-2]['target'] if complete and len(rows)>1 else None,comparison=PARENT)
def append(a):
    info=verify()
    if info['complete']:return info
    day=info['latest']
    check(day==info['next_close'] and 0<=now()-a['end']<900000 and a['end']>=clock.times(day)[2],'时钟或账户快照待核')
    check(a['asof']>=clock.times(day)[2] and a['end']>=a['asof'],'快照早于决策')
    acct=inventory(a)
    m=jf.locally(jf.market_day,JF=PRIV/'market-cache')(day)
    r=source(day,acct,m)
    with catalog_lock(LOG):
        rows,parent=journal()
        if rows[-1]['day']!=day:
            targets=derive(rows+[r])
            check(targets[:-1]==[u['target']for u in rows],'历史目标发生漂移')
            check(now()-a['end']<900000 and clock.latest(now())==day,'快照过期')
            write_frozen(LOG/(day+'.json'),seal(dict(r,target=targets[-1]),parent))
    return verify(True)
def apply345(row,target):
    # V18 has already rounded and protected its reference against the same book.
    r=dict(row,j01=None,j01_usdt=None)
    if not r.get('book_valid') or not r.get('v18'):return r
    s=r['symbol'];v=D(r['v18']);tick=D(r['tick']);buy=r['side']=='BUY'
    if s in ASSETS[:4] and (r['category']=='主动加仓' or (not buy and target['weights'][ASSETS.index(s)]==0)):
        near=D(r['book']['bidPrice' if buy else 'askPrice'])
        directed=(near-v)*(1 if buy else -1)
        check(directed>=0,'被动价格边界异常')
        steps=(directed*75/(100*tick)).to_integral_value(rounding=ROUND_DOWN)
        v+=steps*tick*(1 if buy else -1)
    check(v>0 and (v<=D(r['book']['bidPrice'])if buy else v>=D(r['book']['askPrice'])),'价格异常')
    return dict(r,j01=str(v),j01_usdt=str(v*D(r['quantity'])))
def quote(data,info):
    target=dict(day=info['recorded'],previous=info['previous']['day'],weights=info['current']['core'],prior=info['previous']['core'])
    check(not info['current']['review_pending'] or all(x['reduce_only']for x in data['orders']),'第三仓待核，只允许复核减仓')
    check(all(D(str(x['quantity']))>0 and x['symbol'] in ASSETS[:7]for x in data['orders']),'只支持已核实双核心净差额')
    # Keep isolated previews outside the official Z3 observer chain.
    def append_local(kind,key,value):
        return dict(value=value,checksum=jf.legacy.sha(value),key=key,kind=kind)
    sh=clock.shadow
    view=SimpleNamespace(**(vars(sh)|dict(targets=lambda day:target,latest_completed=clock.latest,append=append_local)))
    view.plan=jf.locally(sh.plan,targets=view.targets,latest_completed=clock.latest,append=append_local)
    q=jf.locally(v18.plan,sh=view)(data)['value']
    check(q['target']==target,'相邻权重不符')
    return dict(q,policy=EXEC,quotes=[apply345(x,target)for x in q['quotes']])
def plan(path):
    path=private(path);data=read_json(path)
    info=verify(True)
    check(not info['anchor_only'] and data['day']==info['recorded'],'旧信号不得补挂')
    check(data.get('reconciled') is True and data.get('conflicts_checked') is True,'未完成实仓与在途核对')
    check(data['account_ms']>=clock.times(data['day'])[2],'对账时间早于决策')
    check(all('position_quantity'in x for x in data['orders']),'未核持仓')
    for x in data['orders']:
        held=D(str(x['position_quantity']));amount=D(str(x['quantity']))
        sign=-1 if x['symbol']==ASSETS[4] else 1
        check(sign*held>=0 and x['side'] in ('BUY','SELL'),'持仓或委托方向异常')
        opening=(x['side']=='BUY')==(sign>0)
        check(x['reduce_only'] is (not opening) and (opening or amount<=abs(held)),'减仓数量或开平标记异常')
        if opening:check(sign*info['current']['core'][ASSETS.index(x['symbol'])]>0,'无持仓许可')
    value=quote(data,info)
    folder=PRIV/'previews';folder.mkdir(exist_ok=True)
    write_frozen(folder/(str(value['asof'])+'.json'),value)
    return value
def main():
    check(__debug__,'禁止关闭核验')
    p=argparse.ArgumentParser()
    p.add_argument('action',choices=['designate','verify','append','plan','targets'])
    p.add_argument('path',nargs='?')
    args=p.parse_args()
    if args.action=='designate':result=register()
    elif args.action=='append':
        check(args.path,'缺少当日已核对的快照')
        result=append(read_json(private(args.path)))
    elif args.action=='plan':
        check(args.path,'缺少净差额请求')
        result=plan(args.path)
    else:result=verify(args.action=='targets')
    print(json.dumps(result,ensure_ascii=False,allow_nan=False))
if __name__=='__main__':main()
