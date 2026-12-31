"""Two enhancement rounds and one structural compression. Selection sees only 922 returns."""
from .z8_mtm_clock import *
from .z8_mtm_model import Design,Overlay
from dataclasses import asdict,replace
from functools import lru_cache
import gc
failedRound=rounds[0];rounds=[home/'02-profit-r1',*rounds[1:]]
def mpath(k):return rounds[trials.index(k)//2]
def leadersM():return [read(t/'results.json')['results']['selected']for t in rounds if (t/'results.json').exists()]
def params(k):
    if k==B:return Design()
    return Design(**read(mpath(k)/'protocol.json')['parameters']['detail']['spec'][k])
def specs(n):
    if n==0:return {'163P':Design('sign'),'163W':Design('speed')}
    if n==1:
        q=params(leadersM()[0])
        return {'164D':replace(q,guard='giveback'),'164G':replace(q,guard='profit')}
    return {'165S':replace(params(leadersM()[1]),trend='off'),'165F':Design(guard='one')}
def hold(c):
    d=table(timing,c+'-normal-stages')[:-1]
    out=[]
    for name,cond in [('second',lambda x:float(x['normal'])>1.2),('running',lambda x:float(x['normal'])>=1.)]:
        for gate in ('down3','giveback','profit'):
            idx=[i for i,r in enumerate(d)if cond(r)and i>=20]
            def value(i):
                r=d[i];q=float(r['d3']);w=float(r['d20'])
                return q<0 and (gate=='down3'or(gate=='giveback'and w>q)or(gate=='profit'and w>0))
            for y in [True,False]:
                ix=np.array([i for i in idx if value(i)==y])
                out.append(dict(cost=c,scope=name,condition=gate,active=int(y),n=len(ix),pre=int(sum(ix<982)),post=int(sum(ix>=982)),clusters=int(bool(len(ix)))+int(sum(np.diff(ix)>21))))
    return out
def protocolM():
    if check(planM):return
    assert check(timing)
    support=sum([hold(c)for c in costs],[])
    freeze(planM,'163-166-plan',[timing,staged,last.review],dict(baseline=appointed.ID,support=support,registration=digest(appointed.REC),previous=bind,
        logic='方向不变。半导体三本按当前持仓计价的未加外层杠杆日净值用于判断收益质量，日线收盘后决定下一窗口倍率。先验反证是拖累正常上涨、主要依靠五月两次或仅靠被动缩小风险。回收和双核心审批不动。前109期共同代理不变。所有历史已见。',
        trials='163P连续增强时三期净跌仅给1.2，否则原档。163W按近三期净跌占绝对对数波动路程的比例连续扣0至0.2。第二轮传入首轮代表。164D过去20期的前17期有盈利时，近3期净跌占该盈利与净跌之和作为压力。164G近20期为正时按三期下行效率。D/G在1倍或以上扣最多0.25，首次最多0.0625，连续0.125，恢复每次0.125，原防守0.5优先并重置。165S只用第二轮保护，165F不用20期和附加状态，复用三期下行效率扣0至0.0625。保留原1.2至1.4和所有硬限制。',
        ranking='前922期按原1.075，先最少1.3倍模型超限日（含在途），再最小化两档最大回撤恶化正值，随后较低Calmar、较低索提诺、较低年化。两项内择代表，低于正式也保留作诊断。第三轮比较前两代表与两项简化，等安全且主压年化至多降0.5个百分点、回撤加深不逾0.1个百分点、低Calmar保留99.5%时优先165F、165S和第一轮。不以事后验证改选。',
        matching='各路径与正式MS157T匹配前922期日收益波动，高侧下调1.075至0.80，误差0.5%以内不动，最多4次割线近似。不按收益调倍率。选定代表匹配后保留绝对倍率至各执行压力。MS157E、MS129E、MS109b原倍率作为辅助对照。主压逐档检验，较低共同收盘Calmar排名。原倍率重大线年化加20点或回撤降5点，双档不降年化与索提诺、不增回撤。等名义仅归因。无前瞻门槛，无自动晋升。',
        pressure='六种原场景，另做内层方向、外层许可单独延迟、两者延迟且短仓保持、旧内部延迟、首窗半量。1.3含在途和先成交不得超限，1.5固定本金六场景按日期去重不多于正式。若锁定倍率有调整，对变化侧复算。对账和资格独立检查沿用上轮。',
        checks='相对原版。撤5月12和15日的全部外层增减，另只撤新增规则，并对两版同时撤回原首次分档。原14段主压逐个切回正式，对最佳、前三按两成本交叉重演。不删除持仓。邻档信号强度0.75和1.25，限原始上限。时序扩展、滚动504期隔21期每126期在本轮原倍率六条与正式之间按较低Calmar重选，状态连续。原家族658项加六项与两个邻档按双档日收益联合去重，PBO六八块，DSR调整，按原验收门槛。126/252首尾与各偏移、逐年、63/126配对循环抽样5000次、集中度。诊断情景不贡献票数。家族条件选入有事后偏差。'))
    save(planM,'support',support)
    end(planM,'冻结两轮优化、一轮简化与反证。',selected=B)
def run_inner(c,k,design,folder,mode='normal',route=None):
    if route is None:route=[design]*1300
    u,notes=clock_pass(c,k,mode,Overlay(route),folder)
    z.store(folder/f'{c}-{k}-sleeve.npz',**u)
    if mode=='normal':
        b=sleeve(staged,c,B)
        for nm in ['timing','symbol','phase','size']:np.testing.assert_array_equal(u[nm],b[nm],err_msg=nm)
        assert table(folder,c+'-'+k+'-fills')==table(staged,c+'-157T-executed')
    return u,notes
def simulateM(c,k,u,scale=1.075,mode='normal'):
    return execute_book(c,k,single,u,scale,mode,True)
def pathM(c,k):
    if k in ctrl:return read_fixed(c,k,'raw')
    return load(file(mpath(k),c,k,'raw'))
def trainrow(c,k,x,mm,note):
    b=pathM(c,B)
    w=downside(x,mm)[1][:train-cut]
    subset=note[:train-cut]
    return dict(cost=c,key=k,n=train,hit=int(sum(w>=1.)),pressurePeak=float(max(w)),changed=sum(t['changed']for t in subset),gap=vol(x)/vol(b)-1.,**metric(x,b,0,train))
def optimize(c,n):
    path=rounds[n];out=[]
    for k,d in specs(n).items():
        u,notes=run_inner(c,k,d,path)
        x,t,mm=simulateM(c,k,u)
        persist(path,c,k,'raw',x,t,mm)
        out.append(trainrow(c,k,x,mm,notes))
        print('training',c,k,out[-1]['calmar'],flush=True)
    save(path,'train-'+c,out)
def summaryM(n):
    rows=[]
    for c in costs:
        b,m=basic(c)
        rows.append(trainrow(c,B,b,m,[]))
    for p in rounds[:n+1]:rows.extend(both(p,'train'))
    def val(k,j):return [float(only(rows,cost=c,key=k)[j])for c in costs]
    def rank(k):return (-sum(val(k,'hit')),-max([0.]+[u-v for u,v in zip(val(k,'dd'),val(B,'dd'))]),min(val(k,'calmar')),min(val(k,'sortino')),min(val(k,'cagr')))
    pool=list(specs(n)) if n<2 else ['165F','165S',*leadersM()]
    best=max(pool,key=rank);leader=best
    if n==2:
        for k in pool:
            if rank(k)[0]<rank(best)[0]or rank(k)[2]<.995*rank(best)[2]:continue
            if min(u-v for u,v in zip(val(k,'cagr'),val(best,'cagr')))<-.005:continue
            if max(u-v for u,v in zip(val(k,'dd'),val(best,'dd')))>.001:continue
            leader=k;break
    save(rounds[n],'summary',rows)
    end(rounds[n],'训练期代表，不表示已通过。',selected=leader,score=list(rank(leader)),baseScore=list(rank(B)),training_winner=best)
    print('selected',leader,flush=True)
def run():
    protocolM()
    with ProcessPoolExecutor(2)as pool:
        for n,d in enumerate(rounds):
            if check(d):continue
            freeze(d,str(163+n)+'-round',[planM,*rounds[:n]],dict(spec={k:asdict(q)for k,q in specs(n).items()},predecessors=leadersM(),revision='训练压力列改名以免与回撤峰值日期同名。不改变冻结参数或选优。',previousFailure=digest(failedRound/'failed_run.json')))
            try:
                list(pool.map(optimize,costs,[n,n]))
                summaryM(n)
            except Exception as e:failed(d,e);raise
if __name__=='__main__':run()
