"""JLC. Isolated simplification lab against the official JLR96 history."""
from .z8_jlf_audit import *
from . import z8_jlf_audit as prev6,z8_jlr96_official as registry
from . import z8_jlr_states as csource
from . import z8_jlr_bear as vsource
from functools import lru_cache
from collections import deque
def path7(tag):return R/('z8-jlc-'+tag+'_20261228')
S7=path7('support');C7=path7('crypto');V7=path7('semi')
account7=dict(baseline=registry.ID,clock=common6['clock'],score=common6['score'],test=principles['robustness'],
 intent='保留原组合承载、351、12期连续均龄和跨日净义务。简化两个核心的状态转换。纯实现必须全字段复现，不能因规则合并改名少计功能。改变经济输出时，分开检查双成本Calmar、收益、回撤、存量和深跌。若只靠某个稀疏反弹、换篮失效、敞口或执行，则保留母版。')
def seal7(f,tag,m,details,links):
    registry.identity()
    f.mkdir(exist_ok=True)
    p=read_json(prev6.auditdir/'protocol.json')
    for loc in [engine.L,engine.X,SV/'inside',JM/'02-targets']:
        assert verify(loc)==p['data_visibility']['sources'][str(loc.relative_to(R))]
    p.update(strategy_id='Z8.JLC-'+tag,strategy_version='0.1.0',variants={k:version(k)for k in [*ctrl,*m]},baseline=registry.ID,controls={k:version(k)for k in ctrl},parameters=dict(models=m,events=old.blocks,windows=spans,details=details,rules=account7),scoring=account7['score'])
    p['data_visibility'].update(official96=digest(registry.RECORD),links7={a.name:verified(a) for a in sorted(set(links))},scripts7={a.name:digest(a)for a in Path(__file__).parent.glob('z8_jlc*.py')})
    freeze(f,p);print(f.name,flush=True)
def state_rows():
    data=jm.data0()[0];sig=csource.make_signal(data,'two')
    sv=vsource.sv;sv.boot37()
    facts=sv.prev.compiled[0];vsource.schemes.update(vsource.bearspec)
    original=sv.bind(vsource.vector,direction=vsource.rule)(lambda t:dict(mode='guarded'))('SMH',facts,lambda t:{})
    assert list(facts)[-1301:]==d34
    rows=[]
    for ph,l,h in spans:
        days=[t for t in sig if d34[l]<=t<d34[h]]
        for i,symbol in enumerate(['ETH','SOL']):
            for name in ['div','weak','break','expand','pulse','relative','volume','rotate','block']:
                z=[]
                for t in days:
                    u=sig[t];q=data[t]['legs'][i]
                    z.append(bool(u.get(name,[0,0])[i] if name in ['pulse','relative','volume']else u.get(name,0) if name in ('rotate','block')else 'target'in u and q[name]))
                rows.append(dict(phase=ph,symbol=symbol,feature=name,**count(z)))
        names=[original[t][0]for t in d34[l:h]]
        for label in sorted(set(v[0]for v in original.values())):
            rows.append(dict(phase=ph,symbol='SMH',feature=label,**count([s==label for s in names])))
    return rows
def run():
    seal7(S7,'support',{'JLC00-R':'冻结 JLR96 信号覆盖'},dict(note='不增加市场阈值。先核实日级触发两侧及区间。加密用自然日，行业按共同决策日。'),[prev6.auditdir,T2,ZV,D5])
    rows=state_rows();rowsave(S7,'runs.csv',rows);finish(S7,dict(orders=False,forward=0));print(verified(S7))
if __name__=='__main__':
    try:run()
    except Exception as e:record_failure(S7,e);raise

