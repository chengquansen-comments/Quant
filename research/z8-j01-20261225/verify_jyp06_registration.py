"""Offline identity, dual registration and replay-artifact checks. Run without line ending conversion."""
import hashlib
import json
from pathlib import Path

BASE = Path(__file__).resolve().parent
REG = BASE / 'data/local/soxs_template/research_champions'
def read(p):
    return json.loads(p.read_bytes())

def verify():
    if not __debug__:
        raise RuntimeError('run without -O')
    def digest(p):
        return hashlib.sha256(p.read_bytes()).hexdigest()
    for name,sha in read(BASE/'JYP06-manifest.json').items():
        assert digest(BASE/name)==sha, name
    pair=REG/'active_parallel_reviews.json'
    state=read(BASE/'JYP06-validation.json')
    assert digest(pair)==state['parallel_registration']
    data=read(pair)
    assert not data['orders_enabled'] and not data['merge_orders'] and data['capital_split'] is None
    assert [r['strategy'] for r in data['members']]==['Z3.73-20@0.1.0','Z8.JYP06@0.1.0']
    for r in data['members']:
        f=REG/r['pointer']
        assert digest(f)==r['sha256']
        link=read(f)
        conf=REG/link['record']
        assert link['sha256']==digest(conf)
        rec=read(conf)
        assert rec['status']==data['status']=='USER_DESIGNATED_OFFICIAL_READ_ONLY'
        for item in (link,rec):
            assert item['read_only'] is True and item['orders_enabled'] is False
            assert item['strategy']==r['strategy']
    assert not rec['validation']['qualified'] and not rec['auto_promote']
    proof=REG/rec['evidence']['replay']
    assert digest(proof)==rec['evidence']['replay_sha256']
    paths=read(proof)['paths']
    assert len(paths)==14 and sum(state['source_comparisons'].values())==3900
    for x in paths:
        assert digest(REG.parent/'research'/x['archive'])==x['sha256']
    assert state['pre_close_refusal'] and not state['real_orders']
    print('JYP06 / Z3 peer registrations and 14 frozen archives verified.')

if __name__=='__main__':
    verify()
