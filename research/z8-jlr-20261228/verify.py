"""Verify the unmodified Git artifacts locally. No account access required."""
import hashlib,csv,json
from pathlib import Path
import numpy as np
def verify(file):
    if not __debug__:raise RuntimeError('Run without -O')
    def get(n):return json.loads(file(n).read_bytes())
    def sha(n):return hashlib.sha256(file(n).read_bytes()).hexdigest()
    def rows(n):return list(csv.DictReader(file(n).open(encoding='utf-8-sig')))
    root='data/local/soxs_template/'
    def folder(k):return root+'research/z8-jlr-'+k+'_20261228/'
    page=root+'backtest_catalog/z8-jlr-report_20261228/JLR'
    binding=get(page+'.binding.json')
    assert sha(page+'.html')==binding['html']
    for tag,n in [('report','report.md'),('config','variants.json'),('state','state.json')]:
        assert sha(folder('report')+n)==binding[tag]
    for p in ['arrays.json','manifest.json']:
        for f,h in get(p).items():assert sha(f)==h,f
    books=0;inputs=0;res={}
    for name,h in binding['seals'].items():
        base=root+'research/'+name+'/'
        assert sha(base+'results.json')==h
        a=get(base+'results.json')
        assert sha(base+'protocol.json')==a['protocol_sha256']
        for n,u in a['artifacts_sha256'].items():
            assert sha(base+n)==u,n
            if not n.endswith('.npz'):continue
            with np.load(file(base+n))as x:
                if 'nav'not in x:
                    inputs+=1
                    continue
                books+=1
                v=x['nav'];cal=x['cal']
                assert len(v)in(1301,95) and abs(v[0]-75000)<1e-7 and v.min()>0
                g=x['raw'].sum(1)if 'raw'in x else x['book'][:,1:4].sum(1)
                np.testing.assert_allclose(np.diff(v)/v[:-1],g/75000,atol=1e-9)
                if 'core'in x:
                    np.testing.assert_allclose(np.abs(x['core']).sum(1)*75000,x['book'][:,6:8].sum(1),atol=1e-5)
                    assert np.all(x['book'][:,4]/75000+1e-8>=x['prior'])
                if 'limits'in x:
                    z=x['limits'];assert np.all((z[:,2]>=0)&(z[:,2]<=z[:,1]))
                if n.startswith(('main-JLR','stress-JLR')):
                    c,k=n[:-4].split('-',1)
                    res[k,c]=((v[-1]/v[0])**(365.25/(len(cal)-1))-1,max(1-cal/np.maximum.accumulate(cal)),v[982]/v[0],v[-1]/v[982])
    assert (books,inputs,len(res))==(344,96,232),(books,inputs,len(res))
    r=rows(folder('audit')+'screen.csv')
    results={(q['key'],q['ref'],q['cost'],q['phase']):q for q in rows(folder('audit')+'metrics.csv') if q['case']=='normal'}
    assert len(r)==116
    for q in r:
        k=q['key'];ok=int(q['groups'])<=20 and int(q['signals'])<=35
        for c in ['main','stress']:
            a,b,pre,post=res[k,c]
            assert abs(a-float(q[c]))<1.e-9 and abs(b-float(q['dd'+c.title()]))<1e-9
            for ref in ['JYP06','JPL37']:
                v=results[ref,ref,c,'all']
                ok=ok and a>=float(v['cagr'])-1.e-10 and b<=float(v['dd'])+1.e-10
                for stage,g in [('pre',pre),('post',post)]:
                    assert abs(g/float(results[ref,ref,c,stage]['multiple'])-1-float(results[k,ref,c,stage]['relative']))<1e-9
        assert int(ok)==int(q['both']),k
    assert {z['key']for z in r if int(z['both'])}=={'JLR80','JLR96'}
    for c in ['main','stress']:
        for tag in ['jpl37','jyp06']:
            for rec in rows(folder('withdraw-'+tag)+'/omit.csv'):
                if rec['cost']!=c:continue
                with np.load(file(folder('withdraw-'+tag)+rec['file']))as x:
                    ref=results[tag.upper(),tag.upper(),c,'all']
                    assert abs(x['nav'][-1]/75000/float(ref['multiple'])-1-float(rec['relative']))<1e-9
    assert all(r['verdict']=='未通过'for r in rows(folder('report')+'gates.csv'))
    print('Verified 344 simulated ledgers, 96 inputs, 116 paired versions, partitions and intervention withdrawals.')
if __name__=='__main__':verify(lambda n:Path(__file__).resolve().parent/n)
