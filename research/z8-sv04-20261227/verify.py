"""Offline verification for the three stages from the published paths."""
from pathlib import Path
import hashlib,json,csv,tempfile
import numpy as np
import measure_sv as m,roles,portfolio,board
H=Path(__file__).resolve().parent
gap,single,combo=board.gap,board.single,board.combo
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def close(x,y):np.testing.assert_allclose(x,y,rtol=3e-9,atol=2e-10)
def validate(d,tables):
    doc=m.read(d/'results.json')
    assert doc['protocol_sha256']==digest(d/'protocol.json')
    for n,h in doc['artifacts_sha256'].items():assert digest(d/n)==h,n
    for name,items in tables.items():
        records=m.rows(d/(name+'.csv'))
        assert len(items)==len(records)
        for q,row in zip(items,records):
            for k,v in q.items():
                if v is None:assert row[k]==''
                elif str(v)!=row[k]:
                    assert m.math.isclose(float(row[k]),float(v),abs_tol=2.e-9,rel_tol=3.e-9),(k,v,row[k])
    print('verified',d.name)
def calibrate():
    daily=m.rows(gap/'daily.csv')
    for q in m.rows(gap/'payoff.csv'):
        days=[r for r in daily if r['cost']==q['cost']]
        days=days[:982]if q['window']=='pre'else days[982:]if q['window']=='post'else days
        y=np.array([float(t['net'])for t in days])
        x=np.array([float(t['net'if q['clock']=='whole' else q['clock']])for t in days])
        benefit=np.maximum(-x-float(q['threshold']),0)
        for n,f in ((0,'break_even_bp'),(1,'omit1_bp'),(3,'omit3_bp')):
            p=benefit.copy()
            p[np.argsort(-p)[:n]]=0
            close(np.log1p(y+p-float(q[f])/1e4).sum(),np.log1p(y).sum())
def reconcile():
    aux,port=m.reader(combo)
    raw,solo=m.reader(single)
    clock=m.rows(combo/'clock.csv')
    main=m.read(single/'protocol.json')['baseline']
    cfg=m.read(combo/'protocol.json')
    ref=cfg['baseline'];dates=aux['dates'].tolist()
    for c in ('main','stress'):
        orders={(q['day'],q['clock']):float(q['target']) for q in clock if q['cost']==c}
        rate=.001 if c=='main'else .003
        for name in [ref,cfg['parameters']['primary'],cfg['parameters']['secondary']]:
            v=solo[c,cfg['variants'][name],'normal'];z=v['x'][-1301:];a=v['exposure'][-1301:]
            wealth=[];positions=[];units=1.;cash=0.
            for i,t in enumerate(dates):
                for j in (1,0):
                    price=z[i,j];key=t,'open'if j else 'close'
                    if key in orders:
                        g=z[i,3]*(z[i-1,7]/z[i,7])*(1-z[i,5]/price)if j else z[i,2]
                        want=orders[key];current=units*price;eq=current+cash
                        d=g*rate*(1 if want*eq>current else -1)
                        owner=want*(eq+d*current)/(1+d*want)
                        cash=max(0.,eq-owner-abs(owner-current)*g*rate)
                        units=owner/price
                wealth.append(cash+price*units)
                positions.append(a[i]*price*units/wealth[-1])
            if name==ref:
                close(wealth,aux[c+'v7'])
                close(np.diff(wealth)/wealth[:-1],aux[c+'net'])
            weights=np.asarray(positions)*aux[c+'share'][:,None]*1.05*aux[c+'ratio']
            for t in ['normal','fixed','native']:
                q=port[c,name,t];book=q['book'];n=len(book)
                mult=(1.-book[:,0])*book[:,11]
                close(q['target'][:,4:],weights[-n-1:-1]*mult[:,None])
                if t!='native':
                    close(q['legs'][:,1],np.diff(wealth)/wealth[:-1]*aux[c+'share'][:-1]*1.05*mult)
    print('reconciled funding clocks, V7 marks, nominal exposures and net credits')
def main():
    if (H/'manifest.json').exists()and (H/'combo').exists():
        for k,h in m.read(H/'manifest.json').items():assert digest(H/k)==h,k
    validate(gap,{})
    calibrate()
    tab,paths,ds=m.single(single)
    validate(single,tab)
    tab,data,_=portfolio.full(combo)
    tab.update(roles.cycles(single,combo))
    validate(combo,tab)
    for d,curves in [(single,paths),(combo,data)]:
        cfg=m.read(d/'protocol.json');a=cfg['parameters']['primary'];b=cfg['baseline']
        for c in ('main','stress'):
            y=curves[c,a,'normal']['nav'];z=curves[c,b,'normal']['nav']
            diff=np.log(y/z)
            close([float(q['log_effect'])for q in m.rows(d/'rb_events.csv')if q['cost']==c],[diff[h]-diff[l]for l,h in cfg['parameters']['events']])
            for item in m.rows(d/'rb_windows.csv'):
                if item['cost']!=c:continue
                w=int(item['width']);first=(len(ds)-1)%w if item['side']=='tail' else 0
                count=0
                for i in range(first,len(ds)-w,w):
                    span=slice(i,i+w+1)
                    def score(q):return m.wealth(ds[span],q[span],z[span])['calmar']
                    count+=score(y)>score(z)+1e-10
                assert count==int(item['wins'])
    reconcile()
    with tempfile.TemporaryDirectory() as d:
        test=Path(d)/'page.html';board.build(test)
        assert digest(test)==digest(board.cat/'SV04-06.html')
    print('SV04–06 OK')
if __name__=='__main__':main()

