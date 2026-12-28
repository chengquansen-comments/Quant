"""Frozen models. No changes to the official engine or prior research."""
from .z8_jlf_origin import *
def proposal6(signal='renew',h=12,depth=.25,scope='CV',power=1.,lo=.6,vote=True,phase=-1):
    return dict(signal=signal,h=h,depth=depth,scope=scope,power=power,lo=lo,vote=vote,phase=phase)
def spec6(a):return change(netset[parent],vote=a['vote'])
def size6(a):
    n=int(a['vote']);two=int(a['signal']in ['blend','slowgain','peakage','tight'])
    return dict(groups=19+n,signals=31+n+two,inside=int(n+two<=1))
mains=['JLS62','JLS63','JLS64']
def category6():
    p=proposal6
    v={'JLS61-R':p('age'),'JLS61-Flat':p('constant',depth=.125),'JLS61-None':p('none'),
       'JLS61-E':p('age',vote=False),'JLS61-10':p('age',h=10),'JLS61-14':p('age',h=14),
       'JLS62':p(),'JLS63':p('drop'),'JLS64':p('pool',scope='CVT'),
       'JLS62-New':p('quiet'),'JLS62-Blend':p('blend',vote=False),'JLS62-Fast':p(h=6),
       'JLS63-Peak':p('ratio'),'JLS63-Red':p('loss'),'JLS63-Age':p('peakage',vote=False),
       'JLS63-Gain':p('slowgain',vote=False),'JLS64-Tight':p('tight',scope='CVT',vote=False),
       'JLS64-Core':p('pool'),'JLS64-Third':p('pool',scope='T')}
    for k in mains:
        for amt,name in [(.125,'D12'),(.375,'D37')]:v[k+'-'+name]=v[k]|dict(depth=amt)
        for tag in ('C','V'):v[k+'-'+tag]=v[k]|dict(scope=tag)
    for k,field,values in [('JLS62','h',[10,14]),('JLS63','power',[.5,2.]),('JLS64','lo',[.5,.7])]:
        for tag,x in zip(['L','H'],values):v[k+'-'+tag]=v[k]|{field:x}
    return v
models=category6()
neighbors={k:[k+'-'+n for n in ('D12','D37','L','H')]for k in mains}
cohorts={'JLS61-S'+str(i):proposal6('stop',phase=i)for i in range(5)}
blocks6=[path6('wave'+str(i))for i in range(4)]
def index6(k):return blocks6[list(models).index(k)%4]
stopdir=path6('stagger')
definitions=dict(primary=mains,neighbors=neighbors,notes='61-R对账。61-Flat固定削减留存，61-None去均龄，61-E只取消投票，61-10/14保留年龄机制换时长。单仓C/V仅换对应腿，其余沿用原年龄。两信号分支取消351投票并保留增强平分，分别与61-E核对。20组32项以内。',
 rationale='持仓先承担跳空和承接不足，新增控制覆盖有限。持有时间可混淆强趋势与失去推进的老仓。盈利创新高时延后风险收缩，浮盈回落时渐进锁定，组合压力较高时也可共享限额。若在趋势震荡中反复止盈、跳空未保护或错失修复，则反证。',
 duration='62以距本腿最近一次浮盈新高的期数替代实际年龄。未盈利沿用本次建仓时钟。按既有压力权重各核合并，中心12，原6至18平滑，最多25%。New无正浮盈时不计停滞，Blend将停滞与原年龄取均值。年龄与峰值均为交易后实际模拟存量，减仓按比例冲销峰值。',
 gains='63按核心合计的已回吐正浮盈除以尚存历史峰值加当前持仓单元压力，决定折扣，压力按币及SOXS、SOXL 15%，SPY 5%。对照Peak只用正浮盈峰值作分母，Red计入跌穿成本的亏损。Age为原龄与回吐取严，Gain为原龄乘以浮盈回吐比例。不给从未盈利的持仓虚构浮盈。',
 risk='64取合约分档模型估计两核收盘实仓、未结买单和第三仓旧新并集承诺的极端损失率。60%到80%线性收缩留存，同一折扣同一账本，80/95%硬约束仍优先。Core只改双核，Third只改第三仓。Tight在同一许可内与年龄取严。第三仓遵守原独立选股、月度许可、次开、2.5/5点节奏。此前旧仓未兑现不得释放本金。',
 limit='原批准目标与实仓同向重叠的部分才能折减。V7按留存压力比等比折算，保留原有净额。新规则每期沿原平滑变动上限12.5点，信号趋弱时分步恢复，最多到当前许可。因超额减仓或重开须再核定有效留存。所有模型保持原日级决策、报价、旧仓费用与半导体深跌规则。无独立前瞻。',
 selection='同一双成本Calmar下限排名。门槛、收益、回撤和稳定性分列。全部新路径计入累计试验族，完全复现仅对账。主项及按下限最高的额外合格观察项做实际等敞口重演、延迟一期、核心与第三仓减半、换仓阻塞、去布油和原生。若额外最高项不能同时胜过母版两档Calmar不额外指定。所有路径做现金配平。13事件主项交叉撤最佳及撤前三，逐年、首尾126/252期、504期后每126扩窗、6/8块PBO和DSR。额外事后观察不视作已验证。',
 stagger='61-S0至4为诊断，每5期固定一日停止所有新增，同一班次贯穿账本；五组覆盖全部决策。加密拦新买，不取消上期在途，第三仓只退不买。V7净收益代理不能按任意腿独立成交，限制当期目标压力至开账库存压力内并保持内部轮换。包含后续追单与递延效应。不得求和或假定可实现零新增持仓。')
def build6():
    t='        target=keep+share*(goal-keep);last=sum(abs(target))'
    sub='        target=gate.plan6(i,old,keep+share*(goal-keep));last=sum(abs(target))'
    src=only(inspect.getsource(prep34),'    def native_bind():',f'    edit[{t!r}]={sub!r}\n    def native_bind():')
    ns=dict(prep34.__globals__);exec(compile(src,'<JLS64 stock>','exec'),ns)
    return ns['prep34']
prep6=build6()
def replay6(c,a,s='normal',scale=None,off=()):
    p=spec6(a);m=a['signal'];scope=a['scope'];severity=a['depth'];h=a['h']
    use=np.array([mark in scope for mark in 'CV']);lag=int(s=='single')
    records=[];upper=[];getter=inspect.getsource
    def active(i):return not any(l<=i<r for l,r in off)
    def stop(i):return m=='stop' and i%5==a['phase']and active(i)
    class Net(emergency()):
        decay=None;third6=0.;lagrisk=0.
        def plan6(self,i,old,tgt):
            v=np.asarray(old);keep=np.minimum(v,tgt)
            self.input3=np.sum(tgt);self.hold3=keep.sum()
            if stop(i):
                self.trim3=np.sum(tgt-keep);self.risk6=0.;return keep
            self.risk6=self.trim3=0.
            if m in ('pool','tight'):
                committed=sum(np.maximum(v,tgt))
                marked=np.abs(self.pos)+np.maximum(self.pending,0.)
                val=guard.stress(marked,committed)
                self.risk6=self.lagrisk if lag and i else val
                self.lagrisk=val
                fade=severity*np.clip((self.risk6-a['lo'])/(.80-a['lo']),0.,1.)
                self.third6=np.clip(fade,self.third6-.125,self.third6+.125) if self.hold3>1e-10 and 'T'in scope and active(i)else 0.
                self.trim3=sum(keep)*self.third6
                return tgt-keep*self.third6
            return tgt
        def control6(self,i,inv,t,valid,default):
            if self.decay is None:self.decay=np.zeros(2)
            z=inv.data[t];q=stock.state8(z,size)
            press,age,peak,drop,ratio,give,profit,stall=q
            water=np.abs(z[0]*z[1])/size*stock.shock
            since=np.where(z[5]>1.e-10,z[6],z[3])
            both=water*since
            fresh=np.array([both[:4].sum(),both[4:].sum()])/np.maximum(press,1.e-12)
            scale0=np.clip(drop/np.maximum(peak+press,1.e-12),0.,1.)**a['power']
            def clock(age0):
                u=np.clip(age0/h-.5,0.,1.);return u*u*(3.-2.*u)
            if m in ('age','stop'):v=default
            elif m=='constant':v=np.full(2,severity)
            elif m=='none':v=np.zeros(2)
            elif m=='renew':v=severity*clock(fresh)
            elif m=='quiet':v=severity*clock(stall)
            elif m=='blend':v=severity*clock((age+fresh)*.5)
            elif m=='drop':v=severity*scale0
            elif m=='ratio':v=severity*ratio
            elif m=='loss':v=severity*np.clip(give/np.maximum(peak+press,1.e-12),0.,1.)
            elif m=='peakage':v=severity*np.maximum(clock(age),scale0)
            elif m=='slowgain':v=severity*clock(age)*ratio
            elif m in ('pool','tight'):
                v=severity*np.full(2,np.clip((self.risk6-a['lo'])/(.8-a['lo']),0.,1.))
                if m=='tight':v=np.maximum(v,severity*clock(age))
            else:raise ValueError(m)
            self.decay=np.where(valid,np.clip(v,self.decay-.125,self.decay+.125),0.) if t else np.zeros(2)
            out=np.where(use,self.decay,default) if active(i) and m not in ('age','stop')else default.copy()
            if not active(i):self.decay=default.copy()
            records.append(np.r_[default,out,age,fresh,peak,drop,profit,press,self.risk6,self.input3,self.hold3,self.trim3,int(stop(i)),int(active(i))])
            return out
        def apply(self,i,raw,share,r,common,fv):
            proxy=self.carry5.copy()
            if i and not self.native:self.carry5[4:]=self.net
            plan=common[4:]*share
            if stop(i):
                reduce0=min(1.,abs(self.pos[4:])@stock.shock[4:]/max(abs(plan)@stock.shock[4:],1.e-12))
                common[4:]*=reduce0;fv*=reduce0
            permitted=super().apply(i,raw,share,r,common,fv)
            self.net=raw[4:]-(plan-self.rec[-1][13:16])
            original=np.maximum(guard.stack(proxy[4:],self.prevgoal[4:]),guard.stack(self.pos[4:],self.prevgoal[4:]))
            upper.append(np.r_[proxy[4:],guard.stress(np.r_[self.rec[-1][6:10],original],self.owed),self.net])
            return permitted
        def limit(self,i,f0,held,add,eq):
            return super().limit(i,0. if stop(i)else f0,held,add,eq)
        def remember(self,i,carry,row,common,eq):
            shadow=carry.copy()
            if not self.native:shadow[4:]=self.carry5[4:]*eq
            return super().remember(i,shadow,row,common,eq)
    def observe(fn):
        src=getter(fn)
        if fn is ages:src=only(src,'cut=level*.125;','cut=gate.control6(i,inv,t,valid,level*.125);')
        if off and not a['vote'] and fn.__name__=='budget_bind' and "if p['vote']:"in src:
            src=only(src,"if p['vote']:",f"if p['vote'] or any(l<=i<h for l,h in {off!r}):")
        return src
    sk=choices|{base:choices[base]|dict(line=p[6])}
    with patch.object(inspect,'getsource',observe):
        y=d.locally(route3,layer=d.locally(layer,prep34=prep6,choices=sk),emergency=lambda:Net)(c,p,s,scale)
    y['conservative']=np.array(upper);y['controller']=np.array(records)
    assert np.isfinite(y['controller']).all()
    if s!='native':
        np.testing.assert_allclose(y['decision'][1:,19:22],y['conservative'][:-1,4:7],atol=1.e-9)
        assert np.all(abs(y['conservative'][:,4:])+1.e-9>=abs(y['goal'][:,4:]))
        np.testing.assert_allclose(y['book'][:,1:4].sum(1)/size,np.diff(y['nav'])/y['nav'][:-1],atol=1.e-9)
        assert np.all(y['book'][:,4]/size+1e-9>=y['prior'])
    return y
def checkparent(x,c):
    y=ledger(c,parent)
    for n in ['nav','cal','goal','book','limits','decision','conservative']:np.testing.assert_allclose(x[n],y[n],atol=1.e-7,rtol=1.e-10)
def wave(i):
    f=blocks6[i] if i<4 else stopdir
    m=models if i<4 else cohorts
    names=list(m)[i::4]if i<4 else list(m)
    try:
        lock6(f,'wave'+str(i),m,definitions|dict(keys=names,counts={k:size6(q)for k,q in m.items()}),[attr,D5,ZV,lab5.auditdir,stage0,T2])
        boot();rows=[]
        for k in names:
            for c in cost:
                x=replay6(c,m[k])
                if k=='JLS61-R':checkparent(x,c)
                rows.append(saveone(f,k,c,'normal',x))
        rowsave(f,'index.csv',rows);finish(f,dict(orders=False,forward=0));print(verified(f))
    except Exception as e:record_failure(f,e);raise
if __name__=='__main__':wave(int(sys.argv[1]))

