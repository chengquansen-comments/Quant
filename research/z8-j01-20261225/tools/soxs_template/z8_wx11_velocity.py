"""WX11 adverse excursion clocks, grouped across simultaneous sell legs. Post hoc attribution only."""
from .z8_wx11_exits import *
from . import z8_wx11_exits as source_ex
from collections import defaultdict
measure=R/'z8-wx11-velocity_20261226'
horizons=[1,2,4,8,12,24,48,72]
barriers=[1,3,5,10]
def observe_paths(y,c):
    joint=defaultdict(list)
    src=inspect.getsource(source_ex.episode)
    def edit(a,b):
        nonlocal src
        assert src.count(a)==1,a
        src=src.replace(a,b)
    edit('            max_units=units','''            trail=np.zeros(r['last']-t+1)
            max_units=units''')
    edit('                    pos=path.argmin()', '''                    trail[cursor-t+1:at-t+1]=path
                    pos=path.argmin()''')
    edit('                if loss>mae:', '''                trail[at-t]=-loss
                if loss>mae:''')
    edit('            result.append(r)','''            for hours in horizons:
                r['loss'+str(hours)]=-min(trail[:1+60*hours])/initial
            for b in barriers:
                hit=np.flatnonzero(trail<=-b*.01*initial)
                r['hit'+str(b)]=(hit[0]/60) if hit.size else None
            if r['kind'] in ('clear','cut_lot'):
                joint[r['kind'],r['i']].append((initial,trail,r['asset'],r['adverse']))
            result.append(r)''')
    env=dict(vars(source_ex),horizons=horizons,barriers=barriers,joint=joint)
    exec(src,env)
    rows=env['episode'](y,c,'J01','normal')
    combined=[]
    for (kind,i),items in joint.items():
        v=np.zeros(max(len(a)for _,a,*_ in items));nominal=0.
        for initial,trail,_,_ in items:
            v[:len(trail)]+=trail;v[len(trail):]+=trail[-1];nominal+=initial
        assert -min(v)<=sum(item[-1]for item in items)+1.e-5
        combined.append(dict(cost=c,i=i,signal=du.dates[i],kind=kind,phase='pre' if i<982 else 'post',legs=len(items),assets='+'.join(sorted(q[2]for q in items)),nominal=nominal,
            hours=(len(v)-1)/60,adverse=-min(v),account=-min(v)/size,relative=-min(v)/nominal,at=int(np.argmin(v))/60,cash=v[-1]))
    return rows,combined
def run():
    measure.mkdir(exist_ok=True)
    p=read_json(exitroot/'protocol.json')
    p.update(strategy_id='Z8.WX11-velocity',data_visibility=dict(source=verified(exitroot),script=digest(Path(__file__))))
    p['parameters'].update(hours=horizons,barriers=barriers,method='事后分解。同日同类退出按分钟同步合并，先完成的腿固定结算现金，未完成腿按该分钟收盘计价。同分钟按成交后标记，基础单腿最大不利变动另含该分钟成交前的最后收盘估计。分时点用各自任务截至该小时与任务结束较早者，已完成者留在分母，不相加各腿不同时间的最坏值。')
    freeze(measure,p)
    base.boot(base.prepare())
    all0=[];stats=[];daily=[]
    original=data(exitroot,'episodes')
    for c in cost:
        y=prior.execute(c,'J01')
        rr,merged=observe_paths(y,c)
        aa=[q for q in original if q['cost']==c and q['case']=='normal'and q['key']=='J01']
        np.testing.assert_allclose([q['adverse']for q in rr],[float(q['adverse'])for q in aa])
        all0+=rr;daily+=merged
        for ph,l,h in spans:
            for kind in ['cut_lot','clear','inventory']:
                seq=[r for r in rr if r['kind']==kind and l<=r['i']<h]
                for t in horizons:
                    x=np.array([r['loss'+str(t)]for r in seq])
                    stats.append(dict(cost=c,phase=ph,kind=kind,hour=t,n=len(x),p50=np.median(x),p90=np.quantile(x,.9),p95=np.quantile(x,.95),at_risk=sum(r['hours']>t for r in seq),**{'over'+str(b):sum(x>=b/100.)for b in barriers}))
    rowsave(measure,'timing.csv',all0);rowsave(measure,'day.csv',daily);rowsave(measure,'speed.csv',stats)
    finish(measure,dict(count=len(daily),forward=0));print(verified(measure))
if __name__=='__main__':run()
