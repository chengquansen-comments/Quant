"""MS257–260. Repeat the MS254C account from decisions through fills, including the alternate historical policies."""
from .z8_mum_base import *
from .z8_mum_model import tilt
from . import z8_jy_recombine_r3 as funds
stages[0]=home/'01b-hot'
def initial():
    if sealed(planC):return
    assert sealed(coverageC)
    freeze(planC,[coverageC,priorC.fitC,priorC.familyC,priorC.pressC],dict(groups=groups,roles=labels,support=table(coverageC,'support'),
      hypothesis='原倍率下加密仓贡献了开发期大部分增量方差。全程缩放加密会削弱低风险趋势期，故只改变正向增强的时点，不增加策略资格。高风险收敛和低风险释放分开做，若收益集中、配平仍落后或入篮后退化则反证。',
      source='沿用MS254C的资金回收、半导体申请、双核同步约束与转移机制。沿用共同收盘和可见日规则。以未增强的原倍率成分币申请向量乘已入篮各币过去63个可见日负对数收益二阶矩，求二次型平方根v。m为此前最多63个共同期内v非零值均值，不含当期。无历史保持原样。固定信号输入在等风险试验不随倍率变化。BTC独立，不参与成分币打分。入篮前不得使用新币收益。',
      trigger='d为MS234A原票减此前滚动中心后截于正负1，q为(m-v)/max(m,v)。只在d正、有有效基准和申请时改变d。负向防守、资格和原状态机保留。调后d截至0至1，仍以10%为增强上限，首步2.5点、续步5点，原审批可压低。',
      first='MS257V 只降温。d乘1+min(q,0)，只减少现有正增强。',
      second='MS258R 只在低风险下补足正增强。给d加(1-d)乘正向原票乘max(q,0)，原票非正时不加。',
      third='MS259J 采用前两轮互斥两端，沿用同一个滚动中心和申请机制，不再提高杠杆上限。分开检验单项和交互。',
      fourth='MS260L 统一用d乘m/v替代两个分支，不再做低风险方向票二次判断。对联合版与开发优选均要求双档年化少不超过0.5点、回撤加深不超过0.1点、Calmar保留99.5%。',
      selection='正式MS185EM、MS246S、MS251B、MS252L、MS253P与母版MS254C。主窗首813期按原规则先200%压力与风险匹配，再比与正式、246S、253P、254C八格双成本原倍率年化回撤不退数、最差年化差、最差回撤改善、原及配平较低Calmar。后487期和入篮后318期只否决不重选。实质改善仍为两成本年化至少增20点或回撤至少减5点。',
      tests='各版独立交易与三仓连续复算。开发波动按正式版固定，只调加密0.8至1.25，最多六轮0.24%停、0.5%验收。HYPE实际入篮后原与等风险双成本终值和共同Calmar不低、日历回撤不深。八情景，1.3综合和1.5固定，100%预警超过200%超限。新增信号相对母版变化幅度0.8及1.2，主压各自撤最佳与前三分别切回正式与两对照。年度、13执行事件、固定63、首尾126与252、504滚动与扩展隔21每126期重选，5000次同步抽样。累计1557加四项八邻档，6与8块PBO，DSR计历史六次中断。已见历史不自动晋升。'))
    end(planC,models=variants)
@lru_cache(2)
def inputs(c):return load(coverageC/(c+'.npz'))['features']
def sim(c,k,scale=1.075,sc='normal',minute=True,route=None,strength=1.):
    if route is None and k in anchors:return priorC.sim(c,k,scale,sc,minute)
    seq=tuple(route)if route is not None else (k,)*(N+1)
    assert len(seq)==N+1
    clock=tuple(G if v in variants else v for v in seq)
    f=inputs(c);lag=int(sc=='single')
    log=np.zeros((N-cut,10));orig=basket.modify;cnt=0
    ledger=funds.stock.Inventory
    close=ledger.close
    index=[None];seen=np.zeros(N-cut,dtype=int)
    def tick(self,*args,**kw):
        result=close(self,*args,**kw)
        index[0]=len(self.data)-1
        return result
    def change(key,common,proposal,score,mean,held,carry,pending,net,owed,price,prev,amp):
        nonlocal cnt
        i=index[0];cnt+=1;seen[i]+=1
        t=max(0,i-lag);tag=seq[cut+t]
        v,m,f0,m0=f[t]
        assert abs(f0-score)<1e-9 and abs(m0-mean)<1e-9,(i,t,cnt,f0,m0,score,mean)
        d=min(1.,max(-1.,score-mean))
        use=tag in variants and i>=lag and strength>0.
        nxt=tilt(tag,v,m,score,mean,strength)if use else d
        current=score if abs(nxt-d)<1e-14 else mean+nxt
        y,state,rec=orig(key,common,proposal,current,mean,held,carry,pending,net,owed,price,prev,amp)
        assert abs(state)<=.10000001
        log[i]=[v,m,score,mean,d,nxt,prev,state,sum(y),float(use)]
        return y,state,rec
    with patch.object(ledger,'close',tick),patch.object(basket,'modify',change):
        x,tape=priorC.sim(c,clock[cut],scale,sc,minute,route=clock)
    assert seen.min()>=1,(cnt,seen.min(),seen.max())
    assert np.max(abs(log[:,8]-x['overlay'][:,10]))<1e-9
    assert np.max(abs(log[:,7]-x['overlay'][:,5]))<1e-9
    assert not x['goal'][:982,3].any()
    np.testing.assert_array_equal(x['nativeBTC'][:,0],x['nativeBTC'][:,1])
    x['heat']=log;x['visits']=seen
    return x,tape
def evaluate(c,k,x,m,l=cut,r=train):
    res=a.metric(x,x,l,r)
    _,p,h=j.checks.stress(x,m);sl=slice(l-cut,r-cut)
    return dict(cost=c,key=k,cagr=res['cagr'],dd=res['dd'],cm=res['calmar'],sortino=res['sortino'],vol=vol(x,l,r),peak=max(p[sl]),heavy=max(h[sl]),alerts=sum(p[sl]>=alarm),over=sum(np.maximum(p[sl],h[sl])>limit200))
def work(job0):
    c,k=job0
    x,m=sim(c,k);j.checks.invariant(x)
    storex(folder(k),c,k,x,m)
    q=evaluate(c,k,x,m);full=evaluate(c,k,x,m,cut,N)
    print(k,c,full['cagr'],full['dd'],flush=True)
    return dict(**q,**{'after_'+v:n for v,n in full.items()if v not in ('key','cost')})
def run():
    initial();assert sealed(planC)
    for d,g in zip(stages,groups):
        if sealed(d):continue
        freeze(d,[planC,coverageC],dict(fix='采用该次库存账本的收盘索引，保留前缀重放与最终回放，原01-hot触发时序断言未出成绩。',group=g,source=[ids[T],ids[G]],description=[labels[k]for k in g]))
        try:
            csvout(d,'screen',list(serial(work,[(c,k)for k in g for c in costs])))
            end(d,group=g)
        except Exception:fail(d);raise
if __name__=='__main__':run()
