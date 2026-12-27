"""WX39A. Phase intervention experiment, not an adaptive trading policy."""
from .z8_wx38_effects import *
from . import z8_wx38_switches as active
import inspect,textwrap
phases=[0,1,2,3];bits=[0,1,3,4]
def config39():
    p=read_json(A/'protocol.json')
    p.update(strategy_id='Z8.WX39-cycle',variants={f'Z8.WX39-{label(anchor)}-{names[k]}-{tags[g]}@1.0.0':[anchor,k,g]for anchor in [0,4]for k in bits for g in phases},
      data_visibility=dict(source=verified(A),clock=verified(study),script=digest(Path(__file__)),engine=digest(Path(active.__file__))))
    p['parameters'].update(stage='仅改一个环节，在J01和全程JV04两个底座分别重放。各试验从原始库存开始。F含历史配额，不能低成本按日换账，故全程保留或全程关闭，不能理解为单日开关。W仅该阶段的换仓减仓首次与余量报价用D25；木在原J49上只于该阶段解除对新增的限制，其他阶段仍按原J49；T仅该阶段允许建立或增加保护，其余阶段不追加、照常解除；金只允许该阶段执行JD03新增的折扣点数，恢复按原逐日变化解除，目标从不比JD03更紧，离开阶段不突然撤掉已有保护。上游已有规则与第三仓原授权不变。',
      evaluation='按21/63判断，成对计算整个剩余路径，包含切换及跨阶段溢出。主比较为对同底座同机制不干预路径的双成本变化。木以原J49为参照，同时全部对J01核对。计算当期与其他时期相对净收益、最大回撤、压力和主责。没有用户给定风险交换率，按不牺牲完整净收益与不扩大尾损、最大回撤或压力审查。出现显著机会成本，不以评估分豁免。对阶段收益增量允许的成本上限仅为对应净优势能抵偿的金额。阶段没有对应操作即标注无覆盖。')
    p['scoring']='检验从全期干预的历史阶段损失能否指向后续有用阶段。第252期起每126期验证，把过去共同改善最大阶段与下一段实际干预比较，训练止于当前收盘。每期一票，禁止使用预知后果选时段。原历史开发证据，未授权替换。'
    return p
def phase_run(c,anchor,bit,g,clock):
    js=anchor|(1<<bit);k=names[bit]
    enabled=clock==g
    def supplier(c0):
        old0,gap=inputs(c0);a={t:dict(v)for t,v in old0.items()}
        if bit==1:gap=np.where(np.r_[enabled,False],0.,gap)
        if bit==4:
            key='VD'if anchor else 'D';raw=a[key]['lim'][:,0]
            down=0.;gate=np.ones(len(raw))
            for t in range(1,len(raw)):
                change=raw[t-1]-raw[t]
                if change<0 or (t<len(enabled) and enabled[t]):down=np.clip(down+change,0.,1-raw[t])
                gate[t]=1.-down
            assert np.all(gate>=raw-1.e-10)
            a[key]['lim']=np.repeat(gate[:,None],4,1)
        return a,gap
    code=inspect.getsource(active.replay)
    hook='if rotate else limit'
    assert code.count(hook)==1
    code=code.replace(hook,'if rotate and activePhase[i] else limit')
    source=textwrap.dedent(inspect.getsource(funds.Savings.step))
    marker='self.lock+=np.clip'
    assert source.count(marker)==1
    source=source.replace(marker,'if not activePhase[i]:allowed=np.minimum(allowed,self.lock)\n    '+marker)
    env=dict(vars(funds),activePhase=enabled);exec(compile(source,'<WX39 volume limit>','exec'),env)
    agent=type('Phase',(funds.Savings,),dict(step=env['step']))
    facade=SimpleNamespace(**(vars(funds)|dict(Savings=agent)))
    local=dict(vars(active),inputs=supplier,activePhase=enabled,funds=facade)
    exec(compile(code,'<WX39 historical phase>','exec'),local)
    return local['replay'](c,js)
def run():
    C.mkdir(exist_ok=True);freeze(C,config39());print('sealed',flush=True)
    d.boot(d.state());m=dict(np.load(study/'clock.npz'));s=m['mix21'][:-1];ix=[]
    for c in cost:
        for anchor in [0,4]:
            for bit in bits:
                for g in phases:
                    v=phase_run(c,anchor,bit,g,s);name=f'{c}-{anchor}-{bit}-{g}.npz'
                    store(C/name,**v);ix.append(dict(cost=c,anchor=anchor,bit=bit,stage=g,name=name,sha=digest(C/name)))
                print(c,anchor,bit,flush=True)
    rowsave(C,'index.csv',ix);finish(C,dict(paths=len(ix),forward=0));print(verified(C))
if __name__=='__main__':run()
