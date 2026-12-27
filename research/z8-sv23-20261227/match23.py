"""Compare exactly the SV19 orders which had vanished. Test the quantity constraints separately."""
from pathlib import Path
import csv,io,sys,json,math
from collections import Counter
from diagnose import H,primary,m,encode
def rows():
    b=m.read(primary/'protocol.json')
    subject=b['parameters']['primary']
    old=m.rows(H/'old_crossings.csv')
    eps=m.rows(H/'episodes.csv')
    current={}
    for q in eps:
        if q['key']!=subject or q['case']!='normal' or not q['weekly_signal']:continue
        pair=(q['cost'],q['leg'],q['weekly_signal'])
        assert pair not in current
        current[pair]=q
    out=[]
    for before in old:
        match=current.get((before['cost'],before['leg'],before['signal']))
        assert match
        z={a:float(match[a])for a in ('early_total','cap','live_gap','weekly_request','weekly_fill')}
        assert before['day']==match['weekly_day']
        expected=min(z['live_gap'],max(z['cap']-z['early_total'],0.))
        assert math.isclose(expected,z['weekly_request'],rel_tol=1e-8,abs_tol=1e-13)
        assert z['early_total']+z['weekly_fill']<=z['cap']+1e-12
        out.append(dict(cost=before['cost'],leg=before['leg'],signal=before['signal'],day=before['day'],
            original_gap=before['baseline_gap'],sv19_gap=before['gap'],tolerance=before['tolerance'],
            sv19_request=before['order'],status=match['outcome'],**z,completion=(z['early_total']+z['weekly_fill'])/z['cap']))
    assert Counter(q['cost']for q in out)=={'main':4,'stress':4}
    return out
def run(make=False):
    content=encode(rows());p=H/'restoration.csv'
    if make and not p.exists():
        with p.open('xb')as f:f.write(content)
    assert p.read_bytes()==content
    print('verified prior lost weekly requests')
if __name__=='__main__':
    prior=H.with_name('z8-sv19-20261227')/'crossings.csv'
    if not(H/'old_crossings.csv').exists():
        with (H/'old_crossings.csv').open('xb')as f:f.write(encode([q for q in m.rows(prior)if q['key']=='Z8.SV19-early@0.1.0']))
    run(True)
