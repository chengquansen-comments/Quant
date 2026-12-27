"""Portable audit. Run from the published folder with Python 3 and NumPy."""
from lens25 import *
import pressure30 as p30, json
def sha(f):return hashlib.sha256(f.read_bytes()).hexdigest()
def check(d,tables):
    meta=m.read(d/'results.json')
    assert sha(d/'protocol.json')==meta['protocol_sha256']
    for n,h in meta['artifacts_sha256'].items():assert sha(d/n)==h,n
    for name,items in tables.items():
        recorded=m.rows(d/(name+'.csv'))
        assert len(items)==len(recorded),name
        for i,(row,ref)in enumerate(zip(items,recorded)):
            for k,v in row.items():
                if v is None:assert ref[k]==''
                elif str(v)!=ref[k]:
                    assert math.isclose(float(v),float(ref[k]),abs_tol=2e-9,rel_tol=2e-9),(name,i,k)
    print('verified',d.name,len(tables),'tables')
def gates(d,data,ds,g,prefix=''):
    a,b=g['parameters']['primary'],g['baseline']
    for c in ['main','stress']:
        x=data[c,a,'normal']['nav'];y=data[c,b,'normal']['nav'];z=np.log(x/y)
        effect=[z[j]-z[i] for i,j in g['parameters']['events']]
        q=[float(row['log_effect'])for row in m.rows(d/(prefix+'rb_events.csv'))if row['cost']==c]
        np.testing.assert_allclose(q,effect,atol=1e-9)
        for row in m.rows(d/(prefix+'rb_windows.csv')):
            if row['cost']!=c:continue
            w=int(row['width']);start=0 if row['side']=='head'else (len(ds)-1)%w
            count=0
            for l in range(start,len(ds)-w,w):
                s=slice(l,l+w+1)
                def rank(v):return m.wealth(ds[s],v[s],v[s])['calmar']
                count+=rank(x)>rank(y)+1e-10
            assert count==int(row['wins'])
def reconcile(primary,combo):
    aux,port=m.reader(combo)
    clock=m.rows(combo/'clock.csv')
    cfg=m.read(combo/'protocol.json')
    frozen=cfg['variants']
    for d in (primary,):
        raw,solo=m.reader(d)
        ds=raw['dates'][-1301:].tolist()
        assert np.array_equal(ds,aux['dates'])
        for c in ('main','stress'):
            schedule={(v['day'],v['clock']):float(v['target']) for v in clock if v['cost']==c}
            for name,orig in frozen.items():
                if (c,orig,'normal')not in solo:continue
                a=solo[c,orig,'normal'];z=a['x'][-1301:];ex=a['exposure'][-1301:]
                units=1.;balance=0.;pos=[];values=[]
                for i,t in enumerate(ds):
                    for j in (1,0):
                        price=z[i,j];key=t,'open'if j else 'close'
                        if key in schedule:
                            amount=z[i,3]*(z[i-1,7]/z[i,7])*(1-z[i,5]/price) if j else z[i,2]
                            want=schedule[key];current=units*price;e=current+balance
                            drag=amount*cfg['costs'][c]*(1 if want*e>current else -1)
                            val=want*(e+drag*current)/(1+drag*want)
                            balance=max(0,e-val-abs(current-val)*amount*cfg['costs'][c])
                            units=val/price
                    values.append(balance+units*price)
                    pos.append(ex[i]*price*units/values[-1])
                if name==cfg['baseline']:np.testing.assert_allclose(values,aux[c+'sv12'],rtol=1.e-10)
                if name==cfg['controls'][1]:np.testing.assert_allclose(values,aux[c+'v7'],rtol=1.e-10)
                w=np.array(pos)*aux[c+'share'][:,None]*1.05*aux[c+'ratio']
                for t in ('normal','fixed','native'):
                    if (c,name,t) not in port:continue
                    q=port[c,name,t];book=q['book'];n=len(book);mult=(1-book[:,0])*book[:,11]
                    np.testing.assert_allclose(q['target'][:,4:],w[-n-1:-1]*mult[:,None],atol=1.e-9)
                    if t!='native':np.testing.assert_allclose(q['legs'][:,1],np.diff(values)/values[:-1]*aux[c+'share'][:-1]*1.05*mult,atol=1e-9)
    print('reconciled original & candidate V7 goals, returns and capital schedules')
pairs=[('inside-r2','portfolio'),('follow','linked'),('last','last-linked'),('check','check-linked')]
def unit(name,link):
    src,port=root/name,root/link
    tab,data,ds=m.single(src)
    check(src,tab)
    if name!='check':gates(src,data,ds,m.read(src/'protocol.json'))
    del tab,data
    cfg=m.read(port/'protocol.json')
    audit=p30 if name=='check' else pf
    tab,data,ds=audit.full(port)
    aux,raw=m.reader(port)
    for fn in (assess,extra):tab.update(fn(aux,raw,cfg,port))
    check(port,tab)
    if name!='check':gates(port,data,ds,cfg)
    del tab,data,raw
    reconcile(src,port)
def main():
    if (H/'inside-r2').exists():
        for f,h in m.read(H/'manifest.json').items():assert sha(H/f)==h,f
        assert sha(H/'inside'/'protocol.json')==m.read(H/'inside'/'failed_run.json')['protocol_sha256']
    for n,l in pairs:unit(n,l)
    import compare25
    compare25.render(False)
    print('verified')
if __name__=='__main__':main()
