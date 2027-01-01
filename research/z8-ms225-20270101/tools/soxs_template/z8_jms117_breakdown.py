"""Fixed family aggregation. No new strategies or changes of ranking."""
from .z8_jms117_metrics import *
from collections import Counter
G0=root/'06b-groups'
def run():
    if (G0/'results.json').exists():return check(G0)
    check(M0)
    seal(G0,'groups',[M0,D,P,E],dict(group='按原信号及额度管理规则分别汇总搜索组，所有候选等权计数，结果只作开发与留出阶段比较。多组共享发行规则与行情，不能按独立试验估计成功概率。'),__file__)
    rr=table(M0,'ranking')
    out=[]
    for field,items in [('budget',rules.actions),('signal',rules.signals)]:
        for name in items:
            selection=[q for q in rr if q['key']in fixed and q[field]==name]
            assert len(selection)==10
            for mode in ['raw','risk']:
                for phase in ['design','late','full','actual','post']:
                    key=mode+'_'+phase
                    eligible=[r for r in selection if int(r['match'])==1 or mode=='raw']
                    if not eligible:continue
                    test=lambda r:float(r[key+'CM'])>1e-10
                    joint=lambda r:test(r)and float(r[key+'points'])>=-1.e-10 and float(r[key+'saved'])>=-1.e-10
                    out.append(dict(group=field,name=name,mode=mode,phase=phase,n=len(eligible),median=float(np.median([float(r[key]) for r in eligible])),
                        dualWins=sum(test(r) for r in eligible),both=sum(joint(r)for r in eligible),
                        medianWorst=float(np.median([float(r[key+'CM'])for r in eligible])),noGap=sum(not int(r['daily']) for r in eligible)))
    csvout(G0,'groups',out);done(G0,groups=20)
if __name__=='__main__':
    try:run()
    except Exception:fail(G0);raise
