"""Seal statistical checks separately from the execution gate. No minute data required."""
from .z8_mus_audit import *
Q=HOME/'02b-statistics'
def statistics():
    seal(M);seal(D)
    if (Q/'results.json').exists():return seal(Q)
    prior=archive.currentRun.familyC
    assert archive.currentRun.sealed(prior)
    freeze(Q,[D,M,prior],dict(population='沿用 MS279 累计 1653 项记录，新加17个原倍率和17个等风险记录，逐窗双成本去重。DSR计六次历史中断。固定21期同步抽块5000次，撤段为收益替换法。'))
    try:
        tab=defaultdict(list);data={}
        for mode in ('raw','risk'):
            for c in costs:data[mode,c]=rows_for_cost(c,mode,tab)
        assert all(all(v[t]for t in ('goal_le_rights','continuous','covered')) for v in tab['identity'])
        print('metrics verified',flush=True)
        walk(data,tab)
        for name,v in tab.items():csvout(Q,name,v)
        family(data,tab)
        for name in ('pbo','dsr'):csvout(Q,name,tab[name])
        save(Q,'numbers.json',dict(tab))
        finish(Q,rows={name:len(v)for name,v in tab.items()})
    except Exception:fail(Q);raise
def review():
    if (V/'results.json').exists():return seal(V)
    for p in (P,D,M,T,Q):seal(p)
    freeze(V,[D,M,T,Q],dict(scope='指定的三组对照，双成本两尺度共用相同检验，不重选，保留日级落选项。'))
    try:
        tab=defaultdict(list,read(Q/'numbers.json'))
        report_stress(tab);gates(tab)
        for key,items in tab.items():
            if not (Q/(key+'.csv')).exists():csvout(V,key,items)
        finish(V,counts={k:len(v)for k,v in tab.items()},verdict=tab['verdict'])
    except Exception:fail(V);raise
if __name__=='__main__':
    import sys
    with reserve(maximum=1,startup_mib=620,per_process_mib=440):
        (statistics if sys.argv[1]=='statistics' else review)()
