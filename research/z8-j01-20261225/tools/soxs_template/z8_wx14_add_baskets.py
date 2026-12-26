"""Frozen alternative third-sleeve panels, no-HYPE counterfactual and the native intersection."""
from .z8_wx14_add_r2 import *
from . import z8_j31_verify as prev
from .z8_wx03_review_r2 import risk
def alt(task):
    c,k,j=task
    fn=lambda c,k,alt:execute(c,k,alt=alt)
    y=fixed.locally(base.chk.alt_run,engine=fn)(c,k,j)
    return y.nav,y.calendar
def run():
    native.mkdir(exist_ok=True)
    p=read_json(out/'protocol.json')
    p.update(strategy_id='Z8.WX14-add-baskets',data_visibility=dict(parent=digest(out/'protocol.json'),tape=verified(twelve.final),code=digest(Path(__file__)),transfers=verify(base.transfers.out)))
    p['parameters'].update(replacements=base.chk.cross.repl,holds=main,origin='7.5万，虚拟双币沿用同一开账历史，实际入篮后同窗比较。原生94期从7月29日重开，固定与复利各列，原生核心V7直接成交回放，第三仓5%流量与原深度上限。')
    freeze(native,p)
    nav=[];cal0=[];rows=[]
    def save(c,k,label,v,q,l=0,d=0):
        row=dict(cost=c,key=k,i=len(nav),group=label,total=v[-1]/v[l]-1,dd=risk(q[d:])['dd'],start=l,rel=0.,ddd=0.)
        if k!='J01':
            r=next(a for a in rows if a['cost']==c and a['key']=='J01'and a['group']==label)
            row.update(rel=(row['total']+1)/(r['total']+1)-1,ddd=row['dd']-r['dd'])
        nav.append(v);cal0.append(q);rows.append(row)
    print('two',flush=True)
    base.boot(base.prepare(two=True))
    for c,k in product(cost,main):
        y=execute(c,k)
        assert not any(t[2]==3 for t in y.source['requests'])
        save(c,k,'two',y.nav,y.calendar,982,1430)
        if k=='J01':
            orig=next(q for q in data(old.native,'two')if q['key']==k and q['cost']==c)
            np.testing.assert_allclose([rows[-1][n]for n in ('total','dd')],[float(orig[n])for n in ('total','dd')])
    print('native',flush=True)
    prev.prepare_native()
    for c,k,ledger in product(cost,main,[False,True]):
        f,fees=nt.exec_fn('liquid');fees[0]=nt.ctx[c].fee
        a,t=execute(c,k,native=(nt.sl,nt.dates,nt.tape,nt.ctx[c],f,size),continuous=ledger)
        tag='compound' if ledger else 'fixed'
        save(c,k,tag,a['nav'],a['calendar'])
        if k=='J01':
            v=next(q for q in data(old.native,'native')if q['key']==k and q['cost']==c and q['ledger']==tag and q['mode']=='liquid' and q['factor']=='1')
            np.testing.assert_allclose(rows[-1]['total'],float(v['total']),atol=1.e-10)
    print('basket',flush=True)
    tasks=list(product(cost,main,[(0,),(1,),(2,),(3,),(0,1,2,3)]))
    with ProcessPoolExecutor(2,initializer=base.boot,initargs=(base.prepare(),))as pool:
        for (c,k,j),(v,q) in zip(tasks,pool.map(alt,tasks)):
            save(c,k,'basket'+'+'.join(base.chk.cross.repl[i]for i in j),v,q)
    store(native/'paths.npz',**{'nav'+str(i):v for i,v in enumerate(nav)},**{'cal'+str(i):v for i,v in enumerate(cal0)})
    for q in rows:
        if q['key']in refs:
            prior=next(t for t in data(twelve.final,'baskets')if all(q[n]==t[n]for n in ('key','cost','group')))
            np.testing.assert_allclose([q[n]for n in ('total','dd')],[float(prior[n])for n in ('total','dd')],atol=1.e-10)
    rowsave(native,'compare.csv',rows)
    finish(native,dict(paths=len(rows),forward=0));print(verified(native))
if __name__=='__main__':run()
