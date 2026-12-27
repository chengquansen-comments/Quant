"""JYP01–04. Frozen integration of obligations, repair priority and sleeve age."""
from .z8_jy_cyclefund_review import *
from . import z8_jy_cyclefund as cf
import textwrap
def here(tag):return R/f'z8-jyp-{tag}_20261228'
rootp=here('combine')
labels=['JYP01','JYP02','JYP03','JYP04']
models={k+s:dict(smooth=i%2==1,semi=31 if i>=2 else 12,h=h)
        for i,k in enumerate(labels)for s,h in [('',12 if i%2 else 10),('early',10 if i%2 else 8),('late',14 if i%2 else 12)]}
parents=['J01','JY31D','JY33L','JY34-C','JY36-R']
ids={k:pid(k)for k in models}|{k:meta34[k]for k in parents}
def openp(out,stage,details):
    out.mkdir(exist_ok=True)
    q=read_json(base34/'protocol.json')if out==rootp else read_json(rootp/'protocol.json')
    assert registration.configuration()['strategy']==j1 and not registration.configuration()['orders_enabled']
    if out==rootp:
        bind=read_json(cat(E34)/'JY34-37.binding.json')
        for f in [*pieces,E34]:assert bind['seals'][f.name]==verified(f)
        assert digest(cat(E34)/'JY34-37.html')==bind['html']
        for name,sha in q['data_visibility']['archives'].items():assert verified(R/name)==sha
        assert digest(study/'clock.npz')==q['data_visibility']['clock']
        life=R/'z8-cw11-13_20261227'/'01-age'
        q['data_visibility'].update(prior=bind['seals'],age=verify(life),review=digest(Path(registration.__file__)),overlay={f.name:digest(f)for f in Path(__file__).parent.glob('z8_jy_cyclefund*.py')})
        q['parameters']=dict(family=models,primary='JYP01',events=old.blocks,windows=spans,case=['normal',*tests,'native'],forward=0,
            scope='全程封存的 J01、JY31D、JY33L、JY34-C、JY36-R 为五条参照。模型加上前轮60条共72条局部路径。SV33与SV31同一经济路径，仅用SV31。原SV12、X109、WXC15、345、1.075和80%绝对上限不重新拟合。仅替换均龄曲线和半导体三分账。各核心仓龄和减仓作用分开。JX138的额外双核接替不与已有放大相叠。保留保护时钟及上游份额。',
            logic='三仓扣除未退出与已承诺风险，保留V7趋势。土金只给加密施加额外预算折扣，原有仓龄约束两核，水木在修复期让第三仓按真实核心增量交集分步让位。若额度回收只发生在早段、V7换版丧失保护、平滑后收益靠事件或延迟失效，停止升级。',
            support='旧JY34-C额外减仓连续段主成本26/4、压力27/4，JY36-R减少第三仓新增57/16、59/18。主成本加密达到8/10/12/14期的连续段数前30/23/20/19、后6/4/4/3。沿用原离散及连续曲线，不从稀疏信号寻优。',
            rule='JYP01 = JY34-C 加多周期修复让位。JYP02 用 CW11 的12期连续均龄代替10期硬均龄。JYP03 在01上把SV12替换为等同SV33的SV31。JYP04在02上作同一替换。硬均龄满H后每次12.5点最多25点，平滑折扣25%乘u²(3−2u)，u为均龄/H−0.5限在0到1，升降最多12.5点。每一版本均另测H前后2期。',
            inherited={k:q['parameters'][k]for k in ['clock','soil','wood']},
            change='预算折扣只裁加密并与仓龄取严。首次6.25点、同向连续12.5点。第三仓沿用X109，预留让位保留2.5点缓冲，首次2.5点后续5点。旧仓未退持续占用。V7不再叠加额外预算折扣。SOXX和SMH两个短模块各30%，换版时方向模块40%为SMH。历史一次延迟、换仓阻塞、加密减仓半量、第三仓半量、去BNO重新排名、原生94期分别重放。',
            tests='双成本较低Calmar为选模指标。以JYP01为事前首要观察，另三项检验替换代价。分982/318期，首尾126/252，504起扩窗隔离一期，六八块PBO、DSR、13段及逐年扣账。各候选依主压联合与各自最佳段逐一撤回本次预算和修复干预并重算，保持各自仓龄与V7，主项附加所有13段。对照J01和JY33L同平均名义高侧缩双核，最多四次按误差修正，容限0.10点。验收前必须满足原收益回撤和稳健性、全族和独立前瞻。仅对主项做后续预登记，研究观察无正式资格或委托权。')
    q.update(strategy_id='Z8.JYP-'+stage,strategy_version='0.1.0',variants=ids,controls={n:ids[n] for n in parents})
    q['parameters']['run']=details
    q['data_visibility']['inputs_code']={p.name:digest(p) for p in Path(__file__).parent.glob('z8_jyp_*.py')}
    freeze(out,q);print('frozen',out.name,flush=True)
def parent(c,k,s='normal'):
    if k in ['JY34-C','JY36-R'] and s not in ['normal','single','native']:return dict(np.load(paired34/f'{s}-{c}-{k}.npz'))
    return read34(c,k,s)
def loadp1(c,k,s='normal'):
    if k in parents:return parent(c,k,s)
    return dict(np.load(rootp/f'{s}-{c}-{k}.npz'))
class Integration(Budget):
    def __init__(self,k,*a):
        super().__init__('JY36',*a)
        self.mod='' if k=='JY34-C'else 'M'
        self.spec=models.get(k,models['JYP01'])
    def apply(self,i,raw,share,r,common,fv):
        # The portfolio ceiling affects crypto only. Keep original semi age control and its resize cost.
        v=common[4:].copy()
        super().apply(i,raw,share,r,common,fv)
        common[4:]=v
        self.prevgoal=common*share
        self.logs[-1][13]=0.
        return fv
def hook(gate):
    spec=gate.spec
    def source(fn):
        src=inspect.getsource(fn)
        if fn is ages and spec['smooth']:
            src=only(src,'level=np.where(valid,np.clip(level+np.where((age>=h)&use[t],1,-1),0,2),0)',
                'u=np.clip(age/h-.5,0.,1.);level=np.where(valid,np.clip(2*u*u*(3-2*u),level-1,level+1),0.)')
        return src
    cfg=list(cfg28['JY31D']);cfg[2]=spec['semi'];cfg[5]=spec['h']
    return d.locally(prep34,inspect=SimpleNamespace(getsource=source),cfg28=cfg28|{'JY31D':tuple(cfg)})(gate)
def calc(c,k,s='normal',off=(),scale=None):
    t0=time.time()
    x=d.locally(run34,Budget=Integration,prep34=hook)(c,k,s,off=off,scale=scale)
    assert not x['policy'][:,13].any()
    if k=='JY34-C':
        base=parent(c,k,s)
        for field in ['nav','cal','limits']:np.testing.assert_allclose(x[field],base[field],atol=1.e-8,rtol=1.e-9)
    print(c,k,s,round(time.time()-t0,1),round(x['nav'][-1]/size,3),flush=True)
    return x
def run():
    openp(rootp,'combine','组合、仓龄相邻参数、执行、原生。')
    boot();idx=[]
    for s in ['normal','single','native',*tests[1:]]:
        if s=='native':nt.prepare_native()
        for c in cost:
            keys=['JY34-C',*models] if s=='normal'else ['JY34-C',*labels]if s=='native'else labels
            for k in keys:
                x=calc(c,k,s);file=f'{s}-{c}-{k}.npz'
                store(rootp/file,**x)
                idx.append(dict(key=k,cost=c,case=s,file=file))
    rowsave(rootp,'index.csv',idx);finish(rootp,dict(count=len(idx),qualified=[],orders=False,forward=0));print(verified(rootp))
if __name__=='__main__':run()
