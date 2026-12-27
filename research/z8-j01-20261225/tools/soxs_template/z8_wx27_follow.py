"""WX28C. Post hoc matched dates and sequential confirmation, no orders."""
from .z8_wx27_walk import *
def configR():
    p=read_json(walk27/'protocol.json')
    p.update(strategy_id='Z8.WX28C-follow',variants={'Z8.WX28C-'+k+'@1.0.0':k for k in ['break','bottom','top','fire','equal','control','delayed','clusters']},
      data_visibility=dict(source={q.name:verified(q)for q in [raw27,events27,events28,walk27]},code=digest(Path(__file__))))
    p['parameters'].update(follow='看过主结果后检验高位推进转负相对滞涨，及连续下跌后跌幅缩小相对跌幅扩大的差异。主窗保持原第22期到期。分开已过与剩余损益，1/5期后只按当时信息判断是否价高于原信号收盘且等额推进转正。另按上一次5期低点是否守住及双核心分仓五行状态拆解。不能提前用确认结果筛选原信号。',
       matched='每个左组事件在同市场、同阶段的右组中，找相隔至少21期的最近可比日期，按最近相对量、波动、距高、10期累计动量和63期趋势的经验秩匹配。另只按近期成交额匹配以及增加近5期涨跌的严格对照。允许重复使用对照，报告不同对照数与实际量差，属于事后相关性。按日历起点平移21次；把同市场同阶段交叠窗口连接为组，所有组只保留首次，删除最强三个差异贡献组。')
    return p
def rk(a):return np.searchsorted(np.sort(a),a)/len(a)
def run():
    report27.mkdir(exist_ok=True);freeze(report27,configR());print('sealed',flush=True)
    O=dict(np.load(A25/'state.npz'));z=dict(np.load(raw27/'state.npz'));ds=O['dates'];n=len(ds)
    ids,t,h,d,Y,path,masks,groups,S,gap=get27(O,z,'money',0)
    stats=[];pairs=[];offset=[];flow=[];cl=[];timing=[];timed=[];years=[]
    W=z['money'];p=O['px'][:,:3];days=np.arange(n)
    vol=O['v63'][:,:3,6];power=O['mainpower']
    for task,(left,right,k)in dict(comparisons,broken=('broken','stall',3)).items():
        y=Y[:,:,k];blobs=[]
        for j,name in enumerate(names[:3]):
            for ph in ['pre','post']:
                i=t[mask25(t,ph)];u=i[(masks[left]|masks[right])[i,j]];a=u[masks[left][u,j]];b=u[masks[right][u,j]]
                group=np.cumsum(np.r_[1,np.diff(u)>21])
                for g in np.unique(group):
                    s=u[group==g]
                    for r in s:
                        blobs.append(dict(task=task,market=name,phase=ph,i=r,cluster=str(j)+ph+str(g),first=int(r==s[0]),side=int(r in a),value=y[r,j],ret=path[r,j,0],pnl=power[r+22,j]-power[r+1,j]))
                features=np.c_[W[:,j,6],vol[:,j],gap[:,j],div(p[:,j]-np.roll(p[:,j],10),vol[:,j]),O['v63'][:,j,5],O['v5'][:,j,5]]
                X=np.zeros_like(features);X[i]=np.column_stack([rk(q)for q in features[i].T])
                for level,dim in [('amount',1),('risk',5),('strict',6)]:
                    for r in a:
                        c=b[np.abs(b-r)>=21]
                        if not len(c):continue
                        ix=c[np.argmin(np.linalg.norm(X[c,:dim]-X[r,:dim],axis=1))]
                        pairs.append(dict(task=task,market=name,phase=ph,level=level,day=ds[r],peer=ds[ix],ratio=np.exp(abs(features[r,0]-features[ix,0]))-1,
                           diff=y[r,j]-y[ix,j],ret=path[r,j,0]-path[ix,j,0],low=path[r,j,1]-path[ix,j,1],
                           pnl=power[r+22,j]-power[r+1,j]-power[ix+22,j]+power[ix+1,j],spread=abs(features[r,5]-features[ix,5])))
                if task not in ['broken','bottom']:continue
                for key,ind in [(left,a),(right,b)]:
                    for r in ind:
                        for lag in [1,5]:
                            i0=r+lag;start=i0+1;end=r+22
                            # No conditioning on a future low or on reaching the outcome boundary.
                            good=p[i0,j]>p[r,j]and W[i0,j,0]>0
                            stable=p[r+1:i0+1,j].min()>=p[r-4:r+1,j].min()
                            for active in [0,1]:
                                if active and r not in u[np.r_[True,np.diff(u)>21]]:continue
                                timing.append(dict(task=task,state=key,market=name,phase=ph,i=r,day=ds[r],lag=lag,first=active,confirmed=int(good),hold=int(stable),
                                 already=np.expm1(p[start,j]-p[r+1,j]),later=np.expm1(p[end,j]-p[start,j]),low=np.expm1(p[start:end+1,j].min()-p[start,j]),
                                 up=np.expm1(p[start:end+1,j].max()-p[start,j]),leg=power[end,j]-power[start,j],gain=int(p[end,j]>p[start,j])))
        for scope in ['all','core']+names[:3]:
            for ph in phases:
                def keep(q):return q['task']==task and (ph=='all'or q['phase']==ph)and (scope=='all'or scope=='core'and q['market']!='third'or scope==q['market'])
                tag=dict(scope=scope,phase=ph,task=task)
                for level in ['amount','risk','strict']:
                    a=[r for r in pairs if keep(r)and r['level']==level]
                    if a:stats.append(dict(**tag,level=level,n=len(a),unique=len(set((v['market'],v['peer'])for v in a)),amountGap=np.median([v['ratio']for v in a]),**{k0:mean([v[k0]for v in a])for k0 in ['diff','ret','low','pnl','spread']}))
                a=[r for r in blobs if keep(r)]
                if not a:continue
                i=np.array([r['i']for r in a]);side=np.array([r['side']for r in a])>0
                target=np.array([r['value']for r in a]);groups0=np.array([r['cluster']for r in a])
                if not(side.any()and (~side).any()):continue
                weight=(target-target.mean())*(side/side.sum()-(~side)/(~side).sum())
                g=np.unique(groups0);order=g[np.argsort([-weight[groups0==v].sum()for v in g])]
                for label,sel in [('each',i>=0),('first',np.array([r['first']==1 for r in a])),('drop1',~np.isin(groups0,order[:1])),('drop3',~np.isin(groups0,order[:3]))]+[('offset'+str(j),i%21==j)for j in range(21)]+[('omit'+str(u),np.array([str(ds[j])[:4]!=str(u)for j in i]))for u in range(2023,2027)]:
                    s0=sel&side;s1=sel&~side
                    if not (s0.any()and s1.any()):continue
                    cl.append(dict(**tag,sample=label,n0=s0.sum(),n1=s1.sum(),groups=len(np.unique(groups0[sel])),left=mean(target[s0]),right=mean(target[s1]),diff=mean(target[s0])-mean(target[s1])))
                if task in ['broken','bottom']:
                    for state in [left,right]:
                        for lag in [1,5]:
                            for first in [0,1]:
                                rows=[r for r in timing if keep(r)and r['state']==state and r['lag']==lag and r['first']==first]
                                for test in ['confirmed','hold']:
                                    for bit in [0,1]:
                                        use=[r for r in rows if r[test]==bit]
                                        if use:timed.append(dict(**tag,state=state,lag=lag,first=first,test=test,bit=bit,n=len(use),**{k0:mean([v[k0]for v in use])for k0 in ['already','later','low','up','leg','gain']}))
    for k,r in [('pairs',pairs),('matched',stats),('withdraw',cl),('confirmation',timed),('timing',timing)]:rowsave(report27,k+'.csv',r)
    finish(report27,dict(forward=0,orders=False));print(verified(report27))
if __name__=='__main__':run()
