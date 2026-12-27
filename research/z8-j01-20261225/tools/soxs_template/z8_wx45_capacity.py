"""WX45. Inventory, stress capacity and a causal replay adapter. No orders."""
from .z8_wx42_bounded import *
from .z8_wx22_daily import base22
A45=dest('wx45-capacity');B46=dest('wx46-action');C46=dest('wx46-match');D46=dest('wx46-audit');E46=dest('wx46-review')
major=['metal','earth','new','single','pool']
neigh=['low','high','short','long','slower','faster']
keys45=['J']+major+['v7','crypto']+neigh
def proto45():
    assert registration.configuration()['strategy']==j1 and not registration.configuration()['orders_enabled']
    return dict(strategy_id='Z8.WX45-capacity',strategy_version='1.0.0',baseline=j1,controls=[j1,'flat-core'],capital=size,costs=d.du.u.COST,windows=['2021-10-06','2025-09-05','2026-12-10'],
       variants={k:(j1 if k=='J'else 'Z8.WX46-'+k+'@1.0.0')for k in keys45+['flat-'+k for k in major]},
       data_visibility=dict(source={p.name:verified(p)for p in [base22,A,R44,S44]},code={Path(q.__file__).name:digest(Path(q.__file__))for q in [active,d,quote,funds]},script=digest(Path(__file__))),
       parameters=dict(question='土是已发生损失后权益还能承接的风险，金是如何约束新增、存量和恢复。检验统一行业或多币单日冲击超过额度时的敞口治理，不预测方向。若减少回撤只靠平均仓位降低，或牺牲趋势，或去一轮后失效则不改J01。',
         support='主成本前后亏损≥10%各2日，≥8%为9与6日。先看原持有量情景损失，在8/10/12%附近，V7主行业超限连续段前28/19/11，后10/13/14。加密名义粗估前39/29/27，后5/3/1。两核心合计12/15/18%附近前40/45/45，后16/14/10。极稀疏，不从事件拟合。精确目标与老仓另核，保存两侧与触发年。',
         shock='每单位币名义按15%同跌，V7按SOXX与SMH行业不利5%，穿透SOXL与SOXS方向近似三倍后合并，SPY按5%。以已预留第三仓本金的5%作额外占用代理，不将其视为现金收入。冲击倍数0.5/1/1.5/2。预算不是保证损失上限。保留实际应退未退和旧仓先不退的合并压力。',
         rules='固定版metal单核心情景额度10%权益，联合15%扣第三仓压力。先限制各核心，再同比收缩至联合预算。earth再按本策略已结算63期高水位回撤线性压缩，回撤从0到20%，两额度从100%收至50%，防锁死。new同earth只限制新增，不主动削既有总风险。single、pool各保留earth的一种上限。v7与crypto仅调整相应腿，其他原样，仍看全仓压力。邻域low/high两额度同时乘0.8/1.2，short/long高水位21/126期，slower/faster首步2.5/7.5点，均以earth为中心。',
         execution='先算当期目标，新增超出预算即不放行。对于旧仓，额外减仓首步不超过原目标5点，压力连续第二期起每次10点。缺口缩小后连续两次确认每期最多恢复10点。原目标归零无条件执行。按币方向同比，V7为组合名义代理。新仓先成旧仓不退出的峰值另核，不把委托视同成交。延迟以滞后收盘与滞后已结算净值；风险约束只减，第三仓保留原逻辑，不用释放的额度追加。每个候选独立复利。'),
       execution='按共同收盘完成的纽约与UTC20日线，原08时345加密报价，分钟只判成交。V7目标与日收益代理，第三仓开盘代理，执行规模75000U连续库存、净值指数逐期复合。日指相邻共同收盘，另报日历净值。主压沿用10/30基点及资金费、分档和参与率。延迟、半量、旧仓阻塞和新先成压力。研究不改Step。',
       scoring='双成本较低Calmar。最差共同期、最差5%均值、15%日历回撤次数、最大回撤须改善。相对J01与各自等平均敞口重放终值不低，趋势捕获不低，分段与同执行。21期分块和上游事件、年度、最差日、六邻域、126和252首尾不重叠窗口、PBO6/8、DSR、滚动复验。前瞻为零。')
def forecast45(w):
    return np.array([.15*abs(w[:4]).sum(),.15*abs(w[5]-w[4])+.05*abs(w[6])])
def replay45(c,key,case='normal',flat=None):
    cfg=dict(low=.8,high=1.2);window=dict(short=21,long=126).get(key,63)
    scale=cfg.get(key,1);first=dict(slower=.025,faster=.075).get(key,.05)
    trace=np.zeros((1300,24));lock=np.zeros(2);down=np.zeros(2);rebound=np.zeros(2)
    def rule(t,i,total,carry,reserve,common,nav):
        a=common*(total-reserve)/total;b=carry/total
        raw=forecast45(a);oldrisk=forecast45(b)
        dd=1-nav[t]/max(nav[max(0,t-window):t+1])
        factor=1. if key=='metal'else 1-.5*min(1,dd/.20)
        cap=.10*scale*factor;third=.05*reserve/total;pool=max(0,.15*scale*factor-third)
        req=raw.copy()if key=='pool'else np.minimum(raw,cap)
        if key!='single'and req.sum()>pool:req*=pool/req.sum()
        goal=1-np.divide(req,raw,out=np.ones(2),where=raw>1.e-10)
        if key=='v7':goal[0]=0
        if key=='crypto':goal[1]=0
        if key=='J':goal[:]=0
        if flat is not None:goal[:]=flat
        for j in range(2):
            if raw[j]<1.e-10:lock[j]=down[j]=rebound[j]=0;continue
            step=first if down[j]<1 else .10
            down[j]=down[j]+1 if goal[j]>lock[j]+1.e-10 else 0
            rebound[j]=rebound[j]+1 if goal[j]<lock[j]-1.e-10 else 0
            free=max(0.,1-oldrisk[j]/raw[j])
            if flat is not None:lock[j]=goal[j]
            elif key=='new':lock[j]=min(goal[j],free)
            elif down[j]:lock[j]=min(goal[j],max(free,lock[j]+step))
            elif rebound[j]>=2:lock[j]=max(goal[j],lock[j]-.10)
        if key=='J':assert abs(lock).sum()<1.e-8
        assert min(lock)>=-1.e-10 and max(lock)<1.0000001
        effective=raw*(1-lock)
        trace[i]=np.r_[raw,oldrisk,goal,lock,effective,dd,cap,pool,third,abs(a[:4]).sum(),abs(a[4:]).sum(),abs(b[:4]).sum(),abs(b[4:]).sum(),a[4:7],abs(b[4:7]).sum(),max(oldrisk[0],effective[0])+max(oldrisk[1],effective[1])+third,np.dot([.15]*4,np.maximum(b[:4],a[:4]*(1-lock[0])))+.15*np.maximum(np.abs(b[4:6]),np.abs(a[4:6])*(1-lock[1])).sum()+.05*max(abs(b[6]),abs(a[6])*(1-lock[1]))+third]
        common[:4]*=1-lock[0]
        return 1.-lock[1]
    src=inspect.getsource(active.replay)
    needle='            k=control.step(i,total,carry,reserve,common)'
    assert src.count(needle)==1
    src=src.replace(needle,needle+'\n            k*=rule(t,i,total,carry,reserve,common,control.nav)')
    src=src.replace('    return {k:book[k]',"""    book.update(peak=quote.flowdetail(y)[1])
    return {k:book[k]""").replace("'flow','inv']","'flow','inv','peak']")
    env=dict(vars(active),rule=rule);exec(compile(src,'<WX45 limits>','exec'),env)
    x=env['replay'](c,0,case);x['trace45']=trace
    return x
def run():
    A45.mkdir(exist_ok=True);freeze(A45,proto45());print('sealed',flush=True)
    d.boot(d.state());tails=[];support=[];days=[]
    for c in cost:
        x=replay45(c,'J');a=dict(np.load(base22/(c+'.npz')));ds=a['dates'];z=x['trace45'];ref=read(c,0)
        for k in ['nav','cal','book']:np.testing.assert_allclose(x[k],ref[k],atol=1.e-8)
        np.testing.assert_allclose(z[:,18:21],a['actual'],atol=1.e-9)
        store(A45/(c+'.npz'),**x)
        r=x['book'][:,:4]/size
        for ph,l,h in spans:
            for n,u,level in [('crypto',z[:,0],.1),('v7',z[:,1],.1),('sum',z[:,0]+z[:,1]+z[:,13],.15)]:
                for w in [.8,1,1.2]:
                    q=u[l:h]>level*w;edge=q&~np.r_[False,q[:-1]]
                    support.append(dict(cost=c,phase=ph,core=n,limit=level*w,on=q.sum(),off=(~q).sum(),runs=edge.sum(),offRuns=sum(~q&np.r_[True,q[:-1]]),years=','.join(sorted(set(v[:4]for v in ds[l:h][edge])))))
        for i,v in enumerate(z):
            t=dict(cost=c,phase='pre'if i<982 else 'post',day=ds[i],end=ds[i+1],ret=r[i,0],crypto=r[i,1],v7=r[i,2],third=r[i,3],targetC=v[0],targetV=v[1],oldC=v[2],oldV=v[3],extra=v[13],dd=v[10],first=v[-1],stale=x['inv'][i,4]/size)
            days.append(t)
            if r[i,0]<=-.05:tails.append(t)
        print(c,flush=True)
    for name,tab in [('daily',days),('support',support),('loss',tails)]:rowsave(A45,name+'.csv',tab)
    finish(A45,dict(forward=0,orders=False));print(verified(A45))
if __name__=='__main__':run()
