"""Post hoc falsification of the apparent post-completion slowdown. No position or market rule."""
from .z8_wx17_test import *
checks=R/'z8-wx17-order_20261226'
def difference(g,y):
    return float(y[g].mean()-y[~g].mean()) if g.any() and (~g).any() else None
def adjustment(d,y,x):
    if len(y)<=x.shape[1]+3:return None
    a=np.column_stack([np.ones(len(x)),x]);z=d-a@np.linalg.lstsq(a,d,rcond=None)[0]
    if z@z<1.e-7:return None
    return float(z@y/(z@z))
def steps(flags,offset):
    # A permutation is completed only on six strictly increasing dates.
    n=len(flags);out=np.zeros((n,24),bool)
    for t in range(offset,n):
        for j,per in enumerate(permutations(range(1,5))):
            out[t,j]=sequence(flags[t-offset+1:t+1],(0,*per,0))==6
    return out
def run():
    checks.mkdir(exist_ok=True)
    p=read_json(evidence/'protocol.json')
    p.update(strategy_id='Z8.WX17-order',data_visibility=dict(parent=verified(evidence),code=digest(Path(__file__))))
    p['parameters'].update(posthoc='固定21期后出现反向差异。保留原始平均数，改按对数收益差去复利偏态。比较各24顺序、时间对齐偏差、按日级转强和不依赖周期起点的每21期固定网格、换市场起点、1.5与2.5尺度。去除任一结果年份和最有利于负差的三个观察，另做观察期收益、市场涨幅、当前三仓名义和其余23排列完成比例的线性控制。',rotation='按前后分段各自对日级J01净对数收益循环平移，偏移至少42期，3000次，固定原始起点和顺序标记。对观察的绝对均值差及24种排列最大值分别给经验频率。仅作时序错位安慰剂，不能排除所有状态与重叠依赖，不作正式显著性证据。')
    p['scoring']='检验走完次序本身是否具有稳定、增量、可提前观测的耗竭解释。若对日期、季节、顺序基准或前期收益控制敏感，保留为待验证假设。'
    freeze(checks,p)
    Z=dict(np.load(cycle/'states.npz'));ds=Z['ds'];n=len(ds);vol=np.load(study/'clock.npz')['volume']
    clock=np.array([np.nanmedian(v)if np.isfinite(v).any()else np.nan for v in vol])
    reg=[];rob=[];logs=[];results=[];placebo=[]
    all0=data(evidence,'fixed')
    for c in cost:
        a,v=account(c);nav=np.log(a['nav']);r=np.diff(nav);market=Z['mixD']
        f,_=indicator(a,v,clock);q=steps(f,21)
        prev=np.arange(n)-21
        for h in (5,21):
            for m,k in [('mix',2.),('mix',1.5),('mix',2.5),('crypto',2.),('semi',2.),('three',2.),('grid',2.)]:
                starts=entry_indices(Z,m,k) if m!='grid' else np.arange(21,n,21)
                for ph,l,u in spans:
                    t=starts[(starts>=max(l,21))&(starts+21+h<=u)&~((starts<982)&(starts+21+h>982))]+21
                    if not len(t):continue
                    events=q[t];flag=events[:,0]
                    y=nav[t+h]-nav[t];prior=nav[t]-nav[t-21]
                    row=dict(cost=c,h=h,phase=ph,market=m,k=k,n=len(t),yes=sum(flag),no=sum(~flag))
                    X=np.c_[prior,market[t]-market[t-21],a['book'][t-1,5:8]/size,events[:,1:].mean(1)]
                    d=difference(flag,y)
                    reg.append(dict(**row,prior=difference(flag,prior),gap=d,raw=difference(flag,np.expm1(y)),adjust_earned=adjustment(flag.astype(float),y,X[:,:2]),
                         adjust_all=adjustment(flag.astype(float),y,X),crypto=difference(flag,np.array([v[j:j+h,0].sum()for j in t])),
                         semi=difference(flag,np.array([v[j:j+h,1].sum()for j in t])),third=difference(flag,np.array([v[j:j+h,2].sum()for j in t]))))
                    if m!='mix'or k!=2. or d is None:continue
                    if ph=='all':
                        obs=[i for i in all0 if i['cost']==c and i['h']==str(h) and float(i['k'])==k]
                        np.testing.assert_allclose(np.expm1(y),[float(i['after'])for i in obs])
                        np.testing.assert_array_equal(flag,[int(i['complete'])for i in obs])
                    contrib=np.where(flag,y/sum(flag),-y/sum(~flag))
                    for s in range(len(t)):
                        logs.append(dict(**row,start=ds[t[s]-21],known=ds[t[s]],last=ds[t[s]+h],complete=int(flag[s]),before=np.expm1(prior[s]),after=np.expm1(y[s]),credit=contrib[s],density=X[s,-1]))
                    order=np.argsort(contrib)
                    for name,sel in [('remove1',order[1:]),('remove3',order[3:])]+[('year'+yy,np.array([j for j,z in enumerate(t)if ds[z+h][:4]!=yy],dtype=int))for yy in sorted(set(ds[z+h][:4]for z in t))]:
                        rob.append(dict(**row,remove=name,left=len(sel),gap=difference(flag[sel],y[sel]),raw=difference(flag[sel],np.expm1(y[sel]))))
                    w=events.sum(0);yes=events/np.maximum(w,1);no=(~events)/np.maximum(len(t)-w,1);weight=yes-no
                    weight[:,(w==len(t))|(w==0)]=0.
                    diff=y@weight
                    futures=np.zeros((3000,len(t)));rng=np.random.default_rng(1718)
                    for lo,hi in [(0,982),(982,1300)]:
                        idx=np.flatnonzero((t>=lo)&(t+h<=hi))
                        if not len(idx):continue
                        sub=r[lo:hi];nn=len(sub);rot=rng.integers(42,nn-41,(3000,1))
                        I=(rot+t[idx]-lo)%nn;cs=np.r_[0.,np.cumsum(np.r_[sub,sub[:h]])]
                        futures[:,idx]=cs[I+h]-cs[I]
                    draws=futures@weight
                    assert abs(diff[0]-d)<1.e-10
                    placebo.append(dict(**row,delta=d,rank=sum(diff<d-1.e-10)+1,negative=sum(diff<0),one=(1+sum(abs(draws[:,0])>=abs(d)))/3001,
                         family=(1+sum(np.max(abs(draws),axis=1)>=abs(d)))/3001))
    for name,items in [('sensitivity',reg),('withdraw',rob),('contribution',logs),('rotation',placebo)]:rowsave(checks,name+'.csv',items)
    finish(checks,dict(main=len(reg),forward=0));print(verified(checks))
if __name__=='__main__':run()
