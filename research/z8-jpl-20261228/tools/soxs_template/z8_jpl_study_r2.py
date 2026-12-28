"""JPL. Frozen ablations of the registered three-sleeve decision layers."""
from .z8_jyp_lock_audit_r1 import *
from . import z8_jyp06_official as official
from . import z8_jyp_lock as engine
from . import z8_axis_jx_lly as rank
import sys,inspect
def folder(key):return R/('z8-jpl-'+key+'_20261228')
JM=R/'z8-jms06-10_20261228'
SV=R/'z8-sv37_20261228'
SVD=Path('research/z8-sv37-20261228')
base='JYP06'
home=folder('screen-r2')
stages={'full':'SV33-compact','same':'SV42-threeLess','cut':'SV37-half','risk':'SV38-half','high':'SV38-gross95','mod':'SV38-up140','trim':'SV37-restore'}
# crypto, sector, third, catch, age, votes, entry guard
cases={
'JPL00':('J','same','full',1,12,1,1),
'JPL01':('dualM','full','full',1,12,1,1),
'JPL02':('J','cut','full',1,12,1,1),
'JPL03':('J','full','cash',1,12,1,1),
'JPL04':('dualM','cut','full',1,12,1,1),
'JPL05':('dualM','cut','cash',1,12,1,1),
'JPL06':('dualM','high','cash',1,12,1,1),
'JPL07':('dualM','mod','cash',1,12,1,1),
'JPL08':('dualM','same','cash',1,12,1,1),
'JPL09':('dualM','same','full',1,12,1,1),
'JPL10':('dualM','cut','simple',0,12,1,0),
'JPL11':('dualM','high','simple',0,12,1,0),
'JPL12':('dualM','risk','simple',0,12,1,0),
'JPL13':('dualM','cut','simple',1,12,1,0),
'JPL14':('dualM','high','simple',1,12,1,0),
'JPL15':('dualM','trim','cash',1,12,1,1),
'JPL16':('dualM','cut','profit',1,12,1,1),
'JPL17':('dualM','high','profit',1,12,1,1)}
refs0={base:official.ID}
def seal(f,label,trial,note):
    f.mkdir(exist_ok=True)
    official.identity()
    p=read_json(L/'protocol.json')
    q=read_json(rootp/'protocol.json')
    upstream={str(z.relative_to(R)):verify(z) for z in [SV/'inside',SV/'portfolio',SV/'parity',JM/'02-targets',JM/'11-select',engine.L,engine.X]}
    p.update(strategy_id='Z8.JPL-'+label,strategy_version='0.1.0',variants={k:pid(k)for k in trial}|refs0,baseline=official.ID,controls=refs0,
      data_visibility=dict(sources=upstream,official=digest(official.RECORD),clock=digest(study/'clock.npz'),scripts={v.name:digest(v)for v in Path(__file__).parent.glob('z8_jpl_*.py')},sv=digest(SVD/'inventory.csv')),
      parameters=dict(spec=trial,order='加密、半导体、第三仓、追单、仓龄中心、投票、首买限制',events=old.blocks,windows=spans,inventory=booklet,detail=note,
        hypothesis='正常趋势用单一价格突破和两种退档，移除重复的授权。半导体保留两条短模块和共同方向，停用弱区进攻与额外恢复。第三仓月末定标，取消多层信用和流动性时钟，未承诺余额直接归还核心。方向盈利依赖持续趋势，若删减压制主要进攻或放大深跌即否定。',
        support='原附加报价主压分段11/3和12/3个连续区间，修复限额58/16和60/18个，V7约束1/2，12期加密仓龄前后19/4。保留所有分档保证金和退出约束、未平本金、稀疏小步及原90%和80%限制，不从稀疏事件找阈值。各阈值沿用JMS及SV预登记。',prior=q['parameters']['inherited']),
      execution='日线共同收盘，UTC20加密截止，北京08首挂，分钟只结算。V7沿用保护时钟与资金系数，用各自主仓净值和名义重建。固定75,000，日历回撤，复合净收益指数。加密原上游资金与防守乘数固定。第三仓次开代理，旧仓未平不释放。历史已见，无前瞻。',
      scoring='结构和信号分别统计，独立决策模块和独立规则同时不超过母版50%，新增规则计回。主压均要求净复合年化不降、日历最大回撤不深，原精度，1e-10只作浮点误差。首轮全量公开，按双成本较低Calmar做族诊断。原z2-robustness@1.0.0不降低，风险失效另列，无自动晋升。')
    freeze(f,p);print(f.name,flush=True)
# Modules are groups of separately removable functions. Each function is one decision signal.
booklet={
 'definition':'独立作用的决策组为结构，每项独立控制为一个信号。同信号跨币和跨指标不倍计。只量化下列可干预决策层，未变的BTC周期、非正常行情、HYPE、底部防守、314/355、上游保护与份额、交易风控及执行适配器另列，不宣称全栈减半。',
 'C':{'点火':'突破 量能确认','趋势续持':'续持至中线','SOL特例':'单腿回撤退档','背离退出':'背离冷却','相对弱势':'相对弱势限额','放量破位':'放量限额','共同止险':'共同止险','轮换':'相对分位 绝对涨幅 最低额度','影子尾损':'单日尾损 三日尾损','高位限制':'高位RSI'},
 'V':{'周度基础':[1],'日线急震':[2],'天气':[3,9],'相对弱势':[4,5],'模型保护':[6,7],'普通仓位修正':[8,10],'方向与顶部':[11,12],'深跌档位':[13,14,15,16],'弱势恢复':[17,18,19],'衰退复核':[20],'泡沫':[21],'日线攻守':[22,23],'低位反转':[24,25]},
 'T':{'月度定标':'正分选强 强度定额','热度防守':'过热 分步恢复 停止追买','小样本':'小额确认','加密缺口':'总新增 换币 实际补足','主动回收':'缺额停加 分步收回 盈利扩张豁免','被动回收':'退款递减','盈利扩张':'浮盈与推进 周月确认 漂移留存 主动增持','成交释放':'旧缺口补足触发','需求释放':'新需求触发','V7释放':'方向新增','修复优先':'多周期修复 空闲回流 限制新增','首次限价':'首次波动上限'},
 'R':{'双核投票':'逆波动投票','留存折扣':'加密均龄 行业均龄','组合限额':'加密目标压力','新增保护':'加密申报 行业申报','重启追价':'重启时钟 空仓追价'},
 'retained':'dualM正常保留突破、续持、背离、相对弱势、放量、共同止险及相对分位。V按SV37原表净扣。cash保留195、小样本、首次限价，留足原2.5点后无条件退闲置，计回一项。simple保留月度正分定标及强度、小额确认，退闲置。profit在cash上仅留浮盈漂移。'}
@lru_cache(None)
def sector(c,mode):
    folder0=SV/('parity'if mode=='same'else 'inside')
    key='Z8.'+stages[mode]+'@0.1.0'
    ind=read_json(folder0/'index.json')
    i=next(z['i']for z in ind if z['case']=='normal'and z['cost']==c and z['key']==key)
    with np.load(folder0/'paths.npz')as z:
        assert z['dates'][-1301:].tolist()==d.du.dates
        x=z[f'{i}_x'][-1301:];e=z[f'{i}_exp'][-1301:]
    with np.load(linked/'paths.npz')as z:
        w=z[c+'raw'];share=z[c+'share'];g=z[c+'ratio']
    if mode not in ('full','same'):
        assert any(r['key']==key.replace('@','-J01@')and r['cost']==c and r['case']=='normal' for r in read_json(SV/'portfolio/index.json'))
    table={(q['day'],q['clock']=='open'):float(q['target']) for q in data(linked,'clock') if q['cost']==c}
    gap=np.r_[0,x[1:,3]*x[:-1,7]/x[1:,7]*(1-x[1:,5]/x[1:,1])]
    nav=[];pos=[];qty=1.;money0=0.
    for i,day in enumerate(d.du.dates):
        for op in (True,False):
            if (day,op)in table:
                px=x[i,int(op)];u,money0,_,_=fund(qty*px,money0,table[day,op],gap[i] if op else x[i,2],d.du.u.COST[c]);qty=u/px
        eq=qty*x[i,0]+money0
        nav.append(eq);pos.append(e[i]*qty*x[i,0]/eq)
    w[:,4:]=np.array(pos)*share[:,None]*1.05*g
    out=w,np.diff(nav)/nav[:-1]*share[:-1]*1.05
    if mode in ('full','same'):
        for a,b in zip(out,newsemi(c,'normal')):np.testing.assert_allclose(a,b,atol=1e-10,rtol=1e-10)
    return out
@lru_cache(None)
def coins(c,k):
    folder0='02-targets'if k in ['J','simpleM','directM','rank']else '11-select'
    with np.load(JM/folder0/f'{c}.npz')as z:a=z[k].copy()
    if k=='J':np.testing.assert_allclose(a[:,:4],newsemi(c,'normal')[0][:,:4],atol=1e-10,rtol=1e-10)
    return a[:,:4]
def proxy(o,**kw):return SimpleNamespace(**(vars(o)|kw))
def nocap(scope,level,late,half):
    return d.locally(diag.clone(part.bind if half else localguard.bind,{}),execution_case='half')
def simulate(c,spec,s='normal',scale=None):
    coin,v,third,catch,h,vote,entry=spec
    def leg(cost0,mode='normal'):
        w,u=sector(cost0,v)
        w=w.copy();w[:,:4]=coins(cost0,coin)
        return w,u
    def info(cost0):
        raw,px,_=wood.input0(cost0)
        a=raw.copy();a[:,:4]=coins(cost0,coin)
        return a,px,wood.rules.state(a[:,1:4],px)
    class Lean:
        leverage=1.
        def __init__(self,*args):
            self.base=j.src53.parent28.Recipe('normal',None,j.original)
            self.i0=-1
        def decide(self,i,old,cap,ceiling,bank,pnl,need,gross,profits):
            if third=='simple':
                inp=j.inputs();ds=inp.dates
                if i==0 or self.i0<0 or ds[self.i0][:7]!=ds[i][:7]:
                    self.i0=i
                    self.idx=max((q for q in range(6) if inp.score[i,q]>0 and not (s=='exOil' and q==3)),key=lambda q:inp.score[i,q],default=-1)
                idx=self.idx;v=np.zeros(len(old))
                if idx>=0:
                    v[idx]=cap*np.tanh(inp.score[self.i0,idx])
                    if idx>=4:v[idx]=min(v[idx],old[idx]+(.01 if old[idx]<=1e-10 else .025 if inp.score[i,idx]>0 else 0.))
                out=dict(winner=j.names[idx]if idx>=0 else 'CASH',hot=False,cut=0.,pause=False)
            else:
                v=self.base.decide(i,old,cap);out=self.base.info.copy()
                idx=j.names.index(out['winner'])if out['winner']in j.names else -1
                if third=='profit'and idx>=0 and profits[idx]>0 and not(out['cut']or out['pause']or out['hot']):
                    v[idx]=max(v[idx],min(cap,old[idx]))
            self.info=dict(out,returning=1,refund=cap,growth=0.,rotation=0.,filled=0.,short=0.,bank=bank,profit=pnl)
            return v
    observed=[]
    class LocalValve(Valve):
        def __init__(self,*args):
            super().__init__(*args)
            observed.append(self)
            self.spec=choices['JYP06']|dict(h=h)
        def start(self,i,total,snap,common):
            if third=='full':return super().start(i,total,snap,common)
            self.pos=snap[0]*snap[1]/total;self.pending=snap[7]/total;self.common=common.copy()
            self.on=True;self.wood=self.credit=self.thirdcut=0.;self.log=[i,0.,0.,0.,0.,0.];self.owed=None
    ax=j if third=='full'else proxy(j,first96=SimpleNamespace(Rule=Lean))
    if not entry:ax=proxy(ax,limits=SimpleNamespace(patch=SimpleNamespace(__wrapped__=d.locally(nocap,localguard=j.localguard,part=j.part))))
    def source0():
        code=wat.source()
        if third!='full':
            code=code.replace("v=signal['v']if rule==2 else 0.","v=0.")
        return code
    cg=cfg28|{'JY31D':('X109',catch,31,2 if third=='full'else 1,1.075,10,'')}
    pre=d.locally(prep34,wood=proxy(wood,input0=info),newsemi=leg,j=ax,cfg28=cg,wat=SimpleNamespace(source=source0))
    via=d.locally(hook,prep34=pre,cfg28=cg)
    app=d.locally(prep5,hook=via)
    fn=d.locally(run34,Budget=LocalValve,prep34=app)
    x=fn(c,'JYP06',s,scale=scale)
    x['decision']=np.asarray(observed[0].rec)
    return x
def run():
    seal(home,'screen-r2',cases,'单项与联合删减。00重建，01到03分项。04至17选择主压都保留且尽量删得多者。重点05/06/10/11/13/14。先比较旧规则与账本精度。')
    boot();rows=[]
    for k,spec in cases.items():
        for c in cost:
            prev=folder('screen-r1')/f'{c}-{k}.npz'
            y=dict(np.load(prev)) if prev.exists() else simulate(c,spec)
            if k=='JPL00':
                old0=read5(c,base)
                for n in ['book','nav','goal','cal','limits','decision']:np.testing.assert_allclose(y[n],old0[n],atol=1.e-7,rtol=1.e-10)
            f=f'{c}-{k}.npz';store(home/f,**y);v=y['cal'];a=y['nav']
            rows.append(dict(key=k,cost=c,file=f))
            print(k,c,round((a[-1]/size)**(365.25/(len(v)-1))-1,5),round(max(1-v/np.maximum.accumulate(v)),5),flush=True)
    rowsave(home,'index.csv',rows);finish(home,dict(orders=False,forward=0));print(verified(home))
if __name__=='__main__':run()

