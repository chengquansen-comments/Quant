"""Local-only MS109b review facts, not a portfolio target or order plan."""
import numpy as np
from decimal import Decimal as D
from datetime import datetime,timezone,timedelta
from .z8_ms109b_snapshot import HOME
from .z8_ms109b_official import identity,read_json,digest,check,write_frozen,ID
from .z8_ms109b_review import account,risk_fn,clock

def reconcile(raw,history,day):
    schedule=clock.model.x.PH.F.schedule('2026-06-01',day)
    times=[clock.times(d)[2]for d in schedule]
    result={};present={x['symbol']:x for x in raw['data']['positionRisk:']}
    for series in history:
        sym=series['symbol']
        if sym not in present or not series['complete']:continue
        quantity=D(0);age=0.
        for entry in reversed(series['trades']):
            change=D(entry['qty']);new=quantity+change
            check(new==D(entry['remaining'])and entry['time']<times[-1]and entry['time']>=times[0],'流水数量或时点断链')
            check(new*quantity>=0 and new!=0,'持仓反向或归零')
            if abs(new)>abs(quantity):
                n=sum(t>entry['time'] for t in times)
                age=(float(abs(quantity))*age+float(abs(change))*n)/float(abs(new))
            quantity=new
        check(quantity==D(present[sym]['positionAmt']),'仓位与逐笔成交无法对齐')
        result[sym]=dict(quantity=str(quantity),age=age,fills=len(series['trades']))
    return result

def facts(activity):
    identity()
    check(activity.resolve().is_relative_to(HOME.resolve()),'本地私有输入')
    a=read_json(activity)
    source=HOME/a['snapshot']
    check(source.resolve().is_relative_to(HOME.resolve()) and digest(source)==a['sha'],'快照源不符')
    raw=read_json(source);day=a['day'];eq0=account.inventory(raw);eq=eq0['equity']
    check(not a['missing']and not a['fills']and not a['orders'] and set(a['scope'])==set(account.ASSETS),'有活动记录须另核')
    check(raw['end']==a['end']and 0<=account.now()-a['end']<900000 and day==clock.latest(account.now()),'快照过时')
    check(all(not orders for k,orders in raw['data'].items() if 'Orders:' in k),'在途须另核')
    sig=read_json(HOME/('signals-'+day+'.json'))
    check(sig['strategy']==ID and sig['source']==digest(clock.HOME/(day+'.json')) and sig['day']==day,'日线摘要不符')
    q=eq0['held'];upper=sig['crypto'][-1]['maximum_after_boost']
    pos={}
    for z in raw['data']['positionRisk:']:
        i=account.ASSETS.index(z['symbol'])
        pos[z['symbol']]=dict(qty=z['positionAmt'],mark=z['markPrice'],notional=q[i],weight=q[i]/eq,
                            above_bound=max(0.,q[i]-eq*upper[i])if i<4 else None)
    history={}
    for f in sorted(HOME.glob('*since-flat-*.json')):
        for x in read_json(f)['positions']:
            if x['complete']:history[x['symbol']]=x
    traced=reconcile(raw,history.values(),day)
    check(set(pos)==set(traced),'仍有仓位未溯源')
    core=np.array(q[:7])/eq
    stress=risk_fn(eq)(core,float(sum(q[7:]))/eq)
    weight=sum(abs(q[i])for i in range(4))
    crypto_age=sum(abs(q[i])*traced[account.ASSETS[i]]['age']for i in range(4)if q[i])/weight if weight else None
    result=dict(positions=pos,inventory=traced,account=raw['data']['account:'],day=day,
        crypto_age=crypto_age,crypto=weight/eq,inventory_only_pressure=stress,total=sum(map(abs,q))/eq,
        start=a['start'],asof=a['end'],activity=digest(activity),cash_release_approved=False,targets_verified=False)
    write_frozen(HOME/('review-'+str(a['end'])+'.json'),result)
    return result
if __name__=='__main__':
    import json
    print(json.dumps(facts(max(HOME.glob('activity-*.json'))),ensure_ascii=False))
