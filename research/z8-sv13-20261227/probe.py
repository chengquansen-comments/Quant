import sys, json,time,math
from pathlib import Path
H=Path(__file__).resolve().parent;sys.path.insert(0,str(H.with_name('z8-sv07-20261227')))
import focus as v
import numpy as np
from collections import Counter,defaultdict
def observe():
    v.initialize();ds,px=v.mod_source()
    f=v.a;bundle=f.bundle
    results=[]
    for c in v.costs:
        class T(v.Intervention):
            def short(self,gauge,day,shares,nav,close,previous,pending,actual):
                before=len(self.audit)
                row=super().short(gauge,day,shares,nav,close,previous,pending,actual)
                if day>=v.main_day and gauge in v.eng.v5.GAUGES:
                    results.append(dict(c=c,g=gauge,d=day,shares=shares,space=nav/close-shares,actual=actual,req=pending['quantity'] if pending else 0,reason=pending['reason']if pending else '',new=row['quantity'] if row else 0,
                       extra=row['quantity']-pending['quantity'] if pending else 0,
                       market=v.raw[c][f.ids[day]],relative_ok=bundle['relative'][day]['base_restore_allowed']))
                return row
        obj=T(c,v.K,'normal',None)
        rr,_,_=obj.build()(bundle,f.inputs[c])
        live=rr[5]['native_status']
        with np.load(v.single/'parts'/(c+'_earthMetal_normal.npz'))as z:
            np.testing.assert_allclose([q['nav']for q in rr[0]['ledger'][-1301:]],z['x'][-1301:,0],rtol=1e-12)
        for q in results:
            if q['c']!=c:continue
            s=live[q['g']][q['d']]
            q['allowed']=bool(s['close_new_allowed'] and not s['weather'] and not s['trend'] and not s['ml'] and q['relative_ok'])
    return results,ds,px
if __name__=='__main__':
    rows,ds,p=observe()
    k=H/'support'
    k.mkdir(exist_ok=True)
    (k/'trace.json').write_text(json.dumps(rows,default=float),encoding='utf-8')
    for c in v.costs:
        print(c,Counter((q['reason'],q['allowed'])for q in rows if q['c']==c and q['extra']!=0.))

