from pathlib import Path
import json, gzip, math, hashlib, re
root=Path(__file__).parent
db=root/'data/local/soxs_template/research'
L=db/'z4-layers-r1_20261220';M=db/'z4-mechanism_20261220'
def read(p):return json.loads(gzip.decompress(p.read_bytes()) if p.suffix=='.gz' else p.read_bytes())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def verify():
    for key,digest in read(root/'manifest.json').items():assert sha(root/key)==digest
    for name in ['README.md','INDEX.md']:
        for path in re.findall(r'\]\((.*?)\)',(root/name).read_text(encoding='utf8')):
            if not path.startswith(('..','https:')):assert (root/path).exists(),path
    count=0
    for folder in [L,M]:
        result=read(folder/'results.json')
        for fn,digest in dict(result['artifacts_sha256'],**{'protocol.json':result['protocol_sha256']}).items():assert sha(folder/fn)==digest
        for fn,digest in read(db.parent/'backtest_catalog'/folder.name/'backtest_record.json')['artifacts_sha256'].items():assert sha(folder/fn)==digest
        for cost in ['main','stress']:
            for key in read(folder/'protocol.json')['parameters']['ids']:
                row=read(folder/(cost+'-'+key+'.json.gz'));n=row['path']['nav'];cal=row['path']['calendar'];m=row['metrics']
                assert n[0]==100000 and len(n)==1301 and len(cal)==1892
                assert abs((n[-1]/n[0])**(365.25/1891)-1-m['cagr'])<1e-10
                h=dd=0
                for v in cal:h=max(h,v);dd=max(dd,1-v/h)
                assert abs(dd-m['calendar_dd'])<1e-10
                assert max(abs(sum(v)-math.log(b/a)) for v,a,b in zip(row['log_parts'],n,n[1:]))<1e-9
                count+=1
    assert count==108
    for c,a in read(L/'explain.json').items():
        for k,j,t in [('O0','O7','outer'),('E','I7','inner')]:
            z=a['accounts'];diff=math.log(z[j]['metrics']['ending']/z[k]['metrics']['ending'])
            assert abs(diff-sum(b['total'] for b in a[t]))<1e-9
        for k,u in read(M/'effects.json')['rows'][c]['bridge'].items():
            assert max(abs(x+y-z) for x,y,z in zip(u['allocation'],u['remaining'],u['all']))<1e-9
    print('Verified',count,'paths, daily P&L, drawdown, attribution, manifest and links')
if __name__=='__main__':verify()
