"""MS121–125 on top of the exact BZW39S simulation, with no exchange interface."""
from . import z8_bzw40_verify as z,z8_core_rights_replay_r2 as ce,z8_mtd_model as math0
from . import z8_mtb_audit as oldb,z8_mtc_audit_r1 as pair,z8_ms109b_official as official
from .z8_mtd_model import Model,replace,rights
from dataclasses import asdict
from collections import defaultdict
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache
from unittest.mock import patch
import time,inspect,hashlib,json,csv
import numpy as np
a=z.a;R=z.R;S=75000;N=1409;cut=109;hx=1091;train=922
costs=('main','stress')
home=R/'z8-ms121-125_20261231'
cat=home.parent.parent/'backtest_catalog'/home.name
plan=home/'00-plan';d1=home/'01-rights-r1';d2=home/'02-release';d3=home/'03-boost';d4=home/'04-simple'
d5=home/'05-robust';dd=home/'06-diagnostics'
stages=[d1,d2,d3,d4]
groups=[['121I','121G'],['122H','122F'],['123A','123B','123V'],['124E','124S','124L']]
new=[x for g in groups for x in g];paths={k:d for g,d in zip(groups,stages)for k in g}
dates=a.dates;days=a.eng.days
spans={'full':(0,N),'pre':(0,hx),'post':(hx,N),'design':(0,train),'late':(train,N),'actual':(cut,N),'bz':(N-175,N)}
assert dates[train]=='2024-12-31'and dates[hx]=='2025-09-05'and dates[N]=='2026-12-10'
bench={'39S':'Z8.BZW39S@0.1.0','31':'Z8.BZW31@0.1.0','E':official.ID,'F':'Z8.BZR03-F@0.1.0','JLR96':'Z8.JLR96@0.1.0'}
tags=bench|{k:'Z8.MS'+k+'@0.1.0'for k in new}
explain=dict(zip(new,['双核延续资格和加密报价按相邻策略请求','再按未退出名义收紧联合新增','返还一半可退被动预留','返还全部可退被动预留','双票分歧按双核申请强度','分歧时平衡新增名义','直接平均两周期倒波动份额','删除旁路计算，等价改写','去掉两票分配，增强平均分','只留252期连续份额']))
def read(path):return json.loads(path.read_bytes())
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def save(p,label,rows):
    assert rows,label
    z.write(p,label,rows)
def table(p,label):
    with (p/(label+'.csv')).open(encoding='utf-8-sig') as file:return list(csv.DictReader(file))
def seal(p,stage,parents,details,models):
    p.mkdir(exist_ok=True,parents=True)
    source={q.name:digest(q)for q in Path(__file__).parent.glob('z8_mtd_*.py')}
    for mod in [z,z.engine9,ce,math0,rights,a,oldb,official,a.adapter0,a.engine0,a.guard,z.rb,pair]:
        f=Path(mod.__file__);source[f.name]=digest(f)
    for mod in ['bzw36_room','bzw31_ticket','bzw17_peak','bzw20_check_r1','mta_policy','profit_engine_r1','jlv_ledger','jx43_guard','durable_run','msupr_intraday','msz_capital']:
        f=Path(__file__).with_name('z8_'+mod+'.py');source[f.name]=digest(f)
    z.freeze(p,dict(strategy_id='Z8.MS'+stage,strategy_version='0.1.0',baseline=bench['39S'],controls=bench,variants=tags|{k:'Z8.MS'+k+'@0.1.0'for k in models if k not in tags},
        capital=S,costs=dict(main=.001,stress=.003),windows={k:[dates[l],dates[r],r-l]for k,(l,r)in spans.items()},
        parameters=dict(models={k:asdict(q)for k,q in models.items()},details=details),
        data_visibility=dict(inputs={str(t.relative_to(R)):z.verify(t)for t in parents},code=source,clock='纽约共同收盘与原加密日切按冻结39S时点。只用已完成日线、上期申请及此刻已知库存和义务。分钟仅用于估值和既定委托模拟。'),
        execution='z8-window@1.0.0。首109期保留母版代理，原账本1300期逐日成交与回收，保留BNO信号及上市后BZ成交和资金费，7.5万U固定执行，净值连乘。不开实盘。',
        scoring='按预注册各轮筛选窗双成本较低共同收盘Calmar及日历回撤，独立报告留后、分段、原生、成交与失败。z2-robustness@1.0.0。已见历史，禁止自动晋升。'))
def finish(p,**kw):
    z.finish(p,dict(orders=False,production=False,forward=0,**kw))
    out=cat/p.name/'backtest_record.json';out.parent.mkdir(parents=True,exist_ok=True)
    z.write_frozen(out,dict(strategy_id=read(p/'protocol.json')['strategy_id'],artifacts_sha256=dict(protocol=digest(p/'protocol.json'),results=z.verify(p))))
    print('sealed',p.name,flush=True)
def check(p):
    if not(p/'results.json').exists():return False
    meta=read(p/'protocol.json')['data_visibility']
    for f,h in meta['code'].items():assert digest(Path(__file__).with_name(f))==h,f
    for f,h in meta['inputs'].items():assert z.verify(R/f)==h,f
    assert read(cat/p.name/'backtest_record.json')['artifacts_sha256']==dict(protocol=digest(p/'protocol.json'),results=z.verify(p))
    return True
def failed(p,e):
    import traceback
    if not(p/'results.json').exists():z.write_frozen(p/'failed_run.json',dict(protocol_sha256=digest(p/'protocol.json'),error=traceback.format_exc()[-2600:]))
def parent(c,k='39S',s='normal'):
    if k=='39S':
        if s=='normal':return z.loadp(z.o39,c,k)
        if s in ('half3','single'):return z.loadp(z.o40,c,z.stem(k,s))
        if s=='stuck':return z.loadp(z.drill40,c,z.stem(k,s))
        if s=='omit':return z.loadp(z.drill40,c,k+'exOil')
    return z.archive35(c,k,s)
def file(p,c,k,s='normal'):return p/(c+'-'+k+'-'+s+'.npz')
def load(p):return a.eng.load(p)
@lru_cache(80)
def data(c,k):
    if k in bench:return parent(c,k)
    return load(file(paths.get(k,d5),c,k))
def cfg(k):
    if k=='39S':return Model(cycle='stock')
    return Model(**read(paths.get(k,d5)/'protocol.json')['parameters']['models'][k])
def priorlist(n):return [plan,*stages[:n]]
def leaders():return [read(p/'results.json')['results']['selected']for p in stages if (p/'results.json').exists()]
def stage_models(n):
    if n==0:return {'121I':Model(),'121G':Model(dynamic=True)}
    last=cfg(leaders()[n-1])
    if n==1:return {'122H':replace(last,sweep=.5),'122F':replace(last,sweep=1.)}
    if n==2:return {k:replace(last,enhancement=t)for k,t in zip(groups[2],['demand','balance','smooth'])}
    return {'124E':replace(last,lean=True),'124S':replace(last,lean=True,enhancement='equal'),'124L':replace(last,lean=True,enhancement='long')}

def design():
    if check(plan):return
    official.identity()
    for p in [z.plan36,z.o39,z.o40,z.drill40,z.audit40]:
        assert z.ok36(p)
        for k,h in read(p/'protocol.json')['data_visibility']['inputs'].items():assert z.verify(R/k)==h
    assert read(z.o39/'protocol.json')['variants'][bench['39S']]==asdict(z.v39['39S'])
    assert ce.checkedce(ce.c0)and ce.checkedce(ce.c1)
    seal(plan,'121-125-plan',[z.plan36,z.o39,z.o40,z.drill40,z.audit40,z.e31,ce.c0,ce.c1,ce.c2],dict(
        sources='固定BZW39S，三仓整合研究。MS109b原油代理为正式背景，F只换原生映射，31为50%仓位对照。先复核封存摘要及正常双成本逐字段。',
        thesis='当第三仓收益和双核恢复不同步，额外资金的有效性可能取决于实际未平义务、双核优先次序和增强分配。若仅增加平均名义、集中在个别油价行情、增加压力或深回撤，推翻相应改善。水为可收回流动性，土金为压力与上限，木火为持有与增强。',
        family=explain,group=groups,design='1. 121I按CE04相邻信号判定双核优先及加密报价类别，121G另叠加MS118式未退压力。2. 在一轮优选上额外返还未承诺现金的一半或全部，留2.5点缓冲，单次追加归还最多5点。3. 上轮入选，63和252票分歧按两仓当前申请绝对名义占比、反向占比、或两周期逆波动份额平均。4. 精简选标逻辑删除全部旁路，另测平均增强与只用252。增强、硬限制和升降速度不放宽。独立资格为全部新路径的必要条件，保留旧版作反证。5. 不再优化，冻结入选做反证。', 
        selection='截至2024-12-31，922个收益期。第一轮在121I、121G中选择；后两轮允许保留传入方案。先最少新增1.3倍结算超限日期，按原执行段两档较母版最差回撤加深最少，再取两档较低Calmar、较低Sortino，回撤数值误差1e-10。第四轮先验证124E等价。精简后两个版本若设计双成本年化各下降不超0.5点、最大回撤不深超过0.1点、低Calmar不低于99.5%且不新增结算缺口，优先124S再124L，否则124E。后487期与HYPE后318期只做复核。不得以留后结果改选。', 
        gates='日历DD与共同收盘Calmar，另看年化、20%以上次数和天数、尾损、交易成本、资金费、上涨捕获。第五轮对39S重放主压、整体推迟一共同期、加密半量、第三仓半量、旧仓阻塞、去油；1.1/1.3/1.5压力及分钟在途。不重复计同日。双侧撤最佳和前三正贡献段，63期固定块和原14段、按年、126与252不重叠首尾、相邻上限70/80、平均名义高侧最多4次向下重演误差0.001、同预留现金、联合日收益去重PBO 6/8及DSR，扩展/滚动504期隔一期每126期重选。累计同窗覆盖不足明确列出。双成本年化提升20个百分点或回撤降低5个百分点且四指标守住，全部标准并有独立前瞻才支持晋升。',
        state='两币交接沿原CE可观察加密请求，其他按仓龄前申请。以固定上游授权独立验证资格、重入、反向和未平，风险层仍保留实际在途。第三仓按原31资格，额外上限75%，旧仓不抵扣已发出义务。首109期共享历史版，不重写。所有试验为已见历史。'),stage_models(0))
    support=[]
    for c in costs:
        records=z.readtab(z.o39,c+'-39S-capacity')
        avail=np.array([float(r['reserve'])-max(float(r['prior']),float(r['deployed']))for r in records])
        for limit in [0,.025,.05,.10]:
            ix=np.flatnonzero(avail>limit+1.e-9)
            support.append(dict(cost=c,level=limit,n=len(ix),other=len(avail)-len(ix),months=len({records[i]['date'][:7]for i in ix}),clusters=int(len(ix)>0)+sum(np.diff(ix)>21)))
    save(plan,'support',support);finish(plan)

class Combined(z.Flexible):
    def __init__(self,seq,omit=False,parking=None):
        super().__init__(z.v39['39S'],omit)
        self.seq=seq;self.parking=parking
    def start(self,b):
        super().start(b)
        if all(s.lean for s in self.seq):self.hands=[]
    def room_limit(self,i,room,original):
        model=self.seq[i]
        self.rule=replace(z.v39['39S'],ceiling=model.ceiling)
        if not model.lean:return super().room_limit(i,room,original)
        assert abs(original-.5)<1.e-9
        p=self.b.px;t=self.b.off+i
        rates=np.log(p[t,:4]/p[t-np.array([84,105,126]),:4])
        if self.omit:rates[:,3]=-np.inf
        votes=[z.leader26(x)for x in rates]
        wins=np.array([votes.count(j) for j in range(4)])
        lead=z.leader26(wins+np.where(wins>0,1.e-5*(np.arange(4)==votes[1]),0.))
        self.choice=(-1 if votes.count(-1)>=2 else lead,(rates>0).sum(0)>=2)
        cap=max(.50,min(room,model.ceiling))
        self.track.append(dict(date=self.b.dates[i],room=room,limit=cap))
        return cap
    def decide(self,i,raw,old,recipe,cap):
        if not self.seq[i].lean:return super().decide(i,raw,old,recipe,cap)
        lead,valid=self.choice;due=recipe.info['refund'];prev=self.owner
        j=self.owner=z.fresh_ticket(prev,lead,valid,min(.5,cap),due,'ticket')
        # Selection is finalized before observing any old quantity.
        v=np.zeros(len(old));held=old[j]if j>=0 else 0.;debt=max(0.,sum(old)-held)
        allowed=desired=0.
        if j>=0:
            allowed=desired=a.cap.request(j,cap,old,due)[0][j]
            if self.guard[i+109,j]==2:desired=min(desired,held if held>1.e-8 else .0125)
            v[j]=min(desired,held+max(0.,cap-sum(old))) if debt>1.e-10 else desired
            if held<=1.e-10 and sum(np.array(old)>1.e-10)>=3:v[j]=0.
        recipe.info['winner']=z.asset26(j)
        self.log.append(dict(i=i,date=self.b.dates[i],asset=z.asset26(j),previous=z.asset26(prev),lead=z.asset26(lead),retained=int(j>=0 and j==prev),held=held,debt=debt,cap=cap,refund=due,allowed=allowed,after=sum(v)))
        self.track[-1].update(actualCap=cap,order=sum(v),asset=z.asset26(j))
        return v
    def adjust(self,i,prior,deploy,eq,cap,reserve,passive):
        q=self.seq[i]
        remain=super().adjust(i,prior,deploy,eq,cap,reserve,passive)
        # Do not use reserve from stocks being sold, pending demand or the first buffer.
        extra=min(.05,q.sweep*max(0.,remain-q.floor))
        remain-=extra
        amount=reserve+remain
        assert amount+1.e-9>=max(prior,min(cap,deploy/eq))
        self.track[-1].update(back=extra,reserve=amount)
        return remain

class Ledger:
    def __init__(self,seq):
        self.seq=seq;self.masked=ce.make_permit()
        self.lines=[];self.quotes=[];self.hits=0
    def permission(self,cfg,held,pending,carry,goal,owed,boost,memory,stress,net):
        i,prev,request=memory
        if i==0:self.lines=[];self.quotes=[]
        assert i==len(self.lines)
        rule=self.seq[i];mode=rule.cycle
        if rule.dynamic:
            loss=stress(math0.exit_load(held,carry,goal),0.)
            cfg=replace(cfg,ceiling=max(.95,.975-loss))
        if mode=='stock':mask=held*goal>0.
        else:mask=math0.book_mask(prev,request,goal)
        result=self.masked(cfg,held,pending,carry,goal,owed,boost,mask,stress,net)
        self.lines.append(np.r_[prev,request,mask,held*goal>0.,cfg.ceiling])
        return result
    def category(self,i,j,buy,category,qty,kind):
        if not buy or j>=4:return category
        prev,now=self.lines[i][j],self.lines[i][7+j]
        if self.seq[i].cycle=='stock':return category
        assert now>0
        label=rights.Leg(str(j),prev).buy_class(now)
        self.quotes.append(dict(i=i,day=dates[109+i],symbol=j,held=float(qty),old=prev,signal=now,legacy=category,used=label,stage=kind))
        return label

def simulate(c,k,model,scene='normal',scale=None,route=None,minute=False,omit=False,parking=None):
    seq=[model]*1300 if route is None else route
    assert len(seq)==1300
    pol=Combined(seq,omit,parking);log=Ledger(seq)
    old=z.engine9.hooked;orig=inspect.getsource
    def inspect_policy(fn):
        s=orig(fn)
        if fn is a.adapter0.late:
            needle='            f=super().apply(i,raw,share,r,common,fv)'
            assert s.count(needle)==1
            s=s.replace(needle,"""            intent=raw.copy()
            if not self.native and i<982:intent[:4]=common[:4]*share
            self.memory=(i,getattr(self,'priorIntent',np.zeros(7)),intent)
            self.priorIntent=intent.copy()
"""+needle)
            needle='            target=common*share'
            assert s.count(needle)==1
            s=s.replace(needle,needle+"\n            r['ce_class']=ce_callback")
        if fn.__name__=='replay' and "category='sell' if not buy" in s:
            mark='                remain=abs(r)'
            assert s.count(mark)==1
            s=s.replace(mark,"                category=allocation.last['ce_class'](i,j,buy,category,qty[j],kind)\n"+mark)
        return s
    def hook(fn,source,layer):
        s=old(fn,source,layer)
        if '        raw=bz.order(i,raw,old,recipe,cap)' in s:
            tok='        cap=min(B*ceiling[i],ceiling_room)'
            assert s.count(tok)==1
            s=s.replace(tok,'        B=bz.policy.room_limit(i,ceiling_room,B*ceiling[i])\n        cap=min(B,ceiling_room)')
            tok='        reserve+=passive'
            assert s.count(tok)==1
            s=s.replace(tok,"        passive=bz.policy.adjust(i,prior,deploy,eq,cap,reserve,passive)\n"+tok)
        return s
    def shape(c0,choices,sc):
        raw,hits=a.adapt_cycle(c0,choices,sc)
        modes=tuple(r.enhancement for r in seq)
        def updated(fn):
            s=raw(fn)
            if fn.__name__=='budget_bind' and 'votes=(r>.5)'in s:
                tok="                inc=p['cap']*np.array([frac,1.-frac])"
                assert s.count(tok)==1
                s=s.replace(tok,"                from tools.soxs_template.z8_mtd_model import share as combo_share\n"+f"                frac=combo_share({modes!r}[i],r,gross)\n"+tok)
                log.hits+=1
            return s
        return updated,hits
    events=[];original=a.tape.flowdetail
    def observe(y):
        v=original(y)
        if minute:events.append(a.intra.capture(y))
        return v
    active=a.m.d.locally(a.entry,permit=log.permission,adapt_cycle=shape)
    with patch.object(a.adapter0,'ce_callback',log.category,create=True),patch.object(inspect,'getsource',inspect_policy),patch.object(a,'entry',active),patch.object(z.engine9,'hooked',hook),patch.object(a.tape,'flowdetail',observe):
        v=z.engine9.run(c,k,'BNO','fund',pol,scene,scale)
    full,x,t,layer=v
    assert len(log.lines)==len(pol.log)==len(pol.track)==1300 and log.hits
    lines=np.stack(log.lines)
    assert np.max(abs(lines[:-1,7:14]-lines[1:,:7]))<1.e-10
    assert np.min(x['goal']*lines[:,7:14])>=-1.e-10 and np.max(abs(x['goal'])-abs(lines[:,7:14]))<1.e-8
    if model.cycle!='stock' and route is None:assert log.quotes
    z.capital(x,scene)
    np.testing.assert_allclose(full['nav'][1:]/full['nav'][:-1]-1,full['rows'][:,:3].sum(1),atol=1.e-10)
    np.testing.assert_allclose(full['cal'][days],full['nav'],rtol=1.e-10)
    np.testing.assert_allclose(full['rows'][109:,2]*S,x['book'][:,3]+x['book'][:,16],atol=1.e-8)
    cap=np.array([[r['room'],r['actualCap'],r['order'],r['deployed'],r['reserve'],r['back']]for r in pol.track])
    np.testing.assert_allclose(cap[:,4],x['book'][:,4]/S,atol=1.e-10)
    np.testing.assert_allclose(cap[:,3],x['third'],atol=1.e-9)
    assert np.max(cap[:,1]-cap[:,0])<1.e-9
    flags=np.array([[z.assets.index(r['asset'])if r['asset']in z.assets else -1,z.assets.index(r['lead'])if r['lead']in z.assets else -1,r['retained'],r['refund'],r['held'],r['debt']]for r in pol.log])
    pack={**x,**t,**full,'rights':lines,'room':cap,'ticket':flags}
    extra=None
    if minute:
        assert len(events)==1
        extra=a.intra.finish(c,x,events[0])
        np.testing.assert_allclose(a.guard.pressures(x['core'],x['decision'][:,22],1.3,.45,.15),extra['end_stress'],atol=1.e-8)
        assert max(extra['submit_error'])<1.e-5 and max(extra['close_error'])<1.e-5
    return pack,log.quotes,extra

def compare_path(x,b):
    for field in ['nav','cal','turn','rows','goal','core','book','decision','limits','prior','third','approval']:
        np.testing.assert_array_equal(x[field],b[field],err_msg=field)
def persist(p,c,k,sc,x,journal,minute):
    z.store(file(p,c,k,sc),**x)
    if journal:save(p,f'{c}-{k}-{sc}-quotes',journal)
    if minute:z.store(p/f'{c}-{k}-{sc}-minutes.npz',**minute)
def worker(c,n,models):
    folder=stages[n]
    if n==0:
        x,logs,mm=simulate(c,'39S',cfg('39S'),minute=True)
        compare_path(x,parent(c))
        persist(folder,c,'39S','normal',x,logs,mm)
    for k,q in models.items():
        x,logs,mm=simulate(c,k,q,minute=True)
        if k=='124E':compare_path(x,data(c,leaders()[-1]))
        persist(folder,c,k,'normal',x,logs,mm)
def score(k):
    m={c:oldb.a.stat(data(c,k),parent(c),0,train)for c in costs}
    penalties=[]
    for c in costs:
        x=data(c,k);ref=parent(c)
        px=a.guard.pressures(x['core'],x['book'][:,5]/S,1.3,.45,.15)[:train-cut]
        py=a.guard.pressures(ref['core'],ref['book'][:,5]/S,1.3,.45,.15)[:train-cut]
        penalties.append(int(sum((px>=1.)&(py<1.))))
    return dict(key=k,hits=sum(penalties),ddPenalty=max(0.,max(m[c]['dd']-oldb.a.stat(parent(c),parent(c),0,train)['dd']for c in costs)),
        low=min(t['calmar']for t in m.values()),sortino=min(t['sortino']for t in m.values()),
        main=m['main']['cagr'],stress=m['stress']['cagr'],ddMain=m['main']['dd'],ddStress=m['stress']['dd'])
def rank(r):return (-r['hits'],-round(r['ddPenalty'],10),r['low'],r['sortino'])
def execute():
    design()
    with ProcessPoolExecutor(2)as pool:
        for n,d in enumerate(stages):
            if check(d):continue
            choices=stage_models(n)
            base=leaders()[-1] if n else '39S'
            seal(d,str(121+n),[plan,*stages[:n]],dict(correction='修正下单日志的标量索引，其他规则不变',failure=digest(home/'01-rights'/'failed_run.json'),parent=base,intent={k:explain[k]for k in choices}),choices)
            try:
                list(pool.map(worker,costs,[n,n],[choices,choices]))
                rows=[score(k)for k in [base,*choices]]
                if n<3:chosen=max(rows[int(not n):],key=rank)['key']
                else:
                    def ok(t):
                        return t['hits']<=rows[0]['hits']and t['low']>=.995*rows[0]['low'] and all(t[v]>=rows[0][v]-.005 for v in ('main','stress'))and all(t[v]<=rows[0][v]+.001 for v in ('ddMain','ddStress'))
                    chosen=next((q['key']for q in rows[2:]if ok(q)),'124E')
                save(d,'design',rows)
                finish(d,selected=chosen,base=base)
                print(chosen,flush=True)
            except Exception as exc:failed(d,exc);raise
if __name__=='__main__':execute()
