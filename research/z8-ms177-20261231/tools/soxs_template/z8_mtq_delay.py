"""Supplemental isolated third-sleeve sell window delays, holding capital until release."""
from .z8_mtq_lag_r1 import *
blocked=home/'04d-exit-clock'
def execute_case(c,k,n):
    old=z.engine9.Layer.execute
    clock=np.zeros((1300,4))
    def delay(self,i,eq,d,q,units,cl,op,sold,buys):
        if i==0:self.pause_age=0
        self.pause_age=self.pause_age+1 if sold>1.e-9 else 0
        skip=0<self.pause_age<=n
        if skip:
            for j in units:units[j]=q.get(j,0.)
        old(self,i,eq,d,q,units,cl,op,sold,buys)
        before=sum(q.get(j,0.)*cl[j] for j in units)/eq
        after=sum(units[j]*cl[j]for j in units)/eq
        if skip:assert all(q.get(j,0.)==units[j] for j in units)
        clock[i]=[self.pause_age,int(skip),before,after]
    s0=1.075 if k==B else float(fit(c,k)['scale'])
    with patch.object(z.engine9.Layer,'execute',delay):
        x,t,m=replayN(c,k,spec(k),officialM(c),s0)
    assert np.allclose(clock[:,2],x['prior'],atol=1.e-8)
    assert np.all(x['room'][:,4]+1.e-9>=x['prior'])
    assert sum(m['minutes'])==2723100
    x['pauseTest']=clock
    persist(blocked,c,k,'delay'+str(n),x,t,m)
    return x,downside(x,m)[1],clock
def workerD(c):
    out=[]
    for n in (1,2):
        values={k:execute_case(c,k,n)for k in [B,P,subject()]}
        for k,(x,r,log)in values.items():
            own=scenario(c,k,'normal','risk')[0]
            for ph in ('full','pre','post','late'):
                l,j=segments[ph];a0=max(0,l-cut);b0=j-cut
                interval=slice(a0,b0)
                q=metric(x,values[B][0],l,j);p=metric(values[P][0],values[B][0],l,j)
                out.append(dict(cost=c,key=k,delay=n,phase=ph,paused=int(sum(log[interval,1])),attempts=sum(log[interval,0]>0),own=q['multiple']/(own['nav'][j]/own['nav'][l])-1.,vsParent=q['multiple']/p['multiple']-1.,refCM=metric(values[B][0],values[B][0],l,j)['calmar'],parentCM=p['calmar'],hits=sum(r[interval]>=1.),peakRisk=max(r[interval]),high=sum(np.max(x['approval'][interval,11:13],1)>1.15000001),**q))
    save(blocked,'results-'+c,out)
def run():
    if check(blocked):return
    assert check(pressureN) and check(lagQ)
    assert float(fit('main',subject())['base'])==float(fit('stress',subject())['base'])==1.075
    freeze(blocked,'179-delay-check',[planN,*rounds,pressureN,lagQ],dict(subject=subject(),controls=ctrl,versions={str(n):diag('179-delay'+str(n))for n in [1,2]},hypothesis='补充反证，不参与选择或替代原门槛。对比持续半量与有限阻塞，若改善只在长期残余时出现，不视为普适。各自用正常训练时锁定倍率。每段连续需要第三仓卖出的第1或前2个窗口完全未成，不同时买，之后恢复原执行并按最新目标重算。中断需求即重置。逐日核对库存全留和本金，所有原始行情与其他仓决策时点不动。'))
    try:
        with ProcessPoolExecutor(2)as pool:list(pool.map(workerD,costs))
        end(blocked,'补充单侧阻塞模拟，不参与选优，按退出需求段统计。',selected=subject())
    except Exception as e:failed(blocked,e);raise
if __name__=='__main__':run()
