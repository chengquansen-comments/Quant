"""Bounded follow-up with original frozen evaluator and an isolated parameter scope."""
from types import FunctionType
from pathlib import Path
import numpy as np
from . import z3_st_pacing as first

PRIOR=first.f.ROOT/'z3-st-pacing_20261221'
RUN=first.f.ROOT/'z3-st-bounded_20261221'
CASES={k.replace('ST-', 'ST-Bounded-'):v for k,v in first.CASES.items()}
CENTERS=list(CASES)[1::3]


def bounded(w,prices,mode,dose):
    out=first.overlay(w,prices,mode,dose)
    for j in (1,2):
        start=None
        for i,t in enumerate(w[:,j]):
            if t==0 or i==0:
                start=None
            elif not w[i-1,j]:
                start=i
            if start is None:
                continue
            age=i-start
            if age==4:
                cap=min(w[start:i+1,j])*dose/2
                out[i,j]=max(out[i,j],t-cap)
            if age>=5:
                out[i,j]=t
    return out


def setup(src,prices,folder):
    prev=first.read_json(PRIOR/'results.json')
    assert first.digest(PRIOR/'protocol.json')==prev['protocol_sha256']
    assert first.digest(PRIOR/'ledger.json')==prev['artifacts_sha256']['ledger.json']
    p=first.read_json(PRIOR/'protocol.json')
    p.update(strategy_id='Z3-ST-Bounded',centers=CENTERS,variants=CASES,
             frozen_at_utc=first.datetime.now(first.timezone.utc).isoformat(),
             data_visibility='已见首轮结果后的探索。沿用首轮入场两档和第3次收盘双弱撤一档的目标规则。新开锚为0，锚后第4次收盘最多保留一档缺口，第5次起完全服从当日母目标，不再撤第二档。只限制目标，不假设成交。',
             scoring=p['scoring']+' 同族累计12组一并计算区块PBO与DSR，含此前未通过版本。')
    p['prior']=list(first.CASES)
    for v in (Path(__file__),PRIOR/'results.json',PRIOR/'ledger.json'):
        p['hashes'][v.relative_to(first.f.x.Z1.REPO).as_posix()]=first.digest(v)
    first.write(folder/'protocol.json',p)


def save(file,value):
    if file.name=='results.json':
        value['strategy_id']='Z3-ST-Bounded'
        names=[*first.CASES,*CASES]
        old=first.read_json(PRIOR/'ledger.json')
        new=first.read_json(RUN/'ledger.json')
        assert old['dates']==new['dates']
        matrix={}
        for c in first.COSTS:
            assert new['paths'][c][first.BASE]==old['paths'][c][first.BASE]
            paths=old['paths'][c]|new['paths'][c]
            matrix[c]=np.column_stack([np.diff(np.log(paths[n]['nav'])) for n in names])[126:]
            matrix[c]=np.expm1(matrix[c])
        value['cumulative']=dict(names=names,
            pbo={str(n):first.robust.audit.pbo(matrix,n,names) for n in (6,8)},
            dsr={k:{c:first.robust.dsr(m,i,len(names)) for c,m in matrix.items()} for i,k in enumerate(names)})
    first.write(file,value)


if __name__=='__main__':
    RUN.mkdir()
    with first.catalog_lock(RUN):
        # Same historical evaluator; no changes to the original module or registry.
        scope=dict(vars(first),CASES=CASES,CENTERS=CENTERS,setup=setup,overlay=bounded,write=save)
        try:
            FunctionType(first.run.__code__,scope)(RUN)
        except Exception as exc:
            first.write(RUN/'failed_run.json',dict(error=repr(exc)))
            raise
