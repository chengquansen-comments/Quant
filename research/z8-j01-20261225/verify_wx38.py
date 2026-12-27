"""WX38-39: offline checks. Python + NumPy, original Git bytes."""
from pathlib import Path
import json,hashlib,csv,itertools,numpy as np
def verify(file):
    base='data/local/soxs_template/'
    folder=lambda k:base+'research/z8-wx'+k+'_20261227/'
    read=lambda n:json.loads(file(n).read_bytes())
    sha=lambda n:hashlib.sha256(file(n).read_bytes()).hexdigest()
    def rows(d,k):return list(csv.DictReader(file(folder(d)+k+'.csv').open(encoding='utf-8-sig')))
    for n,h in read('manifest.json').items():
        if 'wx38'in n.lower() or 'wx39'in n.lower():assert sha(n)==h,n
    dest=base+'backtest_catalog/z8-wx39-review_20261227/WX38-39'
    bind=read(dest+'.binding.json')
    assert sha(dest+'.html')==bind['html'] and sha(folder('39-review')+'standard.md')==bind['standard']
    for name,h in bind['seals'].items():
        n=base+'research/'+name+'/'
        assert sha(n+'results.json')==h
        rec=read(n+'results.json');assert sha(n+'protocol.json')==rec['protocol_sha256']
        for k,x in rec['artifacts_sha256'].items():assert sha(n+k)==x
    def get(d,n):return dict(np.load(file(folder(d)+n)))
    tag=lambda k:''.join(x for j,x in enumerate('WBFTE')if k&(1<<j))or 'J'
    factor='38-factorial';tab=rows('38-effects','metrics');count=0;series={}
    for r in rows(factor,'index'):
        x=get(factor,r['file']);k=int(r['mask']);c=r['cost'];s=r['case']
        nav=x['nav'];cal=x['cal'];dd=1-cal/np.maximum.accumulate(cal)
        np.testing.assert_allclose(np.diff(nav)/nav[:-1],x['book'][:,0]/75000,atol=1e-10)
        if s=='normal':series[c,k]=x
        t=next(z for z in tab if [z['phase'],z['key'],z['cost'],z['case']]==['all',tag(k),c,s])
        np.testing.assert_allclose([dd.max(),(nav[-1]/nav[0])**(365.25/(len(cal)-1))-1],[float(t['dd']),float(t['cagr'])])
        assert int(t['n15'])==sum(np.maximum.reduceat(dd,np.flatnonzero(dd<1e-13))>.15)
        count+=1
    assert count==106
    for c in ['main','stress']:
        w=[];tail=[]
        for k in range(32):
            if not k&1:
                left,right=series[c,k],series[c,k+1]
                q=np.minimum(left['order'][:,1:,0],right['order'][:,1:,0])
                rate=lambda z:np.sum(q*z['flow'][:,1:,0]/np.maximum(z['order'][:,1:,0],1.e-10))/q.sum()
                w.append(rate(right)-rate(left))
            if not k&8:
                def es(a):
                    v=a['nav'];return -np.sort(v[1:]/v[:-1]-1)[:65].mean()
                tail.append(es(series[c,k])-es(series[c,k+8]))
        for name,tgt,vals in [('water','water',w),('earth','metal',tail)]:
            r=next(q for q in rows('38-effects','effects')if [q[k]for k in ['cost','phase','band','source','target']]==[c,'all','21',name,tgt])
            np.testing.assert_allclose(float(r['avg']),np.mean(vals))
        for k in [0,1,4,5,20,21]:
            for case in ['normal','delay','half','stuck','thin','cross5']:
                a=get('38-challenge',f'{c}-{case}-{k}.npz')
                if case=='normal':np.testing.assert_allclose(a['nav'],series[c,k]['nav'])
                if k&1:
                    b=get('38-challenge',f'{c}-{case}-{k-1}.npz')
                    am=np.minimum(a['sales'][:,:,:,0],b['sales'][:,:,:,0])
                    rate=lambda z:np.sum(am*z['sales'][:,:,:,1]/np.maximum(z['sales'][:,:,:,0],1e-10))/am.sum()
                    row=next(q for q in rows('38-challenge','water')if [q[n]for n in ['cost','phase','case','key']]==[c,'all',case,tag(k)])
                    np.testing.assert_allclose(float(row['delta']),rate(a)-rate(b),atol=1.e-10)
    stages=['repair','expand','fade','shrink'];roles=['water','wood','fire','earth','metal']
    tab=rows('39-test','outcomes')
    for r in rows('39-cycle','index'):
        z=get('39-cycle',r['name']);v=z['nav'];c=r['cost'];k=int(r['bit']);anchor=int(r['anchor'])
        np.testing.assert_allclose(v[1:]/v[:-1]-1,z['book'][:,0]/75000,atol=1.e-10)
        root=series[c,anchor+(2 if k==1 else 0)]['nav']
        for phase,l,h in [('all',0,1300),('pre',0,982),('post',982,1300)]:
            s=next(q for q in tab if [q[n]for n in ['cost','phase','anchor','role','stage']]==[c,phase,tag(anchor),roles[k],stages[int(r['stage'])]])
            a=np.log((v[h]/v[l])/(root[h]/root[l]))
            np.testing.assert_allclose(a,float(s['up'])+float(s['down']),atol=1.e-10)
            np.testing.assert_allclose(a,float(s['inside'])+float(s['outside']),atol=1.e-10)
    decisions=[q for q in rows('39-test','guide')if q['align']=='head'and q['band']=='21'and q['width']=='126']
    assert len(decisions)==56 and sum(int(q['joint'])for q in decisions)==8
    assert len(rows('39-cycle','index'))==64
    print('Verified seven evidence bundles, 106 WX38 paths, 64 WX39 paths, 36 execution pairs and 56 decisions.')
if __name__=='__main__':verify(lambda n:Path(__file__).resolve().parent/n)