"""MS170-172. Isolated simulation adapter. Fixed-clock research only."""
from .z8_mtn_train import *
from . import z8_mtn_audit as priorN,z8_mto_model_r2 as policyO
from .z8_mto_model_r2 import RuleO,strength,response
import inspect
home=R/'z8-ms170-172_20261231';cat=R.parent/'backtest_catalog'/home.name
planN=home/'00-protocol';rounds=[home/i for i in ['01-cycle-r1','02-recall-r3','03-lean']]
pressureN=home/'04-stress';checksN=home/'05-replay';statsN=home/'06-metrics';auditN=home/'07-audit'
P='168C';ctrl=[B,P];parentDir=priorN.pathN(P);refdir=priorN.home/'04b-confirm'
trials=['170W','170G','171P2','171R','171J2','172A','172U']
groupsN=[trials[:2],trials[2:5],trials[5:]]
nears={'172N1':.75,'172N2':1.25}
refs4={B:appointed.ID,P:diag(P)}
idsN={q:diag(q)for q in [*trials,*nears,*[k+'-risk'for k in trials],'172expand','172roll','172May','170check','171same','171slow','171buy','171split',*[f'172E{i:02}'for i in range(1,15)],'main1','main3','stress1','stress3']}
pin='3c146534e990a34e17d11a1687853006868c55ee6ceef015c81f10692b54124e'
support=R/'z8-jlv-support_20261228'
def freeze(p,title,parents,detail):
    p.mkdir(exist_ok=True,parents=True)
    src={f.name:digest(f)for pat in ('z8_mto_*.py','z8_mtn_*.py','z8_mtm_*.py','z8_ms157t_*.py','z8_mtl_*.py','z8_mtk_*.py','z8_mtj_*.py','z8_msv_ledger_r1.py','z8_jlr_combined.py','z8_msy_math.py','weather_v3_partial_short.py','weather_v3_limit_short.py') for f in Path(__file__).parent.glob(pat)}
    src.update(read(lastReview.verdictdir/'protocol.json')['data_visibility']['code'])
    svsrc={f:digest(build.m.srcdir.parent/f) for f in ['z8-sv43-r-20261229/run43b.py','z8-sv43-r-20261229/state43.py','z8-sv37-20261228/replay37.py','z8-sv31-20261227/replay31.py','z8-sv25-20261227/lean.py','z8-sv13-20261227/model.py']}
    z.freeze(p,dict(strategy_id='Z8.MS'+title,strategy_version='0.1.0',baseline=appointed.ID,controls=refs4,variants=idsN,capital=S,costs=dict(main=.001,stress=.003),
        windows={k:[dates[l],dates[r],r-l]for k,(l,r)in segments.items()},parameters=dict(protocol=standard,detail=detail),
        data_visibility=dict(inputs={str(v.relative_to(R)):z.verify(v)for v in parents},code=src,semi=svsrc,clock='纽约共同日线与UTC20原时钟。已完成的短模块模拟成交和截止当日的价格状态用于收盘决策，下一窗口执行。成交时间不用作入场点。首109期保持代理，执行段1300期。'),
        execution='固定75,000 U执行，日净收益复合。主压两档与原费用、资金费、调拨、在途、半导体借贷、保护时钟。SV44-live 内层三本重演，外层 plainStep 随其净值重算。冻结上游份额和基础授权，沿用MS129E组合审批及持有资格分离，保持加密和第三仓规则。',
        scoring='等风险匹配和双成本共同收盘较低Calmar。日历回撤含周末。等名义仅归因，独立前瞻不是门槛，所有样本已见，无自动晋升或交易。'))
def finish(p,**kw):
    z.finish(p,dict(orders=False,production=False,forward=0,**kw))
    out=cat/p.name/'backtest_record.json';out.parent.mkdir(parents=True,exist_ok=True)
    z.write_frozen(out,dict(strategy_id=read(p/'protocol.json')['strategy_id'],artifacts_sha256=dict(protocol=digest(p/'protocol.json'),results=z.verify(p))))
    print('sealed',p.name,flush=True)
def check(p):
    if not(p/'results.json').exists():return False
    meta=read(p/'protocol.json')['data_visibility']
    for f,h in meta['semi'].items():assert digest(build.m.srcdir.parent/f)==h
    for f,h in meta['code'].items():assert digest(Path(__file__).with_name(f))==h,f
    for f,h in meta['inputs'].items():assert z.verify(R/f)==h,f
    assert read(cat/p.name/'backtest_record.json')['artifacts_sha256']==dict(protocol=digest(p/'protocol.json'),results=z.verify(p))
    return True
def failed(p,e):
    import traceback
    if not(p/'results.json').exists():z.write_frozen(p/'failed_run.json',dict(protocol_sha256=digest(p/'protocol.json'),error=traceback.format_exc()[-2600:]))





def end(p,review,**extra):
    finish(p,review=review,**extra)



def basic(c,k=B,sc='normal'):
    return stressL.various(c,k,sc,'raw') if k!='E' else stressL.stressbase.case(c,k,sc)

def pathN(k):return rounds[next(i for i,g in enumerate(groupsN) if k in g)]
def elected():return [read(t/'results.json')['results']['selected']for t in rounds if (t/'results.json').exists()]

def spec(k):
    if k==B:return RuleO()
    if k==P:return RuleO('confirm',cap=.25)
    return RuleO(**read(pathN(k)/'protocol.json')['parameters']['detail']['spec'][k])
def setup(n):
    if n==0:return {'170W':RuleO('weak',cap=.25),'170G':RuleO('geo',cap=.25)}
    if n==1:return {k:replace(spec(elected()[0]),release=r) for k,r in zip(groupsN[1],['cash','exit','joint'])}
    return {'172A':RuleO('linear',cap=.25),'172U':RuleO('shared',cap=.25)}
def pathM(c,k):return priorN.pathM(c,k)if k in ctrl else load(file(pathN(k),c,k,'raw'))
@lru_cache(2)
def votes(c):
    f=load(support/(c+'.npz'));assert list(f['dates'])==list(dates[cut:-1])
    return f['vote']
def replayN(c,key,spec0,inner,scale=None,sc='normal',minute=True,route=None):
    scale=spec0.scale if scale is None else scale
    seq=route if route is not None else [spec0]*1300
    assert len(seq)==1300
    parent=F.cfg('129E')
    path=[replace(parent,enhancement=(i,x.mode,x.cap))for i,x in enumerate(seq)]
    callsM=[];ratios=votes(c)
    log=np.zeros((1300,16))
    def alloc(pair,r,gross):
        i,mode,cap=pair
        j=i if i else (0 if np.allclose(r,ratios[0])else -1)
        if j>=0:np.testing.assert_allclose(r,ratios[j],rtol=0.,atol=1.e-10)
        if mode in ('base','confirm'):result=priorN.in_units((cap,'demand'if mode=='base'else 'confirm'),r,gross)
        else:result=response(seq[i],r,gross)/.15
        callsM.append((cap,tuple(result)))
        log[i,0:4]=[1.,strength(mode,r),*(.15*result)]
        return result
    class Recall(F.Combined):
        def start(self,b):
            self.streak=0
            return super().start(b)
        def decide(self,i,raw,old,recipe,cap):
            q=super().decide(i,raw,old,recipe,cap)
            j=self.owner;due=float(recipe.info['refund'])
            design=seq[i]
            force=policyO.recall(design,ratios[i],due)
            self.streak=self.streak+1 if force>0. and j>=0 and old[j]>1.e-10 else 0
            before=sum(q)
            if j>=0:q[j]=policyO.shrink(design,force,self.streak,old[j],q[j],due)
            amount=old[j] if j>=0 else 0.
            canceled=max(0.,before-amount)-max(0.,sum(q)-amount)
            reduction=min(before,amount)-min(sum(q),amount)
            assert -1.e-10<=reduction<=.05000001 and canceled>=-1.e-10
            assert abs(canceled+reduction-(before-sum(q)))<1.e-10
            log[i,14:16]=[canceled,reduction]
            self.log[-1]['after']=sum(q)
            log[i,4:8]=[due,force,before,before-sum(q)]
            return q
        def adjust(self,i,prior,deploy,eq,cap,reserve,passive):
            orig=super().adjust(i,prior,deploy,eq,cap,reserve,passive)
            left=policyO.passive(seq[i],log[i,5],orig)
            assert 0<=left<=orig+1.e-10 and reserve+left>=max(prior,min(cap,deploy/eq))-1.e-9
            self.track[-1].update(reserve=reserve+left,back=self.track[-1]['back']+(orig-left))
            log[i,8:10]=[orig,orig-left]
            return left
    original=z.engine9.Layer.execute
    def execute(self,i,eq,d,q,units,cl,op,sold,buys):
        # Same convention as the original half3, here isolate one side at the open.
        if sc in ('slow','entry','split'):
            for symbol in units:
                old=q.get(symbol,0.)
                if units[symbol]<old and sc in ('slow','split'):units[symbol]=.5*(old+units[symbol])
                elif units[symbol]>old:
                    if sc in ('slow','split') and sold>1.e-9:units[symbol]=old
                    elif sc in ('entry','split'):units[symbol]=.5*(old+units[symbol])
                if units[symbol]*op[symbol]<.01:units[symbol]=0.
        log[i,10:12]=[sold/eq,buys/eq]
        original(self,i,eq,d,q,units,cl,op,sold,buys)
        log[i,12:14]=[sum(max(0.,q.get(j,0.)-v)*op[j]for j,v in units.items())/eq,
                      sum(max(0.,v-q.get(j,0.))*op[j]for j,v in units.items())/eq]
    scene='normal' if sc in ('slow','entry','split','omit')else sc
    w=inner['w'];u=inner['ret'];fields=a.pack(c);calls=[0,0,0]
    def inp(cost):
        assert cost==c;calls[0]+=1
        return dict(fields,vplainStep=inner['brake'])
    def leg(cost,v):
        assert cost==c and v=='live';calls[1]+=1
        return w.copy(),u.copy()
    def parts(cost,panel):
        assert cost==c and panel=='late';calls[2]+=1
        return inner['parts'].copy()
    assert a.engine0.eng is build.m.eng
    with patch.object(inspect.getmodule(F.simulate),'Combined',Recall),patch.object(z.engine9.Layer,'execute',execute),patch.object(splitM,'budget',alloc),patch.object(a,'entry',a.m.d.locally(a.entry,pack=inp)),patch.object(a.engine0.eng,'leg',leg),patch.object(a.adapter0,'components',parts):
        x,quotes,mm=F.simulate(c,key,parent,route=path,scene=scene,scale=scale,minute=minute,omit=sc=='omit')
    assert min(calls)>=1 and callsM,calls
    assert max(max(r[1])*.15-r[0]for r in callsM)<1.e-9
    assert np.max(x['approval'][:,11:13])<=1.+max(.15,max(u.cap for u in seq))+1.e-9
    np.testing.assert_array_equal(x['rights'][1:,:7],x['rights'][:-1,7:14])
    np.testing.assert_allclose(x['payout'][:,2],x['book'][:,2],atol=1.e-7)
    np.testing.assert_allclose(x['fee'].sum(1),x['book'][:,16],atol=1.e-7)
    x['recordO']=log
    return x,quotes,mm


def initial():
    if check(planN):return
    assert __debug__ and appointed.identity()['parameters']['scale']==1.075
    f=priorN.cat/'MS169.binding.json';assert digest(f)==pin
    pp=[]
    for name,h in read(f)['seals'].items():
        p=priorN.home/name
        assert priorN.check(p) and z.verify(p)==h
        pp.append(p)
    counts=[]
    for c in costs:
        x=pathM(c,P);r=votes(c)[:,::2];agree=np.prod(r-.5,axis=1)>0;free=x['room'][:,4]<=1.e-10
        out=x['prior']>x['third']+1.e-9
        for name,mask in [('available',free),('occupied',~free),('exit',out),('both',agree&out),('freeAgree',free&agree),('freeOther',free&~agree)]:
            i=np.flatnonzero(mask)
            counts.append(dict(cost=c,tag=name,n=len(i),pre=int(sum(i<982)),post=int(sum(i>=982)),groups=int(len(i)>0)+int(sum(np.diff(i)>21))))
    freeze(planN,'170-172-protocol',[*pp,staged,support],dict(subject=diag(P),registration=digest(appointed.REC),previous=pin,support=counts,
        logic='双核反向波动票表达可承载相对风险的差异，并非上涨概率。只在可用现金完全归还时有增强申请，核心有已确认需求且第三仓仍在时检验提早回收。若延迟来自新建成交或增强机会本身无益，放弃主动回收。原许可、日级时钟、三仓资金与审批不变。全部历史均已见。',
        family='以63、252各自的加密倒波动份额变换到[-1,1]，同向时170W取较弱绝对值，170G取几何平均，分歧强度0。申请上限15%+10点乘强度，沿用原分配与升降速度。171P只在三期回收需求正时按强度再退最多2.5点未承诺预留。171R对现有合格席位以需求与强度乘2.5点的较小者限制目标，持续确认上限5点，已有减仓取严。171J联合。172A同向改为两票绝对强度算术均值，取消附加回收。172U同向几何强度、两仓直接按两期份额均值分配，删分歧按名义分流和额外回收。增强单次至多5点，绝不提前释放卖出本金。',
        rank='前922期逐轮以对正式MS157T等风险为主，较高日净波动侧以同成本训练期逐次下调，0.5%以内不动，最多四次，误差最小。先少原及配平的1.3倍缺口期数，再匹配合格、提高较低共同Calmar、原方案低Calmar、低索提诺。比较原MS168C相对同一个MS157T波动目标的配平路径。第三轮两轮代表加简化，简化两档原及配平Calmar保留99.5%、年化至多降0.5点、回撤至多加深0.1点时优先172U、172A。同分或未胜亦保留代表复核。全窗不得重选。',
        audit='MS157T及MS168C双参照。常规、加密半量、第三仓半量、单日延迟、换仓阻塞、去油，另隔离第三仓只慢退出和只慢新买。用原半量规则复核。旧仓未退出继续占用，卖出半量时不提前部署同次卖出金。逐组还原原额度，零增强改动同预留对照，主动回收单项联合。1.3倍含在途及先买不得有缺口，1.5倍固定本金六场景日期并集不高于正式。风险匹配主压相对正式年化、索提诺不降、回撤不加深、Calmar均提高。原方案重大线年化+20点或回撤降5点。等名义只归因，不设独立前瞻门槛。',
        robust='原14段逐段回正式及各成本最佳、前三撤回重演。相对MS168C另撤最佳、前三。邻域以10点增强增量为中心0.75/1.25。504训练隔21期每126期在七项及两参照原倍率按较低Calmar重选，库存不断，扩展与滚动。675历史+七项及两邻档，主压路径联合去重六八块PBO、校正DSR、首尾及各偏移126/252、集中度、按年及63、126配对抽块各5000次。二轮依赖首轮历史筛选，按条件式历史评价。'))
    save(planN,'support',counts)
    end(planN,'冻结三轮与执行拆分，已见历史。',selected=P)

