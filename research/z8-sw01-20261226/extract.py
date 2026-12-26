"""Create a compact, standalone set of public simulation measurements."""
from freeze import w, out, wx, panel, mix, j30, protocol, home
from io import BytesIO
import numpy as np
import json

def main():
    w.freeze(out,protocol())
    w.base.boot(w.base.prepare())
    d={}
    z=dict(np.load(wx[0]/'detail.npz'))
    ds=z['dates']
    d['dates']=ds
    idx=w.data(wx[0],'index')
    for k in ['book','trace','held','flow','order','cal','nav','inv']:
        d[k]=z[k][:2]
    ck=dict(np.load(wx[1]/'clock.npz'))
    np.testing.assert_array_equal(ck['dates'],ds)
    for k in ('crypto','semi','mix'):
        for f in (5,21,42):d[k+str(f)]=ck[k+str(f)]
    d['marketlog']=ck['price']
    d['repairs']=np.array([[int(q['index']),['crypto','semi','mix'].index(q['asset']),int(q['fast'])] for q in w.data(wx[1],'repairs')])
    with np.load(panel/'main.npz') as p:
        np.testing.assert_array_equal(p['dates'],ds)
        d['assets']=p['assets']
        px=p['px'][-len(ds)-126:]
        d['valid']=np.isfinite(px[126:])
        r=np.diff(np.log(px),axis=0)
        V=np.lib.stride_tricks.sliding_window_view(r,126,axis=0)
        d['score']=(np.log(px[126:])-np.log(px[:-126]))/np.maximum((V**2).sum(2)**.5,1.e-12)
    for i,c in enumerate(('main','stress')):
        assert idx[i]['key']==w.j1 and idx[i]['cost']==c
        ref=next(row for row in w.data(j30,'paths') if row['key']==w.j1 and row['size']=='75000' and row['cost']==c and row['scenario']=='normal')
        path=j30/'parts'/('%03d.npz'%int(ref['i']))
        assert w.digest(path)==ref['sha256']
        with np.load(path) as p:
            for k in ('nav','cal','book'):np.testing.assert_allclose(p[k],d[k][i],atol=1e-7,rtol=1e-11)
            d[c+'_coin']=p['hold'][:,:,[0,11]]
        with np.load(mix/(c+'_targets.npz')) as p:
            np.testing.assert_array_equal(p['dates'],ds)
            raw=p['targets'][p['keys'].tolist().index('dyn25')][:-1]
        # Original engine, cost and inventory. No changes to its targets or clock.
        y=w.fixed.run_engine(c,w.j1,75000)
        obs=w.observe(y,c)
        for k in ('nav','cal','book','trace','flow','order','held','inv'):
            np.testing.assert_allclose(obs[k],d[k][i],atol=1e-7,rtol=1.e-11)
        row=y.trace[0]
        print(c,'trace',list(row),flush=True)
        a=np.array([[[q[s+'_'+f] for f in ('target','w','pnl')] for s in d['assets']] for q in y.trace])
        d[c+'_sat']=a
        b=d['book'][i]
        core=raw*(1-d['trace'][i,:,1:2])
        core[:,:4]*=b[:,24:25]
        core[:,4:]*=b[:,23:24]
        np.testing.assert_allclose(core,y.source['chosen']/75000,atol=1e-10)
        d[c+'_core']=core
        np.testing.assert_allclose(a[:,:,0].sum(1),d['trace'][i,:,3],atol=1e-9)
        np.testing.assert_allclose(a[:,:,1].sum(1),b[:,5]/75000,atol=1e-9)
        np.testing.assert_allclose(a[:,:,2].sum(1)-b[:,16],b[:,3],atol=1e-7)
    for key in ['native','stress','prior']:
        rows=[r for r in w.data(wx[2],key) if r['key']==w.j1]
        d['wx_'+key]=np.array(json.dumps(rows,ensure_ascii=False))
    d['wx_metrics']=np.array(json.dumps([r for r in w.data(wx[3],'all') if r['key']==w.j1]))
    d['wx_calibration']=np.array(json.dumps(w.data(wx[3],'validity')))
    f=BytesIO()
    np.savez_compressed(f,**d)
    dest=out/'evidence.npz'
    if dest.exists():assert dest.read_bytes()==f.getvalue()
    else:w.atomic_write(dest,f.getvalue())
    print('matched',w.digest(dest))
if __name__=='__main__':main()
