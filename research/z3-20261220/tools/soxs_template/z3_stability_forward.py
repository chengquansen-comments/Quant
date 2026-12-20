"""Offline, private paired test for incremental Z3.99-half pricing. No quotes or orders are sent."""
from . import z3_shadow84 as sh
from decimal import Decimal as D
from datetime import datetime
from .z3_stability99 import OUT,A,CENTERS
def freeze():
    cfg=dict(id='Z3.99-local-observation@0.1.0',candidate=CENTERS[0],control=A,orders_enabled=False,
        after_ms=sh.now(),protocol=sh.q.digest(OUT/'protocol.json'),result=sh.q.digest(OUT/'results.json'),
        rule='只读既有双报价。仅登记后单币目标归零但组合未清仓，使用原挂法代表99、影子代表84。对同一请求、同一期限计算终点卖出价值净差，未卖按末价估值，暂不计资金费。不冒充真实成交或完整组合。按月分组，要求至少12个有差异月份、主压配对净差均正，移除最佳三个月后均正。缺失须单列，仅诊断。')
    path=OUT/'forward.json'
    if not path.exists():sh.official.ready.put_new(path,cfg)
    locked=sh.read_json(path)
    assert locked==dict(cfg,after_ms=locked['after_ms'])
    return locked
def payoff(t,price,fee):
    return D(t['usdt'])*(1-D(fee))+D(t['left'])*D(str(price))
def evaluate():
    import numpy as np
    cfg=freeze();sh.verify()
    events=sh.read_events()
    rows={};expected={}
    for r in events:
        if r['recorded_ms']<cfg['after_ms']:continue
        if r['kind']=='review':
            v=r['value']
            for o in v['quotes']:
                if o['reason']=='单币归零' and r['recorded_ms']<=o['start'] and o['end']+60000<=sh.now():
                    expected[o['signal_date']+'/'+o['symbol']]=o
        else:rows.setdefault(r['key'],{})[r['kind']]=r['value']
    months={};missing=[];count=0
    for k in expected:
        r=rows.get(k,{})
        f=r.get('first',{});s=r.get('settle',{})
        if f.get('reason')!='单币归零' or f.get('side')!='SELL' or s.get('status')!='配对模拟完成':
            missing.append(k);continue
        h=s['bars_sha256'];bars=np.load(sh.PRIVATE/'bars'/(h+'.npy'),allow_pickle=False)
        assert sh.textsha(bars.tobytes())==h
        count+=1
        for c,fee in [('main','.001'),('stress','.003')]:
            pair=s[c]
            delta=payoff(pair['original'],bars[-1,3],fee)-payoff(pair['shadow'],bars[-1,3],fee)
            m=months.setdefault(k[:7],dict(main=0.,stress=0.))
            m[c]+=float(delta)
    report=dict(start=datetime.fromtimestamp(cfg['after_ms']/1000,sh.q.BEIJING).isoformat(),eligible=len(expected),paired=count,missing=missing,months=months,orders_enabled=False)
    for c in ('main','stress'):
        vals=sorted((v[c] for v in months.values() if v[c]!=0),reverse=True)
        report[c]=dict(n=len(vals),net=sum(vals),without_best_three=sum(vals[3:]) if len(vals)>=4 else None,
          diagnostic=not missing and len(vals)>=12 and sum(vals)>0 and sum(vals[3:])>0)
    return report
if __name__=='__main__':print(evaluate())
