"""Read pressure criteria explicitly and remove the equal-weight diagnostic from eligibility."""
from .z8_mub_audit_r1 import *
from .z8_mub_extra import out
poolB=home/'09-finalpool'
def run():
    if sealed(poolB):return
    assert all(sealed(d)for d in [auditB,histB,out])
    freeze(poolB,[auditB,histB,out],dict(scope='逐项核对文字原因。邻域中的1.5指参数扰动，不能解释为资金压力失败。等额对照单列；旧版将未批准目标和新旧第三仓全相加的上界单列。优先结论以本表为准。'))
    try:
        clean=[];excluded=[];decision=[];allRows=[]
        eligible={q['version']:q for q in table(auditB,'pool')}
        for q in table(histB,'failed'):
            if not q['version']or q['version']==refs[B]or q['gate']in ('neighbors','邻域'):continue
            assert '缺口'in q['rule'] or '超限'in q['rule']or '本金'in q['rule']
            clean.append(q)
        for v in table(histB,'inventory'):
            q=dict(eligible.get(v['version'],v))
            k=q['version']
            original=q['reason']
            q['failedGates']=sum(r['version']==k for r in clean)
            if k=='Z8.MS199-EQ@0.1.0':q['reason']='等额对照'
            elif not q['failedGates']and original=='原验收有压力失败项':
                q['reason']='历史越线'if float(q['pressure']or 0)>=1 else '仅重冲击预警'if float(q['heavy']or 0)>=1 else '缺少同口径证据'
            if k in eligible and q['reason']not in ('历史越线','原验收有压力失败项'):
                excluded.append(dict(version=k,initial=original,final=q['reason'],note='等额对照无晋升资格'if q['reason']=='等额对照'else '原失败是参数扰动，主压力峰值未达100%'))
            q['name']=k.split('@')[0].split('.')[-1]
            q['included']=q['reason']in ('原验收有压力失败项','历史越线')
            q['review']='入篮原倍率落后' if q['rawHype']=='未通过'else '入篮配平落后'if q['riskHype']=='未通过'else '入篮四格通过，主窗Calmar及回撤未通过' if k=='Z8.MS179X@0.1.0'else '不属于压力复评池或缺证'
            allRows.append(q)
            if q['included']:decision.append(q)
        assert all(v['both']!='不足'for v in decision)
        assert [v['name']for v in decision if v['both']=='通过']==['MS179X']
        csvout(poolB,'catalog',allRows);csvout(poolB,'pool',decision);csvout(poolB,'reasons',clean);csvout(poolB,'corrections',excluded)
        end(poolB,prior=len(eligible),candidates=len(decision),failures=sum(v['failedGates']>0 for v in decision),exceedances=sum(v['reason']=='历史越线'for v in decision),rawFailed=sum(v['rawHype']=='未通过'for v in decision),riskFailed=sum(v['rawHype']=='通过'and v['riskHype']=='未通过'for v in decision),hype=['MS179X'],qualified=[])
    except Exception:fail(poolB);raise
if __name__=='__main__':run()