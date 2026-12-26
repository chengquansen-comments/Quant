"""WX21B. Competing first confirmations on their native clocks. No execution layer."""
from .z8_wx21_clock import *
from functools import lru_cache
def protocolB():
    p=read_json(tape21/'protocol.json')
    p.update(strategy_id='Z8.WX21B-race',data_visibility=dict(parent=verified(tape21),script=digest(Path(__file__))),
       variants={'Z8.WX21B-'+q+'@1.0.0':q for q in methods21})
    p['parameters'].update(random='固定对称正态价格增量，标准差为截至当日63共同收益的对数标准差。加密按自然日折合根号252/365.25。中性时钟设当前恰在极值，日周月宽度为k倍根号1/5/21期。完整模型用历史极值的实际冻结反转线。模拟创新低或创新高后，冻结在本次判断时可见的各周期标准差。仅按已知收盘日历，模拟天数到原第22期，重叠路径只作情景。space为固定边界连续价格先触的无漂移距离比，daily是假设随时能确认的反证。对称路径使用共同随机数。',
        inference='所有相交区间合并，以原始事件为点估计权重。95%区间用有放回抽连通组一万次，符号翻转双侧。单组不计算区间。每组删一和删前三个净正贡献最大的组，不足时留空。预先冻结的主假设仅一项，分解不作筛选。')
    return p
@lru_cache(None)
def noise(n):
    a=np.random.default_rng(260121).standard_normal((n,2048))
    return np.cumsum(np.c_[a,-a],axis=0)
def grids21(bank,name,i,h):
    iscoin=name in ('crypto','three')
    days=bank['cut'if iscoin else 'calendar'][i:i+h+2]
    assert len(days)==h+2
    if iscoin:
        start=date.fromisoformat(str(days[0]))
        loc=np.array([(date.fromisoformat(str(d))-start).days for d in days])
        dates=[str(start+timedelta(days=j))for j in range(loc[-1]+1)]
    else:
        dates=days;loc=np.arange(len(dates))
    points=[loc[1:h+1]]
    for tf in 'WM':
        marks=np.array([j for j in range(1,loc[h]+1)if turns.periodkey(dates[j],tf)!=turns.periodkey(dates[j+1],tf)],int)
        found=np.full(h,-1,int)
        if len(marks):
            pos=np.searchsorted(loc[1:h+1],marks)
            assert len(set(pos))==len(pos)
            found[pos]=marks
        points.append(found)
    return np.array(points),noise(int(loc[h]))*(np.sqrt(252/365.25)if iscoin else 1.)
def sim21(steps,path,edge,peak,width):
    # Arrays are in units of the known daily volatility. A tie needs two closes on the same decision.
    n=path.shape[1];h=steps.shape[1]
    when=np.full((3,n),h+1,dtype=np.int16)
    for j,s in enumerate([-1,1,1]):
        hi=np.full(n,peak[j],float);line=np.full(n,edge[j],float)
        for t in np.flatnonzero(steps[j]>0):
            v=path[steps[j,t]-1]
            cross=(s*v<=s*line)&(when[j]>h)
            when[j,cross]=t+1
            fresh=s*v>s*hi
            hi[fresh]=v[fresh];line[fresh]=v[fresh]-s*width[j]
    up=when[0];bad=when[1:].min(0)
    return [(bad<up).mean(),((bad==up)&(up<=h)).mean(),(up<bad).mean(),((bad>h)&(up>h)).mean()]
def predict21(bank,name,k,i,h):
    bars=[bank[name+s+str(k)][i]for s in 'DWM']
    assert [int(b[0])for b in bars]==[-1,1,1]
    now=bars[0][3];vol=bars[0][2]
    width=np.array([k*b[2]/vol for b in bars])
    edge=np.array([(b[1]-now)/vol for b in bars])
    # Recover actual native extreme prices from the archived pivot indices, always at/before i.
    peak=[]
    for s,q in zip('DWM',bars):
        hist=bank[name+s+str(k)][:i+1]
        idx=np.searchsorted(hist[:,5],q[4])
        assert idx<=i and hist[idx,5]==q[4],(name,s,k,i,idx,q[4])
        peak.append((hist[idx,3]-now)/vol)
    typical=k*np.sqrt([1.,5.,21.]);steps,paths=grids21(bank,name,i,h)
    neutral=sim21(steps,paths,typical*[1,-1,-1],np.zeros(3),typical)
    joint=sim21(steps,paths,edge,peak,width)
    daily=sim21(np.tile(steps[0],(3,1)),paths,edge,peak,width)
    u=max(0.,edge[0]);v=max(0.,-max(edge[1:]))
    wait=lambda st:int(np.flatnonzero(st>0)[0]+1)if (st>0).any()else None
    return dict(clock=neutral[0],space=u/(u+v),daily=daily[0],race=joint[0],tieProb=joint[1],repairProb=joint[2],openProb=joint[3],
        repairRoom=edge[0],weekRoom=-edge[1],monthRoom=-edge[2],sig=vol,waitW=wait(steps[1]),waitM=wait(steps[2]))
def events21(bank):
    rows=[]
    for name,k in product(names21,ks):
        S=side21(bank,name,k);idx=notices21(S)
        for lag in [0,1,5]:
            prior0=[]
            for t in idx:
                if t+22>1300 or t<982<t+22:continue
                label,fix,sp=outcome21(S,t)
                if min(fix,sp)<=lag:continue
                i=t+lag
                hist=[q for j,q in prior0 if j+22<i]
                prior=(.5+sum(hist))/(1.+len(hist))
                prior0.append((t,int(label=='spread')))
                if t<504:continue
                a=predict21(bank,name,k,i,22-lag)
                rows.append(dict(name=name,k=k,lag=lag,i=t,day=bank['dates'][t],observed=bank['dates'][i],phase=phase_name(t),end=bank['dates'][t+22],label=label,first=min(fix,sp),spread=int(label=='spread'),tie=int(label=='tie'),priorN=len(hist),prior=prior,**a))
    return rows
def components21(i):
    return np.cumsum(np.r_[1,np.diff(i)>22])-1
def band21(x,cluster):
    count=np.bincount(cluster);total=np.bincount(cluster,weights=x)
    n=len(count);r=np.random.default_rng(260121)
    if n<2:return dict(groups=n,lo=None,hi=None,p=None,drop1=None,drop3=None)
    draws=r.integers(0,n,(10000,n));boot=total[draws].sum(1)/count[draws].sum(1)
    if n<=16:
        signs=2*((np.arange(2**n)[:,None]>>np.arange(n))&1)-1
        p=np.mean(abs(signs@total)>=abs(total.sum())-1.e-12)
    else:
        signs=2*r.integers(0,2,(50000,n))-1
        p=(1+(abs(signs@total)>=abs(total.sum())-1.e-12).sum())/50001
    def delete(m):
        keep=np.argsort(-total,kind='stable')[m:]
        return total[keep].sum()/count[keep].sum() if len(keep)>0 else None
    return dict(groups=n,lo=np.quantile(boot,.025),hi=np.quantile(boot,.975),p=p,drop1=delete(1),drop3=delete(3))
def slices21(rows):
    for (name,k,lag),g0 in grouped(rows,'name k lag').items():
        for ph in ['all','pre','post']:
            a=[r for r in g0 if ph=='all'or r['phase']==ph]
            if not a:continue
            assert np.all(np.diff([int(q['i'])for q in a])>0)
            for apart in [0,1]:
                periods=disjoint([int(q['i'])for q in a],21)
                b=[r for r in a if not apart or int(r['i'])in periods]
                group=components21(np.array([int(r['i'])for r in b]))
                yield dict(name=name,k=k,lag=lag,phase=ph,apart=apart,n=len(b)),b,group
def run():
    risk21.mkdir(exist_ok=True);freeze(risk21,protocolB());print('sealed',flush=True)
    bank=dict(np.load(tape21/'clock.npz'));rows=events21(bank)
    totals=[];tests=[];audit=[]
    for tags,b,gp in slices21(rows):
        get=lambda key:np.array([float(q[key])for q in b])
        for ties in [0,1]:
            y=get('spread')+ties*get('tie')
            for model in methods21:
                x=get(model);delta=(get('clock')-y)**2-(x-y)**2
                totals.append(dict(**tags,model=model,ties=ties,positive=y.sum(),rate=y.mean(),forecast=x.mean(),brier=((x-y)**2).mean(),auc=auc(y,x),better=delta.mean(),groups=len(set(gp))))
            if not tags['apart']and not ties and int(tags['lag'])==0:
                for control in methods21[:-1]:
                    delta=(get(control)-y)**2-(get('race')-y)**2
                    tests.append(dict(**tags,control=control,better=delta.mean(),**band21(delta,gp)))
                if tags['phase']=='all':
                    for q,gg in zip(b,gp):
                        audit.append(dict(name=tags['name'],k=tags['k'],i=q['i'],day=q['day'],cluster=gg))
    for n,z in [('predictions',rows),('scores',totals),('inference',tests),('clusters',audit)]:rowsave(risk21,n+'.csv',z)
    finish(risk21,dict(observations=len(rows),models=methods21,forward=0));print(verified(risk21))
if __name__=='__main__':run()
