"""WX05. Relational diagnostics, cost/risk tradeoffs and joint market states."""
from itertools import product
from .z8_wx04_frontiers import *
relations=R/'z8-wx05-links_20261226'
previous5=relations
relations=R/'z8-wx05-links-r2_20261226'
def run():
    base.write_frozen(previous5/'failed_run.json',dict(protocol=digest(previous5/'protocol.json'),error='周期与势能交叉表缺少笛卡尔积函数导入，在第一条路径汇总时中止。补齐导入后重跑，不改判据。'))
    relations.mkdir(exist_ok=True)
    p=read_json(details/'protocol.json')
    p.update(strategy_id='Z8.WX05-relations-r2',data_visibility=dict(previous=digest(previous5/'failed_run.json'),summary=verified(details),main=verified(report),code=digest(Path(__file__))),
       scoring='事后关系审计。按10条相生相克分别描述成本与兑现。另比较所有阶段×事前势能、12%/15%/18%/20%/22%回撤、同日同订单类减仓的差额。按63与126个共同日同步循环块抽样5000次，只检验日收益与固定日期权重下的加密成交，不重置或拼接回撤。区间只作描述。')
    freeze(relations,p)
    Z=dict(np.load(folder/'detail.npz'));C=dict(np.load(study/'clock.npz'))
    ds=Z['dates'].tolist();D=np.array([(date.fromisoformat(v)-date.fromisoformat(ds[0])).days for v in ds])
    ids={(q['cost'],q['key']):int(q['i'])for q in data(folder,'index')}
    first=np.array([int(t['index']) for t in data(study,'repairs')if t['fast']=='21'and t['asset']=='mix'])
    index=C['price'][2]
    matrix=[];record=[];blocks=[];episodes=[];ranks=[]
    # Paired resampling with identical starts for all candidates.
    rng=np.random.default_rng(5036);boot={}
    for n in [63,126]:
        idx=rng.integers(0,1300,(5000,int(np.ceil(1300/n))))
        end=idx+n;end[:,-1]-=n*idx.shape[1]-1300
        boot[n]=(idx,end)
    for (c,k),i in ids.items():
        j=ids[c,j1];v=Z['nav'][i];ref=Z['nav'][j]
        ret=np.diff(v)/v[:-1];rr=np.diff(ref)/ref[:-1];log=np.diff(np.log(v/ref))
        amt=Z['order'][i,:,1:,0];refamt=Z['order'][j,:,1:,0];matched=np.minimum(amt,refamt)
        diff=matched*(Z['flow'][i,:,1:,0]/amt.clip(1.e-12)-Z['flow'][j,:,1:,0]/refamt.clip(1.e-12))
        for n,(l,r)in boot.items():
            values=np.c_[log,diff.sum(1),matched.sum(1)]
            tot=np.vstack([np.zeros(3),np.cumsum(np.r_[values,values[:n]],axis=0)])
            sums=(tot[r]-tot[l]).sum(1);sample=sums[:,1]/np.maximum(sums[:,2],1.e-10)
            ann=np.expm1(sums[:,0]*365.25/D[-1])
            blocks.append(dict(cost=c,key=k,block=n,ann05=np.quantile(ann,.025),ann95=np.quantile(ann,.975),timely05=np.quantile(sample,.025),timely95=np.quantile(sample,.975)))
        for ph,l,h in spans:
            sl=slice(l,h);stage=C['mix21'][sl];pot=C['potential12'][sl]
            b=Z['book'][i,sl];o=Z['order'][i,sl];flow=Z['flow'][i,sl]
            epochs=first[(first>=l)&(first+21<=h)]
            good=epochs[index[epochs+21]>index[epochs]]
            early=np.concatenate([np.arange(t,t+5)for t in epochs])
            y=v[good[:,None]+np.arange(22)]/v[good,None]-1
            denied=Z['inv'][i,early,3].mean()/size
            odds=1-Z['cal'][i,D[l]:D[h]+1]/np.maximum.accumulate(Z['cal'][i,D[l]:D[h]+1])
            maxs=np.maximum.reduceat(odds,np.flatnonzero(odds==0))
            tr=Z['trace'][i,sl]
            z=dict(key=k,cost=c,phase=ph,water_wood=ratio(Z['flow'][i,early,0,0].sum(),Z['order'][i,early,0,0].sum()),missing_wood=denied,
              wood_fire=y[:,-1].mean(),fire_earth=np.mean(y.max(1)-y[:,-1]),earth_metal=worst(ret[sl][stage==2]),
              metal_water=ratio(flow[:,1:,0].sum(),o[:,1:,0].sum()),
              metal_wood=np.mean((v[good+5]/v[good])/(ref[good+5]/ref[good])-1),
              wood_earth=np.mean((Z['book'][i,early,8]-np.repeat(Z['book'][i,epochs-1,8],5))/size),
              earth_water=np.mean(np.maximum(0.,tr[:,2]-tr[:,3])),
              water_fire=ratio(o[stage==1,0,3].sum(),o[stage==1,0,0].sum()),
              fire_metal=ratio(ret[sl][(stage==1)&(rr[sl]>0)].sum(),rr[sl][(stage==1)&(rr[sl]>0)].sum()),
              **{'n'+str(q):int(sum(maxs>q/100))for q in [12,15,18,20,22]})
            record.append(z)
            for s0,w0 in product(range(4),range(4)):
                a=np.flatnonzero((stage==s0)&(pot==w0))+l
                a=a[(a+21<=h)&~((a<982)&(a+21>982))]
                if not len(a):continue
                m=v[a[:,None]+np.arange(22)]/v[a,None]-1
                matrix.append(dict(key=k,cost=c,phase=ph,stage=stages[s0],potential=states[w0],origins=len(a),mean=m[:,-1].mean(),median=np.median(m[:,-1]),mfe=m.max(1).mean(),mae=-m.min(1).mean(),
                    diff=np.mean((1+m[:,-1])/(ref[a+21]/ref[a])-1)))
    for k,r in [('relations',record),('blocks',blocks),('joint',matrix)]:rowsave(relations,k+'.csv',r)
    finish(relations,dict(n=len(record),independent_forward=0));print(verified(relations))
if __name__=='__main__':run()
