"""Z3.84-86 retrospective robustness, replays of alternative top-three definitions."""
from .z3_retry85_audit import *
from . import z3_retry85_audit as src
from tools.data_center.storage import atomic_write
import csv,io
from itertools import product
CHECK=ROOT/'z3-retry-85-check-final_20261220'
def init_check():
    sim.init()
def decompose(pair):
    k,c=pair
    sim.sim.__globals__['rules']=[k]*len(sim.dates)
    v,l=sim.sim(sim.data,sim.dates,*sim.plans[c],x.Z1.FEES[c],OFFICIAL,seed=SIZE,fixed=True,full=True)
    np.testing.assert_array_equal(l['nav'],take(k,c)['path']['nav'])
    # Independent validation of all consecutive expiry states, directly from recorded orders.
    age={};marks={};detail=[]
    for row in l['cuts']:
        i,j,streak,flat,lower,q,filled,anchor,failed,quotes=row
        assert streak==age.get((i-1,j),0)
        if failed:age[i,j]=1+streak
        for start,end,limit in quotes:
            assert limit>sim.data[0][start,j,0]
        if streak:
            p=marks[i-1,j]
            assert p[1]<=quotes[0][0] and p[0]>0
            detail.append([k,c,sim.dates[i],BUCKETS[j*2+1],streak,p[0],q,filled,q-filled,anchor,quotes[0][2],quotes[1][2] if len(quotes)>1 else ''])
        marks[i,j]=(q-filled,min(len(sim.data[0]),quotes[0][0]+1440))
    pnl=np.array([[*row[7][:4],row[8],row[9],row[10]] for row in l['ledger']])
    np.testing.assert_allclose(pnl.sum(),v['pnl'],atol=1e-5)
    return pair,pnl.sum(0).tolist(),detail
def run():
    CHECK.mkdir(exist_ok=True)
    pr=read_json(OUT/'protocol.json')
    pr.update(strategy_id='z3-retry-85-check',scoring='补充事后反证，不选参。分别按每档成本的对数贡献、现金贡献撤销相对原挂法的前三正事件段。若正段不足三个，保留不足标记。在同一年度及同一币种对照固定现金差，核对资金费及成交费用。')
    pr['data_visibility'].update(source=z.pool.shared.old.verified(OUT),script=digest(Path(__file__)))
    jm.write_frozen(CHECK/'protocol.json',pr)
    ledger=read_json(OUT/'ledger.json');dates=ledger['dates'];paths=ledger['paths']
    events=pr['parameters']['events']
    tests=[];refs={};years={};fund={}
    for k in [*CONTROLS[1:],*CASES]:
        refs[k]={};years[k]={}
        for c in COST:
            nav,b=[np.array(paths[u][c]['nav']) for u in (k,LABEL)]
            cash=(np.diff(nav)/nav[:-1]-np.diff(b)/b[:-1])*SIZE
            np.testing.assert_allclose(cash.sum(),take(k,c)['stats']['pnl']-take(LABEL,c)['stats']['pnl'],atol=1e-6)
            years[k][c]={y:float(sum(x for day,x in zip(dates[1:],cash) if day.startswith(y))) for y in sorted({d[:4] for d in dates})}
            refs[k][c]={}
            for label,delta in [('log',np.diff(np.log(nav/b))),('cash',cash)]:
                val=[delta[i:j].sum() for i,j in events]
                ids=sorted([i for i,u in enumerate(val) if u>0],key=lambda i:-val[i])[:3]
                tag='off_'+LABEL+'_'+'_'.join(map(str,sorted(ids))) if ids else 'fixed'
                if ids:tests.append((k,c,tag,[(i,j,LABEL) for i,j in [events[n] for n in sorted(ids)]]))
                refs[k][c][label]=dict(ids=ids,tag=tag)
    execute(list({path(t):t for t in tests}.values()))
    lines=['# 逐成本和现金口径的前三段反证','','对照 '+LABEL+'。相对原价的现金净差，单位U。每种口径独立排序，不按结果择优。','','|版本|成本|按本成本对数差撤销|按现金差撤销|','|---|---|---|---|']
    for k,t in refs.items():
        for c,q in t.items():
            for name,v in q.items():
                a=take(k,c,v['tag'])['stats']
                v.update(gain=a['pnl']-take(LABEL,c)['stats']['pnl'],drawdown=a['calendar_dd'],calmar=a['calmar'])
            lines.append(f"|{k}|{c}|{q['log']['gain']:+.2f}|{q['cash']['gain']:+.2f}|")
    buf=io.StringIO()
    writer=csv.writer(buf)
    writer.writerow(['版本','成本','信号日','标的','连续到期未完次数','上轮未成数量','当前请求数量','当前成交数量','当前未成数量','锚价','首挂','开盘改价'])
    with ProcessPoolExecutor(max_workers=5,initializer=init_check) as pool:
        for (k,c),rows,detail in pool.map(decompose,product(NAMES,COST)):
            fund.setdefault(k,{})[c]=rows;writer.writerows(detail)
    atomic_write(CHECK/'retries.csv',buf.getvalue().encode('utf-8-sig'))
    d.save(CHECK,pr,dict(results=refs,annual=years,trace=digest(CHECK/'retries.csv')),dict(components=fund),lines)
if __name__=='__main__':run()
