from pathlib import Path
import hashlib, json
def check(resolve):
    base='data/local/soxs_template/research_champions/'
    read=lambda n:json.loads(resolve(n).read_bytes())
    digest=lambda n:hashlib.sha256(resolve(n).read_bytes()).hexdigest()
    p=read(base+'active_z3_review_execution.json')
    r=read(base+p['record'])
    assert p['strategy']==r['strategy']=='Z3.V18-u50@0.1.0'
    assert digest(base+p['record'])==p['sha256']
    assert r['parent']==read(base+'active_z3.json')['strategy']
    assert r['shadow']==read(base+'active_z3_shadow.json')['strategy']
    assert r['validation']['qualified'] is False
    assert all(v['read_only'] and not v['orders_enabled'] and not v['auto_promote'] for v in (p,r))
    for name,h in r['evidence'].items():
        assert digest(name)==h,name
    print(r['strategy'],len(r['evidence']),'evidence hashes verified')
if __name__=='__main__':check(lambda n:Path(__file__).resolve().parent/n)
