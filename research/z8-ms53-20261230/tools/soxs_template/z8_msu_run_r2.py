"""MS42–47. Frozen execution adapter. All changes are confined to isolated research calls."""
from .z8_msu_plan import *
from .z8_msu_logic_r2 import Policy,solve
failed=H/'02-full-r1'
P=H/'02-full-r2'
spec={'41':Policy(),'42':Policy('bonus'),'43':Policy('new'),'44':Policy('hard'),'45':Policy('restore'),'46':Policy('both'),'47':Policy('restore',water=True)}
centers=list(spec)[1:]
for k in ('43','44','45','46','47','42'):
    for letter,line in [('a',.85),('b',.95)]:spec[k+letter]=Policy(**(asdict(spec[k])|dict(ceiling=line)))
names=ids|{k:'Z8.MS'+k+'@0.1.0'for k in spec}
def protocol():
    return dict(config={k:asdict(t)for k,t in spec.items()},primary=['44','45'],ranking=centers,periods=blocks,tests=scenes,
      mechanism='沿用MS02同口径仓龄、第三仓和原审批。压力为1.3倍严重冲击和分档保证金，第三仓逐腿仍欠义务，币按实持及在途正向未成交额，V7用实持和先前净义务各自与新增同向取大反向相加，逐腿再取大。共用90%上限，原加密送单80%、V7原95%取严。原加密只在提交时按已许可V7和持仓及申报价格重核，MS46另提前按两核全部需求同比限制。减仓不挪额度，风险无相互抵销，不让被否决的新增成为次日已占。V7整袖倍率同时作用于收益、成本和目标，旧仓债务保留。两币参照与组合分别重算。早段代理在原审批后处理，不能验证分钟压力。',
      modes='41关闭限额。42只能收回V7未占用增强。43严格不缩持有部分，原比例不可分则记录超限。44若另有新增而无法拆分，整袖取能容纳的最高比例。45在44上，发生拦截后首次只恢复2.5点压力，连续恢复5点，直至本期需求满足。46对加密和V7都按原新增需求比例受限。47叠加MS29。a、b用同一历史85%、95%阈值。硬限制不主动销售无新增的旧仓。',
      screening='以两成本较低共同收盘Calmar为主，风险先行。原始全期与两段均不降年化、不增回撤且两档Calmar提高。须不增加任何新超限日，阻塞压力两档解决原缺口，申报和结算权益口径另列。预定44、45和中心最高者全情景，其他中心正常和阻塞。若中心全无改善仍保留反证。原生94、延迟、加密部分及阻塞、第三仓半量、去油。另列冲击倍数1.1、1.3、1.5、在途占用、同日先加后减申请上界，不能相加不同口径的风险事件。',
      validation='同窗累计试验含旧MS家族，6/8块PBO与DSR，首尾126/252不重叠，原14段及自然年，不对单次危机拟合。对44、45和中心最优做等平均名义申请缩放（0.001以内四次），逐仓名义归因全列。撤最大正段和前三段、2024年11月用同一母版切回重演。扩展及滚动504训练隔一期每126选，全部为已见历史。不以低频例外豁免，无独立前瞻不得晋升。')
def late(c,k,scene='normal',scale=None,route=None):
    rule=spec[k];n=94 if scene=='native'else 1300
    if route is None:route=[rule]*n
    rules=[run0.spec['29']if v.water else Rule()for v in route]
    rows=[];submissions=[]
    class Shared(rt.motor.Gate):
        def __init__(self,*x):
            super().__init__(*x)
            self.history=0;self.info=[];self.orders=[]
            rows.append(self.info);submissions.append(self.orders)
        def apply(self,i,raw,share,r,common,fv):
            original=super().apply(i,raw,share,r,common,fv)
            goal=common.copy()*share;rule0=route[i]
            after,beta,self.history,obs=solve(rule0,self.pos,self.pending,self.carry5,goal,self.owed,r['vratio'],self.history,guard.stress)
            if beta!=1.:
                self.net=self.net-(goal[4:]-after[4:])
                self.upper[-1][4:7]=self.net
                common[4:]*=beta
            if obs[5]<1.:common[:4]=after[:4]/share
            self.info.append([*obs,r['vratio'],original,*goal,*after,*self.pos,*self.pending[:4],*self.carry5[4:]])
            return original*beta
        def limit(self,i,f0,held,add,eq):
            f=super().limit(i,f0,held,add,eq)
            v,t=self.old[i]
            # Existing 80% check on additions is stricter than every shared ceiling.
            base0=guard.cleared(held,add,0.,eq);base0[4:]=v
            pressure0=guard.stress(base0,t)
            self.orders.append([i,eq,pressure0,self.limits[-1][3],self.limits[-1][4],f0,f,sum(abs(add[:4]))*eq*f,*base0,t])
            assert self.limits[-1][4]<=max(.8,pressure0)+1.e-8
            return f
    patchrt=NS(assets=rt.assets,proposal=rt.proposal,motor=NS(Gate=Shared,allocate=rt.motor.allocate),isolated=rt.isolated)
    impl=m.d.locally(base.engine,rt=patchrt)
    x,_,_=m.d.locally(base.late,engine=impl)(c,Rule(),case=scene,scale=scale,changes=rules)
    flow=np.array(rows[-1]);submit=np.array(submissions[-1])
    assert len(flow)==n and submit.ndim==2
    if scene!='native':
        np.testing.assert_allclose(flow[:,23:30],x['goal'],atol=1.e-10)
        mass,owed=existing(x)
        np.testing.assert_allclose(flow[:,2],calc(mass,owed),atol=1.e-9)
    return x,flow,submit
def early(c,k,scale=None,route=None):
    settings=[spec[k]]*CUT if route is None else route
    history=0
    def approve(i,held,carry,goal,old,third,bonus,state):
        nonlocal history
        out,beta,history,_=solve(settings[i-j.start],held[:7],np.zeros(7),carry,goal,np.maximum(old,third).sum(),1.+bonus[1],history,guard.stress)
        if beta!=1.:state['next_v7']=(np.array(state['next_v7'])-(goal[4:]-out[4:])).tolist()
        return out
    src=inspect.getsource(run0.early)
    token='    env=dict(vars(proxy),alpha='
    assert src.count(token)==1
    src=src.replace(token,"    edit('        qv=abs(goal', '        if i>=first:goal=approve(i,held,carry,goal,old3,third,bonus,state)\\n        qv=abs(goal')\n    env=dict(vars(proxy),approve=approve,alpha=")
    ctx=dict(vars(run0),approve=approve)
    exec(compile(src,'<incremental early>','exec'),ctx)
    return ctx['early'](c,Rule(),scale,[run0.spec['29']if v.water else Rule()for v in settings])
def full(c,k,scale=None,route=None):
    x,f,b=late(c,k,scale=scale,route=None if route is None else route[CUT:])
    y=early(c,k,scale,None if route is None else route[:CUT])
    return eng.join(x,y),x,f,b
def worker(c):
    for k in ['41','44','45','43','42','46','47',*[v for v in spec if len(v)>2]]:
        v,x,f,b=full(c,k)
        if k=='41':
            for w,other in ((x,raw('D',c)),(v,prior.get(c,'D'))):
                for name in w:np.testing.assert_array_equal(w[name],other[name],err_msg=name)
        h.store(P/f'{c}-{k}.npz',**v);h.store(P/f'late-{c}-{k}.npz',**x)
        h.store(P/f'flow-{c}-{k}.npz',decision=f,submit=b)
        print(c,k,time.strftime('%H:%M:%S'),flush=True)
def run():
    valid(D)
    lock(P,'42-47',[D,prior.P,prior.E,prior.A],protocol()|dict(repair='引导期按原审批核对加密实持和结转较高值，保留截断差额，不改试验参数、容差或验收。',failed=digest(failed/'failed_run.json')),names)
    with ProcessPoolExecutor(2)as pool:list(pool.map(worker,COST))
    done(P,count=2*len(spec))
if __name__=='__main__':
    try:run()
    except Exception as e:fail(P,e);raise
