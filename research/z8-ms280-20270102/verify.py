"""Offline evidence verifier. No account access. Python and NumPy only."""
import csv,hashlib,json
from pathlib import Path
import numpy as np
assert __debug__,'须启用断言'
import sys
bundle=Path(__file__).resolve().parent
root=Path.cwd() if '--workspace' in sys.argv else bundle
d=root/'data/local/soxs_template/research/z8-ms280-283-btc-leverage_20270102'
cat=d.parent.parent/'backtest_catalog'/d.name
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p):return json.loads(p.read_bytes())
def rows(p):
    with p.open(encoding='utf-8-sig')as f:return list(csv.DictReader(f))
def eq(x,y):np.testing.assert_allclose(float(x),float(y),atol=1.e-9,rtol=1.e-11)
def verify():
    verify_index=read(bundle/'manifest.json')
    for path,h in verify_index.items():assert sha((root if '/' in path else bundle)/path)==h,path
    proof=read(cat/'MS283.binding.json')
    for tag,p in [('report',d/'report.md'),('state',d/'state.json'),('html',cat/'MS283.html'),('code',root/'tools/soxs_template/z8_mus_report.py')]:
        assert proof[tag]==sha(p)
    for folder,expected in proof['seals'].items():
        p=d/folder;meta=read(p/'results.json')
        assert sha(p/'results.json')==expected and meta['protocol_sha256']==sha(p/'protocol.json')
        for f,h in meta['artifacts_sha256'].items():assert sha(p/f)==h
        assert meta['results']['orders'] is False and meta['results']['promoted'] is False
        for name,digest in read(p/'protocol.json')['data_visibility']['code'].items():
            assert sha(root/'tools/soxs_template'/name)==digest
    raw=d/'01d-screen';stats=d/'02b-statistics';mt=d/'02-match';stress=d/'03-execution'
    names=read(raw/'protocol.json')['parameters']['models']
    scales=rows(mt/'fit.csv')
    windows={'actual':(109,1409),'dual':(109,1091),'post':(1091,1409),'full':(0,1409),'late':(922,1409)}
    from datetime import date
    def offset(day):return (date.fromisoformat(day)-date(2021,5,3)).days
    metrics=rows(stats/'metrics.csv')
    for c in ('main','stress'):
        with np.load(raw/(c+'-275E-raw.npz'))as x:
            ref=x['nav'];target=np.std(np.diff(ref[109:923])/ref[109:922],ddof=1)
        for k in names:
            q=next(v for v in scales if v['key']==k and v['cost']==c)
            for mode in ['raw','risk']:
                path=raw/(c+'-'+k+'-raw.npz') if mode=='raw' else d/q['folder']/(c+'-'+q['src']+'-'+q['tag']+'.npz')
                with np.load(path)as x:
                    nav=x['nav'];cal=x['cal']
                    np.testing.assert_allclose(x['rows'][:,:3].sum(1),np.diff(nav)/nav[:-1],atol=1e-10)
                    assert np.max(abs(x['goal'])-abs(x['rights'][:,7:14]))<1.e-8 and not x['goal'][:982,3].any()
                    if mode=='risk':
                        err=np.std(np.diff(nav[109:923])/nav[109:922],ddof=1)/target-1
                        eq(err,q['error']);assert int(q['passed'])==int(abs(err)<=.005)
                    for ph,(l,r)in windows.items():
                        row=next(v for v in metrics if (v['cost'],v['key'],v['mode'],v['phase'])==(c,k,mode,ph))
                        i,j=offset(row['first']),offset(row['end'])
                        ann=(nav[r]/nav[l])**(365.25/(j-i))-1
                        draw=lambda z:np.max(1-z/np.maximum.accumulate(z))
                        eq(ann,row['cagr']);eq(ann/draw(nav[l:r+1]),row['calmar']);eq(draw(cal[i:j+1]),row['dd'])
                        eq((nav[r]/nav[l])/(ref[r]/ref[l])-1,row['relative'])
                if k not in ('280B','281L','282J'):continue
                for sc in read(raw/'protocol.json')['parameters']['scenarios']:
                    with np.load(stress/(c+'-'+k+'-'+mode+'-'+sc+'.npz'))as x:
                        assert x['minutes']==2723100 and len(x['pressure'])==1300
                        if sc=='normal':np.testing.assert_array_equal(nav,x['nav'])
                        q0=next(r for r in rows(d/'04-review/stress.csv')if (r['cost'],r['key'],r['mode'],r['scene'],r['phase'])==(c,k,mode,sc,'actual'))
                        eq(x['pressure'].max(),q0['peak']);eq(x['heavy'].max(),q0['heavy'])
                        eq((np.maximum(x['pressure'],x['heavy'])>2).sum(),q0['over'])
    assert all(r['verdict']=='未通过'for r in rows(d/'04-review/verdict.csv')if r['key']in ('280B','281L','282J'))
    print('OK',len(verify_index),'files',len(names),'models, 96 execution paths')
if __name__=='__main__':verify()
