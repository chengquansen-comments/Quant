"""JYP05-08. Charge the existing crypto inventory before booking a V7 increase."""
from .z8_jyp_lock_source import *
from . import z8_jyp_integrate as jyp
import sys
L=dest('main');X=dest('cases');M=dest('check');A=dest('audit');E5=dest('review')
mapping=dict(JYP05='JYP02',JYP06='JYP04',JYP07='JYP01',JYP08='JYP03')
lead=['JYP05','JYP06']
controls=['J01','JYP01','JY33L','JYP02','JYP04','JYP03']
cohort=list(mapping)
choices={}
for k,v in mapping.items():
    base=models[v]
    choices[k]=dict(**base,line=.90,parent=v)
    if k in lead:
        for tag,h in [('10',10),('14',14)]:choices[k+'-H'+tag]=choices[k]|dict(h=h,parent=v+('early'if h==10 else 'late'))
        for tag,a in [('85',.85),('95',.95)]:choices[k+'-B'+tag]=choices[k]|dict(line=a)
    else:choices[k+'-H12']=choices[k]|dict(h=12,parent=v+'late')
roster={k:pid(k)for k in choices}|{k:ids[k]for k in controls}
def seal5(f,tag,extra):
    f.mkdir(exist_ok=True)
    assert registration.pointer()==read_json(registration.ACTIVE)
    p=read_json((rootp if f==L else L)/'protocol.json')
    if f==L:
        p['data_visibility'].update(source=verified(sourcep),results=verified(rootp),audit=verified(ap),anchors=verified(beforep),preregister=digest(watch.plan))
        p['parameters']=dict(model=choices,events=old.blocks,windows=spans,execution=['normal',*tests,'native'],primary=lead,forward=0,
            theory='当旧币退出与V7增持相遇，审批加密买入已来不及。用共同日线收盘前可见的仍持有币、在途买入、第三仓旧新承诺和V7旧新并集，仅约束V7新增。若比原版收益或延迟明显恶化、邻档失效、旧仓未减仍超线或改善依赖单一事件，应否定晋升。',
            parent=read_json(rootp/'protocol.json')['parameters'],support='原压力成本换仓阻塞，02/04审批后85%线上前段均为15个连续区间，后段3个。90%线为6/3及6/4，95%线均为1/2。100%超线均为同一个日期。沿用既有90%预算对照和两侧5点，不按超线日反向贴线。阈值两侧、有效日和连续区间分列。只作已见历史反证。',
            rule='主方案05/06分别继承02/04，07/08分别继承硬均龄01/03。统一冲击预算已有加密80%限制不改。按收盘持仓和V7申报后旧新同向取大、反向相加，逐工具再和原上游旧仓口径取大。加密计现有与在途买，第三仓取逐腿旧新占用。90%作为绝对预留线，只按原V7方向等比例拦新增，逐腿不低于原定保留量。有任一腿原定减仓且非清零时可能没有可裁空间。无权抬高目标。无法满足时保留剩余超线。额度约束即时生效。恢复每次先6.25点，再12.5点，受原方向、现有存量和审批共同约束。既有退仓不得被阻止。V7缩放经原调拨费用和真实模拟持仓回写。',
            paired='同中心10和12各比较连续和分档。05/06的年龄10/14、预算85/95相邻档分别登记。旧72及新增14共86条局部族，重复路径另列。原生94期独立起账。主项逐个13段撤回本次V7约束并重演，单移和去BNO，部分成交及换仓阻塞。固定执行和复合收益指数分账，按原交易数量去第三仓交易保留现金。对J01、JYP01、JY33L、各自母版配平实际平均总名义，偏差0.1点以内，按偏差最多四次调整。',
            review='晋升沿用z2-robustness@1.0.0全门槛。双成本对J01年化增20点且回撤不深，或回撤降低5点且收益不降。另需六种场景审批与收盘模拟无100%压力缺口。双成本低者Calmar为选择值，504期后每126期滚动、隔离一日，6/8块PBO、DSR、126/252双向、事件与年度。无独立前瞻不晋升，不改JYP01预登记。')
    p.update(strategy_id='Z8.JYP05-'+tag,strategy_version='0.1.0',variants=roster,controls={k:roster[k] for k in controls})
    p['parameters']['current']=extra
    p['data_visibility']['study_code']={t.name:digest(t) for t in Path(__file__).parent.glob('z8_jyp_*.py')}
    freeze(f,p);print('sealed',f.name,flush=True)
class Valve(Integration):
    def __init__(self,k,late,native,off):
        super().__init__(k,late,native,())
        self.spec=choices[k];self.release_mask=off;self.deferred=0.;self.up=0;self.rec=[]
    def apply(self,i,raw,share,r,common,fv):
        fv=super().apply(i,raw,share,r,common,fv)
        plan=common[4:].copy()*share
        pos=self.pos[4:];proxy=self.carry5[4:]
        crypto=np.maximum(abs(self.pos[:4]),abs(self.carry5[:4]))+self.pending[:4]
        def envelope(q):
            return np.maximum(guard.stack(pos,plan*q),guard.stack(proxy,plan*q))
        def need(q):return guard.stress(np.r_[crypto,envelope(q)],self.owed)
        keep=np.maximum(np.where(pos*plan>0,abs(pos),0.),np.where(proxy*plan>0,abs(proxy),0.))
        floor=min(1.,max(np.divide(keep,abs(plan),out=np.zeros_like(plan),where=abs(plan)>1e-12)))
        before=need(1.);limit=self.spec['line'];rawratio=1.
        live=not any(a<=i<b for a,b in self.release_mask)
        if live and before>limit and abs(plan).sum()>1e-12 and floor<1:
            lo,hi=floor,1.
            if need(lo)<limit:
                for _ in range(18):
                    mid=(lo+hi)/2
                    if need(mid)>limit:hi=mid
                    else:lo=mid
            rawratio=lo
        desire=1.-rawratio
        self.up=self.up+1 if desire<self.deferred-1.e-10 else 0
        self.deferred=min(1-floor,max(desire,self.deferred-(.0625 if self.up<=1 else .125)))if live and abs(plan).sum()>1.e-12 else 0.
        q=1.-self.deferred
        assert 0<=q<=1 and np.all(abs(plan*q)+1e-9>=np.minimum(keep,abs(plan)))
        after=need(q) if q<1 else before
        assert after<=before+1.e-8
        common[4:]*=q
        self.prevgoal=common*share;self.logs[-1][13]=abs(plan).sum()*(1-q)
        self.rec.append(np.r_[i,before,after,floor,rawratio,q,crypto,plan,plan*q,pos,proxy,self.owed,abs(plan).sum()*(1-q)])
        return fv*q
def prep5(gate):
    def getter(f):
        src=inspect.getsource(f)
        if f is ages:
            src=only(src,'        shadow=carry.copy()','        gate.carry5=carry.copy()/total\n        shadow=carry.copy()')
        return src
    return d.locally(hook,inspect=SimpleNamespace(getsource=getter))(gate)
def sim5(c,k,s='normal',off=(),scale=None):
    obj=[]
    def make(*args):
        z=Valve(*args);obj.append(z);return z
    x=d.locally(run34,Budget=make,prep34=prep5)(c,k,s,off=off,scale=scale)
    x['decision']=np.array(obj[0].rec)
    assert len(x['decision'])==len(x['nav'])-1
    return x
def read5(c,k,s='normal'):
    if k in controls:return loadp1(c,k,s)
    return dict(np.load((L if s in ['normal','stuck','native']else X)/f'{s}-{c}-{k}.npz'))
def run(tag):
    main=tag=='main';out=L if main else X
    seal5(out,tag,dict(source=verified(sourcep),main=0 if main else digest(L/'protocol.json')))
    boot();idx=[]
    for s in (['stuck','normal','native'] if main else ['single','half','half3','exOil']):
        if s=='native':nt.prepare_native()
        for c in cost:
            if s=='stuck':
                for k in lead:
                    a=sim5(c,k,s,off=[(0,1300)]);b=loadp1(c,mapping[k],s)
                    for n in ['book','nav','cal','limits']:np.testing.assert_allclose(a[n],b[n],rtol=1.e-9,atol=1.e-7)
            for k in (choices if s in ['normal','stuck'] else cohort):
                x=sim5(c,k,s);f=f'{s}-{c}-{k}.npz'
                store(out/f,**x)
                idx.append(dict(case=s,cost=c,key=k,file=f))
                print(f,round(x['nav'][-1]/size,3),sum(x['limits'][:,4]>=1.),sum(x['decision'][:,5]<1.),flush=True)
    rowsave(out,'index.csv',idx);finish(out,dict(orders=False,forward=0,paths=len(idx)));print(verified(out))
if __name__=='__main__':run(sys.argv[1])
