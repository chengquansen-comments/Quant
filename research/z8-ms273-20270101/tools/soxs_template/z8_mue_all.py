"""Finish the original eight-scenario matrix and reconcile against the early audit."""
from .z8_mue_merge import *
from . import z8_mue_complete as bulk
finalC=home/'16-all'
def run():
    if sealed(finalC):return
    roots=[auditC,integrated,bulk.addon]
    assert all(sealed(r) for r in roots)
    freeze(finalC,roots,dict(scope='合并预设八种环境。分批计算，保留10-audit的原审核，单独补记压力缺证，无重选、无晋升。',keys=subjects))
    try:
        rows=table(integrated,'scenarios')+table(bulk.addon,'scenarios')
        old=table(integrated,'union')
        union=[]
        for k in subjects:
            origin='control' if k in anchors else 'locked' if k in leadersC() else 'supplement'
            for c in costs:
                for mode in modes:
                    perf=pick(rows,key=k,mode=mode,cost=c,phase='actual')
                    assert len(perf)==8 and {q['case']for q in perf}==set(scenes)
                    def folder0(sc):
                        if sc in scenes[:2] or k in anchors+leadersC():return pressC
                        return addon if k in extras() else bulk.addon
                    data=[load(fp(folder0(sc),c,k,sc+'-'+mode))for sc in scenes]
                    for key in ('pressure','heavy'):
                        mat=np.stack([v[key]for v in data])
                        for ph in ['actual','dual','post','late','native94']:
                            l,r=phases[ph];t=mat[:,l-cut:r-cut];h=t.max(0)
                            i,day=np.unravel_index(t.argmax(),t.shape)
                            prev=one(old,key=k,cost=c,mode=mode,type=key,phase=ph)
                            assert max(h)>=float(prev['peak'])-1.e-10
                            if int(prev['n'])==8:assert max(h)==float(prev['peak'])
                            union.append(dict(key=k,cost=c,mode=mode,type=key,role=origin,phase=ph,n=8,peak=max(h),alerts=sum(h>=1.),over=sum(h>2.),date=dates[l+day],case=scenes[i],dates='|'.join(dates[l+n]for n in np.flatnonzero(h>=1.))))
        assert len(rows)==len(subjects)*160 and len(union)==len(subjects)*40
        csvout(finalC,'union',union);csvout(finalC,'scenarios',rows)
        gates=table(auditC,'gates');final=[]
        for k in variants:
            g=one(gates,key=k,gate='pressure')
            label=rb.gate(max(q['peak']for q in pick(union,key=k,phase='actual'))<=limit200)
            assert g['status'] in ('证据不足',label)
            g.update(status=label,rule='两种倍率、双成本各八种环境、两种冲击和原200%上限。所有版本补齐。')
            own=pick(gates,key=k)
            result=rb.verdict({q['gate']:q['status']for q in own})
            final.append(dict(key=k,passed=sum(q['status']=='通过'for q in own),miss=sum(q['status']=='证据不足'for q in own),failed=sum(q['status']=='未通过'for q in own),verdict=result))
        csvout(finalC,'gates',gates);csvout(finalC,'verdict',final)
        end(finalC,leaders=leadersC(),review=final,promotable=[q['key']for q in final if q['verdict']==rb.PASS])
    except Exception:fail(finalC);raise
if __name__=='__main__':run()